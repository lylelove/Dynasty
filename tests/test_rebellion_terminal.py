"""A rebellion breach stops the current batch before the next rebel mutates state."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog
import pytest

from dynasty.app import DynastyApp
from dynasty.models import RebelArmy, REBEL_STATUS_ACTIVE


@pytest.fixture
def game(monkeypatch):
    """Use the real Qt application and DynastyApp mixin path, without showing dialogs."""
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


def _rebel(rid, name, strength, year):
    rebel = RebelArmy(rid, name, 8, "河南", "闯", year)
    rebel.strength = strength
    rebel.status = REBEL_STATUS_ACTIVE
    return rebel


def test_breach_stops_second_rebel_before_cost_or_chronicle_mutation(game, monkeypatch):
    """The actual yearly path preserves the terminal snapshot after the first breach."""
    first = _rebel(1, "首股渠帅", 120.0, 40)
    second = _rebel(2, "次股渠帅", 40.0, 40)
    game.year = 40
    game.dynasty_hp = 20.0
    game.dims.update({"民力": 0.0, "吏治": 0.0, "军备": 0.0})
    game.rebels = [first, second]
    game.next_rebel_id = 3
    shown = []

    def record_end_game_entry():
        shown.append(
            (
                game.dynasty_hp,
                game._war_cost_this_year,
                second.status,
                second.strength,
                game.event_happened[-1]["event"],
            )
        )

    game.show_end_game_dialog = record_end_game_entry

    # The first rebel's capital check is deterministic; no rise check occurs
    # because the legal active-rebel maximum has already been reached.
    monkeypatch.setattr("dynasty.mixins.rebellion.random.random", lambda: 0.0)
    game.gamemin_rebellion()

    terminal_snapshot = (
        game.dynasty_hp,
        game.dynasty_die,
        game.ongame,
        game.dynasty_fall_reason,
        game._war_cost_this_year,
        second.status,
        second.strength,
        [entry["event"] for entry in game.event_happened[-2:]],
    )
    assert terminal_snapshot[:5] == (0.0, True, False, "民变", 0.0)
    assert terminal_snapshot[5:7] == (REBEL_STATUS_ACTIVE, 40.0)
    assert "京师" in terminal_snapshot[7][0]
    assert "史臣曰" in terminal_snapshot[7][1]
    assert "会剿" not in "".join(terminal_snapshot[7])
    assert shown == [(0.0, 0.0, REBEL_STATUS_ACTIVE, 40.0, terminal_snapshot[7][1])]

    # A repeated public call is a no-op, including no post-terminal chronicle.
    event_snapshot = list(game.event_happened)
    state_snapshot = (
        game.dynasty_hp,
        game.dynasty_fall_reason,
        game._war_cost_this_year,
        second.status,
        second.strength,
    )
    game.gamemin_rebellion()
    assert list(game.event_happened) == event_snapshot
    assert (
        game.dynasty_hp,
        game.dynasty_fall_reason,
        game._war_cost_this_year,
        second.status,
        second.strength,
    ) == state_snapshot


def test_two_nonterminal_rebels_still_evolve_in_original_order(game, monkeypatch):
    """The boundary guard only stops after a terminal evolution, not a normal batch."""
    first = _rebel(1, "首股渠帅", 20.0, 40)
    second = _rebel(2, "次股渠帅", 20.0, 40)
    game.year = 40
    game.dynasty_hp = 100.0
    game.dims.update({"民力": 60.0, "吏治": 60.0, "军备": 60.0})
    game.rebels = [first, second]
    game.show_end_game_dialog = lambda: None
    monkeypatch.setattr("dynasty.mixins.rebellion.random.random", lambda: 1.0)
    monkeypatch.setattr("dynasty.mixins.rebellion.random.uniform", lambda low, high: 0.0)

    game.gamemin_rebellion()

    assert [rebel.strength for rebel in game.rebels] == [12.0, 12.0]
    assert all(rebel.status == REBEL_STATUS_ACTIVE for rebel in game.rebels)
    assert game._war_cost_this_year == 0.0


def test_second_rebel_is_actionable_when_evolved_before_terminal(game, monkeypatch):
    """The skipped second rebel would otherwise charge and change the kingdom."""
    second = _rebel(2, "次股渠帅", 40.0, 40)
    game.year = 40
    game.dynasty_hp = 100.0
    game.dims.update({"民力": 0.0, "吏治": 0.0, "军备": 0.0})
    game.rebels = [second]
    game.show_end_game_dialog = lambda: None
    monkeypatch.setattr("dynasty.mixins.rebellion.random.random", lambda: 1.0)
    monkeypatch.setattr("dynasty.mixins.rebellion.random.uniform", lambda low, high: low)

    game._rebel_yearly_evolve(second)

    assert second.strength > 40.0
    assert game._war_cost_this_year > 0.0
    assert game.dynasty_hp < 100.0
