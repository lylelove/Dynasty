"""Bounded exhaustion fixtures, not a natural simulation of 53 full reigns.

Real resources, Person, death/evaluation/naming/archive, JSON persistence and
offscreen Qt consumers are used. Only Qt modal/main loops are substituted.
Selection-only controls use a small real-EmperorMixin/ResourcesMixin shell.
The default regression requires current source only, not an old git revision.
"""
import copy
import json
import os
import random

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QLabel

from dynasty import flavor as fl
from dynasty.app import DynastyApp
from dynasty.mixins.emperor import EmperorMixin
from dynasty.models import Person
from dynasty.resources import ResourcesMixin


class NamingGame(EmperorMixin, ResourcesMixin):
    def __init__(self, age=55):
        self.init_tang_resources()
        self.emperor_id, self.emperor_age = 2, age
        self.used_miaohao, self.listjson, self.people = [], [], []


def all_names(game):
    return (game.emperor_miaohao_founders + game.emperor_miaohao_prosperous
            + game.emperor_miaohao_stable + game.emperor_miaohao_decline)


def evaluation(merit=0, years=12, tags=(), fallen=False):
    return {"merit": merit, "reign_years": years, "tags": set(tags),
            "dynasty_fallen": fallen}


@pytest.fixture(autouse=True)
def preserve_rng():
    state = random.getstate()
    random.seed(20261201)
    yield
    random.setstate(state)


@pytest.fixture
def game(monkeypatch):
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"

    def no_loop(*args, **kwargs):
        pytest.fail("Unexpected modal/main event loop")

    monkeypatch.setattr(QApplication, "exec", no_loop)
    monkeypatch.setattr(QDialog, "exec", no_loop)
    window = DynastyApp()
    window.timer.stop()
    window.auto_run = False
    window.dynasty, window.emperor, window.yearNumber = "唐", "李今上", "承平"
    window.gamestart()
    window.timer.stop()
    window.people, window.listjson = [], []
    window.used_miaohao = list(all_names(window))
    assert len(window.used_miaohao) == len(set(window.used_miaohao)) == 53
    window.used_shihao, window.event_happened = [], []
    window.next_pid = 1
    try:
        yield window
    finally:
        for timer in window.findChildren(QTimer):
            timer.stop()
            assert not timer.isActive()
        window.close()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def prepare_round(game, age, years):
    """Install a bounded legal sibling succession, retaining earlier archives.

    This fills the 53-name used ledger directly; no fabricated 53-life history
    is claimed. Each round supplies a deceased father and a living brother,
    never a biologically impossible adult son of a child emperor.
    """
    game.year = game.dynasty_age = 2000 + len(game.listjson) * 100
    pid = game.next_pid
    father = Person(pid, f"李先考{pid}", "M", game.year - max(age, 20) - 25,
                    None, None, 1)
    father.age = game.year - father.birth_year - 1
    father.is_alive, father.hp, father.death_year = False, 0, game.year - 1
    ruler = Person(pid + 1, f"李今上{pid}", "M", game.year - age, pid, None, 2)
    brother = Person(pid + 2, f"李皇弟{pid}", "M", game.year - 20, pid, None, 2)
    father.children = [ruler.id, brother.id]
    ruler.age, ruler.hp, ruler.ability, ruler.traits = age, 1, 5, []
    ruler.title, ruler.zunhao = "皇帝", "唐今上"
    brother.age, brother.hp, brother.ability = 20, 50, 7
    game.people.extend([father, ruler, brother])
    game.rebuild_people_index()
    game.next_pid = pid + 3
    game.current_emperor_pid = ruler.id
    game.next_emperor_pid = game.crown_prince_pid = None
    game.emperor_id = game.harem_last_emperor_id = 54 + len(game.listjson)
    game.emperor, game.emperor_zunhao = ruler.name, ruler.zunhao
    game.emperor_age, game.emperor_hp, game.emperor_ab = age, 1, 5
    game.emperor_die, game.dynasty_die, game.ongame = False, False, True
    game.dynasty_hp, game.treasury = 60.0, 500.0
    game.amuse = game.hardworking = 50
    game.minor_accession, game.education_done = False, True
    game.jinian = years
    game.current_emperor_nianhao_history = [{"nianhao": "承平", "years": years}]
    game.reset_reign_fortune_tracking()
    game.event_list = [{"event": "是岁无事。"}]
    for name in ("court_posts", "local_posts", "military_posts", "eunuch_posts"):
        setattr(game, name, {})
    for name in ("ministers", "local_officials", "military_officials", "eunuchs", "scholars"):
        setattr(game, name, [])
    assert game.find_successor() is not None
    return ruler


def assert_display(game, monkeypatch, record):
    game._emperor_table_fill(game.emperor_list_table)
    assert game.emperor_list_table.item(len(game.listjson) - 1, 1).text() == record["miaohao"]
    seen = []

    def inspect(dialog):
        assert record["miaohao"] in dialog.windowTitle()
        seen.extend(label.text() for label in dialog.findChildren(QLabel))
        return 0

    with monkeypatch.context() as patch:
        patch.setattr(QDialog, "exec", inspect)
        game.show_emperor_shilu_dialog(record)
    assert any(record["miaohao"] in text for text in seen)
    if record["miaohao"].startswith("续宗"):
        assert fl.miaohao_gloss(record["miaohao"]) == ""


@pytest.mark.parametrize("rounds", [
    [(55, 12), (12, 1), (80, 40), (16, 2)],
    [(12, 1), (80, 40), (16, 2), (55, 12)],
    [(55, 1), (55, 12), (55, 12), (55, 12)],
    [(55, 12)] * 4,
], ids=["adult-child-elder-child", "child-elder-child-adult", "short-adult-then-adults",
        "consecutive-adults"])
