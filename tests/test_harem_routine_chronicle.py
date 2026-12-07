"""A19-F3: real harem producers, Qt chronicle reader and on-disk JSON.

Default tests depend only on current source. The old-method counterfactual is
kept outside the repository. Qt runs bounded synchronous calls, never an event
loop, auto-run, a project save, or a screenshot. Only death-age input is directed
in the full annual accession case; lifecycle text and harem RNG remain real.
"""
import copy
import json
import os
import random
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog

from dynasty import flavor as fl
from dynasty.app import DynastyApp
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.models import Person


@pytest.fixture
def game(monkeypatch):
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    rng = random.getstate()
    random.seed(2026120119)

    def no_loop(*_args, **_kwargs):
        pytest.fail("No modal or main Qt event loop is permitted")

    monkeypatch.setattr(QDialog, "exec", no_loop)
    monkeypatch.setattr(QApplication, "exec", no_loop)
    window = DynastyApp()
    window.timer.stop()
    window.auto_run = False
    window.dynasty, window.emperor, window.yearNumber = "唐", "李先帝", "永安"
    window.gamestart()
    window.timer.stop()
    window.year, window.jinian = 40, 10
    window.d_time = fl.era_time(window.year, window.yearNumber, window.jinian)
    window.event_happened = [{"time": "", "event": ""}]
    window.harem_last_emperor_id = window.emperor_id
    window.empress_name = "张先后"
    window.emperor_empress = {window.emperor_id: "张先后"}
    window.dowager_name, window.dowager_alive = "", False
    window.consorts, window.consort_names, window.waiqi = [], [], []
    try:
        yield window
    finally:
        for timer in window.findChildren(QTimer):
            timer.stop()
            assert not timer.isActive()
        window.close()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        random.setstate(rng)


def assert_chronicle_ui(game):
    """Call the real consumer, not a text-only imitation of its filtering."""
    game.update_ui()
    expected = game.event_happened[1:][-50:]
    assert game.event_table.rowCount() == len(expected)
    displayed = [
        [game.event_table.item(row, col).text() for col in range(3)]
        for row in range(game.event_table.rowCount())
    ]
    assert displayed == [[ev["time"], ev["emperor"], ev["event"]] for ev in expected]
    assert not game.timer.isActive()


def assert_json_roundtrip(game, tmp_path):
    """Actual atomic save and actual load/fixups; no payload substitute."""
    assert game.save_game_to_path.__func__ is PersistenceMixin.save_game_to_path
    assert game.load_game_from_path.__func__ is PersistenceMixin.load_game_from_path
    expected = copy.deepcopy(game.event_happened)
    assert_chronicle_ui(game)
    target = tmp_path / "harem.json"
    game.save_game_to_path(target)
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["attrs"]["event_happened"] == expected
    game.event_happened = [{"time": "", "event": "deliberately replaced before load"}]
    game.load_game_from_path(target)
    assert game.event_happened == expected
    # Repeated sync checks/refreshes/loading must not re-invest or duplicate.
    game._harem_new_emperor_check()
    assert game.event_happened == expected
    assert_chronicle_ui(game)
    game.load_game_from_path(target)
    assert_chronicle_ui(game)
    assert game.event_happened == expected
    assert not list(tmp_path.glob(".*.tmp"))


def assert_full_chronicle_ui(game):
    """Real end-history table, including records outside the main latest 50.

    Only the modal dialog's blocking exec is bypassed; table population and
    both archive consumers still run their production implementations.
    """
    with patch.object(game.end_game_dialog, "exec", return_value=0):
        game.show_end_game_dialog()
    assert game.dialog_event_table.rowCount() == len(game.event_happened) - 1
    assert [game.dialog_event_table.item(i, 2).text()
            for i in range(game.dialog_event_table.rowCount())] == [
                ev["event"] for ev in game.event_happened[1:]]


def assert_current_entry(game, entry):
    assert set(entry) == {"time", "year", "emperor", "emperor_id", "event"}
    assert entry["time"] == game.era_time_now()
    assert entry["year"] == game.year
    assert entry["emperor"] == (game.emperor_zunhao or game.emperor or "")
    assert entry["emperor_id"] == game.emperor_id


@pytest.mark.parametrize("notable", [False, True])
@pytest.mark.parametrize("use_cached_time", [False, True])
def test_entry_uses_existing_schema_without_changing_rng(game, tmp_path, notable,
                                                        use_cached_time):
    if not use_cached_time:
        game.d_time, game.emperor_zunhao = "", ""
    rng = random.getstate()
    game._append_harem_event("宫闱已成之笔。", notable=notable)
    assert len(game.event_happened) == 2
    assert_current_entry(game, game.event_happened[-1])
    assert game.event_happened[-1]["event"] == "宫闱已成之笔。"
    assert random.getstate() == rng
    assert_json_roundtrip(game, tmp_path)


