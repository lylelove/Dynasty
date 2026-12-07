"""A11-F1: current-year eligibility before court/local scholar consumption.

Qt tests enter the real gamemin/court/exam chain, not an AST scheduler. Other
annual domains are explicit no-ops; fixed random.random avoids political exits.
No Git history, saved games, screenshots, modal loops or long simulation needed.
"""

from copy import deepcopy
import json
import os
import random

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog

from dynasty.app import DynastyApp
from dynasty.mixins.career import CareerMixin
from dynasty.mixins.court import ALL_POSTS, CourtMixin, POST_HANLIN
from dynasty.mixins.exam import ExamMixin
from dynasty.mixins.local_gov import LocalGovMixin, POST_ZHIFU
from dynasty.mixins.naming import NamingMixin
from dynasty.models import (
    Minister, Scholar, SCHOLAR_STATUS_AGED_OUT, SCHOLAR_STATUS_APPOINTED,
    SCHOLAR_STATUS_DEAD, SCHOLAR_STATUS_WAITING,
)
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


LOCAL_KEY = ("浙江", POST_ZHIFU, "杭州府")
ANNUAL_CASES = {
    "death_due": (50, 50, SCHOLAR_STATUS_DEAD, "卒"),
    "age_56": (56, 80, SCHOLAR_STATUS_AGED_OUT, "老于候选"),
    "age_55": (55, 80, SCHOLAR_STATUS_APPOINTED, "升迁"),
    "legal_guard": (50, 51, SCHOLAR_STATUS_APPOINTED, "升迁"),
}


class ExaminationGovernment(
    ResourcesMixin, GameStateMixin, NamingMixin, CareerMixin, ExamMixin,
    CourtMixin, LocalGovMixin,
):
    """Real mixins; only text calendar is a boundary substitute."""

    def __init__(self):
        self.init_game_state()
        self.emperor, self.emperor_firstname, self.emperor_zunhao = "朱测试帝", "朱", ""
        self.emperor_id, self.emperor_ab = 1, 9
        self.ongame = True
        self.init_exam()

    def era_time_now(self):
        return f"测试{self.year}年"


@pytest.fixture(autouse=True)
def restore_rng():
    state = random.getstate()
    random.seed(620111)
    try:
        yield
    finally:
        random.setstate(state)


@pytest.fixture
def qt_game(monkeypatch):
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"

    def no_loop(*args, **kwargs):
        pytest.fail("No modal/main loop permitted in scholar eligibility tests")

    monkeypatch.setattr(QDialog, "exec", no_loop)
    monkeypatch.setattr(QApplication, "exec", no_loop)
    game = DynastyApp()
    game.timer.stop()
    game.dynasty, game.emperor, game.yearNumber = "明", "朱测试帝", "测试"
    game.gamestart()
    game.timer.stop()
    try:
        yield game
    finally:
        for timer in game.findChildren(QTimer):
            timer.stop()
            assert not timer.isActive()
        game.close()
        game.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def add_scholar(game, age=50, death=80, tier=1, rank=1):
    """Year-1 admission at 22..42, alive/eligible in previous year.

    junior_terms opens in the real admission year, not in the test's current year.
    The cached age deliberately remains last year's value.
    """
    year = game.year
    scholar = Scholar(game.next_official_id, f"测试士{game.next_official_id}",
                      year - age, 1, tier, rank, "浙江")
    assert 22 <= scholar.exam_year - scholar.birth_year <= 42
    game.next_official_id += 1
    scholar.ability, scholar.death_age, scholar.age = 9, death, age - 1
    game.scholars.append(scholar)
    game.year = scholar.exam_year
    game.assign_graduation_post(scholar)
    game.year = year
    return scholar


