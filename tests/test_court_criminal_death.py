"""Criminal exits through real court consumers; no Qt or historical source needed.

Only the event sink and explicit RNG draws are substituted. Models, selection,
unseating, identity lookup, term accounting and both award methods stay real.
"""
from copy import deepcopy
import json
import random
from types import SimpleNamespace

import pytest

from dynasty.mixins import court
from dynasty.mixins.court import CourtMixin, POST_SHOUFU, empty_post_history
from dynasty.models import Minister


class CriminalExitCourt(CourtMixin):
    def __init__(self):
        self.year = 100
        self.emperor_id = 2
        self.court_last_emperor_id = 1
        self.emperor_ab = 5
        self.ministers = []
        self.court_posts = {}
        self.post_history = empty_post_history()
        self.shoufu_history = self.post_history[POST_SHOUFU]
        self.used_minister_shihao = set()
        self.events = []

    def _append_court_event(self, text):
        self.events.append(text)


@pytest.fixture(autouse=True)
def restore_rng():
    before = random.getstate()
    random.seed(20261201)
    try:
        yield
    finally:
        random.setstate(before)


def seated_minister():
    game = CriminalExitCourt()
    minister = Minister(11, "朝臣甲", 45, 65, POST_SHOUFU)
    minister.person_ids = {7, 11}  # Retain an old pre-transfer lookup ID.
    minister.ability = minister.integrity = 8
    minister.merit = 8
    minister.quanchen = True
    minister.age = 55
    minister.death_age = 90
    minister.post_since_year = 95
    game.ministers.append(minister)
    game.court_posts[POST_SHOUFU] = minister.id
    game._open_post_term(minister, POST_SHOUFU, start_year=95)
    return game, minister


def direct_draws(monkeypatch, *values):
    """Keep random.choice real; fail on accidental extra random() consumption."""
    pending = iter(values)
    used = []

    def draw():
        value = next(pending)
        assert 0 <= value < 1
        used.append(value)
        return value

    monkeypatch.setattr(court, "random", SimpleNamespace(
        random=draw, choice=random.choice,
    ))
    return used


def assert_exit(game, minister, reason, dead, disgraced):
    assert minister.is_alive is not dead
    assert minister.retired
    assert minister.disgraced is disgraced
    assert minister.death_year == (100 if dead else -1)
    assert game.court_posts[POST_SHOUFU] is None
    assert game.get_shoufu() is None
    assert game.get_minister_by_id(11) is minister
    assert game.resolve_official_anywhere(7) is minister
    assert game.ministers == [minister]
    assert game.post_history[POST_SHOUFU] is game.shoufu_history
    assert game.shoufu_history == [{
        "mid": 11, "name": minister.name, "ability": 8,
        "start_year": 95, "end_year": 100, "exit": reason,
    }]
    print(json.dumps({
        "reason": reason, "alive": minister.is_alive,
        "retired": minister.retired, "disgraced": minister.disgraced,
        "death_year": minister.death_year, "zengguan": minister.zengguan,
        "shihao": minister.shihao, "terms": game.shoufu_history,
    }, ensure_ascii=False))


@pytest.mark.parametrize("draw", [0.8001, 0.82, 0.9199])
def test_new_emperor_real_weighted_execution_precedes_age_exit(monkeypatch, draw):
    game, minister = seated_minister()
    # Exact weighted interval: total=100; prior weights=30+25+15+10=80;
    # execution weight=12. Use interior values, not an out-of-range forced result.
    assert 80 < draw * 100 < 92
    minister.death_age = minister.age  # Both consumers are eligible this year.
    used = direct_draws(monkeypatch, 0.0, draw)
    assert game._court_new_emperor_check.__func__ is CourtMixin._court_new_emperor_check
    game._court_new_emperor_check()
    # The annual ordering must not reclassify an executed minister as ordinary 卒.
    game._court_aging_and_exit()
    game._court_offstage_deaths()
    game._court_new_emperor_check()
    assert used == [0.0, draw]
    assert_exit(game, minister, "赐死", dead=True, disgraced=True)
    assert not minister.zengguan and not minister.shihao
    assert not game.used_minister_shihao
    assert minister.recall_ready_year == 0
    assert len(game.events) == 1 and "赐自尽" in game.events[0]


def test_ordinary_annual_exit_really_selects_and_consumes_execution(monkeypatch):
    game, minister = seated_minister()
    # Real midcareer weights at age 55, ability 8, quanchen=True, shoufu:
    # [22,16,14,11,26,16,7,6,5,7,4], total=134, 伏诛 interval=(130,134].
    assert 130 < 0.99 * 134 < 134
    used = direct_draws(monkeypatch, 0.0, 0.99)
    assert game._pick_midcareer_exit.__func__ is CourtMixin._pick_midcareer_exit
    game._court_aging_and_exit()
    game._court_aging_and_exit()
    game._court_offstage_deaths()
    assert used == [0.0, 0.99]
    assert_exit(game, minister, "伏诛", dead=True, disgraced=True)
    assert not minister.zengguan and not minister.shihao
    assert not game.used_minister_shihao
    assert len(game.events) == 1 and "伏诛" in game.events[0]


