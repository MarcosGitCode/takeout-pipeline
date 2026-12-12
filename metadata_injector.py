"""Step 1 - restore dates from Google Takeout JSON sidecars and pre-sort media.

For every JSON sidecar it finds the matching media file, fixes the file
timestamps (and the JPEG EXIF date when missing), and moves the media into
<Year>/<Source>/. Media WITHOUT a sidecar is also sorted (by folder year or
file date), so nothing is left behind for the later steps.

Usage:
    python metadata_injector.py --path "D:\\takeouts\\12\\Takeout\\Google Fotos"
    python metadata_injector.py --base "D:\\takeouts"          # every numeric batch
    python metadata_injector.py --base "D:\\takeouts" --dry-run  # preview only
"""
import argparse
import datetime
import json
import os
import re
import sys
from collections import Counter

try:
    import piexif
except ImportError:  # EXIF writing is skipped (and reported) without it
    piexif = None

try:  # Windows only: lets us also set the *creation* time
    import pywintypes
    import win32con
    import win32file
except ImportError:
    win32file = None

from common import (YEAR_RE, find_batches, log, print_summary, remove_empty_dirs,
                    safe_move, sanitize_name, setup_logging)

JSON_DIR_NAME = "JSON_Files"
SUPPLEMENTAL = "supplemental-metadata"
YEAR_IN_NAME_RE = re.compile(r"(?<!\d)(\d{4})(?!\d)")
MEDIA_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".heif", ".bmp", ".tif", ".tiff",
    ".dng", ".raw", ".arw", ".cr2", ".nef", ".orf", ".rw2",
    ".mp4", ".mov", ".m4v", ".3gp", ".avi", ".mkv", ".wmv", ".mpg", ".mpeg", ".mts", ".webm",
}
DUP_RE = re.compile(r"^(.*)(\.[^./\\]+)\((\d+)\)$")  # photo.jpg(1)  ->  photo(1).jpg


# ---------------------------------------------------------------- helpers

def deep_get(data, *keys):
    for key in keys:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def discover_source_folder(data, filename):
    """Pick the origin folder (Camera, WhatsApp, ...) from JSON data, then filename."""
    folder = deep_get(data, "googlePhotosOrigin", "mobileUpload", "deviceFolder", "localFolderName")
    if folder:
        return sanitize_name(folder)

    app = (deep_get(data, "appSource", "androidPackageName")
           or deep_get(data, "appSource", "packageName") or "").lower()
    if "camera" in app:
        return "Camera"
    if "whatsapp" in app:
        return "WhatsApp"
    if "instagram" in app:
        return "Instagram"
    if app:
        return sanitize_name(app.split(".")[-1].capitalize())

    name = filename.lower()
    if name.startswith(("screenshot", "screen-")):
        return "Screenshots"
    if name.startswith(("img_", "pxl_", "vid_", "dsc_")):
        return "Camera"
    if name.split(".")[0].isdigit():
        return "Downloads"
    return "Others"


def json_base_name(json_name):
    """'IMG_1.jpg.supplemental-metad.json' -> 'IMG_1.jpg' (handles truncated suffixes)."""
    stem = json_name[:-5] if json_name.lower().endswith(".json") else json_name
    idx = stem.rfind(".")
    if idx > 0:
        tail = stem[idx + 1:].lower()
        if tail and SUPPLEMENTAL.startswith(tail):
            stem = stem[:idx]
    return stem


def find_matching_media(media_names, json_name, title):
    """Return the media filename (from `media_names`) that belongs to this sidecar."""
    base = json_base_name(json_name)
    candidates = [base]
    dup = DUP_RE.match(base)
    if dup:  # Takeout writes 'a.jpg(1).json' for the file 'a(1).jpg'
        candidates.append(f"{dup.group(1)}({dup.group(3)}){dup.group(2)}")
    elif title:  # never use the shared title for numbered duplicates
        candidates.append(title)

    for name in candidates:
        if name in media_names:
            return name

    # Google truncates long names: accept a unique prefix match, but only at a
    # real extension boundary ('IMG_1' must NOT match 'IMG_10.jpg') or when the
    # name is long enough to have been truncated.
    if base:
        prefixed = [n for n in media_names if n.startswith(base)]
        if len(prefixed) == 1:
            rest = prefixed[0][len(base):]
            if rest.startswith(".") or len(base) >= 40:
                return prefixed[0]
    return None


