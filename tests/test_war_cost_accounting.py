"""War expenses close in the producing year, including an actual terminal breach."""
import os
import random

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog
import pytest

from dynasty.app import DynastyApp
from dynasty.models import Person, RebelArmy


@pytest.fixture
def game(monkeypatch):
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    monkeypatch.setattr(QDialog, "exec", lambda self: 0)
    monkeypatch.setattr(QApplication, "exec", lambda self: 0)
    window = DynastyApp()
    window.timer.stop()
    window.auto_run = False
    window.dynasty, window.emperor, window.yearNumber = "唐", "李先帝", "贞观"
    window.gamestart()
    window.timer.stop()
    window.update_ui = lambda: None
    yield window
    for timer in window.findChildren(QTimer):
        timer.stop()
    window.close()
    window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.quit()


def quiet_year_except(game, monkeypatch, rebellion=None, foreign=None):
    """Keep the production gamemin orchestration and finance; isolate other phases."""
    for method in (
        "event_happen", "gamemin_family_aging_death", "gamemin_emperor",
        "gamemin_dynasty", "gamemin_family_marriage_birth", "update_crown_prince",
        "gamemin_family_shihao_titles", "_clan_politics", "gamemin_party",
        "gamemin_court", "gamemin_exam", "gamemin_local_gov", "gamemin_military",
        "gamemin_eunuch", "gamemin_harem", "gamemin_omen", "prune_unimportant_people",
        "dynasty_function_st", "gamemin_dimensions",
    ):
        monkeypatch.setattr(game, method, lambda: None)
    monkeypatch.setattr(game, "gamemin_rebellion", rebellion or (lambda: None))
    monkeypatch.setattr(game, "gamemin_foreign", foreign or (lambda: None))


def test_real_annual_orchestration_books_multiple_costs_once_then_quiet_years(game, monkeypatch):
    monkeypatch.setattr(game, "emperor_traits", lambda: [])
    rebel = RebelArmy(1, "贼首", 8, "河南", "闯", 21)
    rebel.strength = 40
    game.steppe_khan = game.steppe_heqin_khan = "可汗"
    game.steppe_strength = 80
    game._append_rebel_event = lambda *args, **kwargs: None
    game._append_foreign_event = lambda *args, **kwargs: None
    monkeypatch.setattr(random, "uniform", lambda low, high: 0.0)
    charged = []
    original_charge = game.charge_war_cost

    def record_charge(amount):
        charged.append(amount)
        original_charge(amount)

    monkeypatch.setattr(game, "charge_war_cost", record_charge)
    quiet_year_except(
        game, monkeypatch,
        rebellion=lambda: game._rebel_campaign(rebel),
        foreign=game._steppe_yearly,
    )
    game.year = 20
    game.treasury = 100
    game.dims.update({"民力": 60.0, "吏治": 60.0})
    game.ministers, game.local_officials, game.military_officials = [], [], []
    game.military_posts, game.people = {}, []
    game._extra_tax_active = False
    game._finance_deficit_chain = lambda treasury=None: None
    game._finance_mutiny_check = lambda treasury=None: None
    expected_war_expense = round(90 * (0.96 if "恭俭" in game.emperor_traits() else 1.0), 1)

    game.gamemin()
    assert charged == [60.0, 30.0]
    assert game.last_fiscal_income == 400
    assert game.last_fiscal_expense == expected_war_expense
    assert game.last_fiscal_net == round(400 - expected_war_expense, 1)
    assert game.treasury == 100 + 400 - expected_war_expense
    assert game._war_cost_this_year == 0
    assert game._fiscal_year_open is False

    monkeypatch.setattr(game, "gamemin_rebellion", lambda: None)
    monkeypatch.setattr(game, "gamemin_foreign", lambda: None)
    game.dims.update({"民力": 60.0, "吏治": 60.0})
    game.gamemin()
    assert charged == [60.0, 30.0]
    assert game.last_fiscal_expense == 0
    assert game.last_fiscal_net == 400
    assert game.treasury == 100 + 400 - expected_war_expense + 400
    assert game._war_cost_this_year == 0


def test_no_war_year_is_normal_fiscal_control(game, monkeypatch):
    quiet_year_except(game, monkeypatch)
    game.year = 20
    game.treasury = 100
    game.dims.update({"民力": 60.0, "吏治": 60.0})
    game.ministers, game.local_officials, game.military_officials = [], [], []
    game.military_posts, game.people = {}, []
    game.gamemin()
    assert (game.last_fiscal_income, game.last_fiscal_expense, game.last_fiscal_net) == (400, 0, 400)
    assert game.treasury == 500


