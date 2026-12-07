"""Real prior-year buckets, identity transfer and annual recruitment, without Qt.

Only RNG thresholds and the application-owned name allocator are directed;
identity resolution, promotion, actual seats, party ledgers and events stay real.
"""
from copy import deepcopy
import random
from unittest.mock import Mock

import pytest

from dynasty.mixins.career import CareerMixin
from dynasty.mixins.court import (
    CourtMixin, POST_CIFU, POST_SHOUFU, SIX_DEPUTIES, SIX_MINISTRIES,
)
from dynasty.mixins.dimensions import DimensionsMixin
from dynasty.mixins.events import EventsMixin
from dynasty.mixins.exam import ExamMixin
from dynasty.mixins.local_gov import LocalGovMixin, POST_ZONGDU
from dynasty.mixins.party import PartyMixin, official_power
from dynasty.models import LocalOfficial, Minister, Party


class PureRecruitmentGovernment(
    PartyMixin, CourtMixin, LocalGovMixin, EventsMixin,
    DimensionsMixin, ExamMixin, CareerMixin,
):
    def generate_minister_name(self):
        return f"新官{self.next_official_id}"


@pytest.fixture(autouse=True)
def restore_random_state():
    state = random.getstate()
    random.seed(20261201)
    try:
        yield
    finally:
        random.setstate(state)


@pytest.fixture
def government():
    game = PureRecruitmentGovernment()
    game.year = 24
    game.d_time = "测试二十四年"
    game.emperor_id = game.party_last_emperor_id = 1
    game.emperor_ab = 5
    game.emperor = "测试君"
    game.emperor_zunhao = ""
    game.dynasty_hp = 80.0
    game.dims = {"吏治": 50.0}
    game.party_last_found_year = game.last_jingcha_year = 24
    game.next_official_id = 1000
    game.party_events = []
    game.event_happened = []
    game.post_history = {}
    game.local_post_history = {}
    game.exam_sessions = []
    game.scholars = []
    game.ministers = []
    game.court_posts = {}
    party = Party(1, "洛党", "测试", 12)
    game.parties = [party]
    for mid, post in ((101, POST_SHOUFU), (102, POST_CIFU)):
        m = Minister(mid, f"党魁{mid}", -30, -5, post)
        m.party_id = party.id
        m.ability = 9
        game.ministers.append(m)
        game.court_posts[post] = mid
        game._open_post_term(m, post)
    old = LocalOfficial(501, "转任者", -25, 0, POST_ZONGDU, "两广")
    old.ability = 9
    old.age = 49
    old.ambition = old.integrity = 5
    old.personality = []
    old.exam_year = None
    game.local_officials = [old]
    game.local_posts = {("两广", POST_ZONGDU, 0): old.id}
    game._open_local_term(old, "两广", POST_ZONGDU, 0)
    game._party_update_leaders_and_power()
    assert game._party_unaffiliated == [old]
    return game, party, old


def promote(game, old):
    assert game._promote_local_to_court(SIX_MINISTRIES[0])
    current = game.get_post_holder(SIX_MINISTRIES[0])
    assert current is not old and current.id != old.id
    assert old not in game.local_officials
    assert game.resolve_official_anywhere(old.id) is current
    assert game._party_unaffiliated == [old]  # The real previous-year bucket.
    return current


def next_party_year(game):
    game.year += 1
    game.d_time = f"测试{game.year}年"
    game.gamemin_party()


def test_real_transfer_recruits_current_identity_and_records_true_event(government, monkeypatch):
    game, party, old = government
    current = promote(game, old)
    before_old = deepcopy(vars(old))
    monkeypatch.setattr(random, "random", lambda: 0.0)

    next_party_year(game)

    assert current.party_id == party.id
    assert vars(old) == before_old and old.party_id is None
    assert game.party_members(party.id, active_only=True) == game.ministers
    assert game._party_unaffiliated == []
    assert party.power == sum(official_power(m) for m in game.ministers)
    assert party.power_history[-1] == {"year": 25, "power": party.power, "members": 3}
    assert len(game.party_events) == 1
    event = game.party_events[0]
    assert event["year"] == 25 and event["party_id"] == party.id
    assert event["people"] == [
        {"id": current.id, "name": current.name},
        {"id": party.leader_id, "name": game.resolve_official_anywhere(party.leader_id).name},
    ]
    assert current.name in event["event"] and party.name in event["event"]
    assert old.id not in [person["id"] for person in event["people"]]


