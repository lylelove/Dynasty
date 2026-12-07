"""国势四维历史曲线的数据适配与离屏 UI 回归。"""

import copy
import math
import os
import random

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QMouseEvent, QPainter, QPixmap
from PySide6.QtWidgets import QApplication

from dynasty.app import DynastyApp
from dynasty.fortune_chart import (
    DIMENSION_NAMES,
    DimensionChartDialog,
    DimensionChartWidget,
    build_dimension_series,
)


def test_dimension_adapter_sorts_deduplicates_and_keeps_missing_as_gaps():
    history = [
        {"year": 3, "dims": {"民力": 30, "吏治": float("nan"), "财赋": 90}},
        {"year": 1, "dims": {"民力": 10, "吏治": 20, "军备": 30, "财赋": 40}},
        # Same year: the final snapshot is authoritative, including its gaps.
        {"year": 3, "dims": {"民力": 31, "军备": 70}},
        {"year": "坏年", "dims": {"民力": 99}},
        {"year": 2, "dims": {"民力": True, "吏治": 50, "军备": None}},
        {"year": 4, "dims": {"民力": 40, "吏治": 60, "军备": 80,
                              "财赋": 1000}},
        "旧档损坏记录",
    ]
    result = build_dimension_series(history)
    assert result["years"] == [1, 2, 3, 4]
    assert result["民力"] == [10.0, None, 31.0, 40.0]
    assert result["吏治"] == [20.0, 50.0, None, 60.0]
    assert result["军备"] == [30.0, None, 70.0, 80.0]
    assert result["财赋"] == [40.0, None, None, None]
    assert all(value is None or math.isfinite(value)
               for name in DIMENSION_NAMES for value in result[name])


def test_adapter_filters_bad_years_and_values_without_mutating_or_filling_history():
    history = [
        {"year": 5, "dims": {"民力": 0, "吏治": 100}},
        {"year": 2, "dims": {"民力": 40, "军备": 35.5}},
        {"year": None}, {"year": True}, {"year": float("inf")}, {"year": -1},
        {"year": 1.5}, {"year": "1"}, {"year": 10 ** 400},
        {"year": 3, "dims": {"民力": "60", "吏治": float("inf"),
                              "军备": -1, "财赋": 100.1}},
        {"year": 4, "dims": []},
    ]
    before = copy.deepcopy(history)
    result = build_dimension_series(history)
    assert history == before
    assert result["years"] == [2, 3, 4, 5]
    assert result["民力"] == [40.0, None, None, 0.0]
    assert result["吏治"] == [None, None, None, 100.0]
    assert result["军备"] == [35.5, None, None, None]
    assert result["财赋"] == [None] * 4
    assert build_dimension_series(None)["years"] == []
    assert build_dimension_series(123)["years"] == []


@pytest.mark.parametrize("history", [[], [{"year": 1}], [{"year": 1, "dims": {}}]])
def test_dimension_adapter_empty_or_legacy_history_is_explicitly_empty(history):
    result = build_dimension_series(history)
    expected_years = [] if not history else [1]
    assert result["years"] == expected_years
    for name in DIMENSION_NAMES:
        assert result[name] == ([] if not history else [None])


@pytest.fixture(scope="module")
def qt_app():
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    return app


def test_dimension_dialog_has_four_toggleable_series_and_gap_hint(qt_app):
    history = [
        {"year": 0, "dims": {"民力": 60, "吏治": 60}},
        {"year": 1, "dims": {"民力": 61, "军备": 58, "财赋": 62}},
    ]
    dialog = DimensionChartDialog(history, "测试")
    try:
        assert set(dialog.dimension_checkboxes) == set(DIMENSION_NAMES)
        assert dialog.chart.series["民力"] == [60.0, 61.0]
        assert dialog.chart.series["吏治"] == [60.0, None]
        assert "断点" in dialog.missing_hint.text()
        before = copy.deepcopy(dialog.chart.series)
        dialog.dimension_checkboxes["吏治"].setChecked(False)
        assert dialog.chart.series == before
        assert dialog.chart.series_visibility["吏治"] is False
        dialog.dimension_checkboxes["吏治"].setChecked(True)
        assert dialog.chart.series_visibility["吏治"] is True
        dialog.chart.show()
        qt_app.processEvents()
        assert not dialog.chart.grab().isNull()
    finally:
        dialog.close()


def test_empty_dimension_dialog_has_clear_state(qt_app):
    dialog = DimensionChartDialog([{"year": 2, "hp": 80}], "旧档")
    try:
        assert "没有四维" in dialog.missing_hint.text()
        dialog.chart.show()
        qt_app.processEvents()
        assert not dialog.chart.grab().isNull()
        assert dialog.chart._years == [2]
        assert dialog.chart.series["民力"] == [None]
    finally:
        dialog.close()


def test_national_page_opens_chart_without_changing_core_state_or_rng(qt_app, monkeypatch):
    window = DynastyApp()
    shown = []
    prior_rng = random.getstate()
    try:
        random.seed(20261203)
        window.dynasty, window.emperor, window.yearNumber = "唐", "李测试", "贞观"
        window.gamestart()
        window.timer.stop()
        assert window.dimension_chart_btn.text() == "查看国势四维曲线"
        assert window.dimension_chart_btn.isEnabled()
        window.show()
        window.tabs.setCurrentWidget(window.tab3)
        qt_app.processEvents()
        assert window.dimension_chart_btn.isVisible()
        state_before = copy.deepcopy(window.build_save_payload())
        rng_before = random.getstate()

        def inspect(dialog):
            shown.append(dialog)
            dialog.show()
            qt_app.processEvents()
            assert dialog.chart.series["民力"] == [60.0]
            for name in DIMENSION_NAMES:
                dialog.dimension_checkboxes[name].click()
                assert not dialog.chart.series_visibility[name]
                dialog.dimension_checkboxes[name].click()
            move_to_index(qt_app, dialog.chart, 0)
            assert not dialog.chart.grab().isNull()
            dialog.close()
            return 0

        monkeypatch.setattr(DimensionChartDialog, "exec", inspect)
        window.dimension_chart_btn.click()
        assert len(shown) == 1
        assert window.build_save_payload() == state_before
        assert random.getstate() == rng_before
    finally:
        for timer in window.findChildren(QTimer):
            timer.stop()
        window.close()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        random.setstate(prior_rng)