def year_from_folder_name(name):
    match = YEAR_IN_NAME_RE.search(name or "")
    if match and 1970 <= int(match.group(1)) <= 2100:
        return match.group(1)
    return None


def set_file_times(path, timestamp):
    ts = int(timestamp)
    os.utime(path, (ts, ts))
    if win32file is None:
        return
    handle = win32file.CreateFile(
        path, win32con.GENERIC_WRITE,
        win32con.FILE_SHARE_READ | win32con.FILE_SHARE_WRITE,
        None, win32con.OPEN_EXISTING, win32con.FILE_ATTRIBUTE_NORMAL, None)
    try:
        win_time = pywintypes.Time(ts)
        win32file.SetFileTime(handle, win_time, win_time, win_time)
    finally:
        handle.close()


def fill_missing_exif_date(path, timestamp):
    """Write the capture date to a JPEG only if it has none. Returns True if written."""
    exif = piexif.load(path)
    if exif.get("Exif", {}).get(piexif.ExifIFD.DateTimeOriginal):
        return False  # keep the camera's own date
    stamp = datetime.datetime.fromtimestamp(int(timestamp)).strftime("%Y:%m:%d %H:%M:%S")
    exif["0th"][piexif.ImageIFD.DateTime] = stamp
    exif["Exif"][piexif.ExifIFD.DateTimeOriginal] = stamp
    exif["Exif"][piexif.ExifIFD.DateTimeDigitized] = stamp
    piexif.insert(piexif.dump(exif), path)
    return True


# ------------------------------------------------------------------ passes

def process_sidecars(photos_path, json_dir, dry_run, stats):
    snapshot = []
    for root, dirs, files in os.walk(photos_path):
        dirs[:] = [d for d in dirs if d != JSON_DIR_NAME]
        snapshot.append((root, files))

    for root, files in snapshot:
        media_names = {f for f in files if not f.lower().endswith(".json")}
        rel = os.path.relpath(root, photos_path)
        folder_year = None if rel == "." else year_from_folder_name(rel.split(os.sep)[0])

        for jname in sorted(f for f in files if f.lower().endswith(".json")):
            json_path = os.path.join(root, jname)
            try:
                with open(json_path, "r", encoding="utf-8") as handle:
                    metadata = json.load(handle)
            except (OSError, ValueError) as exc:
                stats["json_unreadable"] += 1
                log.warning("Unreadable JSON left in place: %s (%s)", json_path, exc)
                continue

            timestamp = deep_get(metadata, "photoTakenTime", "timestamp")
            if not timestamp:
                stats["json_without_date"] += 1
                move_json(json_path, json_dir, dry_run, stats)
                continue

            media_name = find_matching_media(media_names, jname, metadata.get("title"))
            if not media_name:
                # Leave the JSON where it is so a later run can retry.
                stats["json_without_media"] += 1
                log.debug("No media found for %s", json_path)
                continue

            media_path = os.path.join(root, media_name)
            try:
                if not dry_run:
                    # EXIF first: rewriting the file would reset the timestamps.
                    if media_name.lower().endswith((".jpg", ".jpeg")):
                        if piexif is None:
                            stats["exif_skipped_no_piexif"] += 1
                        else:
                            try:
                                if fill_missing_exif_date(media_path, timestamp):
                                    stats["exif_written"] += 1
                                else:
                                    stats["exif_already_present"] += 1
                            except Exception as exc:  # corrupt/odd EXIF: not fatal
                                stats["exif_failed"] += 1
                                log.warning("EXIF skipped for %s: %s", media_path, exc)
                    set_file_times(media_path, timestamp)

                year = folder_year or str(datetime.datetime.fromtimestamp(int(timestamp)).year)
                source = discover_source_folder(metadata, media_name)
                dest = os.path.join(photos_path, year, source, media_name)
                if os.path.abspath(dest) != os.path.abspath(media_path):
                    final = safe_move(media_path, dest, dry_run)
                    log.info("%s -> %s/%s", media_name, year, source)
                    log.debug("   %s", final)
                    stats["media_moved"] += 1
                else:
                    stats["media_already_sorted"] += 1
                media_names.discard(media_name)
                move_json(json_path, json_dir, dry_run, stats)
            except Exception as exc:
                stats["errors"] += 1
                log.error("FAILED %s: %s", media_path, exc)


