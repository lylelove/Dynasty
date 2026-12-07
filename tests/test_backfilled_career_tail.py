"""A12-02/A11-F4: generated careers cover the half-open pre-office interval.

Uses only current source, not Git/history. Recruitment, models, ledgers and
transfers are real; fixed-name cases isolate the audited RNG stream. Separate
real-name cases keep naming/RNG real too. Event text sinks are the only shared
substitutes; directed RNG in the unit/awaiting tests is explicitly local.
"""

from copy import deepcopy
import random
from types import SimpleNamespace

import pytest

from dynasty.mixins.career import CareerMixin, JUNIOR_FULL
from dynasty.mixins.court import CourtMixin, SIX_MINISTRIES
from dynasty.mixins.exam import ExamMixin
from dynasty.mixins.local_gov import LocalGovMixin, POST_ZHIFU
from dynasty.mixins.naming import NamingMixin
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class CareerGovernment(
    ResourcesMixin, GameStateMixin, NamingMixin, CareerMixin, ExamMixin,
    CourtMixin, LocalGovMixin,
):
    def __init__(self, year=60):
        self.init_game_state()
        self.year = year
        self.emperor_firstname = "朱"
        self.events = []

    def _append_court_event(self, text):
        self.events.append(text)

    def _append_local_event(self, text):
        self.events.append(text)


class FixedNameGovernment(CareerGovernment):
    def generate_minister_name(self):
        return "海瑞"


@pytest.fixture(autouse=True)
def restore_rng():
    state = random.getstate()
    try:
        yield
    finally:
        random.setstate(state)


def assert_continuous(terms, entry_year, upto_year, *, open_last=False):
    assert terms
    assert terms[0]["start_year"] == entry_year
    for previous, following in zip(terms, terms[1:]):
        assert previous["end_year"] == following["start_year"]
    for term in terms:
        if term["end_year"] is not None:
            assert term["start_year"] < term["end_year"]
    assert terms[-1]["end_year"] == (None if open_last else upto_year)


def recruit(route, *, real_name=False, prior_tenure=0, seed=None):
    random.seed((8 if route == "court" else 2) if seed is None else seed)
    game = (CareerGovernment if real_name else FixedNameGovernment)(
        60 if route == "court" else 70
    )
    if route == "court":
        official = game.recruit_minister(SIX_MINISTRIES[0], prior_tenure=prior_tenure)
    else:
        official = game.recruit_official(
            POST_ZHIFU, "浙江", "杭州府", prior_tenure=prior_tenure
        )
    return game, official


@pytest.mark.parametrize("track", ["bu", "local", "kedao", "hanlin"])
@pytest.mark.parametrize("length", [0, 1, 2, 3, 4, 7, 12, 20, 39])
def test_generated_interval_boundaries(track, length):
    random.seed(20261201)
    game = CareerGovernment()
    official = SimpleNamespace(ability=7)
    game.backfill_junior_career(
        official, 20, 20 + length, track=track, mid_bases=("侍郎",)
    )
    if length == 0:
        assert official.junior_terms == []
    else:
        assert_continuous(official.junior_terms, 20, 20 + length)
        assert all(term["ability"] == 7 and term["exit"] == "升迁"
                   for term in official.junior_terms)


@pytest.mark.parametrize("upto_year", [None, 19, 20])
def test_nonpositive_or_missing_end_does_not_create_terms(upto_year):
    official = SimpleNamespace(ability=7)
    before = random.getstate()
    CareerMixin().backfill_junior_career(official, 20, upto_year)
    assert official.junior_terms == []
    assert random.getstate() == before


@pytest.mark.parametrize("track", ["bu", "local", "kedao", "hanlin"])
@pytest.mark.parametrize("mid_bases", [None, (), ("侍郎",)])
def test_single_year_without_preceding_term_has_a_real_initial_post(track, mid_bases):
    random.seed(12)
    game = CareerGovernment()
    official = SimpleNamespace(ability=7)
    game.backfill_junior_career(official, 20, 21, track=track, mid_bases=mid_bases)
    assert_continuous(official.junior_terms, 20, 21)
    assert len(official.junior_terms) == 1
    term = official.junior_terms[0]
    base = {"bu": "主事", "local": "知县", "kedao": "中书舍人", "hanlin": "编修"}[track]
    assert term["post"].endswith(JUNIOR_FULL.get(base, base))
    assert bool(term["province"]) == (track == "local")


@pytest.mark.parametrize("mid_bases", [None, ("侍郎",)])
def test_one_year_tail_extends_last_real_post_without_another_roll(monkeypatch, mid_bases):
    game = CareerGovernment()
    official = SimpleNamespace(ability=7)
    choices = []

    def choose_first(values):
        choices.append(tuple(values))
        return values[0]

    monkeypatch.setattr(random, "random", lambda: 0.0)  # Two three-year terms.
    monkeypatch.setattr(random, "choice", choose_first)
    game.backfill_junior_career(official, 20, 27, track="bu", mid_bases=mid_bases)
    assert [(r["post"], r["start_year"], r["end_year"])
            for r in official.junior_terms] == [
                ("吏部主事", 20, 23), ("吏部员外郎", 23, 27)
            ]
    assert choices == [tuple(("吏部", "户部", "礼部", "兵部", "刑部", "工部")),
                       ("员外郎",),
                       tuple(("吏部", "户部", "礼部", "兵部", "刑部", "工部")),
                       ("郎中",)]