def test_chart_interaction_does_not_touch_history_or_rng(qt_app):
    history = [{"year": 1, "dims": {"民力": 55, "财赋": 65}}]
    original = copy.deepcopy(history)
    rng_before = random.getstate()
    widget = DimensionChartWidget(history)
    try:
        widget.set_series_visible("民力", False)
        widget.set_series_visible("民力", True)
        widget.show()
        qt_app.processEvents()
        widget.grab()
        assert history == original
        assert random.getstate() == rng_before
    finally:
        widget.close()


class TracingPainter(QPainter):
    """Capture commands while also executing real Qt rendering."""

    def __init__(self, canvas):
        super().__init__(canvas)
        self.polylines = []
        self.dots = []
        self.texts = []

    def drawPolyline(self, points):
        self.polylines.append(([QPointF(point) for point in points], self.pen()))
        return super().drawPolyline(points)

    def drawEllipse(self, point, rx, ry):
        self.dots.append(QPointF(point))
        return super().drawEllipse(point, rx, ry)

    def drawText(self, rect, flags, text):
        self.texts.append((text, QRectF(rect)))
        return super().drawText(rect, flags, text)


def trace(widget, method, *args):
    canvas = QPixmap(widget.size())
    canvas.fill(Qt.transparent)
    painter = TracingPainter(canvas)
    try:
        getattr(widget, method)(painter, widget._plot_rect(), *args)
    finally:
        painter.end()
    return painter


def move_to_index(app, widget, index):
    rect = widget._plot_rect()
    point = QPointF(widget._x(index, rect), rect.center().y())
    event = QMouseEvent(QEvent.MouseMove, point, point, point,
                        Qt.NoButton, Qt.NoButton, Qt.NoModifier)
    assert app.sendEvent(widget, event)
    app.processEvents()
    assert widget._hover_idx == index


def test_actual_drawing_breaks_at_missing_dimensions_and_absent_years(qt_app):
    history = [{"year": year, "dims": {"民力": value}}
               for year, value in [(1, 10), (2, 20), (3, None),
                                   (4, 40), (8, 80), (9, 90)]]
    widget = DimensionChartWidget(history)
    try:
        painter = trace(widget, "_draw_series", "民力")
        assert [len(points) for points, _pen in painter.polylines] == [2, 2]
        assert len(painter.dots) == 1  # year 4 is isolated, not silently dropped.
        rect = widget._plot_rect()
        assert [point.x() for point in painter.dots] == [widget._x(3, rect)]
        # X follows actual year distance, not the record index.
        assert widget._x(1, rect) == rect.left() + rect.width() / 8
        assert widget._x(4, rect) == rect.left() + rect.width() * 7 / 8
        move_to_index(qt_app, widget, 4)
        hover = trace(widget, "_draw_hover")
        text, bounds = hover.texts[0]
        assert "国祚8年" in text and "民力  80.0" in text
        assert "吏治  缺失" in text and "军备  缺失" in text
        assert rect.contains(bounds)
    finally:
        widget.close()


@pytest.mark.parametrize("history", [[], [{"year": 2, "hp": 80}]])
def test_empty_messages_are_really_painted(qt_app, monkeypatch, history):
    import dynasty.fortune_chart as charts

    painted = []

    class EmptyPainter(TracingPainter):
        def drawText(self, rect, flags, text):
            painted.append(text)
            return super().drawText(rect, flags, text)

    monkeypatch.setattr(charts, "QPainter", EmptyPainter)
    dialog = DimensionChartDialog(history)
    try:
        assert not dialog.chart.grab().isNull()
        assert any("缺少四维" in text or "尚无可用" in text for text in painted)
        assert "缺少有效" in dialog.missing_hint.text() or "没有四维" in dialog.missing_hint.text()
    finally:
        dialog.close()


def test_long_history_scroll_small_window_and_distinct_legends(qt_app):
    history = [{"year": year, "dims": dict.fromkeys(DIMENSION_NAMES, 60)}
               for year in range(1000)]
    dialog = DimensionChartDialog(history)
    try:
        dialog.resize(480, 330)
        dialog.show()
        qt_app.processEvents()
        assert dialog.width() <= 480
        assert dialog.chart.width() == 12070
        assert dialog.chart.height() >= 200
        bar = dialog.scroll.horizontalScrollBar()
        assert bar.maximum() > 0 and bar.value() == bar.maximum()
        assert all(not box.icon().isNull() and box.isVisible()
                   for box in dialog.dimension_checkboxes.values())
        from dynasty.fortune_chart import DIMENSION_COLORS, DIMENSION_STYLES
        assert len({color.name() for color in DIMENSION_COLORS.values()}) == 4
        assert len(set(DIMENSION_STYLES.values())) == 4
        move_to_index(qt_app, dialog.chart, 999)
        hover = trace(dialog.chart, "_draw_hover")
        _text, tip = hover.texts[0]
        visible = QRectF(dialog.chart.visibleRegion().boundingRect())
        assert visible.contains(tip)
        assert visible.top() <= dialog.chart._plot_rect().top()
        assert visible.bottom() >= dialog.chart._plot_rect().bottom() + 28
    finally:
        dialog.close()
