"""A21-02: real annual evolution closes exhausted armies without negative strength."""
import json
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
    MilitaryOfficial, RebelArmy, REBEL_STATUS_ACTIVE, REBEL_STATUS_AMNESTY,
    REBEL_STATUS_COLLAPSED, REBEL_STATUS_EXTERMINATED,
)


@pytest.fixture
def game(monkeypatch):
    """Keep real state, yearly entry, persistence, finance and event implementation."""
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


class ScriptedRng:
    """Replace draws only, never production evolution or its side effects."""

    def __init__(self, growth=(), probabilities=()):
        self.growth = iter(growth)
        self.probabilities = iter(probabilities)
        self.calls = []

    def uniform(self, low, high):
        value = next(self.growth)
        assert low <= value <= high
        self.calls.append(("uniform", low, high, value))
        return value

    def random(self):
        value = next(self.probabilities)
        assert 0.0 <= value < 1.0
        self.calls.append(("random", value))
        return value


def prepare(game, strength, minli=50.0, lizhi=60.0):
    game.year = 40
    game.dynasty_hp = 80.0
    game.dims.update({"民力": minli, "吏治": lizhi, "军备": 80.0})
    rebel = RebelArmy(1, "残部渠帅", 1, "河南", "均田免赋", 35)
    rebel.strength = strength
    game.rebels = [rebel]
    game.next_rebel_id = 2
    game.rebel_last_rise_year = 40
    general = MilitaryOfficial(9001, "会剿总兵", 0, 20, POST_ZONGBING, "蓟州")
    general.ability = 9
    game.military_officials = [general]
    game.military_posts = {("蓟州", POST_ZONGBING, 0): general.id}
    game._war_cost_this_year = 17.5
    return rebel, general


def watch_events(game, monkeypatch):
    """Spy delegates to real recorder; non-notable scatter is not a notable entry."""
    recorded = []
    original = game._append_rebel_event

    def record(text, notable=False):
        recorded.append((text, notable))
        original(text, notable=notable)

    monkeypatch.setattr(game, "_append_rebel_event", record)
    return recorded


def unaffected(game):
    return (
        dict(game.dims), game.dynasty_hp, game.treasury,
        game._war_cost_this_year, [w.merit for w in game.military_officials],
        list(game.event_happened), game.ongame, game.dynasty_die,
    )


def assert_closed_once(game, rebel, recorded, before, end_year):
    assert (rebel.strength, rebel.status, rebel.end_year) == (
        0.0, REBEL_STATUS_COLLAPSED, end_year,
    )
    assert rebel not in game.active_rebels()
    assert len(recorded) == 1
    assert recorded[0] == (
        rebellion.fl.rebel_scatter_text(rebel.region, rebel.leader_name), False,
    )
    assert unaffected(game) == before
    # Repeated call and following years do not scatter, charge, reward or evolve again.
    for year in (end_year, end_year + 1, end_year + 2):
        game.year = year
        game.gamemin_rebellion()
    assert (rebel.strength, rebel.status, rebel.end_year) == (
        0.0, REBEL_STATUS_COLLAPSED, end_year,
    )
    assert len(recorded) == 1
    assert unaffected(game) == before


def test_real_yearly_legal_birth_chain_ends_at_zero(game, monkeypatch):
    rebel, _ = prepare(game, 14.0, minli=55.0)
    rng = ScriptedRng(growth=[-1.0, -2.0, -2.0, -2.0], probabilities=[0.9] * 4)
    monkeypatch.setattr(rebellion, "random", rng)
    recorded = watch_events(game, monkeypatch)
    strengths = []
    for year, minli in ((40, 55.0), (41, 50.0), (42, 50.0), (43, 50.0)):
        game.year = year
        game.dims["民力"] = minli
        before = unaffected(game)
        game.gamemin_rebellion()
        strengths.append(rebel.strength)
        if year < 43:
            assert (rebel.status, rebel.end_year) == (REBEL_STATUS_ACTIVE, None)
            assert game.active_rebels() == [rebel]
            assert unaffected(game) == before
    assert strengths == [5.0, 3.0, 1.0, 0.0]
    assert_closed_once(game, rebel, recorded, before, 43)
    assert len(rng.calls) == 8


