"""Interactive, read-only administrative details for the schematic map."""

import random
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt, QPoint, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog

from dynasty.map_chart import ProvinceMapDialog, ProvinceMapWidget
from dynasty.mixins.local_gov import REGION_FU


def _app():
    return QApplication.instance() or QApplication([])


def _administration():
    return {
        "浙江": {
            "prefectures": list(REGION_FU["浙江"]),
            "officials": [
                {"title": "浙江巡抚", "name": "张清", "rank": "差衔（例兼右佥都御史，正四品）"},
                {"title": "浙江布政使", "vacant": True, "rank": "从二品"},
                {"title": "浙江按察使", "unknown": True, "rank": "正三品"},
            ],
        },
    }


def test_administrative_details_show_names_counts_vacancies_and_missing_officials():
    _app()
    dialog = ProvinceMapDialog(
        [{"time": "三年", "event": "浙江大旱，杭州府开仓赈济。"}], [],
        administration=_administration(),
    )
    try:
        dialog.set_view_mode("administrative")
        dialog.map_widget.set_selected_province("浙江")
        text = dialog.detail_text.toPlainText()
        assert "浙江" == dialog.detail_title.text()
        assert "所属府 11 处" in dialog.detail_heading.text()
        assert "杭州府" in text and "温州府" in text
        assert "浙江巡抚：张清" in text
        assert "正四品" in text
        assert "浙江布政使：空缺" in text
        assert "浙江按察使：姓名不详（官员档案缺失）" in text
        assert "浙江大旱" in text
        assert "图例：" in text
    finally:
        dialog.close()


def test_map_selection_search_and_mode_switch_update_persistent_details():
    qt = _app()
    signals = [
        {"time": "五年", "event": "山西地震，城郭多圮。"},
        *({"time": f"{year}年", "event": "浙江海寇扰境，沿海州县修葺城垣并备舟师，闻警而严守海防。" * 4}
          for year in range(6, 26)),
    ]
    dialog = ProvinceMapDialog(
        signals, [{"region": "山西", "status": "猖獗", "leader_name": "李某"}],
        wokou_active=True, steppe_khan="北部诸部", steppe_strength=60,
        administration=_administration(),
    )
    try:
        dialog.show()
        qt.processEvents()
        map_widget = dialog.map_widget
        map_widget.repaint()
        qt.processEvents()
        rect = map_widget._cell_rects["山西"]
        point = QPoint(round(rect.center().x()), round(rect.center().y()))
        QTest.mouseClick(map_widget, Qt.LeftButton, pos=point)
        qt.processEvents()
        assert map_widget.selected_province == "山西"
        assert dialog.detail_title.text() == "山西"
        assert "流寇：李某" in dialog.detail_heading.text()
        assert "地震" in dialog.detail_text.toPlainText()
        assert "北疆警讯" in dialog.detail_heading.text()

        dialog.search_input.setText("杭州府")
        QTest.keyClick(dialog.search_input, Qt.Key_Return)
        qt.processEvents()
        assert dialog.isVisible()
        assert map_widget.selected_province == "浙江"
        assert dialog.detail_title.text() == "浙江"
        assert "海疆警讯" in dialog.detail_heading.text()
        assert dialog.detail_text.verticalScrollBar().maximum() > 0

        map_widget.setFocus()
        QTest.keyClick(map_widget, Qt.Key_Left)
        qt.processEvents()
        assert map_widget.selected_province == "江西"
        map_widget.set_selected_province("浙江")
        dialog.admin_button.click()
        qt.processEvents()
        assert map_widget.view_mode == "administrative"
        assert dialog.admin_button.isChecked()
        assert "所属府 11 处" in dialog.detail_heading.text()
        assert "浙江布政使：空缺" in dialog.detail_text.toPlainText()
        assert dialog.search_input.isEnabled()
        dialog.resize(760, 520)
        qt.processEvents()
        assert dialog.map_widget.width() >= 500
        assert dialog.detail_text.isVisible()
    finally:
        dialog.close()
        qt.processEvents()


def test_map_construction_and_selection_accept_empty_administration():
    _app()
    dialog = ProvinceMapDialog([], [], administration=None)
    try:
        assert dialog.map_widget.set_selected_province("不存在") is False
        assert dialog.map_widget.set_selected_province("河南") is True
        dialog.set_view_mode("administrative")
        assert "所属府与官员快照未提供" in dialog.detail_heading.text()
        assert "暂无府名资料" in dialog.detail_text.toPlainText()
        assert "暂无官员席位快照" in dialog.detail_text.toPlainText()
        assert "暂无相关纪事" in dialog.detail_text.toPlainText()
    finally:
        dialog.close()


def test_repeated_prefecture_search_requires_and_accepts_region_qualification():
    _app()
    dialog = ProvinceMapDialog([], [], administration={
        "南京": {"prefectures": ["太平府"]},
        "广西": {"prefectures": ["太平府"]},
    })
    try:
        dialog.search_input.setText("太平府")
        assert dialog.locate_query() is False
        assert "南京、广西" in dialog.search_input.toolTip()
        assert dialog.map_widget.selected_province == "京师"

        dialog.search_input.setText("广西 太平府")
        assert dialog.locate_query() is True
        assert dialog.map_widget.selected_province == "广西"
    finally:
        dialog.close()


