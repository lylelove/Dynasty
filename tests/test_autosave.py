import json
import random

import pytest

from dynasty.mixins.persistence import (
    AUTO_SAVE_INTERVAL_YEARS, AUTO_SAVE_MAX_SNAPSHOTS, PersistenceMixin,
)
from dynasty.state import GameStateMixin
from dynasty.resources import ResourcesMixin
from dynasty.mixins.naming import NamingMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.models import Person


class SaveGame(PersistenceMixin, GameStateMixin, ResourcesMixin, NamingMixin, HaremMixin):
    def __init__(self):
        self.init_game_state()
        person = Person(1, "测试帝", "M", 0, None, None, 0)
        self.people = [person]
        self.people_by_id = {1: person}
        self.current_emperor_pid = 1


def game():
    result = SaveGame()
    result.year = 20
    result.treasury = 950
    return result


def test_auto_save_directory_is_separate_and_stable(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "user-data"))
    monkeypatch.chdir(tmp_path)
    current = game()
    assert current.default_save_dir() == str(tmp_path / "saves")
    auto_dir = current.default_auto_save_dir()
    assert auto_dir == str(tmp_path / "user-data" / "Dynasty" / "autosaves")
    assert current.default_auto_save_dir() == auto_dir
    assert not (tmp_path / "autosaves").exists()


def test_interval_and_successful_rotation_keep_five(tmp_path, monkeypatch):
    current = game()
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    for year in range(1, 71):
        current.year = year
        assert current.auto_save_after_year() is (year % AUTO_SAVE_INTERVAL_YEARS == 0)
    snapshots = current.list_auto_saves()
    assert [entry["year"] for entry in snapshots] == [70, 60, 50, 40, 30]
    assert len(snapshots) == AUTO_SAVE_MAX_SNAPSHOTS


def test_rotation_happens_only_after_new_snapshot_validates(tmp_path, monkeypatch):
    current = game()
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    for year in (10, 20, 30, 40, 50):
        current.year = year
        assert current.auto_save_after_year()
    prior = {entry["year"] for entry in current.list_auto_saves()}
    current.year = 60
    original_open = open

    def corrupted_open(path, *args, **kwargs):
        if "000060" in str(path):
            raise OSError("verify read failed")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr("builtins.open", corrupted_open)
    assert not current.auto_save_after_year()
    assert prior <= {entry["year"] for entry in current.list_auto_saves()}


def test_write_failure_leaves_manual_and_live_state_untouched(tmp_path, monkeypatch):
    current = game()
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    manual = tmp_path / "manual.json"
    current.save_game_to_path(manual)
    manual_bytes = manual.read_bytes()
    before = (current.year, current.treasury, current.people, current.dynasty_hp_history)
    current.year = 30
    monkeypatch.setattr(current, "save_game_to_path", lambda *a, **k: (_ for _ in ()).throw(OSError("disk full")))
    assert current.auto_save_after_year() is False
    assert manual.read_bytes() == manual_bytes
    assert current.year == 30 and current.treasury == before[1]
    assert current.people is before[2] and current.dynasty_hp_history is before[3]


def test_restore_latest_or_selected_old_and_corrupt_file_is_reported(tmp_path, monkeypatch):
    source = game()
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    for year in (10, 20, 30):
        source.year = year
        assert source.auto_save_after_year()
    snapshots = source.list_auto_saves()
    latest = SaveGame()
    latest.load_game_from_path(snapshots[0]["path"])
    assert latest.year == 30
    older = SaveGame()
    older.load_game_from_path(next(item["path"] for item in snapshots if item["year"] == 10))
    assert older.year == 10
    broken = tmp_path / "Dynasty" / "autosaves" / "dynasty-autosave-000040.json"
    broken.write_text("{bad json", encoding="utf-8")
    damaged = next(item for item in source.list_auto_saves() if not item["valid"])
    assert "JSON" in damaged["error"] or "Expecting" in damaged["error"]
    keep = SaveGame()
    keep.year = 99
    with pytest.raises(json.JSONDecodeError):
        keep.load_game_from_path(damaged["path"])
    assert keep.year == 99
    # A damaged latest entry does not prevent loading a different valid point.
    keep.load_game_from_path(snapshots[1]["path"])
    assert keep.year == 20


def test_legacy_payload_compatibility_and_no_rng_or_live_mutation(tmp_path, monkeypatch):
    current = game()
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    current.year = 10
    current.fief_records = {"legacy": {"marker": [1, 2]}}
    state_before = random.getstate()
    dict_before = dict(current.__dict__)
    assert current.auto_save_after_year()
    assert random.getstate() == state_before
    assert current.fief_records == {"legacy": {"marker": [1, 2]}}
    assert current.people is dict_before["people"]
    path = current.list_auto_saves()[0]["path"]
    payload = json.loads(open(path, encoding="utf-8").read())
    payload["save_version"] = 1
    payload["attrs"].pop("dims_year_start", None)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
    restored = SaveGame()
    restored.load_game_from_path(path)
    assert restored.year == 10
    assert isinstance(restored.dims_year_start, dict)


def test_qt_annual_success_boundary_and_failure_do_not_save(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from dynasty.app import DynastyApp

    QApplication.instance() or QApplication([])
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    app = DynastyApp()
    app.ongame = True
    app.dynasty_die = False
    app.year = AUTO_SAVE_INTERVAL_YEARS - 1
    app.dynasty_hp_history = []
    app.dims = {"民力": 60, "吏治": 60, "军备": 60, "财赋": 60}
    app.emperor_die = False
    app.next_emperor_pid = None
    app.auto_accession = lambda: None
    for name in (
        "event_happen", "gamemin_family_aging_death", "gamemin_emperor",
        "gamemin_dynasty", "gamemin_family_marriage_birth", "update_crown_prince",
        "gamemin_family_shihao_titles", "_clan_politics", "gamemin_party",
        "gamemin_court", "gamemin_exam", "gamemin_local_gov", "gamemin_military",
        "gamemin_eunuch", "gamemin_harem", "gamemin_finance", "gamemin_rebellion",
        "gamemin_foreign", "finish_fiscal_year", "gamemin_omen", "prune_unimportant_people",
        "dynasty_function_st", "gamemin_dimensions", "track_reign_dynasty_fortune",
        "record_dynasty_hp_history", "update_ui",
    ):
        setattr(app, name, lambda *args, **kwargs: None)
    calls = []
    app.auto_save_after_year = lambda: calls.append(app.year)
    app.gamemin()
    assert calls == [AUTO_SAVE_INTERVAL_YEARS]

    app.year = AUTO_SAVE_INTERVAL_YEARS - 1
    calls.clear()
    app.gamemin_court = lambda: (_ for _ in ()).throw(RuntimeError("annual failed"))
    with pytest.raises(RuntimeError, match="annual failed"):
        app.gamemin()
    assert calls == []
    app.close()
