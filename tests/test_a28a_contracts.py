"""A28a contracts: bounded real calls; never import/execute the legacy CLI.

Only named assertion functions are compiled from test_run.py. Qt scenarios use
real offscreen startup/annual/domain methods; the founding/end modal displays
are explicitly replaced, not the state transitions. No saves or screenshots.
"""
import ast
import copy
from pathlib import Path
import random
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog

from dynasty.app import DynastyApp
from dynasty.mixins import court, exam, local_gov, military
from dynasty.models import LocalOfficial, Minister


SMOKE_PATH = Path(__file__).resolve().parents[1] / "test_run.py"
CONTRACT_NAMES = {
    "assert_court_entry_contract", "assert_official_ledgers", "assert_military_seats",
    "assert_startup_contract", "run_to_terminal",
}


def load_contracts():
    tree = ast.parse(SMOKE_PATH.read_text(encoding="utf-8"))
    nodes = [node for node in tree.body
             if isinstance(node, ast.FunctionDef) and node.name in CONTRACT_NAMES]
    assert {node.name for node in nodes} == CONTRACT_NAMES
    namespace = {}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SMOKE_PATH), "exec"), namespace)
    return SimpleNamespace(**{name: namespace[name] for name in CONTRACT_NAMES})


@pytest.fixture(autouse=True)
def preserve_random():
    before = random.getstate()
    yield
    random.setstate(before)


@pytest.fixture
def contracts():
    return load_contracts()


@pytest.fixture
def game(monkeypatch):
    qt = QApplication.instance() or QApplication([])
    assert qt.platformName() == "offscreen"
    random.seed(20261201)

    def forbidden_loop(*args, **kwargs):
        pytest.fail("Unexpected application/modal event loop")

    monkeypatch.setattr(QApplication, "exec", forbidden_loop)
    monkeypatch.setattr(QDialog, "exec", forbidden_loop)
    window = DynastyApp()
    window.timer.stop()
    window.auto_run = False
    # Presentation only: startup and annual state transitions remain real.
    window.show_founding_prologue = lambda: None
    window.show_end_game_dialog = lambda: None
    window.dynasty_input.setText("唐")
    window.emperor_input.setText("李世民")
    window.year_number_input.setText("贞观")
    try:
        window.start_game_from_ui()
        yield window
    finally:
        for timer in window.findChildren(QTimer):
            timer.stop()
            assert not timer.isActive()
        window.close()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


@pytest.mark.parametrize("age,expected_entry_age", [(51, 42), (52, 43)])
def test_f01_real_entry_generator_42_and_43_are_both_legal(monkeypatch, contracts, age,
                                                          expected_entry_age):
    host = court.CourtMixin()
    host.year = 0
    monkeypatch.setattr(court.random, "random", lambda: 0.999)
    entry = host._roll_entry_year(age, court.POST_QINTIAN, prior_tenure=1)
    minister = Minister(1, "张测试", -age, entry, court.POST_QINTIAN)
    minister.post_since_year = -1
    host.ministers = [minister]
    assert entry - minister.birth_year == expected_entry_age
    assert minister.post_since_year - entry == 8
    contracts.assert_court_entry_contract(host)


@pytest.mark.parametrize("damage", ["underage", "insufficient-service", "future-post"])
def test_f01_invalid_age_or_grant_contract_is_rejected(contracts, damage):
    host = court.CourtMixin()
    host.year = 0
    m = Minister(1, "张测试", -51, -9, court.POST_QINTIAN)
    m.post_since_year = -1
    host.ministers = [m]
    if damage == "underage":
        m.birth_year = m.entry_year - 17
    elif damage == "insufficient-service":
        m.entry_year = -8
    else:
        m.post_since_year = 1
    with pytest.raises(AssertionError):
        contracts.assert_court_entry_contract(host)


