"""Accession-year parentage regressions through the real offscreen Qt app.

No main event loop, auto-run, dialogs, project saves, or screenshots are used.
Only birth/sex/mother random draws are directed; succession and yearly methods
remain the production methods, including all three harem yearly settlements.
"""
import copy
import json
import os
import random
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog

from dynasty.app import DynastyApp
from dynasty.mixins.emperor import EmperorMixin
from dynasty.mixins.family import FamilyMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.models import Person


@pytest.fixture(scope="module")
def qt_app():
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    yield app
    app.quit()


@pytest.fixture
def game(qt_app, monkeypatch):
    rng_state = random.getstate()
    random.seed(20261201)

    def no_modal_or_main_loop(*args, **kwargs):
        pytest.fail("A regression test must not enter a Qt modal/main loop")

    monkeypatch.setattr(QDialog, "exec", no_modal_or_main_loop)
    monkeypatch.setattr(QApplication, "exec", no_modal_or_main_loop)
    window = DynastyApp()
    window.timer.stop()
    window.auto_run = False
    window.dynasty = "唐"
    window.emperor = "李先帝"
    window.yearNumber = "贞观"
    window.gamestart()
    window.timer.stop()
    assert not window.timer.isActive()
    try:
        yield window
    finally:
        for timer in window.findChildren(QTimer):
            timer.stop()
            assert not timer.isActive()
        window.close()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        random.setstate(rng_state)


def set_lineage(game, *, successor_age=24):
    """A dying emperor, his son by the old empress, and a prior non-di son."""
    game.year = 10
    old = Person(1, "李先帝", "M", -50, None, None, 1)
    successor = Person(2, "李嗣君", "M", 10 - successor_age, 1, None, 2)
    elder = Person(3, "李长儿", "M", 7, 2, None, 3)
    old.age, successor.age, elder.age = 60, successor_age, 3
    old.hp, successor.hp, elder.hp = 1, 60, 60
    old.children = [2]
    successor.children = [3] if successor_age >= 16 else []
    old.title, successor.title = "皇帝", "太子"
    old.ability, successor.ability = 9, 7
    successor.mother_name = "张先后"
    successor.is_diborn = True
    elder.mother_name = "周旧邸夫人"
    game.people = [old, successor, elder] if successor_age >= 16 else [old, successor]
    game.rebuild_people_index()
    game.current_emperor_pid = 1
    game.next_emperor_pid = 2
    game.crown_prince_pid = 2
    game.next_pid = 4
    game.emperor_id = game.harem_last_emperor_id = 1
    game.emperor = old.name
    game.emperor_age, game.emperor_hp, game.emperor_ab = old.age, old.hp, old.ability
    game.emperor_die = False
    game.empress_name = "张先后"
    game.emperor_empress = {1: "张先后"}
    game.consorts = [
        {"name": "赵旧妃", "surname": "赵", "title": "淑妃", "favor": 70.0},
    ]
    game.consort_names = ["赵旧妃"]
    game.dowager_name, game.dowager_alive = "", False
    game.waiqi = []
    # Neutral data, not an event/annual-method substitute; death occurs in the
    # original gamemin_emperor and the original find_successor selects id 2.
    game.event_list = [game.event_list[0]]
    return old, successor, elder


def direct_birth_draws(monkeypatch, mother_roll):
    original = random.random

    def directed():
        caller = sys._getframe(1).f_code
        if caller is FamilyMixin.gamemin_family_marriage_birth.__code__:
            return 0.0
        if caller is FamilyMixin.try_spawn_child.__code__:
            return 0.99  # A son, so real crown-prince selection consumes diborn.
        if caller is FamilyMixin._pick_child_mother.__code__:
            return mother_roll
        if caller is HaremMixin._harem_dowager_regency.__code__:
            return 0.99  # Keep the dowager alive for placement assertions.
        return original()

    monkeypatch.setattr(random, "random", directed)


