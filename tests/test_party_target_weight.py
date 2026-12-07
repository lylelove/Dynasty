"""Deterministic target weights and a real, pure-model impeachment path.

No application, event loop, saves, screenshots, or yearly simulation is used.
Only random thresholds are directed; attack, event, and dismissal stay real.
"""
import random
from collections import Counter
from unittest.mock import Mock

import pytest

from dynasty.mixins.court import CourtMixin, POST_SHOUFU, SIX_DEPUTIES
from dynasty.mixins.events import EventsMixin
from dynasty.mixins.party import PartyMixin, official_power
from dynasty.models import Minister, Party


@pytest.fixture(autouse=True)
def restore_random_state():
    state = random.getstate()
    random.seed(20261201)
    try:
        yield
    finally:
        random.setstate(state)


def make_holders(weights, upright):
    holders = []
    for index, weight in enumerate(weights):
        post = SIX_DEPUTIES[index]
        minister = Minister(134 + index, f"测试臣{index}", -30, 10, post)
        minister.personality = ["耿直"] if index in upright else []
        minister.ability = 5
        holders.append((weight, post, minister))
    return holders


@pytest.mark.parametrize(
    "weights,upright,effective",
    [
        ([4, 4], {0}, [5, 4]),
        ([4, 4], {1}, [4, 5]),
        ([4, 4], set(), [4, 4]),
        ([4, 4, 4], {0}, [5, 4, 4]),
        ([4, 4, 4], {1}, [4, 5, 4]),
        ([4, 4, 4], {2}, [4, 4, 5]),
        ([4, 4, 4], {0, 1}, [5, 5, 4]),
        ([4, 4, 4], {0, 1, 2}, [5, 5, 5]),
        ([7, 4, 4], {0}, [8, 4, 4]),
        ([7, 4, 4], {1}, [7, 5, 4]),
        ([7, 4, 4], {2}, [7, 4, 5]),
        ([10, 8, 7, 6, 4], {0, 2, 4}, [11, 8, 8, 6, 5]),
    ],
)
def test_midpoints_assign_each_bonus_to_its_owner(monkeypatch, weights, upright, effective):
    holders = make_holders(weights, upright)
    before = list(holders)
    sample_count = sum(effective) * 100
    thresholds = ((index + 0.5) / sample_count for index in range(sample_count))
    draw = Mock(side_effect=thresholds)
    monkeypatch.setattr(random, "random", draw)

    counts = Counter(PartyMixin()._pick_target(holders)[1].id for _ in range(sample_count))

    assert [counts[minister.id] for _, _, minister in holders] == [
        weight * 100 for weight in effective
    ]
    assert holders == before
    assert draw.call_count == sample_count


def test_first_upright_wins_original_wrong_target_threshold(monkeypatch):
    holders = make_holders([4, 4], {0})
    draw = Mock(return_value=0.52)
    monkeypatch.setattr(random, "random", draw)

    post, target = PartyMixin()._pick_target(holders)

    assert target.id == 134
    assert post == holders[0][1]
    draw.assert_called_once_with()


@pytest.mark.parametrize("reverse", [False, True])
def test_equal_weight_reordering_keeps_bonus_with_person(monkeypatch, reverse):
    holders = make_holders([4, 4], {0})
    if reverse:
        holders.reverse()
    # This threshold lies in the upright person's interval in either order.
    draw = Mock(return_value=0.52)
    monkeypatch.setattr(random, "random", draw)

    assert PartyMixin()._pick_target(holders)[1].id == 134
    assert [minister.id for _, _, minister in holders] == (
        [135, 134] if reverse else [134, 135]
    )
    draw.assert_called_once_with()


