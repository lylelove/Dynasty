"""Military slot regression through real seats, real identities and stock events.

No historical Git object is required. Random adapters delegate to seeded Random;
only the unrelated honorific-offer boundary is inert. No GUI or save writes.
"""
from copy import deepcopy
import random
from types import SimpleNamespace

import pytest

from dynasty import flavor
from dynasty.mixins import events
from dynasty.mixins.dimensions import DimensionsMixin
from dynasty.mixins.emperor import EmperorMixin
from dynasty.mixins.events import EventsMixin
from dynasty.mixins.family import FamilyMixin
from dynasty.mixins.local_gov import PROVINCES
from dynasty.mixins.military import (
    MilitaryMixin, POST_DUZHIHUISHI, POST_ZONGBING, military_seat_keys,
)
from dynasty.models import MilitaryOfficial, Person
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class MilitaryEventGame(GameStateMixin, ResourcesMixin, MilitaryMixin,
                        FamilyMixin, EventsMixin, EmperorMixin, DimensionsMixin):
    def try_offer_zunhao(self):
        return ""


@pytest.fixture
def game():
    previous = random.getstate()
    random.seed(20261201)
    g = MilitaryEventGame()
    g.init_game_state()
    g.military_posts = dict.fromkeys(military_seat_keys())
    g.year, g.jinian = 10, 3
    g.yearNumber, g.emperor = "贞观", "李帝"
    g.emperor_hp, g.dynasty_hp = 60, 60
    g.event_happened = []
    g.reset_reign_fortune_tracking()
    g.start_new_emperor_nianhao_history()
    try:
        yield g
    finally:
        random.setstate(previous)


def add_general(game, wid=100, name="总兵丙", station="辽东"):
    key = next(key for key in military_seat_keys()
               if key[:2] == (station, POST_ZONGBING))
    official = MilitaryOfficial(wid, name, -40, -10, key[1], key[0])
    game.military_officials.append(official)
    game.military_posts[key] = wid
    assert game.get_military_by_id(wid) is official
    assert game.get_military_post_official(*key) is official
    assert game.get_military_by_id.__func__ is MilitaryMixin.get_military_by_id
    return official, key


def add_royal(game, pid):
    royal = Person(pid, "宗室甲", "M", -25, None, None, 1)
    game._register_person(royal)
    assert game.get_person_by_id(pid) is royal
    assert game.get_person_by_id.__func__ is FamilyMixin.get_person_by_id
    assert not hasattr(royal, "retired")
    return royal


CAPTIVE_EVENT = "{将}献俘阙下，帝御楼受之，赏赉有差。"
REVIEW_EVENT = "{将}大阅边兵于{省}，旌旗蔽野，虏不敢近塞。"


def stock_event(game, monkeypatch, template, official=None):
    """Select a stock entry by its legal weighted interval, then really record it."""
    index = next(i for i, evt in enumerate(game.event_list)
                 if evt["event"] == template)
    eligible = [(i, float(evt.get("weight", 1)))
                for i, evt in enumerate(game.event_list)
                if game._event_eligible(evt)]
    total = sum(weight for _, weight in eligible)
    before = sum(weight for i, weight in eligible if i < index)
    weight = next(weight for i, weight in eligible if i == index)
    draw = (before + weight / 2) / total
    assert 0 <= draw < 1
    draws, choices = [], []
    sampler, expected_rng = random.Random(23), random.Random(23)

    def fixed_draw():
        draws.append(draw)
        return draw

    def choice(values):
        choices.append(list(values))
        return sampler.choice(values)

    expected = template
    if "{省}" in template:
        expected = expected.replace("{省}", expected_rng.choice(PROVINCES))
    if official is not None:
        expected_rng.choice([official])
    expected = expected.replace("{将}", official.name if official else "边将")
    monkeypatch.setattr(events, "random", SimpleNamespace(random=fixed_draw))
    monkeypatch.setattr(flavor, "random", SimpleNamespace(choice=choice))
    assert game.event_id_chose.__func__ is EventsMixin.event_id_chose
    assert game.event_happen.__func__ is EventsMixin.event_happen
    assert game._event_eligible.__func__ is EventsMixin._event_eligible
    assert game.event_change.__func__ is EventsMixin.event_change
    original_events = deepcopy(game.event_list)
    original_dims, original_flags = dict(game.dims), dict(game.event_chain_flags)
    original_hp, original_fortune = game.emperor_hp, game.dynasty_hp
    game.event_happen()
    assert game.event_id == index and game.d_event_id == index
    assert draws == [draw]
    assert choices == ([list(PROVINCES)] if "{省}" in template else []) + (
        [[official]] if official is not None else [])
    assert sampler.getstate() == expected_rng.getstate()
    assert len(game.event_happened) == 1
    entry = game.event_happened[0]
    print(f"stock index={index} draw={draw:.12f} event={entry['event']!r}")
    assert entry == {
        "time": flavor.era_time(10, "贞观", 3), "year": 10,
        "emperor": "李帝", "emperor_id": game.emperor_id, "event": expected,
    }
    assert game.d_event == expected
    assert all(text not in expected for text in ("{", "宗室甲", "边将边将"))
    assert game.emperor_hp == original_hp + 1
    assert game.dynasty_hp == original_fortune + 2
    assert game.data_emperor_hp_change == 1 and game.data_dynasty_hp_change == 2
    assert game.dims == {**original_dims, "军备": original_dims["军备"] + 2}
    assert game.reign_peak_dynasty_hp == original_fortune + 2
    assert game.reign_trough_dynasty_hp == original_fortune
    assert game.current_emperor_nianhao_history == [{"nianhao": "贞观", "years": 1}]
    assert game.event_chain_flags == original_flags
    assert game.event_list == original_events  # No eligibility/weight/effect mutation.


