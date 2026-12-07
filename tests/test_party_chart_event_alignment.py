"""A25-F3: real PartyMixin ledgers, offscreen Qt paint and mouse alignment.

All traces delegate to QPainter on an in-memory QPixmap.  Compatibility-only
malformed/legacy histories are explicitly separate from the real annual ledger.
The default regressions use current source only, not git or a saved old method.
"""
from copy import deepcopy
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
from PySide6.QtGui import QMouseEvent, QPainter, QPixmap
from PySide6.QtWidgets import QApplication

from dynasty.mixins.party import PartyMixin
from dynasty.models import Party
from dynasty.party_chart import (
    COL_EVENT, COL_EVENT_LINE, PAD_TOP, PartyPowerChartWidget,
)


@pytest.fixture(scope="module")
def qt_app():
    app = QApplication.instance() or QApplication([])
    yield app


class PartyLedger(PartyMixin):
    """Use actual power, leader and event producers, not a chart-only fixture."""


def make_party(years=(12,)):
    ledger = PartyLedger()
    ledger.party_events = []
    ledger.event_happened = []
    ledger.emperor_zunhao = ledger.emperor = "测试帝"
    ledger.emperor_id = 1
    ledger.era_time_now = lambda: f"测试纪年{ledger.year}年"
    officer = SimpleNamespace(id=1, name="甲魁", post="", is_alive=True,
                              retired=False)
    ledger.resolve_official_anywhere = lambda mid: officer if mid == 1 else None
    party = Party(1, "测试党", "清议", years[0])
    for index, year in enumerate(years):
        ledger.year = year
        ledger._set_party_leader(party, 1, officer)
        party.power = 80 + index * 5
        ledger._record_party_power(party, index + 2)
        ledger._append_party_event(
            party, "清议相合遂成立党" if index == 0 else f"第{year}年交章弹劾",
            notable=True, actors=[officer],
        )
        if index == 0:
            ledger._append_party_event(party, "同年把持京察", notable=True)
        ledger._append_party_event(party, "普通纪事", notable=False)
    return ledger, party


def make_widget(ledger, party):
    return PartyPowerChartWidget(
        party.power_history, party.leader_history, ledger.party_events,
    )


class TracingPainter(QPainter):
    """Trace actual painter calls without substituting fake drawing or metrics."""

    def __init__(self, device):
        super().__init__(device)
        self.lines = []
        self.texts = []
        self.polygons = []
        self.ellipses = []

    def drawLine(self, start, end):
        self.lines.append((QPointF(start), QPointF(end), self.pen()))
        return super().drawLine(start, end)

    def drawText(self, rect, flags, text):
        self.texts.append((text, QRectF(rect)))
        return super().drawText(rect, flags, text)

    def drawPolygon(self, polygon):
        self.polygons.append(([QPointF(pt) for pt in polygon], self.brush()))
        return super().drawPolygon(polygon)

    def drawEllipse(self, point, rx, ry):
        self.ellipses.append((QPointF(point), rx, ry))
        return super().drawEllipse(point, rx, ry)


def trace(widget, method, *args):
    canvas = QPixmap(widget.size())
    canvas.fill(Qt.transparent)
    painter = TracingPainter(canvas)
    try:
        painter.setRenderHint(QPainter.Antialiasing)
        getattr(widget, method)(painter, widget._plot_rect(), *args)
    finally:
        painter.end()
    return painter, canvas.toImage()


