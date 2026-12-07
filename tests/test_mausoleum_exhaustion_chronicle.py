"""Three burial states through real offscreen death/accession and persistence.

The 22-reign prehistory is constructed, not a simulation of 22 full lives.
It uses real allocation, posthumous naming and archive writers without faking
the death, succession, treasury, UI filling or persistence methods under test.
Only modal/main loops are replaced; no saves or screenshots are written.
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
from dynasty.mixins.succession import SuccessionMixin
from dynasty.models import Person


@pytest.fixture
def game(monkeypatch):
    qt = QApplication.instance() or QApplication([])
    assert qt.platformName() == "offscreen"
    rng = random.getstate()
    random.seed(20261201)

    def no_loop(*args, **kwargs):
        pytest.fail("Unexpected modal/main event loop")

    monkeypatch.setattr(QApplication, "exec", no_loop)
    monkeypatch.setattr(QDialog, "exec", no_loop)
    window = DynastyApp()
    window.timer.stop()
    window.auto_run = False
    window.dynasty, window.emperor, window.yearNumber = "唐", "李先帝", "贞观"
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


def prepare_history(game, prior_reigns):
    """Lawful father-son chronology: 25-year generations, prior deaths at 60.

    Seed the complete previous archive using real business writers. All 22
    names are consumed by the actual allocator, not by replacing its pool or
    return value. The current emperor is 54 with an adult son aged 24.
    """
    game.people, game.listjson = [], []
    game.used_miaohao, game.used_shihao, game.used_emperor_names = [], [], []
    game.dynasty_die, game.emperor_die, game.ongame = False, False, True
    game.dynasty_hp, game.treasury = 80.0, 500.0
    for i in range(1, prior_reigns + 3):
        birth = (i - 1) * 25 - 35
        if i == prior_reigns + 2:
            birth += 5  # Current emperor's son was born when he was 30.
        person = Person(i, game.get_random_name("M", generation=i), "M",
                        birth, i - 1 or None, None, i)
        person.traits = []
        game.people.append(person)
        if i > 1:
            game.people[-2].children.append(i)
    game.rebuild_people_index()
    for i in range(1, prior_reigns + 1):
        person = game.get_person_by_id(i)
        game.year = game.dynasty_age = person.death_year = i * 25
        person.age, person.hp, person.is_alive = 60, 0, False
        game.emperor_id = game.current_emperor_pid = i
        game.emperor, game.emperor_zunhao = person.name, f"唐第{fl.cn_num(i)}帝"
        game.emperor_age, game.emperor_ab = 60, 5
        game.jinian = 25
        game.current_emperor_nianhao_history = [{"nianhao": f"前元{i}", "years": 25}]
        game.reset_reign_fortune_tracking()
        game.gamemin_shihao()
        person.miaohao, person.shihao = game.miaohao, game.shihao
        game._record_emperor()
    emperor, heir = game.people[-2:]
    game.year = game.dynasty_age = prior_reigns * 25 + 19
    emperor.age, emperor.hp, emperor.ability = 54, 1, 5
    emperor.title, emperor.title_rank = "皇帝", 0
    heir.age, heir.hp, heir.ability = 24, 50, 7
    heir.title, heir.title_rank, heir.is_heir = "太子", 1, True
    game.current_emperor_pid = game.emperor_id = game.harem_last_emperor_id = emperor.id
    game.next_pid = heir.id + 1
    game.next_emperor_pid = None  # Exercise the actual successor search.
    game.crown_prince_pid = heir.id
    game.emperor, game.emperor_zunhao = emperor.name, "唐今上"
    emperor.zunhao = game.emperor_zunhao
    game.emperor_age, game.emperor_hp, game.emperor_ab = 54, 1, 5
    game.yearNumber, game.jinian = "承平", 19
    game.current_emperor_nianhao_history = [{"nianhao": "承平", "years": 19}]
    game.reset_reign_fortune_tracking()
    game.event_happened = [{"event": "国史起笔"}]
    game.event_list = [{"event": "是岁无事。"}]
    game._current_ling = "不得沿用旧值"
    for name in ("court_posts", "local_posts", "military_posts", "eunuch_posts"):
        setattr(game, name, {})
    for name in ("ministers", "local_officials", "military_officials", "eunuchs", "scholars"):
        setattr(game, name, [])
    assert game.find_successor.__func__ is SuccessionMixin.find_successor
    assert game.gamemin_emperor.__func__ is EmperorMixin.gamemin_emperor
    assert game.find_successor() == heir.id
    assert game.year - emperor.birth_year == emperor.age
    assert game.year - heir.birth_year == heir.age
    return emperor, heir


def shilu_labels(game, monkeypatch, record):
    labels = []

    def observe(dialog):
        assert dialog.windowTitle().startswith("实录")
        labels.extend(label.text() for label in dialog.findChildren(QLabel))
        return 0

    monkeypatch.setattr(QDialog, "exec", observe)
    game.show_emperor_shilu_dialog(record)
    assert labels
    return labels


@pytest.mark.parametrize("prior_reigns", [0, 21, 22],
                         ids=["named", "last-named", "exhausted"])
def test_real_death_accession_chronicle_and_save_agree(game, monkeypatch, prior_reigns):
    pool_before = list(fl.MAUSOLEUM_POOL)
    exhausted = prior_reigns == len(pool_before)
    emperor, heir = prepare_history(game, prior_reigns)
    history = copy.deepcopy(game.listjson)
    if exhausted:
        assert len(history) == len(fl.MAUSOLEUM_POOL) == 22
        assert {row["ling"] for row in history} == set(fl.MAUSOLEUM_POOL)
        assert len({row["ling"] for row in history}) == len(history)
        assert game._assign_mausoleum() == ""
    game.year += 1
    game.event_happen()
    game.gamemin_emperor()  # Actual annual death entry, not a text-only fixture.
    assert not emperor.is_alive and emperor.hp == 0 and emperor.age == 55
    assert emperor.death_year == game.year
    assert game.emperor_die and not game.dynasty_die and game.ongame
    assert game.next_emperor_pid == heir.id
    assert game.treasury == 480.0  # Normal burial still costs exactly 20.
    assert game.dynasty_hp == 80.0
    assert game.listjson[:-1] == history
    record = copy.deepcopy(game.listjson[-1])
    assert record["pid"] == emperor.id and record["age"] == 55
    assert record["miaohao"] == emperor.miaohao
    assert record["shihao"] == emperor.shihao
    assert record["shichen"] == game._last_shichen
    assert record["verdict"] and record["jinian"] == 20
    texts = [event["event"] for event in game.event_happened]
    deaths = [text for text in texts if "崩" in text and "春秋" in text]
    assert len(deaths) == 1
    assert texts.count(record["shichen"]) == 1
    assert not any("国亡" in text or "无所葬" in text for text in texts)
    if exhausted:
        assert record["ling"] == game._current_ling == ""
        assert "丧葬如制。" in deaths[0] and "葬于" not in deaths[0]
    else:
        assert record["ling"] in fl.MAUSOLEUM_POOL
        assert record["ling"] not in {row["ling"] for row in history}
        if prior_reigns == 21:
            assert {row["ling"] for row in history + [record]} == set(pool_before)
        assert f"葬于{record['ling']}。" in deaths[0]
    game.gamemin_dynasty()
    game.auto_accession()  # Real name/era selection, dio and UI refresh.
    assert game.current_emperor_pid == heir.id and game.emperor_id == emperor.id + 1
    assert heir.title == "皇帝" and heir.is_alive
    assert not game.emperor_die and not game.dynasty_die and game.ongame
    assert game.treasury == 480.0 and game.dynasty_hp > 0
    assert game.listjson == history + [record]
    game._emperor_table_fill(game.emperor_list_table)
    expected_cell = "—" if exhausted else f"葬{record['ling']}"
    assert game.emperor_list_table.item(prior_reigns, 9).text() == expected_cell
    labels = shilu_labels(game, monkeypatch, record)
    assert not any("国亡" in label or "无所葬" in label for label in labels)
    if not exhausted:
        assert any(record["ling"] in label for label in labels)
    events = copy.deepcopy(game.event_happened)
    # Real JSON encoder/decoder, in memory; no shared save files are touched.
    payload = json.loads(json.dumps(game.build_save_payload(), ensure_ascii=False))
    assert payload["attrs"]["listjson"] == history + [record]
    game.apply_save_payload(payload)
    assert game.listjson == history + [record] and game.event_happened == events
    assert game.treasury == 480.0 and game.current_emperor_pid == heir.id
    assert not game.dynasty_die and game.ongame
    game._emperor_table_fill(game.emperor_list_table)
    assert game.emperor_list_table.item(prior_reigns, 9).text() == expected_cell
    assert shilu_labels(game, monkeypatch, game.listjson[-1]) == labels
    assert fl.MAUSOLEUM_POOL == pool_before
    print(json.dumps({"case": expected_cell, "record": record, "obituary": deaths[0],
                      "treasury": game.treasury, "successor": game.current_emperor_pid,
                      "dynasty_die": game.dynasty_die}, ensure_ascii=False))


@pytest.mark.parametrize("age", [12, 55, 80])
@pytest.mark.parametrize("ling, expected", [
    ("长陵", "葬于长陵"), ("", "丧葬如制"), (None, "国亡，无所葬"),
])
def test_burial_and_all_death_age_styles_preserve_three_states(age, ling, expected):
    assert fl.ling_burial_text(ling) == expected
    text = fl.emperor_death_text(age, "文宗", "平皇帝", ling=ling)
    assert text.endswith(expected + "。")
    assert ("国亡" in text) is (ling is None)


@pytest.mark.parametrize("reason", ["天命", "民变", "边衅"])
def test_real_other_collapse_entries_keep_terminal_archive(game, monkeypatch, reason):
    emperor, _ = prepare_history(game, 0)
    seen = []

    def observe(dialog):
        assert dialog is game.end_game_dialog
        assert game.dynasty_die and not game.ongame
        assert game.listjson[-1]["ling"] is None
        assert game.dialog_emperor_list_table.item(0, 9).text() == "无所葬"
        seen.append(reason)
        return 0

    monkeypatch.setattr(QDialog, "exec", observe)
    game._dynasty_collapse(reason)
    assert seen == [reason] and game.dynasty_fall_reason == reason
    assert not emperor.is_alive and game.treasury == 500.0
    assert "国亡，无所葬" in shilu_labels(game, monkeypatch, game.listjson[-1])
    payload = json.loads(json.dumps(game.build_save_payload(), ensure_ascii=False))
    assert payload["attrs"]["listjson"][-1]["ling"] is None