def prepare_annual(game, monkeypatch, case, backup=False, route="court"):
    """Preserve actual scheduler, full court/exam and optionally full local year.

    No eligibility, career ledger, candidate selection, appointment, vacancy fill,
    pool maintenance or death guard is replaced. Wrappers only observe calls.
    """
    noops = (
        "event_happen", "gamemin_family_aging_death", "gamemin_emperor",
        "gamemin_dynasty", "gamemin_family_marriage_birth", "update_crown_prince",
        "gamemin_family_shihao_titles", "_clan_politics", "gamemin_party",
        "gamemin_military", "gamemin_eunuch", "gamemin_harem", "gamemin_finance",
        "gamemin_rebellion", "gamemin_foreign", "finish_fiscal_year",
        "gamemin_omen", "prune_unimportant_people", "dynasty_function_st",
        "gamemin_dimensions", "record_dynasty_hp_history", "update_ui",
    )
    for name in noops:
        monkeypatch.setattr(game, name, lambda *args, **kwargs: None)
    if route == "court":
        monkeypatch.setattr(game, "gamemin_local_gov", lambda: None)
    game.year, game.next_exam_year, game.emperor_ab = 17, 999, 9
    game.ministers, game.local_officials, game.scholars = [], [], []
    game.court_posts, game.local_posts = {}, {}
    game.court_last_emperor_id = game.emperor_id
    game.exam_last_emperor_id = game.emperor_id
    age, death, _, _ = ANNUAL_CASES[case]
    source = add_scholar(game, age=age, death=death,
                         tier=1 if route == "court" else 2,
                         rank=1 if route == "court" else 4)
    replacement = add_scholar(game, age=45, tier=2, rank=5) if backup else None
    for post in ALL_POSTS:
        if post == POST_HANLIN and route == "court":
            game.court_posts[post] = None
            continue
        minister = Minister(game.next_official_id, f"既任{game.next_official_id}",
                            -25, -3, post)
        game.next_official_id += 1
        minister.age, minister.death_age, minister.ability = 41, 90, 7
        game.ministers.append(minister)
        game.court_posts[post] = minister.id
    if route == "local":
        # Other seats are occupied inert IDs. Full local annual iteration safely
        # skips missing objects; the ONE vacant seat takes its real fill path.
        game.local_posts = dict.fromkeys(game._local_post_keys(), -1)
        game.local_posts[LOCAL_KEY] = None
    game.year = 16
    calls = []
    for name in ("gamemin_court", "_court_fill_vacancies", "gamemin_exam",
                 "_scholar_pool_maintenance", "gamemin_local_gov",
                 "_local_gov_fill_vacancies"):
        real = getattr(game, name)

        def observed(*args, _name=name, _real=real, **kwargs):
            calls.append(_name)
            return _real(*args, **kwargs)

        monkeypatch.setattr(game, name, observed)
    monkeypatch.setattr(random, "random", lambda: 0.999)
    return source, replacement, calls


def annual_result(game, source, calls, route="court"):
    official = (game.get_post_holder(POST_HANLIN) if route == "court" else
                game.get_official_by_id(game.local_posts[LOCAL_KEY]))
    row = {
        "route": route, "year": game.year, "calls": calls,
        "source_id": source.id, "actual_age": game.year - source.birth_year,
        "cached_age": source.age, "status": source.status,
        "alive": source.is_alive, "death_year": source.death_year,
        "source_death_age": source.death_age,
        "junior_exit": source.junior_terms[-1]["exit"],
        "junior_end": source.junior_terms[-1]["end_year"],
        "official_id": official.id, "official_death_age": official.death_age,
        "source_appointed": source.id in official.person_ids,
    }
    print(json.dumps(row, ensure_ascii=False))
    return row, official


@pytest.mark.parametrize("case", ANNUAL_CASES)
@pytest.mark.parametrize("backup", [False, True], ids=["recruit-fallback", "legal-backup"])
def test_real_qt_annual_court_cutoff(qt_game, monkeypatch, case, backup):
    source, replacement, calls = prepare_annual(qt_game, monkeypatch, case, backup)
    assert source in qt_game.get_waiting_scholars()  # Previous year is valid.
    qt_game.gamemin()
    row, official = annual_result(qt_game, source, calls)
    _, death, status, exit_reason = ANNUAL_CASES[case]
    assert row["status"] == status
    assert row["source_appointed"] == (status == SCHOLAR_STATUS_APPOINTED)
    assert row["junior_exit"] == exit_reason and row["junior_end"] == 17
    assert source.death_age == death  # Source never retroactively extended.
    assert calls[:4] == ["gamemin_court", "_court_fill_vacancies", "gamemin_exam",
                         "_scholar_pool_maintenance"]
    if status == SCHOLAR_STATUS_DEAD:
        assert not source.is_alive and source.death_year == 17
    if status != SCHOLAR_STATUS_APPOINTED:
        assert qt_game.resolve_official_anywhere(source.id) is source
        if replacement is not None:
            assert replacement.id in official.person_ids
            assert replacement.junior_terms[-1]["exit"] == "升迁"
        else:
            assert not any(s.id in official.person_ids for s in qt_game.scholars)
    if case == "legal_guard":
        assert 52 <= official.death_age <= 59  # Still keep legitimate guarantee.


