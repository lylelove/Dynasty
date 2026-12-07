"""A13-F2: real minister deaths exhaust pools without bypassing eligibility.

Only the court event sink is replaced. Minister construction, RNG, seating,
term closure, death handling and both posthumous awards use current source.
Pool/RNG substitutions are confined to explicit empty-pool/boundary tests.
Historical-source counterproof lives outside the repository, not in this suite.
"""
from copy import deepcopy
import random
from types import SimpleNamespace

import pytest

from dynasty.mixins import court
from dynasty.mixins.court import CourtMixin, POST_SHOUFU, empty_post_history
from dynasty.models import Minister


POST = "吏部尚书"


class ShihaoCourt(CourtMixin):
    def __init__(self):
        self.year = 100
        self.ministers = []
        self.court_posts = {post: None for post in court.ALL_POSTS}
        self.post_history = empty_post_history()
        self.shoufu_history = self.post_history[POST_SHOUFU]
        self.used_minister_shihao = set()
        self.next_official_id = 1
        self.events = []

    def _append_court_event(self, text):
        self.events.append(text)


@pytest.fixture(autouse=True)
def preserve_rng():
    state = random.getstate()
    random.seed(1312)
    try:
        yield
    finally:
        random.setstate(state)


def seat(game, ability=6, integrity=5):
    """Same constructor/input order as the audit's natural depletion case."""
    mid = game.next_official_id
    minister = Minister(mid, f"固定臣{mid}", game.year - 55, game.year - 30, POST)
    game.next_official_id += 1
    minister.age, minister.ability, minister.death_age = 55, ability, 100
    minister.post_since_year = game.year - 5
    minister.ambition, minister.integrity = 7, integrity
    minister.personality, minister.zi = [], ""
    game.ministers.append(minister)
    game.court_posts[POST] = minister.id
    game._open_post_term(minister, POST, start_year=minister.post_since_year)
    return minister


def assert_closed(game, minister, reason):
    assert not minister.is_alive and minister.retired
    assert minister.death_year == game.year
    assert game.court_posts[POST] is None
    assert game.get_minister_by_id(minister.id) is minister
    assert game.post_history[POST][-1] == {
        "mid": minister.id, "name": minister.name, "ability": minister.ability,
        "start_year": 95, "end_year": 100, "exit": reason,
    }


def die(game, ability=6, integrity=5, reason="卒"):
    minister = seat(game, ability, integrity)
    game._remove_from_post(minister, POST, reason)
    assert_closed(game, minister, reason)
    return minister


def deplete_non_top(game):
    """No injected used-state: 32 COMMON deaths, then remaining MODEST death."""
    awards = []
    non_top = set(court.MINISTER_SHIHAO_COMMON + court.MINISTER_SHIHAO_MODEST)
    for _ in range(len(non_top)):
        common_left = set(court.MINISTER_SHIHAO_COMMON) - game.used_minister_shihao
        ability, integrity = (6, 5) if common_left else (3, 2)
        minister = die(game, ability, integrity)
        assert minister.shihao not in awards
        assert minister.shihao in (
            court.MINISTER_SHIHAO_COMMON if common_left else court.MINISTER_SHIHAO_MODEST
        )
        awards.append(minister.shihao)
    assert len(awards) == 33
    assert game.used_minister_shihao == non_top
    assert not set(court.MINISTER_SHIHAO_TOP) & game.used_minister_shihao
    return awards


@pytest.mark.parametrize("ability,integrity", [
    (3, 2), (8, 3), (8, 6), (7, 7), (4, 7), (5, 4), (8, 7),
])
def test_34th_real_death_after_natural_depletion_respects_eligibility(ability, integrity):
    game = ShihaoCourt()
    awards = deplete_non_top(game)
    minister = die(game, ability, integrity)
    assert minister.id == 34
    if ability >= 8 and integrity >= 7:
        assert minister.shihao in court.MINISTER_SHIHAO_TOP
        assert minister.shihao not in awards
    elif integrity <= 3 or ability < 5:
        assert minister.shihao in court.MINISTER_SHIHAO_MODEST
        assert minister.shihao in awards
    else:
        assert minister.shihao in court.MINISTER_SHIHAO_COMMON + court.MINISTER_SHIHAO_MODEST
        assert minister.shihao in awards
    assert minister.disgraced is False