def test_exhaustion_real_deaths_archives_display_and_json(game, monkeypatch, rounds):
    initial = list(game.used_miaohao)
    names = []
    for index, (age, years) in enumerate(rounds):
        ruler = prepare_round(game, age, years)
        previous = copy.deepcopy(game.listjson)
        used = list(game.used_miaohao)
        events_before = len(game.event_happened)
        game.year += 1
        game.event_happen()
        game.gamemin_emperor()
        record = game.listjson[-1]
        name = record["miaohao"]
        assert game.listjson[:-1] == previous
        assert name not in used and name not in names
        assert game.used_miaohao == used + [name]
        assert ruler.miaohao == name == game.miaohao
        assert ruler.shihao == record["shihao"]
        assert not ruler.is_alive and ruler.age == record["age"] == age + 1
        assert record["pid"] == ruler.id and record["jinian"] == years + 1
        assert record["merit"] == round(game._last_reign_merit["merit"], 2)
        assert record["verdict"] and record["shichen"]
        if age >= 45:
            assert not any(token in name + record["shihao"] for token in ("殇", "悼", "少", "冲", "沖"))
        deaths = [event["event"] for event in game.event_happened[events_before:]
                  if "春秋" in event["event"] and "崩" in event["event"]]
        assert len(deaths) == 1 and f"庙号{name}" in deaths[0]
        assert game.treasury == 480.0 and not game.dynasty_die
        assert_display(game, monkeypatch, record)
        game.gamemin_dynasty()
        names.append(name)
        # Real production serializer + real JSON text roundtrip + loader/fixups.
        # No shared save file, screenshot or long CLI is written/run.
        payload = json.loads(json.dumps(game.build_save_payload(), ensure_ascii=False))
        game.apply_save_payload(payload)
        assert game.used_miaohao == initial + names
        assert game.listjson == previous + [record]
        assert game.get_person_by_id(ruler.id).miaohao == name
        assert_display(game, monkeypatch, game.listjson[-1])
    assert len(names) == len(set(names)) == 4
    assert any(name.startswith("续宗（") for name in names)


@pytest.mark.parametrize("merit,fallen,pool_name", [
    (10, False, "prosperous"), (0, False, "stable"),
    (-5, False, "decline"), (0, True, "decline"),
])
def test_normal_pool_preserves_choice_and_rng(merit, fallen, pool_name):
    game = NamingGame()
    pool = getattr(game, "emperor_miaohao_" + pool_name)
    game.used_miaohao = [pool[0]]
    state = random.getstate()
    expected = random.choice(list(set(game._filter_posthumous_pool(pool, 55, 12))
                                  - set(game.used_miaohao)))
    after = random.getstate()
    random.setstate(state)
    game._assign_miaohao_from_merit(evaluation(merit, fallen=fallen))
    assert game.miaohao == expected and random.getstate() == after


def test_founder_choice_and_rng_unchanged():
    game = NamingGame()
    game.emperor_id = 1
    state = random.getstate()
    expected = random.choice(list(set(game.emperor_miaohao_founders)))
    after = random.getstate()
    random.setstate(state)
    game._assign_miaohao_from_merit(evaluation())
    assert game.miaohao == expected and random.getstate() == after
    assert game.miaohao in game.emperor_miaohao_founders


def test_qualified_original_fallback_pool_precedes_extension():
    game = NamingGame()
    game.used_miaohao = [name for name in all_names(game) if name != "文宗"]
    game._assign_miaohao_from_merit(evaluation(10))
    assert game.miaohao == "文宗"


def test_only_child_names_left_do_not_reenter_for_adult():
    game = NamingGame(age=80)
    game.used_miaohao = [name for name in all_names(game) if name != "殇宗"] + ["元宗"]
    game._assign_miaohao_from_merit(evaluation(years=40))
    assert game.miaohao == "续宗（1）"
    assert "殇宗" not in game.used_miaohao
    assert not game._posthumous_age_ok("殇宗", 80, 40)
    assert not game._posthumous_age_ok("悼宗", 80, 40)


def test_child_may_still_use_remaining_child_name():
    game = NamingGame(age=12)
    game.used_miaohao = [name for name in all_names(game) if name != "殇宗"]
    game._assign_miaohao_from_merit(evaluation(years=2))
    assert game.miaohao == "殇宗"


def test_existing_names_protected_without_rewriting_legacy_duplicates():
    game = NamingGame()
    game.used_miaohao = all_names(game) + ["元宗", "元宗", "续宗（1）", "续宗（3）"]
    # Explicit surviving records are evidence, not an inferred history repair.
    game.listjson = [{"miaohao": "续宗（2）"}, {"miaohao": "元宗"}]
    person = Person(1, "李先帝", "M", 0, None, None, 1)
    person.miaohao = "续宗（4）"
    game.people = [person]
    before = list(game.used_miaohao)
    archive = copy.deepcopy(game.listjson)
    state = random.getstate()
    for number in range(5, 205):
        game._assign_miaohao_from_merit(evaluation())
        assert game.miaohao == f"续宗（{number}）"
    assert random.getstate() == state  # No retry RNG or finite naming ceiling.
    assert game.used_miaohao[:len(before)] == before
    assert game.used_miaohao.count("元宗") == 2
    assert game.listjson == archive and person.miaohao == "续宗（4）"


def test_legacy_yuanzong_available_but_visible_owner_blocks_it():
    game = NamingGame()
    game.used_miaohao = all_names(game)
    game._assign_miaohao_from_merit(evaluation())
    assert game.miaohao == "元宗"
    game.used_miaohao = all_names(game)
    game.listjson = [{"miaohao": "元宗"}]
    game._assign_miaohao_from_merit(evaluation())
    assert game.miaohao == "续宗（1）"
