"""A16-F3: career merit is an appointment snapshot, not the current total.

Use real DynastyApp/model/merit/promotion/demotion/removal/nobility methods and
real offscreen Qt dialogs. Only RNG draws selecting annual exits/promotions are
forced; no ledger, award, UI widget or military method is replaced.
"""

from copy import deepcopy
import json
import random
from unittest.mock import patch

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QDialog, QFormLayout, QLabel, QTableWidget

from dynasty import flavor as fl
from dynasty.app import DynastyApp
from dynasty.mixins.military import (
    BORDER_STATIONS,
    POST_ZONGBING,
    POST_ZUODUDU,
)
from dynasty.mixins.nobility import JUE_BO
from dynasty.models import MilitaryOfficial


@pytest.fixture(scope="module")
def qt():
    application = QApplication.instance() or QApplication([])
    yield application
    application.processEvents()


@pytest.fixture
def game(qt):
    state = random.getstate()
    random.seed(20261201)
    window = DynastyApp()
    window.year = 100
    window.dynasty = "测"
    try:
        yield window
    finally:
        window.close()
        window.deleteLater()
        qt.processEvents()
        random.setstate(state)


def seat(game, *, post=POST_ZONGBING, station=None, merit=0, since=100):
    station = station or (BORDER_STATIONS[0] if post == POST_ZONGBING else "中军")
    mid = game.next_official_id
    game.next_official_id += 1
    official = MilitaryOfficial(mid, f"武臣{mid}", 60, 80, post, station)
    official.age, official.death_age = 40, 90
    official.ability, official.merit = 8, merit
    official.post_since_year = since
    key = (station, post, 0)
    game.military_officials.append(official)
    game.military_posts[key] = official.id
    game._open_military_term(official, *key, start_year=since)
    return official, key


def capture_detail(game, qt, wid):
    """Read the original modal's live form/header/cells/tooltips, then close it."""
    observed, failures = [], []

    def inspect_and_close():
        dialog = qt.activeModalWidget()
        try:
            assert isinstance(dialog, QDialog)
            forms = {}
            for form in dialog.findChildren(QFormLayout):
                for row in range(form.rowCount()):
                    label = form.itemAt(row, QFormLayout.LabelRole)
                    field = form.itemAt(row, QFormLayout.FieldRole)
                    if (label and field and isinstance(label.widget(), QLabel)
                            and isinstance(field.widget(), QLabel)):
                        forms[label.widget().text()] = field.widget().text()
            career_tables = [table for table in dialog.findChildren(QTableWidget)
                             if table.columnCount() == 6]
            assert len(career_tables) == 1
            table = career_tables[0]
            observed.append({
                "summary": forms["军功:"],
                "headers": [table.horizontalHeaderItem(col).text()
                            for col in range(table.columnCount())],
                "rows": [[table.item(row, col).text()
                          for col in range(table.columnCount())]
                         for row in range(table.rowCount())],
                "merit_tooltips": [table.item(row, 5).toolTip()
                                   for row in range(table.rowCount())],
            })
        except BaseException as exc:
            failures.append(exc)
        finally:
            if isinstance(dialog, QDialog):
                dialog.accept()

    QTimer.singleShot(0, inspect_and_close)
    game.show_military_detail_dialog(wid)
    if failures:
        raise failures[0]
    assert len(observed) == 1
    print("real Qt: " + json.dumps(observed[0], ensure_ascii=False))
    return observed[0]


def assert_snapshot_display(game, qt, official, merits):
    before = deepcopy((vars(official), game.military_posts,
                       game.military_post_history, game.military_jue_history))
    career = game.get_military_career(official.id)
    assert [rec["merit"] for rec in career] == merits
    assert [rec["ability"] for rec in career] == [8] * len(merits)
    view = capture_detail(game, qt, official.id)
    assert view["summary"] == fl.kaoji_detail_text(official.merit, "军功")
    assert view["headers"] == ["职位", "武略", "就任", "任期", "去向", "就任时军功"]
    assert [row[5] for row in view["rows"]] == [fl.kaoji_band(m) for m in merits]
    assert view["merit_tooltips"] == [fl.kaoji_detail_text(m, "就任时军功")
                                      for m in merits]
    assert (vars(official), game.military_posts,
            game.military_post_history, game.military_jue_history) == before
    return view


