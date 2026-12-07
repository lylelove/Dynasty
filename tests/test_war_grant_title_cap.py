"""A17-F1: real border victories respect the living earl cap and fiscal cost.

Production models, events, awards, ledger, annual review and fiscal expense run
unchanged. Only the clock/imperial-trait boundaries and RNG inputs are fixed;
no old Git source, GUI, save files, or copied award algorithm is required.
"""
from contextlib import contextmanager
from copy import deepcopy
import random

import pytest

from dynasty import flavor
from dynasty.mixins.finance import FinanceMixin
from dynasty.mixins.military import MilitaryMixin, POST_ZONGBING
from dynasty.mixins.nobility import (
    JUE_BO, JUE_CAP, JUE_HOU, JUE_WAR_CHANCE, NobilityMixin,
)
from dynasty.models import MilitaryOfficial


class WarGrantGame(MilitaryMixin, NobilityMixin, FinanceMixin):
    def __init__(self):
        self.year = 40
        self.dynasty_hp = 60.0
        self.emperor = "测试帝"
        self.emperor_zunhao = ""
        self.emperor_id = 1
        self.military_officials = []
        self.military_posts = {}
        self.military_jue_history = []
        self.used_military_jue_hao = set()
        self.event_happened = []
        self.ministers = []
        self.local_officials = []
        self.people = []

    def era_time_now(self):
        return flavor.era_time(self.year, "测试", 1)

    def emperor_traits(self):
        return []


@pytest.fixture
def game():
    previous = random.getstate()
    random.seed(20261201)
    try:
        yield WarGrantGame()
    finally:
        random.setstate(previous)


def add_official(game, *, station="", retired=True):
    wid = len(game.military_officials) + 1
    w = MilitaryOfficial(wid, f"武臣{wid}", -5, 10,
                         POST_ZONGBING if station else "", station)
    w.retired = retired
    w.ability, w.merit = 8, 0
    game.military_officials.append(w)
    if station:
        game.military_posts[(station, POST_ZONGBING, 0)] = w.id
    return w


def add_holders(game, count):
    """Real grants construct existing idle holders, including old over-cap saves."""
    holders = []
    for _ in range(count):
        w = add_official(game)
        game._grant_military_jue(w, JUE_BO, "开国")
        holders.append(w)
    return holders


def add_candidate(game, station="辽东", merit=4):
    w = add_official(game, station=station, retired=False)
    w.merit = merit
    return w


@contextmanager
def bounded_rng(monkeypatch, draws):
    """Fail on extra/missing random draws; choices really sample legal pools."""
    pending = iter(draws)
    trace = []
    sampler = random.Random(23)

    def draw():
        value = next(pending)  # An unexpected RNG call fails this test.
        assert 0 <= value < 1
        trace.append(("random", value))
        return value

    def choice(values):
        result = sampler.choice(values)
        trace.append(("choice", tuple(values), result))
        return result

    with monkeypatch.context() as patch:
        patch.setattr(random, "random", draw)
        patch.setattr(random, "choice", choice)
        yield trace
        assert list(pending) == [], "production skipped expected RNG calls"


def sortie(game, monkeypatch, grant_draw=None):
    # Liaodong wins; eight vacant border seats remain quiet. The real Jinyiwei
    # method sees no seat and returns, rather than being replaced with a no-op.
    draws = [0.0] + ([] if grant_draw is None else [grant_draw]) + [0.99] * 8
    assert game._military_events.__func__ is MilitaryMixin._military_events
    assert game._military_jue_war_grant.__func__ is NobilityMixin._military_jue_war_grant
    with bounded_rng(monkeypatch, draws) as trace:
        game._military_events()
    return trace


def living_earls(game):
    return [w for w in game.alive_jue_holders() if w.jue_rank == JUE_BO]


def fiscal_snapshot(game):
    assert game._fiscal_expense.__func__ is FinanceMixin._fiscal_expense
    total = game._fiscal_expense()
    # The controlled population has no civil officials, clan or other expenses.
    base = 4.0 * len(game.military_posts) + 0.4 * sum(
        w.is_alive and not w.retired for w in game.military_officials)
    return len(living_earls(game)), round(total - base, 8), round(total, 8)


@pytest.mark.parametrize("count", [10, 11])
def test_real_victory_at_or_above_cap_keeps_titles_ledger_and_stipend(
        game, monkeypatch, count):
    holders = add_holders(game, count)
    w = add_candidate(game)
    before = fiscal_snapshot(game)
    ledger = deepcopy(game.military_jue_history)
    names = set(game.used_military_jue_hao)
    holder_state = [vars(holder).copy() for holder in holders]
    sortie(game, monkeypatch)
    after = fiscal_snapshot(game)
    assert before == after == (count, round(count * 0.8, 8), round(4.4 + count * 0.8, 8))
    assert w.merit == 6 and game.dynasty_hp == 61.5
    assert w.nickname and w.jue_rank == 0 and w.tiequan == 0
    assert game.military_jue_history == ledger
    assert game.used_military_jue_hao == names
    assert [vars(holder) for holder in holders] == holder_state
    assert len(game.event_happened) == 1
    assert w.name in game.event_happened[0]["event"]
    assert "出塞" in game.event_happened[0]["event"]
    print(f"cap control: before={before}, after={after}, merit={w.merit}, hp={game.dynasty_hp}")


