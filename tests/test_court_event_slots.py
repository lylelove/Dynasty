"""Real court/family lookups and stock event dispatch; no GUI or save files.

Only the unrelated honorific-offer boundary is inert. Weighted event draws are
fixed inside legal intervals; court candidate sampling delegates to Random.
"""
import random
from types import SimpleNamespace

import pytest

from dynasty import flavor
from dynasty.mixins import events
from dynasty.mixins.court import CourtMixin
from dynasty.mixins.dimensions import DimensionsMixin
from dynasty.mixins.emperor import EmperorMixin
from dynasty.mixins.events import EventsMixin
from dynasty.mixins.family import FamilyMixin
from dynasty.models import Minister, Person
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class CourtEventGame(GameStateMixin, ResourcesMixin, CourtMixin, FamilyMixin,
                    EventsMixin, EmperorMixin, DimensionsMixin):
    def try_offer_zunhao(self):
        # Honorific offers are not part of court slot resolution.
        return ""


@pytest.fixture
def game():
    previous = random.getstate()
    random.seed(20261201)
    g = CourtEventGame()
    g.init_game_state()
    g.year, g.jinian = 10, 3
    g.yearNumber, g.emperor = "贞观", "李帝"
    g.emperor_hp, g.dynasty_hp = 60, 60
    g.event_happened = []  # Discard the UI's initial blank display row.
    g.reset_reign_fortune_tracking()
    g.start_new_emperor_nianhao_history()
    try:
        yield g
    finally:
        random.setstate(previous)


def add_minister(game, mid=1, name="朝臣乙", post="吏部尚书"):
    minister = Minister(mid, name, -40, -10, post)
    game.ministers.append(minister)
    game.court_posts[post] = mid
    assert game.get_minister_by_id(mid) is minister
    assert game.get_minister_by_id.__func__ is CourtMixin.get_minister_by_id
    return minister


def add_royal(game, pid):
    royal = Person(pid, "宗室甲", "M", -25, None, None, 1)
    game._register_person(royal)
    assert game.get_person_by_id(pid) is royal
    assert not hasattr(royal, "retired")
    assert game.get_person_by_id.__func__ is FamilyMixin.get_person_by_id
    return royal


def stock_event(game, monkeypatch, template, expected):
    """Use the original eligibility/weighted sampler, resolver and recorder."""
    index = next(i for i, evt in enumerate(game.event_list)
                 if evt["event"] == template)
    eligible = [(i, float(evt.get("weight", 1)))
                for i, evt in enumerate(game.event_list)
                if game._event_eligible(evt)]
    assert any(i == index for i, _ in eligible)
    total = sum(weight for _, weight in eligible)
    before = sum(weight for i, weight in eligible if i < index)
    weight = next(weight for i, weight in eligible if i == index)
    draw = (before + weight / 2) / total
    assert 0 <= draw < 1
    draws = []

    def fixed_draw():
        draws.append(draw)
        return draw

    monkeypatch.setattr(events, "random", SimpleNamespace(random=fixed_draw))
    assert game.event_id_chose.__func__ is EventsMixin.event_id_chose
    assert game.event_happen.__func__ is EventsMixin.event_happen
    fortune = game.dynasty_hp
    game.event_happen()
    assert game.event_id == index
    assert draws == [draw]
    assert len(game.event_happened) == 1
    entry = game.event_happened[0]
    print(f"stock index={index} draw={draw:.12f} event={entry['event']!r}")
    assert entry["event"] == expected
    assert game.d_event == expected
    assert "{" not in entry["event"]
    assert "宗室甲" not in entry["event"]
    assert entry["year"] == 10 and entry["emperor_id"] == game.emperor_id
    assert entry["time"] == flavor.era_time(10, "贞观", 3)
    assert game.current_emperor_nianhao_history == [{"nianhao": "贞观", "years": 1}]
    assert game.dynasty_hp == fortune + game.event_list[index]["dynasty_hp_change"]
    assert game.reign_peak_dynasty_hp == max(fortune, game.dynasty_hp)
    assert game.reign_trough_dynasty_hp == min(fortune, game.dynasty_hp)
    assert "subject" not in entry  # No new identity/subject binding policy.


SHANGSHU_EVENT = "{尚书}考满，诏加太子少保，恩礼有加。"
MINGCHEN_EVENT = "御史{名臣}上疏直谏，忤旨，下诏狱，士林讼其冤。"
COMBINED_EVENT = "御史台纠弹权贵，{名臣}严劾{尚书}，数名勋戚罢官归第。"


