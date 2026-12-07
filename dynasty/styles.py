# -*- coding: utf-8 -*-
"""主题样式「素笺·墨印」：宣纸素底、墨色层次、发丝线，朱砂仅作点睛。

配色约定（图表等自绘控件请保持一致）：
    纸  #f3efe6  页面底色          面  #faf8f1  卡片 / 表格底
    墨  #29241d  正文              次  #8b8071  弱化文字
    界  #e2dbca  发丝线            朱  #b03d2e  唯一强调色（印章朱）
    漆  #2b2620  匾额深底          金  #a8874a  仅匾额描边等微量点缀

国势随色（五期）：强调色随国运档位微移——隆平朱色如常、危世朱黯纸灰；
只动强调/纸面/弱化三组色，版式与墨色层次不变（见 THEME_BANDS）。
"""
from PySide6.QtWidgets import QApplication

# 国势档位 → 主题色组：朱（强调）、朱深（按压）、悬停底、纸面、弱化字、
# 匾额描边。平档即建局配色；隆平纸面微暖、危世朱转黯而纸面泛灰。
THEME_BANDS = {
    "隆": {
        "ACCENT": "#bb4a30",
        "ACCENT_DARK": "#93301f",
        "HOVER_BG": "#f8f1ec",
        "PRESSED_BG": "#f2e3dd",
        "PAPER": "#f6f1e3",
        "MUTED": "#8b8071",
        "BANNER_BORDER": "#bb9a52",
    },
    "平": {
        "ACCENT": "#b03d2e",
        "ACCENT_DARK": "#8f2f22",
        "HOVER_BG": "#f8f1ec",
        "PRESSED_BG": "#f2e3dd",
        "PAPER": "#f3efe6",
        "MUTED": "#8b8071",
        "BANNER_BORDER": "#a8874a",
    },
    "衰": {
        "ACCENT": "#a03a2c",
        "ACCENT_DARK": "#7e2c21",
        "HOVER_BG": "#f5efe9",
        "PRESSED_BG": "#efe1da",
        "PAPER": "#f1ede4",
        "MUTED": "#857b6d",
        "BANNER_BORDER": "#94794e",
    },
    "危": {
        "ACCENT": "#8a3226",
        "ACCENT_DARK": "#6e2620",
        "HOVER_BG": "#f2ece5",
        "PRESSED_BG": "#ebdbd3",
        "PAPER": "#eeeae1",
        "MUTED": "#7d7466",
        "BANNER_BORDER": "#7d6a4e",
    },
}


def theme_band_for_hp(hp):
    """国运值 → 主题档位（隆/平/衰/危；None 取平档即建局配色）。"""
    if hp is None:
        return "平"
    try:
        hp = float(hp)
    except (TypeError, ValueError):
        return "平"
    if hp >= 75:
        return "隆"
    if hp >= 40:
        return "平"
    if hp >= 20:
        return "衰"
    return "危"


