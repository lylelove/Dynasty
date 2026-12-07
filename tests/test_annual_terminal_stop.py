"""Terminal years must never resume ordinary annual work after presentation.

Real offscreen Qt, domain methods and annual orchestration; transparent observers
retain production behavior. Tests explicitly identify their sole modal substitute.
The restart regression instead runs the real bounded QDialog.exec event loop.
"""
import copy
import json
import os
import random
import sys
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog

from dynasty import flavor as fl
from dynasty.app import DynastyApp
from dynasty.mixins.emperor import EmperorMixin
from dynasty.mixins import foreign, rebellion
from dynasty.mixins.succession import SuccessionMixin
from dynasty.models import Person, RebelArmy


REAL_DIALOG_EXEC = QDialog.exec
STAGES = (
    "event_happen", "gamemin_family_aging_death", "gamemin_emperor",
    "gamemin_dynasty", "auto_accession", "gamemin_family_marriage_birth",
    "update_crown_prince", "gamemin_family_shihao_titles", "_clan_politics",
    "gamemin_party", "gamemin_court", "gamemin_exam", "gamemin_local_gov",
    "gamemin_military", "gamemin_eunuch", "gamemin_harem", "gamemin_finance",
    "gamemin_rebellion", "gamemin_foreign", "finish_fiscal_year", "gamemin_omen",
    "prune_unimportant_people", "dynasty_function_st", "gamemin_dimensions",
    "record_dynasty_hp_history", "update_ui",
)


@pytest.fixture
def game(monkeypatch):
    qt = QApplication.instance() or QApplication([])
    assert qt.platformName() == "offscreen"
    rng = random.getstate()
    random.seed(20261201)

    def no_loop(*args, **kwargs):
        pytest.fail("Unexpected main/modal loop")

    monkeypatch.setattr(QApplication, "exec", no_loop)
    monkeypatch.setattr(QDialog, "exec", no_loop)
    window = DynastyApp()
    window.timer.stop()
    window.auto_run = False
    window.dynasty, window.emperor, window.yearNumber = "唐", "李幼帝", "贞观"
    window.gamestart()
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


def prepare_extinction(game):
    """Legal minor with no male relatives; retain all seeded officials/posts."""
    game.year = game.dynasty_age = 10
    father = Person(1, "李先考", "M", -40, None, None, 1)
    father.is_alive, father.hp, father.death_year = False, 0, 0
    emperor = Person(2, game.emperor, "M", -2, 1, None, 2)
    emperor.age, emperor.hp, emperor.ability = 12, 1, 5
    emperor.title, emperor.zunhao, emperor.traits = "皇帝", game.emperor_zunhao, []
    father.children = [2]
    game.people = [father, emperor]
    game.rebuild_people_index()
    game.current_emperor_pid, game.next_pid = 2, 4
    game.next_emperor_pid = game.crown_prince_pid = None
    game.emperor_age, game.emperor_hp, game.emperor_ab = 12, 1, 5
    game.emperor_id = game.harem_last_emperor_id = 2
    game.emperor_die, game.dynasty_die, game.ongame = False, False, True
    game.dynasty_hp, game.treasury = 60.0, 100.0
    game.amuse = game.hardworking = 50
    game.reset_reign_fortune_tracking()
    game.jinian = 2
    game.current_emperor_nianhao_history = [{"nianhao": "贞观", "years": 2}]
    game.event_happened = [{"event": "国史起笔"}]
    game.listjson = []
    game._current_ling = "旧陵不得沿用"
    game.dynasty_hp_history = []
    game.record_dynasty_hp_history()
    game.event_list = [{"event": "是岁无事。"}]
    assert game.court_posts and game.local_posts and game.military_posts
    assert game.find_successor.__func__ is SuccessionMixin.find_successor
    assert game.gamemin_emperor.__func__ is EmperorMixin.gamemin_emperor
    assert game.find_successor() is None
    return emperor


def snapshot(game):
    """Authoritative data, not merely hp/history or a hidden UI page."""
    names = (
        "year", "dynasty_age", "ongame", "dynasty_die", "dynasty_hp", "dynasty_st",
        "emperor_hp", "emperor_die", "treasury", "last_fiscal_income",
        "last_fiscal_expense", "last_fiscal_net", "_war_cost_this_year",
        "_fiscal_year_open", "dims", "dims_year_start", "event_happened",
        "dynasty_hp_history", "listjson", "court_posts", "local_posts",
        "military_posts", "eunuch_posts", "scholars", "ministers",
        "local_officials", "military_officials", "eunuchs", "people", "people_by_id",
    )
    return copy.deepcopy({name: getattr(game, name, None) for name in names})


def comparable(state):
    # Model instances have no value equality; compare their actual public state.
    if isinstance(state, dict):
        return {key: comparable(value) for key, value in state.items()}
    if isinstance(state, (list, tuple)):
        return [comparable(value) for value in state]
    if isinstance(state, set):
        return sorted(comparable(value) for value in state)
    return comparable(vars(state)) if hasattr(state, "__dict__") else state


