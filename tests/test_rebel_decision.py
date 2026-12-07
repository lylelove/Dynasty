"""剿抚试点：真实规则、可存游标、年度续结与非阻塞 Qt 接线。"""
import copy
import json
import os
import random

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication, QDialog, QPushButton

from dynasty.app import DynastyApp
from dynasty.mixins import rebellion
from dynasty.mixins.dimensions import DimensionsMixin
from dynasty.mixins.events import EventsMixin
from dynasty.mixins.finance import FinanceMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.military import MilitaryMixin, POST_ZONGBING
from dynasty.mixins.naming import NamingMixin
from dynasty.mixins.persistence import PersistenceMixin, SAVE_VERSION
from dynasty.mixins.rebellion import RebellionMixin
from dynasty.models import (
    MilitaryOfficial, RebelArmy, REBEL_STATUS_ACTIVE, REBEL_STATUS_AMNESTY,
    REBEL_STATUS_COLLAPSED, REBEL_STATUS_EXTERMINATED,
)
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class DomainGame(RebellionMixin, PersistenceMixin, GameStateMixin, ResourcesMixin,
                 NamingMixin, HaremMixin, DimensionsMixin, FinanceMixin,
                 MilitaryMixin, EventsMixin):
    def __init__(self):
        self.init_game_state()
        self.event_happened = []


class Rng:
    def __init__(self, probabilities=(), uniforms=()):
        self.probabilities = iter(probabilities)
        self.uniforms = iter(uniforms)
        self.calls = []

    def random(self):
        value = next(self.probabilities)
        self.calls.append(("random", value))
        return value

    def uniform(self, low, high):
        value = next(self.uniforms)
        assert low <= value <= high
        self.calls.append(("uniform", low, high, value))
        return value


def prepare(game, strength=25.0, minli=50.0, lizhi=60.0):
    game.year = 40
    game.dynasty_hp = 80.0
    game.dims.update({"民力": minli, "吏治": lizhi, "军备": 80.0})
    game.emperor = "测试帝"
    rebel = RebelArmy(1, "试点渠帅", 1, "河南", "均田免赋", 35)
    rebel.strength = strength
    game.rebels = [rebel]
    game.next_rebel_id = 2
    game.rebel_last_rise_year = 40
    general = MilitaryOfficial(9001, "会剿总兵", 0, 20, POST_ZONGBING, "蓟州")
    general.ability = 9
    game.military_officials = [general]
    game.military_posts = {("蓟州", POST_ZONGBING, 0): general.id}
    game._war_cost_this_year = 17.5
    return rebel, general


def state(game):
    return copy.deepcopy(game.build_save_payload(sync_derived=False)["attrs"])


@pytest.mark.parametrize("strength,minli,roll,eligible", [
    (25.0, 45.0, 0.249, True), (0.1, 45.0, 0.0, True),
    (25.0, 45.0, 0.25, False), (25.01, 45.0, None, False),
    (25.0, 44.99, None, False), (0.0, 60.0, None, False),
    (-1.0, 60.0, None, False),
])
def test_exact_existing_gate_and_no_early_effects(monkeypatch, strength, minli, roll, eligible):
    game = DomainGame()
    rebel, general = prepare(game, strength, minli)
    rng = Rng([] if roll is None else [roll], uniforms=[0.0])
    monkeypatch.setattr(rebellion, "random", rng)
    before = (dict(game.dims), game.dynasty_hp, game._war_cost_this_year, general.merit)
    game.gamemin_rebellion()
    assert bool(game.pending_rebel_decision) is eligible
    assert sum(call[0] == "random" for call in rng.calls) == (roll is not None)
    if eligible:
        assert (rebel.strength, rebel.status, rebel.end_year) == (strength, REBEL_STATUS_ACTIVE, None)
        assert (game.dims, game.dynasty_hp, game._war_cost_this_year, general.merit) == before
        assert not game.event_happened
        frozen = state(game)
        game.gamemin_rebellion()
        game._rebel_yearly_evolve(rebel)
        assert state(game) == frozen and len(rng.calls) == 1