@pytest.mark.parametrize("route", ["court", "local"])
@pytest.mark.parametrize("age,death,eligible", [
    (50, 50, False), (50, 49, False), (50, 51, True),
    (55, 80, True), (56, 80, False), (56, 56, False),
])
def test_direct_candidates_use_actual_age_without_mutating_pool(route, age, death, eligible):
    game = ExaminationGovernment()
    game.year = 17
    source = add_scholar(game, age=age, death=death,
                         tier=1 if route == "court" else 2,
                         rank=1 if route == "court" else 4)
    source.age = 20  # Stale legacy cache must not override birth year.
    before, rng = deepcopy(vars(source)), random.getstate()
    assert (source in game.get_waiting_scholars()) == eligible
    assert vars(source) == before and random.getstate() == rng
    appointed = (game._appoint_scholar_to_court(POST_HANLIN) if route == "court" else
                 game._appoint_scholar_to_local(POST_ZHIFU, "浙江", "杭州府"))
    # Local has its own age <= 50 cap; 55 is pool-eligible but not local-eligible.
    assert appointed == (eligible and (route == "court" or age <= 50))
    if not appointed:
        assert vars(source) == before
        game._scholar_pool_maintenance()
        expected = (SCHOLAR_STATUS_DEAD if age >= death else
                    SCHOLAR_STATUS_AGED_OUT if age > 55 else SCHOLAR_STATUS_WAITING)
        assert source.status == expected
        if expected != SCHOLAR_STATUS_WAITING:
            assert source.junior_terms[-1]["end_year"] == 17
            assert source.junior_terms[-1]["exit"] == (
                "卒" if expected == SCHOLAR_STATUS_DEAD else "老于候选")


@pytest.mark.parametrize("status,alive", [
    (SCHOLAR_STATUS_DEAD, False), (SCHOLAR_STATUS_DEAD, True),
    (SCHOLAR_STATUS_WAITING, False), (SCHOLAR_STATUS_AGED_OUT, True),
    (SCHOLAR_STATUS_APPOINTED, True),
])
def test_already_dead_or_out_of_pool_never_reenters(status, alive):
    game = ExaminationGovernment()
    game.year = 17
    source = add_scholar(game, age=45)
    source.status, source.is_alive = status, alive
    assert game.get_waiting_scholars() == []
    assert not game._appoint_scholar_to_court(POST_HANLIN)
    assert not game._appoint_scholar_to_local(POST_ZHIFU, "浙江", "杭州府")


@pytest.mark.parametrize("case", ["death_due", "legal_guard"])
def test_real_qt_normal_local_year_after_pool_maintenance(qt_game, monkeypatch, case):
    source, replacement, calls = prepare_annual(qt_game, monkeypatch, case,
                                                 backup=True, route="local")
    qt_game.gamemin()
    row, official = annual_result(qt_game, source, calls, "local")
    assert calls == ["gamemin_court", "_court_fill_vacancies", "gamemin_exam",
                     "_scholar_pool_maintenance", "gamemin_local_gov",
                     "_local_gov_fill_vacancies"]
    if case == "death_due":
        assert source.status == SCHOLAR_STATUS_DEAD and not source.is_alive
        assert source.junior_terms[-1]["exit"] == "卒"
        assert source.junior_terms[-1]["end_year"] == 17
        assert not row["source_appointed"] and replacement.id in official.person_ids
    else:
        assert row["source_appointed"] and source.status == SCHOLAR_STATUS_APPOINTED
        assert official.death_age >= official.age + 2


def test_real_qt_due_cohort_still_enters_after_court(qt_game, monkeypatch):
    _, _, calls = prepare_annual(qt_game, monkeypatch, "age_55")
    qt_game.scholars = []
    qt_game.next_exam_year = 17
    qt_game.gamemin()
    assert calls[:4] == ["gamemin_court", "_court_fill_vacancies", "gamemin_exam",
                         "_scholar_pool_maintenance"]
    assert len(qt_game.exam_sessions) == 1
    assert qt_game.exam_sessions[0]["year"] == 17
    assert qt_game.next_exam_year == 20
    assert qt_game.scholars
    official = qt_game.get_post_holder(POST_HANLIN)
    for source in qt_game.scholars:
        assert source.status == SCHOLAR_STATUS_WAITING
        assert source.exam_year == source.junior_terms[0]["start_year"] == 17
        assert source.junior_terms[-1]["end_year"] is None
        assert source.id not in official.person_ids


def test_aged_out_then_dead_closes_only_once():
    game = ExaminationGovernment()
    game.year = 17
    source = add_scholar(game, age=56, death=57)
    game._scholar_pool_maintenance()
    assert source.status == SCHOLAR_STATUS_AGED_OUT
    closed = deepcopy(source.junior_terms)
    game._scholar_pool_maintenance()
    assert source.junior_terms == closed
    game.year += 1
    game._scholar_pool_maintenance()
    assert source.status == SCHOLAR_STATUS_DEAD and not source.is_alive
    assert source.death_year == 18 and source.junior_terms == closed
