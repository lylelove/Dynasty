"""Natural-death burial decisions with the real offscreen Qt/succession paths.

Only Qt modal/main loops are replaced. Fixtures bound the lineage and event
data; no death, succession, posthumous-heir, finance or terminal method is faked.
No project saves, screenshots or long-running simulation loops are used.
"""
import copy
import os
import random

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QLabel

from dynasty import flavor as fl
from dynasty.app import DynastyApp
from dynasty.mixins.emperor import EmperorMixin
from dynasty.mixins.succession import SuccessionMixin
from dynasty.models import Person


@pytest.fixture
def game(monkeypatch):
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    rng = random.getstate()
    random.seed(20261201)

    def no_loop(*args, **kwargs):
        pytest.fail("No modal/main event loop is permitted")

    monkeypatch.setattr(QDialog, "exec", no_loop)
    monkeypatch.setattr(QApplication, "exec", no_loop)
    window = DynastyApp()
    window.timer.stop()
    window.auto_run = False
    window.dynasty, window.emperor, window.yearNumber = "唐", "李幼帝", "贞观"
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
        random.setstate(rng)


def prepare_death(game, *, age=12, sibling=False):
    """A legal 13-year-old sole male, or his legal living younger brother.

    The father is dead; no adult mating, adoption or cached heir is needed to
    make the extinction fixture. The brother is collateral, not a biologically
    impossible son of a twelve-year-old emperor.
    """
    game.year = game.dynasty_age = 10
    father = Person(1, "李先考", "M", -40, None, None, 1)
    father.is_alive, father.hp, father.death_year = False, 0, 0
    emperor = Person(2, game.emperor, "M", 10 - age, 1, None, 2)
    emperor.age, emperor.hp, emperor.ability = age, 1, 5
    emperor.title, emperor.zunhao, emperor.traits = "皇帝", game.emperor_zunhao, []
    father.children = [2]
    game.people = [father, emperor]
    brother = None
    if sibling:
        brother = Person(3, "李皇弟", "M", 1, 1, None, 2)
        brother.age, brother.hp, brother.ability = 9, 60, 7
        brother.has_title, brother.title_rank, brother.title_name = True, 1, "晋"
        father.children.append(3)
        game.people.append(brother)
    game.rebuild_people_index()
    game.current_emperor_pid, game.next_pid = 2, 4
    game.next_emperor_pid = game.crown_prince_pid = None
    game.emperor_age, game.emperor_hp, game.emperor_ab = age, 1, 5
    game.emperor_id = game.harem_last_emperor_id = 2
    game.emperor_die, game.dynasty_die, game.ongame = False, False, True
    game.dynasty_hp, game.treasury = 60.0, 100.0
    game.amuse = game.hardworking = 50
    game.reset_reign_fortune_tracking()
    game.jinian = 2
    game.current_emperor_nianhao_history = [{"nianhao": "贞观", "years": 2}]
    game.event_happened = [{"event": "国史起笔"}]
    game.listjson = []
    game._current_ling = "旧值不得沿用陵"
    game.dynasty_hp_history = []
    game.record_dynasty_hp_history()
    game.event_list = [{"event": "是岁无事。"}]
    # Vacant offices keep unrelated terminal-year official scandals from
    # changing fortune after the already-rendered terminal snapshot.
    for name in ("court_posts", "local_posts", "military_posts", "eunuch_posts"):
        setattr(game, name, {})
    for name in ("ministers", "local_officials", "military_officials", "eunuchs", "scholars"):
        setattr(game, name, [])
    assert game.find_successor.__func__ is SuccessionMixin.find_successor
    assert game.gamemin_emperor.__func__ is EmperorMixin.gamemin_emperor
    return emperor, brother


def assert_obituary(game, emperor, *, buried):
    assert not emperor.is_alive and emperor.hp == 0
    assert emperor.death_year == game.year
    assert len(game.listjson) == 1
    record = game.listjson[0]
    assert (record["pid"], record["age"], record["jinian"]) == (emperor.id, emperor.age, 3)
    assert record["miaohao"] == emperor.miaohao != ""
    assert record["shihao"] == emperor.shihao != ""
    assert record["verdict"] and record["shichen"]
    texts = [event["event"] for event in game.event_happened]
    obituaries = [text for text in texts if "春秋" in text and "崩" in text]
    assert len(obituaries) == 1
    assert texts.count(record["shichen"]) == 1
    if buried:
        assert record["ling"] in fl.MAUSOLEUM_POOL
        assert f"葬于{record['ling']}" in obituaries[0]
        assert "无所葬" not in obituaries[0]
    else:
        assert record["ling"] is None and game._current_ling is None
        assert "国亡，无所葬" in obituaries[0]
        assert "葬于" not in obituaries[0]
        # Person stores death and posthumous names, not a separate burial field.
        assert not getattr(emperor, "ling", None)
    return record


