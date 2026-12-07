"""A28c-F5: bounded transition tables, real domain methods, synthetic negatives.

Seed 20261201 fixes setup/naming only. Domain RNG is explicitly scripted and
each draw is range-checked/fully consumed. No legacy CLI import, save or PNG.
"""
import ast
from copy import deepcopy
import json
import math
import os
from pathlib import Path
import random
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog

from dynasty.app import DynastyApp
from dynasty.mixins import foreign, rebellion
from dynasty.models import (
    Person, RebelArmy, REBEL_STATUS_ACTIVE, REBEL_STATUS_COLLAPSED,
    REBEL_STATUS_EXTERMINATED,
)


SMOKE_PATH = Path(__file__).resolve().parents[1] / "test_run.py"
HELPERS = {
    "a28c_terminal_snapshot", "assert_a28c_fiscal_contract",
    "assert_a28c_war_contract", "assert_a28c_terminal_contract",
    "assert_a28c_heqin_contract",
}


@pytest.fixture(scope="module")
def contracts():
    tree = ast.parse(SMOKE_PATH.read_text(encoding="utf-8"))
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in HELPERS]
    assert {n.name for n in nodes} == HELPERS
    namespace = {"math": math}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SMOKE_PATH), "exec"), namespace)
    return SimpleNamespace(**{name: namespace[name] for name in HELPERS})


@pytest.fixture
def games(monkeypatch):
    qt = QApplication.instance() or QApplication([])
    assert qt.platformName() == "offscreen"
    state = random.getstate()
    random.seed(20261201)
    windows = []
    monkeypatch.setattr(QDialog, "exec", lambda self: 0)  # Sole modal-loop substitute.
    monkeypatch.setattr(QApplication, "exec", lambda self: pytest.fail("Unexpected main loop"))

    def create():
        window = DynastyApp()
        windows.append(window)
        window.timer.stop()
        window.auto_run = False
        window.dynasty, window.emperor, window.yearNumber = "唐", "李末帝", "贞观"
        window.gamestart()
        window.timer.stop()
        return window

    yield create
    for window in windows:
        for timer in window.findChildren(QTimer):
            timer.stop()
            assert not timer.isActive()
        window.close()
        window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    random.setstate(state)


def script_rng(monkeypatch, module, *, draws=(), uniforms=()):
    remaining_draws, remaining_uniforms = list(draws), list(uniforms)

    def draw():
        assert remaining_draws, "Unexpected probability draw"
        value = remaining_draws.pop(0)
        assert 0 <= value <= 1
        return value

    def uniform(low, high):
        assert remaining_uniforms, "Unexpected uniform draw"
        value = remaining_uniforms.pop(0)
        assert low <= value <= high
        return value

    monkeypatch.setattr(module, "random", SimpleNamespace(
        random=draw, uniform=uniform, choice=random.Random(22).choice,
    ))

    def consumed():
        assert remaining_draws == [] and remaining_uniforms == []

    return consumed


def legacy_shape_guard(window):
    """b620cfe selected F5 predicates; external evidence reruns original AST too."""
    assert window.dynasty_hp_history
    for point in window.dynasty_hp_history[-5:]:
        assert set(point.get("dims", {})) == {"民力", "吏治", "军备", "财赋"}
    if window.ongame:
        assert abs(window.get_dim("财赋") - max(0, min(100, 20 + window.treasury / 8))) < .01
    assert 0 <= window.get_dim("财赋") <= 100
    assert window.treasury >= 0
    assert isinstance(window.last_fiscal_net, float)
    if window.mine_tax_active:
        assert window.mine_tax_year <= window.year
    for rebel in window.rebels:
        assert rebel.status in {"猖獗", "剿灭", "受抚", "星散"}
        assert rebel.leader_name and rebel.region and rebel.banner
        if rebel.status == REBEL_STATUS_ACTIVE:
            assert 0 < rebel.strength <= 120
        else:
            assert rebel.end_year is not None
    assert 10 <= window.steppe_strength <= 100
    assert isinstance(window.steppe_khan, str)
    if window.dynasty_die:
        assert window.dynasty_fall_reason in {"天命", "绝嗣", "民变", "边衅"}
    for person in window.people:
        assert person.female_rank in (0, 1, 2, 3)
        if person.female_rank and person.age >= 10:
            assert person.title_name
            assert not person.title or person.title.endswith(
                {1: "公主", 2: "郡主", 3: "县主"}[person.female_rank])
    if window.steppe_heqin_year:
        assert window.steppe_heqin_khan and window.steppe_heqin_year <= window.year
        assert [p for p in window.people if p.gender == "F" and p.married == window.steppe_heqin_khan]


