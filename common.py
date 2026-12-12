"""Shared helpers for the takeout-pipeline scripts.

Design rules every script follows:
  * Nothing is ever deleted except *empty* directories.
  * Nothing is ever overwritten: name clashes get a numeric suffix.
  * Every failure is logged and counted, never silently swallowed.
  * Every script supports --dry-run.
"""
import hashlib
import logging
import os
import re
import shutil
import sys
from datetime import datetime

YEAR_RE = re.compile(r"^\d{4}$")
_INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

log = logging.getLogger("takeout")


def setup_logging(script_name, log_dir="logs"):
    """Log INFO to the console and everything (DEBUG) to logs/<script>_<time>.log."""
    log.handlers.clear()
    log.setLevel(logging.DEBUG)
    log.propagate = False

    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.INFO)
    console.setFormatter(logging.Formatter("%(message)s"))
    log.addHandler(console)

    os.makedirs(log_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = os.path.join(log_dir, f"{script_name}_{stamp}.log")
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(file_handler)
    log.info("Log file: %s", os.path.abspath(log_file))
    return log_file


def sanitize_name(name, default="Others"):
    """Make a string safe to use as a Windows/Linux folder name."""
    cleaned = _INVALID_CHARS.sub("_", str(name or "")).strip(" .")
    return cleaned or default


def unique_path(path):
    """Return `path`, or `path` with _1, _2... before the extension if it exists."""
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    counter = 1
    while os.path.exists(f"{base}_{counter}{ext}"):
        counter += 1
    return f"{base}_{counter}{ext}"


def safe_move(src, dst, dry_run=False):
    """Move src to dst without ever overwriting. Returns the final destination.

    Raises on failure so the caller can log/count it (no silent errors).
    """
    final = unique_path(dst)
    if dry_run:
        return final
    os.makedirs(os.path.dirname(final), exist_ok=True)
    shutil.move(src, final)
    return final


def file_sha1(path, chunk=1 << 20):
    digest = hashlib.sha1()
    with open(path, "rb") as handle:
        while True:
            block = handle.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def same_content(a, b):
    """True when both files have identical bytes (size first, then SHA-1)."""
    try:
        if os.path.getsize(a) != os.path.getsize(b):
            return False
        return file_sha1(a) == file_sha1(b)
    except OSError:
        return False


def remove_empty_dirs(root, protect=(), dry_run=False):
    """Remove empty directories under `root` (never non-empty ones). Returns count."""
    if dry_run:
        return 0
    removed = 0
    protect = {os.path.abspath(p) for p in protect}
    for current, dirs, _ in os.walk(root, topdown=False):
        for name in dirs:
            path = os.path.join(current, name)
            if os.path.abspath(path) in protect:
                continue
            try:
                if not os.listdir(path):
                    os.rmdir(path)
                    removed += 1
            except OSError as exc:
                log.debug("Could not remove empty dir %s: %s", path, exc)
    return removed


def find_batches(base):
    """Yield (batch_name, photos_dir) for every numeric batch folder under base."""
    for entry in sorted(os.listdir(base)):
        entry_path = os.path.join(base, entry)
        if not (os.path.isdir(entry_path) and entry.isdigit()):
            continue
        for sub in ("Google Fotos", "Google Photos"):
            photos = os.path.join(entry_path, "Takeout", sub)
            if os.path.isdir(photos):
                yield entry, photos


def print_summary(title, stats):
    log.info("\n===== %s =====", title)
    for key in sorted(stats):
        log.info("  %-28s %d", key, stats[key])
