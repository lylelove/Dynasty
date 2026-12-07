# -*- coding: utf-8 -*-
"""党派势力折线图：逐年势力走势，顶部标历任党魁分段，事件竖线标注。"""
from __future__ import annotations

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPainter, QPen, QColor, QFont, QBrush, QPolygonF
from PySide6.QtWidgets import QWidget, QSizePolicy

# 布局参数（同 fortune_chart 之范式，横向滚动适配长党祚）
PAD_LEFT = 46      # 左侧 Y 轴刻度区
PAD_RIGHT = 20
PAD_TOP = 56       # 顶部党魁名条
PAD_BOTTOM = 44    # 底部 X 轴刻度
PAD_EVENT = 30     # 事件标注条（党魁带与折线之间）
PX_PER_YEAR = 12
MIN_PLOT_W = 480

# 配色（与 styles.py「素笺·墨印」主题呼应；折线同国运图之绛红）
COL_BG = QColor("#f3efe6")
COL_PLOT_BG = QColor("#faf8f1")
COL_GRID = QColor("#e7e0cf")
COL_AXIS = QColor("#b6ac99")
COL_LINE = QColor("#b03d2e")
COL_FILL = QColor(176, 61, 46, 24)
COL_TEXT = QColor("#6f675a")
COL_LEADER_TEXT = QColor("#8b8071")
COL_SEG_A = QColor(168, 135, 74, 24)    # 党魁分段交替底色
COL_SEG_B = QColor(168, 135, 74, 0)
COL_SEG_LINE = QColor(168, 135, 74, 130)
COL_EVENT = QColor("#7a5a2e")           # 事件标注（褐金，别于折线）
COL_EVENT_LINE = QColor(168, 135, 74, 90)

FONT_FAMILY = "KaiTi"

# 纪事关键词 → 标注短签（悬停可见全文）
_EVENT_TAGS = [
    ("兴大狱", "党狱"),
    ("把持", "京察"),
    ("裁抑", "帝裁"),
    ("尽逐", "清算"),
    ("尽散", "党散"),
    ("星散", "党散"),
    ("附司礼监", "附阉"),
    ("遂成", "立党"),
    ("交章弹劾", "弹劾"),
]


def event_short_label(text):
    """据纪事文案取短签（标注条用；悬停提示可见全文）。"""
    for kw, tag in _EVENT_TAGS:
        if kw in text:
            return tag
    return "事"


