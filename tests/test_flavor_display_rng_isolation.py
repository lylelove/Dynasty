"""A26-F1: disposable display prose must not draw from simulation random.

The ten audit groups include the real dimension refresh and rivalry composer.
Qt integration uses real widgets/signals and a real modal detail event loop;
only a single-shot timer reads and closes the dialog. Annual simulation,
event selection, Minister construction and persistence are never substituted.
"""
import copy
import json
import os
import random

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer, Qt
from PySide6.QtWidgets import QApplication, QDialog, QLabel

from dynasty import flavor as fl
from dynasty.app import DynastyApp
from dynasty.mixins.dimensions import DimensionsMixin
from dynasty.mixins.events import EventsMixin
from dynasty.models import Minister
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


DISPLAY_GROUPS = (
    "person_kao", "jiaoyou", "update_dims_ui", "dim_bar_text",
    "court_summary_text", "local_summary_text", "military_summary_text",
    "fiscal_summary_text", "livelihood_summary_text", "liezhuan_comment",
)


class SelectionState(GameStateMixin, ResourcesMixin, EventsMixin, DimensionsMixin):
    """Real 77-template selector at the audit's fixed eligible state."""

    def __init__(self):
        self.init_game_state()
        self.dynasty_hp = 60.0
        self.dims = dict.fromkeys(fl.DIM_COMMENT_POOLS, 60.0)
        self.event_chain_flags = {}


def next_simulation():
    state = SelectionState()
    assert len(state.event_list) == 77
    state.event_id_chose()
    minister = Minister(70001, "测试官", -35, 0, "首辅")
    return state.event_id, copy.deepcopy(vars(minister)), random.getstate()


@pytest.fixture(autouse=True)
def preserve_rng():
    simulation = random.getstate()
    display = fl._display_random.getstate()
    try:
        yield
    finally:
        random.setstate(simulation)
        fl._display_random.setstate(display)


@pytest.fixture
def game():
    qt = QApplication.instance() or QApplication([])
    assert qt.platformName() == "offscreen"
    random.seed(26)
    window = DynastyApp()
    window.timer.stop()
    window.auto_run = False
    window.dynasty, window.emperor, window.yearNumber = "唐", "李先帝", "贞观"
    window.gamestart()
    # Exact rivalry evidence, with real living officials on both sides.
    minister, rival = window.ministers[:2]
    minister.ability, minister.personality = 8, ["耿直"]
    window.party_events.append({
        "time": window.era_time_now(), "year": window.year,
        "event": f"{minister.name}与{rival.name}互相弹劾。",
        "people": [{"id": m.id, "name": m.name} for m in (minister, rival)],
    })
    window.show()
    qt.processEvents()
    # Existing lazy UI indexes are not the subject of this regression. Warm
    # them on both sides so full save-payload equality compares like states
    # and does not mistake index creation for a simulation mutation.
    window._official_name_index()
    window._chronicle_year_lookup()
    try:
        yield window
    finally:
        for timer in window.findChildren(QTimer):
            timer.stop()
            assert not timer.isActive()
        for dialog in window.findChildren(QDialog):
            dialog.close()
        window.close()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def display(group, game):
    if group == "jiaoyou":
        return game._jiaoyou_label(game.ministers[0])
    if group == "update_dims_ui":
        game.update_dims_ui()
        return "\n".join([
            *(label.text() for label in game.dim_value_labels.values()),
            game.treasury_label.text(), game.livelihood_label.text(),
        ])
    calls = {
        "person_kao": lambda: fl.person_kao(8, 5, 8, personality=["耿直"]),
        "dim_bar_text": lambda: fl.dim_bar_text("民力", 60, 60),
        "court_summary_text": lambda: fl.court_summary_text("王某", 3, 4, 0, 1),
        "local_summary_text": lambda: fl.local_summary_text(60),
        "military_summary_text": lambda: fl.military_summary_text(3, 0, 60),
        "fiscal_summary_text": lambda: fl.fiscal_summary_text(10, 8, 500),
        "livelihood_summary_text": lambda: fl.livelihood_summary_text(60, 60),
        "liezhuan_comment": lambda: fl.liezhuan_comment(5),
    }
    return calls[group]()


