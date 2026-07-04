# 📸 takeout-pipeline

A robust two-step Python pipeline for fixing metadata and organizing massive Google Photos Takeout exports into a clean, chronological directory structure.

---

# 🚀 Usage

## Step 1 — Metadata & Origin Injection (`metadata_injector.py`)

This script:

- Matches media files with their JSON sidecars
- Restores file timestamps
- Updates internal JPEG EXIF metadata
- Pre-sorts media into source folders based on origin

### Configure

Edit the path inside `metadata_injector.py`:

```python
PHOTOS_PATH = r"C:\path\to\your\takeout\folder"
```

### Run

```bash
python metadata_injector.py
```

> **Note**
>
> The script includes **Auto-JSON Rescue**, which automatically restores previously hidden JSON sidecar files from the backup folder when re-running the pipeline.

---

## Step 2 — Interactive Organization (`media_organizer.py`)

This script:

- Processes the folders created in Step 1
- Groups media by year
- Lets you map source folders into organized destination categories through an interactive terminal menu

### Configure

Edit the same path inside `media_organizer.py`:

```python
PHOTOS_PATH = r"C:\path\to\your\takeout\folder"
```

### Run

```bash
python media_organizer.py
```

### Example

```text
📅 YEAR: 2025
👉 Source found: 'Quick Share'

   [1] Camera
   [2] Pictures
   [3] Edited
   [4] Downloads
   [5] WhatsApp

Select target folder index: 2
```

---

# 📁 Final Output

```text
Takeout/
├── 2025/
│   ├── Camera/
│   └── Pictures/        ← Mapped from "Quick Share"
├── 2026/
│   └── Camera/
└── ...
```

> **Note**
>
> Empty source directories are automatically removed after all files have been moved.

---

# 🧠 Features & Edge Cases

### ✅ Truncated Filename Matching

Correctly pairs media with JSON sidecars even when Google truncates filenames, such as:

```text
photo.jpg
photo.jpg.supplemental-metadata.json
```

---

### ✅ Dynamic Source Detection

When folder metadata is unavailable, the script intelligently determines the media origin by inspecting:

- `appSource.packageName`
- Filename patterns (`IMG_*`, `Screenshot-*`, numeric filenames, etc.)

This allows files to be categorized into folders such as:

- Camera
- Downloads
- WhatsApp
- Pictures

instead of being left uncategorized.

---

### ✅ EXIF Recovery & Protection

- Normalizes JPEG EXIF timestamps
- Gracefully skips files with corrupted or stripped EXIF data
- Continues processing without interruption

---

### ✅ Safe Collision Handling

Prevents accidental overwrites by safely handling duplicate filenames during file moves.

---

# 🎯 Result

After both steps, your Google Photos Takeout becomes a clean, chronological archive organized by year and source, with restored metadata and preserved timestamps.