class StylesMixin:
    """古风主题 QSS 样式（素笺墨印 · 宋式极简；国势随色）。"""

    def apply_stylesheet(self, hp=None):
        """按国运档位施主题：隆平朱暖、危世朱黯纸灰（档内不重施）。"""
        band_key = theme_band_for_hp(hp)
        self._style_band = band_key   # 档位标记随施色更新（app.update_ui 比对）
        band = THEME_BANDS[band_key]
        app = QApplication.instance()
        qss = """
        /* ===== 全局：素笺 · 墨印 ===== */
        QWidget {
            background-color: @PAPER;
            color: #29241d;
            font-family: "KaiTi", "STKaiti", "楷体", "FangSong", "仿宋", serif;
            font-size: 14px;
        }
        QMainWindow, QDialog {
            background-color: @PAPER;
        }

        /* ── 开始界面 ─────────────────────────── */
        QLabel#seal_label {
            background-color: @ACCENT;
            color: #f7f1e3;
            border-radius: 10px;
            font-size: 38px;
            font-weight: bold;
            padding: 18px 14px;
        }
        QLabel#title_label {
            font-size: 30px;
            font-weight: bold;
            color: #29241d;
        }
        QLabel#subtitle_label {
            color: @MUTED;
            font-size: 14px;
        }
        QFrame#start_card {
            background-color: #faf8f1;
            border: 1px solid #e2dbca;
            border-radius: 10px;
        }
        QLabel#form_caption {
            color: @MUTED;
            font-size: 13px;
        }

        /* ── 主界面匾额：墨漆描金 ─────────────── */
        QLabel#reign_banner {
            font-size: 24px;
            font-weight: bold;
            color: #f2e8d5;
            padding: 12px 0;
            border: 1px solid @BANNER_BORDER;
            border-radius: 8px;
            background-color: #2b2620;
            qproperty-alignment: AlignCenter;
        }

        /* ── 数据条 ───────────────────────────── */
        QFrame#stat_strip {
            background-color: #faf8f1;
            border: 1px solid #e2dbca;
            border-radius: 8px;
        }
        QLabel#stat_caption {
            color: @MUTED;
            font-size: 12px;
        }
        QLabel#stat_value {
            color: #29241d;
            font-size: 17px;
            font-weight: bold;
        }
        QLabel#hero_caption {
            color: @MUTED;
            font-size: 13px;
        }
        QLabel#hero_value {
            color: #29241d;
            font-size: 28px;
            font-weight: bold;
        }
        QFrame#stat_vline {
            background-color: #e2dbca;
            max-width: 1px;
        }

        /* ── 节标题：朱钉一粒 ─────────────────── */
        QLabel#section_label {
            color: #29241d;
            font-size: 14px;
            font-weight: bold;
            padding: 2px 0 4px 10px;
            border-left: 3px solid @ACCENT;
            border-bottom: 1px solid #e2dbca;
            margin-bottom: 6px;
        }
        QLabel#hint_label {
            color: @MUTED;
            font-size: 12px;
        }

        /* ── 输入框与下拉 ─────────────────────── */
        QLineEdit {
            background-color: #faf8f1;
            border: 1px solid #e2dbca;
            border-radius: 6px;
            padding: 7px 10px;
            color: #29241d;
            selection-background-color: @ACCENT;
            selection-color: #f7f1e3;
        }
        QLineEdit:focus {
            border: 1px solid @ACCENT;
            background-color: #ffffff;
        }
        QComboBox {
            background-color: #faf8f1;
            border: 1px solid #e2dbca;
            border-radius: 6px;
            padding: 6px 10px;
            color: #29241d;
        }
        QComboBox:hover {
            border: 1px solid #b6ab97;
        }
        QComboBox:focus {
            border: 1px solid @ACCENT;
        }
        QComboBox::drop-down {
            border: none;
            width: 26px;
        }
        QComboBox::down-arrow {
            image: none;
            border-left: 4px solid transparent;
            border-right: 4px solid transparent;
            border-top: 5px solid @MUTED;
            margin-right: 8px;
        }
        QComboBox QAbstractItemView {
            background-color: #faf8f1;
            border: 1px solid #e2dbca;
            color: #29241d;
            selection-background-color: @PRESSED_BG;
            selection-color: @ACCENT_DARK;
            outline: none;
        }

        /* ── 按钮：朱印主键 + 素笺描边键 ──────── */
        QPushButton {
            background-color: transparent;
            border: 1px solid #c9c0ac;
            border-radius: 6px;
            color: #29241d;
            padding: 7px 18px;
            font-size: 14px;
        }
        QPushButton:hover {
            border: 1px solid @ACCENT;
            color: @ACCENT;
            background-color: @HOVER_BG;
        }
        QPushButton:pressed {
            background-color: @PRESSED_BG;
            border: 1px solid @ACCENT_DARK;
            color: @ACCENT_DARK;
        }
        QPushButton:disabled {
            color: #b9b0a0;
            border: 1px solid #e2dbca;
        }
        QPushButton#primary_btn {
            background-color: @ACCENT;
            border: 1px solid @ACCENT;
            color: #f7f1e3;
            font-weight: bold;
        }
        QPushButton#primary_btn:hover {
            background-color: @ACCENT;
            border: 1px solid @ACCENT;
            color: #ffffff;
        }
        QPushButton#primary_btn:pressed {
            background-color: @ACCENT_DARK;
            border: 1px solid @ACCENT_DARK;
            color: #f7f1e3;
        }
        QPushButton#ghost_small_btn {
            padding: 5px 10px;
            font-size: 12px;
            color: @MUTED;
            border: 1px solid #e2dbca;
        }
        QPushButton#ghost_small_btn:hover {
            color: @ACCENT;
            border: 1px solid @ACCENT;
            background-color: @HOVER_BG;
        }
        QPlainTextEdit {
            background-color: #faf8f1;
            border: 1px solid #e2dbca;
            border-radius: 6px;
            color: #29241d;
            selection-background-color: @PRESSED_BG;
            selection-color: @ACCENT_DARK;
        }

        /* ── 标签页：墨字朱线 ─────────────────── */
        QTabWidget::pane {
            border: 1px solid #e2dbca;
            border-radius: 8px;
            background: #f6f3ea;
            top: -1px;
        }
        QTabBar {
            background: transparent;
            font-size: 14px;
        }
        QTabBar::tab {
            background: transparent;
            color: @MUTED;
            padding: 8px 20px;
            margin-right: 4px;
            border: none;
            border-bottom: 2px solid transparent;
            border-top-left-radius: 6px;
            border-top-right-radius: 6px;
        }
        QTabBar::tab:hover {
            color: #29241d;
            background: #ede8da;
        }
        QTabBar::tab:selected {
            color: #29241d;
            font-weight: bold;
            border-bottom: 2px solid @ACCENT;
            background: transparent;
        }

        /* ── 表格与树：素面细线 ───────────────── */
        QTableWidget, QTreeWidget {
            background-color: #faf8f1;
            gridline-color: #ece5d4;
            border: 1px solid #e2dbca;
            border-radius: 6px;
            color: #29241d;
            selection-background-color: @PRESSED_BG;
            selection-color: #29241d;
            alternate-background-color: #f5f1e6;
        }
        QHeaderView {
            background: #f0ebdd;
            border: none;
        }
        QHeaderView::section {
            background-color: #f0ebdd;
            color: #6f675a;
            padding: 7px 6px;
            border: none;
            border-bottom: 1px solid #d8d0bc;
            font-size: 13px;
        }
        QTableWidget::item, QTreeWidget::item {
            padding: 4px 6px;
            color: #29241d;
        }
        QTableWidget::item:alternate, QTreeWidget::item:alternate {
            background-color: #f5f1e6;
        }
        QTableWidget::item:selected, QTreeWidget::item:selected,
        QTreeWidget::item:selected:active, QTreeWidget::item:selected:!active {
            background-color: @PRESSED_BG;
            color: @ACCENT_DARK;
        }
        QTableWidget::item:hover, QTreeWidget::item:hover {
            background-color: #f0ebdd;
        }
        QTableCornerButton::section {
            background-color: #f0ebdd;
            border: none;
        }
        /* 不可为 QTreeWidget::branch 设任何样式——一旦定义而未给
        branch:closed / branch:open 提供图片，Qt 将不再绘制树控件默认的
        展开/折叠箭头（宗亲世系树的展开按钮会因此消失） */

        /* ── 滑块：细轨朱线 ───────────────────── */
        QSlider {
            background: transparent;
        }
        QSlider::groove:horizontal {
            border: none;
            height: 4px;
            border-radius: 2px;
            background: #e2dbca;
        }
        QSlider::sub-page:horizontal {
            background: @ACCENT;
            border-radius: 2px;
        }
        QSlider::handle:horizontal {
            background: #faf8f1;
            border: 2px solid @ACCENT;
            width: 14px;
            height: 14px;
            margin: -6px 0;
            border-radius: 7px;
        }
        QSlider::handle:horizontal:hover {
            background: @PRESSED_BG;
        }
        QSlider::add-page:horizontal {
            background: #e2dbca;
            border-radius: 2px;
        }

        /* ── 滚动条与分割线：隐形轻量 ─────────── */
        QScrollBar:vertical {
            background: transparent;
            width: 8px;
            margin: 0;
        }
        QScrollBar::handle:vertical {
            background: #d8d0bc;
            border-radius: 4px;
            min-height: 24px;
        }
        QScrollBar::handle:vertical:hover { background: @ACCENT; }
        QScrollBar:horizontal {
            background: transparent;
            height: 8px;
            margin: 0;
        }
        QScrollBar::handle:horizontal {
            background: #d8d0bc;
            border-radius: 4px;
            min-width: 24px;
        }
        QScrollBar::handle:horizontal:hover { background: @ACCENT; }
        QScrollBar::add-line, QScrollBar::sub-line {
            width: 0; height: 0;
        }
        QScrollBar::add-page, QScrollBar::sub-page {
            background: transparent;
        }

        /* ── 宗藩页：紧凑列表 + 世系主区 ───────── */
        QLabel#fief_title {
            color: #29241d;
            font-size: 15px;
            font-weight: bold;
            padding: 2px 0 4px 10px;
            border-left: 3px solid @ACCENT;
            border-bottom: 1px solid #e2dbca;
        }
        QLabel#fief_count_label {
            color: @MUTED;
            font-size: 12px;
        }
        QLabel#fief_panel_caption {
            color: @MUTED;
            font-size: 12px;
            padding: 2px 4px;
        }
        QLabel#fief_detail_banner {
            color: #29241d;
            font-size: 13px;
            padding: 7px 12px;
            border: 1px solid #e2dbca;
            border-radius: 6px;
            background-color: #faf8f1;
        }
        QLabel#fief_lineage_hint {
            color: @MUTED;
            font-size: 12px;
        }
        QWidget#fief_list_panel, QWidget#fief_lineage_panel {
            background: transparent;
        }
        QTableWidget#fief_table {
            font-size: 12px;
            gridline-color: transparent;
        }
        QTableWidget#fief_table::item {
            padding: 2px 4px;
        }
        QTableWidget#fief_table QHeaderView::section {
            font-size: 12px;
            padding: 5px 4px;
        }
        QTreeWidget#fief_lineage_tree {
            font-size: 13px;
        }
        QSplitter::handle {
            background: #e2dbca;
        }
        QSplitter::handle:hover {
            background: @ACCENT;
        }
        QSplitter::handle:horizontal { width: 3px; }
        QSplitter::handle:vertical { height: 3px; }

        /* ── 人物详情 · 家族世系图 ────────────── */
        QScrollArea#lineage_chart_scroll {
            background-color: #faf8f1;
            border: 1px solid #e2dbca;
            border-radius: 6px;
        }
        QScrollArea#lineage_chart_scroll > QWidget > QWidget {
            background-color: #faf8f1;
        }
        QWidget#lineage_chart {
            background-color: #faf8f1;
        }
        QWidget#person_detail_page {
            background-color: #f6f3ea;
        }
        QScrollArea#popup_scroll {
            background-color: transparent;
            border: none;
        }
        QWidget#popup_content {
            background-color: transparent;
        }
        QLabel#lineage_chart_hint {
            color: @MUTED;
            font-size: 12px;
        }
        QPushButton#lineage_fullscreen_btn {
            padding: 2px 6px;
            font-size: 14px;
            min-width: 32px;
        }

        /* ── 金榜（登科录弹窗）：黄绫底、墨字 ─── */
        QLabel#jinbang_banner {
            background-color: #f0e2b6;
            border: 2px solid #c9a94e;
            border-radius: 6px;
            color: #4a3413;
            font-size: 19px;
            font-weight: bold;
            padding: 10px 12px;
            qproperty-alignment: AlignCenter;
        }
        QTableWidget#jinbang_table {
            background-color: #fbf7e8;
            alternate-background-color: #f6efdb;
        }
        QTableWidget#jinbang_table QHeaderView::section {
            background-color: #efe3ba;
            color: #5a4a1e;
            border-bottom: 1px solid #d9c68a;
        }

        /* ── 提示框 ───────────────────────────── */
        QToolTip {
            background-color: #faf8f1;
            border: 1px solid #d8d0bc;
            color: #29241d;
            padding: 4px 8px;
        }
        """
        # 长 token 先替换：@ACCENT_DARK 含 @ACCENT 前缀，次序颠倒会误替换
        for token in sorted(band, key=len, reverse=True):
            qss = qss.replace("@" + token, band[token])
        app.setStyleSheet(qss)