def test_exhausted_common_uses_still_unused_legal_modest_before_reuse():
    game = ShihaoCourt()
    for _ in range(len(set(court.MINISTER_SHIHAO_COMMON))):
        die(game)
    assert game.used_minister_shihao == set(court.MINISTER_SHIHAO_COMMON)
    minister = die(game)
    assert minister.shihao == "文勤"  # The sole unused non-TOP name.
    assert not set(court.MINISTER_SHIHAO_TOP) & game.used_minister_shihao


@pytest.mark.parametrize("ability,integrity", [(3, 2), (8, 3), (4, 7)])
def test_exhausted_modest_cannot_use_common_exclusive_name(ability, integrity):
    game = ShihaoCourt()
    for _ in range(len(set(court.MINISTER_SHIHAO_MODEST))):
        assert die(game, 3, 2).shihao in court.MINISTER_SHIHAO_MODEST
    used = set(game.used_minister_shihao)
    assert "文洁" in set(court.MINISTER_SHIHAO_COMMON) - used
    minister = die(game, ability, integrity)
    assert minister.shihao in court.MINISTER_SHIHAO_MODEST
    assert game.used_minister_shihao == used


@pytest.mark.parametrize("ability,integrity", [(3, 2), (6, 5), (8, 7)])
def test_all_legal_pools_used_reuses_legal_non_top(ability, integrity):
    game = ShihaoCourt()
    deplete_non_top(game)
    for _ in range(len(set(court.MINISTER_SHIHAO_TOP))):
        minister = die(game, 8, 7)
        assert minister.shihao in court.MINISTER_SHIHAO_TOP
    used = set(game.used_minister_shihao)
    assert used == set(court.MINISTER_SHIHAO_TOP + court.MINISTER_SHIHAO_COMMON
                       + court.MINISTER_SHIHAO_MODEST)
    minister = die(game, ability, integrity)
    allowed = (court.MINISTER_SHIHAO_MODEST if integrity <= 3 or ability < 5 else
               court.MINISTER_SHIHAO_COMMON + court.MINISTER_SHIHAO_MODEST)
    assert minister.shihao in allowed
    assert game.used_minister_shihao == used


@pytest.mark.parametrize("reason", ["卒", "暴卒", "赐死", "伏诛"])
def test_depleted_pools_keep_ordinary_and_criminal_death_business_separate(reason):
    game = ShihaoCourt()
    deplete_non_top(game)
    used = set(game.used_minister_shihao)
    minister = die(game, 8, 3, reason)
    if reason in court.EXIT_NO_SHIHAO:
        assert minister.disgraced
        assert not minister.shihao and not minister.zengguan
    else:
        assert not minister.disgraced
        assert minister.shihao in court.MINISTER_SHIHAO_MODEST
        assert minister.zengguan in ("少傅", "少保")
    assert game.used_minister_shihao == used


def test_real_annual_aging_entry_reuses_only_legal_pool():
    game = ShihaoCourt()
    deplete_non_top(game)
    minister = seat(game, 3, 2)
    minister.death_age = minister.age
    game._court_aging_and_exit()
    reason = game.post_history[POST][-1]["exit"]
    assert reason in ("卒", "暴卒")
    assert_closed(game, minister, reason)
    assert minister.shihao in court.MINISTER_SHIHAO_MODEST
    before = deepcopy((vars(minister), game.post_history, game.used_minister_shihao))
    game._court_aging_and_exit()
    game._court_offstage_deaths()
    assert (vars(minister), game.post_history, game.used_minister_shihao) == before