@pytest.mark.parametrize("transferred", [False, True])
@pytest.mark.parametrize("status", ["retired", "dead", "removed", "unseated", "affiliated"])
def test_stale_candidates_must_still_be_current_active_unaffiliated_holders(
    government, monkeypatch, transferred, status,
):
    game, party, old = government
    current = promote(game, old) if transferred else old
    if status == "retired":
        current.retired = True
    elif status == "dead":
        current.is_alive = False
    elif status == "removed":
        roster = game.ministers if transferred else game.local_officials
        roster.remove(current)
    elif status == "unseated":
        posts = game.court_posts if transferred else game.local_posts
        for key in list(posts):
            if posts[key] == current.id:
                posts[key] = None
    else:
        current.party_id = 99
    before = deepcopy((vars(old), vars(current)))
    draw = Mock(return_value=0.0)
    monkeypatch.setattr(random, "random", draw)

    game._party_membership_drift()

    assert (vars(old), vars(current)) == before
    assert game.party_events == []
    draw.assert_not_called()


def test_unchanged_candidate_and_waiting_local_keep_original_eligibility(government, monkeypatch):
    game, party, old = government
    game.local_posts[("两广", POST_ZONGDU, 0)] = None
    old.awaiting_court = True  # The documented active local-to-court waiting pool.
    monkeypatch.setattr(random, "random", lambda: 0.0)

    next_party_year(game)

    assert old.party_id == party.id
    assert party.power == sum(official_power(o) for o in game.ministers + [old])
    assert game._party_unaffiliated == []


def test_true_new_official_waits_for_next_year_bucket(government, monkeypatch):
    game, party, old = government
    fresh = game.recruit_minister(SIX_DEPUTIES[0])
    assert fresh not in game._party_unaffiliated
    monkeypatch.setattr(random, "random", lambda: 0.0)

    next_party_year(game)

    assert old.party_id == party.id  # Ordinary previous-year candidate is unchanged.
    assert fresh.party_id is None
    assert game._party_unaffiliated == [fresh]
    next_party_year(game)
    assert fresh.party_id == party.id
    assert game._party_unaffiliated == []


def test_duplicate_aliases_get_one_attempt_even_when_first_roll_fails(government, monkeypatch):
    game, party, old = government
    current = promote(game, old)
    # Defensive duplicate aliases; production normally retains only the old one.
    game._party_unaffiliated.extend([current, old])
    rolls = iter([0.99])
    draw = Mock(side_effect=lambda: next(rolls, 0.0))
    monkeypatch.setattr(random, "random", draw)

    game._party_membership_drift()

    draw.assert_called_once_with()
    assert old.party_id is None and current.party_id is None
    assert game.party_events == []


def test_old_flags_cannot_disqualify_the_active_transferred_identity(government, monkeypatch):
    game, party, old = government
    current = promote(game, old)
    # A detached snapshot is not the authority for the current person's state.
    old.retired = True
    old.is_alive = False
    old.party_id = 99
    before_old = deepcopy(vars(old))
    monkeypatch.setattr(random, "random", lambda: 0.0)

    next_party_year(game)

    assert current.party_id == party.id
    assert vars(old) == before_old
    assert game.party_events[0]["people"][0]["id"] == current.id


def test_previous_year_candidate_order_and_rng_sequence_stay_unchanged(government, monkeypatch):
    game, party, old = government
    ordinary = Minister(103, "普通旧候选", -25, 0, SIX_MINISTRIES[1])
    ordinary.ability = 6
    ordinary.exam_year = None
    game.ministers.append(ordinary)
    game.court_posts[ordinary.post] = ordinary.id
    game._party_update_leaders_and_power()
    assert game._party_unaffiliated == [ordinary, old]
    current = game._party_unaffiliated[1]
    # First candidate fails, second succeeds: preserve the old minister/local order.
    draw = Mock(side_effect=[0.99, 0.0, 0.0, 0.0])
    monkeypatch.setattr(random, "random", draw)

    game._party_membership_drift()

    assert ordinary.party_id is None and current.party_id == party.id
    assert draw.call_count == 4
    assert game.party_events[0]["people"][0]["id"] == old.id