def run_year(game):
    """Observe real calls and the widgets after real update_ui has returned."""
    trace, displays = [], []
    names = (
        "gamemin", "gamemin_emperor", "find_successor", "auto_accession",
        "dio", "gamemin_emperor_new", "_harem_new_emperor_check",
        "gamemin_family_marriage_birth", "_pick_child_mother",
        "update_crown_prince", "gamemin_military", "gamemin_eunuch",
        "gamemin_harem", "_harem_dowager_regency", "_harem_consort_yearly",
        "_harem_waiqi_yearly", "gamemin_finance", "update_ui",
    )
    watched = {getattr(DynastyApp, name).__code__: name for name in names}

    def observe(frame, event, arg):
        if frame.f_locals.get("self") is not game:
            return
        name = watched.get(frame.f_code)
        if event == "call" and name:
            trace.append(name)
        if event == "return" and name == "update_ui":
            displays.append({
                "emperor_id": game.emperor_id,
                "harem_id": game.harem_last_emperor_id,
                "empress": game.harem_panel_labels["中宫"].text(),
                "dowager": game.harem_panel_labels["太后"].text(),
            })

    previous = sys.getprofile()
    sys.setprofile(observe)
    try:
        game.gamemin()
    finally:
        sys.setprofile(previous)
    assert not game.timer.isActive()
    return trace, displays


@pytest.mark.parametrize("mother_roll,diborn", [(0.1, True), (0.7, False)])
def test_accession_birth_uses_new_harem_and_roundtrips(game, monkeypatch, tmp_path,
                                                    mother_roll, diborn):
    old, successor, elder = set_lineage(game)
    old_consort = game.consorts[0]
    direct_birth_draws(monkeypatch, mother_roll)
    # The real entry chain must not be accidentally replaced by a harness.
    assert game.auto_accession.__func__ is EmperorMixin.auto_accession
    assert game.dio.__func__ is EmperorMixin.dio
    assert game.gamemin_emperor_new.__func__ is EmperorMixin.gamemin_emperor_new
    trace, displays = run_year(game)

    assert not old.is_alive
    assert (game.current_emperor_pid, game.emperor_id, game.harem_last_emperor_id) == (2, 2, 2)
    newborns = [p for p in game.people if p.father_id == 2 and p.birth_year == game.year]
    assert len(newborns) == 1
    child = newborns[0]
    current_mothers = {game.empress_name, *game.consort_names}
    assert child.mother_name in current_mothers
    assert child.mother_name not in {"张先后", "赵旧妃"}
    assert child.is_diborn is diborn
    assert (child.mother_name == game.emperor_empress[2]) is diborn
    assert successor.mother_name == "张先后"  # Never rewrite historical mothers.
    assert game.emperor_empress[1] == "张先后"
    assert game.dowager_name == "张先后" and game.dowager_alive
    assert old_consort["favor"] == 70.0  # No birth boost/annual drift for old consorts.
    expected_heir = child if diborn else elder
    assert game.next_emperor_pid == expected_heir.id
    assert expected_heir.title == "太子" and expected_heir.is_heir
    birth_event = next(ev["event"] for ev in game.event_happened
                       if ev.get("subject") == child.name and ev.get("subject_role") == "皇子")
    assert child.mother_name in birth_event
    assert "张先后" not in birth_event and "赵旧妃" not in birth_event

    assert trace.index("auto_accession") < trace.index("dio") < trace.index("gamemin_emperor_new")
    assert trace.index("find_successor") < trace.index("auto_accession")
    assert trace.index("_harem_new_emperor_check") < trace.index("update_ui")
    assert trace.index("update_ui") < trace.index("gamemin_family_marriage_birth")
    # find_successor also calls update_crown_prince before accession; assert
    # the annual post-birth call, not that earlier old-emperor lookup.
    mother_index = trace.index("_pick_child_mother")
    assert trace.index("update_crown_prince", mother_index) > mother_index
    assert trace.index("gamemin_eunuch") < trace.index("gamemin_harem") < trace.index("gamemin_finance")
    for method in ("_harem_dowager_regency", "_harem_consort_yearly", "_harem_waiqi_yearly"):
        assert trace.count(method) == 1
        assert trace.index("gamemin_harem") < trace.index(method) < trace.index("gamemin_finance")
    assert len(displays) >= 2
    for display in displays:
        assert display["emperor_id"] == display["harem_id"] == 2
        assert display["empress"] == game.emperor_empress[2]
        assert "张先后" in display["dowager"]

    target = tmp_path / "accession.json"
    game.save_game_to_path(target)
    child_id, expected_heir_id = child.id, expected_heir.id
    expected_mother = child.mother_name
    child.mother_name, child.is_diborn = "must be restored", not diborn
    game.load_game_from_path(target)
    loaded = game.get_person_by_id(child_id)
    assert loaded.mother_name == expected_mother and loaded.is_diborn is diborn
    assert loaded.father_id == game.current_emperor_pid == 2
    assert game.harem_last_emperor_id == game.emperor_id == 2
    assert game.emperor_empress[2] in current_mothers
    game.update_crown_prince()
    assert game.next_emperor_pid == expected_heir_id
    print(json.dumps({
        "case": "empress" if diborn else "consort",
        "qt_platform": QApplication.platformName(),
        "father_mother": successor.mother_name,
        "child_mother": loaded.mother_name,
        "child_diborn": loaded.is_diborn,
        "child_id": child_id,
        "crown_pid_after_json_roundtrip": game.next_emperor_pid,
        "current_empress": game.emperor_empress[2],
        "current_consorts": game.consort_names,
        "dowager": game.dowager_name,
        "ui_refreshes": displays,
        "original_call_trace": trace,
    }, ensure_ascii=False))


