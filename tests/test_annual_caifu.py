"""Final cash projects to 财赋 without changing in-year finance semantics."""
import os
import random
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog

from dynasty import flavor as fl
from dynasty.app import DynastyApp
from dynasty.mixins import foreign


@pytest.fixture
def game(monkeypatch):
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    rng_state = random.getstate()
    random.seed(20261201)

    def no_event_loop(*args, **kwargs):
        pytest.fail("No modal or main event loop is allowed in this regression")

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


def prepare_year(game, monkeypatch):
    """Keep real annual orchestration, finance, foreign, dimensions and their UI."""
    for method in (
        "event_happen", "gamemin_family_aging_death", "gamemin_emperor",
        "gamemin_dynasty", "gamemin_family_marriage_birth", "update_crown_prince",
        "gamemin_family_shihao_titles", "_clan_politics", "gamemin_party",
        "gamemin_court", "gamemin_exam", "gamemin_local_gov", "gamemin_military",
        "gamemin_eunuch", "gamemin_harem", "gamemin_rebellion", "gamemin_omen",
        "prune_unimportant_people",
    ):
        monkeypatch.setattr(game, method, lambda: None)
    monkeypatch.setattr(game, "update_ui", game.update_dims_ui)
    monkeypatch.setattr(game, "emperor_traits", lambda: [])
    game.year = 20
    game.dynasty_age = 20
    game.treasury = 100.0
    game.dynasty_hp = 80.0
    game.dims.update({"民力": 60.0, "吏治": 60.0, "军备": 40.0, "财赋": 60.0})
    founder = game.get_person_by_id(game.current_emperor_pid)
    assert founder is not None and founder.is_alive
    founder.title_rank = 0
    game.people = [founder]
    game.rebuild_people_index()
    game.ministers, game.local_officials, game.military_officials = [], [], []
    game.military_posts = {}
    game._extra_tax_active = game.mine_tax_active = game.wokou_active = False
    game.steppe_khan = game.steppe_heqin_khan = ""
    game.steppe_strength = 50.0
    game.steppe_unify_not_before = 10000


def assert_cash_projection_and_ui(game):
    expected = max(0.0, min(100.0, 20.0 + game.treasury / 8.0))
    assert game.get_dim("财赋") == pytest.approx(expected)
    assert game.dim_bars["财赋"].value() == round(expected)
    prev = (getattr(game, "dims_year_start", None) or {}).get("财赋", expected)
    # Flavor suffixes are intentionally random; compare the actual numeric/grade UI.
    assert game.dim_value_labels["财赋"].text().split("　")[0] == fl.dim_bar_text(
        "财赋", expected, prev,
    ).split("　")[0]
    assert game.treasury_label.text().split("——")[0] == fl.fiscal_summary_text(
        game.last_fiscal_income, game.last_fiscal_expense, game.treasury,
        mine_tax=False, extra_tax=False,
    ).split("——")[0]