@pytest.mark.parametrize("seed", [0, 26, 20261201])
@pytest.mark.parametrize("group", DISPLAY_GROUPS)
def test_each_display_group_preserves_rng_and_real_future(game, seed, group):
    random.seed(seed)
    initial = random.getstate()
    baseline = next_simulation()
    random.setstate(initial)
    text = display(group, game)
    assert isinstance(text, str) and text
    assert random.getstate() == initial, group
    actual = next_simulation()
    # Includes ability, death_age, ambition, integrity, personality, zi, all
    # other constructed fields and the exact post-simulation RNG state.
    assert actual == baseline, group
    if seed == 26:
        assert baseline[0] == 49
        assert baseline[1]["ability"] == 5


def test_no_display_control_leaves_rng_and_real_future_unchanged():
    random.seed(26)
    initial = random.getstate()
    # Deliberately no display call between capture and comparison.
    assert random.getstate() == initial
    baseline = next_simulation()
    random.setstate(initial)
    assert random.getstate() == initial
    assert next_simulation() == baseline


@pytest.mark.parametrize("group", DISPLAY_GROUPS)
def test_repeated_same_input_remains_disposable_and_variable(game, monkeypatch, group):
    # Seed only the independent display source to avoid probabilistic tests.
    monkeypatch.setattr(fl, "_display_random", random.Random(2601))
    before = random.getstate()
    texts = [display(group, game) for _ in range(32)]
    assert all(isinstance(text, str) and text.strip() for text in texts)
    assert len(set(texts)) > 1
    assert random.getstate() == before


@pytest.mark.parametrize("args,kwargs,pool", [
    ((8,), {"military": True}, fl.KAO_MILITARY_TOP),
    ((6,), {"personality": ["阴鸷"]}, fl.KAO_YINZHI),
    ((8, 5, 8), {"personality": ["耿直"]}, fl.KAO_GENGZHI),
    ((8, 5, 2), {}, fl.KAO_ABILITY_TOP_BAD),
    ((8,), {}, fl.KAO_ABILITY_TOP),
    ((6, 8), {}, fl.KAO_AMBITIOUS),
    ((5, 5, 8), {}, fl.KAO_INTEGRITY_TOP),
    ((6,), {}, fl.KAO_ABILITY_MID),
    ((3, 5, 2), {}, fl.KAO_INTEGRITY_LOW),
    ((4,), {}, fl.KAO_STEADY),
    ((2,), {}, fl.KAO_PLAIN),
])
def test_all_person_kao_branches_keep_pool_and_input(args, kwargs, pool):
    frozen = copy.deepcopy((args, kwargs))
    before = random.getstate()
    assert all(fl.person_kao(*args, **kwargs) in pool for _ in range(16))
    assert (args, kwargs) == frozen
    assert random.getstate() == before


@pytest.mark.parametrize("name", fl.DIM_COMMENT_POOLS)
@pytest.mark.parametrize("value,band", [(80, "殷"), (60, "平"), (40, "耗"), (20, "敝")])
def test_all_dimension_bands(name, value, band):
    before = random.getstate()
    assert fl.dim_comment(name, value) in fl.DIM_COMMENT_POOLS[name][band]
    assert random.getstate() == before


@pytest.mark.parametrize("value,band", [(80, "丰"), (60, "平"), (40, "苦"), (20, "乱")])
def test_all_livelihood_bands(value, band):
    before = random.getstate()
    assert fl.minyao_text(value) in fl.MINYAO_BY_BAND[band]
    assert fl.rice_price_text(value)
    assert fl.livelihood_summary_text(value, value).endswith(tuple(fl.MINYAO_BY_BAND[band]))
    assert random.getstate() == before


@pytest.mark.parametrize("call", [
    lambda: fl.court_summary_text("王某", 0, 2, 3, 0),
    lambda: fl.court_summary_text("", 0, 0, 1, 0),
    lambda: fl.military_summary_text(0, 2, 20),
    *(lambda cash=cash: fl.fiscal_summary_text(10, 8, cash, True, True)
      for cash in (900, 600, 300, 100, 0)),
    lambda: fl.liezhuan_comment(disgraced=True),
    lambda: fl.liezhuan_comment(merit=8),
    lambda: fl.liezhuan_comment(shihao="文正"),
    lambda: fl.liezhuan_comment(military=True),
])
def test_other_display_branches_preserve_simulation_rng(call):
    before = random.getstate()
    assert call()
    assert random.getstate() == before


