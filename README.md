# Genshin Update Announcement Scrapper

A Python command-line tool that extracts Genshin Impact version-update information from **Game8 release-date articles** and formats it into a concise, ready-to-copy text template.

The scraper can resolve an article from a version number, or accept a Game8 URL directly. It also maintains a local configuration containing version-to-article links and metadata for 5-star weapons.

> This is an unofficial community tool. It is not affiliated with, endorsed by, or associated with HoYoverse or Game8.

## Features

- **Version-based lookup:** Enter a version such as `7.0`, `7.1`, or `7.3`; the scraper resolves its Game8 article URL from `config.json`.
- **Direct URL support:** Accepts a Game8 Genshin Impact version release-date article URL.
- **Version database:** Stores version-to-article URL mappings in `config.json`.
- **Automatic 5-star weapon catalog:** Fetches Game8's 5-star weapon catalog and updates the local weapon database.
- **Weapon metadata:** Retrieves weapon type, signature character (when identified by the guide), Skill Effect Summary, Base ATK, and Bonus Effect from Game8 weapon guides.
- **Persistent configuration:** Saves weapon metadata in `config.json`, reuses existing entries, and checks for new or incomplete entries on later runs.
- **Update extraction:** Collects release dates, banners, characters, weapons, quests, bosses, map areas, Miliastra Wonderland content, events, and optimizations / patch notes.
- **Banner compatibility:** Supports older Game8 banner layouts with phase headings and newer layouts that use a table.
- **Safe missing-data handling:** Uses `NONE` when a supported section or detail cannot be found instead of guessing.
- **Text output:** Prints the formatted result in the terminal and saves it as a UTF-8 `.txt` file.

## Requirements

- Python **3.10 or newer**.
- An internet connection to access Game8 and its weapon guides.
- Python packages listed in `requirements.txt`:
  - `requests`
  - `beautifulsoup4`

### Install dependencies manually

```bash
python -m pip install -r requirements.txt
```

## Windows launcher

On Windows, run **`run.bat`** to open the launcher menu:

1. **Run script** — checks that Python 3.10+ and the required packages are available before starting the scraper.
2. **Install requirements** — installs the packages listed in `requirements.txt`.
3. **Exit** — closes the launcher.

If Python or a required package is missing, the scraper will not start. The launcher asks you to install the requirements first and returns to the menu. Packages are not installed automatically.

The launcher looks for `genshin_game8_scraper.py` beside the BAT file first. If it is not there, it also checks the configured `Genshin Update` folder on available drives. Once found, it uses the script's directory for `requirements.txt` and `config.json`.

Python 3.10+ must already be installed and available through the Windows Python launcher (`py`) or the `python` command. The BAT launcher installs Python packages, not Python itself.

## Usage

### Interactive mode

Run the script without arguments:

```bash
python genshin_game8_scraper.py
```

Enter a version number when prompted:

```text
Masukkan versi Genshin Impact (contoh: 7.0, 7.1, 7.2):
```

The version must exist in the `versions` section of `config.json`.

### Pass a version directly

```bash
python genshin_game8_scraper.py 7.3
```

The scraper looks up the matching Game8 release-date article URL from `config.json`.

### Pass a Game8 URL directly

```bash
python genshin_game8_scraper.py "https://game8.co/games/Genshin-Impact/archives/..."
```

Only URLs from `game8.co` or `www.game8.co` under the Genshin Impact game path are accepted. Use the **version release-date article**, not a character guide, weapon guide, or general news page.

### Choose an output file

Use `-o` / `--output` to specify the output file:

```bash
python genshin_game8_scraper.py 7.3 --output "genshin-update-7.3.txt"
```

### Choose an output directory

Use `--output-dir` to save the generated file in a specific folder. The file is named after the detected version:

```bash
python genshin_game8_scraper.py 7.3 --output-dir "./output"
```

If neither option is supplied, the scraper saves the generated `<version>.txt` file beside `genshin_game8_scraper.py`.

## Configuration

The scraper uses **`config.json`**, located in the same directory as the Python script. Keep this file beside the script.

It contains two main sections:

- **`versions`** — maps a Genshin Impact version number to its Game8 release-date article URL. The current version mappings are maintained in this file.
- **`weapons`** — stores 5-star weapon metadata collected from Game8, including weapon type, rarity, signature character (when identified), Skill Effect Summary, Base ATK, Bonus Effect, and the corresponding Game8 guide URL.

Example structure:

```json
{
  "versions": {
    "7.3": "https://game8.co/games/Genshin-Impact/archives/..."
  },
  "weapons": {
    "example weapon name": {
      "type": "Sword",
      "rarity": 5,
      "signature": "Character Name",
      "skill_summary": "Weapon skill summary.",
      "base_atk": "44",
      "bonus_effect": "CRIT DMG + 19.2%",
      "signature_checked": true,
      "game8_url": "https://game8.co/games/Genshin-Impact/archives/..."
    }
  }
}
```

The example above illustrates the structure only; keep the actual repository `config.json` as the source of the configured versions and weapon entries.

### Weapon database refresh

Whenever the scraper runs, it attempts to:

1. Fetch Game8's 5-star weapon catalog.
2. Update the local catalog entries with their current names, types, rarity, and guide URLs.
3. Fetch guide details for new or incomplete weapon entries, including signature character, Skill Effect Summary, Base ATK, and Bonus Effect. These requests are processed concurrently.
4. Save the updated weapon data to `config.json`.
5. Enrich 5-star weapons found in the selected version article using their Game8 guide details.

