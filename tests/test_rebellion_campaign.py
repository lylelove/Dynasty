"""A21-01: a real yearly campaign can finish a small, defeated rebel army."""
import os
import random

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog
import pytest

from dynasty.app import DynastyApp
from dynasty.mixins import rebellion
from dynasty.mixins.military import POST_ZONGBING
from dynasty.models import (
    MilitaryOfficial, RebelArmy, REBEL_STATUS_ACTIVE, REBEL_STATUS_EXTERMINATED,
)


@pytest.fixture
def game(monkeypatch):
    """Keep real model, mixin, costs and chronicle; suppress blocking UI only."""
    rng_state = random.getstate()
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
    random.setstate(rng_state)


def prepare_campaign(game, strength=28.0, minli=35.0, hp=80.0):
    game.year = 40
    game.dynasty_hp = hp
    game.dims.update({"民力": minli, "吏治": 60.0, "军备": 80.0})
    rebel = RebelArmy(1, "小股渠帅", 1, "河南", "均田免赋", 35)
    rebel.strength = strength
    game.rebels = [rebel]
    game.next_rebel_id = 2
    general = MilitaryOfficial(9001, "会剿总兵", 0, 20, POST_ZONGBING, "蓟州")
    general.ability = 9
    game.military_officials = [general]
    game.military_posts = {("蓟州", POST_ZONGBING, 0): general.id}
    game._war_cost_this_year = 0.0
    return rebel, general


def set_uniforms(monkeypatch, values):
    """Supply legal, interior draws and retain the exact production call sequence."""
    pending = iter(values)
    calls = []

    def uniform(low, high):
        value = next(pending)
        assert low <= value <= high
        calls.append((low, high, value))
        return value

    monkeypatch.setattr(rebellion.random, "uniform", uniform)
    return calls


@pytest.mark.parametrize("loss,hp,expected_hp", [(23.0, 80.0, 82.0), (22.5, 99.0, 100.0)])
def test_yearly_victory_exterminates_remnants_and_skips_later_years(
    game, monkeypatch, loss, hp, expected_hp,
):
    rebel, general = prepare_campaign(game, hp=hp)
    before_events = len(game.event_happened)
    # Legal small army 28 -> 30.5; every random value is strictly inside its range.
    calls = set_uniforms(monkeypatch, [2.5, 20.0, 5.0, loss])

    game.gamemin_rebellion()

    assert calls == [(-2.0, 3.0, 2.5), (0, 25, 20.0), (0, 25, 5.0), (14.0, 24.0, loss)]
    assert rebel.strength == pytest.approx(30.5 - loss)
    assert rebel.status == REBEL_STATUS_EXTERMINATED
    assert rebel.end_year == 40
    assert game.active_rebels() == []
    assert game.dynasty_hp == expected_hp
    assert game.dims["军备"] == 81.0
    assert game.dims["民力"] == 35.0
    assert general.merit == 2
    assert game._war_cost_this_year == 55.25
    assert game.ongame and not game.dynasty_die
    assert len(game.event_happened) == before_events + 1
    entry = game.event_happened[-1]
    assert entry["time"] == game.era_time_now()
    assert entry["emperor_id"] == game.emperor_id
    assert "河南" in entry["event"] and rebel.leader_name in entry["event"]
    assert "擒" in entry["event"]

    # No battle, growth, repeat reward, fee, or capture chronicle after termination.
    events = list(game.event_happened)
    dims = dict(game.dims)
    for year in (41, 42):
        game.year = year
        game.gamemin_rebellion()
    assert len(calls) == 4
    assert (rebel.status, rebel.end_year, rebel.strength) == (
        REBEL_STATUS_EXTERMINATED, 40, pytest.approx(30.5 - loss),
    )
    assert game.event_happened == events
    assert game.dims == dims
    assert (game.dynasty_hp, general.merit, game._war_cost_this_year) == (expected_hp, 2, 55.25)