def test_real_zero_to_nine_promotion_then_twelve_snapshot_semantics(game, qt):
    official, source = seat(game)
    original = deepcopy(game.military_post_history[source][0])
    assert official.merit == 0
    assert original["merit"] == 0

    # Nine real annual accumulations; no hand-written merit/ledger increment.
    for year in range(101, 110):
        game.year = year
        game._military_merit()
        assert official.merit == year - 100
    assert game.military_post_history[source][0] == original
    game._grant_military_jue(official, JUE_BO, "边功", hereditary=False)
    title_before = deepcopy(game.military_jue_history)
    with patch("dynasty.mixins.military.random.random", return_value=0.0):
        game._military_term_reassign()

    target = (official.station, POST_ZUODUDU, 0)
    assert official.post == POST_ZUODUDU
    assert official.merit == 9 and official.post_since_year == 109
    assert game.military_posts[source] is None
    assert game.military_posts[target] == official.id
    assert official.is_alive and not official.retired and not official.disgraced
    assert official.jue_rank == JUE_BO and official.tiequan > 0
    assert game.military_jue_history == title_before
    assert game.military_post_history[source][0] == {
        **original, "end_year": 109, "exit": "升迁",
    }
    assert game.military_post_history[target][0]["merit"] == 9

    for year in range(110, 113):
        game.year = year
        game._military_merit()
        assert official.merit == year - 100
    assert official.merit == 12
    assert [(rec["start_year"], rec["end_year"], rec["exit"])
            for rec in game.get_military_career(official.id)] == [
                (100, 109, "升迁"), (109, None, ""),
            ]
    view = assert_snapshot_display(game, qt, official, [0, 9])
    assert view["summary"] == "卓异（军功 +12）"
    assert view["merit_tooltips"] == ["平常（就任时军功 0）", "称职（就任时军功 +9）"]
    assert [row[4] for row in view["rows"]] == ["升迁", "在任"]


@pytest.mark.parametrize("vacancy", [True, False])
def test_real_demotion_preserves_snapshots_and_disgrace_contract(game, qt, vacancy):
    official, source = seat(game, post=POST_ZUODUDU, merit=9, since=94)
    game._grant_military_jue(official, JUE_BO, "开国", hereditary=True)
    if not vacancy:
        for station in BORDER_STATIONS:
            seat(game, station=station)  # Real holders with zero tenure, not ghost IDs.
    game._military_merit()
    assert official.merit == 10
    # Original annual selector: first draw enters exit, second selects 降.
    with patch("dynasty.mixins.military.random.random", side_effect=[0.0, 0.85]):
        game._military_aging_and_exit()
    assert game.military_posts[source] is None
    assert official.disgraced and official.is_alive
    assert official.jue_rank == 0 and official.tiequan == 0
    assert game.military_jue_history[0]["end_reason"] == "削爵"
    assert game.military_jue_history[0]["end_year"] == 100
    career = game.get_military_career(official.id)
    assert career[0]["end_year"] == 100
    assert career[0]["exit"] == ("降" if vacancy else "罢")
    if vacancy:
        assert not official.retired and official.post == POST_ZONGBING
        assert game.military_posts[(official.station, official.post, 0)] == official.id
        assert career[1]["start_year"] == 100 and career[1]["end_year"] is None
    else:
        assert official.retired and len(career) == 1
    game.year += 1
    game._military_merit()
    assert official.merit == (11 if vacancy else 10)
    assert_snapshot_display(game, qt, official, [9, 10] if vacancy else [9])


@pytest.mark.parametrize("reason", ["赐死", "伏诛"])
@pytest.mark.parametrize("ennobled", [True, False])
def test_real_criminal_death_closes_without_rewriting_merit_or_awards(
        game, qt, reason, ennobled):
    official, source = seat(game, post=POST_ZUODUDU, merit=9, since=94)
    if ennobled:
        game._grant_military_jue(official, JUE_BO, "开国", hereditary=True)
    game._military_merit()
    assert official.merit == 10
    game._remove_military_official(official, source, reason)
    assert game.military_posts[source] is None
    assert not official.is_alive and official.retired and official.disgraced
    assert official.death_year == 100 and official.merit == 10
    assert official.jue_rank == 0 and official.tiequan == 0
    assert not official.shihao and not official.zengguan
    assert len(game.military_officials) == 1  # No criminal heir or posthumous holder.
    assert len(game.military_jue_history) == int(ennobled)
    if ennobled:
        assert game.military_jue_history[0]["end_reason"] == "削爵"
    career = game.get_military_career(official.id)
    assert len(career) == 1
    assert (career[0]["start_year"], career[0]["end_year"], career[0]["exit"]) == (
        94, 100, reason,
    )
    game.year += 1
    game._military_merit()
    assert official.merit == 10
    assert_snapshot_display(game, qt, official, [9])


def test_preexisting_closed_snapshot_is_displayed_without_migration(game, qt):
    official, source = seat(game, merit=4, since=90)
    record = game.military_post_history[source][0]
    # Emulate already-loaded old records; never infer a missing closing total.
    record.update(end_year=95, exit="移镇")
    game.military_posts[source] = None
    official.retired, official.merit = True, 12
    archived = deepcopy(game.military_post_history)
    assert_snapshot_display(game, qt, official, [4])
    assert game.military_post_history == archived
