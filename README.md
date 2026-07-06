# 📸 takeout-pipeline

A robust, multi-account Python pipeline designed to fix metadata, merge batches, and organize massive Google Photos Takeout exports (engineered for 300GB+ libraries) into a clean, chronological directory structure.

---

# 🚀 Usage

The pipeline is split into 3 automated, non-destructive steps. Just configure the paths inside each script before running.

## Step 1 — Metadata & Origin Injection (`metadata_injector.py`)

Run this script for each of your extracted batch folders (e.g., your `12`, `123`, `1234` folders). It scans the folder, matches media with truncated JSON sidecars, fixes file attributes, and pre-sorts everything.

**What it does:**

- Restores Windows file timestamps.
- Updates internal JPEG EXIF headers.
- Intelligently pre-sorts media into `Year/Source_Folder` formats based on its original device/app context.
- Automatically rescues hidden JSON files from the backup folder before scanning if the script is executed again.

### Configure

```python
# Inside metadata_injector.py
PHOTOS_PATH = r"path/to/your/batch/Google Fotos"
```

### Run

```bash
python metadata_injector.py
```

---

## Step 2 — Batch Consolidation (`batch_consolidator.py`)

After processing every Takeout batch with Step 1, run the consolidator from your project root.

**What it does:**

- Scans every numeric batch folder (`12`, `123`, `1234`, etc.).
- Collects the organized year folders.
- Merges everything into a single `Unified_Library` directory.

**Safe collision handling**

If two different batches contain files with the same name in the same destination folder, the script automatically renames the incoming file using numeric suffixes (`_1`, `_2`, ...) to prevent overwriting.

### Configure

```python
# Inside batch_consolidator.py
BASE_PATH = r"path/to/your/main/project/folder"
```

### Run

```bash
python batch_consolidator.py
```

---

## Step 3 — Final Cleanup (`pipeline_cleanup.py`)

Run this script after the consolidation is complete.

**What it does:**

- Collects every remaining `.json` sidecar file into a single `Unified_JSON_Backup` folder.
- Removes the now-empty batch folders.
- Cleans the workspace while preserving all media.

**Safety shield**

Directories containing any non-JSON files are automatically skipped, ensuring no media is ever deleted.

### Configure

```python
# Inside pipeline_cleanup.py
BASE_PATH = r"path/to/your/main/project/folder"
```

### Run

```bash
python pipeline_cleanup.py
```

---

# 📁 Final Output Structure

After the pipeline completes, your Google Photos Takeout folders become a single organized archive:

```text
google fotos unificador/
├── Unified_Library/
│   ├── 2011/
│   │   └── Pictures/
│   ├── 2021/
│   │   ├── Camera/
│   │   ├── Instagram/
│   │   └── WhatsApp Images/
│   └── 2026/
│       └── Camera/
├── Unified_JSON_Backup/
└── ...
```

---

# 🧠 Features

- **Truncated Filename Matching** — Matches media files with JSON sidecars even when Google truncates filenames (including `.supplemental-metadata.json` files).
- **Dynamic Source Detection** — Uses original folder names, `appSource.packageName`, and filename patterns (`IMG_*`, `Screenshot-*`, WhatsApp exports, social media layouts, etc.) to automatically classify media into folders such as `Camera`, `Downloads`, `Pictures`, `Instagram`, or `WhatsApp Images`.
- **EXIF Recovery & Protection** — Restores internal JPEG timestamps whenever possible while safely skipping media formats that don't support EXIF without interrupting execution.
- **Windows Timestamp Restoration** — Updates file creation and modification dates using the metadata contained in Google Takeout JSON sidecars.
- **Automatic JSON Rescue** — Restores previously archived JSON files before rescanning, making the pipeline safely re-runnable.
- **Collision-Proof Consolidation** — Prevents overwriting by automatically renaming duplicate filenames during batch merging.
- **Non-Destructive Workflow** — Original media is never overwritten or deleted during processing.
- **Large Library Ready** — Designed for very large Google Photos libraries (300 GB+), including multiple Takeout exports from different Google accounts.