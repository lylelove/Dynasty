# -*- coding: utf-8 -*-
"""王朝国运折线图：逐年国运走势，标注在位皇帝分段与年号更迭。"""
from __future__ import annotations

from bisect import bisect_left
import math
from numbers import Real

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPainter, QPen, QColor, QFont, QBrush, QPolygonF, QIcon, QPixmap
from PySide6.QtWidgets import (
    QWidget, QDialog, QLabel, QScrollArea, QSizePolicy, QCheckBox,
    QHBoxLayout,
)

from dynasty.dialogs import setup_popup_shell

# 布局参数
PAD_LEFT = 46      # 左侧 Y 轴刻度区
PAD_RIGHT = 20
PAD_TOP = 64       # 顶部皇帝名条
PAD_BOTTOM = 56    # 底部年号条 + X 轴刻度
PX_PER_YEAR = 10   # 每年横向像素
MIN_PLOT_W = 560

# 配色（与 styles.py「素笺·墨印」主题呼应）
COL_BG = QColor("#f3efe6")
COL_PLOT_BG = QColor("#faf8f1")
COL_GRID = QColor("#e7e0cf")
COL_AXIS = QColor("#b6ac99")
COL_LINE = QColor("#b03d2e")
COL_FILL = QColor(176, 61, 46, 24)
COL_TEXT = QColor("#6f675a")
COL_EMP_TEXT = QColor("#8b8071")
COL_SEG_A = QColor(168, 135, 74, 24)    # 皇帝分段交替底色
COL_SEG_B = QColor(168, 135, 74, 0)
COL_SEG_LINE = QColor(168, 135, 74, 130)
COL_NIANHAO = QColor("#a8874a")
COL_NIANHAO_TICK = QColor(168, 135, 74, 110)
# 大事标记：灾异朱点（线上方）、嘉祥金点（线下方）
COL_DISASTER = QColor("#b03a2e")
COL_AUSPICIOUS = QColor("#b8860b")

FONT_FAMILY = "KaiTi"

# 国势四维沿用国势页的存储键；图表模块不依赖模拟层，便于旧档安全读取。
DIMENSION_NAMES = ("民力", "吏治", "军备", "财赋")
DIMENSION_COLORS = {
    "民力": QColor("#2f7d68"),
    "吏治": QColor("#496ea8"),
    "军备": QColor("#a35b2c"),
    "财赋": QColor("#a8874a"),
}
DIMENSION_STYLES = {
    "民力": Qt.SolidLine,
    "吏治": Qt.DashLine,
    "军备": Qt.DotLine,
    "财赋": Qt.DashDotLine,
}


