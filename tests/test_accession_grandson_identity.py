"""A06-F3:代位皇孙的真实继统身份与即位纪事。"""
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
from dynasty.models import Person


@pytest.fixture
def game(monkeypatch):
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    rng_state = random.getstate()
    random.seed(2026120106)

    def no_loop(*args, **kwargs):
        pytest.fail("F3 regression must not enter a Qt modal/main loop")

    monkeypatch.setattr(QDialog, "exec", no_loop)
    monkeypatch.setattr(QApplication, "exec", no_loop)
    monkeypatch.setattr("dynasty.mixins.emperor.roll_death_age", lambda: 70)
    window = DynastyApp()
    window.timer.stop()
    window.auto_run = False
    window.dynasty, window.emperor, window.yearNumber = "唐", "李先帝", "永安"
    window.gamestart()
    window.timer.stop()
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


def prepare_grandson_lineage(game):
    """帝1、已故嫡长子2、存活孙3；其余状态是可存档的真实局面。"""
    game.year = game.dynasty_age = 40
    emperor = Person(1, "李先帝", "M", -20, None, None, 1)
    deceased_son = Person(2, "李故太子", "M", 5, 1, None, 2)
    grandson = Person(3, "李承宗", "M", 35, 2, None, 3)
    emperor.age, emperor.hp, emperor.ability = 60, 1, 7
    emperor.title, emperor.zunhao, emperor.traits = "皇帝", "先帝尊号", ["恭俭"]
    deceased_son.age, deceased_son.hp = 34, 0
    deceased_son.is_alive, deceased_son.death_year = False, 39
    deceased_son.title = "太子"
    grandson.age, grandson.hp, grandson.ability = 5, 60, 7
    emperor.children = [deceased_son.id]
    deceased_son.children = [grandson.id]
    grandson.is_diborn = True
    game.people = [emperor, deceased_son, grandson]
    game.rebuild_people_index()

    game.current_emperor_pid = emperor.id
    game.next_pid = 4
    game.next_emperor_pid = game.crown_prince_pid = None
    game.emperor_id = game.harem_last_emperor_id = 7
    game.emperor, game.emperor_zunhao = emperor.name, emperor.zunhao
    game.emperor_age, game.emperor_hp, game.emperor_ab = emperor.age, emperor.hp, emperor.ability
    game.emperor_die, game.dynasty_die, game.ongame = False, False, True
    game.minor_accession, game.education_done = False, True
    game.dynasty_hp, game.treasury = 80.0, 1000.0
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
    return emperor, deceased_son, grandson


def observe_calls(game, run):
    """Observe original methods only; do not replace inheritance/text logic."""
    trace, text_inputs = [], []
    names = ("gamemin", "gamemin_emperor", "find_successor", "auto_accession",
             "dio", "gamemin_emperor_new", "_record_accession")
    codes = {getattr(DynastyApp, name).__code__: name for name in names}

    def observe(frame, event, arg):
        if event != "call":
            return
        if frame.f_locals.get("self") is game and frame.f_code in codes:
            trace.append(codes[frame.f_code])
        if frame.f_code is fl.accession_text.__code__:
            text_inputs.append((frame.f_locals["rel_kind"], frame.f_locals["is_crown"]))

    previous = sys.getprofile()
    sys.setprofile(observe)
    try:
        run()
    finally:
        sys.setprofile(previous)
    return trace, text_inputs


def accession_events(game):
    return [ev for ev in game.event_happened if "建元「" in ev.get("event", "")]