def test_amnesty_is_original_settlement_and_exactly_once(monkeypatch):
    game = DomainGame()
    rebel, general = prepare(game)
    rng = Rng([0.1])
    monkeypatch.setattr(rebellion, "random", rng)
    game.gamemin_rebellion()
    token = game.pending_rebel_decision["id"]
    result = game.resolve_rebel_decision(token, "amnesty")
    assert result["choice"] == "amnesty"
    assert (rebel.strength, rebel.status, rebel.end_year) == (25, REBEL_STATUS_AMNESTY, 40)
    assert (game.dims["民力"], general.merit, game._war_cost_this_year) == (51, 0, 17.5)
    assert "受抚" in game.event_happened[-1]["event"]
    assert "民力 +1.0" in result["text"] and "剿饷 0.0" in result["text"]
    assert len(game.event_happened) == 2
    frozen = state(game)
    assert game.resolve_rebel_decision(token, "amnesty") is None
    assert game.resolve_rebel_decision(token, "suppress") is None
    assert state(game) == frozen and rng.calls == [("random", 0.1)]


@pytest.mark.parametrize("win", [True, False])
def test_suppress_reuses_growth_campaign_cost_merit_and_chronicle(monkeypatch, win):
    game = DomainGame()
    rebel, general = prepare(game, lizhi=30.0)
    # 原低吏治 +2，增长 +3：25→30，才达到原有会剿门槛。
    draws = [3.0, 25.0 if win else 0.0, 0.0 if win else 25.0] + ([23.0] if win else [])
    rng = Rng([0.1], draws)
    monkeypatch.setattr(rebellion, "random", rng)
    game.gamemin_rebellion()
    assert rng.calls == [("random", 0.1)]
    token = game.pending_rebel_decision["id"]
    result = game.resolve_rebel_decision(token, "suppress")
    assert game._war_cost_this_year == 72.5  # 17.5 + 40 + 30×0.5
    assert general.merit == (2 if win else -2)
    assert rebel.strength == (7.0 if win else 35.0)
    assert rebel.status == (REBEL_STATUS_EXTERMINATED if win else REBEL_STATUS_ACTIVE)
    assert game.dynasty_hp == (82.0 if win else 79.0)
    assert game.dims["军备"] == (81.0 if win else 77.5)
    assert game.dims["民力"] == (50.0 if win else 48.5)
    assert "继续会剿" in result["text"] and "剿饷 55.0" in result["text"]
    assert len(game.event_happened) == 2
    frozen, calls = state(game), list(rng.calls)
    assert game.resolve_rebel_decision(token, "suppress") is None
    assert state(game) == frozen and rng.calls == calls


def test_suppress_does_not_invent_a_low_strength_battle(monkeypatch):
    game = DomainGame()
    rebel, general = prepare(game, strength=8.0, minli=60.0)
    rng = Rng([0.1], [0.0])
    monkeypatch.setattr(rebellion, "random", rng)
    game.gamemin_rebellion()
    result = game.resolve_rebel_decision(game.pending_rebel_decision["id"], "suppress")
    assert (rebel.strength, rebel.status, rebel.end_year) == (0, REBEL_STATUS_COLLAPSED, 40)
    assert general.merit == 0 and game._war_cost_this_year == 17.5
    assert "星散" in result["text"] and "剿饷 0.0" in result["text"]
    assert rng.calls == [("random", 0.1), ("uniform", -2.0, 3.0, 0.0)]


@pytest.mark.parametrize("token,choice,terminal", [
    ("stale", "amnesty", False), ("40:1", "cancel", False),
    ("40:1", "amnesty", True),
])
def test_invalid_stale_terminal_choices_are_noops(monkeypatch, token, choice, terminal):
    game = DomainGame()
    prepare(game)
    rng = Rng([0.1])
    monkeypatch.setattr(rebellion, "random", rng)
    game.gamemin_rebellion()
    game.dynasty_die = terminal
    before = state(game)
    assert game.resolve_rebel_decision(token, choice) is None
    assert state(game) == before and len(rng.calls) == 1


