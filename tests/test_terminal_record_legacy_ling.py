"""Legacy V1 burial fields through real death/accession, JSON and offscreen Qt.

Only Qt main/modal loops are replaced. Fixtures bound the family/offices, not
the death, successor search, accession, archive or persistence implementation.
Save files live in pytest's private tmp_path; no shared save or PNG is written.
Assertions inspect actual table items/form labels, not painting or clipping.
"""
import copy
import json
import os
import random

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QFormLayout, QLabel

from dynasty.app import DynastyApp
from dynasty.mixins.emperor import EmperorMixin
from dynasty.mixins.persistence import PersistenceMixin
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


def real_death_and_accession(game):
    """Legal father/son, 54/24, with real annual death then automatic accession."""
    game.year = game.dynasty_age = 19
    emperor = Person(1, "李先帝", "M", -35, None, None, 1)
    heir = Person(2, "李嗣君", "M", -5, 1, None, 2)
    emperor.age, emperor.hp, emperor.ability = 54, 1, 5
    emperor.title, emperor.traits, emperor.children = "皇帝", [], [2]
    heir.age, heir.hp, heir.ability = 24, 50, 7
    heir.title, heir.title_rank, heir.is_heir, heir.traits = "太子", 1, True, []
    game.people, game.listjson = [emperor, heir], []
    game.rebuild_people_index()
    game.current_emperor_pid = game.emperor_id = game.harem_last_emperor_id = 1
    game.next_pid, game.next_emperor_pid, game.crown_prince_pid = 3, None, 2
    game.emperor, game.emperor_zunhao = emperor.name, "唐今上"
    emperor.zunhao = game.emperor_zunhao
    game.emperor_age, game.emperor_hp, game.emperor_ab = 54, 1, 5
    game.emperor_die, game.dynasty_die, game.ongame = False, False, True
    game.dynasty_hp, game.treasury = 80.0, 500.0
    game.jinian = 19
    game.current_emperor_nianhao_history = [{"nianhao": "贞观", "years": 19}]
    game.reset_reign_fortune_tracking()
    game.event_happened = [{"event": "国史起笔"}]
    game.event_list = [{"event": "是岁无事。"}]
    for name in ("court_posts", "local_posts", "military_posts", "eunuch_posts"):
        setattr(game, name, {})
    for name in ("ministers", "local_officials", "military_officials", "eunuchs", "scholars"):
        setattr(game, name, [])
    assert game.gamemin_emperor.__func__ is EmperorMixin.gamemin_emperor
    assert game.find_successor.__func__ is SuccessionMixin.find_successor
    assert game.find_successor() == heir.id
    game.year += 1
    game.event_happen()
    game.gamemin_emperor()
    assert not emperor.is_alive and emperor.age == 55 and emperor.death_year == 20
    assert game.next_emperor_pid == heir.id and game.emperor_die
    assert len(game.listjson) == 1 and game.listjson[0]["pid"] == emperor.id
    assert game.listjson[0]["ling"]
    record = copy.deepcopy(game.listjson[0])
    game.gamemin_dynasty()
    game.auto_accession()
    assert game.current_emperor_pid == heir.id and heir.title == "皇帝"
    assert not game.emperor_die and not game.dynasty_die and game.ongame
    assert game.listjson == [record]
    return record


def load_v1(game, tmp_path, change):
    """Real atomic save and real load/apply; alter only version and burial field."""
    assert game.apply_save_payload.__func__ is PersistenceMixin.apply_save_payload
    target = tmp_path / "legacy-v1.json"
    game.save_game_to_path(target)
    payload = json.loads(target.read_text(encoding="utf-8"))
    payload["save_version"] = 1
    change(payload["attrs"]["listjson"])
    expected_records = copy.deepcopy(payload["attrs"]["listjson"])
    target.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    game.load_game_from_path(target)
    assert game.listjson == expected_records
    return expected_records