@pytest.mark.parametrize("reason", ["赐死", "伏诛"])
def test_criminal_flag_is_set_before_real_posthumous_award(monkeypatch, reason):
    game, minister = seated_minister()
    calls = []

    def observe_award(person):
        calls.append((person, person.disgraced))
        CourtMixin._grant_posthumous_office(game, person)

    monkeypatch.setattr(game, "_grant_posthumous_office", observe_award)
    game._remove_from_post(minister, POST_SHOUFU, reason)
    assert calls == [(minister, True)]
    assert_exit(game, minister, reason, dead=True, disgraced=True)
    assert not minister.zengguan and not minister.shihao


@pytest.mark.parametrize("draw,reason", [(0.5, "卒"), (0.01, "暴卒")])
def test_ordinary_death_keeps_real_posthumous_office_and_shihao(monkeypatch, draw, reason):
    game, minister = seated_minister()
    minister.death_age = minister.age
    used = direct_draws(monkeypatch, draw, 0.5)  # Death cause, then shihao tier.
    game._court_aging_and_exit()
    snapshot = deepcopy(game.shoufu_history)
    game._court_aging_and_exit()
    game._court_offstage_deaths()
    assert used == [draw, 0.5]
    assert_exit(game, minister, reason, dead=True, disgraced=False)
    assert minister.zengguan in ("太师", "太傅")
    assert minister.shihao in court.MINISTER_SHIHAO_COMMON
    assert game.used_minister_shihao == {minister.shihao}
    assert game.shoufu_history == snapshot


@pytest.mark.parametrize("reason", ["罢", "削职", "谪贬"])
def test_live_criminal_exit_keeps_disgrace_and_local_pool(reason):
    game, minister = seated_minister()
    game._remove_from_post(minister, POST_SHOUFU, reason)
    assert_exit(game, minister, reason, dead=False, disgraced=True)
    assert minister.available_local and minister.recall_ready_year == 0
    assert not minister.zengguan and not minister.shihao


def test_illness_exit_remains_alive_without_disgrace_and_can_recall(monkeypatch):
    game, minister = seated_minister()
    minister.hao = ""
    used = direct_draws(monkeypatch, 0.9)  # No new hao, retain original RNG branch.
    game._remove_from_post(minister, POST_SHOUFU, "病免")
    assert used == [0.9]
    assert_exit(game, minister, "病免", dead=False, disgraced=False)
    assert minister.recall_ready_year == 105
    assert not minister.available_local
    assert not minister.zengguan and not minister.shihao


@pytest.mark.parametrize("draw,reason,disgraced", [
    (0.1, "罢", True), (0.4, "削职", True), (0.7, "外放", False),
    (0.75, "谪贬", True),
])
def test_new_emperor_nonfatal_dispositions_still_use_original_weights(
        monkeypatch, draw, reason, disgraced):
    game, minister = seated_minister()
    used = direct_draws(monkeypatch, 0.0, draw)
    game._court_new_emperor_check()
    assert used == [0.0, draw]
    assert_exit(game, minister, reason, dead=False, disgraced=disgraced)
    assert minister.available_local
    assert not minister.zengguan and not minister.shihao


def test_new_emperor_no_disposition_keeps_seat_and_open_term(monkeypatch):
    game, minister = seated_minister()
    used = direct_draws(monkeypatch, 0.5)  # quanchen threshold is strictly < 0.5.
    game._court_new_emperor_check()
    assert used == [0.5]
    assert minister.is_alive and not minister.retired and not minister.disgraced
    assert game.get_shoufu() is minister
    assert game.shoufu_history[0]["end_year"] is None
    assert game.shoufu_history[0]["exit"] == ""


@pytest.mark.parametrize("reason", ["赐死", "伏诛"])
def test_execution_does_not_rewrite_existing_honors(reason):
    game, minister = seated_minister()
    minister.zengguan, minister.shihao = "少保", "文端"
    game._remove_from_post(minister, POST_SHOUFU, reason)
    assert_exit(game, minister, reason, dead=True, disgraced=True)
    assert (minister.zengguan, minister.shihao) == ("少保", "文端")
    assert not game.used_minister_shihao


def test_no_inference_or_historical_repair_for_already_dead_record():
    game, minister = seated_minister()
    # Synthetic old record: no migration is authorized by this fix.
    minister.is_alive, minister.retired, minister.death_year = False, True, 99
    minister.zengguan = "太傅"
    game.court_posts[POST_SHOUFU] = None
    game._close_post_term(minister, POST_SHOUFU, "赐死")
    before = deepcopy((vars(minister), game.shoufu_history))
    game._court_aging_and_exit()
    game._court_offstage_deaths()
    assert (vars(minister), game.shoufu_history) == before
    assert not minister.disgraced