def legacy_evolve(game, rebel, rng):
    """试点前实际年度函数的规则顺序，独立保留作无题本路径的 RNG oracle。"""
    if game._rebel_scatter_if_exhausted(rebel):
        return
    minli, lizhi = game.get_dim("民力"), game.get_dim("吏治")
    if rebel.strength <= 25.0 and minli >= 45.0 and rng.random() < 0.25:
        pytest.fail("This oracle case must not enter the replaced amnesty branch")
    growth = max(0.0, (35.0 - minli) * 0.25) + rng.uniform(-2.0, 3.0)
    if lizhi < 35.0:
        growth += 2.0
    rebel.strength = max(0.0, min(120.0, rebel.strength + growth))
    if game._rebel_scatter_if_exhausted(rebel):
        return
    if (rebel.strength >= 100.0
            and (game.dynasty_hp <= 40.0 or rebel.strength >= 116.0)
            and rng.random() < 0.15):
        pytest.fail("No terminal draws selected for these oracle cases")
    if rebel.strength >= 30.0:
        game._rebel_campaign(rebel)
    elif minli >= 55.0:
        rebel.strength = max(0.0, rebel.strength - 8.0)
        game._rebel_scatter_if_exhausted(rebel)


@pytest.mark.parametrize("strength,minli,lizhi,probs,draws", [
    (0.0, 60, 60, [], []), (1.0, 44, 60, [], [-2.0]),
    (25.0, 50, 60, [0.9], [0.0]), (20.0, 60, 60, [0.9], [-1.0]),
    (28.0, 35, 60, [], [2.5, 20.0, 5.0, 23.0]),
    (40.0, 20, 20, [], [0.0, 0.0, 25.0]),
    (119.0, 60, 60, [0.9], [3.0, 0.0, 25.0]),
])
def test_no_decision_state_and_draw_order_match_pre_pilot(
    monkeypatch, strength, minli, lizhi, probs, draws,
):
    outcomes = []
    rng_state = random.getstate()
    for legacy in (True, False):
        random.setstate(rng_state)
        game = DomainGame()
        rebel, general = prepare(game, strength, minli, lizhi)
        rng = Rng(probs, draws)
        monkeypatch.setattr(rebellion, "random", rng)
        if legacy:
            legacy_evolve(game, rebel, rng)
        else:
            game.gamemin_rebellion()
        outcomes.append((vars(rebel).copy(), vars(general).copy(), state(game),
                         rng.calls, random.getstate()))
    # 领域实例在这里无引用对象；单独比较完整对象字段与状态字段。
    assert outcomes[0] == outcomes[1]


def test_pending_manual_json_roundtrip_and_settled_reload(monkeypatch, tmp_path):
    source = DomainGame()
    prepare(source)
    rng = Rng([0.1])
    monkeypatch.setattr(rebellion, "random", rng)
    source.gamemin_rebellion()
    path = tmp_path / "pending.json"
    before_rng = random.getstate()
    source.save_game_to_path(path)
    assert json.loads(path.read_text())["save_version"] == SAVE_VERSION
    restored = DomainGame()
    restored.load_game_from_path(path)
    assert random.getstate() == before_rng  # 存读不掷骰；实际批准仍沿用原史笔取词。
    assert restored.pending_rebel_decision == source.pending_rebel_decision
    assert restored.rebel_year_cursor == {"year": 40, "remaining": []}
    token = restored.pending_rebel_decision["id"]
    assert restored.resolve_rebel_decision(token, "amnesty")
    after_choice_rng = random.getstate()
    restored.gamemin_rebellion()  # 仅清空保存的剩余游标，不再演化刚处理之军。
    restored.save_game_to_path(path)
    restored.load_game_from_path(path)
    frozen = state(restored)
    assert restored.resolve_rebel_decision(token, "amnesty") is None
    assert state(restored) == frozen and random.getstate() == after_choice_rng
    assert rng.calls == [("random", 0.1)]


