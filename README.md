# 📸 takeout-pipeline

A multi-account Python pipeline that fixes metadata, merges batches and organizes massive Google Photos Takeout exports (built for 300GB+ libraries) into a clean `Year/Source` structure.

**Safety guarantees (covered by `tests/`)**

- Nothing is ever deleted except **empty folders**.
- Nothing is ever overwritten: name clashes get `_1`, `_2`, ... suffixes.
- Every failure is logged (`logs/`) and counted in a summary; no silent errors.
- Every step has `--dry-run` to preview exactly what would happen.

> Requires Python 3.8+. Setting the file *creation* time needs Windows (`pywin32`); on other systems only the modified time is set.

## Setup

```bash
pip install -r requirements.txt
```

Extract each Takeout export into its own numeric folder under one project folder:

```text
D:\takeouts\
├── 12\Takeout\Google Fotos\...
├── 123\Takeout\Google Fotos\...
└── 1234\Takeout\Google Fotos\...
```

(`Google Photos` instead of `Google Fotos` is also detected.)

## Usage

Run each step first with `--dry-run`, check the log, then run it for real.

### Step 1 — Metadata & sorting (`metadata_injector.py`)

```bash
python metadata_injector.py --base "D:\takeouts" --dry-run
python metadata_injector.py --base "D:\takeouts"
# or a single batch:
python metadata_injector.py --path "D:\takeouts\12\Takeout\Google Fotos"
```

- Matches each media file with its JSON sidecar (including truncated names, `.supplemental-metadata.json`, and `(1)` duplicates).
- Sets file modified/creation times from `photoTakenTime`.
- Writes the EXIF date of JPEGs **only when the JPEG has none** (the camera's own date is kept).
- Moves media to `Year/Source` (`Camera`, `WhatsApp`, `Instagram`, `Screenshots`, `Downloads`, ... from the JSON, falling back to the file name).
- Media **without** a sidecar is sorted too (year from the folder name, else the file date; album folders keep their name as the source).
- Processed JSONs are archived in `JSON_Files/`. JSONs whose media was not found stay in place, so re-running is safe and retries them.

### Step 2 — Batch consolidation (`batch_consolidator.py`)

```bash
python batch_consolidator.py --base "D:\takeouts" --dry-run
python batch_consolidator.py --base "D:\takeouts"
python batch_consolidator.py --base "D:\takeouts" --dedupe   # optional
```

Merges every batch's year folders into `Unified_Library/`. Clashing names get `_1`, `_2`, ... . With `--dedupe`, byte-identical duplicates (same name, same SHA-1) are moved to `_duplicates/` for you to review. If any file fails to move, the script exits with an error: fix it and re-run before step 3.

### Step 3 — Cleanup (`pipeline_cleanup.py`)

```bash
python pipeline_cleanup.py --base "D:\takeouts" --dry-run
python pipeline_cleanup.py --base "D:\takeouts"
```

- Every remaining `.json` → `Unified_JSON_Backup/`.
- Any other file still in a batch folder → `_leftovers/` (review it; nothing is deleted).
- Empty batch folders are removed.

## Final structure

```text
D:\takeouts\
├── Unified_Library\
│   ├── 2011\Pictures\
│   ├── 2021\Camera\  Instagram\  WhatsApp\
│   └── 2026\Camera\
├── Unified_JSON_Backup\
├── _duplicates\     (only with --dedupe)
└── _leftovers\      (only if something was left over)
```

## Tests

```bash
pip install pytest pillow
python -m pytest tests
```