@pytest.mark.parametrize(
    "roll,expected_index",
    [(0.0, 0), (0.5, 0), (0.500001, 1), (0.999999, 1), (1.0, 1)],
)
def test_no_bonus_preserves_inclusive_boundaries(monkeypatch, roll, expected_index):
    holders = make_holders([4, 4], set())
    draw = Mock(return_value=roll)
    monkeypatch.setattr(random, "random", draw)

    assert PartyMixin()._pick_target(holders) == holders[expected_index][1:]
    draw.assert_called_once_with()


@pytest.mark.parametrize("roll,expected_index", [(0.625, 0), (0.625001, 1)])
def test_effective_weight_boundary_is_still_inclusive(monkeypatch, roll, expected_index):
    holders = make_holders([4, 3], {0})
    draw = Mock(return_value=roll)
    monkeypatch.setattr(random, "random", draw)

    assert PartyMixin()._pick_target(holders) == holders[expected_index][1:]
    draw.assert_called_once_with()


def test_defensive_fallthrough_still_returns_last_holder(monkeypatch):
    holders = make_holders([4, 4], {0})
    # Synthetic over-total threshold reaches the existing defensive branch;
    # this does not claim an out-of-range roll is naturally RNG-reachable.
    draw = Mock(return_value=1.01)
    monkeypatch.setattr(random, "random", draw)

    assert PartyMixin()._pick_target(holders) == holders[-1][1:]
    draw.assert_called_once_with()


class PurePartyCourt(PartyMixin, CourtMixin, EventsMixin):
    """Compose production methods without constructing the Qt application."""


@pytest.mark.parametrize(
    "upright,roll,expected_id",
    [({0}, 0.52, 134), ({1}, 0.48, 135), (set(), 0.52, 135)],
)
def test_real_attack_removes_selected_person_and_closes_only_their_term(
    monkeypatch, upright, roll, expected_id
):
    game = PurePartyCourt()
    game.year = 20
    game.d_time = "测试二十年"
    game.emperor_ab = 5
    game.dynasty_hp = 80.0
    game.party_events = []
    game.event_happened = []
    game.post_history = {}
    attacker = Party(1, "攻党", "测试", 10)
    rival = Party(2, "守党", "测试", 10)
    holders = make_holders([4, 4], upright)
    leader = Minister(133, "攻党魁", -35, 5, POST_SHOUFU)
    leader.ability = 9
    leader.party_id = attacker.id
    attacker.leader_id = leader.id
    attacker.power = official_power(leader)
    game.ministers = [leader] + [minister for _, _, minister in holders]
    game.court_posts = {POST_SHOUFU: leader.id}
    game._open_post_term(leader, leader.post)
    for _, post, minister in holders:
        minister.party_id = rival.id
        game.court_posts[post] = minister.id
        game._open_post_term(minister, post)
    rival.power = sum(official_power(minister) for _, _, minister in holders)
    assert game._rival_court_holders(rival) == holders
    draw = Mock(side_effect=[roll, 0.99, 0.0])
    monkeypatch.setattr(random, "random", draw)

    game._party_attack(attacker, rival)

    assert draw.call_count == 3  # one selection, then attack and defence
    assert attacker.last_strife_year == game.year
    assert attacker.strife_wins == 1
    assert leader.merit == 1
    assert game.dynasty_hp == pytest.approx(79.7)
    assert game.court_posts[POST_SHOUFU] == leader.id
    assert game.post_history[POST_SHOUFU][-1]["end_year"] is None
    for _, post, minister in holders:
        term = game.post_history[post][-1]
        if minister.id == expected_id:
            assert minister.retired and minister.is_alive
            assert game.court_posts[post] is None
            assert term["end_year"] == game.year
            assert term["exit"] == "劾罢"
        else:
            assert not minister.retired and minister.is_alive
            assert game.court_posts[post] == minister.id
            assert term["end_year"] is None
            assert term["exit"] == ""
    target = game.get_minister_by_id(expected_id)
    assert len(game.party_events) == 1
    assert game.party_events[0]["people"] == [{"id": expected_id, "name": target.name}]
    assert target.name in game.party_events[0]["event"]