@pytest.mark.parametrize(
    "minli,strength,growth",
    [(35.0, 1.0, -2.0), (50.0, 1.0, -1.0),
     (55.0, 5.0, -2.0), (55.0, 9.0, -1.0),
     (60.0, 1.0, -2.0), (60.0, 2.0, -2.0)],
)
def test_growth_and_high_minli_losses_close_negative_and_exact_zero(
    game, monkeypatch, minli, strength, growth,
):
    rebel, _ = prepare(game, strength, minli=minli)
    rng = ScriptedRng(growth=[growth], probabilities=[0.9] if minli >= 45 else [])
    monkeypatch.setattr(rebellion, "random", rng)
    recorded = watch_events(game, monkeypatch)
    before = unaffected(game)
    game.gamemin_rebellion()
    assert_closed_once(game, rebel, recorded, before, 40)


def test_seeded_standard_rng_exhausts_legal_army_from_yearly_entry(game, monkeypatch):
    rebel, _ = prepare(game, 14.0, minli=55.0)
    monkeypatch.setattr(rebellion, "random", random.Random(736))
    recorded = watch_events(game, monkeypatch)
    strengths = []
    for year, minli in ((40, 55.0), (41, 50.0), (42, 50.0), (43, 50.0)):
        game.year = year
        game.dims["民力"] = minli
        before = unaffected(game)
        game.gamemin_rebellion()
        strengths.append(rebel.strength)
    assert strengths == pytest.approx([
        4.354952068564165, 2.8433284394213754, 1.1854515281374085, 0.0,
    ])
    assert_closed_once(game, rebel, recorded, before, 43)