def clone(window, contracts):
    data = contracts.a28c_terminal_snapshot(window)
    for key in ("people", "rebels"):
        data[key] = [SimpleNamespace(**item) for item in data[key]]
    for key in ("mine_tax_active", "mine_tax_year", "_clan_stipend_total"):
        data[key] = deepcopy(getattr(window, key, 0.0))
    host = SimpleNamespace(**data)
    host.get_dim = lambda name: host.dims[name]
    return host


def reject_old_accept_new(case, damaged, oracle):
    legacy_shape_guard(damaged)
    with pytest.raises(AssertionError):
        oracle(damaged)
    # Optional external evidence keeps identical old-guard inputs, not save files.
    directory = os.environ.get("A28C_EVIDENCE_DIR")
    if directory:
        fields = ("dims", "dynasty_hp_history", "treasury", "last_fiscal_net",
                  "mine_tax_active", "mine_tax_year", "year", "steppe_strength",
                  "steppe_khan", "dynasty_die", "dynasty_fall_reason", "ongame",
                  "steppe_heqin_year", "steppe_heqin_khan", "dynasty_hp",
                  "last_fiscal_expense", "last_fiscal_income", "_war_cost_this_year", "event_happened")
        data = {field: getattr(damaged, field) for field in fields}
        for field in ("rebels", "people"):
            data[field] = [vars(item) for item in getattr(damaged, field)]
        target = Path(directory)
        target.mkdir(parents=True, exist_ok=True)
        (target / (case + ".json")).write_text(
            json.dumps(data, ensure_ascii=False, indent=2, default=lambda value: sorted(value)),
            encoding="utf-8",
        )


def army(rid, strength):
    rebel = RebelArmy(rid, "渠帅" + str(rid), 1, "河南", "均田免赋", 55)
    rebel.strength = strength
    return rebel


WAR_ROWS = [
    ("campaign-win", [(1, REBEL_STATUS_EXTERMINATED, 6.0, 61)], 55.0),
    ("natural-exhaustion", [(1, REBEL_STATUS_COLLAPSED, 0.0, 61)], 0.0),
    ("capital-breach", [(1, REBEL_STATUS_EXTERMINATED, 120.0, 61),
                        (2, REBEL_STATUS_ACTIVE, 40.0, None)], 0.0),
    ("border-breach", [], 80.0),
]