def test_real_grandson_find_successor_auto_accession_and_roundtrip(game, tmp_path):
    emperor, deceased_son, grandson = prepare_grandson_lineage(game)

    # This is the production succession path, before any direct accession call.
    assert game.find_successor() == grandson.id
    assert game.next_emperor_pid == grandson.id
    assert grandson.father_id == deceased_son.id == 2
    assert grandson.title == "太子"  # internal heir marker, not accession identity
    crown_events = [ev for ev in game.event_happened if ev.get("subject") == grandson.name]
    assert crown_events and crown_events[-1]["subject_role"] == "皇太孙"

    trace, text_inputs = observe_calls(game, game.gamemin)
    assert not emperor.is_alive
    assert trace.index("find_successor") < trace.index("auto_accession") < trace.index("dio")
    assert trace.index("dio") < trace.index("gamemin_emperor_new") < trace.index("_record_accession")

    assert (game.current_emperor_pid, game.emperor_id) == (grandson.id, 8)
    assert grandson.father_id == 2
    events = accession_events(game)
    assert len(events) == 1
    accession = events[0]
    print(json.dumps({"trace": trace, "text_inputs": text_inputs,
                      "accession": accession, "father_id": grandson.father_id}, ensure_ascii=False))
    assert accession["emperor_id"] == 8
    assert accession["emperor"] == grandson.zunhao == game.emperor_zunhao
    assert accession["time"] == fl.era_time(41, "永安", 10)
    assert ("皇孙" + grandson.name in accession["event"]
            or "故太子之子" + grandson.name in accession["event"])
    assert "太子" + grandson.name not in accession["event"]
    assert text_inputs == [("grandson", False)]

    assert len(game.listjson) == 1
    assert game.listjson[0]["pid"] == emperor.id
    assert game.listjson[0]["id"] == 7
    death_events = [ev for ev in game.event_happened
                    if "春秋" in ev.get("event", "") and "崩" in ev["event"]]
    assert len(death_events) == 1
    assert death_events[0]["emperor_id"] == 7
    assert death_events[0]["emperor"] == "先帝尊号"
    comments = [ev for ev in game.event_happened if ev["event"] == game.listjson[0]["shichen"]]
    assert len(comments) == 1 and comments[0]["emperor_id"] == 7
    assert game.crown_prince_pid is None

    expected_events = copy.deepcopy(game.event_happened)
    expected_record = copy.deepcopy(game.listjson)
    path = tmp_path / "grandson-accession.json"
    game.save_game_to_path(path)
    assert json.loads(path.read_text())["save_version"] == 2
    game.event_happened = []
    game.listjson = []
    game.load_game_from_path(path)
    assert game.event_happened == expected_events
    assert game.listjson == expected_record
    assert game.get_person_by_id(3).father_id == 2
    assert (game.current_emperor_pid, game.emperor_id) == (3, 8)
    assert game.get_person_by_id(1).children == [2]
    assert game.get_person_by_id(2).children == [3]
    print(json.dumps({"trace": trace, "text_inputs": text_inputs,
                      "accession": accession, "old_record": expected_record,
                      "father_id": 2, "roundtrip_events_equal": True}, ensure_ascii=False))


@pytest.mark.parametrize("relation", ["crown", "son", "younger_brother", "elder_brother", "collateral"])
def test_real_non_grandson_accession_keeps_existing_category(game, relation):
    emperor, _, successor = prepare_grandson_lineage(game)
    successor.age, successor.birth_year = 24, 16
    game.people = [emperor, successor]
    if relation in ("crown", "son"):
        successor.father_id, successor.generation = 1, 2
        emperor.children = [3]
        expected = "crown" if relation == "crown" else "son"
    elif "brother" in relation:
        father = Person(10, "李先考", "M", -60, None, None, 1)
        father.is_alive, father.hp, father.death_year, father.age = False, 0, 20, 80
        emperor.father_id = successor.father_id = father.id
        emperor.generation = successor.generation = 2
        successor.age = 40 if relation == "younger_brother" else 65
        successor.birth_year = 40 - successor.age
        father.children = [1, 3]
        emperor.children = []
        game.people.append(father)
        expected = relation  # F4 now preserves known sibling seniority.
    else:
        emperor.children = []
        successor.father_id = None
        expected = "collateral"
    game.rebuild_people_index()
    assert game.find_successor() == successor.id
    game.gamemin_emperor()
    assert game.next_emperor_pid == successor.id
    if relation == "son":
        # Explicit boundary input: find_successor normally marks every direct
        # heir as crown. A caller with an unappointed son still gets son prose.
        successor.title = ""
    trace, text_inputs = observe_calls(game, game.auto_accession)
    assert trace[0:3] == ["auto_accession", "dio", "gamemin_emperor_new"]
    assert text_inputs == [(expected, relation == "crown")]
    text = accession_events(game)[0]["event"]
    if relation == "crown":
        assert "太子" + successor.name in text
    elif relation == "son":
        assert "皇子" + successor.name in text and "太子" not in text
    elif "brother" in expected:
        title = "皇兄" if expected == "elder_brother" else "皇弟"
        assert title + successor.name in text
    else:
        assert "宗室" + successor.name in text
    assert (game.current_emperor_pid, game.emperor_id) == (3, 8)
    assert len(game.listjson) == 1 and game.listjson[0]["pid"] == 1


@pytest.mark.parametrize("template_index", [0, 1])
@pytest.mark.parametrize("rel_kind,is_crown,needle", [
    ("son", True, "皇太子"),
    ("son", False, "皇子"),
    ("brother", False, "宗室"),  # Legacy input has no seniority evidence.
    ("collateral", False, "宗室"),
])
def test_other_accession_relation_wording_is_unchanged(monkeypatch, template_index,
                                                     rel_kind, is_crown, needle):
    monkeypatch.setattr(fl, "pick", lambda *items: items[template_index % len(items)])
    text = fl.accession_text("宗3", "永安", rel_kind, 24, is_crown=is_crown)
    if rel_kind == "son" and is_crown:
        assert "皇太子" in text or "太子宗3" in text
    else:
        assert needle in text


@pytest.mark.parametrize("template_index", [0, 1])
def test_grandson_relation_wins_over_stale_crown_flag(monkeypatch, template_index):
    monkeypatch.setattr(fl, "pick", lambda *items: items[template_index % len(items)])
    text = fl.accession_text("宗3", "永安", "grandson", 5, is_crown=True)
    assert "皇孙宗3" in text or "故太子之子宗3" in text
    assert "太子宗3" not in text