class PartyPowerChartWidget(QWidget):
    """某党逐年势力折线图：党魁分段带 + 事件标注 + 悬停逐年详情。

    - power_history: [{year, power, members}]（每年一点）
    - leader_history: [{mid, name, post, start_year, end_year, end_reason}]
    - events: 该党党争纪事（notable 者入标注；悬停年份者全列于提示）
    - year_fmt: 绝对纪年 → 年号纪年文案（缺省 "{y}年"）
    """

    def __init__(self, power_history, leader_history, events,
                 year_fmt=None, parent=None):
        super().__init__(parent)
        self._history = [dict(r) for r in (power_history or [])]
        self._leaders = [dict(r) for r in (leader_history or [])]
        self._events = list(events or [])
        self._year_fmt = year_fmt or (lambda y: f"{y}年")
        # 标注事件：要事（notable）竖线；同年多事取首签，悬停全列
        marked = {}
        for ev in self._events:
            if not ev.get("notable", False):
                continue
            y = ev.get("year")
            if y is not None:
                marked.setdefault(y, []).append(ev)
        self._marked = marked
        n = max(len(self._history), 1)
        plot_w = max(MIN_PLOT_W, n * PX_PER_YEAR)
        self.setFixedSize(PAD_LEFT + plot_w + PAD_RIGHT, 340)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setMouseTracking(True)
        self._hover_idx = None

    # ---- 坐标换算 ----

    def _plot_rect(self):
        return QRectF(PAD_LEFT, PAD_TOP + PAD_EVENT,
                      self.width() - PAD_LEFT - PAD_RIGHT,
                      self.height() - PAD_TOP - PAD_EVENT - PAD_BOTTOM)

    def _x(self, idx, rect):
        n = len(self._history)
        if n <= 1:
            return rect.left() + rect.width() / 2
        return rect.left() + rect.width() * idx / (n - 1)

    def _y(self, power, rect, pmax):
        return rect.bottom() - rect.height() * max(0.0, power) / max(pmax, 1.0)

    def _year_at(self, idx):
        if not (0 <= idx < len(self._history)):
            return None
        return self._history[idx].get("year")

    def _leader_at(self, year):
        """取某年年内最后状态对应的党魁名。

        ``PartyMixin`` 在同一年先闭旧账、再开新账；因此同年交接时，
        账目的后一笔才与该年最终落账的势力点相配。闭账且没有后一笔
        接任的记录则表示该年末实际虚悬（党散也走这条路径），不能把
        旧魁的闭账年误当成仍在任。缺少旧档字段时沿用历史兼容默认值：
        起年按 0、缺少止年按仍在任处理。
        """
        if year is None:
            return None
        # 记录按实际换魁顺序追加；倒查既保留普通闭/开任期的边界，
        # 也让同年多次换魁命中年内最后一任，而不是首条旧账。
        for rec in reversed(self._leaders):
            start = rec.get("start_year", 0)
            end = rec.get("end_year")
            if start > year:
                continue
            # 先找到该年最后开始的一笔；若它已经在本年闭账而无
            # 后续同年记录，说明年内最后状态没有在任党魁。
            if end is not None and year > end:
                return None
            if end is not None and year == end:
                return None
            return rec.get("name", "")
        return None

    # ---- 绘制 ----

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), COL_BG)

        rect = self._plot_rect()
        p.fillRect(rect, COL_PLOT_BG)

        if not self._history:
            p.setPen(COL_TEXT)
            p.setFont(QFont(FONT_FAMILY, 14))
            p.drawText(self.rect(), Qt.AlignCenter, "尚无势力记录")
            p.end()
            return

        pmax = max((max(0, int(r.get("power", 0))) for r in self._history), default=1)
        pmax = max(pmax, 10)

        self._draw_leader_bands(p, rect)
        self._draw_grid(p, rect, pmax)
        self._draw_events(p, rect)
        self._draw_line(p, rect, pmax)
        self._draw_axes(p, rect)
        self._draw_hover(p, rect, pmax)
        p.end()

    def _nice_step(self, span):
        """Y 轴刻度：取 1/2/5×10^k 之就近档。"""
        raw = span / 4.0
        mag = 10 ** int(f"{raw:e}".split("e")[1]) if raw > 0 else 1
        for m in (1, 2, 5, 10):
            if raw <= m * mag:
                return m * mag
        return 10 * mag

    def _draw_grid(self, p, rect, pmax):
        p.setPen(QPen(COL_GRID, 1, Qt.DashLine))
        p.setFont(QFont(FONT_FAMILY, 9))
        step = self._nice_step(pmax)
        v = step
        while v < pmax:
            y = self._y(v, rect, pmax)
            p.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            p.setPen(COL_TEXT)
            p.drawText(QRectF(0, y - 8, PAD_LEFT - 6, 16),
                       Qt.AlignRight | Qt.AlignVCenter, str(v))
            p.setPen(QPen(COL_GRID, 1, Qt.DashLine))
            v += step
        # Y 轴题「势力」
        p.setPen(COL_LEADER_TEXT)
        p.setFont(QFont(FONT_FAMILY, 9))
        p.drawText(QRectF(0, rect.top() - 22, PAD_LEFT - 6, 16),
                   Qt.AlignRight | Qt.AlignVCenter, "势力")

    def _draw_leader_bands(self, p, rect):
        """历任党魁分段：交替底色 + 分界线 + 顶部名条（窄段省略名）。"""
        years = [r.get("year") for r in self._history]
        if not years:
            return
        y0, y1 = years[0], years[-1]
        span = max(1, y1 - y0)
        band_top = 6.0
        band_h = PAD_TOP - 12

        def boundary(year):
            # 年度点表示年内最后状态：交接年从该点左侧半格起属新魁。
            # 两端半格收在轴内，单点则占全格，不外推末年 + 1。
            if year <= y0:
                return rect.left()
            if year > y1:
                return rect.right()
            return rect.left() + rect.width() * (year - y0 - 0.5) / span

        p.save()
        p.setClipRect(QRectF(rect.left(), band_top - 4, rect.width(),
                            rect.bottom() - band_top + 4), Qt.IntersectClip)
        p.setFont(QFont(FONT_FAMILY, 10, QFont.Bold))
        for i, rec in enumerate(self._leaders):
            s = max(rec.get("start_year", y0), y0)
            end = rec.get("end_year")
            e = min(end if end is not None else y1 + 1, y1 + 1)
            if e <= s:
                continue     # 任期全在图外，或起讫同年无可示之段
            x0, x1 = boundary(s), boundary(e)
            if x1 <= x0:
                continue
            band = QRectF(x0, band_top, x1 - x0, band_h)
            p.fillRect(band, COL_SEG_A if i % 2 == 0 else COL_SEG_B)
            if i > 0:
                p.setPen(QPen(COL_SEG_LINE, 1, Qt.DashDotLine))
                p.drawLine(QPointF(x0, band.top() - 4), QPointF(x0, rect.bottom()))
            name = rec.get("name", "")
            if not name:
                continue
            p.setPen(COL_LEADER_TEXT)
            fm = p.fontMetrics()
            label_rect = QRectF(band)
            flags = Qt.AlignHCenter | Qt.AlignVCenter
            for label in (name, "魁"):
                if (fm.horizontalAdvance(label) <= label_rect.width()
                        and label_rect.contains(p.boundingRect(label_rect, flags, label))):
                    p.save()
                    p.setClipRect(label_rect, Qt.IntersectClip)
                    p.drawText(label_rect, flags, label)
                    p.restore()
                    break
        p.restore()

    def _draw_events(self, p, rect):
        """事件标注：要事之年竖虚线 + 顶部短签（交错两行防挤）。"""
        if not self._marked or not self._history:
            return
        years = [r.get("year") for r in self._history]
        y0, y1 = years[0], years[-1]
        year_indices = {}
        for idx, year in enumerate(years):
            # 复用实际势力点坐标（单点居中）；旧档重复年仍取首点。
            year_indices.setdefault(year, idx)
        p.setFont(QFont(FONT_FAMILY, 8))
        fm = p.fontMetrics()
        for i, year in enumerate(sorted(self._marked)):
            evs = self._marked[year]
            tag = event_short_label(evs[0].get("event", ""))
            if year in year_indices:
                x = self._x(year_indices[year], rect)
            else:
                # 无对应点的旧档沿用原年距布局；端年缺失时无从定位。
                if y0 is None or y1 is None:
                    continue
                x = rect.left() + rect.width() * (year - y0) / max(1, y1 - y0)
            if not (rect.left() - 2 <= x <= rect.right() + 2):
                continue
            p.setPen(QPen(COL_EVENT_LINE, 1, Qt.DotLine))
            p.drawLine(QPointF(x, rect.top() - 4), QPointF(x, rect.bottom()))
            # 菱形记号 + 短签（交错两行）
            cy = PAD_TOP + (10 if i % 2 == 0 else 22)
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(COL_EVENT))
            d = 3.2
            p.drawPolygon(QPolygonF([
                QPointF(x, cy - d), QPointF(x + d, cy),
                QPointF(x, cy + d), QPointF(x - d, cy),
            ]))
            p.setPen(COL_EVENT)
            tw = fm.horizontalAdvance(tag)
            tx = max(rect.left(), min(x - tw / 2, rect.right() - tw))
            p.drawText(QRectF(tx, cy - 8, tw + 8, 14),
                       Qt.AlignLeft | Qt.AlignVCenter, tag)

    def _draw_line(self, p, rect, pmax):
        pts = [QPointF(self._x(i, rect), self._y(r.get("power", 0), rect, pmax))
               for i, r in enumerate(self._history)]
        if len(pts) >= 2:
            poly = QPolygonF(pts)
            poly.append(QPointF(pts[-1].x(), rect.bottom()))
            poly.append(QPointF(pts[0].x(), rect.bottom()))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(COL_FILL))
            p.drawPolygon(poly)
            p.setPen(QPen(COL_LINE, 2))
            p.setBrush(Qt.NoBrush)
            p.drawPolyline(QPolygonF(pts))
        # 党散之年势归零，末点以空心圈示终局
        p.setPen(QPen(COL_LINE, 1.6))
        p.setBrush(QBrush(COL_PLOT_BG))
        if pts:
            p.drawEllipse(pts[-1], 3.4, 3.4)
        if len(pts) <= 80:
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(COL_LINE))
            for pt in pts:
                p.drawEllipse(pt, 2.2, 2.2)

    def _draw_axes(self, p, rect):
        p.setPen(QPen(COL_AXIS, 1.4))
        p.drawLine(rect.bottomLeft(), rect.bottomRight())
        p.drawLine(rect.topLeft(), rect.bottomLeft())
        n = len(self._history)
        step = max(1, round(n / (rect.width() / 56)))
        step = max(step, 5) if n > 20 else step
        p.setFont(QFont(FONT_FAMILY, 8))
        p.setPen(COL_TEXT)
        for i in range(0, n, step):
            x = self._x(i, rect)
            year = self._year_at(i)
            if year is None:
                continue
            p.drawLine(QPointF(x, rect.bottom()), QPointF(x, rect.bottom() + 3))
            p.drawText(QRectF(x - 30, rect.bottom() + 22, 60, 14),
                       Qt.AlignCenter, self._year_fmt(year))

    def _draw_hover(self, p, rect, pmax):
        idx = self._hover_idx
        if idx is None or not (0 <= idx < len(self._history)):
            return
        rec = self._history[idx]
        x = self._x(idx, rect)
        y = self._y(rec.get("power", 0), rect, pmax)
        p.setPen(QPen(COL_SEG_LINE, 1, Qt.DotLine))
        p.drawLine(QPointF(x, rect.top() - 4), QPointF(x, rect.bottom()))
        p.setPen(QPen(COL_LINE, 1.6))
        p.setBrush(QBrush(QColor("#faf8f1")))
        p.drawEllipse(QPointF(x, y), 4, 4)

        year = rec.get("year")
        lines = [
            f"{self._year_fmt(year)}　势力 {rec.get('power', 0)}"
            f"　成员 {rec.get('members', 0)} 人",
        ]
        leader = self._leader_at(year)
        if leader:
            lines.append(f"党魁：{leader}")
        for ev in self._marked.get(year, []):
            text = ev.get("event", "")
            lines.append("◆ " + (text[:38] + "…" if len(text) > 38 else text))

        p.setFont(QFont(FONT_FAMILY, 9))
        fm = p.fontMetrics()
        lh = fm.height()
        tw = max(fm.horizontalAdvance(s) for s in lines) + 16
        th = lh * len(lines) + 10
        tx = min(max(x - tw / 2, rect.left()), max(rect.left(), rect.right() - tw))
        ty = rect.top() + 6 if y > rect.top() + th + 12 else y + 10
        tip = QRectF(tx, ty, tw, th)
        p.setPen(QPen(COL_AXIS, 1))
        p.setBrush(QBrush(QColor(250, 248, 241, 242)))
        p.drawRoundedRect(tip, 6, 6)
        p.setPen(COL_TEXT)
        for i, s in enumerate(lines):
            p.drawText(QRectF(tip.left() + 8, tip.top() + 5 + i * lh,
                              tip.width() - 12, lh),
                       Qt.AlignLeft | Qt.AlignVCenter, s)

    # ---- 交互 ----

    def mouseMoveEvent(self, event):
        rect = self._plot_rect()
        n = len(self._history)
        idx = None
        if n and rect.left() - 6 <= event.position().x() <= rect.right() + 6:
            if n == 1:
                idx = 0
            else:
                frac = (event.position().x() - rect.left()) / rect.width()
                idx = int(round(frac * (n - 1)))
                idx = max(0, min(n - 1, idx))
        if idx != self._hover_idx:
            self._hover_idx = idx
            self.update()

    def leaveEvent(self, _event):
        if self._hover_idx is not None:
            self._hover_idx = None
            self.update()