def test_real_turnover_investiture_and_purge_write_once(game, tmp_path):
    old_empress = game.empress_name
    game.emperor_id += 1  # Input to the real turnover check, not full accession.
    game.waiqi = [{"name": "张旧戚", "relation": "皇后之父", "power": 20.0,
                   "alive": True, "jue": "承恩公"}]
    old_relative = game.waiqi[0]
    random.seed(1)  # First genuine turnover draw takes the 50% purge branch.
    game._harem_new_emperor_check()
    assert old_relative["alive"] is False
    assert game.dowager_name == old_empress and game.dowager_alive
    assert game.emperor_empress[game.emperor_id] == game.empress_name
    events = game.event_happened[1:]
    assert len(events) == 2
    assert "张旧戚" in events[0]["event"] and "放归田里" in events[0]["event"]
    assert "为皇后" in events[1]["event"]
    for entry in events:
        assert_current_entry(game, entry)
        assert fl.event_category(entry["event"]) == ""
    snapshot, rng = copy.deepcopy(events), random.getstate()
    game._harem_new_emperor_check()
    assert game.event_happened[1:] == snapshot and random.getstate() == rng
    assert_json_roundtrip(game, tmp_path)


def test_real_dowager_annual_seed31_is_visible_and_persistent(game, tmp_path):
    game.dowager_name, game.dowager_alive = "张太后", True
    random.seed(31)
    game.gamemin_harem()
    assert not game.dowager_alive and game.dowager_name == ""
    assert len(game.event_happened) == 2
    entry = game.event_happened[-1]
    assert "皇太后张太后崩" in entry["event"]
    assert fl.event_category(entry["event"]) == "丧"
    assert_current_entry(game, entry)
    # No second death record when the real annual harem phase runs again.
    game.gamemin_harem()
    assert len(game.event_happened) == 2
    assert_json_roundtrip(game, tmp_path)
    assert game.harem_panel_labels["太后"].text() == "—"
    assert game.event_table.item(0, 2).foreground().color().name() == \
        fl.EVENT_CATEGORY_COLORS["丧"]


@pytest.mark.parametrize("birth", [False, True])
def test_real_ordinary_and_birth_promotions_each_write_once(game, tmp_path, birth):
    consort = {"name": "赵宫妃", "surname": "赵", "title": "淑妃",
               "favor": 70.0 if birth else 80.0}
    game.consorts, game.consort_names = [consort], [consort["name"]]
    random.seed(15)
    if birth:
        game._harem_mother_boost(consort["name"], consort=consort)
        assert consort["favor"] == 88.0
    else:
        # Actual yearly favor drift and promotion draw, not a forced promotion.
        game._harem_consort_yearly()
        assert 78.0 <= consort["favor"] <= 86.0
    assert consort["title"] == "贵妃"
    assert len(game.event_happened) == 2
    entry = game.event_happened[-1]
    assert "赵宫妃" in entry["event"] and "贵妃" in entry["event"]
    assert ("以皇子之贵" in entry["event"]) is birth
    assert fl.event_category(entry["event"]) == ""
    assert_current_entry(game, entry)
    rng = random.getstate()
    assert not game._promote_consort(consort, birth=birth)  # Already top rank.
    assert len(game.event_happened) == 2 and random.getstate() == rng
    assert_json_roundtrip(game, tmp_path)


@pytest.mark.parametrize("kind,seed", [("rivalry", 22), ("cool", 59)])
def test_real_rivalry_and_cooling_are_not_promoted_to_special_categories(
        game, tmp_path, kind, seed):
    game.consorts = [
        {"name": "赵宫妃", "surname": "赵", "title": "淑妃", "favor": 20.0},
        {"name": "周宫妃", "surname": "周", "title": "贤妃", "favor": 40.0},
    ]
    game.consort_names = [c["name"] for c in game.consorts]
    random.seed(seed)
    game._harem_consort_yearly()
    assert len(game.event_happened) == 2
    entry = game.event_happened[-1]
    if kind == "rivalry":
        assert "赵宫妃" in entry["event"] and "周宫妃" in entry["event"]
    else:
        assert "赵宫妃" in entry["event"] and "周宫妃" not in entry["event"]
    assert fl.event_category(entry["event"]) == ""
    assert_current_entry(game, entry)
    assert_json_roundtrip(game, tmp_path)


