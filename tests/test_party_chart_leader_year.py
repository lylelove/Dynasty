"""Party-chart leader lookup against the real party ledger and Qt widget.

The widget and mouse event are real PySide6 objects under the offscreen
platform.  Hover text is inspected with a small painter recorder at the text
boundary; this deliberately does not claim a pixel-level font or clipping
assertion.
"""
from types import SimpleNamespace

import pytest

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QFont, QFontMetrics, QMouseEvent
from PySide6.QtWidgets import QApplication

from dynasty.mixins.party import PartyMixin
from dynasty.models import Party
from dynasty.party_chart import PartyPowerChartWidget


class LeaderLedger(PartyMixin):
    """Only the real leader-ledger methods are needed for this fixture."""


class TextBoundaryPainter:
    """Record text while leaving geometry and pixel rendering to Qt tests."""

    def __init__(self):
        self._font = QFont()
        self.texts = []

    def setPen(self, *_args):
        pass

    def setBrush(self, *_args):
        pass

    def setFont(self, font):
        self._font = font

    def fontMetrics(self):
        return QFontMetrics(self._font)

    def drawLine(self, *_args):
        pass

    def drawEllipse(self, *_args):
        pass

    def drawRoundedRect(self, *_args):
        pass

    def drawText(self, *_args):
        self.texts.append(_args[-1])


@pytest.fixture(scope="module")
def qt_app():
    app = QApplication.instance() or QApplication([])
    yield app


def make_ledger():
    ledger = LeaderLedger()
    officers = {
        mid: SimpleNamespace(
            id=mid,
            name=name,
            post="",
            is_alive=True,
            retired=False,
        )
        for mid, name in ((1, "甲魁"), (2, "乙魁"), (3, "丙魁"))
    }
    ledger.resolve_official_anywhere = officers.get
    party = Party(1, "测试党", "清议", 12)
    ledger.year = 12
    ledger._set_party_leader(party, 1, officers[1])
    party.power = 80
    ledger._record_party_power(party, 2)

    ledger.year = 13
    ledger._set_party_leader(party, 2, officers[2])
    party.power = 90
    ledger._record_party_power(party, 3)
    return ledger, party, officers


def move_to_point(widget, point):
    event = QMouseEvent(
        QEvent.Type.MouseMove,
        point,
        point,
        point,
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    widget.mouseMoveEvent(event)


def move_to_index(widget, index):
    rect = widget._plot_rect()
    move_to_point(widget, QPointF(widget._x(index, rect), rect.center().y()))


def hover_text(widget, index):
    move_to_index(widget, index)
    assert widget._hover_idx == index
    painter = TextBoundaryPainter()
    rect = widget._plot_rect()
    pmax = max(10, max((r.get("power", 0) for r in widget._history), default=0))
    widget._draw_hover(painter, rect, pmax)
    return painter.texts


def test_real_party_ledger_handoff_and_same_year_last_leader(qt_app):
    ledger, party, officers = make_ledger()
    first = PartyPowerChartWidget(
        party.power_history, party.leader_history, [],
    )

    assert party.leader_history[0]["end_year"] == 13
    assert party.leader_history[1]["start_year"] == 13
    assert party.power_history[-1] == {"year": 13, "power": 90, "members": 3}
    assert hover_text(first, 1)[-1] == "党魁：乙魁"

    # A second real _set_party_leader call in the same year closes 乙 and
    # opens 丙; the power point is overwritten by the final same-year state.
    ledger._set_party_leader(party, 3, officers[3])
    party.power = 100
    ledger._record_party_power(party, 4)
    same_year = PartyPowerChartWidget(
        party.power_history, party.leader_history, [],
    )

    assert party.leader_id == 3
    assert party.leader_history[-1]["start_year"] == 13
    assert party.power_history[-1] == {"year": 13, "power": 100, "members": 4}
    assert same_year._leader_at(12) == "甲魁"
    assert hover_text(same_year, 1)[-1] == "党魁：丙魁"


def test_real_vacancy_and_disband_years_have_no_leader(qt_app):
    ledger, party, officers = make_ledger()
    ledger._set_party_leader(party, 3, officers[3])
    party.power = 100
    ledger._record_party_power(party, 4)

    ledger.year = 14
    ledger._set_party_leader(party, None, None)
    party.power = 25
    ledger._record_party_power(party, 2)
    vacancy = PartyPowerChartWidget(
        party.power_history, party.leader_history, [],
    )
    assert party.leader_id is None
    assert party.leader_history[-1]["end_year"] == 14
    assert vacancy._leader_at(13) == "丙魁"
    assert vacancy._leader_at(14) is None
    assert not any("党魁：" in line for line in hover_text(vacancy, 2))

    party.disbanded = True
    party.disbanded_year = 14
    ledger._set_party_leader(party, None, None, end_reason="党散")
    party.power = 0
    ledger._record_party_power(party, 0)
    disbanded = PartyPowerChartWidget(
        party.power_history, party.leader_history, [],
    )
    assert party.leader_history[-1]["end_reason"] == "党散"
    assert party.power_history[-1] == {"year": 14, "power": 0, "members": 0}
    assert disbanded._leader_at(14) is None
    assert not any("党魁：" in line for line in hover_text(disbanded, 2))


def test_normal_empty_and_legacy_leader_accounts_keep_fallbacks(qt_app):
    normal = PartyPowerChartWidget(
        [{"year": 12, "power": 20, "members": 2},
         {"year": 13, "power": 24, "members": 2}],
        [{"name": "甲魁", "start_year": 12, "end_year": 13},
         {"name": "乙魁", "start_year": 13, "end_year": None}],
        [],
    )
    assert normal._leader_at(12) == "甲魁"
    assert normal._leader_at(13) == "乙魁"

    # Old saves may omit fields; retain the chart's historical defaults rather
    # than inventing a new boundary or raising while rendering a hover.
    legacy = PartyPowerChartWidget(
        [{"year": 9, "power": 1, "members": 1}], [{"name": "旧魁"}], [],
    )
    assert legacy._leader_at(9) == "旧魁"

    empty = PartyPowerChartWidget([], [], [])
    assert empty._leader_at(9) is None
    move_to_point(empty, QPointF(empty._plot_rect().center()))
    assert empty._hover_idx is None
