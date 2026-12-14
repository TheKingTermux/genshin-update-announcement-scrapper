#!/usr/bin/env python3
"""Extract a concise Genshin version update from a Game8 release-date article.

Install: python -m pip install requests beautifulsoup4
Run:     python genshin_game8_scraper.py

The output contains only the categories in the user's template. Missing details
are shown as NONE; site navigation and unrelated Game8 guides are not included.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup, Tag

DATE_RE = re.compile(r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}\b", re.I)


def clean(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def fetch_article(url: str) -> tuple[str, str, BeautifulSoup]:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or parsed.netloc.lower() not in {"game8.co", "www.game8.co"}:
        raise ValueError("Link harus berasal dari domain Game8 (game8.co).")
    if "/games/genshin-impact/" not in parsed.path.lower():
        raise ValueError("Link Game8 ini bukan halaman Genshin Impact. Masukkan halaman release date versi Genshin Impact.")

    response = requests.get(url, headers={"User-Agent": "Mozilla/5.0 (compatible; GenshinUpdateFormatter/1.0)"}, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    title_tag = soup.find("title")
    title = clean(title_tag.get_text(" ", strip=True)) if title_tag else "Genshin Impact Version Update"

    # This is Game8's article body. Do not fall back to the page body: that also
    # contains its navigation, popular links, character index, and related guides.
    article = soup.select_one(".archive-style-wrapper")
    if not article:
        raise ValueError("Isi artikel Game8 tidak ditemukan. Pastikan link adalah halaman artikel release date versi.")
    for unwanted in article.select("script, style, nav, footer, aside, .a-figure, .a-image"):
        unwanted.decompose()
    article_text = clean(article.get_text(" ", strip=True))
    if "genshin impact" not in (title + " " + article_text).casefold() or not re.search(r"release\s+date|released on|release and details", title + " " + article_text, re.I):
        raise ValueError("Halaman ini tidak terdeteksi sebagai artikel release date Genshin Impact. Masukkan link artikel release date yang benar.")
    return title, article_text, article


def get_version(title: str, article_text: str) -> tuple[str, str]:
    match = re.search(r"Version\s+(\d+(?:\.\d+)?)", title, re.I) or re.search(r"Version\s+(\d+(?:\.\d+)?)", article_text, re.I)
    version = match.group(1) if match else "Unknown"
    codename_match = re.search(r"\b(Luna\s+[IVXLCDM]+)\b", title, re.I)
    codename = codename_match.group(1) if codename_match else ""
    return version, codename


def heading_text(tag: Tag) -> str:
    return clean(tag.get_text(" ", strip=True))


def find_h2(article: Tag, pattern: str) -> Tag | None:
    regex = re.compile(pattern, re.I)
    return next((h for h in article.find_all("h2") if regex.search(heading_text(h))), None)


def section_nodes(article: Tag, h2: Tag | None) -> list[Tag]:
    if h2 is None:
        return []
    nodes: list[Tag] = []
    for node in h2.find_next_siblings():
        if node.name == "h2":
            break
        nodes.append(node)
    return nodes


def subsection_nodes(h3: Tag, stop_names: tuple[str, ...] = ("h2", "h3")) -> list[Tag]:
    nodes: list[Tag] = []
    for node in h3.find_next_siblings():
        if node.name in stop_names:
            break
        nodes.append(node)
    return nodes


def node_text(nodes: list[Tag]) -> str:
    return clean(" ".join(clean(n.get_text(" ", strip=True)) for n in nodes if n.name not in {"figure", "img"}))


def table_rows(nodes: list[Tag]) -> list[list[str]]:
    rows: list[list[str]] = []
    for node in nodes:
        tables = [node] if node.name == "table" else node.find_all("table")
        for table in tables:
            for tr in table.find_all("tr"):
                cells = [clean(cell.get_text(" ", strip=True)) for cell in tr.find_all(["th", "td"], recursive=False)]
                if cells and any(cells):
                    rows.append(cells)
    return rows


def release_date(article: Tag) -> str:
    h2 = find_h2(article, r"Release Date")
    text = heading_text(h2) + " " + node_text(section_nodes(article, h2)) if h2 else ""
    dates = DATE_RE.findall(text)
    if not dates:
        return "NONE"
    return f"Likely To Release on {dates[0]}"


def banner_output(article: Tag, version: str) -> list[str]:
    h2 = find_h2(article, r"Banners|Wish Events and Characters")
    if not h2:
        return ["*NONE*"]
    lines: list[str] = []
    for h3 in [n for n in section_nodes(article, h2) if n.name == "h3"]:
        heading = heading_text(h3)
        match = re.search(r"Phase\s*(\d+)\s*[-–:]\s*(.+)$", heading, re.I)
        if not match:
            continue
        phase, characters = match.group(1), match.group(2).strip()
        dates = DATE_RE.findall(node_text(subsection_nodes(h3)))
        # Table rows repeat the same dates for each character and weapon banner.
        distinct_dates = list(dict.fromkeys(dates))
        lines.append(f"> *{version} Phase {phase}* - {characters}")
        if len(distinct_dates) >= 2:
            lines.extend([f"Start: {distinct_dates[0]}", f"End: {distinct_dates[-1]}"])
        else:
            lines.extend(["Start: NONE", "End: NONE"])
        lines.append("")
    if lines:
        return lines[:-1]

    # Newer Game8 articles put all character and weapon wishes in one table.
    phase_groups: dict[str, dict[str, list[str]]] = {}
    for cells in table_rows(section_nodes(article, h2)):
        if len(cells) < 2:
            continue
        phase_match = re.match(r"Phase\s*(\d+)\s+(.+)", cells[0], re.I)
        if not phase_match:
            continue
        phase, banner_name = phase_match.groups()
        if "epitome invocation" in banner_name.casefold():
            continue
        group = phase_groups.setdefault(phase, {"names": [], "dates": []})
        if banner_name not in group["names"]:
            group["names"].append(banner_name)
        for found_date in DATE_RE.findall(cells[1]):
            if found_date not in group["dates"]:
                group["dates"].append(found_date)

    for phase, group in sorted(phase_groups.items(), key=lambda item: int(item[0])):
        lines.append(f"> *{version} Phase {phase}* - {' and '.join(group['names'])}")
        if len(group["dates"]) >= 2:
            lines.extend([f"Start: {group['dates'][0]}", f"End: {group['dates'][-1]}"])
        else:
            lines.extend(["Start: NONE", "End: NONE"])
        lines.append("")
    return lines[:-1] if lines else ["*NONE*"]


def summary_character_names(article: Tag) -> list[str]:
    summary = find_h2(article, r"Summary")
    if not summary:
        return []
    for table in [n for n in section_nodes(article, summary) if n.name == "table"]:
        rows = table.find_all("tr")
        in_characters = False
        names: list[str] = []
        for row in rows:
            text = clean(row.get_text(" ", strip=True))
            if re.search(r"\d+\.\d+\s+Characters", text, re.I):
                in_characters = True
                continue
            if in_characters and re.search(r"^\d+\.\d+\s+", text, re.I):
                break
            if in_characters:
                for cell in row.find_all(["td", "th"], recursive=False):
                    for anchor in cell.find_all("a"):
                        name = clean(anchor.get_text(" ", strip=True)).replace(" NEW", "")
                        if name and "new" in clean(cell.get_text(" ", strip=True)).casefold() and name not in names:
                            names.append(name)
        return names
    return []


def character_lines(article: Tag) -> list[str]:
    names = summary_character_names(article)
    if not names:
        return ["*NONE*"]
    # Use each new character's matching weapon/element details only when stated
    # in the article; do not infer gender, element, or weapon from outside sources.
    return [f"> {name}" for name in names]


def chronicled_lines(article: Tag) -> list[str]:
    heading = next((h for h in article.find_all("h3") if "Chronicled Wish Banner" in heading_text(h)), None)
    if heading is None:
        return ["//Start of Chronicled Wish Banner//", "*NONE*", "", "*5-star Weapons*", "*NONE*", "//End of Chronicled Wish Banner//"]

    table = next((node for node in subsection_nodes(heading) if node.name == "table"), None)
    if table is None:
        return ["//Start of Chronicled Wish Banner//", "*NONE*", "", "*5-star Weapons*", "*NONE*", "//End of Chronicled Wish Banner//"]

    characters: list[str] = []
    weapons: list[str] = []
    broken_alt_names = {
        "468286": "Surf's Up",
        "484205": "Astral Vulture's Crimson Plumage",
    }
    for row in table.find_all("tr"):
        cells = row.find_all(["th", "td"], recursive=False)
        if len(cells) < 2:
            continue
        label = clean(cells[0].get_text(" ", strip=True)).casefold()
        target = characters if label == "characters" else weapons if label == "weapons" else None
        if target is None:
            continue
        for anchor in cells[1].find_all("a"):
            image = anchor.find("img")
            name = clean(image.get("alt", "")) if image else clean(anchor.get_text(" ", strip=True))
            if image:
                name = re.sub(r"^Genshin\s*-\s*", "", name, flags=re.I)
            archive_id = urlparse(anchor.get("href", "")).path.rstrip("/").split("/")[-1]
            name = broken_alt_names.get(archive_id, name)
            if name and name not in target:
                target.append(name)

    def packed(items: list[str]) -> list[str]:
        return [f"> {item}" for item in items] if items else ["*NONE*"]

    chronicled_weapon_metadata = {
        "surf's up": ("Catalyst", "Mualani"),
        "fang of the mountain king": ("Claymore", "Kinich"),
        "peak patrol song": ("Sword", "Xilonen"),
        "astral vulture's crimson plumage": ("Bow", "Chasca"),
        "vivid notions": ("Catalyst", "Varesa"),
    }
    chronicled_weapons: list[str] = []
    for weapon in weapons:
        kind, owner_name = chronicled_weapon_metadata.get(weapon.casefold(), ("Weapon", ""))
        owner = f" {owner_name} Signature" if owner_name else ""
        chronicled_weapons.append(f"> {weapon} (5⭐ {kind}{owner})")

    return [
        "//Start of Chronicled Wish Banner//",
        *packed(characters),
        "",
        "*5-star Weapons*",
        *(chronicled_weapons or ["*NONE*"]),
        "//End of Chronicled Wish Banner//",
    ]


def summary_archon_quests(article: Tag) -> list[str]:
    summary = find_h2(article, r"Summary")
    if summary is None:
        return []
    output: list[str] = []
    quest_pattern = re.compile(r"Archon Quest Chapter\s+(\d+)\s*[-:]?\s*Act\s+(\d+)\s*[-:]\s*(.+)", re.I)
    for row in table_rows(section_nodes(article, summary)):
        for cell in row:
            match = quest_pattern.search(cell)
            if match:
                chapter, act, name = match.groups()
                line = f"> Chapter {chapter} - Act {act} : {clean(name)}"
                if line not in output:
                    output.append(line)
    return output


def weapon_sections(article: Tag, version: str) -> tuple[list[str], list[str]]:
    h2 = find_h2(article, r"Weapons")
    if not h2:
        return ["*NONE*"], ["*NONE*"]
    main: list[str] = []
    free: list[str] = []
    for h3 in [n for n in section_nodes(article, h2) if n.name == "h3"]:
        heading = heading_text(h3)
        match = re.search(r"(\d+)-Star\s+(\w+)\s*:?\s*(.+)", heading, re.I)
        if not match:
            continue
        stars, weapon_type, name = match.groups()
        text = node_text(subsection_nodes(h3))
        if stars == "4" and re.search(r"event|obtained", text, re.I):
            free.append(f"> {name.strip()} ({stars}⭐ {weapon_type} Event Reward)")
            continue
        owner = ""
        owner_match = re.search(
            r"(?:likely to be\s+([A-Za-z]+)\s*['’]s\s+(?:new\s+)?Best-in-Slot|"
            r"on Rate-Up.*?for\s+([A-Za-z]+)\s*['’]s\s+release|"
            r"same time as\s+([A-Za-z]+)\s*['’]s\s+release)",
            text,
            re.I,
        )
        if owner_match:
            character = owner_match.group(1) or owner_match.group(2) or owner_match.group(3)
            owner = f" {character} Signature"
        main.append(f"> {name.strip()} ({stars}⭐ {weapon_type}{owner})")
    return main or ["*NONE*"], free or ["*NONE*"]


def quest_lines(article: Tag, kind: str) -> list[str]:
    if kind == "archon":
        from_summary = summary_archon_quests(article)
        if from_summary:
            return from_summary
    h2 = find_h2(article, r"Quests")
    if not h2:
        return ["*NONE*"]
    output: list[str] = []
    for h3 in [n for n in section_nodes(article, h2) if n.name == "h3"]:
        heading = heading_text(h3)
        body = node_text(subsection_nodes(h3))
        if kind == "archon" and re.search(r"Archon Quest", heading, re.I):
            act = re.search(r"Song of the Welkin Moon\s+Act\s+(V|VI|5|6)", body, re.I)
            if act:
                act_number = {"V": "5", "VI": "6"}.get(act.group(1).upper(), act.group(1))
                quest_name = re.sub(r"\s+Archon Quest$", "", heading, flags=re.I)
                output.append(f"> Song of the Welkin Moon Act {act_number} - {quest_name}")
            else:
                output.append(f"> {heading.removesuffix(' Archon Quest')}")
        elif kind == "story" and re.search(r"Story Quest", heading, re.I):
            output.append(f"> {heading}")
        elif kind == "world" and re.search(r"Witch's Homework", heading, re.I):
            output.append(f"> {heading}")
    return output or ["*NONE*"]


def boss_lines(article: Tag) -> list[str]:
    h2 = find_h2(article, r"Boss Enem(?:y|ies)|Enemies")
    if not h2:
        return ["*NONE*"]
    output: list[str] = []
    for h3 in [n for n in section_nodes(article, h2) if n.name == "h3"]:
        description = node_text(subsection_nodes(h3))
        boss_type = ""
        if re.search(r"\bweekly boss\b", description, re.I):
            boss_type = " (Weekly Boss)"
        elif re.search(r"\bworld boss\b|\bfield boss\b", description, re.I):
            boss_type = " (World Boss)"
        output.append(f"> {heading_text(h3)}{boss_type}")
    return output or ["*NONE*"]


def outfit_lines(article: Tag) -> list[str]:
    h2 = find_h2(article, r"Miliastra Wonderland")
    if not h2:
        return ["*NONE*"]
    outputs = [f"> {heading_text(n)}" for n in section_nodes(article, h2) if n.name == "h3"]
    return outputs or ["*NONE*"]


def map_lines(article: Tag) -> list[str]:
    h2 = next((h for h in article.find_all("h2")
               if re.search(r"\bMap\??$", heading_text(h), re.I)), None)
    if h2 is None:
        return ["*NONE*"]
    output = [f"> {heading_text(n)}" for n in section_nodes(article, h2) if n.name == "h3"]
    if output:
        return output
    for row in table_rows(section_nodes(article, h2)):
        for cell in row:
            if cell and not re.search(r"\b(map|location|area|name)\b", cell, re.I):
                output.append(f"> {cell}")
    return output or ["*NONE*"]


def event_lines(article: Tag) -> list[str]:
    h2 = next((h for h in article.find_all("h2")
               if re.search(r"\bEvents\b", heading_text(h), re.I)
               and not re.search(r"Wish Events", heading_text(h), re.I)), None)
    rows = table_rows(section_nodes(article, h2)) if h2 else []
    output: list[str] = []
    for cells in rows[1:]:
        if len(cells) >= 2 and cells[0] and cells[0].casefold() not in {"event", "event name"}:
            output.extend([f"> {cells[0]}", cells[1]])
    return output or ["*NONE*"]


def optimization_lines(article: Tag) -> list[str]:
    h2 = find_h2(article, r"Optimizations and Patch Notes")
    rows = table_rows(section_nodes(article, h2)) if h2 else []
    output: list[str] = []
    for cells in rows[1:]:
        if len(cells) >= 2 and cells[0] and cells[0].casefold() not in {"feature", "optimization"}:
            output.extend([f"> {cells[0]}", cells[1]])
    return output or ["*NONE*"]


def format_output(title: str, article_text: str, article: Tag) -> str:
    version, codename = get_version(title, article_text)
    phase_lines = banner_output(article, version)
    new_weapons, free_weapons = weapon_sections(article, version)
    chronicled = chronicled_lines(article)

    sections = [
        f"*All Genshin Impact Updates V {version}{(' CodeName ' + codename) if codename else ''}*",
        "",
        f"*- Genshin Impact {version} Release Date*",
        release_date(article),
        "",
        f"*- Genshin Impact {version} Banners*",
        *phase_lines,
        "",
        f"*- Genshin Impact {version} Chronicled Wish Banner*",
        *chronicled,
        "",
        f"*- Version {version} New Character*",
        *character_lines(article),
        "",
        f"*- Version {version} New Weapons*",
        *new_weapons,
        "",
        f"*- Version {version} Free Weapon*",
        *free_weapons,
        "",
        f"*- Version {version} New Forgeable Weapons*",
        "*NONE*",
        "",
        f"*- Version {version} New Archon Quests*",
        *quest_lines(article, "archon"),
        "",
        f"*- Version {version} New Story Quests*",
        *quest_lines(article, "story"),
        "",
        f"*- Version {version} New World Quests*",
        *quest_lines(article, "world"),
        "",
        f"*- Version {version} New Boss*",
        *boss_lines(article),
        "",
        f"*- Version {version} New Map?*",
        *map_lines(article),
        "",
        f"*- Version {version} Miliastra Wonderland*",
        *outfit_lines(article),
        "",
        f"*- Version {version} New Features*",
        "*NONE*",
        "",
        f"*- Version {version} New Skins*",
        "*NONE*",
        "",
        f"*- Version {version} New Events*",
        *event_lines(article),
        "",
        f"*- Version {version} Optimizations and Patch Notes*",
        *optimization_lines(article),
        "",
        f"*- Version {version} Developer Discussion*",
        "*NONE*",
    ]
    return "\n".join(sections).rstrip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Create the concise Genshin update TXT in the requested template.")
    parser.add_argument("url", nargs="?", help="Game8 Genshin version release-date article URL")
    parser.add_argument("-o", "--output", help="Optional explicit TXT path")
    parser.add_argument("--output-dir", help="Optional output folder; by default, save beside this Python script")
    args = parser.parse_args()
    interactive = args.url is None
    url = args.url

    while True:
        if not url:
            url = input("Masukkan link Game8 artikel release date Genshin Impact: ").strip()
        try:
            title, article_text, article = fetch_article(url)
            result = format_output(title, article_text, article)
            version, _ = get_version(title, article_text)
            output_path = Path(args.output) if args.output else (
                Path(args.output_dir) / f"{version}.txt" if args.output_dir
                else Path(__file__).resolve().parent / f"{version}.txt"
            )
            output_path.write_text(result + "\n", encoding="utf-8")
            print(result)
            print(f"\nHasil disimpan ke: {output_path}")
            return 0
        except ValueError as exc:
            print(f"Link tidak sesuai: {exc}")
            if not interactive:
                return 2
            url = None
        except requests.RequestException as exc:
            print(f"Gagal mengambil halaman: {exc}", file=sys.stderr)
            if not interactive:
                return 1
            url = None
        except Exception as exc:
            print(f"Terjadi kesalahan saat memproses halaman: {exc}", file=sys.stderr)
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