@pytest.mark.parametrize("kind,seed", [("regency", 15), ("waiqi", 2)])
def test_existing_notable_regency_and_waiqi_still_write_only_once(
        game, tmp_path, kind, seed):
    if kind == "regency":
        game.emperor_age = 9
        game.dowager_name, game.dowager_alive = "张太后", True
    else:
        game.emperor_ab = 3
        game.waiqi = [{"name": "张权戚", "relation": "皇后之父", "power": 60.0,
                       "alive": True, "jue": "承恩公"}]
    random.seed(seed)
    if kind == "regency":
        game._harem_dowager_regency()
    else:
        game._harem_waiqi_yearly()
    assert len(game.event_happened) == 2
    entry = game.event_happened[-1]
    assert ("张太后" if kind == "regency" else "张权戚") in entry["event"]
    assert_current_entry(game, entry)
    assert_json_roundtrip(game, tmp_path)


def test_real_non_harem_ordinary_chronicle_and_important_filter_are_unchanged(
        game, tmp_path):
    game.event_list = [{"event": "是岁无事。"}]
    game.current_emperor_nianhao_history = [{"nianhao": game.yearNumber, "years": 0}]
    game.event_chain_flags = {}
    random.seed(10)
    game.event_happen()
    assert len(game.event_happened) == 2
    ordinary = copy.deepcopy(game.event_happened[-1])
    assert ordinary["event"] == "是岁无事。"
    assert fl.event_category(ordinary["event"]) == ""
    game._append_finance_event("度支普通哨兵。")
    game._append_party_event(None, "朋党普通哨兵。")
    assert game.event_happened[-1] == ordinary and len(game.event_happened) == 2
    assert game.party_events[-1]["notable"] is False
    assert game.party_events[-1]["event"] == "朋党普通哨兵。"
    game._append_party_event(None, "朋党要事哨兵。", notable=True)
    assert game.event_happened[-1]["event"] == "朋党要事哨兵。"
    assert sum(ev["event"] == "朋党要事哨兵。" for ev in game.event_happened) == 1
    assert_json_roundtrip(game, tmp_path)


def test_full_natural_annual_accession_invests_for_current_emperor_once(
        game, monkeypatch, tmp_path):
    """Full gamemin chain, unlike bounded _harem_* business-entry tests above."""
    old = Person(1, "李先帝", "M", -20, None, None, 1)
    successor = Person(2, "李嗣君", "M", 16, old.id, None, 2)
    old.age, old.hp, old.ability = 60, 1, 7
    old.title, old.zunhao, old.traits = "皇帝", "先帝尊号", ["恭俭"]
    old.children = [successor.id]
    successor.age, successor.hp, successor.ability = 24, 60, 7
    successor.title, successor.is_heir, successor.traits = "太子", True, ["恭俭"]
    successor.mother_name = "张先后"
    game.people = [old, successor]
    game.rebuild_people_index()
    game.current_emperor_pid, game.next_pid = old.id, 3
    game.next_emperor_pid = game.crown_prince_pid = successor.id
    game.emperor_id = game.harem_last_emperor_id = 1
    game.emperor, game.emperor_zunhao = old.name, old.zunhao
    game.emperor_age, game.emperor_hp, game.emperor_ab = 60, 1, 7
    game.emperor_die, game.dynasty_die, game.ongame = False, False, True
    game.minor_accession, game.education_done = False, True
    game.dynasty_hp, game.treasury = 80.0, 1000.0
    game.amuse = game.hardworking = 50
    game.empress_name, game.emperor_empress = "张先后", {1: "张先后"}
    game.event_list = [{"event": "是岁无事。"}]
    game.listjson, game.dynasty_hp_history = [], []
    game.current_emperor_nianhao_history = [{"nianhao": "永安", "years": 9}]
    game.reset_reign_fortune_tracking()
    game.record_dynasty_hp_history()
    monkeypatch.setattr("dynasty.mixins.emperor.roll_death_age", lambda: 70)
    random.seed(2026120119)
    assert game.gamemin_harem.__func__ is HaremMixin.gamemin_harem
    game.gamemin()
    assert not old.is_alive and game.current_emperor_pid == successor.id
    assert game.emperor_id == game.harem_last_emperor_id == 2
    investments = [ev for ev in game.event_happened if "为皇后" in ev["event"]]
    assert len(investments) == 1
    entry = investments[0]
    assert_current_entry(game, entry)
    assert entry["year"] == 41 and entry["emperor"] == successor.zunhao
    assert entry["time"] == fl.era_time(41, "永安", 10)
    assert game.emperor_empress[1] == "张先后"
    assert game.emperor_empress[2] == game.empress_name != "张先后"
    assert_json_roundtrip(game, tmp_path)
    assert_full_chronicle_ui(game)