def move_to_index(app, widget, index):
    widget.show()
    app.processEvents()
    point = QPointF(widget._x(index, widget._plot_rect()),
                    widget._plot_rect().center().y())
    event = QMouseEvent(
        QEvent.Type.MouseMove, point, point, point,
        Qt.MouseButton.NoButton, Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    assert app.sendEvent(widget, event)
    app.processEvents()
    assert widget._hover_idx == index


def test_real_first_year_marker_point_tick_and_mouse_hover_coincide(qt_app):
    ledger, party = make_party()
    original = deepcopy((party.power_history, party.leader_history,
                         ledger.party_events))
    assert party.power_history == [{"year": 12, "power": 80, "members": 2}]
    widget = make_widget(ledger, party)
    try:
        rect = widget._plot_rect()
        events, image = trace(widget, "_draw_events")
        line, _ = trace(widget, "_draw_line", 80)
        axes, axes_image = trace(widget, "_draw_axes")
        move_to_index(qt_app, widget, 0)
        hover, _ = trace(widget, "_draw_hover", 80)
        assert widget.width() == 546
        assert widget._x(0, rect) == 286
        assert len(events.lines) == 1  # two notable events, one annual marker
        assert events.lines[0][0].x() == events.lines[0][1].x() == 286
        assert {point.x() for point, _, _ in line.ellipses} == {286}
        assert axes.lines[-1][0].x() == axes.lines[-1][1].x() == 286
        assert axes.texts == [("12年", QRectF(256, 318, 60, 14))]
        tick_label = axes.texts[0][1].toAlignedRect()
        assert widget.rect().contains(tick_label)
        assert any(axes_image.pixelColor(x, y).alpha()
                   for x in range(tick_label.left(), tick_label.right() + 1)
                   for y in range(tick_label.top(), tick_label.bottom() + 1))
        assert hover.lines[0][0].x() == hover.lines[0][1].x() == 286
        texts = [text for text, _ in hover.texts]
        assert "党魁：甲魁" in texts  # F1 lookup is retained
        assert "◆ 清议相合遂成立党" in texts
        assert "◆ 同年把持京察" in texts
        assert not any("普通纪事" in text for text in texts)
        # Actual in-memory diamond pixels, not only recorded coordinates.
        assert image.pixelColor(286, PAD_TOP + 10) == COL_EVENT
        assert image.pixelColor(46, PAD_TOP + 10).alpha() == 0
        rendered = QPixmap(widget.size())
        rendered.fill(Qt.transparent)
        widget.render(rendered)
        assert rendered.toImage().pixelColor(286, PAD_TOP + 10) == COL_EVENT
        assert (party.power_history, party.leader_history,
                ledger.party_events) == original
    finally:
        widget.close()


def test_real_three_annual_points_keep_marker_style_order_and_hover(qt_app):
    ledger, party = make_party((12, 13, 14))
    # The chart sorts years even when imported events arrive in reverse order.
    ledger.party_events.reverse()
    original = deepcopy((party.power_history, party.leader_history,
                         ledger.party_events))
    widget = make_widget(ledger, party)
    try:
        rect = widget._plot_rect()
        events, _ = trace(widget, "_draw_events")
        axes, _ = trace(widget, "_draw_axes")
        line, _ = trace(widget, "_draw_line", 90)
        expected = [46, 286, 526]
        assert [start.x() for start, _, _ in events.lines] == expected
        assert [widget._x(i, rect) for i in range(3)] == expected
        assert [pt.x() for pt, rx, _ in line.ellipses if rx == 2.2] == expected
        assert [start.x() for start, _, _ in axes.lines[2:]] == expected
        assert [text for text, _ in axes.texts] == ["12年", "13年", "14年"]
        assert [text for text, _ in events.texts] == ["京察", "弹劾", "弹劾"]
        for index, (start, end, pen) in enumerate(events.lines):
            assert start.y() == rect.top() - 4 and end.y() == rect.bottom()
            assert start.x() == end.x() == expected[index]
            assert pen.color() == COL_EVENT_LINE
            assert pen.style() == Qt.DotLine and pen.widthF() == 1
            polygon, brush = events.polygons[index]
            cx = sum(pt.x() for pt in polygon) / 4
            cy = sum(pt.y() for pt in polygon) / 4
            assert cx == expected[index]
            assert cy == PAD_TOP + (10 if index % 2 == 0 else 22)
            assert polygon[0].y() == pytest.approx(cy - 3.2)
            assert brush.color() == COL_EVENT
            move_to_index(qt_app, widget, index)
            hover, _ = trace(widget, "_draw_hover", 90)
            assert hover.lines[0][0].x() == expected[index]
        move_to_index(qt_app, widget, 0)
        hover, _ = trace(widget, "_draw_hover", 90)
        assert [text for text, _ in hover.texts][-2:] == [
            "◆ 同年把持京察", "◆ 清议相合遂成立党",
        ]
        assert (party.power_history, party.leader_history,
                ledger.party_events) == original
    finally:
        widget.close()


@pytest.mark.parametrize("years,event_year,expected_x", [
    ([12, 20, 30], 20, 286),  # compatibility only: gapped point uses its index
    ([12, 12, 12], 12, 46),  # duplicate year retains the first point
    ([12, 13, 14], 12.5, 166),  # unmatched marker retains old interpolation
    ([12, 20, 30], 16, 46 + 480 * 4 / 18),
    ([12], 11, None), ([12], 13, 526), ([12], 14, None),
    ([12, 13, 14], 11, None), ([12, 13, 14], 15, None),
    ([12, None, 14], 14, 526),  # old record with no year
    ([None, 12, None], 12, 286),
    ([None, 12, None], 13, None),  # missing endpoints cannot locate an orphan
    ([], 12, None),
])
def test_legacy_only_histories_and_orphan_markers_stay_safe(
        qt_app, years, event_year, expected_x):
    history = [{"power": 10, **({"year": y} if y is not None else {})}
               for y in years]
    widget = PartyPowerChartWidget(history, [], [
        {"year": event_year, "event": "遂成立党", "notable": True},
    ])
    before = deepcopy(widget._history)
    events, _ = trace(widget, "_draw_events")
    if expected_x is None:
        assert events.lines == events.polygons == events.texts == []
    else:
        assert len(events.lines) == 1
        start, end, _ = events.lines[0]
        assert start.x() == end.x() == pytest.approx(expected_x)
        assert widget._plot_rect().left() - 2 <= start.x() <= widget._plot_rect().right() + 2
    assert widget._history == before


def test_legacy_events_without_notable_or_year_remain_unmarked(qt_app):
    widget = PartyPowerChartWidget([{"year": 12, "power": 10}], [], [
        {"year": 12, "event": "旧纪事"},
        {"event": "缺年要事", "notable": True},
        {"year": 12, "event": "普通纪事", "notable": False},
    ])
    events, _ = trace(widget, "_draw_events")
    assert events.lines == events.texts == events.polygons == []