@pytest.mark.parametrize("royal_id", [100, 901], ids=["same-id", "different-id"])
@pytest.mark.parametrize("template", [CAPTIVE_EVENT, REVIEW_EVENT])
def test_live_real_general_enters_stock_chronicle(game, monkeypatch, royal_id, template):
    official, _ = add_general(game)
    add_royal(game, royal_id)
    assert game.get_person_by_id(official.id) is (
        game.people[0] if royal_id == official.id else None)
    assert flavor.resolve_slots("{将}", game) == official.name
    stock_event(game, monkeypatch, template, official)


@pytest.mark.parametrize("template", [CAPTIVE_EVENT, REVIEW_EVENT])
def test_no_royal_is_required_for_real_general(game, monkeypatch, template):
    official, _ = add_general(game)
    assert not game.people
    assert flavor.resolve_slots("{将}", game) == official.name
    stock_event(game, monkeypatch, template, official)


@pytest.mark.parametrize("template", [CAPTIVE_EVENT, REVIEW_EVENT])
@pytest.mark.parametrize("condition", [
    "missing_posts", "empty_posts", "vacant", "dangling", "dead", "retired",
    "wrong_post", "wrong_station", "wrong_index", "illegal_station",
    "legacy_post_literal", "non_general_seat", "malformed_key", "empty_name",
    "unseated", "missing_lookup",
])
def test_no_active_real_seat_uses_natural_generic_in_stock(
        game, monkeypatch, template, condition):
    official, key = add_general(game)
    add_royal(game, official.id)
    if condition == "missing_posts":
        del game.military_posts
    elif condition == "empty_posts":
        game.military_posts = {}
    elif condition == "vacant":
        game.military_posts[key] = None
    elif condition == "dangling":
        game.military_posts[key] = 999
    elif condition == "dead":
        official.is_alive = False
    elif condition == "retired":
        official.retired = True
    elif condition == "wrong_post":
        official.post = POST_DUZHIHUISHI
    elif condition == "wrong_station":
        official.station = "宣府"
    elif condition == "wrong_index":
        game.military_posts = {(*key[:2], 1): official.id}
    elif condition == "illegal_station":
        official.station = "虚构边镇"
        game.military_posts = {(official.station, POST_ZONGBING, 0): official.id}
    elif condition == "legacy_post_literal":
        game.military_posts = {(official.station, "总兵", 0): official.id}
    elif condition == "non_general_seat":
        other = next(k for k in military_seat_keys() if k[1] == POST_DUZHIHUISHI)
        official.station, official.post = other[:2]
        game.military_posts = {other: official.id}
    elif condition == "malformed_key":
        game.military_posts = {"not-a-seat": official.id}
    elif condition == "empty_name":
        official.name = ""
    elif condition == "unseated":
        game.military_posts[key] = None  # The live official remains in the roster.
        game.military_posts = dict(reversed(list(game.military_posts.items())))
    elif condition == "missing_lookup":
        game.get_military_by_id = None
    assert flavor.resolve_slots("{将}", game) == "边将"
    stock_event(game, monkeypatch, template)


def test_candidate_order_and_exactly_one_real_choice_for_repeated_token(game, monkeypatch):
    first, first_key = add_general(game)
    second, second_key = add_general(game, 101, "总兵丁", "宣府")
    dead, dead_key = add_general(game, 102, "故将", "大同")
    dead.is_alive = False
    retired, retired_key = add_general(game, 103, "退将", "延绥")
    retired.retired = True
    stale, stale_key = add_general(game, 104, "错席", "甘肃")
    stale.station = "宁夏"
    # Deliberately differ from canonical military_seat_keys order. The valid
    # candidate population retains the original military_posts insertion order.
    game.military_posts = {second_key: second.id, dead_key: dead.id,
                           stale_key: stale.id, retired_key: retired.id,
                           first_key: first.id}
    sampler, expected_rng = random.Random(23), random.Random(23)
    expected = expected_rng.choice([second, first]).name
    calls = []

    def choice(values):
        calls.append(list(values))
        return sampler.choice(values)

    monkeypatch.setattr(flavor, "random", SimpleNamespace(choice=choice))
    assert flavor.resolve_slots("{将}/{将}", game) == f"{expected}/{expected}"
    assert calls == [[second, first]]
    assert sampler.getstate() == expected_rng.getstate()


def test_live_roster_without_any_seat_is_not_selected_and_does_not_draw(game, monkeypatch):
    add_general(game)
    game.military_posts = dict.fromkeys(military_seat_keys())
    previous = random.getstate()
    assert flavor.resolve_slots("{将}/{将}", game) == "边将/边将"
    assert random.getstate() == previous


def test_ineligible_seat_before_valid_one_does_not_force_generic(game, monkeypatch):
    first, key = add_general(game)
    first.station = "宣府"
    valid, valid_key = add_general(game, 101, "总兵丁", "宣府")
    assert game.military_posts[key] == first.id
    assert game.military_posts[valid_key] == valid.id
    add_royal(game, valid.id)
    assert flavor.resolve_slots("{将}", game) == valid.name
    stock_event(game, monkeypatch, CAPTIVE_EVENT, valid)