@pytest.mark.parametrize("royal_id", [1, 91], ids=["overlap", "different"])
@pytest.mark.parametrize("template", [SHANGSHU_EVENT, MINGCHEN_EVENT, COMBINED_EVENT])
def test_real_minister_not_royal_or_generic_enters_stock_chronicle(
        game, monkeypatch, royal_id, template):
    minister = add_minister(game)
    add_royal(game, royal_id)
    assert game.get_person_by_id(minister.id) is (game.people[0] if royal_id == 1 else None)
    actual = flavor.resolve_slots("{尚书}|{名臣}", game)
    print(f"royal_id={royal_id} direct={actual!r}")
    expected = template.replace("{尚书}", minister.name).replace("{名臣}", minister.name)
    # Run the real recorder before asserting the direct output, retaining both
    # failure observations when this regression is executed against the old code.
    stock_event(game, monkeypatch, template, expected)
    assert actual == "朝臣乙|朝臣乙"


@pytest.mark.parametrize("token,fallback,template", [
    ("{尚书}", "大臣", SHANGSHU_EVENT),
    ("{名臣}", "台臣", MINGCHEN_EVENT),
])
@pytest.mark.parametrize("condition", [
    "missing_posts", "empty_posts", "vacant", "dangling", "dead", "retired",
    "wrong_post", "illegal_post", "empty_name", "unseated",
])
def test_ineligible_seats_fall_back_without_tokens_or_claimed_subjects(
        game, monkeypatch, token, fallback, template, condition):
    minister = add_minister(game)
    add_royal(game, minister.id)
    if condition == "missing_posts":
        del game.court_posts
    elif condition == "empty_posts":
        game.court_posts = {}
    elif condition == "vacant":
        game.court_posts[minister.post] = None
    elif condition == "dangling":
        game.court_posts[minister.post] = 999
    elif condition == "dead":
        minister.is_alive = False
    elif condition == "retired":
        minister.retired = True
    elif condition == "wrong_post":
        minister.post = "左都御史"
    elif condition == "illegal_post":
        minister.post = "虚构尚书"
        game.court_posts = {minister.post: minister.id}
    elif condition == "empty_name":
        minister.name = ""
    elif condition == "unseated":
        game.court_posts = {"左都御史": None}
    actual = flavor.resolve_slots(token, game)
    print(f"condition={condition} token={token} direct={actual!r}")
    stock_event(game, monkeypatch, template, template.replace(token, fallback))
    assert actual == fallback


def test_shangshu_keeps_first_seat_and_mingchen_samples_full_population(game, monkeypatch):
    # 名臣 is deliberately not restricted to an actual censor or high ability.
    censor = add_minister(game, 2, "台臣丙", "左都御史")
    censor.ability = 1
    dead = add_minister(game, 3, "故臣", "户部尚书")
    dead.is_alive = False
    first = add_minister(game, 4, "尚书丁", "吏部尚书")
    add_minister(game, 5, "尚书戊", "礼部尚书")
    retired = add_minister(game, 6, "退臣", "兵部尚书")
    retired.retired = True
    game.court_posts["工部尚书"] = None
    game.court_posts["刑部尚书"] = 999
    # A stale, otherwise live holder precedes the valid first 尚书.
    stale = add_minister(game, 7, "错席", "吏部侍郎")
    game.court_posts = {"工部侍郎": stale.id, **game.court_posts}
    del game.court_posts["吏部侍郎"]
    population = list(game.court_posts.values())
    sampler = random.Random(23)
    expected_rng = random.Random(23)
    sampled = expected_rng.sample(population, len(population))
    eligible = {censor.id: censor.name, first.id: first.name, 5: "尚书戊"}
    expected = next(eligible[mid] for mid in sampled if mid in eligible)
    calls = []

    def sample(values, count):
        calls.append((list(values), count))
        return sampler.sample(values, count)

    monkeypatch.setattr(flavor, "random", SimpleNamespace(sample=sample))
    assert flavor.resolve_slots("{尚书}", game) == first.name
    assert calls == []
    assert flavor.resolve_slots("{名臣}/{名臣}", game) == f"{expected}/{expected}"
    assert calls == [(population, len(population))]
    assert sampler.getstate() == expected_rng.getstate()


def test_mingchen_can_select_live_non_shangshu_and_shangshu_cannot(game):
    censor = add_minister(game, 2, "台臣丙", "左都御史")
    censor.ability = 1
    add_royal(game, 2)
    assert flavor.resolve_slots("{尚书}|{名臣}", game) == "大臣|台臣丙"


def test_unknown_tokens_still_use_original_global_policy(game):
    assert flavor.resolve_slots("{未知}", game) == "{未知}"