@pytest.mark.parametrize("session_year,draw,has_origin", [
    (1, 0.099999, True), (1, 0.10, False),
    (40, 0.899999, True), (40, 0.90, False), (40, 0.99, False),
])
@pytest.mark.parametrize("tier_draw,tier", [(0.0, "二甲"), (0.999, "三甲")])
def test_f02_exam_exact_probability_boundaries(monkeypatch, session_year, draw, has_origin,
                                              tier_draw, tier):
    label = exam.exam_ganzhi_label(session_year)
    host = SimpleNamespace(year=100, exam_sessions=[{"year": session_year, "label": label}])
    draws = iter([draw, tier_draw, 0.0])
    monkeypatch.setattr(exam.random, "random", lambda: next(draws))
    entry, origin = exam.ExamMixin.roll_recruit_jinshi_origin(host, session_year + 1, -30,
                                                            max_p=0.90)
    assert entry == (session_year if has_origin else session_year + 1)
    assert bool(origin) is has_origin
    if has_origin:
        assert origin.startswith(label) and tier in origin


def test_f02_no_eligible_exam_and_legal_zero_of_eight(monkeypatch):
    host = SimpleNamespace(year=100, exam_sessions=[{"year": 40, "label": "庚子科"}])
    monkeypatch.setattr(exam.random, "random", lambda: 0.99)
    assert exam.ExamMixin.roll_recruit_jinshi_origin(host, 39, 0) == (39, "")
    assert exam.ExamMixin.roll_recruit_jinshi_origin(host, 40, 23) == (40, "")
    outcomes = [exam.ExamMixin.roll_recruit_jinshi_origin(host, 40, 0, max_p=0.90)
                for _ in range(8)]
    assert outcomes == [(40, "")] * 8


@pytest.mark.parametrize("age,draw,reason", [
    (69, 0.0, "病免"), (69, 0.349999, "病免"), (69, 0.35, "致仕"),
    (70, 0.119999, "终养"), (70, 0.12, "病免"), (70, 0.22, "致仕"),
])
def test_f02_age_exit_branches(monkeypatch, age, draw, reason):
    monkeypatch.setattr(court.random, "random", lambda: draw)
    assert court.CourtMixin()._pick_age_exit_reason(SimpleNamespace(age=age), court.POST_QINTIAN) == reason


# Midpoints of each weighted interval for a 55-year-old, ordinary ability-5
# technical official. Independent literal weights lock all 11 possible exits.
EXIT_WEIGHTS = [("丁忧", 18), ("病免", 16), ("劾罢", 14), ("外放", 12),
                ("罢", 10), ("削职", 8), ("谪贬", 7), ("终养", 6),
                ("致仕", 5), ("赐死", 2), ("伏诛", 1)]


@pytest.mark.parametrize("index", range(len(EXIT_WEIGHTS)))
def test_f02_all_midcareer_exits_deterministic(monkeypatch, index):
    host = court.CourtMixin()
    host.year = 10
    m = SimpleNamespace(post_since_year=0, ability=5, quanchen=False, age=55, name="张测试")
    reason, weight = EXIT_WEIGHTS[index]
    sample = (sum(w for _, w in EXIT_WEIGHTS[:index]) + weight / 2) / 99
    draws = iter([0.0, sample])
    monkeypatch.setattr(court.random, "random", lambda: next(draws))
    actual, _ = host._pick_midcareer_exit(m, court.POST_QINTIAN)
    assert actual == reason


def test_f02_midcareer_no_exit_gate(monkeypatch):
    host = court.CourtMixin()
    host.year = 10
    m = SimpleNamespace(post_since_year=9, ability=5, quanchen=False, age=55, name="张测试")
    assert host._pick_midcareer_exit(m, court.POST_QINTIAN) == (None, None)
    m.post_since_year = 0
    monkeypatch.setattr(court.random, "random", lambda: 0.07)
    assert host._pick_midcareer_exit(m, court.POST_QINTIAN) == (None, None)