def _finite_number(value):
    """Return a finite float, or None for malformed/legacy values."""
    if isinstance(value, bool) or not isinstance(value, Real):
        return None
    try:
        value = float(value)
    except (OverflowError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _dimension_value(value):
    value = _finite_number(value)
    return value if value is not None and 0.0 <= value <= 100.0 else None


def build_dimension_series(history):
    """Adapt annual snapshots to four chart series without inventing values.

    The result has ``years`` plus one list per :data:`DIMENSION_NAMES`; every
    list is aligned to ``years`` and contains a finite float or ``None``.
    Invalid-year records are skipped.  Valid records are stably ordered by
    year, while duplicate years retain the last snapshot (the same-year
    replacement rule used by the producer).  Missing dimensions remain None,
    so QPainter can render a visible gap rather than a false zero.
    """
    by_year = {}
    records = history if isinstance(history, (list, tuple)) else ()
    for position, record in enumerate(records):
        if not isinstance(record, dict):
            continue
        year = _finite_number(record.get("year"))
        if year is None:
            continue
        # Historical years are integral in the game.  Keep a numeric legacy
        # year only when it is exactly integral; this avoids labels such as
        # 1.5年 while still rejecting malformed values.
        if not year.is_integer() or year < 0:
            continue
        year = int(year)
        dims = record.get("dims")
        if not isinstance(dims, dict):
            dims = {}
        values = {
            name: _dimension_value(dims.get(name)) for name in DIMENSION_NAMES
        }
        # Dict assignment intentionally replaces an earlier same-year point;
        # the input traversal is stable and the final point is authoritative.
        by_year[year] = (position, values)

    ordered = sorted(by_year.items(), key=lambda item: (item[0], item[1][0]))
    result = {"years": [year for year, _item in ordered]}
    for name in DIMENSION_NAMES:
        result[name] = [values[name] for _year, (_position, values) in ordered]
    return result


class FortuneChartWidget(QWidget):
    """按 dynasty_hp_history 绘制的国运折线图，顶部标皇帝、底部标年号。"""

    def __init__(self, history, parent=None, markers=None):
        super().__init__(parent)
        self._history = list(history or [])
        self._markers = dict(markers or {})
        self._emperor_segments = self._build_segments("emperor_id", "emperor")
        self._nianhao_segments = self._build_segments("nianhao", "nianhao")
        n = max(len(self._history), 1)
        plot_w = max(MIN_PLOT_W, n * PX_PER_YEAR)
        self.setFixedSize(PAD_LEFT + plot_w + PAD_RIGHT, 420)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setMouseTracking(True)
        self._hover_idx = None

    def _build_segments(self, key, label_key):
        """把逐年记录按 key 连续段聚合 → [(start_idx, end_idx, label)]。"""
        segs = []  # [start, end, value, label]
        for i, rec in enumerate(self._history):
            val = rec.get(key)
            if segs and segs[-1][2] == val:
                segs[-1][1] = i
            else:
                segs.append([i, i, val, rec.get(label_key, "")])
        return [(s, e, lbl) for s, e, _v, lbl in segs]

    # ---- 坐标换算 ----

    def _plot_rect(self):
        return QRectF(PAD_LEFT, PAD_TOP,
                      self.width() - PAD_LEFT - PAD_RIGHT,
                      self.height() - PAD_TOP - PAD_BOTTOM)

    def _x(self, idx, rect):
        n = len(self._history)
        if n <= 1:
            return rect.left() + rect.width() / 2
        return rect.left() + rect.width() * idx / (n - 1)

    def _y(self, hp, rect):
        return rect.bottom() - rect.height() * max(0.0, min(100.0, hp)) / 100.0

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
            p.drawText(self.rect(), Qt.AlignCenter, "尚无国运记录")
            return

        self._draw_emperor_bands(p, rect)
        self._draw_grid(p, rect)
        self._draw_line(p, rect)
        self._draw_markers(p, rect)
        self._draw_nianhao(p, rect)
        self._draw_axes(p, rect)
        self._draw_hover(p, rect)
        p.end()

    def _draw_grid(self, p, rect):
        p.setPen(QPen(COL_GRID, 1, Qt.DashLine))
        p.setFont(QFont(FONT_FAMILY, 9))
        for hp in (0, 20, 40, 60, 80, 100):
            y = self._y(hp, rect)
            p.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            p.setPen(COL_TEXT)
            p.drawText(QRectF(0, y - 8, PAD_LEFT - 6, 16),
                       Qt.AlignRight | Qt.AlignVCenter, str(hp))
            p.setPen(QPen(COL_GRID, 1, Qt.DashLine))

    def _draw_emperor_bands(self, p, rect):
        """皇帝在位分段：交替底色 + 分界线 + 顶部名条。"""
        p.setFont(QFont(FONT_FAMILY, 10, QFont.Bold))
        for i, (s, e, name) in enumerate(self._emperor_segments):
            x0 = self._x(s, rect) if s > 0 else rect.left()
            x1 = self._x(e, rect) if e < len(self._history) - 1 else rect.right()
            band = QRectF(x0, rect.top(), x1 - x0, rect.height())
            p.fillRect(band, COL_SEG_A if i % 2 == 0 else COL_SEG_B)
            if s > 0:
                p.setPen(QPen(COL_SEG_LINE, 1, Qt.DashDotLine))
                p.drawLine(QPointF(x0, rect.top() - 6), QPointF(x0, rect.bottom()))
            # 顶部皇帝名（段太窄则省略）
            label_rect = QRectF(x0, 6, max(x1 - x0, 1), PAD_TOP - 12)
            p.setPen(COL_EMP_TEXT)
            fm = p.fontMetrics()
            if fm.horizontalAdvance(name) <= label_rect.width():
                p.drawText(label_rect, Qt.AlignHCenter | Qt.AlignTop, name)
            elif label_rect.width() >= fm.horizontalAdvance("帝"):
                p.drawText(label_rect, Qt.AlignHCenter | Qt.AlignTop, "…")

    def _draw_nianhao(self, p, rect):
        """底部年号条：每个年号段起点小三角 + 名称（窄段省略名称）。"""
        p.setFont(QFont(FONT_FAMILY, 9))
        base_y = rect.bottom() + 18
        for s, e, name in self._nianhao_segments:
            x0 = self._x(s, rect)
            x1 = self._x(e, rect) if e < len(self._history) - 1 else rect.right()
            # 起点小三角标记
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(COL_NIANHAO_TICK))
            tri = QPolygonF([QPointF(x0, rect.bottom() + 3),
                             QPointF(x0 - 4, rect.bottom() + 10),
                             QPointF(x0 + 4, rect.bottom() + 10)])
            p.drawPolygon(tri)
            p.setPen(COL_NIANHAO)
            fm = p.fontMetrics()
            w = max(x1 - x0, 1)
            if fm.horizontalAdvance(name) <= w + 8:
                p.drawText(QRectF(x0 - 4, base_y - 6, w + 8, 16),
                           Qt.AlignLeft | Qt.AlignVCenter, name)

    def _draw_line(self, p, rect):
        pts = [QPointF(self._x(i, rect), self._y(rec["hp"], rect))
               for i, rec in enumerate(self._history)]
        if len(pts) >= 2:
            # 填充
            poly = QPolygonF(pts)
            poly.append(QPointF(pts[-1].x(), rect.bottom()))
            poly.append(QPointF(pts[0].x(), rect.bottom()))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(COL_FILL))
            p.drawPolygon(poly)
            # 折线
            p.setPen(QPen(COL_LINE, 2))
            p.setBrush(Qt.NoBrush)
            p.drawPolyline(QPolygonF(pts))
        # 单点或点稀疏时描点
        if len(pts) <= 60:
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(COL_LINE))
            for pt in pts:
                p.drawEllipse(pt, 2.4, 2.4)

    def _draw_markers(self, p, rect):
        """大事标记：灾异朱点悬于线上，嘉祥金点缀于线下。"""
        if not self._markers:
            return
        p.setPen(Qt.NoPen)
        for idx, cats in self._markers.items():
            if not (0 <= idx < len(self._history)):
                continue
            x = self._x(idx, rect)
            y = self._y(self._history[idx]["hp"], rect)
            if "灾" in cats:
                p.setBrush(QBrush(COL_DISASTER))
                p.drawEllipse(QPointF(x, y - 8), 3.2, 3.2)
            if "贺" in cats:
                p.setBrush(QBrush(COL_AUSPICIOUS))
                diamond = QPolygonF([
                    QPointF(x, y + 5), QPointF(x + 3.6, y + 9),
                    QPointF(x, y + 13), QPointF(x - 3.6, y + 9),
                ])
                p.drawPolygon(diamond)

    def _draw_axes(self, p, rect):
        p.setPen(QPen(COL_AXIS, 1.4))
        p.drawLine(rect.bottomLeft(), rect.bottomRight())
        p.drawLine(rect.topLeft(), rect.bottomLeft())
        # X 轴国祚年刻度（约每 10 年）
        p.setFont(QFont(FONT_FAMILY, 8))
        n = len(self._history)
        step = max(1, round(n / (rect.width() / 56)))
        step = max(step, 5) if n > 20 else step
        p.setPen(COL_TEXT)
        for i in range(0, n, step):
            x = self._x(i, rect)
            p.drawLine(QPointF(x, rect.bottom()), QPointF(x, rect.bottom() + 3))
            p.drawText(QRectF(x - 24, rect.bottom() + 34, 48, 14),
                       Qt.AlignCenter, f"{self._history[i]['year']}年")

    def _draw_hover(self, p, rect):
        idx = self._hover_idx
        if idx is None or not (0 <= idx < len(self._history)):
            return
        rec = self._history[idx]
        x = self._x(idx, rect)
        y = self._y(rec["hp"], rect)
        p.setPen(QPen(COL_SEG_LINE, 1, Qt.DotLine))
        p.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
        p.setPen(QPen(COL_LINE, 1.6))
        p.setBrush(QBrush(QColor("#faf8f1")))
        p.drawEllipse(QPointF(x, y), 4, 4)

        text = (f"{rec.get('time', '')}（国祚{rec['year']}年）　"
                f"{rec.get('emperor', '')}　国运 {rec['hp']:.0f}")
        cats = self._markers.get(idx) or set()
        if cats:
            tags = "/".join("灾异" if c == "灾" else "嘉祥" for c in sorted(cats))
            text += f"　·　{tags}"
        p.setFont(QFont(FONT_FAMILY, 10))
        fm = p.fontMetrics()
        tw = fm.horizontalAdvance(text) + 16
        th = fm.height() + 8
        tx = min(max(x - tw / 2, rect.left()), rect.right() - tw)
        ty = rect.top() + 6 if y > rect.top() + th + 12 else y + 10
        tip = QRectF(tx, ty, tw, th)
        p.setPen(QPen(COL_AXIS, 1))
        p.setBrush(QBrush(QColor(250, 248, 241, 240)))
        p.drawRoundedRect(tip, 6, 6)
        p.setPen(COL_TEXT)
        p.drawText(tip, Qt.AlignCenter, text)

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