@pytest.mark.parametrize("seed", [0, 1312])
@pytest.mark.parametrize("ability,integrity", [
    (3, 2), (4, 7), (5, 4), (6, 5), (8, 3), (8, 6), (7, 7), (8, 7), (9, 9),
])
def test_unexhausted_main_pool_and_rng_state_are_unchanged(seed, ability, integrity):
    random.seed(seed)
    game = ShihaoCourt()
    minister = seat(game, ability, integrity)
    # A small selection oracle, not an embedded historical function/file read.
    before = random.getstate()
    if ability >= 8 and integrity >= 7 and random.random() < 0.4:
        pool = court.MINISTER_SHIHAO_TOP
    elif integrity > 3 and ability >= 5:
        pool = court.MINISTER_SHIHAO_COMMON
    else:
        pool = court.MINISTER_SHIHAO_MODEST
    expected = random.choice(pool)
    expected_state = random.getstate()
    random.setstate(before)
    game._grant_minister_shihao(minister)
    assert minister.shihao == expected
    assert random.getstate() == expected_state
    assert game.used_minister_shihao == {expected}


@pytest.mark.parametrize("draw,expected_pool", [
    (0.399999, "MINISTER_SHIHAO_TOP"), (0.4, "MINISTER_SHIHAO_COMMON"),
])
def test_exact_top_roll_boundary_keeps_original_draw_count(monkeypatch, draw, expected_pool):
    game = ShihaoCourt()
    minister = seat(game, 8, 7)
    calls = []

    def roll():
        calls.append("roll")
        return draw

    def choose(pool):
        calls.append(list(pool))
        return pool[0]

    monkeypatch.setattr(court, "random", SimpleNamespace(random=roll, choice=choose))
    game._grant_minister_shihao(minister)
    assert calls == ["roll", getattr(court, expected_pool)]


@pytest.mark.parametrize("empty_names,ability,integrity,expected_pool", [
    (["TOP"], 8, 7, "NON_TOP"),
    (["COMMON"], 6, 5, "MODEST"),
    (["MODEST"], 3, 2, None),
    (["TOP", "COMMON", "MODEST"], 8, 7, None),
])
def test_empty_pools_fall_back_only_within_eligibility(
        monkeypatch, empty_names, ability, integrity, expected_pool):
    game = ShihaoCourt()
    minister = seat(game, ability, integrity)
    for name in empty_names:
        monkeypatch.setattr(court, f"MINISTER_SHIHAO_{name}", [])
    # Force the TOP main branch when eligible; preserve a real choice of names.
    monkeypatch.setattr(court, "random", SimpleNamespace(random=lambda: 0.0,
                                                        choice=random.choice))
    game._remove_from_post(minister, POST, "卒")
    assert_closed(game, minister, "卒")
    if expected_pool:
        allowed = (court.MINISTER_SHIHAO_COMMON + court.MINISTER_SHIHAO_MODEST
                   if expected_pool == "NON_TOP" else
                   getattr(court, f"MINISTER_SHIHAO_{expected_pool}"))
        assert minister.shihao in allowed
        assert game.used_minister_shihao == {minister.shihao}
    else:
        assert minister.shihao == ""
        assert not game.used_minister_shihao


def test_existing_ineligible_old_honor_is_not_rewritten():
    game = ShihaoCourt()
    minister = die(game, 3, 2)
    minister.shihao = "文成"  # An already-recorded old honor, not a new award.
    before = deepcopy((vars(minister), game.post_history, game.used_minister_shihao))
    rng = random.getstate()
    game._grant_minister_shihao(minister)
    game._court_aging_and_exit()
    game._court_offstage_deaths()
    assert (vars(minister), game.post_history, game.used_minister_shihao) == before
    assert random.getstate() == rng