@pytest.mark.parametrize("scenario,initial,expected_cash,expense", [
    ("quiet", 100.0, 500.0, 0.0),
    ("small-raid", 100.0, 450.0, 30.0),
    ("existing-wokou", 100.0, 485.0, 0.0),
    ("treaty-only", 100.0, 470.0, 30.0),
    ("rich-raid", 1000.0, 1350.0, 30.0),
])
def test_real_annual_final_cash_and_display(game, monkeypatch, scenario, initial, expected_cash, expense):
    prepare_year(game, monkeypatch)
    game.treasury = initial
    raid = scenario in ("small-raid", "rich-raid")
    game.wokou_active = scenario == "existing-wokou"
    if scenario == "treaty-only":
        game.steppe_khan = game.steppe_heqin_khan = "在约可汗"
    monkeypatch.setattr(foreign, "random", SimpleNamespace(
        random=lambda: 0.0 if raid else 0.99,
        uniform=lambda low, high: 0.0,
        choice=random.Random(22).choice,
    ))
    seen = []
    real_foreign = game.gamemin_foreign

    def observe_foreign():
        seen.append((game.treasury, game.get_dim("财赋")))
        real_foreign()
        seen.append((game.treasury, game.get_dim("财赋")))

    monkeypatch.setattr(game, "gamemin_foreign", observe_foreign)
    game.gamemin()
    pre_cash = initial + 400.0
    pre_caifu = min(100.0, 20.0 + pre_cash / 8.0)
    immediate_loss = 20.0 if raid else (15.0 if game.wokou_active else 0.0)
    # Preserve the existing fiscal-stage value for intermediate consumers.
    assert seen == [(pre_cash, pre_caifu), (pre_cash - immediate_loss, pre_caifu)]
    assert game.ongame and not game.dynasty_die
    assert game.treasury == expected_cash
    assert (game.last_fiscal_income, game.last_fiscal_expense, game.last_fiscal_net) == (
        400.0, expense, 400.0 - expense,
    )
    assert game._war_cost_this_year == 0.0
    assert not game._fiscal_year_open
    assert_cash_projection_and_ui(game)
    assert game.dims_prev["财赋"] == game.get_dim("财赋")

    # A display/projection refresh must never repeat tax, war charges or close.
    account = (game.treasury, game.last_fiscal_income, game.last_fiscal_expense,
               game.last_fiscal_net, game._war_cost_this_year, game.deficit_years)
    game.sync_caifu_from_treasury()
    game.update_dims_ui()
    assert account == (game.treasury, game.last_fiscal_income, game.last_fiscal_expense,
                       game.last_fiscal_net, game._war_cost_this_year, game.deficit_years)


@pytest.mark.parametrize("terminal", ["real-breach", "no-open-ledger"])
def test_real_terminal_dialog_sees_cash_projection(game, monkeypatch, terminal):
    prepare_year(game, monkeypatch)
    displayed = []

    def observe_populated_dialog(dialog):
        assert dialog is game.end_game_dialog
        assert game.dialog_event_table.rowCount() == len(game.event_happened) - 1
        assert "史臣曰" in game.dialog_event_table.item(
            game.dialog_event_table.rowCount() - 1, 2,
        ).text()
        expected = max(0.0, min(100.0, 20.0 + game.treasury / 8.0))
        displayed.append((game.treasury, game.get_dim("财赋"), expected,
                          game.last_fiscal_expense, game._war_cost_this_year))
        return 0

    monkeypatch.setattr(QDialog, "exec", observe_populated_dialog)
    if terminal == "real-breach":
        game.steppe_khan = "破关可汗"
        game.steppe_strength = 90.0
        game.dims["军备"] = 20.0
        game.dynasty_hp = 20.0
        monkeypatch.setattr(foreign, "random", SimpleNamespace(
            random=lambda: 0.0, uniform=lambda low, high: 0.0,
            choice=random.Random(22).choice,
        ))
        game.gamemin()
        assert displayed == [(420.0, 72.5, 72.5, 80.0, 0.0)]
        assert game.last_fiscal_net == 320.0
    else:
        game.treasury = 40.0
        game.last_fiscal_income, game.last_fiscal_expense, game.last_fiscal_net = 123, 45, 78
        game._dynasty_collapse("天命")
        assert displayed == [(40.0, 25.0, 25.0, 45, 0.0)]
        assert (game.last_fiscal_income, game.last_fiscal_expense, game.last_fiscal_net) == (123, 45, 78)
    assert game.dynasty_die and not game.ongame
    game.update_dims_ui()
    assert_cash_projection_and_ui(game)
    assert displayed[0][1] == game.get_dim("财赋")


@pytest.mark.parametrize("treasury,expected", [(-200.0, 0.0), (0.0, 20.0), (640.0, 100.0), (2000.0, 100.0)])
def test_projection_clamps_without_changing_cash_or_accounts(game, treasury, expected):
    # Negative cash is a synthetic clamp probe, not a reachable settled balance.
    game.treasury = treasury
    account = (game.last_fiscal_income, game.last_fiscal_expense, game.last_fiscal_net)
    game.sync_caifu_from_treasury()
    assert game.get_dim("财赋") == expected
    assert game.treasury == treasury
    assert account == (game.last_fiscal_income, game.last_fiscal_expense, game.last_fiscal_net)