def test_seeded_standard_rng_reaches_extermination_from_yearly_entry(game, monkeypatch):
    rebel, general = prepare_campaign(game, strength=30.0)
    # Actual Random.uniform, not scripted endpoints; flavor uses its own unchanged RNG.
    monkeypatch.setattr(rebellion, "random", random.Random(5))

    game.gamemin_rebellion()

    assert rebel.status == REBEL_STATUS_EXTERMINATED
    assert rebel.end_year == 40
    assert rebel.strength == pytest.approx(7.690005636678006)
    assert game.dynasty_hp == 82.0
    assert game._war_cost_this_year == pytest.approx(55.55725423722426)
    assert general.merit == 2
    assert "擒" in game.event_happened[-1]["event"]


@pytest.mark.parametrize("strength,loss,remaining", [(28.0, 22.499, 8.001), (48.0, 23.0, 27.5)])
def test_victory_above_remnant_threshold_keeps_original_effects(
    game, monkeypatch, strength, loss, remaining,
):
    rebel, general = prepare_campaign(game, strength=strength)
    before_events = list(game.event_happened)
    calls = set_uniforms(monkeypatch, [2.5, 20.0, 5.0, loss])
    recorded = []
    original_append = game._append_rebel_event

    def record_event(text, notable=False):
        recorded.append((text, notable))
        original_append(text, notable=notable)

    monkeypatch.setattr(game, "_append_rebel_event", record_event)
    game.gamemin_rebellion()

    assert len(calls) == 4
    assert rebel.strength == pytest.approx(remaining)
    assert (rebel.status, rebel.end_year) == (REBEL_STATUS_ACTIVE, None)
    assert game.active_rebels() == [rebel]
    assert game.dynasty_hp == 80.0
    assert (game.dims["军备"], game.dims["民力"], general.merit) == (81.0, 35.0, 2)
    assert game._war_cost_this_year == 40.0 + (strength + 2.5) * 0.5
    assert len(recorded) == 1 and recorded[0][1] is False
    assert "河南" in recorded[0][0] and "擒" not in recorded[0][0]
    assert game.event_happened == before_events


def test_defeat_keeps_original_random_calls_cost_and_penalties(game, monkeypatch):
    rebel, general = prepare_campaign(game)
    before_events = len(game.event_happened)
    calls = set_uniforms(monkeypatch, [2.5, 5.0, 20.0])

    game.gamemin_rebellion()

    assert calls == [(-2.0, 3.0, 2.5), (0, 25, 5.0), (0, 25, 20.0)]
    assert (rebel.status, rebel.end_year, rebel.strength) == (REBEL_STATUS_ACTIVE, None, 35.5)
    assert game.dynasty_hp == 79.0
    assert (game.dims["军备"], game.dims["民力"], general.merit) == (77.5, 33.5, -2)
    assert game._war_cost_this_year == 55.25
    assert len(game.event_happened) == before_events + 1
    assert "河南" in game.event_happened[-1]["event"]
    assert "擒" not in game.event_happened[-1]["event"]


@pytest.mark.parametrize("minli,remaining", [(35.0, 29.5), (60.0, 21.5)])
def test_below_campaign_gate_adds_no_battle_or_fee(game, monkeypatch, minli, remaining):
    rebel, general = prepare_campaign(game, strength=29.0, minli=minli)
    before_events = list(game.event_happened)
    calls = set_uniforms(monkeypatch, [0.5])

    game.gamemin_rebellion()

    assert calls == [(-2.0, 3.0, 0.5)]
    assert (rebel.status, rebel.end_year, rebel.strength) == (REBEL_STATUS_ACTIVE, None, remaining)
    assert (game.dynasty_hp, general.merit, game._war_cost_this_year) == (80.0, 0, 0.0)
    assert (game.dims["军备"], game.dims["民力"]) == (80.0, minli)
    assert game.event_happened == before_events