def observe_stages(game, monkeypatch):
    calls = []
    for name in STAGES:
        real = getattr(game, name)

        def observed(*args, _name=name, _real=real, **kwargs):
            calls.append(_name)
            return _real(*args, **kwargs)

        monkeypatch.setattr(game, name, observed)
    return calls


def test_real_extinction_with_nonempty_offices_stops_at_display(game, monkeypatch):
    emperor = prepare_extinction(game)
    calls = observe_stages(game, monkeypatch)
    history_before = copy.deepcopy(game.dynasty_hp_history)
    shown, after_display, changes = [], [], []
    real_allocate = fl.assign_mausoleum
    allocations = []

    def allocation(used):
        allocations.append(set(used))
        return real_allocate(used)

    monkeypatch.setattr(fl, "assign_mausoleum", allocation)

    def at_display(dialog):
        assert dialog is game.end_game_dialog
        shown.append(comparable(snapshot(game)))
        after_display.append(len(calls))
        assert game.dynasty_hp == 0 and game.dynasty_fall_reason == "绝嗣"
        assert not game.timer.isActive() and not game.auto_run
        assert game.dialog_emperor_list_table.item(0, 9).text() == "无所葬"
        assert game.dialog_event_table.item(game.dialog_event_table.rowCount() - 1, 2).text() == game.event_happened[-1]["event"]
        return 0  # Synchronous modal substitute; the restart test is real Qt.

    monkeypatch.setattr(QDialog, "exec", at_display)
    game.auto_run = True
    game.timer.start(60000)
    previous_trace = sys.gettrace()
    last_hp = [game.dynasty_hp]

    def trace(frame, event, arg):
        if frame.f_globals.get("__name__", "").startswith("dynasty."):
            current = game.dynasty_hp
            if current != last_hp[0]:
                changes.append([frame.f_code.co_filename, frame.f_code.co_name,
                                frame.f_lineno, last_hp[0], current])
                last_hp[0] = current
        return trace

    try:
        sys.settrace(trace)
        game.gamemin()
    finally:
        sys.settrace(previous_trace)
    print(json.dumps({"changes": changes, "after_display": calls[after_display[0]:],
                      "hp_returned": game.dynasty_hp}, ensure_ascii=False))
    assert len(shown) == 1
    assert game.dynasty_hp == 0
    assert comparable(snapshot(game)) == shown[0]
    assert calls[after_display[0]:] == ["update_ui"]
    assert game.dynasty_hp_history[:-1] == history_before
    assert game.dynasty_hp_history[-1]["hp"] == 0
    assert game.treasury == 100 and allocations == []
    assert game.listjson[0]["ling"] is None
    assert not emperor.is_alive and emperor.hp == 0 and emperor.age == 13
    assert game.get_person_by_id(emperor.id) is emperor
    assert calls.count("finish_fiscal_year") == 1
    assert calls.count("record_dynasty_hp_history") == 1
    assert game.event_happened[-1]["event"].count("史臣曰") == 1
    stable = comparable(snapshot(game))
    game._dynasty_collapse("绝嗣")
    game.gamemin()  # Already terminal: no next year, baseline or refresh side effects.
    assert comparable(snapshot(game)) == stable
    assert len(shown) == 1


@pytest.mark.parametrize("reason", ["天命", "民变", "边衅"])
def test_real_other_terminal_roots_stop_ordinary_tail(game, monkeypatch, reason):
    """All production domains run; only per-domain random inputs are fixed."""
    game.event_list = [{"event": "是岁无事。"}]
    game.year = game.dynasty_age = 61
    game.dynasty_hp = 0.01 if reason == "天命" else 20.0
    game.emperor_ab = 1 if reason == "天命" else 5
    game.amuse = 100 if reason == "天命" else 50
    game.hardworking = 100 - game.amuse
    game.dims.update({"民力": 60.0, "吏治": 60.0, "军备": 10.0})
    if reason == "边衅":
        game.steppe_khan = game.steppe_heqin_khan = "破关可汗"
        game.steppe_strength = 95.0
        monkeypatch.setattr(foreign, "random", SimpleNamespace(
            random=lambda: 0.0, uniform=lambda low, high: 0.0,
            choice=random.Random(22).choice,
        ))
    elif reason == "民变":
        rebel = RebelArmy(1, "贼首", 8, "河南", "闯", game.year)
        rebel.strength = 120.0
        game.rebels = [rebel]
        monkeypatch.setattr(rebellion, "random", SimpleNamespace(
            random=lambda: 0.0, uniform=lambda low, high: 0.0,
            choice=random.Random(21).choice,
        ))
    calls = observe_stages(game, monkeypatch)
    shown, boundary = [], []

    def at_display(dialog):
        assert dialog is game.end_game_dialog
        assert game.dynasty_fall_reason == reason
        assert game.dynasty_hp == 0 and not game.ongame and game.dynasty_die
        assert not getattr(game, "_fiscal_year_open", False)
        assert getattr(game, "_war_cost_this_year", 0) == 0
        assert game.get_dim("财赋") == pytest.approx(min(100, 20 + game.treasury / 8))
        assert game.dynasty_hp_history[-1]["hp"] == 0
        shown.append(comparable(snapshot(game)))
        boundary.append(len(calls))
        return 0

    monkeypatch.setattr(QDialog, "exec", at_display)
    game.gamemin()
    assert len(shown) == 1
    print(json.dumps({"reason": reason, "after_display": calls[boundary[0]:]}, ensure_ascii=False))
    assert calls[boundary[0]:] == ["update_ui"]
    assert comparable(snapshot(game)) == shown[0]
    assert len(game.listjson) == 1
    assert "史臣曰" in game.event_happened[-1]["event"]
    assert calls.count("record_dynasty_hp_history") == 1
    assert calls.count("finish_fiscal_year") == 1
    game._dynasty_collapse(reason)
    game.gamemin()
    assert len(shown) == 1 and comparable(snapshot(game)) == shown[0]


