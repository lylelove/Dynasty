# -*- coding: utf-8 -*-
"""舆图：两京一十三省形势示意（QPainter 自绘，示意方格，非尺幅千里）。

省色随当朝实况——流寇所在省插朱旗并书渠帅、近岁灾异兵燹朱框、
北疆虏警、「倭」字沿海警讯；悬停一省见近年之事。词色依 styles
「素笺·墨印」配色约定，与国运图、党争图同一语系。
"""
from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QPlainTextEdit, QSplitter, QVBoxLayout, QWidget,
)

from dynasty.dialogs import setup_popup_shell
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


def _field(value, name, default=None):
    """Read a field from either a domain object or an immutable view mapping."""
    return value.get(name, default) if isinstance(value, dict) else getattr(value, name, default)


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
        if not isinstance(ev, dict):
            continue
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
        region = _field(r, "region", "")
        if region in signals and _field(r, "status", "") == "猖獗":
            signals[region]["rebel"] = True
    return signals


class ProvinceMapWidget(QWidget):
    """舆图绘制件：可选取的两京十三省示意方格，不绘制真实边界。"""

    provinceSelected = Signal(str)

    def __init__(self, events, rebels, wokou_active=False,
                 steppe_khan="", steppe_strength=0.0, year=0, minli=60.0,
                 parent=None, administration=None):
        super().__init__(parent)
        self.signals = collect_signals(events, rebels)
        self._rebels = list(rebels or [])
        self.wokou_active = bool(wokou_active)
        self.steppe_khan = steppe_khan or ""
        self.steppe_strength = float(steppe_strength or 0.0)
        self.year = int(year or 0)
        self.minli = float(minli if minli is not None else 60.0)
        self.administration = self._copy_administration(administration)
        self.selected_province = next(iter(PROVINCE_GRID))
        self.view_mode = "situation"
        self._cell_rects = {}
        self.setMinimumSize(500, 280)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)

    @staticmethod
    def _copy_administration(administration):
        """Copy only presentation fields; tolerate absent/legacy snapshots."""
        result = {}
        if not isinstance(administration, dict):
            return result
        for region in PROVINCE_GRID:
            item = administration.get(region)
            if not isinstance(item, dict):
                continue
            prefectures = item.get("prefectures", [])
            officials = item.get("officials", [])
            prefectures = prefectures or []
            officials = officials or []
            result[region] = {
                "prefectures": [str(value) for value in prefectures
                                if value is not None],
                "officials": [dict(value) for value in officials
                              if isinstance(value, dict)],
            }
        return result

    def set_view_mode(self, mode):
        if mode not in ("situation", "administrative"):
            return
        self.view_mode = mode
        self.update()

    def set_selected_province(self, province):
        """Select a region by its canonical name; return False for unknown names."""
        if province not in PROVINCE_GRID:
            return False
        self.selected_province = province
        self.update()
        self.provinceSelected.emit(province)
        return True

    def _cell_at(self, point):
        return next((name for name, rect in self._cell_rects.items()
                     if rect.contains(point)), None)

    # —— 绘制 ——

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.fillRect(self.rect(), QColor("#faf8f1"))

        grid_w = COLS * CELL_W + (COLS - 1) * GAP_X
        grid_h = ROWS * CELL_H + (ROWS - 1) * GAP_Y
        scale_x = max(0.45, min(1.2, (self.width() - 24) / grid_w))
        scale_y = max(0.45, min(1.5, (self.height() - 28) / (grid_h + 40)))
        font_scale = min(scale_x, scale_y)
        origin_x, origin_y = 12, 8
        font_name = QFont(self.font())
        font_name.setBold(True)
        font_name.setPointSize(max(7, round((self.font().pointSize() + 1) * font_scale)))
        font_sub = QFont(self.font())
        font_sub.setPointSize(max(6, round((self.font().pointSize() - 2) * font_scale)))
        font_flag = QFont(self.font())
        font_flag.setBold(True)
        font_flag.setPointSize(max(7, round((self.font().pointSize() - 2) * font_scale)))

        for prov, (col, row) in PROVINCE_GRID.items():
            sig = self.signals.get(prov, {})
            x = origin_x + col * (CELL_W + GAP_X) * scale_x
            y = origin_y + row * (CELL_H + GAP_Y) * scale_y
            rect = QRectF(x, y, CELL_W * scale_x, CELL_H * scale_y)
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
            selected = prov == self.selected_province
            pen = QPen(QColor("#8f6a35") if selected else border,
                       max(1.0, (2.4 if selected else
                                 (2.0 if (sig.get("rebel") or sig.get("disaster")) else 1.0)) * font_scale))
            p.setPen(pen)
            p.setBrush(QBrush(fill))
            p.drawRoundedRect(rect, 6 * font_scale, 6 * font_scale)

            # 省名（居中偏上）
            p.setPen(QColor("#29241d"))
            p.setFont(font_name)
            name_rect = QRectF(x, y + 7 * scale_y,
                               CELL_W * scale_x, 24 * scale_y)
            p.drawText(name_rect, Qt.AlignHCenter | Qt.AlignVCenter, prov)

            # 次行：渠帅之名 / 警讯 / 政区注
            p.setFont(font_sub)
            sub_rect = QRectF(x, y + 36 * scale_y,
                              CELL_W * scale_x, 22 * scale_y)
            if self.view_mode == "administrative":
                prefectures = self.administration.get(prov, {}).get("prefectures", [])
                p.setPen(QColor("#71624d") if prefectures else QColor("#b0a898"))
                p.drawText(sub_rect, Qt.AlignHCenter | Qt.AlignVCenter,
                           f"{len(prefectures)}府" if prefectures else "府数未载")
            elif sig.get("rebel"):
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
                flag_rect = QRectF(x + (CELL_W - 26) * scale_x,
                                   y - 8 * scale_y, 26 * scale_x,
                                   24 * scale_y)
                p.setPen(QPen(QColor("#8f2f22"), 1.0))
                p.setBrush(QBrush(QColor("#b03d2e")))
                p.drawRect(flag_rect)
                p.setPen(QColor("#f7f1e3"))
                p.setFont(font_flag)
                p.drawText(flag_rect, Qt.AlignHCenter | Qt.AlignVCenter, "寇")

        # 图例一行
        p.setPen(QColor("#8b8071"))
        p.setFont(font_sub)
        legend_y = origin_y + ROWS * (CELL_H + GAP_Y) * scale_y + 4 * scale_y
        p.drawText(
            QRectF(0, legend_y, self.width(), 44 * scale_y),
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
            _field(r, "leader_name", "")
            for r in self._rebels
            if _field(r, "region", "") == prov
            and _field(r, "status", "") == "猖獗"
        ]
        return "、".join(n for n in names if n) or "渠帅"

    # —— 悬停 ——

    def mouseMoveEvent(self, event):
        prov = self._cell_at(event.position())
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

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            province = self._cell_at(event.position())
            if province:
                self.set_selected_province(province)
                self.setFocus(Qt.MouseFocusReason)
                event.accept()
                return
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        col, row = PROVINCE_GRID[self.selected_province]
        delta = {
            Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0),
            Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1),
        }.get(event.key())
        if delta:
            dx, dy = delta
            target = next((name for name, (candidate_col, candidate_row)
                           in PROVINCE_GRID.items()
                           if (candidate_col, candidate_row) == (col + dx, row + dy)), None)
            if target:
                self.set_selected_province(target)
                event.accept()
                return
        elif event.key() == Qt.Key_Home:
            self.set_selected_province(next(iter(PROVINCE_GRID)))
            event.accept()
            return
        elif event.key() == Qt.Key_End:
            self.set_selected_province(list(PROVINCE_GRID)[-1])
            event.accept()
            return
        super().keyPressEvent(event)


