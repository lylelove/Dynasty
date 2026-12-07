"""Annual trend baselines through real offscreen Qt orchestration and labels.

Only unrelated annual domains are isolated in prepare_year. Event dispatch,
finance, year-end dimensions, update_ui and QLabel/QProgressBar stay real.
No screenshots, shared save files, modal loops or automatic stepping are used.
"""
import copy
import json
import os
import random
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QLabel

from dynasty.app import DynastyApp
from dynasty.mixins import events, foreign
from dynasty.mixins.dimensions import DIM_NAMES
from dynasty.mixins.military import POST_ZONGBING


@pytest.fixture
def game(monkeypatch):
    qt = QApplication.instance() or QApplication([])
    assert qt.platformName() == "offscreen"
    state = random.getstate()
    random.seed(20261201)

    def no_loop(*args, **kwargs):
        pytest.fail("No modal/main event loop is allowed in trend regressions")

    monkeypatch.setattr(QApplication, "exec", no_loop)
    monkeypatch.setattr(QDialog, "exec", no_loop)
    window = DynastyApp()
    window.timer.stop()
    window.auto_run = False
    window.dynasty, window.emperor, window.yearNumber = "唐", "李先帝", "贞观"
    window.gamestart()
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
    """Isolate unrelated domains, never substitute orchestration or trend UI."""
    for method in (
        "gamemin_family_aging_death", "gamemin_emperor", "gamemin_dynasty",
        "gamemin_family_marriage_birth", "update_crown_prince",
        "gamemin_family_shihao_titles", "_clan_politics", "gamemin_party",
        "gamemin_court", "gamemin_exam", "gamemin_local_gov", "gamemin_military",
        "gamemin_eunuch", "gamemin_harem", "gamemin_rebellion", "gamemin_foreign",
        "gamemin_omen", "prune_unimportant_people",
    ):
        monkeypatch.setattr(game, method, lambda: None)
    monkeypatch.setattr(game, "emperor_traits", lambda: [])
    monkeypatch.setattr(game, "try_offer_zunhao", lambda: "")
    monkeypatch.setattr(events.nh, "should_gaiyuan", lambda *args, **kwargs: False)
    game.year = game.dynasty_age = 10
    game.dynasty_hp = 80.0
    game.treasury = 100.0
    game.amuse = game.hardworking = 50
    game.dims = dict.fromkeys(DIM_NAMES, 60.0)
    game.sync_caifu_from_treasury()
    founder = game.get_person_by_id(game.current_emperor_pid)
    founder.title_rank, founder.traits = 0, []
    game.people = [founder]
    game.rebuild_people_index()
    game.ministers, game.local_officials, game.military_officials = [], [], []
    game.military_posts = {}
    game._extra_tax_active = game.mine_tax_active = game.wokou_active = False
    game.steppe_khan = game.steppe_heqin_khan = ""
    game.steppe_strength = 50.0
    game.steppe_unify_not_before = 10000
    select_event(game, monkeypatch, None)


def select_event(game, monkeypatch, prefix):
    index = (next(i for i, event in enumerate(game.event_list)
                  if event["event"].startswith(prefix)) if prefix else 0)
    monkeypatch.setattr(game, "event_id_chose", lambda: setattr(game, "event_id", index))


def arrow(game, name):
    label = game.dim_value_labels[name]
    assert isinstance(label, QLabel)
    text = label.text().split("　")[0]
    assert game.dim_bars[name].value() == round(game.get_dim(name))
    assert text.startswith(f"{game.get_dim(name):.0f} · ")
    return text[-1]


def assert_refresh_stable(game, expected):
    baseline, values = dict(game.dims_year_start), dict(game.dims)
    history = copy.deepcopy(game.dynasty_hp_history)
    accounts = (game.treasury, game.last_fiscal_income, game.last_fiscal_expense,
                game.last_fiscal_net, game._war_cost_this_year)
    for refresh in (game.update_dims_ui, game.update_ui, game.update_ui):
        refresh()
        assert {name: arrow(game, name) for name in expected} == expected
        assert game.dims_year_start == baseline and game.dims == values
        assert game.dynasty_hp_history == history
        assert accounts == (game.treasury, game.last_fiscal_income, game.last_fiscal_expense,
                            game.last_fiscal_net, game._war_cost_this_year)