Existing version mappings are preserved when the weapon database is saved. If the catalog cannot be fetched, the scraper displays a warning and falls back to the locally saved weapon data. If an individual weapon guide cannot be fetched, that entry can be retried on a later run. Missing fields such as Base ATK or Bonus Effect are treated as incomplete metadata and can be fetched again.

If `config.json` is missing or does not contain a version mapping, version-based lookup cannot resolve that version. You can still run the scraper by supplying the direct Game8 article URL.

## Output contents

The generated text follows this section order:

1. Version name and codename (when detected).
2. Release date.
3. Character Event Wish banners, including phase date ranges when available.
4. Chronicled Wish Banner characters and 5-star weapons.
5. New characters.
6. New 5-star weapons, including weapon type, signature character when available, and Skill Effect Summary.
7. Free / event-reward weapons.
8. New forgeable weapons.
9. New Archon Quests.
10. New Story Quests.
11. New World Quests (currently supports the Witch's Homework heading).
12. New bosses, including Weekly Boss / World Boss labels when identified.
13. New map areas.
14. Miliastra Wonderland content.
15. New features.
16. New skins.
17. New events.
18. Optimizations and patch notes.
19. Developer Discussion.

The output uses the article's wording where possible. Character entries currently contain names only; the scraper does not infer character element, weapon type, or gender from external sources.

## Extraction notes and limitations

- **Source scope:** The scraper reads the Game8 article body selected by `.archive-style-wrapper`. If Game8 changes its page structure or CSS selectors, extraction may need an update.
- **Release date:** Uses the first date found in the article's Release Date section.
- **Banners:** Reads phase headings when available, or falls back to the newer phase table format. Start and end dates are emitted only when at least two distinct dates are found.
- **Chronicled Wish:** Reads character and weapon names from the Chronicled Wish table. Weapon type and signature character details are taken from the local weapon database when available.
- **Characters:** Only names marked as new in the article's Summary table are included.
- **Weapons:** Only 5-star weapons are included in the main new-weapons section. A 4-star weapon is listed as a free/event-reward weapon when the article indicates that it is obtainable through an event.
- **Weapon metadata:** Signature character detection depends on wording in the Game8 weapon guide. If the guide does not provide a recognizable statement, the signature field may remain empty. Skill Effect Summary is extracted from the matching guide section, while Base ATK and Bonus Effect are read from the weapon information table when available. These fields are stored in `config.json`; the generated new-weapon text currently displays the Skill Effect Summary, not the Base ATK or Bonus Effect fields.
- **Quests:** Archon Quest information may be read from the article Summary table or Quests section. Story Quests are taken from matching headings. World Quest extraction currently supports the Witch's Homework heading.
- **Bosses, map, events, and optimizations:** Extraction depends on the section headings and table structures currently used by Game8.
- **Fixed template placeholders:** New forgeable weapons, new features, new skins, and Developer Discussion currently output `NONE`; these sections are present in the output template but are not dynamically scraped yet.
- **Missing information:** `NONE` means the expected data was not found by the current parser. It does not necessarily mean the game update has no content in that category.
- **External sources:** Article and weapon information are retrieved from Game8. The scraper does not query HoYoverse APIs or other databases to fill missing article information.

## Error handling

The script reports a readable error when:

- The URL is not an HTTP(S) Game8 URL.
- The URL is not under the Genshin Impact game path.
- The article body cannot be found.
- The page does not look like a Genshin Impact release-date article.
- The requested version is not listed in `config.json`.
- The request fails or the page cannot be processed.

When a URL or version is supplied as a command-line argument, the script exits instead of repeatedly prompting:

- Exit code `0`: successful extraction.
- Exit code `1`: request or processing failure.
- Exit code `2`: invalid URL, unsupported article, or unavailable version.

## Project structure

```text
genshin-update-announcement-scrapper/
├── genshin_game8_scraper.py
├── config.json
├── requirements.txt
├── run.bat
├── README.md
└── <version>.txt   # Generated when the scraper runs
```

The generated version text file is created at runtime and is not part of the source code unless you choose to commit it.

## Special Thanks

Special thanks to:

- **[Game8](https://game8.co/)** — For providing Genshin Impact update articles, weapon guides, and reference information used as the primary source for this scraper.
- **[HoYoverse](https://www.hoyoverse.com/)** — For developing and maintaining Genshin Impact, and for the official game announcements and update information.

And thanks to the Genshin Impact community for keeping the game and its information accessible to everyone.

---

*This project is an unofficial, community-made tool and is not affiliated with, endorsed by, or associated with Game8 or HoYoverse.*

## License

No license file is currently included in this repository. Unless a license is added, the source code remains subject to the default copyright rules; please contact the repository owner before redistributing or reusing it.


## Universal artifact metadata

This repository uses `org.thekingtermux.artifact-metadata` schema v1. The canonical fields are
Author, Owner, Title, Subject, Created, Modified, Keywords, Copyright, Archive ID,
Signature Status, and Trust Status.

Generate adjacent source-file sidecars and the package-level manifest with:

```bash
python scripts/generate_source_metadata.py --root .
python scripts/generate_artifact_metadata.py --file README.md --title "genshin-update-announcement-scrapper" --subject "First-party source repository metadata" --signature-status unsigned --trust-status not_applicable --output artifact-metadata.json
```

Unsigned source is explicitly marked `unsigned` / `not_applicable`; metadata does not claim
that an artifact has a valid signature or trusted publisher. The GitHub Actions workflow
generates and validates the metadata bundle on pushes and pull requests.