def test_old_save_missing_fields_replaces_live_pending_with_defaults(monkeypatch):
    game = DomainGame()
    prepare(game)
    payload = game.build_save_payload()
    payload["save_version"] = 1
    for name in ("pending_rebel_decision", "rebel_year_cursor", "annual_rebellion_year"):
        payload["attrs"].pop(name)
    monkeypatch.setattr(rebellion, "random", Rng([0.1]))
    game.gamemin_rebellion()
    game.apply_save_payload(payload)
    assert game.pending_rebel_decision is None
    assert game.rebel_year_cursor is None and game.annual_rebellion_year is None


@pytest.mark.parametrize("damage", ["year", "identity", "duplicate", "missing-army"])
def test_bad_pending_save_is_rejected_atomically(monkeypatch, damage):
    game = DomainGame()
    prepare(game)
    monkeypatch.setattr(rebellion, "random", Rng([0.1]))
    game.gamemin_rebellion()
    payload = game.build_save_payload()
    if damage == "year":
        payload["attrs"]["pending_rebel_decision"]["year"] = 39
    elif damage == "identity":
        payload["attrs"]["pending_rebel_decision"]["id"] = "40:2"
    elif damage == "duplicate":
        payload["attrs"]["rebel_year_cursor"]["remaining"] = [1]
    else:
        payload["attrs"]["rebel_year_cursor"]["remaining"] = [999]
    before = state(game)
    with pytest.raises(ValueError, match="义军|剿抚"):
        game.apply_save_payload(payload)
    assert state(game) == before


@pytest.fixture
def window(monkeypatch, tmp_path):
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    before_rng = random.getstate()
    random.seed(20261202)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setattr(QDialog, "exec", lambda self: 0)
    game = DynastyApp()
    game.dynasty, game.emperor, game.yearNumber = "唐", "李试帝", "贞观"
    game.gamestart()
    game.event_list = [{"event": "是岁无事。"}]
    game.show()
    try:
        yield game
    finally:
        game.timer.stop()
        game._close_rebel_decision_dialog()
        game.close()
        game.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        random.setstate(before_rng)


def annual_pending(game, monkeypatch, second=False, strength=25.0):
    rebel, general = prepare(game, strength)
    game.year = 39
    game.record_dynasty_hp_history()
    before = copy.deepcopy(game.dynasty_hp_history)
    if second:
        other = RebelArmy(2, "另一渠帅", 1, "山西", "均田免赋", 35)
        other.strength = 20.0
        game.rebels.append(other)
    original = game.gamemin_finance

    def finance(*args, **kwargs):
        original(*args, **kwargs)
        # 仅固定触发输入，先于此的实际领域阶段全部照常运行。
        game.dims["民力"] = 50.0
        game.dims["吏治"] = 60.0

    monkeypatch.setattr(game, "gamemin_finance", finance)
    rng = Rng([0.1, 0.1] if second else [0.1])
    monkeypatch.setattr(rebellion, "random", rng)
    calls = []
    for name in ("gamemin_foreign", "finish_fiscal_year", "gamemin_dimensions",
                 "record_dynasty_hp_history", "auto_save_after_year"):
        real = getattr(game, name)

        def observed(*args, _name=name, _real=real, **kwargs):
            calls.append((_name, game.year))
            return _real(*args, **kwargs)

        monkeypatch.setattr(game, name, observed)
    return rebel, general, rng, calls, before


