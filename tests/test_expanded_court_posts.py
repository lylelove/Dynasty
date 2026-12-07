"""Contracts for newly modeled Ming court seats and their appointment lifecycle."""
import random

import pytest

from dynasty.mixins.career import CareerMixin
from dynasty.mixins.court import (
    ALL_POSTS,
    POST_DALISHAOQING,
    POST_GUANGLU_SHAOQING,
    POST_HONGLU_SHAOQING,
    POST_PINJI,
    POST_TAICHANG_SHAOQING,
    POST_TAIPU_SHAOQING,
    POST_TONGZHENG_LEFT_COUNCILLOR,
    POST_TONGZHENG_RIGHT,
    POST_TONGZHENG_RIGHT_COUNCILLOR,
    QINGYI_POOL,
    TEMPLE_DEPUTIES,
    TONGZHENG_DEPUTIES,
    CourtMixin,
    empty_post_history,
    post_display,
)
from dynasty.mixins.exam import ExamMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.naming import NamingMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.mixins.local_gov import LocalGovMixin
from dynasty.models import (
    SCHOLAR_STATUS_APPOINTED,
    SCHOLAR_STATUS_WAITING,
    Minister,
    Person,
    Scholar,
)
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


NEW_POSTS = tuple(TONGZHENG_DEPUTIES + TEMPLE_DEPUTIES)
EXPECTED_DISPLAY = {
    POST_TONGZHENG_RIGHT: "通政司右通政",
    POST_TONGZHENG_LEFT_COUNCILLOR: "通政司左参议",
    POST_TONGZHENG_RIGHT_COUNCILLOR: "通政司右参议",
    POST_DALISHAOQING: "大理寺少卿",
    POST_TAICHANG_SHAOQING: "太常寺少卿",
    POST_GUANGLU_SHAOQING: "光禄寺少卿",
    POST_HONGLU_SHAOQING: "鸿胪寺少卿",
    POST_TAIPU_SHAOQING: "太仆寺少卿",
}


class CourtFixture(
    ResourcesMixin, GameStateMixin, NamingMixin, CareerMixin, ExamMixin,
    CourtMixin, LocalGovMixin,
):
    def __init__(self):
        self.init_game_state()
        self.dynasty = "明"
        self.emperor, self.emperor_firstname, self.emperor_zunhao = "朱测试帝", "朱", ""
        self.emperor_id, self.emperor_ab = 1, 8
        self.year = 40
        self.exam_sessions = []

    def era_time_now(self):
        return f"测试{self.year}年"


class OldSaveFixture(
    PersistenceMixin, GameStateMixin, ResourcesMixin, NamingMixin, HaremMixin,
):
    def __init__(self):
        self.init_game_state()
        person = Person(1, "李承安", "M", 0, None, None, 0)
        self.people = [person]
        self.people_by_id = {person.id: person}


@pytest.fixture(autouse=True)
def fixed_rng():
    old = random.getstate()
    random.seed(803311)
    try:
        yield
    finally:
        random.setstate(old)


@pytest.mark.parametrize("post", NEW_POSTS)
def test_new_seats_are_unique_classified_and_have_display_grade(post):
    game = CourtFixture()
    assert ALL_POSTS.count(post) == 1
    assert post in QINGYI_POOL
    assert post in POST_PINJI
    assert POST_PINJI[post] in {
        "正四品", "正五品", "从四品", "从五品",
    }
    assert post_display(post) == EXPECTED_DISPLAY[post]
    assert game._min_career_before_post(post) >= 8


def test_new_offices_are_inaugurated_as_distinct_seats_with_open_history():
    game = CourtFixture()
    game.init_court()

    assert set(game.court_posts) >= set(ALL_POSTS)
    assert all(game.court_posts[p] is not None for p in ALL_POSTS)
    holders = [game.court_posts[p] for p in ALL_POSTS]
    assert len(holders) == len(set(holders))
    for post in NEW_POSTS:
        holder = game.get_post_holder(post)
        assert holder is not None and holder.post == post
        assert game.post_history[post][-1]["mid"] == holder.id
        assert game.post_history[post][-1]["end_year"] is None
        assert game._post_grade_num(holder) > 0


@pytest.mark.parametrize("post", NEW_POSTS)
def test_annual_vacancy_fill_recruits_qualified_holder_and_opens_term(post):
    game = CourtFixture()
    game.init_court()
    previous = game.get_post_holder(post)
    game.year += 1
    game._remove_from_post(previous, post, "致仕")

    game._court_fill_vacancies()

    successor = game.get_post_holder(post)
    assert successor is not None and successor.id != previous.id
    assert game.year - successor.entry_year >= game._min_career_before_post(post)
    assert successor.ability >= game._min_ability_for_post(post)
    assert game.post_history[post][-1]["mid"] == successor.id
    assert game.post_history[post][-1]["start_year"] == game.year
    assert game.post_history[post][-1]["end_year"] is None