def test_app_passes_a_detached_read_only_snapshot_without_advancing_simulation(monkeypatch):
    qt = _app()
    from dynasty.app import DynastyApp

    game = DynastyApp()
    game.timer.stop()
    game.year = 73
    game.event_happened = [{"event": "国史起笔"},
                           {"time": "七十三年", "event": "浙江海疆戒严。"}]
    game.local_officials = [SimpleNamespace(id=41, name="顾守成")]
    game.local_posts = {
        ("浙江", "巡抚", 0): 41,
        ("浙江", "布政使", 0): 987654,
    }
    game.rebels = [SimpleNamespace(region="浙江", status="猖獗", leader_name="陈某")]
    captured = []
    monkeypatch.setattr(ProvinceMapDialog, "exec", lambda self: captured.append(self) or 0)
    random_before = random.getstate()
    original_event = game.event_happened[-1].copy()
    try:
        game.show_province_map_dialog()
        assert random.getstate() == random_before
        assert game.year == 73
        assert game.event_happened[-1] == original_event
        assert len(captured) == 1
        dialog = captured[0]
        dialog.map_widget.set_selected_province("浙江")
        dialog.set_view_mode("administrative")
        assert "浙江巡抚：顾守成" in dialog.detail_text.toPlainText()
        assert "浙江布政使：姓名不详（官员档案缺失）" in dialog.detail_text.toPlainText()
        assert "浙江海疆戒严" in dialog.detail_text.toPlainText()
        dialog.set_view_mode("situation")
        assert "流寇：陈某" in dialog.detail_heading.text()
    finally:
        for dialog in captured:
            dialog.close()
        game.close()
        game.deleteLater()
        qt.processEvents()


def _auto_running_game():
    from dynasty.app import DynastyApp

    game = DynastyApp()
    game.timer.stop()
    game.auto_run = True
    game.ongame = True
    game.dynasty_die = False
    game.year = 73
    game.dims = {"民力": 60, "吏治": 60, "军备": 60, "财赋": 60}
    game.event_happened = [{"event": "国史起笔"}]
    game.rebels = []

    def advance_simulation():
        game.year += 1
        game.dims["民力"] -= 1
        game.event_happened.append({"time": "七十四年", "event": "计时器推进"})
        random.random()

    game.gamemin = advance_simulation
    # A single timer tick, if it leaks into the modal loop, won't repeat.
    game.auto_run_interval = lambda: 100000
    return game


def _save_state(game):
    payload = game.build_save_payload(sync_derived=False)
    return payload["attrs"], payload["objs"]


def test_map_dialog_pauses_active_timer_and_restores_it_without_advancing(monkeypatch):
    qt = _app()
    from dynasty.map_chart import ProvinceMapDialog

    game = _auto_running_game()
    before_save = _save_state(game)
    before_rng = random.getstate()
    during = {}
    real_exec = QDialog.exec

    def modal_exec(dialog):
        during["active_on_entry"] = game.timer.isActive()

        def inspect_and_close():
            during["active_during_modal"] = game.timer.isActive()
            during["year"] = game.year
            during["save"] = _save_state(game)
            during["rng"] = random.getstate()
            dialog.accept()

        # Run a real nested Qt modal loop briefly, allowing a leaked 1ms
        # timer to fire deterministically without using a sleep.
        QTimer.singleShot(10, inspect_and_close)
        return real_exec(dialog)

    monkeypatch.setattr(ProvinceMapDialog, "exec", modal_exec)
    try:
        game.timer.start(1)
        assert game.timer.isActive()
        game.show_province_map_dialog()

        assert during["active_on_entry"] is False
        assert during["active_during_modal"] is False
        assert during["year"] == 73
        assert during["save"] == before_save
        assert during["rng"] == before_rng
        assert _save_state(game) == before_save
        assert random.getstate() == before_rng
        assert game.timer.isActive()
    finally:
        game.timer.stop()
        game.close()
        game.deleteLater()
        qt.processEvents()


def test_map_dialog_keeps_an_inactive_timer_inactive(monkeypatch):
    qt = _app()
    from dynasty.map_chart import ProvinceMapDialog

    game = _auto_running_game()
    game.auto_run = False
    before_save = _save_state(game)
    before_rng = random.getstate()
    seen = []
    monkeypatch.setattr(
        ProvinceMapDialog, "exec",
        lambda dialog: seen.append(game.timer.isActive()) or 0,
    )
    try:
        game.show_province_map_dialog()
        assert seen == [False]
        assert not game.timer.isActive()
        assert game.year == 73
        assert _save_state(game) == before_save
        assert random.getstate() == before_rng
    finally:
        game.timer.stop()
        game.close()
        game.deleteLater()
        qt.processEvents()


def test_map_dialog_restores_active_timer_if_exec_raises(monkeypatch):
    qt = _app()
    from dynasty.map_chart import ProvinceMapDialog

    game = _auto_running_game()

    def fail_exec(_dialog):
        assert not game.timer.isActive()
        raise RuntimeError("modal failed")

    monkeypatch.setattr(ProvinceMapDialog, "exec", fail_exec)
    try:
        game.timer.start(100000)
        with pytest.raises(RuntimeError, match="modal failed"):
            game.show_province_map_dialog()
        assert game.timer.isActive()
    finally:
        game.timer.stop()
        game.close()
        game.deleteLater()
        qt.processEvents()
