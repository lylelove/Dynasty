"""A06-F2: crown-announcement history belongs to one emperor's reign.

Real offscreen app, annual natural death/accession, harem, succession and JSON.
Only lifespan and caller-scoped birth/sex/mother draws are directed inputs.
No external baseline, audit script, business-method fake or event-loop entry.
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

from dynasty import flavor as fl
from dynasty.app import DynastyApp
from dynasty.mixins.emperor import EmperorMixin
from dynasty.mixins.family import FamilyMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.mixins.succession import SuccessionMixin
from dynasty.models import Person


@pytest.fixture
def game(monkeypatch):
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    state = random.getstate()
    random.seed(20261201062)

    def no_loop(*args, **kwargs):
        pytest.fail("No Qt modal/main event loop is permitted")

    monkeypatch.setattr(QDialog, "exec", no_loop)
    monkeypatch.setattr(QApplication, "exec", no_loop)
    window = DynastyApp()
    window.timer.stop()
    window.auto_run = False
    window.dynasty, window.emperor, window.yearNumber = "唐", "李先帝", "永安"
    window.gamestart()
    window.timer.stop()
    monkeypatch.setattr("dynasty.mixins.emperor.roll_death_age", lambda: 70)
    try:
        yield window
    finally:
        for timer in window.findChildren(QTimer):
            timer.stop()
            assert not timer.isActive()
        window.close()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        random.setstate(state)


def birth_draws(monkeypatch, *, enabled):
    original = random.random

    def directed():
        caller = sys._getframe(1).f_code
        if caller is FamilyMixin.gamemin_family_marriage_birth.__code__:
            return 0.2 if enabled else 0.99  # One birth, not twins.
        if caller is FamilyMixin.try_spawn_child.__code__:
            return 0.99  # Son.
        if caller is FamilyMixin._pick_child_mother.__code__:
            return 0.1  # Current empress, not the previous harem.
        if caller is HaremMixin._harem_dowager_regency.__code__:
            return 0.99  # Keep the dowager alive for identity assertions.
        return original()

    monkeypatch.setattr(random, "random", directed)


def prepare(game, *, child=True):
    game.year = game.dynasty_age = 10
    old = Person(1, "李先帝", "M", -50, None, None, 1)
    successor = Person(2, "李嗣君", "M", -14, 1, None, 2)
    old.age, old.hp, old.ability = 60, 1, 7
    old.title, old.zunhao, old.traits = "皇帝", "先帝尊号", ["恭俭"]
    successor.age, successor.hp, successor.ability = 24, 60, 7
    successor.mother_name, successor.is_diborn = "张先后", True
    successor.traits = ["恭俭"]
    old.children = [2]
    game.people = [old, successor]
    if child:
        son = Person(3, "李长儿", "M", 7, 2, None, 3)
        son.age, son.hp, son.mother_name = 3, 60, "周旧邸夫人"
        successor.children = [3]
        game.people.append(son)
    game.rebuild_people_index()
    game.current_emperor_pid, game.next_pid = 1, 4
    game.next_emperor_pid = game.crown_prince_pid = None
    game.emperor_id = game.harem_last_emperor_id = 7
    game.emperor, game.emperor_zunhao = old.name, old.zunhao
    game.emperor_age, game.emperor_hp, game.emperor_ab = 60, 1, 7
    game.emperor_die, game.dynasty_die, game.ongame = False, False, True
    game.minor_accession, game.education_done = False, True
    game.dynasty_hp, game.treasury = 80.0, 1000.0
    game.amuse = game.hardworking = 50
    game.jinian = 10
    game.current_emperor_nianhao_history = [{"nianhao": "永安", "years": 9}]
    game.empress_name, game.emperor_empress = "张先后", {7: "张先后"}
    game.consorts = [{"name": "赵旧妃", "surname": "赵", "title": "淑妃", "favor": 70.0}]
    game.consort_names = ["赵旧妃"]
    game.dowager_name, game.dowager_alive, game.waiqi = "", False, []
    game.event_list = [{"event": "是岁无事。"}]
    game.event_happened = [{"event": "国史起笔"}]
    game.listjson, game.dynasty_hp_history = [], []
    game.reset_reign_fortune_tracking()
    game.record_dynasty_hp_history()
    # Establish prior-reign history through production, not a seeded cache.
    game.update_crown_prince()
    assert game.crown_prince_pid == game.next_emperor_pid == successor.id
    assert successor.title == "太子" and successor.is_heir
    assert crowns(game, 7)[0]["event"] == fl.crown_prince_text(
        successor.name, "son", True, first=True)
    return old, successor


def crowns(game, eid=8):
    return [ev for ev in game.event_happened
            if ev.get("emperor_id") == eid
            and ev.get("subject_role") in ("皇太子", "皇太孙")]


def roundtrip(game, path):
    expected = copy.deepcopy(game.event_happened)
    cache = game.crown_prince_pid
    game.save_game_to_path(path)
    assert json.loads(path.read_text())["attrs"]["crown_prince_pid"] == cache
    game.crown_prince_pid, game.event_happened = -999, []
    game.load_game_from_path(path)
    assert game.crown_prince_pid == cache
    assert game.event_happened == expected  # Never back-edit prior chronicles.


def observe(game, run):
    names = ("gamemin", "gamemin_emperor", "find_successor", "auto_accession",
             "dio", "gamemin_emperor_new", "_record_accession",
             "_harem_new_emperor_check", "update_ui",
             "gamemin_family_marriage_birth", "update_crown_prince")
    watched = {getattr(DynastyApp, name).__code__: name for name in names}
    trace, states = [], []

    def profile(frame, event, arg):
        if event != "call" or frame.f_locals.get("self") is not game:
            return
        name = watched.get(frame.f_code)
        if name:
            trace.append(name)
            states.append((name, game.emperor_id, game.current_emperor_pid,
                           game.harem_last_emperor_id, game.crown_prince_pid))

    previous = sys.getprofile()
    sys.setprofile(profile)
    try:
        run()
    finally:
        sys.setprofile(previous)
    return trace, states


@pytest.mark.parametrize("child", [True, False], ids=["existing-son", "later-son"])
def test_annual_first_crown_then_real_diborn_birth_and_json(game, monkeypatch, tmp_path, child):
    old, successor = prepare(game, child=child)
    for name, method in (("gamemin_emperor", EmperorMixin.gamemin_emperor),
                         ("update_crown_prince", SuccessionMixin.update_crown_prince),
                         ("auto_accession", EmperorMixin.auto_accession),
                         ("_harem_new_emperor_check", HaremMixin._harem_new_emperor_check),
                         ("save_game_to_path", PersistenceMixin.save_game_to_path)):
        assert getattr(game, name).__func__ is method
    prior_crown = copy.deepcopy(crowns(game, 7))
    birth_draws(monkeypatch, enabled=False)
    trace, states = observe(game, game.gamemin)
    assert not old.is_alive and old.death_year == 11
    assert (game.current_emperor_pid, game.emperor_id, game.harem_last_emperor_id) == (2, 8, 8)
    assert successor.title == "皇帝" and not successor.is_heir and successor.title_rank == 0
    assert crowns(game, 7) == prior_crown
    assert len(crowns(game)) == int(child)
    if child:
        assert crowns(game)[0]["event"] == fl.crown_prince_text(
            "李长儿", "son", False, first=True)
        assert game.crown_prince_pid == game.next_emperor_pid == 3
        assert game.get_person_by_id(3).title == "太子"
    else:
        assert game.crown_prince_pid is game.next_emperor_pid is None
    accession = next(ev for ev in game.event_happened if "建元「" in ev["event"])
    assert "太子" + successor.name in accession["event"]
    assert (accession["emperor_id"], accession["emperor"]) == (8, successor.zunhao)
    assert accession["time"] == fl.era_time(11, "永安", 10)
    assert ("_record_accession", 7, 2, 7, 2) in states
    assert ("_harem_new_emperor_check", 8, 2, 7, None) in states
    assert trace.index("find_successor") < trace.index("auto_accession") < trace.index("dio")
    birth_index = trace.index("gamemin_family_marriage_birth")
    assert trace.index("_harem_new_emperor_check") < birth_index
    assert trace.index("update_crown_prince", birth_index) > birth_index
    record = copy.deepcopy(game.listjson)
    assert len(record) == 1 and (record[0]["id"], record[0]["pid"]) == (7, 1)
    assert record[0]["empress"] == game.emperor_empress[7] == "张先后"
    assert game.dowager_name == "张先后" and game.dowager_alive
    assert game.emperor_empress[8] == game.empress_name != "张先后"
    roundtrip(game, tmp_path / "after-accession.json")
    events = copy.deepcopy(game.event_happened)
    game.update_ui()
    game.update_crown_prince()
    game.update_crown_prince()
    assert game.event_happened == events
    # A real birth from the new empress: legitimate same-reign replacement,
    # or first appointment after a whole year without a son.
    birth_draws(monkeypatch, enabled=True)
    game.gamemin()
    newborns = [p for p in game.people if p.father_id == 2 and p.birth_year == game.year]
    assert len(newborns) == 1
    son = newborns[0]
    assert son.is_diborn and son.mother_name == game.emperor_empress[8]
    assert son.mother_name not in {"张先后", "赵旧妃"}
    assert game.crown_prince_pid == game.next_emperor_pid == son.id
    assert son.title == "太子" and son.is_heir
    assert crowns(game)[-1]["event"] == fl.crown_prince_text(
        son.name, "son", True, first=not child)
    assert len(crowns(game)) == 1 + int(child)
    assert game.listjson == record
    roundtrip(game, tmp_path / "after-diborn.json")
    events = copy.deepcopy(game.event_happened)
    game.update_crown_prince()
    game.update_ui()
    assert game.event_happened == events
    print(json.dumps({"child_before_accession": child, "trace": trace,
                      "states": states, "crowns": crowns(game),
                      "accession": accession}, ensure_ascii=False))


@pytest.mark.parametrize("child", [True, False], ids=["son", "no-son"])
@pytest.mark.parametrize("legacy", [False, True], ids=["new-save", "legacy-self-cache"])
def test_json_boundary_before_first_crown(game, monkeypatch, tmp_path, child, legacy):
    prepare(game, child=child)
    birth_draws(monkeypatch, enabled=False)
    # Real annual prefix, stopping at a serializable pre-first-crown boundary.
    game.year += 1
    game.event_happen()
    game.gamemin_family_aging_death()
    game.gamemin_emperor()
    assert game.emperor_die and game.next_emperor_pid == 2
    game.gamemin_dynasty()
    game.auto_accession()
    assert game.crown_prince_pid is None
    if legacy:
        # Exact pre-fix residue. Everything else is a real successful accession.
        game.crown_prince_pid = game.current_emperor_pid
    assert not crowns(game)
    roundtrip(game, tmp_path / "before-first.json")
    history = copy.deepcopy(game.event_happened)
    game.gamemin_family_marriage_birth()
    game.update_crown_prince()
    if not child:
        assert game.crown_prince_pid is None
        assert game.next_emperor_pid is None and game.event_happened == history
        roundtrip(game, tmp_path / "still-childless.json")
        birth_draws(monkeypatch, enabled=True)
        game.gamemin_family_marriage_birth()
        game.update_crown_prince()
    rightful = game.get_person_by_id(game.next_emperor_pid)
    assert crowns(game)[0]["event"] == fl.crown_prince_text(
        rightful.name, "son", rightful.is_diborn, first=True)
    assert len(crowns(game)) == 1
    roundtrip(game, tmp_path / "first-crown.json")
    before = copy.deepcopy(game.event_happened)
    game.update_crown_prince()
    game.update_crown_prince()
    assert game.event_happened == before


def test_same_emperor_childless_gap_retains_prior_appointment(game, monkeypatch, tmp_path):
    old, successor = prepare(game)
    game.emperor_hp = old.hp = 30
    # No succession: a previously appointed son dies; no candidate is not a
    # new reign. A later younger son is correctly a replacement, even on load.
    successor.is_alive, successor.hp, successor.death_year = False, 0, game.year
    # The deceased son's son would legally substitute, so mark that line dead.
    grandson = game.get_person_by_id(3)
    grandson.is_alive, grandson.hp, grandson.death_year = False, 0, game.year
    before = copy.deepcopy(game.event_happened)
    game.update_crown_prince()
    assert game.next_emperor_pid is None and game.crown_prince_pid == 2
    assert game.event_happened == before
    roundtrip(game, tmp_path / "same-reign-gap.json")
    game.update_crown_prince()
    assert game.crown_prince_pid == 2 and game.event_happened == before
    # Missing emperor data on a check must not be mistaken for accession.
    game.current_emperor_pid = None
    game.update_crown_prince()
    assert game.crown_prince_pid == 2 and game.event_happened == before
    game.current_emperor_pid = 1
    new_son = Person(game.next_pid, "李幼子", "M", game.year, 1, None, 2)
    game._register_person(new_son)
    game.next_pid += 1
    game.get_person_by_id(1).children.append(new_son.id)
    game.update_crown_prince()
    assert game.crown_prince_pid == game.next_emperor_pid == new_son.id
    assert crowns(game, 7)[-1]["event"] == fl.crown_prince_text(
        new_son.name, "son", False, first=False)
    assert len(crowns(game, 7)) == 2
    game.update_crown_prince()
    assert len(crowns(game, 7)) == 2