@pytest.mark.parametrize("case,expected_rebels,war_cost", WAR_ROWS, ids=[r[0] for r in WAR_ROWS])
def test_war_transition_table(games, monkeypatch, contracts, case, expected_rebels, war_cost):
    game = games()
    game.year = game.dynasty_age = 61
    game.treasury = 100.0
    emperor = game.get_person_by_id(game.current_emperor_pid)
    emperor.traits, emperor.title_rank = [], 0
    game.people = [emperor]
    game.rebuild_people_index()
    game.ministers, game.local_officials, game.military_officials = [], [], []
    game.military_posts = {}
    game.dims.update({"民力": 60.0, "吏治": 60.0, "军备": 100.0})
    game.dynasty_hp = 20.0 if "breach" in case else 80.0
    game.wokou_active = False
    game.rebel_last_rise_year = 61  # Legal cooldown blocks new random rebels.
    game.rebels = []
    if case == "campaign-win":
        game.rebels = [army(1, 30.0)]
        consumed = script_rng(monkeypatch, rebellion, uniforms=[0, 25, 0, 24])
    elif case == "natural-exhaustion":
        game.rebels = [army(1, 6.0)]
        consumed = script_rng(monkeypatch, rebellion, draws=[1.0], uniforms=[0])
    elif case == "capital-breach":
        game.rebels = [army(1, 120.0), army(2, 40.0)]
        consumed = script_rng(monkeypatch, rebellion, draws=[0.0], uniforms=[0])
    else:
        game.dims["军备"] = 20.0
        game.steppe_khan, game.steppe_strength = "破关可汗", 95.0
        consumed = script_rng(monkeypatch, foreign, draws=[0, 0, 0], uniforms=[0])

    calls, displayed, charges = [], [], []
    real_charge = game.charge_war_cost

    def record_charge(amount):
        charges.append(amount)
        return real_charge(amount)

    monkeypatch.setattr(game, "charge_war_cost", record_charge)
    for name in ("_wokou_yearly", "_tributary_flavor"):
        real = getattr(game, name)

        def observe(*args, _name=name, _real=real, **kwargs):
            calls.append(_name)
            return _real(*args, **kwargs)

        monkeypatch.setattr(game, name, observe)
    monkeypatch.setattr(game, "show_end_game_dialog", lambda: displayed.append(
        contracts.a28c_terminal_snapshot(game)))  # Presentation only, real collapse runs.
    game.gamemin_finance(defer_war=True)
    assert (game.last_fiscal_income, game.last_fiscal_expense, game.treasury) == (400, 0, 500)
    (game.gamemin_foreign if case == "border-breach" else game.gamemin_rebellion)()
    consumed()
    assert charges == ([war_cost] if war_cost else [])
    # Observe the transition before an explicit close (collapse closes itself).
    assert game._war_cost_this_year == (war_cost if "breach" not in case else 0)
    flags = {"wokou_active": False, "steppe_heqin_year": 0,
             "dynasty_die": "breach" in case, "ongame": "breach" not in case,
             "dynasty_hp": 0 if "breach" in case else (82.0 if case == "campaign-win" else 80.0)}
    contracts.assert_a28c_war_contract(game, expected_rebels, flags)
    game.finish_fiscal_year()
    if not game.dynasty_die:
        game.gamemin_dimensions()  # Actual annual tail owns nonterminal 财赋 mapping.
    contracts.assert_a28c_fiscal_contract(game, 400, war_cost, 500 - war_cost)
    settled = contracts.a28c_terminal_snapshot(game)
    game.finish_fiscal_year()  # Same-year close must not charge again.
    assert contracts.a28c_terminal_snapshot(game) == settled
    assert charges == ([war_cost] if war_cost else [])
    assert calls == []  # Border breach must not even enter either later stage.
    if "breach" in case:
        assert displayed == [settled]
        game.gamemin()
        game.gamemin_rebellion()
        game.gamemin_foreign()
        assert contracts.a28c_terminal_snapshot(game) == settled
    else:
        # Next explicit rebel year cannot revive a terminated army or charge again.
        game.year += 1
        game.gamemin_rebellion()
        consumed()
        assert [(r.id, r.status, r.strength, r.end_year) for r in game.rebels] == expected_rebels
        assert game._war_cost_this_year == 0

    for damage in ("pending", "missing-expense", "double-expense", "wrong-transition",
                   "late-flag", "late-tribute", "end-year"):
        bad = clone(game, contracts)
        if damage == "pending":
            bad._war_cost_this_year = 80.0
        elif damage == "missing-expense":
            bad.last_fiscal_expense = 0 if war_cost else 1  # Spurious cost in zero-cost rows.
        elif damage == "double-expense":
            bad.last_fiscal_expense = war_cost + 80
        elif damage == "wrong-transition":
            if bad.rebels:
                bad.rebels[0].status, bad.rebels[0].end_year = REBEL_STATUS_ACTIVE, None
                bad.rebels[0].strength = 8.0  # Legal active state, wrong transition.
            else:
                bad.rebels = [army(99, 40)]
        elif damage == "late-flag":
            bad.wokou_active = True
        elif damage == "late-tribute":
            bad.dynasty_hp += .5
        elif bad.rebels:
            bad.rebels[0].end_year = 60  # Legal non-None, wrong producing year.
        else:
            bad.rebels = [army(99, 40)]

        def oracle(host):
            contracts.assert_a28c_war_contract(host, expected_rebels, flags)
            contracts.assert_a28c_fiscal_contract(host, 400, war_cost, 500 - war_cost)

        reject_old_accept_new(case + "-" + damage, bad, oracle)