@pytest.mark.parametrize("automatic", [False, True])
def test_annual_manual_and_auto_pause_then_resume_only_once(window, monkeypatch, automatic):
    rebel, _, rng, calls, history = annual_pending(window, monkeypatch)
    window.auto_run = automatic
    if automatic:
        window.timer.start(60000)
        window.auto_run_step()
    else:
        window.gamemin()
    assert window.year == 40 and window.annual_rebellion_year == 40
    assert window.pending_rebel_decision and not window.auto_run and not window.timer.isActive()
    assert window._fiscal_year_open and window.dynasty_hp_history == history
    assert calls == [] and not window.list_auto_saves()
    frozen = state(window)
    for action in (window.gamemin, window.auto_run_step, window.toggle_auto_run):
        action()
        assert window.year == 40 and calls == [] and state(window) == frozen
    dialog = window._rebel_decision_dialog
    dialog.amnesty_btn.click()
    assert rebel.status == REBEL_STATUS_AMNESTY
    assert window.year == 40 and window.annual_rebellion_year is None
    assert window.pending_rebel_decision is None and window.rebel_year_cursor is None
    assert not window.auto_run and not window.timer.isActive()
    assert not window._fiscal_year_open
    assert window.dynasty_hp_history[-1]["year"] == 40
    assert [name for name, year in calls] == [
        "gamemin_foreign", "finish_fiscal_year", "gamemin_dimensions",
        "record_dynasty_hp_history", "auto_save_after_year",
    ]
    assert len(window.list_auto_saves()) == 1
    frozen, calls_before = state(window), list(calls)
    dialog.amnesty_btn.click()
    dialog.choiceMade.emit("suppress")
    window.auto_run_step()  # 已停表后迟到的 timeout 不得偷进下一年。
    assert not window.resume_rebel_decision_year()
    assert state(window) == frozen and calls == calls_before and len(rng.calls) == 1
    assert "本年已续结" in window.statusBar().currentMessage()


@pytest.mark.parametrize("cancel", ["button", "close", "escape"])
def test_qt_prompt_two_options_cancel_reopen_is_readonly(window, monkeypatch, cancel):
    _, _, rng, calls, _ = annual_pending(window, monkeypatch)
    window.gamemin()
    dialog = window._rebel_decision_dialog
    assert dialog.isVisible()
    assert {button.text() for button in dialog.findChildren(QPushButton)} >= {"受抚", "继续会剿"}
    assert "可议受抚" in dialog.prompt.text()
    assert "待决暂停" in window.auto_run_btn.text()
    assert not window.rebel_decision_btn.isHidden() and window.rebel_decision_btn.isEnabled()
    before, before_rng = state(window), random.getstate()
    if cancel == "button":
        dialog.defer_btn.click()
    elif cancel == "close":
        dialog.close()
    else:
        event = QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier)
        QApplication.sendEvent(dialog, event)
    assert not dialog.isVisible()
    assert window.pending_rebel_decision is not None and calls == []
    window.rebel_decision_btn.click()
    assert dialog.isVisible()
    assert state(window) == before and random.getstate() == before_rng and len(rng.calls) == 1


def test_qt_unavailable_decision_is_hidden_and_noop(window):
    assert window.rebel_decision_btn.isHidden() and not window.rebel_decision_btn.isEnabled()
    before, before_rng = state(window), random.getstate()
    window.rebel_decision_btn.click()
    window.show_rebel_decision_dialog()
    assert getattr(window, "_rebel_decision_dialog", None) is None
    assert state(window) == before and random.getstate() == before_rng


def test_pending_search_and_dimension_chart_do_not_resolve_or_consume_rng(window, monkeypatch):
    _, _, rng, calls, _ = annual_pending(window, monkeypatch)
    window.gamemin()
    window._rebel_decision_dialog.close()
    before, before_rng = state(window), random.getstate()
    window.show_history_search_dialog()
    window.show_dimension_chart_dialog()
    assert state(window) == before and random.getstate() == before_rng
    assert calls == [] and len(rng.calls) == 1 and window.pending_rebel_decision


def test_two_pending_armies_resume_in_original_order(window, monkeypatch):
    _, _, rng, calls, _ = annual_pending(window, monkeypatch, second=True)
    window.gamemin()
    first = window._rebel_decision_dialog
    first.amnesty_btn.click()
    assert window.pending_rebel_decision["rebel_id"] == 2 and window.year == 40
    assert calls == [] and window._fiscal_year_open
    second = window._rebel_decision_dialog
    first.choiceMade.emit("suppress")
    assert window._rebel_decision_dialog is second
    second.amnesty_btn.click()
    assert [r.status for r in window.rebels] == [REBEL_STATUS_AMNESTY] * 2
    assert [name for name, _ in calls].count("record_dynasty_hp_history") == 1
    assert [name for name, _ in calls].count("auto_save_after_year") == 1
    assert len(rng.calls) == 2 and window.year == 40


