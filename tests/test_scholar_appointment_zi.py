"""A11-F2: keep the examination zi through first court/local appointments.

Pure production mixins, no Qt/event loop, saves, screenshots or court/local
cross-conversion tests. Historical differential checks live in an external
evidence probe, so this suite requires neither Git nor repository history.
"""

import random

import pytest

from dynasty.mixins.career import CareerMixin
from dynasty.mixins.court import ALL_POSTS, CourtMixin, POST_HANLIN
from dynasty.mixins import exam as exam_module
from dynasty.mixins.exam import ExamMixin
from dynasty.mixins.local_gov import LocalGovMixin, POST_ZHIFU
from dynasty.mixins.naming import NamingMixin
from dynasty.models import SCHOLAR_STATUS_APPOINTED, SCHOLAR_STATUS_WAITING
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


LOCAL_KEY = ("浙江", POST_ZHIFU, "杭州府")
MISSING = object()


class ExaminationGovernment(
    ResourcesMixin, GameStateMixin, NamingMixin, CareerMixin, ExamMixin,
    CourtMixin, LocalGovMixin,
):
    def __init__(self):
        self.init_game_state()
        self.emperor = "朱测试帝"
        self.emperor_firstname = "朱"
        self.emperor_zunhao = ""
        self.emperor_id = 1
        self.emperor_ab = 9  # No unrelated examination scandal.
        self.ongame = True
        self.init_exam()

    def era_time_now(self):
        # Text-only calendar boundary, not an examination/appointment substitute.
        return f"测试{self.year}年"


@pytest.fixture(autouse=True)
def restore_rng():
    state = random.getstate()
    try:
        yield
    finally:
        random.setstate(state)


def cohort_ready_for(route):
    random.seed(1101)
    game = ExaminationGovernment()
    game.year = 1
    game.gamemin_exam()
    assert len(game.exam_sessions) == 1
    session = game.exam_sessions[0]
    assert session["year"] == 1
    assert set(session["scholar_ids"]) == {s.id for s in game.scholars}
    assert all(isinstance(s.zi, str) and s.zi.strip() for s in game.scholars)
    assert all(s.junior_terms[0]["start_year"] == 1 for s in game.scholars)
    game.next_exam_year = 999  # One real cohort, no unrelated later examinations.
    for year in range(2, (11 if route == "court" else 13) + 1):
        game.year = year
        game.gamemin_exam()
    assert all(s.status == SCHOLAR_STATUS_WAITING for s in game.scholars)
    assert any(len(s.junior_terms) > 1 for s in game.scholars)
    # Occupied, inert other seats isolate ONE ordinary first-appointment vacancy.
    # The real vacancy functions never inspect the IDs of occupied other seats.
    if route == "court":
        game.court_posts = dict.fromkeys(ALL_POSTS, -1)
        game.court_posts[POST_HANLIN] = None
    else:
        game.local_posts = dict.fromkeys(game._local_post_keys(), -1)
        game.local_posts[LOCAL_KEY] = None
    return game


def fill_one_vacancy(game, route):
    next_id = game.next_official_id
    if route == "court":
        game._court_fill_vacancies()
        official = game.get_post_holder(POST_HANLIN)
        term = game.post_history[POST_HANLIN][-1]
    else:
        game._local_gov_fill_vacancies()
        official = game.get_official_by_id(game.local_posts[LOCAL_KEY])
        term = game.local_post_history[LOCAL_KEY][-1]
    assert official is not None
    assert official.id == next_id
    assert game.next_official_id == next_id + 1
    assert len(game.ministers) + len(game.local_officials) == 1
    sources = [s for s in game.scholars if s.status == SCHOLAR_STATUS_APPOINTED]
    assert len(sources) == 1
    scholar = sources[0]
    assert official.person_ids == scholar.person_ids | {official.id}
    assert game.resolve_official_anywhere(scholar.id) is official
    assert game.resolve_official_anywhere(official.id) is official
    assert official.name == scholar.name
    assert official.exam_year == official.entry_year == scholar.exam_year == 1
    assert official.exam_origin == game.scholar_exam_origin(scholar)
    assert official.origin == scholar.origin
    assert official.birth_year == scholar.birth_year
    assert official.age == game.year - scholar.birth_year
    assert official.ability == scholar.ability
    assert official.death_age == scholar.death_age
    assert official.post_since_year == game.year
    assert official.junior_terms == scholar.junior_terms
    assert official.junior_terms is not scholar.junior_terms
    assert all(a is not b for a, b in zip(official.junior_terms, scholar.junior_terms))
    assert all(r["end_year"] is not None for r in official.junior_terms)
    assert official.junior_terms[-1]["end_year"] == game.year
    assert official.junior_terms[-1]["exit"] == "升迁"
    assert term["mid"] == official.id and term["name"] == scholar.name
    assert term["start_year"] == game.year
    assert term["end_year"] is None and term["exit"] == ""
    return scholar, official


@pytest.mark.parametrize("route", ["court", "local"])
def test_real_exam_and_normal_first_appointment_keep_zi(route):
    game = cohort_ready_for(route)
    initial_zi = {s.id: s.zi for s in game.scholars}

    scholar, official = fill_one_vacancy(game, route)
    assert scholar.zi == official.zi == initial_zi[scholar.id]


@pytest.mark.parametrize("route", ["court", "local"])
@pytest.mark.parametrize("legacy_zi", [MISSING, "", None, " \t", 0, 17],
                         ids=["missing", "empty", "none", "blank", "zero", "nonstring"])
def test_legacy_without_valid_zi_keeps_existing_constructor_default(
    route, legacy_zi, monkeypatch,
):
    game = cohort_ready_for(route)
    for scholar in game.scholars:
        if legacy_zi is MISSING:
            del scholar.zi
        else:
            scholar.zi = legacy_zi
    constructor_name = "Minister" if route == "court" else "LocalOfficial"
    real_constructor = getattr(exam_module, constructor_name)
    defaults = []

    def record_constructor_default(*args, **kwargs):
        # Observe the one real constructor call; do not supply a zi or fake RNG.
        official = real_constructor(*args, **kwargs)
        defaults.append(official.zi)
        return official

    monkeypatch.setattr(exam_module, constructor_name, record_constructor_default)

    scholar, official = fill_one_vacancy(game, route)
    assert defaults == [official.zi]
    assert isinstance(official.zi, str) and official.zi.strip()
    assert getattr(scholar, "zi", MISSING) == legacy_zi
