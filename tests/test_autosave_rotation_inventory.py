"""A rotation shares one inventory, but every later request reads real JSON."""
import json
import os
from collections import Counter
from pathlib import Path

import pytest

from dynasty.mixins import persistence
from dynasty.mixins.persistence import PersistenceMixin, SAVE_VERSION


class RotationGame(PersistenceMixin):
    year = 60

    def build_save_payload(self, *, sync_derived=True):
        assert not sync_derived
        return {
            "save_version": SAVE_VERSION, "saved_at": "test",
            "attrs": {"year": self.year}, "objs": [],
        }


@pytest.fixture
def rotation(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    current = RotationGame()
    return current, Path(current.default_auto_save_dir())


def snapshot(directory, filename, year):
    path = directory / filename
    path.write_text(json.dumps({"attrs": {"year": year}}), encoding="utf-8")
    return path


def test_one_inventory_fully_parses_each_file_and_cleans_corruption(rotation, monkeypatch):
    current, directory = rotation
    for year in (10, 20, 30, 40, 50):
        snapshot(directory, f"dynasty-autosave-{year:06d}.json", year)
    corrupt = []
    for index, text in enumerate(("{bad", "[]", '{"attrs": []}',
                                  '{"attrs": {"year": true}}')):
        path = directory / f"dynasty-autosave-bad-{index}.json"
        path.write_text(text, encoding="utf-8")
        corrupt.append(path)
    ignored = []
    for name in (".dynasty-save-test.tmp", ".dynasty-autosave-old.candidate",
                 "dynasty-autosave-000070.json.tmp", "manual.json"):
        path = directory / name
        path.write_text("unfinished", encoding="utf-8")
        ignored.append(path)

    loads, scans = Counter(), []
    real_load, real_listdir = json.load, os.listdir

    def load(fh, *args, **kwargs):
        loads[Path(fh.name).name] += 1
        return real_load(fh, *args, **kwargs)

    def listdir(path):
        scans.append(path)
        return real_listdir(path)

    with monkeypatch.context() as patch:
        patch.setattr(persistence.json, "load", load)
        patch.setattr(persistence.os, "listdir", listdir)
        assert current.auto_save_after_year()
    assert scans == [str(directory)]
    assert len(loads) == 11  # candidate + six valid snapshots + four corrupt files
    assert set(loads.values()) == {1}
    assert sum(name.endswith(".candidate") for name in loads) == 1
    assert all(not path.exists() for path in corrupt)
    assert all(path.read_text() == "unfinished" for path in ignored)
    assert [entry["year"] for entry in current.list_auto_saves()] == [60, 50, 40, 30, 20]


def test_every_save_and_public_listing_observes_external_edits(rotation):
    current, directory = rotation
    path = snapshot(directory, "dynasty-autosave-external.json", 10)
    original_stat = path.stat()
    assert current.list_auto_saves()[0]["year"] == 10
    # Same length and same mtime must not bypass JSON decoding.
    path.write_text(path.read_text().replace("10", "90"), encoding="utf-8")
    os.utime(path, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))
    assert path.stat().st_size == original_stat.st_size
    assert current.list_auto_saves()[0]["year"] == 90
    assert current.auto_save_after_year()
    path.write_text(path.read_text()[:-1] + "!", encoding="utf-8")
    os.utime(path, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))
    assert not current.list_auto_saves()[0]["valid"]
    added = snapshot(directory, "dynasty-autosave-added.json", 80)
    current.year = 70
    assert current.auto_save_after_year()
    assert not path.exists() and added.exists()
    assert [entry["year"] for entry in current.list_auto_saves()] == [80, 70, 60]
    added.unlink()
    assert [entry["year"] for entry in current.list_auto_saves()] == [70, 60]


def test_sort_and_retention_use_payload_year_not_filename(rotation):
    current, directory = rotation
    for index, year in enumerate((10, 50, 30, 40, 20)):
        snapshot(directory, f"dynasty-autosave-{9-index}.json", year)
    assert [entry["year"] for entry in current.list_auto_saves()] == [50, 40, 30, 20, 10]
    assert current.auto_save_after_year()
    assert [entry["year"] for entry in current.list_auto_saves()] == [60, 50, 40, 30, 20]


def test_corrupt_sort_uses_mtime_and_valid_ties_keep_directory_order(rotation, monkeypatch):
    current, directory = rotation
    first = snapshot(directory, "dynasty-autosave-z.json", 40)
    second = snapshot(directory, "dynasty-autosave-a.json", 40)
    bad1 = directory / "dynasty-autosave-bad1.json"
    bad2 = directory / "dynasty-autosave-bad2.json"
    for path, mtime in ((bad1, 1), (bad2, 2)):
        path.write_text("invalid")
        os.utime(path, (mtime, mtime))
    monkeypatch.setattr(persistence.os, "listdir", lambda path: [
        first.name, bad1.name, second.name, bad2.name,
    ])
    assert [Path(item["path"]).name for item in current.list_auto_saves()] == [
        bad2.name, bad1.name, first.name, second.name,
    ]


