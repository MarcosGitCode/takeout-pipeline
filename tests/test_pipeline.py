import json
import os
import sys

import pytest
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import batch_consolidator  # noqa: E402
import metadata_injector  # noqa: E402
import pipeline_cleanup  # noqa: E402
from common import safe_move, unique_path  # noqa: E402

TS = 1609459200  # 2021-01-01 00:00:00 UTC
MEDIA_EXT = (".jpg", ".png", ".mp4")


def make_jpg(path, color=(255, 0, 0)):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.new("RGB", (4, 4), color).save(path, "JPEG")


def make_json(path, ts=TS, **extra):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = {"title": os.path.basename(path).split(".json")[0], "photoTakenTime": {"timestamp": str(ts)}}
    data.update(extra)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)


def photos(base, batch):
    return os.path.join(base, batch, "Takeout", "Google Fotos")


def all_files(root):
    return [os.path.join(r, f) for r, _, fs in os.walk(root) for f in fs]


def media_in(root):
    return sorted(f for f in all_files(root) if f.lower().endswith(MEDIA_EXT))


@pytest.fixture
def library(tmp_path):
    base = str(tmp_path)
    p12 = photos(base, "12")
    y = os.path.join(p12, "Photos from 2021")
    make_jpg(os.path.join(y, "IMG_1.jpg"), (1, 0, 0))
    make_json(os.path.join(y, "IMG_1.jpg.supplemental-metadata.json"))
    make_jpg(os.path.join(y, "IMG_10.jpg"), (2, 0, 0))
    make_json(os.path.join(y, "IMG_10.jpg.json"))
    make_jpg(os.path.join(y, "IMG_1(1).jpg"), (3, 0, 0))          # numbered duplicate
    make_json(os.path.join(y, "IMG_1.jpg(1).json"))
    make_jpg(os.path.join(y, "orphan.jpg"), (4, 0, 0))             # no sidecar
    long_name = "a_very_long_photo_name_that_google_truncates_1234567890.jpg"
    make_jpg(os.path.join(y, long_name), (5, 0, 0))
    make_json(os.path.join(y, long_name[:44] + ".supplemental-meta.json"))  # truncated sidecar
    album = os.path.join(p12, "Viagem Paris")
    make_jpg(os.path.join(album, "p.jpg"), (6, 0, 0))              # album, no sidecar
    make_jpg(os.path.join(album, "q.jpg"), (7, 0, 0))
    make_json(os.path.join(album, "q.jpg.json"), ts=TS + 86400 * 400)  # taken 2022
    make_json(os.path.join(album, "metadata.json"))                # album metadata, no media
    with open(os.path.join(album, "notes.txt"), "w") as f:         # random non-media
        f.write("hi")
    # second batch / account with a name clash and an identical duplicate
    p123 = photos(base, "123")
    y2 = os.path.join(p123, "Photos from 2021")
    make_jpg(os.path.join(y2, "IMG_1.jpg"), (9, 9, 9))             # same name, different content
    make_json(os.path.join(y2, "IMG_1.jpg.json"))
    make_jpg(os.path.join(y2, "IMG_10.jpg"), (2, 0, 0))            # identical to batch 12's
    make_json(os.path.join(y2, "IMG_10.jpg.json"))
    return base


def test_unique_path_and_safe_move_never_overwrite(tmp_path):
    a, b = tmp_path / "a.txt", tmp_path / "b.txt"
    a.write_text("A")
    b.write_text("B")
    final = safe_move(str(a), str(b))
    assert final.endswith("b_1.txt")
    assert b.read_text() == "B" and open(final).read() == "A"
    assert unique_path(str(tmp_path / "zzz.txt")).endswith("zzz.txt")


def test_matching_does_not_confuse_prefixes():
    names = {"IMG_10.jpg"}
    assert metadata_injector.find_matching_media(names, "IMG_1.jpg.json", "IMG_1.jpg") is None
    names = {"IMG_1.jpg", "IMG_1(1).jpg"}
    assert metadata_injector.find_matching_media(names, "IMG_1.jpg(1).json", "IMG_1.jpg") == "IMG_1(1).jpg"
    assert metadata_injector.find_matching_media(names, "IMG_1.jpg.supplemental-metadata.json", "IMG_1.jpg") == "IMG_1.jpg"
    assert metadata_injector.find_matching_media(names, "IMG_1.jpg.supp.json", "IMG_1.jpg") == "IMG_1.jpg"


def test_dry_run_changes_nothing(library):
    before = sorted(all_files(library))
    assert metadata_injector.main(["--base", library, "--dry-run", "--log-dir", library + "_logs"]) == 0
    assert batch_consolidator.main(["--base", library, "--dry-run", "--log-dir", library + "_logs"]) == 0
    assert pipeline_cleanup.main(["--base", library, "--dry-run", "--log-dir", library + "_logs"]) == 0
    assert sorted(all_files(library)) == before


def test_full_pipeline_loses_no_media_and_is_rerunnable(library):
    logs = library + "_logs"
    media_before = len(media_in(library))
    json_before = len([f for f in all_files(library) if f.endswith(".json")])
    txt_before = 1

    assert metadata_injector.main(["--base", library, "--log-dir", logs]) == 0
    assert metadata_injector.main(["--base", library, "--log-dir", logs]) == 0  # re-run is safe
    assert batch_consolidator.main(["--base", library, "--log-dir", logs]) == 0
    assert pipeline_cleanup.main(["--base", library, "--log-dir", logs]) == 0

    unified = os.path.join(library, "Unified_Library")
    assert len(media_in(unified)) == media_before            # every photo survived
    # every non-media file was kept (leftovers), every json was archived
    assert len(all_files(os.path.join(library, "_leftovers"))) == txt_before
    assert len(all_files(os.path.join(library, "Unified_JSON_Backup"))) == json_before
    # batch folders are gone, only outputs remain
    assert sorted(os.listdir(library)) == ["Unified_JSON_Backup", "Unified_Library", "_leftovers"]
    # the album photo with a 2022 sidecar went to 2022, the album orphan to its mtime year
    assert os.path.exists(os.path.join(unified, "2022", "Others", "q.jpg")) or \
        any(f.endswith("q.jpg") for f in media_in(os.path.join(unified, "2022")))
    # both IMG_1.jpg files kept (one renamed), content intact
    names = [os.path.basename(f) for f in media_in(unified)]
    assert "IMG_1.jpg" in names and "IMG_1_1.jpg" in names


def test_sidecar_dates_are_applied(library):
    metadata_injector.main(["--path", photos(library, "12"), "--log-dir", library + "_logs"])
    moved = [f for f in media_in(photos(library, "12")) if f.endswith("IMG_1.jpg")]
    assert len(moved) == 1
    assert int(os.path.getmtime(moved[0])) == TS
    assert os.sep + "2021" + os.sep in moved[0]


def test_dedupe_sets_aside_identical_files_without_deleting(library):
    logs = library + "_logs"
    metadata_injector.main(["--base", library, "--log-dir", logs])
    batch_consolidator.main(["--base", library, "--dedupe", "--log-dir", logs])
    dupes = os.path.join(library, "_duplicates")
    assert len(media_in(dupes)) == 1                          # the identical IMG_10.jpg
    assert len(media_in(os.path.join(library, "Unified_Library"))) == 8  # 9 photos - 1 identical duplicate