@pytest.mark.parametrize("post", NEW_POSTS)
@pytest.mark.parametrize("qualification", ["qualified", "short-tenure", "low-ability"])
def test_real_annual_vacancy_path_uses_scholar_only_at_both_seat_thresholds(
    post, qualification,
):
    game = CourtFixture()
    game.init_court()
    previous = game.get_post_holder(post)
    game.year += 1
    game._remove_from_post(previous, post, "致仕")

    required_career = game._min_career_before_post(post)
    required_ability = game._min_ability_for_post(post)
    career = required_career - int(qualification == "short-tenure")
    ability = required_ability - int(qualification == "low-ability")
    exam_year = game.year - career
    scholar = Scholar(
        9000, f"候补{post}", exam_year - 22, exam_year, 2, 10, "浙江",
    )
    scholar.ability = ability
    scholar.death_age = 80
    scholar.junior_post = "吏部主事"
    scholar.junior_since_year = exam_year
    scholar.junior_terms = [{
        "post": "吏部主事", "province": "", "start_year": exam_year,
        "end_year": None, "exit": "", "ability": ability,
    }]
    game.scholars = [scholar]

    # Drive the actual annual vacancy loop (including its scholar appointment
    # route), not the appointment helper in isolation.
    game._court_fill_vacancies()

    holder = game.get_post_holder(post)
    assert holder is not None
    if qualification == "qualified":
        assert scholar.status == SCHOLAR_STATUS_APPOINTED
        assert scholar.id in holder.person_ids
        assert holder.entry_year == exam_year
        assert game.year - holder.entry_year == required_career
        assert holder.ability >= required_ability
    else:
        assert scholar.status == SCHOLAR_STATUS_WAITING
        assert scholar.id not in holder.person_ids
        assert holder.id != scholar.id


def test_scholar_appointment_obeys_new_seat_tenure_and_ability_gates():
    game = CourtFixture()
    game.year = 10
    scholar = Scholar(700, "候补进士", -25, 0, 2, 4, "浙江")
    scholar.ability = 2
    scholar.death_age = 80
    scholar.junior_post = "吏部主事"
    scholar.junior_since_year = 0
    game.scholars = [scholar]
    game.next_official_id = 701

    assert not game._appoint_scholar_to_court(POST_TONGZHENG_RIGHT)  # 资历不足
    game.year = 11
    assert not game._appoint_scholar_to_court(POST_TONGZHENG_RIGHT)  # 材具不足
    scholar.ability = 4
    assert game._appoint_scholar_to_court(POST_TONGZHENG_RIGHT)
    holder = game.get_post_holder(POST_TONGZHENG_RIGHT)
    assert holder is not None and holder.exam_year == 0
    assert holder.entry_year == 0
    assert scholar.status == SCHOLAR_STATUS_APPOINTED


def test_existing_qingyi_office_cannot_promote_a_newbie_to_senior_minister():
    game = CourtFixture()
    source = Minister(1, "寺卿甲", 0, 10, POST_DALISHAOQING)
    source.ability = 8
    game.ministers = [source]
    game.court_posts = {POST_DALISHAOQING: source.id}
    game.year = 24  # 尚书席要求至少十五年仕途。
    assert game._best_holder_of([POST_DALISHAOQING], for_post="吏部尚书") is None
    game.year = 25
    assert game._best_holder_of([POST_DALISHAOQING], for_post="吏部尚书") == (
        source, POST_DALISHAOQING,
    )


@pytest.mark.parametrize("post", NEW_POSTS)
def test_each_new_qingyi_seat_can_supply_a_tenured_minister(post):
    game = CourtFixture()
    source = Minister(1, f"任职{post}", 0, 10, post)
    source.ability = 8
    source.post_since_year = game.year - 3
    game.ministers = [source]
    game.court_posts = {post: source.id, "吏部尚书": None}

    best = game._best_holder_of([post], for_post="吏部尚书")
    assert best == (source, post)
    assert game._move_minister(source, post, "吏部尚书")
    assert game.court_posts[post] is None
    assert game.court_posts["吏部尚书"] == source.id
    assert source.post == "吏部尚书"
    assert game.post_history["吏部尚书"][-1]["mid"] == source.id


def test_duplicate_identity_in_legacy_seats_cannot_be_promoted_or_moved():
    game = CourtFixture()
    holder = Minister(1, "重名甲", 0, 0, POST_DALISHAOQING)
    holder.person_ids = {1, 99}
    game.ministers = [holder]
    game.court_posts = {POST_DALISHAOQING: 1, POST_TAICHANG_SHAOQING: 1,
                        "吏部尚书": None}
    before = dict(game.court_posts)

    assert game._best_holder_of([POST_DALISHAOQING], for_post="吏部尚书") is None
    assert not game._move_minister(holder, POST_DALISHAOQING, "吏部尚书")
    assert game.court_posts == before


@pytest.mark.parametrize(
    "exit_reason,dead,disgraced,available_local",
    [("致仕", False, False, False), ("卒", True, False, False),
     ("罢", False, True, True)],
)
def test_new_seat_retirement_death_and_dismissal_close_the_same_ledger(
    exit_reason, dead, disgraced, available_local,
):
    game = CourtFixture()
    post = POST_TONGZHENG_RIGHT
    holder = Minister(1, "通政甲", 0, 0, post)
    holder.ability = 5
    game.ministers = [holder]
    game.court_posts = {post: holder.id}
    game.post_history = empty_post_history()
    game.shoufu_history = game.post_history["首辅"]
    game._open_post_term(holder, post)
    game.year = 41

    game._remove_from_post(holder, post, exit_reason)

    assert game.court_posts[post] is None
    assert game.post_history[post][-1]["end_year"] == game.year
    assert game.post_history[post][-1]["exit"] == exit_reason
    assert holder.retired
    assert holder.is_alive is not dead
    assert holder.disgraced is disgraced
    assert holder.available_local is available_local


def test_old_save_fixup_adds_new_dynamic_seat_keys_without_changing_identity():
    old_save = OldSaveFixture()
    old_save.post_history = {"首辅": []}
    old_save.court_posts = {"首辅": None}
    payload = old_save.build_save_payload()
    game = OldSaveFixture()
    game.apply_save_payload(payload)
    person = game.people[0]

    assert all(post in game.court_posts and game.court_posts[post] is None
               for post in NEW_POSTS)
    assert all(post in game.post_history and game.post_history[post] == []
               for post in NEW_POSTS)
    assert game.people_by_id[person.id] is person
    assert game.shoufu_history is game.post_history["首辅"]
