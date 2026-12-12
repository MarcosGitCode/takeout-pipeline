"""Step 2 - merge the <Year>/ folders of every batch into one Unified_Library.

Files are MOVED (never overwritten). On a name clash the incoming file gets a
_1, _2... suffix. With --dedupe, a clash with byte-identical content is moved to
<base>/_duplicates/ instead (still not deleted) so you can review and delete it.

Usage:
    python batch_consolidator.py --base "D:\\takeouts"
    python batch_consolidator.py --base "D:\\takeouts" --dedupe --dry-run
"""
import argparse
import os
import sys
from collections import Counter

from common import (YEAR_RE, find_batches, log, print_summary, remove_empty_dirs,
                    safe_move, same_content, setup_logging)

UNKNOWN_YEAR_FOLDERS = {"Outros_Anos", "Unknown_Years", "Unsorted"}


def merge_folder(src, dst, ctx):
    """Recursively move the contents of src into dst."""
    for item in sorted(os.listdir(src)):
        s_path = os.path.join(src, item)
        d_path = os.path.join(dst, item)
        if os.path.isdir(s_path):
            merge_folder(s_path, d_path, ctx)
            continue
        try:
            if ctx["dedupe"] and os.path.exists(d_path) and same_content(s_path, d_path):
                rel = os.path.relpath(d_path, ctx["output"])
                safe_move(s_path, os.path.join(ctx["dupes"], rel), ctx["dry_run"])
                ctx["stats"]["duplicates_set_aside"] += 1
                log.debug("Duplicate set aside: %s", s_path)
            else:
                safe_move(s_path, d_path, ctx["dry_run"])
                ctx["stats"]["files_moved"] += 1
        except Exception as exc:
            ctx["stats"]["errors"] += 1
            log.error("FAILED to move %s: %s", s_path, exc)


def consolidate(base, dry_run=False, dedupe=False):
    stats = Counter()
    output = os.path.join(base, "Unified_Library")
    ctx = {"output": output, "dupes": os.path.join(base, "_duplicates"),
           "dedupe": dedupe, "dry_run": dry_run, "stats": stats}
    batch_dirs = set()

    for batch, photos in find_batches(base):
        batch_dirs.add(os.path.join(base, batch))
        log.info("Batch %s: %s", batch, photos)
        for folder_name in sorted(os.listdir(photos)):
            folder_path = os.path.join(photos, folder_name)
            if not os.path.isdir(folder_path):
                continue
            if YEAR_RE.match(folder_name):
                log.info("  merging year %s", folder_name)
                merge_folder(folder_path, os.path.join(output, folder_name), ctx)
                stats["year_folders_merged"] += 1
            elif folder_name in UNKNOWN_YEAR_FOLDERS:
                log.info("  merging '%s' -> Unknown_Years", folder_name)
                merge_folder(folder_path, os.path.join(output, "Unknown_Years"), ctx)
            elif folder_name != "JSON_Files":
                stats["other_folders_left_for_cleanup"] += 1
                log.warning("  not a year folder, left in place: %s "
                            "(step 3 will move its contents to _leftovers/)", folder_path)

    for batch_dir in batch_dirs:
        stats["empty_dirs_removed"] += remove_empty_dirs(batch_dir, dry_run=dry_run)
    print_summary("Consolidation summary", stats)
    return stats


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", required=True, help="project folder holding the numeric batch folders")
    parser.add_argument("--dedupe", action="store_true",
                        help="set aside byte-identical duplicates in _duplicates/ (not deleted)")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--log-dir", default="logs")
    args = parser.parse_args(argv)

    if not os.path.isdir(args.base):
        parser.error(f"not a folder: {args.base}")
    setup_logging("batch_consolidator", args.log_dir)
    stats = consolidate(args.base, args.dry_run, args.dedupe)
    if stats["errors"]:
        log.error("\nSome files could NOT be moved. Fix the errors above and re-run "
                  "this step before running the cleanup.")
        return 1
    log.info("\nDone. Next: python pipeline_cleanup.py --base \"%s\"", args.base)
    return 0


if __name__ == "__main__":
    sys.exit(main())