def test_empty_display_fallbacks_do_not_consume_simulation_rng():
    before = random.getstate()
    assert fl.dim_comment("未知", 60) == fl.jiaoyou_jibe("") == ""
    assert fl._display_pick() == ""
    assert random.getstate() == before


@pytest.mark.parametrize("call", [
    lambda: fl.pick("甲", "乙"), lambda: fl.roll_personality("civil"),
    fl.roll_zi, fl.roll_hao, fl.roll_emperor_traits, fl.roll_founding_origin,
])
def test_shared_pick_and_lifetime_rolls_still_consume_simulation_rng(call):
    random.seed(26)
    before = random.getstate()
    display_before = fl._display_random.getstate()
    assert call()
    assert random.getstate() != before
    assert fl._display_random.getstate() == display_before


def payload(game):
    result = game.build_save_payload()
    result.pop("saved_at", None)
    return result


def browse_detail(game):
    seen = []

    def read_and_close():
        dialog = QApplication.activeModalWidget()
        if isinstance(dialog, QDialog):
            seen.append((dialog.windowTitle(), dialog.isVisible(),
                         [label.text() for label in dialog.findChildren(QLabel)]))
            dialog.accept()

    # Real table click -> real dialog construction -> real QDialog.exec.
    game.update_court_ui()
    mid = game.ministers[0].id
    row = next(row for row in range(game.court_table.rowCount())
               if game.court_table.item(row, 1).data(Qt.UserRole) == mid)
    QTimer.singleShot(0, read_and_close)
    game.court_table.cellClicked.emit(row, 1)
    assert len(seen) == 1 and seen[0][1]
    assert seen[0][0] == f"朝臣 · {game.ministers[0].name}"
    assert fl.KAO_LABEL in seen[0][2] and "交游:" in seen[0][2]
    assert any(game.ministers[1].name in text for text in seen[0][2])


def browse_tabs(game):
    changed = []
    game.tabs.currentChanged.connect(changed.append)
    try:
        for index in (5, 7, 8, 6, 9, 3, 4, 0):
            game.tabs.setCurrentIndex(index)
        assert changed == [5, 7, 8, 6, 9, 3, 4, 0]
        assert game.court_summary_label.text()
        assert game.local_summary_label.text()
        assert game.military_summary_label.text()
    finally:
        game.tabs.currentChanged.disconnect(changed.append)


@pytest.mark.parametrize("browse", [browse_detail, browse_tabs])
def test_real_offscreen_browsing_preserves_next_full_gamemin(game, browse):
    saved = copy.deepcopy(payload(game))
    random.seed(26)
    initial = random.getstate()
    game.gamemin()
    assert game.ongame and not game.dynasty_die
    baseline, baseline_rng = payload(game), random.getstate()
    game.apply_save_payload(copy.deepcopy(saved))
    random.setstate(initial)
    browse(game)
    assert random.getstate() == initial
    game.gamemin()
    assert payload(game) == baseline
    assert random.getstate() == baseline_rng


def test_display_and_real_save_roundtrip_do_not_rewrite_history_or_add_rng_fields(game, tmp_path):
    before = copy.deepcopy(payload(game))
    history = copy.deepcopy(game.event_happened)
    initial_rng = random.getstate()
    for group in DISPLAY_GROUPS:
        assert display(group, game)
    assert game._compose_liezhuan(game.ministers[0])[1]
    assert game.event_happened == history
    assert random.getstate() == initial_rng
    assert payload(game) == before
    path = tmp_path / "display-isolation.json"
    game.save_game_to_path(path)
    written = json.loads(path.read_text(encoding="utf-8"))
    written.pop("saved_at")
    assert written == before
    assert not any("display_random" in key for key in written["attrs"])
    baseline = next_simulation()
    random.setstate(initial_rng)
    game.load_game_from_path(path)
    game.update_ui()
    # The real file loader deliberately invalidates this existing UI index.
    # Rebuild it exactly as before saving before comparing the whole payload.
    game._official_name_index()
    assert random.getstate() == initial_rng
    assert payload(game) == before
    assert game.event_happened == history
    assert next_simulation() == baseline