def test_preexisting_save_pending_cost_is_consumed_once(game, monkeypatch):
    monkeypatch.setattr(game, "emperor_traits", lambda: [])
    quiet_year_except(game, monkeypatch)
    game.year = 20
    game.treasury = 100
    game.dims.update({"民力": 60.0, "吏治": 60.0})
    game.ministers, game.local_officials, game.military_officials = [], [], []
    game.military_posts, game.people = {}, []
    game._extra_tax_active = False
    game._war_cost_this_year = 60

    game.gamemin()
    assert (game.last_fiscal_expense, game.last_fiscal_net, game.treasury) == (60, 340, 440)
    assert game._war_cost_this_year == 0
    game.gamemin()
    assert (game.last_fiscal_expense, game.last_fiscal_net, game.treasury) == (0, 400, 840)
    assert game._war_cost_this_year == 0


def test_same_year_war_cost_drives_deficit_using_cash_combat_already_read(game, monkeypatch):
    monkeypatch.setattr(game, "emperor_traits", lambda: [])
    quiet_year_except(game, monkeypatch)
    game.year = 20
    game.treasury = 100
    game.dims.update({"民力": 60.0, "吏治": 60.0, "军备": 60.0})
    game.ministers, game.local_officials, game.military_officials = [], [], []
    game.military_posts = {}
    game.people = [Person(i, f"王{i}", "M", 0, None, None, 1) for i in range(60)]
    for person in game.people:
        person.title_rank = 1
    game._extra_tax_active = False
    seen = []
    deficit_calls = []
    original_deficit = game._finance_deficit_chain

    def battle():
        seen.append(game.treasury)
        game.charge_war_cost(60)

    def record_deficit(treasury=None):
        deficit_calls.append((game.last_fiscal_net, treasury))
        original_deficit(treasury)

    monkeypatch.setattr(game, "gamemin_rebellion", battle)
    monkeypatch.setattr(game, "_finance_deficit_chain", record_deficit)
    monkeypatch.setattr(random, "random", lambda: 1.0)
    game.gamemin()

    assert seen == [20]
    assert game.last_fiscal_expense == 540
    assert game.last_fiscal_net == -140
    assert game.treasury == 0
    assert deficit_calls == [(-140, 0)]
    assert game.deficit_years == 1
    assert game._war_cost_this_year == 0


def test_real_foreign_breach_settles_last_raid_cost_before_end_display(game, monkeypatch):
    monkeypatch.setattr(game, "emperor_traits", lambda: [])
    real_foreign = game.gamemin_foreign
    quiet_year_except(game, monkeypatch)
    game.year = 20
    game.treasury = 100
    game.dims.update({"民力": 60.0, "吏治": 60.0})
    game.ministers, game.local_officials, game.military_officials = [], [], []
    game.military_posts, game.people = {}, []
    game.gamemin_finance(defer_war=True)
    game.dims["军备"] = 20
    game.dynasty_hp = 20
    game.steppe_khan = "破关可汗"
    game.steppe_strength = 100
    game._steppe_yearly = lambda: None
    game._heqin_check = lambda: None
    game._wokou_yearly = lambda: None
    game._tributary_flavor = lambda: None
    monkeypatch.setattr(random, "random", lambda: 0.0)
    charged = []
    original_charge = game.charge_war_cost

    def record_charge(amount):
        charged.append(amount)
        original_charge(amount)

    monkeypatch.setattr(game, "charge_war_cost", record_charge)
    observed = []
    game.show_end_game_dialog = lambda: observed.append(
        (game.treasury, game.last_fiscal_expense, game.last_fiscal_net, game._war_cost_this_year)
    )
    real_foreign()
    assert game.dynasty_die and not game.ongame
    assert charged == [80.0]
    assert observed == [(420, 80, 320, 0.0)]
    assert game._fiscal_year_open is False


def test_terminal_pending_without_open_ledger_does_not_relabel_old_snapshot(game):
    game.emperor_traits = lambda: []
    game.treasury = 100
    game.last_fiscal_income = 123
    game.last_fiscal_expense = 45
    game.last_fiscal_net = 78
    game.charge_war_cost(60)
    observed = []
    game.show_end_game_dialog = lambda: observed.append(
        (game.treasury, game.last_fiscal_income, game.last_fiscal_expense, game.last_fiscal_net)
    )
    game._dynasty_collapse("民变")
    assert observed == [(40, 123, 45, 78)]
    assert game._war_cost_this_year == 0
