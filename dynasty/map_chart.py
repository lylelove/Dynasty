# -*- coding: utf-8 -*-
"""舆图：两京一十三省形势示意（QPainter 自绘，示意方格，非尺幅千里）。

省色随当朝实况——流寇所在省插朱旗并书渠帅、近岁灾异兵燹朱框、
北疆虏警、「倭」字沿海警讯；悬停一省见近年之事。词色依 styles
「素笺·墨印」配色约定，与国运图、党争图同一语系。
"""
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout, QWidget

from dynasty.mixins.local_gov import REGIONS

# 示意方位（col,row）：北疆在上，沿海在右，两京居要
PROVINCE_GRID = {
    "京师": (3, 0),
    "陕西": (1, 1), "山西": (2, 1), "河南": (3, 1), "山东": (4, 1), "南京": (5, 1),
    "四川": (1, 2), "湖广": (3, 2), "江西": (4, 2), "浙江": (5, 2),
    "云南": (1, 3), "贵州": (2, 3), "广西": (3, 3), "广东": (4, 3), "福建": (5, 3),
}
# 蓟辽/宣大/三边当面的北疆省份（虏警之晕）
NORTH_PROVINCES = ("京师", "山西", "陕西")
# 沿海省份（倭警之晕）
COAST_PROVINCES = ("山东", "南京", "浙江", "福建", "广东")

# 近岁之窗（扫描纪事尾部条数）与灾异兵燹之据（省名命中且含此等字样）
_RECENT_EVENT_TAIL = 600
_DISASTER_KEYWORDS = (
    "灾", "疫", "饥", "震", "决", "寇", "乱", "焚", "陷", "蝗", "旱",
    "贼", "民变", "抗税", "人相食", "流民",
)

# 省卡尺寸与间距（像素）
CELL_W, CELL_H, GAP_X, GAP_Y = 118, 74, 10, 12
COLS, ROWS = 6, 4

_REBEL_FILL = QColor("#f2d5cd")     # 流寇所在省：朱晕底
_REBEL_BORDER = QColor("#b03d2e")
_DISASTER_BORDER = QColor("#c46a4f")
_PLAIN_FILL = QColor("#faf8f1")
_PLAIN_BORDER = QColor("#ddd3bd")
_NORTH_TINT = QColor("#efe0c8")     # 虏警省份底色微北尘
_COAST_TINT = QColor("#f0e7d2")     # 倭警沿海底色微沙


def collect_signals(events, rebels, year=0):
    """扫当朝纪事尾段与流寇账 → 各省形势信号。

    返回 {省: {"events": [(纪时, 文), …], "rebel": bool, "disaster": bool}}。
    """
    signals = {
        name: {"events": [], "rebel": False, "disaster": False}
        for name in PROVINCE_GRID
    }
    recent = list(events or [])[-_RECENT_EVENT_TAIL:]
    for ev in recent:
        text = ev.get("event", "")
        if not text:
            continue
        for prov in PROVINCE_GRID:
            if prov in text:
                signals[prov]["events"].append((ev.get("time", ""), text))
    for prov, sig in signals.items():
        sig["events"].reverse()   # 悬停自近及远
        sig["disaster"] = any(
            any(k in t for k in _DISASTER_KEYWORDS) for _tm, t in sig["events"]
        )
    for r in rebels or []:
        region = getattr(r, "region", "")
        if region in signals and getattr(r, "status", "") == "猖獗":
            signals[region]["rebel"] = True
    return signals