def test_newly_saved_older_year_is_not_pruned_even_when_over_limit(rotation):
    current, directory = rotation
    for year in (100, 110, 120, 130, 140):
        snapshot(directory, f"dynasty-autosave-{year}.json", year)
    assert current.auto_save_after_year()
    # Existing semantics exempt the just-committed path, even outside the top five.
    assert [item["year"] for item in current.list_auto_saves()] == [140, 130, 120, 110, 100, 60]


def test_unlink_failures_are_nonfatal_and_valid_pruning_precedes_corrupt_cleanup(rotation, monkeypatch):
    current, directory = rotation
    for year in (10, 20, 30, 40, 50):
        snapshot(directory, f"dynasty-autosave-{year:06d}.json", year)
    bad = directory / "dynasty-autosave-bad.json"
    bad.write_text("invalid")
    attempts = []

    def denied(path):
        attempts.append(Path(path).name)
        raise PermissionError("test denial")

    monkeypatch.setattr(persistence.os, "unlink", denied)
    assert current.auto_save_after_year()
    assert attempts == ["dynasty-autosave-000010.json", bad.name]
    assert bad.exists()
    assert len(current.list_auto_saves()) == 7


@pytest.mark.parametrize("contents", [
    '{"attrs": {"year": 60}',  # complete JSON parsing, not just a header check
    '{"save_version": 2, "attrs": {"year": 60}, "objs": []} trailing',
    '[]',
    '{"save_version": 999, "attrs": {"year": 60}, "objs": []}',
    '{"save_version": 2, "attrs": {"year": 59}, "objs": []}',
    '{"save_version": 2, "attrs": {"year": 60}, "objs": {}}',
])
def test_invalid_candidate_never_replaces_or_rotates(rotation, monkeypatch, contents):
    current, directory = rotation
    old = snapshot(directory, "dynasty-autosave-000060.json", 60)
    bad = directory / "dynasty-autosave-bad.json"
    bad.write_text("invalid")
    before = {path.name: path.read_bytes() for path in directory.iterdir()}

    def write_bad(path, **kwargs):
        Path(path).write_text(contents)

    def forbidden():
        pytest.fail("invalid candidate must not start retention")

    monkeypatch.setattr(current, "save_game_to_path", write_bad)
    monkeypatch.setattr(current, "list_auto_saves", forbidden)
    assert not current.auto_save_after_year()
    assert {path.name: path.read_bytes() for path in directory.iterdir()} == before
    assert old.exists()


@pytest.mark.parametrize("fail_commit", [False, True])
def test_atomic_candidate_and_snapshot_replacement(rotation, monkeypatch, fail_commit):
    current, directory = rotation
    target = snapshot(directory, "dynasty-autosave-000060.json", 59)
    before = target.read_bytes()
    real_replace = os.replace
    replacements = []

    def replace(source, destination):
        source, destination = Path(source), Path(destination)
        replacements.append((source.name, destination.name))
        assert target.read_bytes() == before
        assert json.loads(source.read_text())["attrs"]["year"] == 60
        if destination == target and fail_commit:
            raise OSError("commit denied")
        real_replace(source, destination)

    monkeypatch.setattr(persistence.os, "replace", replace)
    assert current.auto_save_after_year() is not fail_commit
    assert len(replacements) == 2
    assert replacements[0][0].endswith(".tmp")
    assert replacements[0][1] == replacements[1][0]
    assert replacements[1][0].endswith(".candidate")
    assert replacements[1][1] == target.name
    assert list(directory.iterdir()) == [target]
    if fail_commit:
        assert target.read_bytes() == before
    else:
        assert json.loads(target.read_text())["attrs"]["year"] == 60


def test_inventory_error_remains_nonfatal_after_commit(rotation, monkeypatch):
    current, directory = rotation
    old = snapshot(directory, "dynasty-autosave-000010.json", 10)
    before = old.read_bytes()
    messages = []

    class Status:
        def showMessage(self, *args):
            messages.append(args)

    def unreadable():
        raise OSError("directory denied")

    monkeypatch.setattr(current, "statusBar", lambda: Status(), raising=False)
    monkeypatch.setattr(current, "list_auto_saves", unreadable)
    assert not current.auto_save_after_year()
    assert old.read_bytes() == before
    assert (directory / "dynasty-autosave-000060.json").is_file()
    assert len(list(directory.iterdir())) == 2
    assert "directory denied" in messages[0][0]
    assert messages[0][1] == 8000