@pytest.mark.parametrize("reason", ["天命", "绝嗣", "民变", "边衅"])
def test_four_terminal_roots_and_frozen_return(games, monkeypatch, contracts, reason):
    """Full production annual/domain chain, not direct calls to collapse(reason)."""
    game = games()
    game.year = game.dynasty_age = 61
    game.event_list = [{"event": "是岁无事。"}]
    game.dynasty_hp = .01 if reason == "天命" else 20.0
    game.emperor_ab = 1 if reason == "天命" else 5
    game.amuse = 100 if reason == "天命" else 50
    game.hardworking = 100 - game.amuse
    game.dims.update({"民力": 60.0, "吏治": 60.0, "军备": 10.0})
    consumed = lambda: None
    if reason == "绝嗣":
        emperor = Person(8001, game.emperor, "M", 49, None, None, 1)
        emperor.age, emperor.hp, emperor.ability = 12, 1, 5
        emperor.title, emperor.zunhao = "皇帝", game.emperor_zunhao
        game.people = [emperor]
        game.rebuild_people_index()
        game.current_emperor_pid = emperor.id
        game.emperor_age, game.emperor_hp = 12, 1
        game.next_emperor_pid = game.crown_prince_pid = None
        assert game.find_successor() is None
    elif reason == "民变":
        game.rebels = [army(1, 120), army(2, 40)]
        consumed = script_rng(monkeypatch, rebellion, draws=[0], uniforms=[0])
    elif reason == "边衅":
        game.steppe_khan = game.steppe_heqin_khan = "破关可汗"
        game.steppe_strength = 95.0
        consumed = script_rng(monkeypatch, foreign, draws=[0, 0, 0], uniforms=[0])
    identity = (game.current_emperor_pid, game.emperor, game.emperor_id)
    history = deepcopy(game.dynasty_hp_history)
    shown = []

    def at_display(dialog):
        assert dialog is game.end_game_dialog
        frozen = contracts.a28c_terminal_snapshot(game)
        contracts.assert_a28c_terminal_contract(game, reason, identity, frozen)
        assert game._war_cost_this_year == 0 and not getattr(game, "_fiscal_year_open", False)
        assert game.get_dim("财赋") == pytest.approx(min(100, 20 + game.treasury / 8))
        shown.append(frozen)
        return 0

    monkeypatch.setattr(QDialog, "exec", at_display)
    game.gamemin()
    consumed()
    assert len(shown) == 1 and game.year == 62
    assert game.dynasty_hp_history[:-1] == history
    contracts.assert_a28c_terminal_contract(game, reason, identity, shown[0])
    for _ in range(2):  # Fixed nonzero count, not a possibly-empty random loop.
        game.gamemin()
        game._dynasty_collapse(reason)
        contracts.assert_a28c_terminal_contract(game, reason, identity, shown[0])
    assert len(shown) == 1
    for damage in ("hp", "history", "identity", "late-event", "frozen-treasury"):
        bad = clone(game, contracts)
        if damage == "hp":
            bad.dynasty_hp = 20
        elif damage == "history":
            bad.dynasty_hp_history[-1]["hp"] = 20
        elif damage == "identity":
            bad.listjson[-1]["pid"] = -1
        elif damage == "late-event":
            bad.event_happened.append({"event": "终论后新事件", "emperor_id": game.emperor_id})
        else:
            bad.treasury += 1
        reject_old_accept_new(reason + "-" + damage, bad, lambda host:
            contracts.assert_a28c_terminal_contract(host, reason, identity, shown[0]))


