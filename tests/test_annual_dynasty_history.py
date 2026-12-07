"""Year-end fortune snapshots through real Qt orchestration, not chart rendering.

Unrelated yearly domains are isolated explicitly in prepare_year. The actual
event, omen, fortune formula, finance, dimensions, history and JSON paths run.
Terminal tests exercise all four unified reasons; foreign/rebellion additionally
enter the real annual war modules. No actual modal/main event loop is entered.
"""
import copy
import json
import os
import random
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog

from dynasty import flavor as fl
from dynasty.app import DynastyApp
from dynasty.mixins import events, foreign, omen, rebellion
from dynasty.mixins.emperor import EmperorMixin
from dynasty.models import RebelArmy


@pytest.fixture
def game(monkeypatch):
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    state = random.getstate()
    random.seed(20261201)

    def no_loop(*args, **kwargs):
        pytest.fail("No modal/main loop is permitted in history regressions")

    monkeypatch.setattr(QDialog, "exec", no_loop)
    monkeypatch.setattr(QApplication, "exec", no_loop)
    window = DynastyApp()
    window.timer.stop()
    window.auto_run = False
    window.dynasty, window.emperor, window.yearNumber = "唐", "李先帝", "贞观"
    window.gamestart()
    window.timer.stop()
    try:
        yield window
    finally:
        for timer in window.findChildren(QTimer):
            timer.stop()
            assert not timer.isActive()
        window.close()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        random.setstate(state)


def prepare_year(game, monkeypatch):
    """Substitute unrelated domains, retaining real annual sampling dependencies."""
    for method in (
        "gamemin_family_aging_death", "gamemin_emperor",
        "gamemin_family_marriage_birth", "update_crown_prince",
        "gamemin_family_shihao_titles", "_clan_politics", "gamemin_party",
        "gamemin_court", "gamemin_exam", "gamemin_local_gov", "gamemin_military",
        "gamemin_eunuch", "gamemin_harem", "gamemin_rebellion", "gamemin_foreign",
        "prune_unimportant_people",
    ):
        monkeypatch.setattr(game, method, lambda: None)
    monkeypatch.setattr(game, "update_ui", game.update_dims_ui)
    monkeypatch.setattr(game, "emperor_traits", lambda: [])
    monkeypatch.setattr(game, "try_offer_zunhao", lambda: "")
    monkeypatch.setattr(events.nh, "should_gaiyuan", lambda *args, **kwargs: False)
    game.year = game.dynasty_age = 10
    game.dynasty_hp = 60.0
    game.treasury = 100.0
    game.amuse = game.hardworking = 50
    game.dims = dict.fromkeys(("民力", "吏治", "军备", "财赋"), 60.0)
    founder = game.get_person_by_id(game.current_emperor_pid)
    founder.title_rank = 0
    founder.traits = []
    game.people = [founder]
    game.rebuild_people_index()
    game.ministers, game.local_officials, game.military_officials = [], [], []
    game.military_posts = {}
    game._extra_tax_active = game.mine_tax_active = game.wokou_active = False
    game.steppe_khan = game.steppe_heqin_khan = ""
    game.steppe_unify_not_before = 10000


def assert_current_point(game, point):
    assert point == {
        "year": game.year,
        "hp": round(max(0.0, game.dynasty_hp), 2),
        "emperor": game.emperor,
        "emperor_id": game.emperor_id,
        "nianhao": game.yearNumber,
        "jinian": game.jinian,
        "time": fl.era_time(game.year, game.yearNumber, game.jinian),
        "dims": {key: round(value, 1) for key, value in game.dims.items()},
    }


def assert_json_roundtrip(game, tmp_path):
    before = copy.deepcopy(game.dynasty_hp_history)
    target = tmp_path / "annual-history.json"
    payload = game.save_game_to_path(target)
    assert json.loads(target.read_text(encoding="utf-8")) == payload
    game.dynasty_hp_history = []
    game.load_game_from_path(target)
    assert game.dynasty_hp_history == before


