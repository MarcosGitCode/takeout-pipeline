"""Step 3 - collect the leftover JSON sidecars and tidy the batch folders.

NOTHING is deleted except empty folders:
  * *.json files   -> <base>/Unified_JSON_Backup/   (name clashes get _1, _2...)
  * anything else  -> <base>/_leftovers/<batch>/... (review these, then delete by hand)

Usage:
    python pipeline_cleanup.py --base "D:\\takeouts"
    python pipeline_cleanup.py --base "D:\\takeouts" --dry-run
"""
import argparse
import os
import sys
from collections import Counter

from common import log, print_summary, remove_empty_dirs, safe_move, setup_logging


def cleanup(base, dry_run=False):
    stats = Counter()
    json_backup = os.path.join(base, "Unified_JSON_Backup")
    leftovers = os.path.join(base, "_leftovers")

    for entry in sorted(os.listdir(base)):
        batch_dir = os.path.join(base, entry)
        if not (os.path.isdir(batch_dir) and entry.isdigit()):
            continue
        log.info("Cleaning batch %s", entry)
        for root, _, files in os.walk(batch_dir):
            for name in files:
                path = os.path.join(root, name)
                try:
                    if name.lower().endswith(".json"):
                        safe_move(path, os.path.join(json_backup, name), dry_run)
                        stats["json_backed_up"] += 1
                    else:
                        rel = os.path.relpath(path, base)
                        safe_move(path, os.path.join(leftovers, rel), dry_run)
                        stats["files_moved_to_leftovers"] += 1
                        log.warning("Leftover kept: %s", rel)
                except Exception as exc:
                    stats["errors"] += 1
                    log.error("FAILED to move %s: %s", path, exc)

        stats["empty_dirs_removed"] += remove_empty_dirs(batch_dir, dry_run=dry_run)
        if not dry_run and os.path.isdir(batch_dir) and not os.listdir(batch_dir):
            os.rmdir(batch_dir)
            stats["empty_dirs_removed"] += 1

    print_summary("Cleanup summary", stats)
    return stats


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", required=True, help="project folder holding the numeric batch folders")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--log-dir", default="logs")
    args = parser.parse_args(argv)

    if not os.path.isdir(args.base):
        parser.error(f"not a folder: {args.base}")
    setup_logging("pipeline_cleanup", args.log_dir)
    stats = cleanup(args.base, args.dry_run)
    if stats["files_moved_to_leftovers"]:
        log.warning("\n%d non-JSON file(s) were moved to _leftovers/ for you to review "
                    "(nothing was deleted).", stats["files_moved_to_leftovers"])
    return 1 if stats["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
