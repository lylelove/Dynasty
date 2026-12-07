"""A25-F2: real offscreen Qt geometry, font bounds and rendered pixels.

The tracing painter is a QPainter subclass: every recorded operation also
paints to a real QPixmap.  Full-widget renders independently check the latest
name's visible pixels.  No original-method snapshot or git command is needed
by these regression tests.
"""
from math import ceil, floor
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QFontInfo, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QApplication

from dynasty.mixins.party import PartyMixin
from dynasty.models import Party
from dynasty.party_chart import PAD_TOP, PartyPowerChartWidget


@pytest.fixture(scope="module")
def qt_app():
    app = QApplication.instance() or QApplication([])
    yield app


class LeaderLedger(PartyMixin):
    """Use the actual ledger producer without starting the simulation/UI."""


def make_party(assignments=(1, 1, 2), first_year=12):
    ledger = LeaderLedger()
    officers = {
        mid: SimpleNamespace(id=mid, name=name, post="", is_alive=True,
                             retired=False)
        for mid, name in ((1, "甲魁"), (2, "乙魁"), (3, "丙魁"))
    }
    ledger.resolve_official_anywhere = officers.get
    party = Party(1, "测试党", "清议", first_year)
    for year, mid in enumerate(assignments, first_year):
        ledger.year = year
        ledger._set_party_leader(party, mid, officers.get(mid))
        party.power = 80 + 5 * (year - first_year)
        ledger._record_party_power(party, 3 if mid else 0)
    return ledger, party, officers


def make_widget(party, width=None):
    widget = PartyPowerChartWidget(party.power_history, party.leader_history, [])
    if width is not None:
        widget.setFixedWidth(width)
    return widget


class TracingPainter(QPainter):
    """Record logical geometry while executing real Qt drawing operations."""

    def __init__(self, device):
        super().__init__(device)
        self.bands = []
        self.texts = []
        self.lines = []

    def fillRect(self, rect, color):
        self.bands.append(QRectF(rect))
        return super().fillRect(rect, color)

    def drawLine(self, start, end):
        self.lines.append((start.x(), end.x()))
        return super().drawLine(start, end)

    def drawText(self, rect, flags, text):
        self.texts.append({
            "text": text, "rect": QRectF(rect),
            "bounds": self.boundingRect(rect, flags, text),
            "advance": self.fontMetrics().horizontalAdvance(text),
            "family": QFontInfo(self.font()).family(),
        })
        return super().drawText(rect, flags, text)


def trace_bands(widget):
    # Extra space exposes commands that would otherwise be clipped by QWidget.
    canvas = QPixmap(widget.width() + 512, widget.height())
    canvas.fill(Qt.transparent)
    painter = TracingPainter(canvas)
    try:
        painter.setRenderHint(QPainter.Antialiasing)
        widget._draw_leader_bands(painter, widget._plot_rect())
    finally:
        painter.end()
    return painter, canvas.toImage()


def widget_image(widget):
    pixmap = QPixmap(widget.size())
    pixmap.fill(Qt.transparent)
    widget.render(pixmap)
    return pixmap.toImage()


