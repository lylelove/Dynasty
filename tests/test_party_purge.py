"""Pure-model punitive dissolution: real triggers, dismissal, ledgers and refill.

No Qt application or Qt stand-in. Only the RNG threshold and new recruits' name
allocator are directed; recruitment and both production refill chains stay real.
"""
from copy import deepcopy
import random

import pytest

from dynasty.mixins.career import CareerMixin
from dynasty.mixins.court import ALL_POSTS, CourtMixin, POST_CIFU, POST_SHOUFU, SIX_DEPUTIES
from dynasty.mixins.dimensions import DimensionsMixin
from dynasty.mixins.eunuch import EunuchMixin
from dynasty.mixins.events import EventsMixin
from dynasty.mixins.exam import ExamMixin
from dynasty.mixins.local_gov import LocalGovMixin, POST_XUNFU, POST_ZHIFU
from dynasty.mixins.party import PartyMixin
from dynasty.models import LocalOfficial, Minister, Party


class PurePartyGovernment(
    PartyMixin, CourtMixin, LocalGovMixin, EunuchMixin, EventsMixin,
    DimensionsMixin, ExamMixin, CareerMixin,
):
    def generate_minister_name(self):
        # The name registry belongs to the application, not the office lifecycle.
        return f"递补官{self.next_official_id}"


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
    game = PurePartyGovernment()
    game.year = 25
    game.d_time = "测试二十五年"
    game.emperor_id = 2
    game.party_last_emperor_id = 1
    game.emperor = "新君"
    game.emperor_zunhao = ""
    game.emperor_ab = 5
    game.dynasty_hp = 80.0
    game.dims = {"吏治": 50.0}
    game.party_events = []
    game.event_happened = []
    game.post_history = {}
    game.local_post_history = {}
    game.court_posts = {}
    game.local_posts = {}
    game.eunuch_posts = {}
    game.eunuchs = []
    game.scholars = []
    game.exam_sessions = []
    game.ministers = []
    game.local_officials = []
    game.next_official_id = 10000
    party = Party(1, "洛党", "依附权要", 10)
    game.parties = [party]
    for index, post in enumerate(ALL_POSTS):
        m = Minister(100 + index, f"朝臣{index}", -30, -5, post)
        m.ability = 6
        m.age = 55
        m.post_since_year = 20
        game.ministers.append(m)
        game.court_posts[post] = m.id
        game._open_post_term(m, post, start_year=20)
    for index, key in enumerate(game._local_post_keys()):
        region, post, seat = key
        o = LocalOfficial(500 + index, f"外臣{index}", -25, 0, post, region,
                          seat if isinstance(seat, str) else "")
        o.ability = 3
        o.age = 50
        o.post_since_year = 20
        game.local_officials.append(o)
        game.local_posts[key] = o.id
        game._open_local_term(o, *key, start_year=20)
    court_victims = [game.get_shoufu(), game.get_post_holder(SIX_DEPUTIES[0])]
    local_keys = [next(k for k in game.local_posts if k[1] == post)
                  for post in (POST_XUNFU, POST_ZHIFU)]
    local_victims = [game.get_official_by_id(game.local_posts[k]) for k in local_keys]
    for o in court_victims + local_victims:
        o.party_id = party.id
        o.ability = 9  # Would be attractive to both refill chains if left eligible.
    game._party_update_leaders_and_power()

    historical = []
    for index, status in enumerate(("dead", "retired", "unseated", "ghost")):
        m = Minister(2000 + index, f"旧朝臣{index}", -40, -10, POST_SHOUFU)
        o = LocalOfficial(2100 + index, f"旧外臣{index}", -40, -10,
                          local_keys[1][1], local_keys[1][0], local_keys[1][2])
        for person in (m, o):
            person.party_id = party.id
            person.is_alive = status != "dead"
            person.retired = status in ("dead", "retired")
            historical.append(person)
        if status != "ghost":
            game.ministers.append(m)
            game.local_officials.append(o)
        # Closed historical terms must not be rewritten by the new purge.
        game.post_history[POST_SHOUFU].insert(0, {
            "mid": m.id, "name": m.name, "start_year": 5,
            "end_year": 10, "exit": "升迁",
        })
        game.local_post_history[local_keys[1]].insert(0, {
            "mid": o.id, "name": o.name, "start_year": 5,
            "end_year": 10, "exit": "升迁",
        })
    # An intentionally stale bucket is neither an authority for current members
    # nor grounds to dismiss a historical or no-longer-rostered object.
    game._party_buckets[party.id]["active"] = historical
    return game, party, court_victims, local_victims, historical


