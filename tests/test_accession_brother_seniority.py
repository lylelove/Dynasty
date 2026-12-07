"""A06-F4: sibling seniority affects accession prose, never candidate choice.

Real offscreen Qt, lineage, succession, annual death/accession and JSON IO.
Only the lifespan draw and (in template unit tests) prose sampling are inputs.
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
    rng_state = random.getstate()
    random.seed(2026120106)

    def no_loop(*args, **kwargs):
        pytest.fail("F4 regression must not enter a Qt modal/main event loop")

    monkeypatch.setattr(QDialog, "exec", no_loop)
    monkeypatch.setattr(QApplication, "exec", no_loop)
    window = DynastyApp()
    window.timer.stop()
    window.auto_run = False
    window.dynasty, window.emperor, window.yearNumber = "唐", "宗1", "永安"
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
        random.setstate(rng_state)


def prepare_siblings(game, successor_birth=-2):
    """Common father10, di emperor1 born0, shu sibling2; no descendants."""
    game.year = game.dynasty_age = 40
    father = Person(10, "宗先考", "M", -30, None, None, 1)
    emperor = Person(1, "宗1", "M", 0, 10, None, 2)
    successor = Person(2, "宗2", "M", successor_birth, 10, None, 2)
    father.children = [2, 1]
    father.is_alive, father.hp, father.death_year, father.age = False, 0, 39, 69
    emperor.age, emperor.hp, emperor.ability = 40, 1, 7
    emperor.title, emperor.zunhao, emperor.traits = "皇帝", "先帝尊号", ["恭俭"]
    emperor.is_diborn, successor.is_diborn = True, False
    successor.age, successor.hp, successor.ability = 40 - successor_birth, 60, 7
    successor.traits = ["恭俭"]
    game.people = [father, emperor, successor]
    game.rebuild_people_index()
    game.current_emperor_pid, game.next_pid = emperor.id, 11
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
    return father, emperor, successor


def observe_transition(game, run):
    """Profile real methods, including candidate returns; replace no business code."""
    names = ("gamemin", "gamemin_emperor", "find_successor", "auto_accession",
             "dio", "gamemin_emperor_new", "_record_accession")
    codes = {getattr(DynastyApp, name).__code__: name for name in names}
    trace, candidates, text_inputs = [], [], []

    def observe(frame, event, arg):
        if frame.f_locals.get("self") is game and frame.f_code in codes:
            if event == "call":
                trace.append(codes[frame.f_code])
            elif event == "return" and codes[frame.f_code] == "find_successor":
                candidates.append(arg)
        if event == "call" and frame.f_code is fl.accession_text.__code__:
            text_inputs.append((frame.f_locals["rel_kind"], frame.f_locals["is_crown"]))

    previous = sys.getprofile()
    sys.setprofile(observe)
    try:
        run()
    finally:
        sys.setprofile(previous)
    return trace, candidates, text_inputs


def accession_events(game):
    return [ev for ev in game.event_happened if "建元「" in ev.get("event", "")]


@pytest.mark.parametrize("successor_birth,relation,title", [
    (-2, "elder_brother", "皇兄"), (2, "younger_brother", "皇弟"),
], ids=["elder", "younger"])
def test_real_sibling_accession_and_json_roundtrip(game, tmp_path,
                                                   successor_birth, relation, title):
    father, emperor, successor = prepare_siblings(game, successor_birth)
    for name, method in (("find_successor", SuccessionMixin.find_successor),
                         ("auto_accession", EmperorMixin.auto_accession),
                         ("dio", EmperorMixin.dio),
                         ("save_game_to_path", PersistenceMixin.save_game_to_path)):
        assert getattr(game, name).__func__ is method
    # The younger di son lawfully precedes the older shu son. Keep this rule.
    assert [p.id for p in game.get_sons_by_birth(father)] == [1, 2]
    assert game.find_heir_of_line(father).id == emperor.id
    assert emperor.children == successor.children == []
    assert emperor.father_id == successor.father_id == father.id == 10
    assert game.find_successor() == successor.id == 2
    assert game.next_emperor_pid is None  # Collateral candidate is not a crown prince.
    historical = copy.deepcopy(game.event_happened)
    former_crown_pid = game.crown_prince_pid

    trace, candidates, text_inputs = observe_transition(game, game.gamemin)
    assert candidates == [2]
    assert trace.index("find_successor") < trace.index("auto_accession") < trace.index("dio")
    assert trace.index("dio") < trace.index("gamemin_emperor_new") < trace.index("_record_accession")
    assert not emperor.is_alive and emperor.death_year == 41
    assert (game.current_emperor_pid, game.emperor_id) == (2, 8)
    assert successor.father_id == emperor.father_id == 10
    assert len(accession_events(game)) == 1
    accession = accession_events(game)[0]
    print(json.dumps({"trace": trace, "candidates": candidates, "text_inputs": text_inputs,
                      "successor_birth": successor.birth_year, "deceased_birth": emperor.birth_year,
                      "accession": accession}, ensure_ascii=False))
    assert title + successor.name in accession["event"]
    assert ("皇弟" if title == "皇兄" else "皇兄") not in accession["event"]
    assert text_inputs == [(relation, False)]
    assert (accession["emperor_id"], accession["emperor"], accession["time"]) == (
        8, successor.zunhao, fl.era_time(41, "永安", 10))
    assert game.event_happened[:len(historical)] == historical
    assert len(game.listjson) == 1
    assert (game.listjson[0]["id"], game.listjson[0]["pid"]) == (7, emperor.id)
    deaths = [ev for ev in game.event_happened if "春秋" in ev.get("event", "") and "崩" in ev["event"]]
    assert len(deaths) == 1 and deaths[0]["emperor_id"] == 7
    # F2 clears the former reign's cache at accession, not for the whole year:
    # real births and crown selection run later in gamemin. Do not depend on
    # disposable UI prose consuming enough simulation RNG to avoid a birth.
    crown_pid = game.crown_prince_pid
    assert crown_pid not in (emperor.id, successor.id)
    if former_crown_pid is not None:
        assert crown_pid != former_crown_pid
    if crown_pid is not None:
        crown = game.get_person_by_id(crown_pid)
        assert crown is not None and crown.is_alive and crown.gender == "M"
        assert crown.father_id == successor.id and crown.id in successor.children
        assert crown.birth_year == game.year
        assert game.find_heir_of_line(successor).id == crown_pid
        assert crown.title == "太子" and crown.is_heir
        assert game.next_emperor_pid == crown_pid
        crown_events = [ev for ev in game.event_happened
                        if ev.get("subject") == crown.name
                        and ev.get("subject_role") == "皇太子"]
        assert crown_events and all(ev["emperor_id"] == 8 for ev in crown_events)
        assert all(game.event_happened.index(ev) > game.event_happened.index(accession)
                   for ev in crown_events)
    print(json.dumps({"relation": relation, "year_end_crown_pid": crown_pid,
                      "new_emperor_children": successor.children}, ensure_ascii=False))

    events, records = copy.deepcopy(game.event_happened), copy.deepcopy(game.listjson)
    path = tmp_path / "sibling-accession.json"
    game.save_game_to_path(path)
    payload = json.loads(path.read_text())
    assert payload["save_version"] == 2
    assert payload["attrs"]["event_happened"] == events
    game.event_happened, game.listjson = [], []
    game.load_game_from_path(path)
    assert game.event_happened == events and game.listjson == records
    assert (game.current_emperor_pid, game.emperor_id) == (2, 8)
    assert game.crown_prince_pid == crown_pid
    assert game.get_person_by_id(1).father_id == game.get_person_by_id(2).father_id == 10
    print(json.dumps({"relation": relation, "roundtrip_events_equal": True,
                      "accession": accession_events(game)[0]}, ensure_ascii=False))


@pytest.mark.parametrize("relation", ["crown", "son", "grandson", "collateral"])
def test_real_non_sibling_relations_are_preserved(game, relation):
    _, emperor, successor = prepare_siblings(game)
    game.people = [emperor, successor]
    emperor.father_id, emperor.birth_year, emperor.age = None, -20, 60
    game.emperor_age = emperor.age
    successor.birth_year, successor.age = 16, 24
    if relation in ("crown", "son"):
        emperor.children = [2]
        successor.father_id, successor.generation = 1, 3
    elif relation == "grandson":
        son = Person(3, "宗故子", "M", 5, 1, None, 3)
        son.is_alive, son.hp, son.death_year, son.age = False, 0, 39, 34
        son.children, emperor.children = [2], [3]
        successor.father_id, successor.birth_year, successor.age, successor.generation = 3, 35, 5, 4
        game.people.append(son)
    else:
        successor.father_id = None
    game.rebuild_people_index()
    assert game.find_successor() == successor.id
    game.gamemin_emperor()
    assert not emperor.is_alive and game.next_emperor_pid == successor.id
    if relation == "son":
        successor.title = ""  # Explicit unappointed-son interface input, not a UI path.
    trace, _, text_inputs = observe_transition(game, game.auto_accession)
    assert trace[:3] == ["auto_accession", "dio", "gamemin_emperor_new"]
    assert text_inputs == [(relation, relation == "crown")]
    text = accession_events(game)[0]["event"]
    if relation == "crown":
        assert "太子" + successor.name in text
    elif relation == "son":
        assert "皇子" + successor.name in text and "太子" not in text
    elif relation == "grandson":
        assert "皇孙" + successor.name in text or "故太子之子" + successor.name in text
        assert "太子" + successor.name not in text
    else:
        assert "宗室" + successor.name in text
    assert (game.current_emperor_pid, game.emperor_id) == (2, 8)
    assert game.crown_prince_pid is None


@pytest.mark.parametrize("template_index", [0, 1])
@pytest.mark.parametrize("relation,title", [
    ("elder_brother", "皇兄"), ("younger_brother", "皇弟"), ("brother", "宗室"),
])
def test_both_sibling_templates_and_legacy_interface(monkeypatch, template_index, relation, title):
    monkeypatch.setattr(fl, "pick", lambda *items: items[template_index % len(items)])
    text = fl.accession_text("宗2", "永安", relation, 42, is_crown=True)
    assert title + "宗2" in text
    assert "太子宗2" not in text
    if relation != "younger_brother":
        assert "皇弟" not in text and "兄终弟及" not in text
    if relation != "elder_brother":
        assert "皇兄" not in text


@pytest.mark.parametrize("missing_on", ["emperor", "successor", "both"])
@pytest.mark.parametrize("value", ["absent", None, "-2", False])
def test_missing_birth_information_is_neutral_at_record_boundary(game, missing_on, value):
    _, emperor, successor = prepare_siblings(game)
    # _record_accession is the narrow public-code boundary; succession sorting
    # requires birth_year and is deliberately not claimed to support bad saves.
    for person in (emperor, successor):
        if missing_on == "both" or (person is emperor) == (missing_on == "emperor"):
            if value == "absent":
                del person.birth_year
            else:
                person.birth_year = value
    game.current_emperor_pid, game.emperor, game.emperor_age = 2, successor.name, successor.age
    before = copy.deepcopy(game.event_happened)
    game._record_accession(1, True, 8)
    assert game.event_happened[:-1] == before
    text = game.event_happened[-1]["event"]
    assert "宗室宗2" in text
    assert all(word not in text for word in ("皇兄", "皇弟", "兄终弟及", "太子宗2"))


@pytest.mark.parametrize("emperor_id,relation,title", [
    (1, "younger_brother", "皇弟"), (3, "elder_brother", "皇兄"),
])
def test_same_birth_year_uses_existing_id_seniority_convention(game, emperor_id, relation, title):
    father, emperor, successor = prepare_siblings(game, successor_birth=0)
    emperor.id, father.children = emperor_id, [emperor_id, successor.id]
    game.rebuild_people_index()
    game.current_emperor_pid = successor.id
    _, _, text_inputs = observe_transition(game, lambda: game._record_accession(emperor.id, False, 8))
    assert text_inputs == [(relation, False)]
    assert title + successor.name in game.event_happened[-1]["event"]