class FortuneChartDialog(QDialog):
    """承载国运折线图的对话框（横向滚动，适配长国祚）。"""

    def __init__(self, history, dynasty_name="", parent=None, markers=None):
        super().__init__(parent)
        self.setWindowTitle(f"{dynasty_name}朝国运图" if dynasty_name else "王朝国运图")
        layout, _footer = setup_popup_shell(
            self, 860, 540, scrollable=False,
        )

        title = QLabel(f"{dynasty_name}朝国运" if dynasty_name else "国运")
        title.setObjectName("section_label")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        hint = QLabel(
            "上标在位皇帝，下标年号更迭（▲ 为改元）；"
            "朱点灾异 · 金点嘉祥，移动鼠标查看逐年国运"
        )
        hint.setObjectName("hint_label")
        hint.setAlignment(Qt.AlignCenter)
        layout.addWidget(hint)

        chart = FortuneChartWidget(history, markers=markers)
        scroll = QScrollArea()
        scroll.setWidget(chart)
        scroll.setWidgetResizable(False)
        scroll.setAlignment(Qt.AlignCenter)
        layout.addWidget(scroll, 1)
        # 默认滚到最右（最新年份）
        scroll.horizontalScrollBar().setValue(scroll.horizontalScrollBar().maximum())


class DimensionChartWidget(QWidget):
    """绘制国势四维历史曲线；数据只读自 ``dynasty_hp_history`` 快照。"""

    PAD_LEFT = 46
    PAD_RIGHT = 24
    PAD_TOP = 26
    PAD_BOTTOM = 42
    PX_PER_YEAR = 12
    MIN_PLOT_W = 560
    MAX_PLOT_W = 120000  # 防异常长旧档超出 Qt widget 尺寸上限；不删减史点。

    def __init__(self, history, parent=None):
        super().__init__(parent)
        self._series = build_dimension_series(history)
        self._years = list(self._series["years"])
        self.series_visibility = {name: True for name in DIMENSION_NAMES}
        plot_w = min(self.MAX_PLOT_W,
                     max(self.MIN_PLOT_W, len(self._years) * self.PX_PER_YEAR))
        self.setFixedWidth(self.PAD_LEFT + plot_w + self.PAD_RIGHT)
        self.setMinimumHeight(200)
        self.resize(self.width(), 390)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
        self.setMouseTracking(True)
        self._hover_idx = None

    @property
    def series(self):
        """A copy-like read view useful to callers and tests."""
        return {key: list(values) for key, values in self._series.items()}

    def set_series_visible(self, name, visible):
        if name not in DIMENSION_NAMES:
            return
        visible = bool(visible)
        if self.series_visibility[name] != visible:
            self.series_visibility[name] = visible
            self.update()

    def _plot_rect(self):
        return QRectF(
            self.PAD_LEFT, self.PAD_TOP,
            self.width() - self.PAD_LEFT - self.PAD_RIGHT,
            self.height() - self.PAD_TOP - self.PAD_BOTTOM,
        )

    def _x(self, index, rect):
        if len(self._years) <= 1:
            return rect.left() + rect.width() / 2
        fraction = ((self._years[index] - self._years[0])
                    / (self._years[-1] - self._years[0]))
        return rect.left() + rect.width() * fraction

    @staticmethod
    def _y(value, rect):
        return rect.bottom() - rect.height() * max(0.0, min(100.0, value)) / 100.0

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), COL_BG)
        rect = self._plot_rect()
        painter.fillRect(rect, COL_PLOT_BG)
        if not self._years:
            self._draw_empty(painter, "尚无可用国势四维历史数据")
            painter.end()
            return
        self._draw_grid(painter, rect)
        if not any(value is not None
                   for name in DIMENSION_NAMES for value in self._series[name]):
            self._draw_axes(painter, rect)
            painter.setPen(COL_TEXT)
            painter.setFont(QFont(FONT_FAMILY, 12))
            painter.drawText(rect, Qt.AlignCenter, "历史快照缺少四维数据（缺失不按 0 计）")
            painter.end()
            return
        for name in DIMENSION_NAMES:
            if self.series_visibility[name]:
                self._draw_series(painter, rect, name)
        self._draw_axes(painter, rect)
        if not any(self.series_visibility.values()):
            painter.setPen(COL_TEXT)
            painter.drawText(rect, Qt.AlignCenter, "请勾选至少一项国势以查看曲线")
        self._draw_hover(painter, rect)
        painter.end()

    def _draw_empty(self, painter, text):
        painter.setPen(COL_TEXT)
        painter.setFont(QFont(FONT_FAMILY, 13))
        painter.drawText(self.rect(), Qt.AlignCenter, text)

    def _draw_grid(self, painter, rect):
        painter.setFont(QFont(FONT_FAMILY, 9))
        for value in (0, 20, 40, 60, 80, 100):
            y = self._y(value, rect)
            painter.setPen(QPen(COL_GRID, 1, Qt.DashLine))
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            painter.setPen(COL_TEXT)
            painter.drawText(QRectF(0, y - 8, self.PAD_LEFT - 6, 16),
                             Qt.AlignRight | Qt.AlignVCenter, str(value))

    def _draw_series(self, painter, rect, name):
        values = self._series[name]
        pen = QPen(DIMENSION_COLORS[name], 2, DIMENSION_STYLES[name])
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        segment = []

        def flush():
            if len(segment) >= 2:
                painter.drawPolyline(QPolygonF(segment))
            elif segment:
                painter.setBrush(QBrush(DIMENSION_COLORS[name]))
                painter.drawEllipse(segment[0], 2.8, 2.8)
                painter.setBrush(Qt.NoBrush)
            segment.clear()

        for index, value in enumerate(values):
            # 缺整年时不填造点，也不能跨缺年连线暗示连续数据。
            if index and self._years[index] != self._years[index - 1] + 1:
                flush()
            if value is None:
                flush()
            else:
                segment.append(QPointF(self._x(index, rect), self._y(value, rect)))
        flush()

    def _draw_axes(self, painter, rect):
        painter.setPen(QPen(COL_AXIS, 1.4))
        painter.drawLine(rect.bottomLeft(), rect.bottomRight())
        painter.drawLine(rect.topLeft(), rect.bottomLeft())
        painter.setFont(QFont(FONT_FAMILY, 8))
        step = max(1, round(len(self._years) / (rect.width() / 60)))
        step = max(step, 5) if len(self._years) > 20 else step
        painter.setPen(COL_TEXT)
        indices = sorted(set(range(0, len(self._years), step)) | {len(self._years) - 1})
        last_label_right = -float("inf")
        for index in indices:
            x = self._x(index, rect)
            painter.drawLine(QPointF(x, rect.bottom()),
                             QPointF(x, rect.bottom() + 3))
            if x - 26 < last_label_right:
                continue
            label = painter.fontMetrics().elidedText(
                f"{self._years[index]}年", Qt.ElideRight, 52)
            painter.drawText(QRectF(x - 26, rect.bottom() + 12, 52, 16),
                             Qt.AlignCenter, label)
            last_label_right = x + 26

    def _draw_hover(self, painter, rect):
        index = self._hover_idx
        if index is None or not (0 <= index < len(self._years)):
            return
        x = self._x(index, rect)
        painter.setPen(QPen(COL_SEG_LINE, 1, Qt.DotLine))
        painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
        lines = [f"国祚{self._years[index]}年"]
        for name in DIMENSION_NAMES:
            value = self._series[name][index]
            if self.series_visibility[name]:
                lines.append(f"{name}  {value:.1f}" if value is not None else f"{name}  缺失")
        painter.setFont(QFont(FONT_FAMILY, 10))
        fm = painter.fontMetrics()
        width = max(130, max(fm.horizontalAdvance(line) for line in lines) + 18)
        height = fm.height() * len(lines) + 10
        y_values = [self._series[name][index] for name in DIMENSION_NAMES
                    if self.series_visibility[name]
                    and self._series[name][index] is not None]
        anchor_y = self._y(y_values[-1], rect) if y_values else rect.center().y()
        visible = QRectF(self.visibleRegion().boundingRect())
        if visible.width() < width or visible.height() < height:
            visible = rect
        tx = min(max(x - width / 2, visible.left()), visible.right() - width)
        ty = rect.top() + 5 if anchor_y > rect.top() + height + 10 else anchor_y + 8
        ty = min(max(ty, visible.top()), visible.bottom() - height)
        tip = QRectF(tx, ty, width, height)
        painter.setPen(QPen(COL_AXIS, 1))
        painter.setBrush(QBrush(QColor(250, 248, 241, 242)))
        painter.drawRoundedRect(tip, 6, 6)
        painter.setPen(COL_TEXT)
        painter.drawText(tip, Qt.AlignCenter, "\n".join(lines))

    def mouseMoveEvent(self, event):
        rect = self._plot_rect()
        index = None
        if self._years and rect.left() - 6 <= event.position().x() <= rect.right() + 6:
            if len(self._years) == 1:
                index = 0
            else:
                frac = (event.position().x() - rect.left()) / rect.width()
                year = self._years[0] + frac * (self._years[-1] - self._years[0])
                right = min(bisect_left(self._years, year), len(self._years) - 1)
                left = max(0, right - 1)
                index = min((left, right), key=lambda i: abs(self._years[i] - year))
        if index != self._hover_idx:
            self._hover_idx = index
            self.update()

    def leaveEvent(self, _event):
        if self._hover_idx is not None:
            self._hover_idx = None
            self.update()