def direct_earthquake(game, monkeypatch):
    draws = 0

    def draw():
        nonlocal draws
        draws += 1
        if draws == 1:
            return 0.0
        if draws == 2:
            pool = [o for o in fl.OMEN_AUSPICIOUS + fl.OMEN_OMINOUS
                    if game._omen_eligible(o)]
            total = sum(o.get("weight", 1) for o in pool)
            before = 0.0
            for item in pool:
                if "京师地震" in item["text"]:
                    return (before + item.get("weight", 1) / 2) / total
                before += item.get("weight", 1)
            pytest.fail("Real earthquake must remain eligible")
        return 0.99

    monkeypatch.setattr(omen, "random", SimpleNamespace(random=draw))


def test_real_event_omen_dimensions_and_finance_are_sampled_at_year_end(game, monkeypatch, tmp_path):
    prepare_year(game, monkeypatch)
    flood = next(i for i, event in enumerate(game.event_list) if "黄河决堤" in event["event"])
    monkeypatch.setattr(game, "event_id_chose", lambda: setattr(game, "event_id", flood))
    direct_earthquake(game, monkeypatch)
    old_history = copy.deepcopy(game.dynasty_hp_history)
    formula_results, calls = [], []
    for name in ("gamemin_dynasty", "gamemin_finance", "gamemin_omen",
                 "gamemin_dimensions", "record_dynasty_hp_history"):
        real = getattr(game, name)

        def observed(*args, _name=name, _real=real, **kwargs):
            calls.append(_name)
            result = _real(*args, **kwargs)
            if _name == "gamemin_dynasty":
                formula_results.append(game.dynasty_hp)
            return result

        monkeypatch.setattr(game, name, observed)

    game.gamemin()
    assert game.year == 11 and game.ongame
    assert any("黄河决堤" in ev["event"] for ev in game.event_happened)
    assert any("京师地震" in ev["event"] for ev in game.event_happened)
    assert len(formula_results) == 1
    assert calls == ["gamemin_dynasty", "gamemin_finance", "gamemin_omen",
                     "gamemin_dimensions", "record_dynasty_hp_history"]
    assert game.dynasty_hp == pytest.approx(formula_results[0] - 2)
    assert game.get_dim("民力") == pytest.approx(51.72)
    assert game.get_dim("财赋") == pytest.approx(20 + game.treasury / 8)
    assert game.get_dim("财赋") != 58.0  # Event-time financial dimension is stale.
    assert_current_point(game, game.dynasty_hp_history[-1])
    print(json.dumps({"case": "real-flood-earthquake-year-end",
                      "formula_hp": formula_results[0], "treasury": game.treasury,
                      "actual_dims": game.dims, "point": game.dynasty_hp_history[-1]},
                     ensure_ascii=False))
    assert game.dynasty_hp_history[:-1] == old_history
    year11 = copy.deepcopy(game.dynasty_hp_history[-1])

    game.record_dynasty_hp_history()
    assert len(game.dynasty_hp_history) == len(old_history) + 1
    game.gamemin()
    assert game.year == 12
    assert game.dynasty_hp_history[-2] == year11
    assert game.dynasty_hp_history[:len(old_history)] == old_history
    assert_current_point(game, game.dynasty_hp_history[-1])
    assert_json_roundtrip(game, tmp_path)


def test_founder_year_zero_and_same_year_existing_point_remain_unique(game, tmp_path):
    assert len(game.dynasty_hp_history) == 1
    assert game.year == game.dynasty_hp_history[0]["year"] == 0
    assert_current_point(game, game.dynasty_hp_history[0])
    game.record_dynasty_hp_history()
    assert len(game.dynasty_hp_history) == 1
    # A legacy-style older record is never backfilled or rewritten.
    game.dynasty_hp_history[0] = {"year": 0, "hp": 100, "emperor": "旧档开国帝"}
    old = copy.deepcopy(game.dynasty_hp_history[0])
    game.year = 1
    game.record_dynasty_hp_history()
    game.dynasty_hp = 41.125
    game.dims["民力"] = 31.25
    game.record_dynasty_hp_history()
    assert len(game.dynasty_hp_history) == 2
    assert game.dynasty_hp_history[0] == old
    assert_current_point(game, game.dynasty_hp_history[1])
    assert_json_roundtrip(game, tmp_path)