@pytest.mark.parametrize("age,reason", [(45, "丁忧"), (45, "病免"), (45, "劾罢"),
                                      (45, "罢"), (70, "致仕"), (70, "病免")])
def test_f02_local_exit_branches_close_real_terms(monkeypatch, age, reason):
    host = local_gov.LocalGovMixin()
    host.year = 10
    key = ("浙江", local_gov.POST_ZHIFU, "杭州府")
    official = LocalOfficial(1, "张测试", 10 - age, -20, key[1], key[0], key[2])
    official.death_age = 100
    official.hao = "已有别号"
    host.local_officials = [official]
    host.local_posts = {key: official.id}
    host.local_post_history = {key: []}
    host._open_local_term(official, *key, start_year=0)
    monkeypatch.setattr(local_gov.random, "random", lambda: 0.0)

    def choose(options):
        assert reason in options
        return reason

    monkeypatch.setattr(local_gov.random, "choice", choose)
    host._local_gov_aging_and_exit()
    assert host.local_posts[key] is None and official.retired and official.is_alive
    assert host.local_post_history[key][-1]["exit"] == reason
    assert host.local_post_history[key][-1]["end_year"] == 10


def test_f03_real_initial_ledgers_pass(game, contracts):
    contracts.assert_official_ledgers(game)


@pytest.mark.parametrize("damage", ["missing-person", "closed-court", "closed-local",
                                  "missing-local-key", "wrong-holder", "identity-collision"])
def test_f03_corrupt_snapshots_cannot_skip_assertions(game, contracts, damage):
    contracts.assert_official_ledgers(game)
    if damage == "missing-person":
        key = next(iter(game.local_post_history))
        game.local_post_history[key].insert(0, {"mid": 999999, "name": "消失者",
                                              "start_year": -2, "end_year": -1, "exit": "升迁"})
    elif damage == "closed-court":
        for records in game.post_history.values():
            records[-1].update(end_year=0, exit="致仕")
    elif damage == "closed-local":
        for records in game.local_post_history.values():
            records[-1].update(end_year=0, exit="致仕")
    elif damage == "missing-local-key":
        del game.local_post_history[next(iter(game.local_post_history))]
    elif damage == "wrong-holder":
        game.post_history[court.ALL_POSTS[0]][-1]["mid"] = game.ministers[-1].id
    else:
        game.local_officials[0].person_ids.add(game.ministers[0].id)
    with pytest.raises(AssertionError):
        contracts.assert_official_ledgers(game)


def real_local_swap(game, monkeypatch):
    game.year = 5
    key = next(k for k in game._local_post_keys() if k[1] == local_gov.POST_XUNFU)
    official = game.get_post_official(*key)
    monkeypatch.setattr(local_gov.random, "choice", lambda options: options[0])
    target, swap = game._transfer_local_official(official, key)
    assert swap is not None and target[0] != key[0] and target[1] == key[1]
    return official, key, target


def test_f03_real_transfer_same_year_then_ten_year_gap_rejected(game, monkeypatch, contracts):
    official, source, target = real_local_swap(game, monkeypatch)
    assert next(r for r in game.local_post_history[source]
                if r["mid"] == official.id and r["exit"] == "调任")["end_year"] == 5
    assert game.local_post_history[target][-1]["start_year"] == 5
    contracts.assert_official_ledgers(game)
    game.year = official.post_since_year = 15
    game.local_post_history[target][-1]["start_year"] = 15
    with pytest.raises(AssertionError, match="同年"):
        contracts.assert_official_ledgers(game)


NEW_MILITARY_KEYS = [(c, "都督佥事", 0) for c in ("中军", "左军", "右军", "前军", "后军")] + [
    ("京营", "提督", 0), ("南京", "守备", 0), ("锦衣卫", "镇抚使", 0),
]


def test_f04_real_military_initialization_covers_36_seats(game, contracts):
    assert len(game.military_posts) == 36
    contracts.assert_military_seats(game)