def test_minor_accession_initializes_once_without_birth(game, monkeypatch):
    old, successor, _ = set_lineage(game, successor_age=8)
    direct_birth_draws(monkeypatch, 0.1)
    trace, displays = run_year(game)
    assert not old.is_alive and game.current_emperor_pid == successor.id
    assert successor.age == 9
    assert game.emperor_id == game.harem_last_emperor_id == 2
    assert game.dowager_name == "张先后" and game.harem_regency_active()
    assert not [p for p in game.people if p.birth_year == game.year]
    assert "_pick_child_mother" not in trace
    assert displays[0]["empress"] != "张先后"
    before = copy.deepcopy((game.empress_name, game.consorts, game.emperor_empress,
                            game.dowager_name, game.waiqi, game.event_happened))
    rng_before = random.getstate()
    game._harem_new_emperor_check()
    game._harem_new_emperor_check()
    assert random.getstate() == rng_before
    assert (game.empress_name, game.consorts, game.emperor_empress,
            game.dowager_name, game.waiqi, game.event_happened) == before


def test_same_generation_keeps_its_current_empress(game, monkeypatch):
    set_lineage(game)
    game.emperor_age = game.people[0].age = 40
    game.people[0].birth_year = game.year - 40
    game.emperor_hp = game.people[0].hp = 30
    direct_birth_draws(monkeypatch, 0.1)
    trace, displays = run_year(game)
    assert game.current_emperor_pid == 1
    assert game.emperor_id == game.harem_last_emperor_id == 1
    assert game.empress_name == "张先后" and not game.dowager_alive
    children = [p for p in game.people if p.father_id == 1 and p.birth_year == game.year]
    assert len(children) == 1
    assert children[0].mother_name == "张先后" and children[0].is_diborn
    assert "auto_accession" not in trace
    assert displays[0]["empress"] == "张先后"


@pytest.mark.parametrize("mother_roll", [0.1, 0.7])
def test_mismatched_loaded_generation_cannot_select_old_mothers(game, monkeypatch,
                                                             tmp_path, mother_roll):
    set_lineage(game)
    # A representable existing save state, not a new migration heuristic.
    game.emperor_id = 2
    game.current_emperor_pid = 2
    path = tmp_path / "pending-harem.json"
    game.save_game_to_path(path)
    game.load_game_from_path(path)
    direct_birth_draws(monkeypatch, mother_roll)
    before = copy.deepcopy((game.consorts, game.emperor_empress, game.event_happened))
    assert game._pick_child_mother() == ("", False)
    assert (game.consorts, game.emperor_empress, game.event_happened) == before
    assert game.harem_last_emperor_id == 1  # No guessed migration or historical rewrite.


def test_founder_without_investiture_has_no_inherited_mother(game, monkeypatch):
    assert game.emperor_id == 1 and game.harem_last_emperor_id is None
    assert not game.empress_name and not game.consort_names
    direct_birth_draws(monkeypatch, 0.1)
    assert game._pick_child_mother() == ("", False)
    game._harem_new_emperor_check()
    assert game.harem_last_emperor_id == game.emperor_id == 1
    assert not game.dowager_name and not game.dowager_alive
    assert game._pick_child_mother() == (game.emperor_empress[1], True)