@pytest.mark.parametrize("route", ["court", "local"])
def test_audited_real_recruitment_and_transfer_resolve_complete_career_by_old_id(route):
    # A12 court seed 8 used a fixed supplier; A11 local seed 2 used real naming.
    game, source = recruit(route, real_name=(route == "local"))
    expected = ([("中书舍人", 45, 48), ("工部主事", 48, 54), ("兵部员外郎", 54, 60)]
                if route == "court" else
                [("刑部主事", 58, 64), ("吏部员外郎", 64, 70)])
    assert [(r["post"], r["start_year"], r["end_year"])
            for r in source.junior_terms] == expected
    initial = deepcopy(source.junior_terms)
    assert_continuous(initial, source.entry_year, source.post_since_year)
    assert_continuous(game.get_minister_career(source.id), source.entry_year,
                      game.year, open_last=True)
    old_id = source.id
    game.year += 2 if route == "court" else 3  # Local seed 2 reaches 15-year seniority in 73.
    source.ability = max(6, source.ability)  # Explicit transfer eligibility fixture.
    if route == "court":
        game._remove_from_post(source, source.post, "外放")
        assert game._fill_vacancy_with_minister(POST_ZHIFU, "浙江", "杭州府")
        target = game.get_post_official("浙江", POST_ZHIFU, "杭州府")
    else:
        assert game._promote_local_to_court(SIX_MINISTRIES[0])
        target = game.get_post_holder(SIX_MINISTRIES[0])
    assert target is not None and target.id != old_id
    assert game.resolve_official_anywhere(old_id) is target
    assert target.person_ids == {old_id, target.id}
    assert target.junior_terms == source.junior_terms == initial
    career = game.get_minister_career(old_id)
    assert_continuous(career, source.entry_year, game.year, open_last=True)
    assert career[-2]["end_year"] == career[-1]["start_year"] == game.year


@pytest.mark.parametrize("route", ["court", "local"])
@pytest.mark.parametrize("prior_tenure", [0, 4])
def test_real_naming_rng_and_existing_current_office_opening(route, prior_tenure):
    game, official = recruit(route, real_name=True, prior_tenure=prior_tenure)
    assert official.name in game.used_person_names
    assert official.post_since_year == game.year - prior_tenure
    assert_continuous(official.junior_terms, official.entry_year, official.post_since_year)
    assert_continuous(game.get_minister_career(official.id), official.entry_year,
                      game.year, open_last=True)
    assert game.get_minister_career(official.id)[-1]["start_year"] == official.post_since_year


def test_real_awaiting_interval_is_not_backfilled_or_closed_twice(monkeypatch):
    game, official = recruit("local")
    original = deepcopy(official.junior_terms)
    official.ability = 8
    official.merit = 2
    game.year = 76
    # Force the term-review gate, not the promotion/converter/history methods.
    with monkeypatch.context() as directed:
        directed.setattr(random, "random", lambda: 0.0)
        game._local_gov_term_reassign()
    assert official.awaiting_court and official.awaiting_since_year == 76
    assert game.local_posts[("浙江", POST_ZHIFU, "杭州府")] is None
    game.year = 78
    assert game._promote_local_to_court(SIX_MINISTRIES[0])
    career = game.get_minister_career(official.id)
    assert [(r["end_year"], s["start_year"])
            for r, s in zip(career, career[1:])
            if r["end_year"] != s["start_year"]] == [(76, 78)]
    assert career[-2]["exit"] == "升迁"
    assert career[-1]["start_year"] == 78
    assert game.resolve_official_anywhere(official.id).junior_terms == original


def test_real_illness_recall_keeps_the_legitimate_five_year_gap():
    game, official = recruit("court")
    original = deepcopy(official.junior_terms)
    game.year = 62
    game._remove_from_post(official, official.post, "病免")
    assert official.recall_ready_year == 67
    game.year = 66
    assert not game._court_recall_mourner(SIX_MINISTRIES[0])
    game.year = 67
    assert game._court_recall_mourner(SIX_MINISTRIES[0])
    career = game.get_minister_career(official.id)
    assert [(r["end_year"], s["start_year"])
            for r, s in zip(career, career[1:])
            if r["end_year"] != s["start_year"]] == [(62, 67)]
    assert career[-2]["exit"] == "病免"
    assert official.junior_terms == original


def test_transfer_does_not_invent_a_missing_year_in_unattributed_legacy_terms():
    game, official = recruit("local")
    # Deliberately incomplete legacy fixture, NOT a generated-career reproducer.
    official.junior_terms[-1]["end_year"] -= 1
    legacy = deepcopy(official.junior_terms)
    old_id = official.id
    game.year += 3
    official.ability = max(6, official.ability)
    assert game._promote_local_to_court(SIX_MINISTRIES[0])
    assert game.resolve_official_anywhere(old_id).junior_terms == legacy
    career = game.get_minister_career(old_id)
    assert any(previous["end_year"] < following["start_year"]
               for previous, following in zip(career, career[1:]))