@pytest.mark.parametrize("rank", [2, 3])
@pytest.mark.parametrize("branch", ["success", "probability-miss", "no-khan"])
def test_heqin_transition_titles_next_year_and_json(games, monkeypatch, contracts, rank, branch):
    game = games()
    game.year = 61
    emperor = Person(1, game.emperor, "M", -4, None, None, 0)
    emperor.age, emperor.hp = 65, 50
    father = Person(2, "李宗藩", "M", 16, emperor.id, None, 1)
    father.age, father.hp = 45, 50
    father.title_rank = 1 if rank == 2 else 2
    father.has_title, father.title_name = True, "永安"
    woman = Person(3, "李宗女", "F", 47, father.id, None, 2)
    woman.age, woman.hp = 14, 50
    woman.female_rank, woman.title_name = rank, "永宁"
    emperor.children, father.children = [2], [3]
    game.people, game.current_emperor_pid = [emperor, father, woman], 1
    game.rebuild_people_index()
    game.ministers, game.local_officials, game.military_officials = [], [], []
    game.military_posts = {}
    game.treasury, game.steppe_strength = 500.0, 70.0
    game.dims.update({"军备": 40.0, "民力": 60.0, "吏治": 60.0})
    game.steppe_khan = "" if branch == "no-khan" else "拓跋曷萨"
    game.gamemin_family_shihao_titles()
    assert woman.female_rank == rank and not woman.married
    consumed = script_rng(monkeypatch, foreign, draws=(
        [] if branch == "no-khan" else [0 if branch == "success" else .25]))
    previous_events = deepcopy(game.event_happened)
    game.gamemin_finance(defer_war=True)  # Titles -> finance -> foreign order.
    old_expense = game.last_fiscal_expense
    game._heqin_check()
    consumed()
    game.finish_fiscal_year()
    assert game.last_fiscal_expense == old_expense  # No retroactive top-up.
    expected_rank = 1 if branch == "success" else rank
    marriage = game.steppe_khan if branch == "success" else ""
    male_stipend = 8.0 if rank == 2 else 4.0
    stipend = male_stipend + ({1: .6, 2: .4, 3: .25}[expected_rank])
    if branch == "success":
        assert len(game.event_happened) == len(previous_events) + 1
        assert game.event_happened[-1]["subject_role"] == "和亲公主"
    else:
        assert game.event_happened == previous_events
    game.year = 62
    game.gamemin_family_shihao_titles()
    game.gamemin_finance(defer_war=True)
    game.finish_fiscal_year()
    contracts.assert_a28c_heqin_contract(game, woman, expected_rank, "永宁", marriage, stipend)
    assert game.last_fiscal_expense == round(stipend, 1)
    encoded = json.loads(json.dumps(game.build_save_payload(), ensure_ascii=False))
    loaded = games()  # Different object, not a no-op in-place roundtrip.
    loaded.apply_save_payload(encoded)
    restored = loaded.get_person_by_id(woman.id)
    assert restored is not woman and restored in loaded.people
    loaded.gamemin_family_shihao_titles()
    loaded._fiscal_expense()
    contracts.assert_a28c_heqin_contract(loaded, restored, expected_rank, "永宁", marriage, stipend)
    for damage in ("rank", "stipend"):
        bad = clone(game, contracts)
        target = next(p for p in bad.people if p.id == woman.id)
        if damage == "rank":
            target.female_rank = rank if branch == "success" else 1
            target.title = "永宁" + {1: "公主", 2: "郡主", 3: "县主"}[target.female_rank]
        else:
            bad._clan_stipend_total += .2
        reject_old_accept_new(f"heqin-{rank}-{branch}-{damage}", bad, lambda host:
            contracts.assert_a28c_heqin_contract(host, host.people[-1], expected_rank,
                                                "永宁", marriage, stipend))