class ProvinceMapWidget(QWidget):
    """舆图绘制件：示意方格 + 省色 + 警讯角标（悬停见近年之事）。"""

    def __init__(self, events, rebels, wokou_active=False,
                 steppe_khan="", steppe_strength=0.0, year=0, minli=60.0,
                 parent=None):
        super().__init__(parent)
        self.signals = collect_signals(events, rebels)
        self._rebels = list(rebels or [])
        self.wokou_active = bool(wokou_active)
        self.steppe_khan = steppe_khan or ""
        self.steppe_strength = float(steppe_strength or 0.0)
        self.year = int(year or 0)
        self.minli = float(minli if minli is not None else 60.0)
        self._cell_rects = {}
        w = COLS * CELL_W + (COLS - 1) * GAP_X + 8
        h = ROWS * CELL_H + (ROWS - 1) * GAP_Y + 8
        self.setMinimumSize(w + 24, h + 60)
        self.setMouseTracking(True)

    # —— 绘制 ——

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.fillRect(self.rect(), QColor("#faf8f1"))

        origin_x, origin_y = 16, 10
        font_name = QFont(self.font())
        font_name.setBold(True)
        font_name.setPointSize(self.font().pointSize() + 1)
        font_sub = QFont(self.font())
        font_sub.setPointSize(max(8, self.font().pointSize() - 2))
        font_flag = QFont(self.font())
        font_flag.setBold(True)
        font_flag.setPointSize(max(9, self.font().pointSize() - 2))

        for prov, (col, row) in PROVINCE_GRID.items():
            sig = self.signals.get(prov, {})
            x = origin_x + col * (CELL_W + GAP_X)
            y = origin_y + row * (CELL_H + GAP_Y)
            rect = QRectF(x, y, CELL_W, CELL_H)
            self._cell_rects[prov] = rect

            # 底色：流寇朱晕 > 北疆虏警 > 沿海倭警 > 素面
            fill = _PLAIN_FILL
            if sig.get("rebel"):
                fill = _REBEL_FILL
            elif self._north_alert() and prov in NORTH_PROVINCES:
                fill = _NORTH_TINT
            elif self.wokou_active and prov in COAST_PROVINCES:
                fill = _COAST_TINT
            border = _REBEL_BORDER if sig.get("rebel") else (
                _DISASTER_BORDER if sig.get("disaster") else _PLAIN_BORDER
            )
            pen = QPen(border, 2.0 if (sig.get("rebel") or sig.get("disaster")) else 1.0)
            p.setPen(pen)
            p.setBrush(QBrush(fill))
            p.drawRoundedRect(rect, 6, 6)

            # 省名（居中偏上）
            p.setPen(QColor("#29241d"))
            p.setFont(font_name)
            name_rect = QRectF(x, y + 10, CELL_W, 24)
            p.drawText(name_rect, Qt.AlignHCenter | Qt.AlignVCenter, prov)

            # 次行：渠帅之名 / 警讯 / 政区注
            p.setFont(font_sub)
            sub_rect = QRectF(x, y + 36, CELL_W, 22)
            if sig.get("rebel"):
                p.setPen(QColor("#8f2f22"))
                p.drawText(sub_rect, Qt.AlignHCenter | Qt.AlignVCenter,
                           f"寇起 · {self._rebel_leader(prov)}")
            elif self._north_alert() and prov in NORTH_PROVINCES:
                p.setPen(QColor("#946c3a"))
                p.drawText(sub_rect, Qt.AlignHCenter | Qt.AlignVCenter, "虏警岁至")
            elif self.wokou_active and prov in COAST_PROVINCES:
                p.setPen(QColor("#946c3a"))
                p.drawText(sub_rect, Qt.AlignHCenter | Qt.AlignVCenter, "倭警未息")
            else:
                p.setPen(QColor("#b0a898"))
                p.drawText(sub_rect, Qt.AlignHCenter | Qt.AlignVCenter, "　")

            # 朱旗角标（流寇所在省右上「寇」字小旗）
            if sig.get("rebel"):
                flag_rect = QRectF(x + CELL_W - 26, y - 8, 26, 24)
                p.setPen(QPen(QColor("#8f2f22"), 1.0))
                p.setBrush(QBrush(QColor("#b03d2e")))
                p.drawRect(flag_rect)
                p.setPen(QColor("#f7f1e3"))
                p.setFont(font_flag)
                p.drawText(flag_rect, Qt.AlignHCenter | Qt.AlignVCenter, "寇")

        # 图例一行
        p.setPen(QColor("#8b8071"))
        p.setFont(font_sub)
        legend_y = origin_y + ROWS * (CELL_H + GAP_Y) + 6
        p.drawText(
            QRectF(0, legend_y, self.width(), 44),
            Qt.AlignTop | Qt.AlignHCenter | Qt.TextWordWrap,
            "朱旗＝流寇蜂起（书渠帅之名）　朱框＝近岁灾异兵燹　"
            "北尘＝虏势方张　沙晕＝倭警未息　·　示意之图，非尺幅千里",
        )
        p.end()

    def _north_alert(self):
        """虏警：草原一统且兵势压境（与危局栏同口径）。"""
        return bool(self.steppe_khan) and self.steppe_strength >= 55.0

    def _rebel_leader(self, prov):
        """该省在猖獗流寇之渠帅名（可数股并立）。"""
        names = [
            getattr(r, "leader_name", "")
            for r in self._rebels
            if getattr(r, "region", "") == prov
            and getattr(r, "status", "") == "猖獗"
        ]
        return "、".join(n for n in names if n) or "渠帅"

    # —— 悬停 ——

    def mouseMoveEvent(self, event):
        prov = None
        for name, rect in self._cell_rects.items():
            if rect.contains(event.position()):
                prov = name
                break
        if prov is None:
            self.setToolTip("")
            return
        sig = self.signals.get(prov, {})
        lines = [f"{prov}（近年之事）"]
        events = sig.get("events") or []
        for tm, text in events[:3]:
            lines.append(f"· {tm}　{text[:48]}")
        if not events:
            lines.append("· 近岁无事，郡县晏然")
        self.setToolTip("\n".join(lines))
        super().mouseMoveEvent(event)


class ProvinceMapDialog(QDialog):
    """舆图弹窗：顶部边情总述 + 示意图主体。"""

    def __init__(self, events, rebels, wokou_active=False,
                 steppe_khan="", steppe_strength=0.0, year=0, minli=60.0,
                 parent=None):
        super().__init__(parent)
        self.setWindowTitle("舆图 · 两京一十三省")
        self.resize(880, 560)
        layout = QVBoxLayout(self)

        widget = ProvinceMapWidget(
            events, rebels, wokou_active=wokou_active,
            steppe_khan=steppe_khan, steppe_strength=steppe_strength,
            year=year, minli=minli,
        )

        head = QLabel(self._summary_text(widget))
        head.setObjectName("hint_label")
        head.setWordWrap(True)
        layout.addWidget(head)
        layout.addWidget(widget, 1)

        note = QLabel("悬停一省，可观其近年之事。")
        note.setObjectName("hint_label")
        layout.addWidget(note)

    def _summary_text(self, widget):
        bits = [f"立国逾{widget.year}年" if widget.year else "开基之初"]
        if widget.steppe_khan:
            s = widget.steppe_strength
            grade = "诸部渐附" if s < 45 else ("控弦数十万" if s < 75 else "势凌中原")
            bits.append(f"北虏：{widget.steppe_khan}一统诸部，{grade}")
        else:
            bits.append("北虏：诸部离散，互市相安")
        bits.append("海上：倭警未息" if widget.wokou_active else "海上：海道清平")
        bits.append(f"民力 {widget.minli:.0f}")
        return "　·　".join(bits)
