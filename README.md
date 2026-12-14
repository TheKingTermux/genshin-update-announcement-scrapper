# Genshin Update Announcement Scrapper

A small Python command-line tool that extracts Genshin Impact version-update information from a **Game8 release-date article** and formats it into a concise, ready-to-copy text template.

The script focuses on the update categories used by the output template, such as release date, banners, characters, weapons, quests, bosses, events, map changes, and optimizations. It avoids scraping the entire page so navigation links and unrelated Game8 guides are not mixed into the result.

> This is an unofficial community tool. It is not affiliated with, endorsed by, or associated with HoYoverse or Game8.

## Features

- Fetches and parses a Genshin Impact version release-date article from `game8.co`.
- Validates the URL domain, Genshin Impact article path, and page content before parsing.
- Detects the game version and supported Luna codename from the article title.
- Extracts information into a consistent text layout:
  - Version release date.
  - Character Event Wish phases and their date ranges.
  - Chronicled Wish characters and 5-star weapons.
  - New characters listed in the article summary.
  - New weapons and event-reward weapons.
  - Archon, Story, and supported World Quests.
  - New bosses, map areas, and Miliastra Wonderland content.
  - Events and optimizations / patch notes.
- Supports both older Game8 banner layouts with phase headings and newer layouts that use a table.
- Uses `NONE` when a supported section or detail is not found, instead of filling it with guesses.
- Prints the formatted result in the terminal and saves it as a UTF-8 `.txt` file.

## Requirements

- Python **3.10 or newer**.
- An internet connection to access Game8.

### Install dependencies

Install the required packages with pip:

```bash
python -m pip install requests beautifulsoup4
```

## Windows launcher

On Windows, you can use **`run.bat`** to launch the script through a simple menu:

1. **Run script** — checks that Python 3.10+ and all required packages are available, then starts the scraper.
2. **Install requirements** — installs the packages listed in `requirements.txt` using pip.
3. **Exit** — closes the launcher.

If a required package is missing, the launcher will not start the scraper. It will explain that the requirements must be installed first and return to the menu. Choose **Install requirements** and then select **Run script** again. Installation is not performed automatically.

The launcher expects `run.bat`, `requirements.txt`, and `genshin_game8_scraper.py` to be in the same directory. Python 3.10+ must already be installed and available through the Windows Python launcher (`py`) or `python` command.

## Usage

Run the script from a terminal:

```bash
python genshin_game8_scraper.py
```

If no URL argument is provided, the script will prompt for a Game8 Genshin Impact version release-date article URL:

```text
Masukkan link Game8 artikel release date Genshin Impact:
```

You can also pass the URL directly:

```bash
python genshin_game8_scraper.py "https://game8.co/games/Genshin-Impact/archives/..."
```

Only URLs from `game8.co` or `www.game8.co` that point to a Genshin Impact article are accepted. Use the **version release-date article**, not a character guide, weapon guide, or general news page.

### Choose an output file

Use `-o` / `--output` to specify the output file:

```bash
python genshin_game8_scraper.py "GAME8_ARTICLE_URL" --output "genshin-update.txt"
```

### Choose an output directory

Use `--output-dir` to save the generated file in a specific folder. The file is named after the detected version (for example, `6.3.txt`):

```bash
python genshin_game8_scraper.py "GAME8_ARTICLE_URL" --output-dir "./output"
```

If neither option is supplied, the script saves the generated `<version>.txt` file in the same directory as `genshin_game8_scraper.py`.

## Output contents

The generated text follows this section order:

1. Version name and codename (when detected).
2. Release date.
3. Character Event Wish banners.
4. Chronicled Wish Banner.
5. New characters.
6. New weapons.
7. Free / event-reward weapon.
8. New forgeable weapons.
9. New Archon Quests.
10. New Story Quests.
11. New World Quests (currently supports the Witch's Homework heading).
12. New bosses.
13. New map areas.
14. Miliastra Wonderland content.
15. New features.
16. New skins.
17. New events.
18. Optimizations and patch notes.
19. Developer Discussion.

The output uses the article's wording where possible. Character entries currently contain names only; the script does not infer character element, weapon type, or gender from external sources.

## Extraction notes and limitations

- **Source scope:** The scraper reads the Game8 article body selected by `.archive-style-wrapper`. If Game8 changes its page structure or CSS selectors, extraction may need an update.
- **Release date:** Uses the first date found in the article's Release Date section.
- **Banners:** Reads phase headings when available, or falls back to the newer phase table format. Start and end dates are emitted only when at least two distinct dates are found.
- **Chronicled Wish:** Reads character and weapon names from the Chronicled Wish table. A small set of known weapon names and weapon types / signature owners is handled explicitly; unknown weapon metadata is not guessed.
- **Characters:** Only names marked as new in the article's Summary table are included.
- **Quests, bosses, map, events, and optimizations:** Extraction depends on the section headings and table structure currently used by Game8.
- **Fixed template placeholders:** New forgeable weapons, new features, new skins, and Developer Discussion currently output `NONE`; these sections are present in the output template but are not dynamically scraped yet.
- **Missing information:** `NONE` means the expected data was not found by the current parser. It does not necessarily mean the game update has no content in that category.
- **No external enrichment:** The script does not query HoYoverse APIs or other databases to fill gaps.

## Error handling

The script reports a readable error when:

- The URL is not an HTTP(S) Game8 URL.
- The URL is not under the Genshin Impact game path.
- The article body cannot be found.
- The page does not look like a Genshin Impact release-date article.
- The request fails or the page cannot be processed.

When a URL is supplied as a command-line argument, the script exits instead of repeatedly prompting:

- Exit code `0`: successful extraction.
- Exit code `1`: request or processing failure.
- Exit code `2`: invalid or unsupported URL / article.

## Project structure

```text
genshin-update-announcement-scrapper/
├── genshin_game8_scraper.py
├── requirements.txt
├── run.bat
└── README.md
```

Generated `.txt` files are created at runtime and are not part of the source code.

## Special Thanks

Special thanks to:

- **[Game8](https://game8.co/)** — For providing Genshin Impact update articles and reference information used as the primary source for this scraper.
- **[HoYoverse](https://www.hoyoverse.com/)** — For developing and maintaining Genshin Impact, and for the official game announcements and update information.

And thanks to the Genshin Impact community for keeping the game and its information accessible to everyone.

---

*This project is an unofficial, community-made tool and is not affiliated with, endorsed by, or associated with Game8 or HoYoverse.*

## License

No license file is currently included in this repository. Unless a license is added, the source code remains subject to the default copyright rules; please contact the repository owner before redistributing or reusing it.