@pytest.mark.parametrize("strength", [0.0, -1.0, -20.0])
@pytest.mark.parametrize("minli", [0.0, 50.0, 60.0])
def test_real_old_save_active_nonpositive_cannot_revive_or_amnesty(
    game, monkeypatch, tmp_path, strength, minli,
):
    prepare(game, strength, minli=minli, lizhi=20.0)
    # Genuine serialized full game, not a tiny namespace or replacement loader.
    captured = RebelArmy(2, "已擒渠帅", 1, "山西", "闯", 20)
    captured.strength, captured.status, captured.end_year = 7.5, REBEL_STATUS_EXTERMINATED, 30
    historical = RebelArmy(3, "旧年星散", 1, "陕西", "闯", 20)
    historical.strength, historical.status, historical.end_year = -3.0, REBEL_STATUS_COLLAPSED, 28
    game.rebels.extend([captured, historical])
    game.next_rebel_id = 4
    path = tmp_path / "old-rebellion.json"
    game.save_game_to_path(path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["save_version"] = 1
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    game.load_game_from_path(path)
    rebel = game.rebels[0]
    assert isinstance(rebel, RebelArmy)
    assert (rebel.strength, rebel.status, rebel.end_year) == (strength, REBEL_STATUS_ACTIVE, None)
    assert game.active_rebels() == [rebel]  # Loading itself performs no migration.
    rng = ScriptedRng()  # No amnesty, growth, capital, or battle draw is allowed.
    monkeypatch.setattr(rebellion, "random", rng)
    recorded = watch_events(game, monkeypatch)
    before = unaffected(game)
    game.gamemin_rebellion()
    assert_closed_once(game, rebel, recorded, before, 40)
    assert rng.calls == []
    assert [(r.strength, r.status, r.end_year) for r in game.rebels[1:]] == [
        (7.5, REBEL_STATUS_EXTERMINATED, 30), (-3.0, REBEL_STATUS_COLLAPSED, 28),
    ]


@pytest.mark.parametrize(
    "strength,minli,growth,remaining",
    [(1.0, 35.0, -0.5, 0.5), (5.0, 50.0, -2.0, 3.0),
     (8.5, 55.0, 0.0, 0.5), (20.0, 60.0, 0.0, 12.0),
     (29.0, 60.0, 0.5, 21.5)],
)
def test_positive_growth_and_existing_high_minli_attrition_stay_active(
    game, monkeypatch, strength, minli, growth, remaining,
):
    rebel, _ = prepare(game, strength, minli=minli)
    probabilities = [0.9] if strength <= 25 and minli >= 45 else []
    rng = ScriptedRng(growth=[growth], probabilities=probabilities)
    monkeypatch.setattr(rebellion, "random", rng)
    recorded = watch_events(game, monkeypatch)
    before = unaffected(game)
    game.gamemin_rebellion()
    assert (rebel.strength, rebel.status, rebel.end_year) == (remaining, REBEL_STATUS_ACTIVE, None)
    assert game.active_rebels() == [rebel]
    assert recorded == []
    assert unaffected(game) == before
    assert len(rng.calls) == 1 + len(probabilities)


def test_positive_army_can_still_amnesty_before_growth(game, monkeypatch):
    rebel, general = prepare(game, 1.0)
    rng = ScriptedRng(probabilities=[0.1])
    monkeypatch.setattr(rebellion, "random", rng)
    before_events = len(game.event_happened)
    game.gamemin_rebellion()
    # 原受抚分支改为待决；批准后仍是同一套受抚结果，无额外骰值。
    assert rebel.status == REBEL_STATUS_ACTIVE
    assert game.pending_rebel_decision is not None
    token = game.pending_rebel_decision["id"]
    assert game.resolve_rebel_decision(token, "amnesty")
    assert game.resolve_rebel_decision(token, "amnesty") is None
    assert (rebel.strength, rebel.status, rebel.end_year) == (1.0, REBEL_STATUS_AMNESTY, 40)
    assert game.active_rebels() == []
    assert game.dims["民力"] == 51.0
    assert len(game.event_happened) == before_events + 2  # 原受抚史笔 + 批复实录
    assert (general.merit, game._war_cost_this_year) == (0, 17.5)
    assert rng.calls == [("random", 0.1)]


def test_upper_cap_and_campaign_order_stay_unchanged(game, monkeypatch):
    rebel, general = prepare(game, 119.0, minli=60.0)
    # Growth 122 -> cap 120 -> capital chance misses -> actual campaign defeat.
    rng = ScriptedRng(growth=[3.0, 0.0, 25.0], probabilities=[0.9])
    monkeypatch.setattr(rebellion, "random", rng)
    game.gamemin_rebellion()
    assert (rebel.strength, rebel.status, rebel.end_year) == (120.0, REBEL_STATUS_ACTIVE, None)
    assert game._war_cost_this_year == 117.5
    assert (game.dynasty_hp, general.merit) == (79.0, -2)
    assert (game.dims["民力"], game.dims["军备"]) == (58.5, 77.5)
    assert rng.calls == [
        ("uniform", -2.0, 3.0, 3.0), ("random", 0.9),
        ("uniform", 0, 25, 0.0), ("uniform", 0, 25, 25.0),
    ]


def test_exhaustion_releases_real_rise_slots(game, monkeypatch):
    first, _ = prepare(game, 1.0, minli=35.0)
    second = RebelArmy(2, "第二残部", 1, "山西", "闯", 35)
    second.strength = 1.0
    game.rebels.append(second)
    game.next_rebel_id = 3
    monkeypatch.setattr(rebellion, "random", ScriptedRng(growth=[-2.0, -2.0]))
    game.gamemin_rebellion()
    assert game.active_rebels() == []
    assert all(r.status == REBEL_STATUS_COLLAPSED and r.strength == 0 for r in (first, second))
    game.year = 48
    game.dims["民力"] = 0.0
    monkeypatch.setattr(rebellion, "random", random.Random(1))
    game._rebel_rise_check()  # Real rise routine, unchanged thresholds and population gate.
    assert len(game.active_rebels()) == 1
    assert game.active_rebels()[0].id == 3
    assert 14.0 <= game.active_rebels()[0].strength <= 28.0