@pytest.mark.parametrize("key", NEW_MILITARY_KEYS)
def test_f04_each_new_vacancy_detected(game, contracts, key):
    game.military_posts[key] = None
    with pytest.raises(AssertionError, match="filled"):
        contracts.assert_military_seats(game)


def test_f04_all_eight_vacancies_and_enum_omission_detected(game, contracts, monkeypatch):
    for key in NEW_MILITARY_KEYS:
        game.military_posts[key] = None
    with pytest.raises(AssertionError):
        contracts.assert_military_seats(game)
    real = military.military_seat_keys
    monkeypatch.setattr(military, "military_seat_keys", lambda: [k for k in real()
                                                               if k not in NEW_MILITARY_KEYS])
    with pytest.raises(AssertionError, match="完整 36 席"):
        contracts.assert_military_seats(game)


@pytest.mark.parametrize("damage", ["ability", "service"])
def test_f04_new_seat_ability_and_service_are_not_weakened(game, contracts, damage):
    official = game.get_military_post_official("锦衣卫", "镇抚使", 0)
    if damage == "ability":
        official.ability = 2
    else:
        official.entry_year = game.year - 11
    with pytest.raises(AssertionError, match="不足"):
        contracts.assert_military_seats(game)


def test_f05_startup_then_first_real_annual_call(game, contracts):
    contracts.assert_startup_contract(game, ("唐", "李世民", "贞观"))
    before = copy.deepcopy(game.dynasty_hp_history)
    game.event_list = [{"event": "是岁无事。"}]
    game.gamemin()
    assert game.year == game.dynasty_age == 1 and game.ongame and not game.dynasty_die
    assert game.dynasty_hp_history[:-1] == before
    assert game.dynasty_hp_history[-1]["year"] == 1
    contracts.assert_official_ledgers(game)
    contracts.assert_military_seats(game)


@pytest.mark.parametrize("damage", ["year", "input", "history", "vacancy", "terminal"])
def test_f05_broken_startup_is_not_healed_by_annual_call(game, contracts, damage):
    if damage == "year":
        game.year = 1
    elif damage == "input":
        game.dynasty = "未落库"
    elif damage == "history":
        game.dynasty_hp_history.clear()
    elif damage == "vacancy":
        game.military_posts[NEW_MILITARY_KEYS[0]] = None
    else:
        game.ongame = False
    with pytest.raises(AssertionError):
        contracts.assert_startup_contract(game, ("唐", "李世民", "贞观"))


def test_f05_real_nonterminal_year_hits_explicit_safety_failure(game, contracts):
    game.event_list = [{"event": "是岁无事。"}]
    with pytest.raises(AssertionError, match="安全上限未终局.*seed=20261201"):
        contracts.run_to_terminal(game, 1, 20261201)
    assert game.year == 1 and game.ongame and not game.dynasty_die


def test_f05_real_terminal_and_already_terminal_noop(game, contracts):
    # Real explicit terminal root, not a 5000-call stochastic CLI.
    game.event_list = [{"event": "是岁无事。"}]
    game.dynasty_hp = 0
    contracts.run_to_terminal(game, 2, 20261201)
    assert game.year == 1 and not game.ongame and game.dynasty_die
    assert game.dynasty_fall_reason == "天命"
    before = copy.deepcopy((game.year, game.dynasty_hp_history, game.event_happened, game.listjson))
    game.gamemin()
    assert (game.year, game.dynasty_hp_history, game.event_happened, game.listjson) == before
    with pytest.raises(AssertionError, match="未终局开始"):
        contracts.run_to_terminal(game, 2, 20261201)


def test_f05_stalled_annual_substitute_rejected(game, contracts, monkeypatch):
    # Deliberate negative control; only this case replaces gamemin itself.
    monkeypatch.setattr(game, "gamemin", lambda: None)
    with pytest.raises(AssertionError, match="年度未推进"):
        contracts.run_to_terminal(game, 2, 20261201)