def test_real_minor_death_extinction_has_no_burial_at_terminal_display(game, monkeypatch):
    emperor, _ = prepare_death(game)
    assert game.find_successor() is None
    history_before = copy.deepcopy(game.dynasty_hp_history)
    pool_before = list(fl.MAUSOLEUM_POOL)
    seen, allocations = [], []
    real_allocate = fl.assign_mausoleum

    def observe_allocation(used):
        allocations.append(set(used))
        return real_allocate(used)

    monkeypatch.setattr(fl, "assign_mausoleum", observe_allocation)

    def at_terminal(dialog):
        assert dialog is game.end_game_dialog
        assert game.dynasty_die and not game.ongame and game.emperor_die
        assert game.dynasty_fall_reason == "绝嗣"
        assert emperor.age == 13
        assert game.treasury == 100.0
        assert not getattr(game, "_fiscal_year_open", False)
        assert getattr(game, "_war_cost_this_year", 0) == 0
        assert game.get_dim("财赋") == pytest.approx(32.5)
        record = assert_obituary(game, emperor, buried=False)
        assert game.dialog_emperor_list_table.rowCount() == 1
        assert game.dialog_emperor_list_table.item(0, 9).text() == "无所葬"
        displayed = [game.dialog_event_table.item(i, 2).text()
                     for i in range(game.dialog_event_table.rowCount())]
        assert displayed == [event["event"] for event in game.event_happened[1:]]
        assert displayed.count(record["shichen"]) == 1
        terminal = fl.shichen_yu_fall(game.dynasty, game.dynasty_age, 1, "绝嗣")
        assert displayed.count(terminal) == 1
        assert game.dynasty_hp_history[:-1] == history_before
        assert len(game.dynasty_hp_history) == 2
        assert game.dynasty_hp_history[-1]["hp"] == 0
        assert game.dynasty_hp_history[-1]["year"] == game.year == 11
        assert game.dynasty_hp_history[-1]["dims"] == {
            key: round(value, 1) for key, value in game.dims.items()
        }
        seen.append(copy.deepcopy(game.event_happened))
        return 0

    monkeypatch.setattr(QDialog, "exec", at_terminal)
    game.gamemin()  # Real annual ordering, natural death, real terminal UI fill.
    assert len(seen) == 1
    assert allocations == [] and fl.MAUSOLEUM_POOL == pool_before
    events_after = copy.deepcopy(game.event_happened)
    history_after = copy.deepcopy(game.dynasty_hp_history)
    game._dynasty_collapse("绝嗣")
    game.record_dynasty_hp_history()
    assert game.event_happened == events_after and len(seen) == 1
    assert game.dynasty_hp_history == history_after
    assert game.treasury == 100.0
    assert game.emperor_list_table.item(0, 9).text() == "无所葬"

    def at_shilu(dialog):
        assert dialog is not game.end_game_dialog
        assert "国亡，无所葬" in [label.text() for label in dialog.findChildren(QLabel)]
        return 0

    monkeypatch.setattr(QDialog, "exec", at_shilu)
    game.show_emperor_shilu_dialog(game.listjson[0])


@pytest.mark.parametrize("posthumous", [False, True])
def test_real_legal_successor_or_posthumous_rescue_still_buries_and_accesses(
        game, monkeypatch, posthumous):
    emperor, brother = prepare_death(game, age=13 if posthumous else 12,
                                    sibling=not posthumous)
    assert game.next_emperor_pid is None  # No existing cached heir is not extinction.
    assert game.find_successor() == (None if posthumous else brother.id)
    allocations = []
    real_allocate = fl.assign_mausoleum

    def observe_allocation(used):
        allocations.append(set(used))
        return real_allocate(used)

    monkeypatch.setattr(fl, "assign_mausoleum", observe_allocation)
    # Run the real annual prefix through death, then its real fortune/accession
    # successors. Omit unrelated later annual domains to isolate the burial fee.
    game.year += 1
    game.event_happen()
    game.gamemin_emperor()
    assert game.treasury == 80.0
    assert game.ongame and not game.dynasty_die and game.emperor_die
    record = assert_obituary(game, emperor, buried=True)
    assert allocations == [set()]
    successor = game.get_person_by_id(game.next_emperor_pid)
    assert successor is not None and successor.is_alive
    if posthumous:
        assert successor.father_id == emperor.id
        assert successor.age == 0 and successor.birth_year == game.year
        assert successor.survival_floor == 35
        assert emperor.children == [successor.id]
        assert sum("遗腹子生于禁中" in ev["event"] for ev in game.event_happened) == 1
    else:
        assert successor is brother and not brother.has_title
        assert "晋" in game.available_title_pools[1]
        assert not any("遗腹子生于禁中" in ev["event"] for ev in game.event_happened)
    old_id = game.emperor_id
    game.gamemin_dynasty()
    game.auto_accession()
    assert game.current_emperor_pid == successor.id and game.emperor_id == old_id + 1
    assert game.ongame and not game.emperor_die and not game.dynasty_die
    assert game.treasury == 80.0 and game.listjson == [record]
    assert successor.title == "皇帝"
    assert sum("即皇帝位" in ev["event"] or "柩前即位" in ev["event"]
               or "入承大统" in ev["event"] or "入继大统" in ev["event"]
               or "嗣皇帝位" in ev["event"] for ev in game.event_happened) == 1
    assert not any("无所葬" in ev["event"] for ev in game.event_happened)
    if posthumous:
        assert successor.hp >= 35