@pytest.mark.parametrize("event,name,value,direction", [
    ("黄河决堤", "民力", 52.64, "↓"),
    ("风调雨顺", "民力", 63.68, "↑"),
    ("边关大捷", "军备", 64.6, "↑"),
    ("外敌入侵", "军备", 54.48, "↓"),
    ("御史台纠弹", "吏治", 62.76, "↑"),
    ("宦官专权", "吏治", 56.32, "↓"),
    (None, "民力", 60.0, "→"),
])
def test_real_annual_event_and_labels(game, monkeypatch, event, name, value, direction):
    prepare_year(game, monkeypatch)
    select_event(game, monkeypatch, event)
    before = dict(game.dims)
    game.gamemin()
    assert game.ongame and not game.dynasty_die
    assert game.get_dim(name) == pytest.approx(value)
    # Assert actual label first: without the fix the non-flat cases show →.
    assert arrow(game, name) == direction
    assert game.dims_year_start == before
    assert game.dims_year_start is not game.dims
    assert game.dims_prev == game.dims  # Preserve existing final-snapshot consumers.
    assert game.get_dim("财赋") == pytest.approx(20 + game.treasury / 8)
    assert_refresh_stable(game, {name: direction})
    print(json.dumps({"case": event or "quiet", "year": game.year,
                      "baseline": before, "final": game.dims,
                      "label": game.dim_value_labels[name].text()}, ensure_ascii=False))


def test_two_years_compare_to_previous_final_not_final_drift(game, monkeypatch):
    prepare_year(game, monkeypatch)
    select_event(game, monkeypatch, "黄河决堤")
    initial = dict(game.dims)
    game.gamemin()
    # Flood -8, reversion +0.64: a drift-only comparison would wrongly show →.
    assert arrow(game, "民力") == "↓"
    assert game.dims_year_start == initial
    assert_refresh_stable(game, {"民力": "↓", "吏治": "→", "军备": "→", "财赋": "↑"})
    first_final = dict(game.dims)
    first_history = copy.deepcopy(game.dynasty_hp_history)
    select_event(game, monkeypatch, "风调雨顺")
    game.gamemin()
    assert game.year == 12
    assert game.dims_year_start == first_final
    assert game.get_dim("民力") == pytest.approx(56.9088)
    # Still below the opening 60: a never-advanced baseline would wrongly show ↓.
    assert arrow(game, "民力") == "↑"
    assert game.dynasty_hp_history[:-1] == first_history
    assert_refresh_stable(game, {"民力": "↑", "吏治": "→", "军备": "→", "财赋": "↑"})


def test_real_finance_input_before_drift_is_included(game, monkeypatch):
    prepare_year(game, monkeypatch)
    game.mine_tax_active = True
    game.gamemin()
    # Real mine-tax phase: 民力 -2, 吏治 -1; neutral final reversion is +0.16/+0.08.
    assert game.get_dim("民力") == pytest.approx(58.16)
    assert game.get_dim("吏治") == pytest.approx(59.08)
    assert game.treasury == 560.0
    assert game.get_dim("财赋") == 90.0
    assert_refresh_stable(game, {"民力": "↓", "吏治": "→", "军备": "→", "财赋": "↑"})


def test_real_war_and_final_cash_use_same_pre_year_baseline(game, monkeypatch):
    prepare_year(game, monkeypatch)
    game.dims["军备"] = 40.0
    before = dict(game.dims)
    monkeypatch.setattr(game, "gamemin_foreign", DynastyApp.gamemin_foreign.__get__(game))
    monkeypatch.setattr(foreign, "random", SimpleNamespace(
        random=lambda: 0.0, uniform=lambda low, high: 0.0,
        choice=random.Random(22).choice,
    ))
    game.gamemin()
    assert game.treasury == 450.0 and game.last_fiscal_expense == 30.0
    assert game.get_dim("财赋") == 76.25  # Not the earlier finance-stage 82.5.
    assert game.get_dim("军备") == pytest.approx(40.22)
    assert game.get_dim("民力") == pytest.approx(58.62)
    assert game.dims_year_start == before
    assert_refresh_stable(game, {"民力": "↓", "军备": "→", "财赋": "↑"})


def test_real_year_end_reversion_and_system_drift_are_included(game, monkeypatch):
    prepare_year(game, monkeypatch)
    game.dims.update({"民力": 80.0, "吏治": 40.0})
    # A real vacant general slot adds -0.8 drift; ongoing wokou adds -0.5.
    game.military_posts = {("辽东", POST_ZONGBING, 0): None}
    game.wokou_active = True
    game.gamemin()
    assert game.get_dim("民力") == pytest.approx(78.4)
    assert game.get_dim("吏治") == pytest.approx(41.6)
    assert game.get_dim("军备") == pytest.approx(58.7)
    assert_refresh_stable(game, {"民力": "↓", "吏治": "↑", "军备": "↓", "财赋": "↑"})