def test_nine_living_plus_dead_and_history_still_grants_with_original_rng_order(
        game, monkeypatch):
    holders = add_holders(game, 9)
    dead = add_holders(game, 1)[0]
    dead.is_alive = False
    game._military_jue_on_death(dead, "卒")
    # An unrelated ledger-only historical title must not consume a live slot.
    game.military_jue_history.append({**game.military_jue_history[-1], "mid": 999})
    w = add_candidate(game)
    prior_events = len(game.event_happened)
    assert fiscal_snapshot(game) == (9, 7.2, 11.6)
    trace = sortie(game, monkeypatch, 0.0)
    assert living_earls(game) == holders + [w]
    assert fiscal_snapshot(game) == (10, 8.0, 12.4)
    assert (w.merit, w.jue_year, w.jue_hereditary, w.tiequan) == (6, 40, False, 1)
    record = game.military_jue_history[-1]
    assert (record["mid"], record["rank"], record["end_year"]) == (w.id, JUE_BO, None)
    assert len(game.event_happened) == prior_events + 2
    assert "以边功封" in game.event_happened[-1]["event"]
    # Victory -> hero nickname -> sortie wording -> award lottery -> title name.
    assert [item[0] for item in trace] == [
        "random", "choice", "choice", "random", "choice", *["random"] * 8]
    print(f"positive: living=9->10, stipend=7.2->8.0, expense=11.6->12.4; trace={trace[:5]}")


def test_two_same_year_real_victories_use_last_slot_only_once_then_death_releases_it(
        game, monkeypatch):
    holders = add_holders(game, 9)
    first = add_candidate(game)
    second = add_candidate(game, "宣府")
    with bounded_rng(monkeypatch, [0.0, 0.0, 0.0] + [0.99] * 7):
        game._military_events()
    assert (first.jue_rank, second.jue_rank) == (JUE_BO, 0)
    assert (first.merit, second.merit, game.dynasty_hp) == (6, 6, 63.0)
    assert fiscal_snapshot(game) == (10, 8.0, 16.8)
    assert len(game.event_happened) == 3  # Two victories, one grant.
    holders[0].is_alive = False
    game._military_jue_on_death(holders[0], "卒")
    assert len(living_earls(game)) == 9
    # Same year: Liaodong quiet, Xuanfu wins and now qualifies for the free slot.
    with bounded_rng(monkeypatch, [0.99, 0.0, 0.0] + [0.99] * 7):
        game._military_events()
    assert game.year == 40 and second.jue_rank == JUE_BO and second.merit == 8
    assert fiscal_snapshot(game) == (10, 8.0, 16.8)
    assert len([e for e in game.event_happened if "以边功封" in e["event"]]) == 2


@pytest.mark.parametrize("count,granted", [(9, True), (10, False)])
def test_annual_review_agrees_with_living_slot_count(game, monkeypatch, count, granted):
    add_holders(game, count)
    w = add_candidate(game, merit=8)
    with bounded_rng(monkeypatch, [0.0] if granted else []):
        game._military_jue_check()
    assert bool(w.jue_rank) is granted
    assert fiscal_snapshot(game) == (10, 8.0, 12.4)


@pytest.mark.parametrize("condition", ["dead", "disgraced", "titled", "low_merit", "lottery_miss"])
def test_other_existing_war_grant_gates_unchanged(game, monkeypatch, condition):
    w = add_candidate(game, merit=6)
    if condition == "dead":
        w.is_alive = False
    elif condition == "disgraced":
        w.disgraced = True
    elif condition == "titled":
        game._grant_military_jue(w, JUE_BO, "开国")
    elif condition == "low_merit":
        w.merit = 5
    ledger = deepcopy(game.military_jue_history)
    before = vars(w).copy()
    with bounded_rng(monkeypatch, [JUE_WAR_CHANCE] if condition == "lottery_miss" else []):
        game._military_jue_war_grant(w)
    assert vars(w) == before and game.military_jue_history == ledger
    assert game.event_happened == []


def test_war_grant_reads_actual_cap_constant(game, monkeypatch):
    add_holders(game, 2)
    w = add_candidate(game, merit=6)
    monkeypatch.setitem(JUE_CAP, JUE_BO, 2)
    with bounded_rng(monkeypatch, []):
        game._military_jue_war_grant(w)
    assert w.jue_rank == 0 and len(living_earls(game)) == 2


def test_active_and_idle_earls_share_the_same_cap(game, monkeypatch):
    holders = add_holders(game, 10)
    active = holders[0]
    active.retired = False
    active.station, active.post = "宣府", POST_ZONGBING
    game.military_posts[(active.station, active.post, 0)] = active.id
    w = add_candidate(game)
    # The active earl has no military merit, so Xuanfu has no sortie lottery.
    with bounded_rng(monkeypatch, [0.0] + [0.99] * 7):
        game._military_events()
    assert w.merit == 6 and w.jue_rank == 0
    assert fiscal_snapshot(game) == (10, 8.0, 16.8)


def test_other_living_ranks_do_not_consume_earl_slots(game, monkeypatch):
    add_holders(game, 9)
    marquis = add_official(game)
    game._grant_military_jue(marquis, JUE_HOU, "开国")
    w = add_candidate(game)
    sortie(game, monkeypatch, 0.0)
    assert w.jue_rank == JUE_BO and len(living_earls(game)) == 10
    assert len(game.alive_jue_holders()) == 11
    assert game._fiscal_expense() == pytest.approx(13.6)  # 4.4 + 10*0.8 + 1.2.