def test_real_death_and_accession_belong_to_year_end_emperor(game, monkeypatch):
    # Reuse the real founder's already-seeded legal heir; no fake accession.
    successor = next(p for p in game.people if p.father_id == game.current_emperor_pid)
    successor.age = 24
    successor.birth_year = 10 - successor.age
    founder = game.get_person_by_id(game.current_emperor_pid)
    prepare_year(game, monkeypatch)
    game.people.append(successor)
    game.rebuild_people_index()
    game.next_emperor_pid = game.crown_prince_pid = successor.id
    game.emperor_hp = founder.hp = 1
    game.event_list = [game.event_list[0]]
    monkeypatch.setattr(game, "gamemin_emperor", EmperorMixin.gamemin_emperor.__get__(game))
    monkeypatch.setattr(game, "suggest_accession_nianhao", lambda: "承平")
    direct_earthquake(game, monkeypatch)
    old_id, old_name = game.emperor_id, game.emperor
    old_history = copy.deepcopy(game.dynasty_hp_history)
    assert game.auto_accession.__func__ is EmperorMixin.auto_accession
    game.gamemin()
    assert not founder.is_alive
    assert game.current_emperor_pid == successor.id
    assert (game.emperor_id, game.emperor, game.yearNumber, game.jinian) == (
        old_id + 1, successor.name, "承平", 1,
    )
    assert game.emperor != old_name
    assert game.d_time.startswith("贞观")  # Event cache intentionally predates accession.
    assert game.dynasty_hp_history[:-1] == old_history
    assert_current_point(game, game.dynasty_hp_history[-1])
    print(json.dumps({"case": "real-accession", "event_time_cache": game.d_time,
                      "point": game.dynasty_hp_history[-1]}, ensure_ascii=False))


@pytest.mark.parametrize("reason", ["天命", "绝嗣", "民变", "边衅"])
def test_unified_terminal_samples_zero_once_before_real_dialog(game, monkeypatch, tmp_path, reason):
    """Unified entry matrix, not four complete random game/annual simulations."""
    prepare_year(game, monkeypatch)
    game.year = 21
    game.gamemin_finance(defer_war=True)
    game.charge_war_cost(60)
    game.record_dynasty_hp_history()  # Same-year point must be replaced, not duplicated.
    old_history = copy.deepcopy(game.dynasty_hp_history[:-1])
    seen = []

    def at_display(dialog):
        assert dialog is game.end_game_dialog
        assert game.dynasty_hp == 0
        assert game.dynasty_die and not game.ongame
        assert game._war_cost_this_year == 0 and not game._fiscal_year_open
        assert game.last_fiscal_expense == 60
        assert game.get_dim("财赋") == pytest.approx(20 + game.treasury / 8)
        assert_current_point(game, game.dynasty_hp_history[-1])
        assert game.dynasty_hp_history[:-1] == old_history
        print(json.dumps({"case": "unified-entry-only", "reason": reason,
                          "point_at_display": game.dynasty_hp_history[-1]}, ensure_ascii=False))
        seen.append(copy.deepcopy(game.dynasty_hp_history))
        return 0

    monkeypatch.setattr(QDialog, "exec", at_display)
    game._dynasty_collapse(reason)
    assert game.dynasty_fall_reason == reason
    assert len(seen) == 1
    game._dynasty_collapse(reason)
    game.record_dynasty_hp_history()
    assert len(seen) == 1 and game.dynasty_hp_history == seen[0]
    assert_json_roundtrip(game, tmp_path)