def burial_widgets(game, monkeypatch, row):
    """Read both actual table widgets and the actual shilu form's burial label."""
    before = copy.deepcopy(game.listjson)
    state = (game.dynasty_die, game.ongame, game.current_emperor_pid)
    cells = []
    for table in (game.emperor_list_table, game.dialog_emperor_list_table):
        game._emperor_table_fill(table)
        cells.append(table.item(row, 9).text())
    labels = []

    def observe(dialog):
        assert dialog.windowTitle().startswith("实录")
        for form in dialog.findChildren(QFormLayout):
            for index in range(form.rowCount()):
                label_item = form.itemAt(index, QFormLayout.LabelRole)
                if label_item and label_item.widget().text() == "葬陵:":
                    widget = form.itemAt(index, QFormLayout.FieldRole).widget()
                    assert isinstance(widget, QLabel)
                    labels.append(widget.text())
        return 0

    with monkeypatch.context() as patch:
        patch.setattr(QDialog, "exec", observe)
        game.show_emperor_shilu_dialog(game.listjson[row])
    assert len(labels) == 1 and cells[0] == cells[1]
    assert game.listjson == before
    assert (game.dynasty_die, game.ongame, game.current_emperor_pid) == state
    return cells[0], labels[0]


@pytest.mark.parametrize("state, ling, expected", [
    ("missing", "unused", ("—", "—")),
    ("empty", "", ("—", "—")),
    ("none", None, ("无所葬", "国亡，无所葬")),
    ("named", "长陵", ("葬长陵", "长陵（山陵之制，一朝不重名）")),
], ids=["missing", "empty", "none", "named"])
def test_v1_real_predecessor_four_burial_states(game, monkeypatch, tmp_path,
                                               state, ling, expected):
    original = real_death_and_accession(game)

    def change(records):
        if state == "missing":
            del records[0]["ling"]
        else:
            records[0]["ling"] = ling
        assert {k: v for k, v in records[0].items() if k != "ling"} == {
            k: v for k, v in original.items() if k != "ling"
        }

    expected_records = load_v1(game, tmp_path, change)
    assert game.ongame and not game.dynasty_die and game.current_emperor_pid == 2
    actual = burial_widgets(game, monkeypatch, 0)
    assert actual == expected
    if state == "missing":
        assert "ling" not in game.listjson[0]
        assert "国亡" not in actual[1] and actual[0] == actual[1]
    assert game.listjson == expected_records
    print(json.dumps({"state": state, "table": actual[0], "shilu": actual[1],
                      "dynasty_die": game.dynasty_die}, ensure_ascii=False))


@pytest.mark.parametrize("terminal_ling_missing", [False, True], ids=["marker", "legacy-missing"])
def test_real_collapse_v1_keeps_terminal_marker_not_unknown_predecessor(
        game, monkeypatch, tmp_path, terminal_ling_missing):
    real_death_and_accession(game)
    seen = []

    def observe(dialog):
        assert dialog is game.end_game_dialog
        seen.append(game.dynasty_die)
        return 0

    with monkeypatch.context() as patch:
        patch.setattr(QDialog, "exec", observe)
        game._dynasty_collapse("民变")
    assert seen == [True] and not game.ongame
    assert game.listjson[-1]["pid"] == game.current_emperor_pid == 2
    assert game.listjson[-1]["ling"] is None
    def change(records):
        del records[0]["ling"]
        if terminal_ling_missing:
            del records[-1]["ling"]

    expected_records = load_v1(game, tmp_path, change)
    assert game.dynasty_die and not game.ongame
    assert burial_widgets(game, monkeypatch, 1) == ("无所葬", "国亡，无所葬")
    # Global dynasty_die describes the dynasty, not every earlier emperor.
    assert burial_widgets(game, monkeypatch, 0) == ("—", "—")
    assert "ling" not in game.listjson[0]
    if terminal_ling_missing:
        assert "ling" not in game.listjson[-1]
    else:
        assert game.listjson[-1]["ling"] is None
    assert game.listjson == expected_records