@pytest.mark.parametrize("trigger", [
    "new_emperor_eunuch", "new_emperor_living_quanchen",
    "new_emperor_retired_quanchen", "lost_eunuch_patron",
])
def test_punitive_paths_vacate_real_seats_close_terms_and_refill(
    government, monkeypatch, trigger,
):
    game, party, court_victims, local_victims, historical = government
    court_seats = {post: mid for post, mid in game.court_posts.items()
                   if mid in {m.id for m in court_victims}}
    local_seats = {key: oid for key, oid in game.local_posts.items()
                   if oid in {o.id for o in local_victims}}
    successor = game.get_post_holder(POST_CIFU)
    if trigger in ("new_emperor_eunuch", "lost_eunuch_patron"):
        party.eunuch_allied = True
    elif trigger == "new_emperor_living_quanchen":
        court_victims[0].quanchen = True
    else:
        leader = next(o for o in historical if isinstance(o, Minister) and o.retired
                      and o.is_alive)
        leader.quanchen = True
        game._set_party_leader(party, leader.id, leader)
    # Object labels can be stale: only actual map keys determine what is vacated.
    court_victims[0].post = POST_CIFU
    local_victims[0].province = "陈旧政区"
    local_victims[0].post = POST_ZHIFU
    before_court = deepcopy(game.post_history)
    before_local = deepcopy(game.local_post_history)
    before_people = {o.id: deepcopy(vars(o)) for o in historical}
    unaffected = [o for o in game.ministers + game.local_officials
                  if o.party_id != party.id]
    before_unaffected = {o.id: deepcopy(vars(o)) for o in unaffected}
    monkeypatch.setattr(random, "random", lambda: 0.0)

    if trigger == "lost_eunuch_patron":
        game._party_eunuch_alliance_check()
        assert game.party_last_emperor_id == 1
    else:
        game._party_new_emperor_check()
        assert game.party_last_emperor_id == game.emperor_id
    event = game.party_events[-1]
    assert event["party_id"] == party.id and event["year"] == game.year
    assert event["notable"] and party.name in event["event"]
    assert any(word in event["event"] for word in ("尽逐", "罢逐", "窜逐"))
    if trigger == "lost_eunuch_patron":
        assert "司礼监失势" in event["event"] or "内廷既败" in event["event"]
    else:
        assert "新君" in event["event"]
        if trigger == "new_emperor_eunuch":
            assert "阉" in event["event"]
    assert any(e["event"] == event["event"] for e in game.event_happened)
    assert len(game.party_events) == 1
    assert game.dynasty_hp == pytest.approx(
        80.0 if trigger == "lost_eunuch_patron" else 80.5)
    assert game.dims["吏治"] == pytest.approx(
        51.0 if trigger == "lost_eunuch_patron"
        else 51.5 if trigger == "new_emperor_eunuch" else 50.0)
    assert party.disbanded and party.disbanded_year == game.year
    assert party.leader_id is None and party.power == 0
    assert party.power_history[-1] == {"year": 25, "power": 0, "members": 0}
    assert party.leader_history[-1]["end_reason"] == "党散"
    assert all(rec["end_year"] is not None for rec in party.leader_history)

    for post, mid in court_seats.items():
        assert game.court_posts[post] is None  # Fails against original implementation.
        term = game.post_history[post][-1]
        assert term["mid"] == mid and term["end_year"] == 25 and term["exit"] == "劾罢"
        assert len(game.post_history[post]) == len(before_court[post])
    for key, oid in local_seats.items():
        assert game.local_posts[key] is None
        term = game.local_post_history[key][-1]
        assert term["mid"] == oid and term["end_year"] == 25 and term["exit"] == "劾罢"
        assert len(game.local_post_history[key]) == len(before_local[key])
    for o in court_victims + local_victims:
        assert o.is_alive and o.retired and o.party_id is None
    for m in court_victims:
        assert m.recall_ready_year == 0 and not m.available_local
    for o in historical:
        expected = before_people[o.id]
        if o in game.ministers + game.local_officials:
            expected["party_id"] = None
        assert vars(o) == expected
    assert all(vars(o) == before_unaffected[o.id] for o in unaffected)
    for history, before, affected in (
        (game.post_history, before_court, court_seats),
        (game.local_post_history, before_local, local_seats),
    ):
        for key, terms in before.items():
            assert history[key][:-1] == terms[:-1]
            if key not in affected:
                assert history[key] == terms

    # Real refill, in annual court-before-local order; no lifecycle mocks.
    monkeypatch.undo()
    game._court_fill_vacancies()
    game._local_gov_fill_vacancies()
    assert game.get_shoufu() is successor  # Normal next-in-line, not the expelled leader.
    expelled_ids = {o.id for o in court_victims + local_victims}
    for posts, history in ((game.court_posts, game.post_history),
                           (game.local_posts, game.local_post_history)):
        assert None not in posts.values()
        assert len(posts.values()) == len(set(posts.values()))
        assert not expelled_ids.intersection(posts.values())
        for key, mid in posts.items():
            opened = [rec for rec in history[key] if rec["end_year"] is None]
            assert len(opened) == 1 and opened[0]["mid"] == mid
    # A repeated check cannot dismiss people twice or rewrite the party ledger.
    before = deepcopy((game.post_history, game.local_post_history, game.party_events,
                       party.leader_history, party.power_history))
    game._party_new_emperor_check()
    game._party_eunuch_alliance_check()
    assert (game.post_history, game.local_post_history, game.party_events,
            party.leader_history, party.power_history) == before


def test_natural_disband_preserves_office_and_open_term(government):
    game, party, court_victims, local_victims, historical = government
    survivor = court_victims[0]
    for o in court_victims[1:] + local_victims + historical:
        if o in game.ministers + game.local_officials:
            o.party_id = None
    game._party_update_leaders_and_power()
    before = deepcopy((game.court_posts, game.local_posts, game.post_history,
                       game.local_post_history, vars(survivor)))

    game._party_disband_check()

    assert party.disbanded and survivor.party_id is None and not survivor.retired
    expected_person = before[-1]
    expected_person["party_id"] = None
    assert (game.court_posts, game.local_posts, game.post_history,
            game.local_post_history, vars(survivor)) == before
    assert game.post_history[POST_SHOUFU][-1]["end_year"] is None
    assert "星散" in game.party_events[-1]["event"]
    assert party.power_history[-1] == {"year": 25, "power": 0, "members": 0}