@pytest.mark.parametrize("war", ["foreign", "rebellion"])
def test_real_annual_war_terminal_point_survives_return(game, monkeypatch, war):
    prepare_year(game, monkeypatch)
    game.year = 61
    game.event_list = [game.event_list[0]]
    game.dynasty_hp = 20.0
    game.dims["军备"] = 20.0
    fixed_rng = SimpleNamespace(random=lambda: 0.0, uniform=lambda low, high: 0.0,
                                choice=random.Random(22).choice)
    if war == "foreign":
        game.steppe_khan = game.steppe_heqin_khan = "破关可汗"
        game.steppe_strength = 90.0
        monkeypatch.setattr(foreign, "random", fixed_rng)
        monkeypatch.setattr(game, "gamemin_foreign", DynastyApp.gamemin_foreign.__get__(game))
        expected_reason, expected_cost = "边衅", 110.0  # Treaty 30 + actual grand raid 80.
    else:
        rebel = RebelArmy(1, "贼首", 8, "河南", "闯", game.year)
        rebel.strength = 120.0
        game.rebels = [rebel]
        monkeypatch.setattr(rebellion, "random", fixed_rng)
        monkeypatch.setattr(game, "gamemin_rebellion", DynastyApp.gamemin_rebellion.__get__(game))
        expected_reason, expected_cost = "民变", 0.0
    displayed = []

    def at_display(dialog):
        assert dialog is game.end_game_dialog
        assert game.dynasty_hp == 0 and game.dynasty_fall_reason == expected_reason
        assert_current_point(game, game.dynasty_hp_history[-1])
        assert game.last_fiscal_expense == expected_cost
        assert not game._fiscal_year_open and game._war_cost_this_year == 0
        assert game.get_dim("财赋") == pytest.approx(20 + game.treasury / 8)
        assert sum(p["year"] == game.year for p in game.dynasty_hp_history) == 1
        print(json.dumps({"case": "real-annual-" + war, "expense": game.last_fiscal_expense,
                          "point_at_display": game.dynasty_hp_history[-1]}, ensure_ascii=False))
        displayed.append(copy.deepcopy(game.dynasty_hp_history))
        return 0

    monkeypatch.setattr(QDialog, "exec", at_display)
    game.gamemin()
    assert game.year == 62 and len(displayed) == 1
    assert game.dynasty_hp_history == displayed[0]
    game.gamemin_foreign()
    game.gamemin_rebellion()
    game._dynasty_collapse(expected_reason)
    assert game.dynasty_hp_history == displayed[0] and len(displayed) == 1


def test_annual_history_does_not_cross_restart_from_terminal_callback(game, monkeypatch):
    """Synchronous restart boundary, not a claim about real nested Qt modality."""
    prepare_year(game, monkeypatch)
    game.year = 0  # Both old annual frame and restarted game will be year one.
    game.event_list = [game.event_list[0]]
    old_history = game.dynasty_hp_history
    new_history_at_restart = []

    def terminal():
        game._dynasty_collapse("边衅")

    monkeypatch.setattr(game, "gamemin_foreign", terminal)

    def restart_in_display(dialog):
        assert_current_point(game, old_history[-1])
        assert old_history[-1]["year"] == 1 and old_history[-1]["hp"] == 0
        game.dio2()  # Real reset: replaces history list, no event-loop simulation.
        game.dynasty, game.emperor, game.yearNumber = "宋", "赵新帝", "建隆"
        game.gamestart()
        game.year = 1  # Year-only guard must not suffice.
        new_history_at_restart.extend(copy.deepcopy(game.dynasty_hp_history))
        return 0

    monkeypatch.setattr(QDialog, "exec", restart_in_display)
    game.gamemin()
    assert game.dynasty_hp_history is not old_history
    assert game.ongame and not game.dynasty_die
    assert game.dynasty_hp_history == new_history_at_restart
    assert len(game.dynasty_hp_history) == 1 and game.dynasty_hp_history[0]["year"] == 0