def changed_pixels(first, second, rect):
    area = rect.toAlignedRect().intersected(first.rect())
    a = first.copy(area).convertToFormat(QImage.Format_RGBA8888)
    b = second.copy(area).convertToFormat(QImage.Format_RGBA8888)
    av, bv = bytes(a.constBits()), bytes(b.constBits())
    assert a.bytesPerLine() == a.width() * 4
    return [(area.x() + (i // 4) % a.width(),
             area.y() + (i // 4) // a.width())
            for i in range(0, len(av), 4) if av[i:i + 4] != bv[i:i + 4]]


def assert_inside(trace, widget):
    rect = widget._plot_rect()
    last_right = rect.left()
    for band in trace.bands:
        assert rect.left() <= band.left() < band.right() <= rect.right()
        assert last_right <= band.left()  # no minimum-width overlap
        last_right = band.right()
    for item in trace.texts:
        label, bounds = item["rect"], item["bounds"]
        assert rect.left() <= label.left() < label.right() <= rect.right()
        assert label.contains(bounds), item
        assert item["advance"] <= label.width()
        assert item["family"]  # resolved real platform font, not fake metrics
    for start, end in trace.lines:
        assert rect.left() <= start == end <= rect.right()


def test_real_three_year_handoff_has_internal_latest_column_and_visible_name(qt_app):
    _, party, _ = make_party()
    assert [r["year"] for r in party.power_history] == [12, 13, 14]
    assert [(r["start_year"], r["end_year"]) for r in party.leader_history] == [
        (12, 14), (14, None),
    ]
    original_records = [dict(r) for r in party.leader_history]
    widget = make_widget(party)
    trace, _ = trace_bands(widget)
    assert widget.width() == 546
    assert [(b.left(), b.right()) for b in trace.bands] == [(46, 406), (406, 526)]
    latest = next(t for t in trace.texts if t["text"] == "乙魁")
    assert latest["rect"].center().x() == 466
    assert_inside(trace, widget)

    named = widget_image(widget)
    unnamed = make_widget(party)
    unnamed._leaders[-1]["name"] = ""
    pixels = changed_pixels(named, widget_image(unnamed), QRectF(0, 0, 546, PAD_TOP))
    assert pixels, "a recorded drawText alone is not proof of visible glyphs"
    # Antialiased glyph coverage can touch the pixel at the logical right
    # edge (observed with Noto CJK).  Allow its one-pixel raster fringe while
    # independently requiring every changed pixel to remain inside the band.
    ink_bounds = latest["bounds"].adjusted(-1, -1, 1, 1)
    assert all(floor(ink_bounds.left()) <= x < ceil(ink_bounds.right())
               and floor(ink_bounds.top()) <= y < ceil(ink_bounds.bottom())
               for x, y in pixels)
    assert all(latest["rect"].left() <= x < latest["rect"].right()
               and latest["rect"].top() <= y < latest["rect"].bottom()
               for x, y in pixels)
    assert party.leader_history == original_records
    assert [widget._x(i, widget._plot_rect()) for i in range(3)] == [46, 286, 526]


@pytest.mark.parametrize("assignments", [(1, 1, 1), (1,), (1, 2, 3), (None,)])
def test_long_serving_single_point_and_historical_columns(qt_app, assignments):
    _, party, _ = make_party(assignments)
    widget = make_widget(party)
    trace, _ = trace_bands(widget)
    assert_inside(trace, widget)
    if all(mid == 1 for mid in assignments):
        assert len(trace.bands) == 1
        assert (trace.bands[0].left(), trace.bands[0].right()) == (46, 526)
        assert [t["text"] for t in trace.texts] == ["甲魁"]
    if assignments == (1,):
        assert widget._x(0, widget._plot_rect()) == 286  # A25-F3 untouched
    if assignments == (1, 2, 3):
        assert [(b.left(), b.right()) for b in trace.bands] == [
            (46, 166), (166, 406), (406, 526),
        ]
    if assignments == (None,):
        assert trace.bands == trace.texts == []


def test_same_year_replacements_do_not_cover_latest_and_ledgers_are_unchanged(qt_app):
    ledger, party, officers = make_party()
    ledger._set_party_leader(party, 3, officers[3])
    ledger._record_party_power(party, 4)
    widget = make_widget(party)
    trace, _ = trace_bands(widget)
    assert_inside(trace, widget)
    assert [t["text"] for t in trace.texts] == ["甲魁", "丙魁"]
    assert [(b.left(), b.right()) for b in trace.bands] == [(46, 406), (406, 526)]
    assert widget._leader_at(14) == "丙魁"
    assert party.leader_history[1]["start_year"] == party.leader_history[1]["end_year"] == 14


@pytest.mark.parametrize("disband", [False, True])
def test_closed_final_term_leaves_vacant_last_year_unpainted(qt_app, disband):
    ledger, party, _ = make_party((1, 1, 1))
    ledger._set_party_leader(party, None, None,
                             end_reason="党散" if disband else None)
    if disband:
        party.disbanded = True
        party.disbanded_year = 14
        party.power = 0
        ledger._record_party_power(party, 0)
    widget = make_widget(party)
    trace, image = trace_bands(widget)
    assert_inside(trace, widget)
    assert [(b.left(), b.right()) for b in trace.bands] == [(46, 406)]
    assert image.pixelColor(500, 20).alpha() == 0
    assert widget._leader_at(14) is None


@pytest.mark.parametrize("width", [90, 110, 150, 320, 546, 900])
def test_real_font_narrow_and_normal_windows_do_not_leak(qt_app, width):
    _, party, _ = make_party((1, 2, 3))
    # An old narrow name may need the existing single-glyph fallback.
    long_name = "历史长名不应跨越邻任条带" * 2
    party.leader_history[0]["name"] = long_name
    widget = make_widget(party, width)
    trace, image = trace_bands(widget)
    assert_inside(trace, widget)
    assert all(image.pixelColor(x, y).alpha() == 0
               for x in range(ceil(widget._plot_rect().right()), image.width())
               for y in range(2, PAD_TOP))
    assert long_name not in [t["text"] for t in trace.texts]
    if width >= 320:
        assert "丙魁" in [t["text"] for t in trace.texts]
    if width == 90:
        assert trace.texts == []
    named = widget_image(widget)
    for rec in widget._leaders:
        if not rec["name"]:
            continue
        old_name, rec["name"] = rec["name"], ""
        pixels = changed_pixels(named, widget_image(widget),
                                QRectF(0, 0, width, PAD_TOP))
        rec["name"] = old_name
        # Identify the band's original text (full name or fallback), rather
        # than assuming a draw command guarantees visible, unclipped pixels.
        index = widget._leaders.index(rec)
        band = trace.bands[index]
        assert all(band.left() <= x < band.right()
                   and band.top() <= y < band.bottom() for x, y in pixels)


def test_long_ledger_uses_real_internal_density_without_widening_over_neighbors(qt_app):
    _, party, _ = make_party((1,) * 1023 + (2,))
    normal = make_widget(party)
    trace, _ = trace_bands(normal)
    assert_inside(trace, normal)
    assert normal.width() == 12354
    assert trace.bands[-1].width() == pytest.approx(12288 / 1023 / 2)
    # Six pixels cannot fit even 魁: omit instead of manufacturing overlap.
    assert [t["text"] for t in trace.texts] == ["甲魁"]
    wider = make_widget(party, 1023 * 80 + 66)
    trace, _ = trace_bands(wider)
    assert_inside(trace, wider)
    assert trace.bands[-1].width() == pytest.approx(40)
    assert [t["text"] for t in trace.texts] == ["甲魁", "乙魁"]


def test_out_of_axis_terms_are_not_clamped_into_fake_visible_bands(qt_app):
    _, party, _ = make_party((1, 1, 1))
    party.leader_history = [
        {"name": "前任", "start_year": 1, "end_year": 12},
        {"name": "本任", "start_year": 12, "end_year": 15},
        {"name": "后任", "start_year": 15, "end_year": None},
    ]
    widget = make_widget(party)
    trace, _ = trace_bands(widget)
    assert_inside(trace, widget)
    assert len(trace.bands) == 1
    assert [t["text"] for t in trace.texts] == ["本任"]


def test_empty_history_draws_nothing(qt_app):
    widget = PartyPowerChartWidget([], [], [])
    trace, _ = trace_bands(widget)
    assert trace.bands == trace.texts == trace.lines == []
