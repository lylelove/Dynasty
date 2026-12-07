"""Foreign terminal boundaries through the real offscreen Qt application.

The production foreign chain, collapse, fiscal close and end-dialog population
run unchanged. Only QDialog.exec records the populated UI instead of entering a
modal loop; no restart, save, screenshot or main event loop is exercised.
"""
import copy
import json
import os
import random
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog

from dynasty.app import DynastyApp
from dynasty import flavor as fl
from dynasty.mixins import foreign


@pytest.fixture
def game(monkeypatch):
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    rng_state = random.getstate()
    random.seed(20261201)

    def no_event_loop(*args, **kwargs):
        pytest.fail("This regression must not enter a modal/main event loop")

    monkeypatch.setattr(QDialog, "exec", no_event_loop)
    monkeypatch.setattr(QApplication, "exec", no_event_loop)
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
        random.setstate(rng_state)


def prepare_foreign_year(game, monkeypatch, *, wokou_active, terminal):
    """Legal annual inputs: a live treaty, weak defences and a strong khan."""
    game.year = 61
    game.dynasty_age = 61
    game.treasury = 100.0
    game.dims.update({"民力": 60.0, "吏治": 60.0, "军备": 20.0})
    game.dynasty_hp = 20.0 if terminal else 80.0
    game.steppe_khan = game.steppe_heqin_khan = "破关可汗"
    game.steppe_strength = 90.0
    game.wokou_active = wokou_active
    # Keep the actual founder for real posthumous naming/person/death recording,
    # but remove unrelated ordinary expenditure from the numerical fixture.
    founder = game.get_person_by_id(game.current_emperor_pid)
    assert founder is not None and founder.is_alive
    founder.title_rank = 0
    game.people = [founder]
    game.rebuild_people_index()
    game.ministers, game.local_officials, game.military_officials = [], [], []
    game.military_posts = {}
    monkeypatch.setattr(game, "emperor_traits", lambda: [])
    game.gamemin_finance(defer_war=True)
    assert game.treasury == 500.0
    # Foreign-only RNG: avoid an incoming raid, hit breach/rise/tribute when
    # eligible; flavor/naming retain their actual independent module RNG.
    draws = iter([0.99, 0.0, 0.0, 0.0])
    monkeypatch.setattr(foreign, "random", SimpleNamespace(
        random=lambda: next(draws),
        uniform=lambda low, high: 0.0,
        choice=random.Random(22).choice,
    ))


def snapshot(game):
    return {
        "treasury": game.treasury,
        "minli": game.get_dim("民力"),
        "wokou_active": game.wokou_active,
        "events": copy.deepcopy(game.event_happened),
        "dynasty_hp": game.dynasty_hp,
        "dynasty_die": game.dynasty_die,
        "ongame": game.ongame,
        "fiscal": [game.last_fiscal_income, game.last_fiscal_expense,
                   game.last_fiscal_net, game._war_cost_this_year],
        "fiscal_year_open": game._fiscal_year_open,
    }


@pytest.mark.parametrize("wokou_active", [True, False], ids=["existing-wokou", "possible-new-wokou"])
def test_breach_keeps_displayed_final_state_through_foreign_return(game, monkeypatch, wokou_active):
    prepare_foreign_year(game, monkeypatch, wokou_active=wokou_active, terminal=True)
    displayed = []

    def record_populated_dialog(dialog):
        assert dialog is game.end_game_dialog
        state = snapshot(game)
        table = game.dialog_event_table
        assert table.rowCount() == len(state["events"]) - 1
        assert table.item(table.rowCount() - 1, 2).text() == state["events"][-1]["event"]
        displayed.append(state)
        return 0

    monkeypatch.setattr(QDialog, "exec", record_populated_dialog)
    game.gamemin_foreign()
    returned = snapshot(game)
    print(json.dumps({"wokou_before": wokou_active, "displayed": displayed,
                      "returned": returned}, ensure_ascii=False, sort_keys=True))

    assert len(displayed) == 1
    assert game.dynasty_fall_reason == "边衅"
    assert game.dynasty_die and not game.ongame
    assert displayed[0]["treasury"] == 470.0  # Same-year treaty cost already closed.
    assert displayed[0]["minli"] == 60.0
    assert displayed[0]["wokou_active"] is wokou_active
    assert displayed[0]["fiscal"] == [400.0, 30.0, 370.0, 0.0]
    assert displayed[0]["fiscal_year_open"] is False
    assert "史臣曰" in displayed[0]["events"][-1]["event"]
    assert returned == displayed[0]
    # The existing public-entry guard still makes later annual calls inert.
    game.gamemin_foreign()
    assert snapshot(game) == returned
    assert len(displayed) == 1


@pytest.mark.parametrize("wokou_active", [True, False], ids=["existing-wokou", "possible-new-wokou"])
def test_surviving_year_still_runs_legal_wokou_and_tribute(game, monkeypatch, wokou_active):
    prepare_foreign_year(game, monkeypatch, wokou_active=wokou_active, terminal=False)
    game.gamemin_foreign()

    assert game.ongame and not game.dynasty_die
    assert game.wokou_active is True
    assert game.get_dim("民力") == pytest.approx(59.2 if wokou_active else 60.0)
    assert game.treasury == (485.0 if wokou_active else 500.0)
    assert game.dynasty_hp == 80.5  # Real tributary stage still reached.
    assert game._war_cost_this_year == 30.0  # Normal caller closes the annual ledger.
    assert game._fiscal_year_open is True
    if not wokou_active:
        rise_text = game.event_happened[-1]["event"]
        assert fl.event_category(rise_text) == "军"
        assert any(marker in rise_text for marker in ("海寇", "倭舶"))