class DimensionChartDialog(QDialog):
    """国祚页入口打开的国势四维历史图，横向滚动适配长历史。"""

    def __init__(self, history, dynasty_name="", parent=None):
        super().__init__(parent)
        self.setWindowTitle(
            f"{dynasty_name}朝国势四维图" if dynasty_name else "国势四维图"
        )
        layout, _footer = setup_popup_shell(self, 860, 510, scrollable=False)
        self.setMinimumSize(360, 420)
        title = QLabel(f"{dynasty_name}朝国势四维" if dynasty_name else "国势四维")
        title.setObjectName("section_label")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        self.chart = DimensionChartWidget(history)
        self.dimension_checkboxes = {}
        legend = QHBoxLayout()
        legend.setSpacing(12)
        for name in DIMENSION_NAMES:
            box = QCheckBox(name)
            box.setChecked(True)
            box.setObjectName(f"dimension_visibility_{name}")
            # 图例文字与曲线同色；曲线本身再以线型区分，色弱时仍可辨识。
            box.setStyleSheet(
                f"QCheckBox {{ color: {DIMENSION_COLORS[name].name()}; }}"
            )
            swatch = QPixmap(24, 12)
            swatch.fill(Qt.transparent)
            painter = QPainter(swatch)
            painter.setPen(QPen(DIMENSION_COLORS[name], 2, DIMENSION_STYLES[name]))
            painter.drawLine(1, 6, 23, 6)
            painter.end()
            box.setIcon(QIcon(swatch))
            box.setToolTip(f"显示或隐藏{name}历史曲线")
            box.toggled.connect(
                lambda checked, item=name: self.chart.set_series_visible(item, checked)
            )
            legend.addWidget(box)
            self.dimension_checkboxes[name] = box
        legend.addStretch(1)
        layout.addLayout(legend)

        self.missing_hint = QLabel()
        self.missing_hint.setObjectName("hint_label")
        self.missing_hint.setAlignment(Qt.AlignCenter)
        self.missing_hint.setWordWrap(True)
        if not self.chart._years:
            self.missing_hint.setText("旧档缺少有效的逐年国势快照，无法绘制曲线。")
        elif not any(value is not None
                     for name in DIMENSION_NAMES for value in self.chart._series[name]):
            self.missing_hint.setText("历史快照中没有四维字段；缺失值不会按 0 处理。")
        else:
            missing = sum(value is None for name in DIMENSION_NAMES
                          for value in self.chart._series[name])
            gaps = sum(b - a - 1 for a, b in zip(self.chart._years, self.chart._years[1:]))
            self.missing_hint.setText(
                f"缺失/异常值 {missing} 项，缺年 {gaps} 年，均留断点、不按 0 计。"
                "勾选图例切换曲线，移动鼠标查看年份与数值。"
            )
        layout.addWidget(self.missing_hint)

        self.scroll = QScrollArea()
        self.scroll.setWidget(self.chart)
        self.scroll.setWidgetResizable(True)
        self.scroll.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.scroll, 1)
        bar = self.scroll.horizontalScrollBar()
        bar.rangeChanged.connect(lambda _lo, hi: bar.setValue(hi))
        bar.setValue(bar.maximum())