def test_real_pending_load_displays_pauses_and_resumes_fiscal_once(window, monkeypatch, tmp_path):
    _, _, rng, calls, history = annual_pending(window, monkeypatch)
    window.gamemin()
    path = tmp_path / "pending-year.json"
    before_rng = random.getstate()
    window.save_game_to_path(path)
    old_dialog = window._rebel_decision_dialog
    window.auto_run = True
    window.timer.start(60000)
    window.load_game_from_path(path)
    assert random.getstate() == before_rng
    assert window.pending_rebel_decision and window.annual_rebellion_year == 40
    assert window.dynasty_hp_history == history and window._fiscal_year_open
    assert not window.auto_run and not window.timer.isActive()
    dialog = window._rebel_decision_dialog
    assert dialog is not old_dialog and dialog.isVisible()
    old_dialog.choiceMade.emit("amnesty")
    assert window.pending_rebel_decision
    assert not window.auto_save_after_year() and not window.list_auto_saves()
    calls.clear()
    dialog.amnesty_btn.click()
    assert window.year == 40 and not window._fiscal_year_open
    assert calls.count(("finish_fiscal_year", 40)) == 1
    assert calls.count(("record_dynasty_hp_history", 40)) == 1
    assert calls.count(("auto_save_after_year", 40)) == 1
    assert len(rng.calls) == 1
    saved = window.list_auto_saves()[0]["path"]
    window.load_game_from_path(saved)
    assert window.pending_rebel_decision is None and window.annual_rebellion_year is None
    before = state(window)
    assert not window.resume_rebel_decision_year()
    assert state(window) == before


def test_restart_invalidates_old_dialog_without_advancing(window, monkeypatch):
    annual_pending(window, monkeypatch)
    window.gamemin()
    old = window._rebel_decision_dialog
    window.dio2()
    assert window.pending_rebel_decision is None and window.annual_rebellion_year is None
    assert window.rebel_decision_btn.isHidden() and not old.isVisible()
    before = state(window)
    old.choiceMade.emit("amnesty")
    assert state(window) == before and not window.timer.isActive()


def test_terminal_rebel_after_pending_does_not_run_ordinary_tail(window, monkeypatch):
    _, _, _, calls, _ = annual_pending(window, monkeypatch)
    strong = RebelArmy(2, "破京渠帅", 8, "山西", "闯", 30)
    strong.strength = 120.0
    window.rebels.append(strong)
    rng = Rng([0.1, 0.0], [0.0])
    monkeypatch.setattr(rebellion, "random", rng)
    window.gamemin()
    assert calls == []
    window._rebel_decision_dialog.amnesty_btn.click()
    assert window.dynasty_die and not window.ongame and window.dynasty_hp == 0
    assert window.year == 40 and window.pending_rebel_decision is None
    assert [name for name, _ in calls] == ["finish_fiscal_year", "record_dynasty_hp_history"]
    assert window.dynasty_hp_history[-1]["hp"] == 0
    assert not window.list_auto_saves() and not window.timer.isActive()
    frozen = state(window)
    window.resume_rebel_decision_year()
    window.gamemin()
    assert state(window) == frozen


def test_resumed_year_keeps_autosave_failure_protection(window, monkeypatch, tmp_path):
    annual_pending(window, monkeypatch)
    auto_dir = tmp_path / "Dynasty" / "autosaves"
    auto_dir.mkdir(parents=True)
    prior = auto_dir / "dynasty-autosave-000030.json"
    prior.write_text('{"save_version":2,"attrs":{"year":30},"objs":[]}', encoding="utf-8")
    prior_bytes = prior.read_bytes()
    window.gamemin()

    def fail(*args, **kwargs):
        raise OSError("disk full during resumed year")

    monkeypatch.setattr(window, "save_game_to_path", fail)
    window._rebel_decision_dialog.amnesty_btn.click()
    assert window.year == 40 and window.pending_rebel_decision is None
    assert not window._fiscal_year_open and window.dynasty_hp_history[-1]["year"] == 40
    assert prior.read_bytes() == prior_bytes
    assert [entry["year"] for entry in window.list_auto_saves()] == [30]
    assert "自动存档失败" in window.statusBar().currentMessage()