def test_real_fiscal_deficit_can_lower_caifu(game, monkeypatch):
    prepare_year(game, monkeypatch)
    # Synthetic large garrison state, with real pay/income/projection formulas.
    game.military_posts = {(f"测试镇{i}", POST_ZONGBING, 0): None for i in range(120)}
    game.gamemin()
    assert (game.last_fiscal_income, game.last_fiscal_expense) == (400.0, 480.0)
    assert game.treasury == 20.0 and game.get_dim("财赋") == 22.5
    assert_refresh_stable(game, {"财赋": "↓"})


def test_annual_baseline_does_not_cross_synchronous_terminal_restart(game, monkeypatch):
    prepare_year(game, monkeypatch)
    game.year = 0
    new_history = []
    monkeypatch.setattr(game, "gamemin_foreign", lambda: game._dynasty_collapse("边衅"))

    def restart(dialog):
        assert dialog is game.end_game_dialog
        assert game.dims_year_start
        game.dio2()
        game.dynasty, game.emperor, game.yearNumber = "宋", "赵新帝", "建隆"
        game.gamestart()
        assert game.dims_year_start == {}
        new_history.extend(copy.deepcopy(game.dynasty_hp_history))
        return 0

    monkeypatch.setattr(QDialog, "exec", restart)
    game.gamemin()
    assert game.dims_year_start == {}
    assert game.dynasty_hp_history == new_history
    assert_refresh_stable(game, dict.fromkeys(DIM_NAMES, "→"))


@pytest.mark.parametrize("delta,direction", [
    (-1.01, "↓"), (-1.0, "→"), (0.0, "→"), (1.0, "→"), (1.01, "↑"),
])
def test_real_labels_preserve_strict_one_point_threshold(game, delta, direction):
    # Synthetic exact-value UI probe, not an annual simulation.
    game.dims_year_start = dict.fromkeys(DIM_NAMES, 60.0)
    game.dims = dict.fromkeys(DIM_NAMES, 60.0 + delta)
    assert_refresh_stable(game, dict.fromkeys(DIM_NAMES, direction))


def test_opening_restart_and_missing_legacy_baseline_are_neutral(game, monkeypatch):
    assert game.year == 0
    assert game.dims_year_start == {}
    assert_refresh_stable(game, dict.fromkeys(DIM_NAMES, "→"))
    prepare_year(game, monkeypatch)
    select_event(game, monkeypatch, "黄河决堤")
    game.gamemin()
    payload = json.loads(json.dumps(game.build_save_payload()))
    payload["attrs"].pop("dims_year_start")
    # Unreliable legacy snapshot and rounded history must never be guessed from.
    payload["attrs"]["dims_prev"] = dict.fromkeys(DIM_NAMES, 99.0)
    history, values = copy.deepcopy(game.dynasty_hp_history), dict(game.dims)
    game.apply_save_payload(payload)
    assert game.dims_year_start == {}
    assert game.dims == values and game.dynasty_hp_history == history
    assert_refresh_stable(game, dict.fromkeys(DIM_NAMES, "→"))
    select_event(game, monkeypatch, "风调雨顺")
    game.gamemin()
    assert game.dims_year_start == values
    assert arrow(game, "民力") == "↑"
    game.dio2()
    assert game.dims_year_start == {}
    game.dynasty, game.emperor, game.yearNumber = "宋", "赵新帝", "建隆"
    game.gamestart()
    assert game.year == 0
    assert_refresh_stable(game, dict.fromkeys(DIM_NAMES, "→"))


def test_saved_baseline_survives_real_json_io_and_next_year(game, monkeypatch, tmp_path):
    prepare_year(game, monkeypatch)
    select_event(game, monkeypatch, "黄河决堤")
    game.gamemin()
    expected = {name: arrow(game, name) for name in DIM_NAMES}
    baseline, final = dict(game.dims_year_start), dict(game.dims)
    path = tmp_path / "dimension-trends.json"
    payload = game.save_game_to_path(path)
    assert payload["attrs"]["dims_year_start"] == baseline
    assert json.loads(path.read_text(encoding="utf-8")) == payload
    game.dio2()
    game.load_game_from_path(path)
    assert game.dims_year_start == baseline and game.dims == final
    assert_refresh_stable(game, expected)
    select_event(game, monkeypatch, "风调雨顺")
    game.gamemin()
    assert game.dims_year_start == final
    assert_refresh_stable(game, {"民力": "↑"})
