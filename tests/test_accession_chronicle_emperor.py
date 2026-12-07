"""A06-F1: real natural-death/accession/Qt refresh and JSON attribution.

Only modal/main event loops are forbidden. Lineage, a neutral annual event and
the death-age draw are fixture inputs; production succession, naming, harem,
annual methods, widgets and persistence are not replaced.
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
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.mixins.succession import SuccessionMixin
from dynasty.models import Person


@pytest.fixture
def game(monkeypatch):
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    rng = random.getstate()
    random.seed(2026120106)

    def no_loop(*args, **kwargs):
        pytest.fail("No modal/main Qt loop is permitted")

    monkeypatch.setattr(QDialog, "exec", no_loop)
    monkeypatch.setattr(QApplication, "exec", no_loop)
    window = DynastyApp()
    window.timer.stop()
    window.auto_run = False
    window.dynasty, window.emperor, window.yearNumber = "唐", "李先帝", "永安"
    window.gamestart()
    window.timer.stop()
    # Direct lifespan input, not an accession or succession implementation fake.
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
        random.setstate(rng)


def prepare_lineage(game, relation, age):
    game.year = game.dynasty_age = 40
    # Keep the real annual event path, but isolate accession assertions from
    # the unrelated in-reign honorific offer by honoring its production cooldown.
    game.zunhao_last_add_year = game.year
    old = Person(1, "李先帝", "M", -20, None, None, 2)
    successor = Person(2, "李嗣君", "M", 40 - age,
                       1 if relation == "son" else 3, None,
                       3 if relation == "son" else 2)
    old.age, old.hp, old.ability = 60, 1, 7
    old.title, old.zunhao, old.traits = "皇帝", "先帝尊号", ["恭俭"]
    successor.age, successor.hp, successor.ability = age, 60, 7
    successor.mother_name, successor.traits = "张先后", ["恭俭"]
    game.people = [old, successor]
    if relation == "son":
        old.children = [successor.id]
        successor.title, successor.is_heir = "太子", True
    else:
        father = Person(3, "李先考", "M", -45, None, None, 1)
        father.is_alive, father.hp, father.death_year = False, 0, 30
        father.children, old.father_id = [old.id, successor.id], father.id
        successor.has_title, successor.title_rank, successor.title_name = True, 1, "晋"
        game.people.append(father)
    game.rebuild_people_index()
    game.current_emperor_pid, game.next_pid = old.id, 4
    game.next_emperor_pid = game.crown_prince_pid = None
    game.emperor_id = game.harem_last_emperor_id = 7
    game.emperor, game.emperor_zunhao = old.name, old.zunhao
    game.emperor_age, game.emperor_hp, game.emperor_ab = 60, 1, 7
    game.emperor_die, game.dynasty_die, game.ongame = False, False, True
    game.minor_accession, game.education_done = False, True
    game.dynasty_hp, game.treasury = 80.0, 1000.0
    game.reset_reign_fortune_tracking()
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
    game.record_dynasty_hp_history()
    return old, successor


def accession_events(game):
    return [ev for ev in game.event_happened if "建元「" in ev["event"]]


def test_in_reign_zunhao_offer_respects_annual_cooldown(game, monkeypatch):
    prepare_lineage(game, "son", 24)
    game.year += 1  # The annual event runs one year after the fixture cooldown.
    assert game.year - game.zunhao_last_add_year == 1
    assert 0 < len(game.emperor_zunhao_frags) < game.ZUNHAO_MAX_SEGMENTS

    # Make the offer certain if the cooldown gate is accidentally bypassed.
    game.dynasty_hp, game.data_dynasty_hp_change = 100, 5
    monkeypatch.setattr("dynasty.mixins.naming.random.random", lambda: 0.0)
    before = (game.emperor_zunhao, game.dynasty_hp, game.zunhao_last_add_year)
    assert game.try_offer_zunhao() is None
    assert (game.emperor_zunhao, game.dynasty_hp, game.zunhao_last_add_year) == before


def assert_old_record(game, old):
    assert not old.is_alive and old.hp == 0 and old.death_year == 41
    assert len(game.listjson) == 1
    record = game.listjson[0]
    assert (record["id"], record["pid"], record["zunhao"]) == (7, old.id, "先帝尊号")
    assert record["empress"] == "张先后"
    assert record["nianhao_history"] == [{"nianhao": "永安", "years": 10}]
    assert record["miaohao"] == old.miaohao and record["shihao"] == old.shihao
    assert record["ling"] and record["shichen"]
    deaths = [ev for ev in game.event_happened if "春秋" in ev["event"] and "崩" in ev["event"]]
    comments = [ev for ev in game.event_happened if ev["event"] == record["shichen"]]
    assert len(deaths) == len(comments) == 1
    for event in deaths + comments:
        assert (event["emperor_id"], event["emperor"]) == (7, old.zunhao)
        assert event["time"] == fl.era_time(41, "永安", 10)
    return copy.deepcopy(record)


def observe_transition(game, run):
    trace, snapshots = [], []
    methods = ("gamemin", "gamemin_emperor", "find_successor", "auto_accession",
               "dio", "gamemin_emperor_new", "_record_accession",
               "_harem_new_emperor_check", "update_ui")
    watched = {getattr(DynastyApp, name).__code__: name for name in methods}

    def observe(frame, event, arg):
        if frame.f_locals.get("self") is not game or event != "call":
            return
        name = watched.get(frame.f_code)
        if name:
            trace.append(name)
        if name in ("_record_accession", "_harem_new_emperor_check", "update_ui"):
            snapshots.append((name, game.emperor_id, game.current_emperor_pid,
                              game.harem_last_emperor_id))

    previous = sys.getprofile()
    sys.setprofile(observe)
    try:
        run()
    finally:
        sys.setprofile(previous)
    return trace, snapshots


@pytest.mark.parametrize("relation,age,entry", [
    ("son", 24, "annual"), ("brother", 40, "annual"),
    ("son", 8, "annual"), ("son", 24, "dio"),
])
def test_accession_chronicle_uses_successor_id_and_roundtrips(
        game, tmp_path, relation, age, entry):
    old, successor = prepare_lineage(game, relation, age)
    for name, method in (("gamemin_emperor", EmperorMixin.gamemin_emperor),
                         ("find_successor", SuccessionMixin.find_successor),
                         ("auto_accession", EmperorMixin.auto_accession),
                         ("dio", EmperorMixin.dio),
                         ("save_game_to_path", PersistenceMixin.save_game_to_path)):
        assert getattr(game, name).__func__ is method

    def run():
        if entry == "annual":
            game.gamemin()  # Real annual entry; not a manually renamed UI path.
        else:
            # Direct dio boundary, NOT a UI entrance. Naming controls are set
            # explicitly as a caller would; current app exposes no manual
            # accession dialog/button (the annual path always auto-accesses).
            game.year += 1
            game.event_happen()
            game.gamemin_family_aging_death()
            game.gamemin_emperor()
            assert game.next_emperor_pid == successor.id and game.emperor_id == 7
            game.gamemin_dynasty()
            game.emperor, game.yearNumber = successor.name, "建元"
            game.commit_nianhao(game.yearNumber)
            game.dio()

    trace, snapshots = observe_transition(game, run)
    assert (game.current_emperor_pid, game.emperor_id, game.harem_last_emperor_id) == (2, 8, 8)
    assert successor.title == "皇帝" and successor.zunhao == game.emperor_zunhao
    old_record = assert_old_record(game, old)
    events = accession_events(game)
    assert len(events) == 1
    accession = events[0]
    print(json.dumps({"case": [relation, age, entry], "trace": trace,
                      "snapshots": snapshots, "accession": accession,
                      "old_record": old_record, "current_pid": game.current_emperor_pid,
                      "current_id": game.emperor_id}, ensure_ascii=False))
    assert accession["emperor"] == successor.zunhao != old.zunhao
    assert successor.name in accession["event"]
    assert accession["time"] == fl.era_time(41, "永安", 10)
    assert accession["emperor_id"] == game.emperor_id == 8
    assert ("_record_accession", 7, 2, 7) in snapshots
    assert ("_harem_new_emperor_check", 8, 2, 7) in snapshots
    assert all(eid == hid == 8 for name, eid, pid, hid in snapshots if name == "update_ui")
    assert trace.index("find_successor") < trace.index("dio") < trace.index("_record_accession")
    if entry == "annual":
        assert trace.index("auto_accession") < trace.index("dio")
        assert game.dynasty_hp_history[-1]["emperor_id"] == 8
    assert game.emperor_empress[7] == "张先后"
    assert game.emperor_empress[8] == game.empress_name != "张先后"
    assert game.current_emperor_nianhao_history == [{"nianhao": game.yearNumber, "years": 0}]

    # Guaranteed real successor event; no fabricated event append in this test.
    game.dynasty_hp = 30
    game._qiuyan_check()
    assert game.event_happened[-1]["emperor_id"] == 8
    assert game.event_happened[-1]["emperor"] == successor.zunhao
    expected_events = copy.deepcopy(game.event_happened)
    path = tmp_path / "accession.json"
    game.save_game_to_path(path)
    game.event_happened = []
    game.load_game_from_path(path)
    assert game.event_happened == expected_events
    assert accession_events(game) == [accession]
    assert game.listjson == [old_record]
    assert not game.get_person_by_id(old.id).is_alive
    assert (game.current_emperor_pid, game.emperor_id, game.harem_last_emperor_id) == (2, 8, 8)
    game.update_ui()  # Real offscreen widgets, including the event table.
    # The main view intentionally shows only the latest 50 events; the full
    # persisted ledger above, not visibility after many annual deaths, is F1.
    assert [game.event_table.item(i, 2).text()
            for i in range(game.event_table.rowCount())] == [
                ev["event"] for ev in game.event_happened[1:][-50:]]
    game.dynasty_hp = 80
    game.gamemin()
    assert game.emperor_id == 8 and game.listjson == [old_record]
    assert accession_events(game) == [accession]
    assert game.event_happened[len(expected_events)]["emperor_id"] == 8
    assert game.current_emperor_nianhao_history[0]["years"] == 1
    assert_old_record(game, game.get_person_by_id(old.id))
    print(json.dumps({"roundtrip": [relation, age, entry],
                      "accession": accession_events(game)[0],
                      "next_year": game.event_happened[len(expected_events)],
                      "old_record_unchanged": game.listjson == [old_record]}, ensure_ascii=False))


def test_founder_and_existing_chronicles_are_not_reassigned(game, tmp_path):
    assert game.emperor_id == 1 and game.listjson == []
    assert not accession_events(game)
    # Existing legacy misattribution is preserved, not retroactively repaired.
    legacy = {"time": "旧年", "emperor": "旧档尊号", "emperor_id": 7, "event": "旧档即位"}
    game.event_happened.append(copy.deepcopy(legacy))
    path = tmp_path / "legacy.json"
    game.save_game_to_path(path)
    game.load_game_from_path(path)
    assert game.event_happened[-1] == legacy
    assert game.emperor_id == 1