def move_json(json_path, json_dir, dry_run, stats):
    try:
        safe_move(json_path, os.path.join(json_dir, os.path.basename(json_path)), dry_run)
        stats["json_archived"] += 1
    except Exception as exc:
        stats["errors"] += 1
        log.error("FAILED to archive JSON %s: %s", json_path, exc)


def sort_orphan_media(photos_path, dry_run, stats):
    """Sort media that has no sidecar, so it never gets stranded in a raw folder."""
    snapshot = []
    for root, dirs, files in os.walk(photos_path):
        dirs[:] = [d for d in dirs if d != JSON_DIR_NAME]
        snapshot.append((root, files))

    for root, files in snapshot:
        rel = os.path.relpath(root, photos_path)
        parts = [] if rel == "." else rel.split(os.sep)
        if len(parts) >= 2 and YEAR_RE.match(parts[0]):
            continue  # already in <Year>/<Source>/
        top = parts[0] if parts else ""
        folder_year = year_from_folder_name(top)

        for name in files:
            if os.path.splitext(name)[1].lower() not in MEDIA_EXTENSIONS:
                continue  # not media (json, txt, html...): step 3 sets it aside, never deletes
            src = os.path.join(root, name)
            try:
                year = folder_year or str(
                    datetime.datetime.fromtimestamp(os.path.getmtime(src)).year)
                if top and not folder_year:
                    source = sanitize_name(top)  # album name
                else:
                    source = discover_source_folder({}, name)
                safe_move(src, os.path.join(photos_path, year, source, name), dry_run)
                stats["orphan_media_sorted"] += 1
                log.info("(no JSON) %s -> %s/%s", name, year, source)
            except Exception as exc:
                stats["errors"] += 1
                log.error("FAILED orphan %s: %s", src, exc)


def process_folder(photos_path, dry_run=False):
    stats = Counter()
    json_dir = os.path.join(photos_path, JSON_DIR_NAME)
    log.info("\nProcessing: %s%s", photos_path, "  [DRY RUN]" if dry_run else "")
    process_sidecars(photos_path, json_dir, dry_run, stats)
    sort_orphan_media(photos_path, dry_run, stats)
    stats["empty_dirs_removed"] = remove_empty_dirs(photos_path, protect=[json_dir], dry_run=dry_run)
    print_summary(f"Summary: {photos_path}", stats)
    return stats


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--path", help="one extracted 'Google Fotos'/'Google Photos' folder")
    parser.add_argument("--base", help="project folder with numeric batch folders (12, 123, ...)")
    parser.add_argument("--dry-run", action="store_true", help="show what would happen, change nothing")
    parser.add_argument("--log-dir", default="logs")
    args = parser.parse_args(argv)

    if bool(args.path) == bool(args.base):
        parser.error("give exactly one of --path or --base")
    if piexif is None:
        print("WARNING: 'piexif' is not installed - JPEG EXIF dates will not be written "
              "(pip install piexif).")
    setup_logging("metadata_injector", args.log_dir)

    folders = [args.path] if args.path else [p for _, p in find_batches(args.base)]
    if not folders:
        log.error("No batch folders (<base>/<number>/Takeout/Google Fotos) found.")
        return 1
    failures = 0
    for folder in folders:
        if not os.path.isdir(folder):
            log.error("Not a folder: %s", folder)
            return 1
        failures += process_folder(folder, args.dry_run)["errors"]
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
