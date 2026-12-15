#!/usr/bin/env python3
"""Extract a concise Genshin version update from a Game8 release-date article.

Install: python -m pip install requests beautifulsoup4
Run:     python genshin_game8_scraper.py

The output contains only the categories in the user's template. Missing details
are shown as NONE; site navigation and unrelated Game8 guides are not included.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup, Tag

DATE_RE = re.compile(r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}\b", re.I)
WEAPON_CATALOG_URL = "https://game8.co/games/Genshin-Impact/archives/304647"
CONFIG_PATH = Path(__file__).resolve().parent / "config.json"
WEAPON_FIELDS = {"type", "signature", "skill_summary", "signature_checked", "base_atk", "bonus_effect"}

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

def weapon_key(name: str) -> str:
    return clean(name).replace("’", "'").casefold()

def normalize_summary(value: str) -> str:
    return clean(value.replace("・", "• ").replace("ㅤ└", "• "))

def fetch_weapon_catalog() -> list[dict[str, str]]:
    response = requests.get(WEAPON_CATALOG_URL, headers={"User-Agent": "Mozilla/5.0 (compatible; GenshinUpdateFormatter/1.0)"}, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    article = soup.select_one(".archive-style-wrapper")
    if not article:
        raise ValueError("Game8 5-Star Weapons catalog table was not found.")
    catalog: list[dict[str, str]] = []
    for table in article.find_all("table"):
        header = clean(table.get_text(" ", strip=True)).casefold()
        if "weapon type" not in header or "rarity" not in header:
            continue
        for row in table.find_all("tr"):
            cells = row.find_all(["th", "td"], recursive=False)
            if len(cells) < 4:
                continue
            link = cells[1].find("a", href=True)
            if not link or clean(cells[2].get_text(" ", strip=True)) != "5":
                continue
            name = clean(link.get_text(" ", strip=True))
            weapon_type = clean(cells[3].get_text(" ", strip=True))
            href = link.get("href", "")
            if href.startswith("/"):
                href = "https://game8.co" + href
            if name and weapon_type in {"Sword", "Claymore", "Polearm", "Bow", "Catalyst"}:
                catalog.append({"name": name, "type": weapon_type, "url": href})
        if catalog:
            break
    if not catalog:
        raise ValueError("Game8's 5-Star Weapons table had no readable entries.")
    return catalog

def extract_signature(text: str) -> str:
    patterns = (
        r"\b([A-Z][A-Za-z'’.-]*(?:\s+[A-Z][A-Za-z'’.-]*){0,2})(?:'s|’s)\s+(?:own\s+)?signature weapon\b",
        r"(?:Aside from|Apart from|Other than)\s+([A-Z][A-Za-z'’.-]*(?:\s+[A-Z][A-Za-z'’.-]*){0,2})\s+(?:who\s+)?(?:uses?|can use).*?signature weapon\b",
        r"\bUse Case\s+([A-Z][A-Za-z'’.-]+(?:\s+[A-Z][A-Za-z'’.-]+)?)\s+Signature\b",
        r"\b(?:main character for consideration here is|main character is)\s+([A-Z][A-Za-z'’.-]+(?:\s+[A-Z][A-Za-z'’.-]+)?)\b[^.!?]{0,100}\b(?:her|his|their) signature weapon\b",
    )
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return clean(match.group(1)).strip(" ,.:;")
    return ""

def fetch_weapon_details(item: dict[str, str]) -> dict[str, str]:
    response = requests.get(item["url"], headers={"User-Agent": "Mozilla/5.0 (compatible; GenshinUpdateFormatter/1.0)"}, timeout=25)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    article = soup.select_one(".archive-style-wrapper")
    if not article:
        raise ValueError(f"Game8 weapon guide not found for {item['name']}.")
    text = clean(article.get_text(" ", strip=True))
    weapon_info: dict[str, str] = {}
    for row in article.find_all("tr"):
        cells = row.find_all(["th", "td"], recursive=False)
        if len(cells) != 2:
            continue
        label = clean(cells[0].get_text(" ", strip=True)).casefold()
        if label in {"base atk", "bonus effect"}:
            value = clean(cells[1].get_text(" ", strip=True))
            if value:
                weapon_info[label] = value
    summary = ""
    for heading in article.find_all(["h2", "h3", "h4"]):
        if not re.search(r"Skill Summary", heading.get_text(" ", strip=True), re.I):
            continue
        table = heading.find_next("table")
        if table:
            for row in table.find_all("tr"):
                cells = row.find_all(["th", "td"], recursive=False)
                if len(cells) >= 2 and re.search(r"Skill Effect Summary", cells[0].get_text(" ", strip=True), re.I):
                    summary = normalize_summary(cells[1].get_text(" ", strip=True))
                    break
        if summary:
            break
    type_match = re.search(r"\bType\s+(Sword|Claymore|Polearm|Bow|Catalyst)\b", text, re.I)
    return {
        "type": type_match.group(1).title() if type_match else item["type"],
        "signature": extract_signature(text),
        "skill_summary": summary,
        "signature_checked": True,
        "base_atk": weapon_info.get("base atk", ""),
        "bonus_effect": weapon_info.get("bonus effect", ""),
    }

def load_config_data() -> dict:
    if not CONFIG_PATH.exists():
        return {}
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Peringatan: config.json tidak dapat dibaca ({exc}); config baru akan dibuat.", file=sys.stderr)
        return {}

def load_weapon_config() -> dict[str, dict[str, str]]:
    weapons = load_config_data().get("weapons", {})
    return weapons if isinstance(weapons, dict) else {}

def load_version_config() -> dict[str, str]:
    versions = load_config_data().get("versions", {})
    return versions if isinstance(versions, dict) else {}

def save_weapon_config(weapons: dict[str, dict[str, str]]) -> dict[str, dict[str, str]]:
    sorted_weapons = dict(sorted(weapons.items(), key=lambda item: item[0].casefold()))
    data = load_config_data()
    ordered_data = {}
    if "versions" in data:
        ordered_data["versions"] = data.pop("versions")
    data.pop("weapons", None)
    ordered_data["weapons"] = sorted_weapons
    ordered_data.update(data)
    CONFIG_PATH.write_text(json.dumps(ordered_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return sorted_weapons

def update_weapon_config() -> dict[str, dict[str, str]]:
    """Refresh the 5-star catalog and fetch details for newly seen/incomplete entries."""
    existing = load_weapon_config()
    for entry in existing.values():
        if entry.get("skill_summary"):
            entry["skill_summary"] = normalize_summary(entry["skill_summary"])
    catalog = fetch_weapon_catalog()
    pending: list[dict[str, str]] = []
    for item in catalog:
        key = weapon_key(item["name"])
        current = existing.get(key, {})
        current["type"] = item["type"]
        current["rarity"] = 5
        current["game8_url"] = item["url"]
        existing[key] = current
        if not WEAPON_FIELDS.issubset(current):
            pending.append(item)

    pending_keys = {weapon_key(item["name"]) for item in pending}
    for key, current in existing.items():
        url = current.get("game8_url", "")
        if url and not WEAPON_FIELDS.issubset(current) and key not in pending_keys:
            pending.append({"name": key, "type": current.get("type", ""), "url": url})

    errors: list[str] = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(fetch_weapon_details, item): item for item in pending}
        for future in as_completed(futures):
            item = futures[future]
            key = weapon_key(item["name"])
            try:
                detail = future.result()
                existing[key].update(detail)
            except Exception as exc:
                errors.append(f"{item['name']}: {exc}")

    existing = save_weapon_config(existing)
    print(f"Config senjata 5★ diperbarui: {len(catalog)} senjata ({CONFIG_PATH})")
    if errors:
        print(f"Peringatan: {len(errors)} halaman senjata gagal diambil; akan dicoba lagi saat scraper dijalankan berikutnya.", file=sys.stderr)
    return existing

def release_date(article: Tag) -> str:
    h2 = find_h2(article, r"Release Date")
    text = heading_text(h2) + " " + node_text(section_nodes(article, h2)) if h2 else ""
    dates = DATE_RE.findall(text)
    if not dates:
        return "NONE"
    return f"Likely To Release on {dates[0]}"

def resolve_version_url(version_input: str) -> str:
    match = re.fullmatch(r"(?:v(?:ersion)?\s*)?(\d+\.\d+)", clean(version_input), re.I)
    if not match:
        raise ValueError("Masukkan nomor versi seperti 7.0, 7.1, 7.2, atau URL artikel release date Game8.")
    version = match.group(1)
    versions = load_version_config()
    url = versions.get(version)
    if url and url.startswith("https://game8.co/games/Genshin-Impact/archives/"):
        return url
    available = ", ".join(sorted(versions, key=lambda v: tuple(int(part) for part in v.split(".")), reverse=True))
    raise ValueError(f"Versi {version} tidak tersedia di config.json. Versi yang terdaftar: {available or 'NONE'}.")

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

def chronicled_lines(article: Tag, weapon_config: dict[str, dict[str, str]] | None = None) -> list[str]:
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

    weapon_config = weapon_config or {}
    chronicled_weapons: list[str] = []
    for weapon in weapons:
        metadata = weapon_config.get(weapon_key(weapon), {})
        kind = metadata.get("type", "Weapon")
        owner_name = metadata.get("signature", "")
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

def sync_release_weapon_details(article: Tag, weapon_config: dict[str, dict[str, str]]) -> None:
    """Enrich new 5-star weapons from guide links embedded in the release article."""
    h2 = find_h2(article, r"Weapons")
    if h2 is None:
        return
    guide_links = {
        weapon_key(anchor.get_text(" ", strip=True)): anchor.get("href", "")
        for anchor in article.find_all("a", href=True)
        if anchor.get_text(" ", strip=True)
    }
    for h3 in [node for node in section_nodes(article, h2) if node.name == "h3"]:
        match = re.search(r"(\d+)-Star\s+(\w+)\s*:?\s*(.+)", heading_text(h3), re.I)
        if not match or match.group(1) != "5":
            continue
        _, weapon_type, name = match.groups()
        name = name.strip()
        key = weapon_key(name)
        href = guide_links.get(key)
        if href and href.startswith("/"):
            href = "https://game8.co" + href
        if not href:
            continue
        item = {"name": name, "type": weapon_type.title(), "url": href}
        current = weapon_config.get(key, {})
        try:
            detail = fetch_weapon_details(item)
        except Exception as exc:
            print(f"Peringatan: gagal mengambil detail {name}: {exc}", file=sys.stderr)
            continue
        current.update(detail)
        current.update({"rarity": 5, "game8_url": href})
        weapon_config[key] = current
    save_weapon_config(weapon_config)

def weapon_sections(article: Tag, version: str, weapon_config: dict[str, dict[str, str]] | None = None) -> tuple[list[str], list[str]]:
    h2 = find_h2(article, r"Weapons")
    if not h2:
        return ["*NONE*"], ["*NONE*"]
    weapon_config = weapon_config or {}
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
        if stars != "5":
            continue
        name = name.strip()
        metadata = weapon_config.get(weapon_key(name), {})
        weapon_type = metadata.get("type", weapon_type)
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
        if metadata.get("signature"):
            owner = f" {metadata['signature']} Signature"
        main.append(f"> {name} ({stars}⭐ {weapon_type}{owner})")
        if metadata.get("skill_summary"):
            main.append(f"  Skill Effect Summary: {metadata['skill_summary']}")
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

def format_output(title: str, article_text: str, article: Tag, weapon_config: dict[str, dict[str, str]] | None = None) -> str:
    version, codename = get_version(title, article_text)
    phase_lines = banner_output(article, version)
    new_weapons, free_weapons = weapon_sections(article, version, weapon_config)
    chronicled = chronicled_lines(article, weapon_config)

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
    parser = argparse.ArgumentParser(description="Create the concise Genshin update TXT from a version number or Game8 URL.")
    parser.add_argument("url", nargs="?", help="Genshin version (for example 7.0) or Game8 release-date article URL")
    parser.add_argument("-o", "--output", help="Optional explicit TXT path")
    parser.add_argument("--output-dir", help="Optional output folder; by default, save beside this Python script")
    args = parser.parse_args()
    interactive = args.url is None
    url = args.url

    while True:
        if not url:
            url = input("Masukkan versi Genshin Impact (contoh: 7.0, 7.1, 7.2): ").strip()
        try:
            if not url.lower().startswith(("http://", "https://")):
                url = resolve_version_url(url)
            title, article_text, article = fetch_article(url)
            try:
                weapon_config = update_weapon_config()
            except Exception as exc:
                print(f"Peringatan: katalog senjata Game8 tidak dapat diperbarui ({exc}). Memakai config.json yang ada.", file=sys.stderr)
                weapon_config = load_weapon_config()
            sync_release_weapon_details(article, weapon_config)
            result = format_output(title, article_text, article, weapon_config)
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