def test_real_active_year_does_not_skip_phases(game, monkeypatch):
    game.event_list = [{"event": "是岁无事。"}]
    before_year, before_dims = game.year, dict(game.dims)
    calls = observe_stages(game, monkeypatch)
    game.gamemin()
    assert game.year == before_year + 1 and game.ongame and not game.dynasty_die
    assert calls == [name for name in STAGES if name != "auto_accession"]
    assert game.dims_year_start == before_dims
    assert game.dynasty_hp_history[-1]["year"] == game.year
    assert game.dynasty_hp_history[-1]["hp"] == round(game.dynasty_hp, 2)
    assert not game._fiscal_year_open and game._war_cost_this_year == 0


@pytest.mark.parametrize("start_new_game", [False, True], ids=["reset-only", "new-game-same-year"])
def test_real_modal_restart_invalidates_old_annual_frame(game, monkeypatch, start_new_game):
    prepare_extinction(game)
    calls = observe_stages(game, monkeypatch)
    old_history = game.dynasty_hp_history
    old_dims = dict(game.dims)
    restart_state, resumed_boundary, errors, modal_seen = [], [], [], []
    click = QTimer(game)
    click.setSingleShot(True)
    watchdog = QTimer(game)
    watchdog.setSingleShot(True)

    def timeout():
        errors.append("Real terminal QDialog.exec did not finish within 3000ms")
        game.end_game_dialog.reject()

    def restart():
        try:
            assert QApplication.activeModalWidget() is game.end_game_dialog
            assert game.end_game_dialog.isVisible()
            assert game.end_game_restart_btn.text() == "重新开始"
            assert game.dynasty_hp == 0 and old_history[-1]["hp"] == 0
            assert not game.timer.isActive() and not game.auto_run
            modal_seen.append(True)
            game.end_game_restart_btn.click()  # Actual signal -> actual dio2 reset.
            assert game.dynasty_hp_history is not old_history
            assert game.stacked_widget.currentIndex() == 0
            if start_new_game:
                game.dynasty, game.emperor, game.yearNumber = "宋", "赵新帝", "建隆"
                game.gamestart()
                game.year = 11  # Deliberately collide with the old annual year.
            restart_state.append(comparable(snapshot(game)))
            resumed_boundary.append(len(calls))
        except BaseException as error:
            errors.append(repr(error))
            game.end_game_dialog.reject()

    # Restore the actual C++ modal implementation, not a synchronous stand-in.
    monkeypatch.setattr(QDialog, "exec", REAL_DIALOG_EXEC)
    assert QDialog.exec is REAL_DIALOG_EXEC
    click.timeout.connect(restart)
    watchdog.timeout.connect(timeout)
    game.auto_run = True
    game.timer.start(60000)
    click.start(0)
    watchdog.start(3000)
    try:
        game.gamemin()
    finally:
        click.stop()
        watchdog.stop()
    assert not errors, errors
    assert modal_seen == [True] and len(restart_state) == 1
    print(json.dumps({"real_modal": True, "start_new_game": start_new_game,
                      "resumed_calls": calls[resumed_boundary[0]:],
                      "old_terminal_year": old_history[-1]["year"],
                      "old_dims": old_dims, "new_baseline": game.dims_year_start}, ensure_ascii=False))
    assert calls[resumed_boundary[0]:] == []
    assert comparable(snapshot(game)) == restart_state[0]
    assert old_history[-1]["year"] == 11 and old_history[-1]["hp"] == 0
    assert not game.timer.isActive() and not game.auto_run
    assert not game.end_game_dialog.isVisible()