class _MapSearchEdit(QLineEdit):
    """Keep Return scoped to search instead of accepting its containing dialog."""

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.returnPressed.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class ProvinceMapDialog(QDialog):
    """交互舆图：示意图、查询、态势与行政详情并列展示。"""

    def __init__(self, events, rebels, wokou_active=False,
                 steppe_khan="", steppe_strength=0.0, year=0, minli=60.0,
                 parent=None, administration=None):
        super().__init__(parent)
        self.setWindowTitle("舆图 · 两京一十三省")
        layout, _footer = setup_popup_shell(
            self, 1080, 700, scrollable=False,
        )

        widget = ProvinceMapWidget(
            events, rebels, wokou_active=wokou_active,
            steppe_khan=steppe_khan, steppe_strength=steppe_strength,
            year=year, minli=minli, administration=administration,
        )
        self.map_widget = widget

        head = QLabel(self._summary_text(widget))
        head.setObjectName("hint_label")
        head.setWordWrap(True)
        layout.addWidget(head)

        toolbar = QHBoxLayout()
        self.search_input = _MapSearchEdit()
        self.search_input.setObjectName("province_map_search")
        self.search_input.setPlaceholderText("搜索省名或府名，如：浙江 / 杭州府")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.returnPressed.connect(self.locate_query)
        toolbar.addWidget(self.search_input, 1)
        self.search_button = QPushButton("定位")
        self.search_button.clicked.connect(self.locate_query)
        toolbar.addWidget(self.search_button)

        self.mode_group = QButtonGroup(self)
        self.situation_button = QPushButton("态势")
        self.admin_button = QPushButton("行政")
        for button, mode in ((self.situation_button, "situation"),
                              (self.admin_button, "administrative")):
            button.setCheckable(True)
            button.setObjectName("province_map_mode")
            self.mode_group.addButton(button)
            button.clicked.connect(lambda _checked=False, value=mode: self.set_view_mode(value))
            toolbar.addWidget(button)
        self.situation_button.setChecked(True)
        layout.addLayout(toolbar)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(widget)
        detail_panel = QWidget()
        detail_layout = QVBoxLayout(detail_panel)
        detail_layout.setContentsMargins(4, 0, 0, 0)
        self.detail_title = QLabel()
        self.detail_title.setObjectName("section_label")
        self.detail_title.setWordWrap(True)
        detail_layout.addWidget(self.detail_title)
        self.detail_heading = QLabel()
        self.detail_heading.setObjectName("hint_label")
        self.detail_heading.setWordWrap(True)
        detail_layout.addWidget(self.detail_heading)
        self.detail_text = QPlainTextEdit()
        self.detail_text.setObjectName("province_map_detail")
        self.detail_text.setReadOnly(True)
        self.detail_text.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        detail_layout.addWidget(self.detail_text, 1)
        splitter.addWidget(detail_panel)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([690, 350])
        layout.addWidget(splitter, 1)

        note = QLabel("点击方格选择政区；悬停可速览，详情常驻显示。府名仅按官制条目列示，方格不代表真实疆界。")
        note.setObjectName("hint_label")
        note.setWordWrap(True)
        layout.addWidget(note)
        widget.provinceSelected.connect(self.update_details)
        self.update_details(widget.selected_province)

    def set_view_mode(self, mode):
        self.map_widget.set_view_mode(mode)
        self.situation_button.setChecked(mode == "situation")
        self.admin_button.setChecked(mode == "administrative")
        self.update_details(self.map_widget.selected_province)

    def locate_query(self):
        query = self.search_input.text().strip()
        if not query:
            return False
        compact_query = query.replace(" ", "").replace("　", "")
        region = next((name for name in PROVINCE_GRID
                       if name == compact_query), None)
        if region is None:
            # Qualify a repeated府名 with its province, e.g. 广西太平府.
            region = next((name for name in PROVINCE_GRID
                           if compact_query.startswith(name)
                           and any(compact_query[len(name):] in prefecture
                                   for prefecture in self.map_widget.administration.get(
                                       name, {}).get("prefectures", []))), None)
        if region is None:
            exact_matches = [
                name for name in PROVINCE_GRID
                if compact_query in self.map_widget.administration.get(name, {}).get(
                    "prefectures", [])
            ]
            partial_matches = exact_matches or [
                name for name in PROVINCE_GRID
                if any(compact_query in prefecture for prefecture in
                       self.map_widget.administration.get(name, {}).get(
                           "prefectures", []))
            ]
            if len(partial_matches) > 1:
                self.search_input.setToolTip(
                    "府名不唯一，匹配：" + "、".join(partial_matches)
                    + "；请加省名限定"
                )
                return False
            region = partial_matches[0] if partial_matches else None
        if region is None:
            self.search_input.setToolTip("未找到匹配的政区或府名")
            return False
        self.search_input.setToolTip("")
        self.map_widget.set_selected_province(region)
        return True

    def update_details(self, province):
        signal = self.map_widget.signals.get(province, {})
        administration = self.map_widget.administration.get(province)
        prefectures = administration.get("prefectures", []) if administration else []
        mode = self.map_widget.view_mode
        risk = []
        if signal.get("rebel"):
            risk.append(f"流寇：{self.map_widget._rebel_leader(province)}")
        if signal.get("disaster"):
            risk.append("近年有灾异或兵燹纪事")
        if self.map_widget._north_alert() and province in NORTH_PROVINCES:
            risk.append(f"北疆警讯：{self.map_widget.steppe_khan}势力压境")
        if self.map_widget.wokou_active and province in COAST_PROVINCES:
            risk.append("海疆警讯：倭警未息")
        self.detail_title.setText(province)
        if mode == "administrative":
            self.detail_heading.setText(
                (f"所属府 {len(prefectures)} 处" if administration else "所属府与官员快照未提供")
                + "　·　风险信号：" + ("；".join(risk) if risk else "未见现有警讯")
            )
            lines = ["所属府："]
            if prefectures:
                lines.append("、".join(prefectures))
            else:
                lines.append("暂无府名资料")
            lines.extend(["", "现任地方官："])
            officials = administration.get("officials", []) if administration else []
            if officials:
                for officer in officials:
                    title = officer.get("title") or officer.get("post") or "官职不详"
                    if officer.get("vacant"):
                        holder = "空缺"
                    elif officer.get("unknown"):
                        holder = "姓名不详（官员档案缺失）"
                    else:
                        holder = str(officer.get("name") or "姓名不详")
                    rank = officer.get("rank") or "品级未载"
                    lines.append(f"{title}：{holder}（{rank}）")
            else:
                lines.append("暂无官员席位快照")
            lines.extend(["", "近期纪事："])
            recent_events = signal.get("events", [])
            if recent_events:
                for time_text, event_text in recent_events:
                    prefix = f"{time_text}　" if time_text else ""
                    lines.append(f"· {prefix}{event_text}")
            else:
                lines.append("暂无相关纪事")
            lines.extend(["", "图例：朱旗＝流寇蜂起；朱框＝灾异兵燹；北尘＝虏警；沙晕＝倭警。"])
        else:
            self.detail_heading.setText("风险信号：" + ("；".join(risk) if risk else "未见现有警讯"))
            lines = ["图例：朱旗＝流寇蜂起；朱框＝灾异兵燹；北尘＝虏警；沙晕＝倭警。", "", "近期纪事："]
            recent_events = signal.get("events", [])
            if recent_events:
                lines.extend(f"· {time_text}　{event_text}" for time_text, event_text in recent_events)
            else:
                lines.append("暂无相关纪事")
        self.detail_text.setPlainText("\n".join(lines))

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
