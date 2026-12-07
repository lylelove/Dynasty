# -*- coding: utf-8 -*-
"""主窗口、各界面 Tab、对话框与 UI 刷新；编排年度循环。"""
import html
import os

from PySide6.QtWidgets import (
    QMainWindow, QStackedWidget, QWidget, QVBoxLayout,
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QFormLayout,
    QHeaderView, QTabWidget, QTableWidget, QSlider, QTableWidgetItem,
    QTreeWidget, QTreeWidgetItem, QComboBox, QSplitter, QAbstractItemView,
    QFrame, QGridLayout, QProgressBar,
    QScrollArea, QListWidget, QTextBrowser,
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont

from dynasty.lineage_chart import LineageChartPanel
from dynasty.fortune_chart import FortuneChartDialog, DimensionChartDialog
from dynasty.mixins.career import (
    CareerMixin, PIN_DISPLAY, scholar_aged_out_display,
)
from dynasty.mixins.court import ALL_POSTS, CourtMixin, post_display
from dynasty.mixins.dynasty_logic import DynastyLogicMixin
from dynasty.mixins.emperor import EmperorMixin
from dynasty.mixins.eunuch import EunuchMixin
from dynasty.mixins.events import EventsMixin
from dynasty import flavor as fl
from dynasty.mixins.omen import OmenMixin
from dynasty.mixins.exam import ExamMixin, scholar_rank_display, scholar_tier_display, scholar_waiting_status_display
from dynasty.mixins.family import FamilyMixin
from dynasty.mixins.local_gov import LocalGovMixin
from dynasty.mixins.military import MilitaryMixin
from dynasty.mixins.naming import NamingMixin
from dynasty.mixins.nobility import NobilityMixin
from dynasty.mixins.party import PartyMixin
from dynasty.mixins.succession import SuccessionMixin
from dynasty.mixins.titles import TitlesMixin
from dynasty.mixins.dimensions import DimensionsMixin
from dynasty.mixins.finance import FinanceMixin
from dynasty.mixins.rebellion import RebellionMixin
from dynasty.mixins.rebel_decision_ui import RebelDecisionUiMixin
from dynasty.mixins.foreign import ForeignMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin
from dynasty.styles import StylesMixin, theme_band_for_hp
from dynasty.dialogs import (
    add_detail_heading, create_detail_dialog, create_popup_dialog,
    keep_detail_table_visible,
)
from dynasty.history_search import HistorySearchDialog
from dynasty.chronicle_table import ChronicleTable


_CN_DIGITS = "零一二三四五六七八九"


def cn_year(n):
    """阿拉伯纪年转汉字（元/三/二十三），上限九十九。"""
    if n <= 0 or n >= 100:
        return str(n)
    if n < 10:
        return _CN_DIGITS[n]
    if n == 10:
        return "十"
    if n < 20:
        return "十" + _CN_DIGITS[n % 10]
    tens, ones = divmod(n, 10)
    return _CN_DIGITS[tens] + "十" + (_CN_DIGITS[ones] if ones else "")


class DynastyApp(
    ResourcesMixin,
    GameStateMixin,
    StylesMixin,
    NamingMixin,
    TitlesMixin,
    FamilyMixin,
    SuccessionMixin,
    EventsMixin,
    OmenMixin,
    CourtMixin,
    EmperorMixin,
    DynastyLogicMixin,
    LocalGovMixin,
    MilitaryMixin,
    NobilityMixin,
    EunuchMixin,
    CareerMixin,
    ExamMixin,
    PartyMixin,
    DimensionsMixin,
    FinanceMixin,
    RebellionMixin,
    RebelDecisionUiMixin,
    ForeignMixin,
    HaremMixin,
    PersistenceMixin,
    QMainWindow,
):
    """王朝模拟主窗口：组合各功能 Mixin，负责界面与年度主循环编排。"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("王朝 V1.00")
        self.resize(1120, 720)
        self.setMinimumSize(960, 640)

        # Initialize Game State
        self.init_game_state()

        # Central stacked widget
        self.stacked_widget = QStackedWidget()
        self.setCentralWidget(self.stacked_widget)

        # Start Screen
        self.start_screen = QWidget()
        self.setup_start_screen()
        self.stacked_widget.addWidget(self.start_screen)

        # Main Game Screen
        self.main_game_screen = QWidget()
        self.setup_main_game_screen()
        self.stacked_widget.addWidget(self.main_game_screen)

        # Initially show start screen
        self.stacked_widget.setCurrentIndex(0)

        # Dialogs
        self.setup_dialogs()

        # 古风主题样式（墨底金边 · 朱漆宫墙）；_style_band 由 apply_stylesheet 记档
        self.apply_stylesheet()

        # Auto-run timer
        self.auto_run = False
        self.auto_speed = 1          # 倍速（1/2/4/8×：缩短步进间隔）
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.auto_run_step)

    def setup_dialogs(self):
        # End Game Dialog
        self.end_game_dialog, end_game_layout, end_btn_row = create_popup_dialog(
            self, "结束", 860, 580, scrollable=False, close_text=None,
        )

        self.end_game_tabs = QTabWidget()

        # Emperor List Tab
        self.end_game_emp_tab = QWidget()
        end_game_emp_layout = QVBoxLayout()
        self.dialog_emperor_list_table = QTableWidget()
        self.dialog_emperor_list_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.dialog_emperor_list_table.setColumnCount(10)
        self.dialog_emperor_list_table.setHorizontalHeaderLabels(
            ["序号", "庙号", "谥号", "姓名", "年龄", "年号", "纪年", "治国手腕", "史书评价", "陵寝"]
        )
        self.dialog_emperor_list_table.verticalHeader().setVisible(False)
        self.dialog_emperor_list_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.dialog_emperor_list_table.cellClicked.connect(self.on_emperor_table_clicked)
        end_game_emp_layout.addWidget(self.dialog_emperor_list_table)
        self.end_game_emp_tab.setLayout(end_game_emp_layout)

        # Events Tab
        self.end_game_event_tab = QWidget()
        end_game_event_layout = QVBoxLayout()
        self.dialog_event_table = QTableWidget()
        self.dialog_event_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.dialog_event_table.setColumnCount(3)
        self.dialog_event_table.setHorizontalHeaderLabels(["时间", "皇帝", "事件"])
        self.dialog_event_table.verticalHeader().setVisible(False)
        self.dialog_event_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        end_game_event_layout.addWidget(self.dialog_event_table)
        self.end_game_event_tab.setLayout(end_game_event_layout)

        # 名臣列传 Tab（左名录右传文；传中人名可点开详情）
        self.end_game_bio_tab = QWidget()
        bio_layout = QHBoxLayout()
        self.bio_list = QListWidget()
        self.bio_list.setMaximumWidth(230)
        self.bio_list.currentRowChanged.connect(self._on_bio_selected)
        self.bio_text = QTextBrowser()
        self.bio_text.setOpenExternalLinks(False)
        self.bio_text.anchorClicked.connect(
            lambda url: self._on_person_link_activated(url.toString())
        )
        bio_layout.addWidget(self.bio_list)
        bio_layout.addWidget(self.bio_text, 1)
        self.end_game_bio_tab.setLayout(bio_layout)

        # 国史凡例 Tab（终局修史之叙：本纪/志/表/列传，卷数据一朝实况计出）
        self.end_game_shifa_tab = QWidget()
        shifa_layout = QVBoxLayout()
        self.shifa_text = QTextBrowser()
        self.shifa_text.setOpenExternalLinks(False)
        shifa_layout.addWidget(self.shifa_text)
        self.end_game_shifa_tab.setLayout(shifa_layout)

        self.end_game_tabs.addTab(self.end_game_emp_tab, "皇帝列表")
        self.end_game_tabs.addTab(self.end_game_event_tab, "王朝纪事")
        self.end_game_tabs.addTab(self.end_game_bio_tab, "名臣列传")
        self.end_game_tabs.addTab(self.end_game_shifa_tab, "国史凡例")
        end_game_layout.addWidget(self.end_game_tabs)

        self.end_game_restart_btn = QPushButton("重新开始")
        self.end_game_restart_btn.setObjectName("primary_btn")
        self.end_game_browse_btn = QPushButton("翻阅国史")
        end_btn_row.addWidget(self.end_game_restart_btn)
        end_btn_row.addWidget(self.end_game_browse_btn)

        self.end_game_restart_btn.clicked.connect(self.dio2)
        # 「翻阅国史」与点 X 关闭同走 rejected：留在主界面翻阅本局史料
        self.end_game_browse_btn.clicked.connect(self.end_game_dialog.reject)
        self.end_game_dialog.rejected.connect(self.enter_history_browse_mode)

    def enter_history_browse_mode(self):
        """亡国后翻阅国史：主界面下方「自动运行」换为「重新开始」。"""
        self.auto_run_btn.hide()
        self.restart_btn.show()

    def exit_history_browse_mode(self):
        self.restart_btn.hide()
        self.auto_run_btn.show()

    def setup_start_screen(self):
        """开始界面：素笺留白，朱印点题，表单收于一张卡片。"""
        layout = QVBoxLayout(self.start_screen)
        layout.setContentsMargins(60, 36, 60, 40)
        layout.setSpacing(0)

        layout.addStretch(3)

        # 朱文印章即标题
        seal = QLabel("王\n朝")
        seal.setObjectName("seal_label")
        seal.setAlignment(Qt.AlignCenter)
        seal.setFixedSize(96, 132)
        layout.addWidget(seal, 0, Qt.AlignHCenter)

        subtitle = QLabel("一代天骄　执掌乾坤")
        subtitle.setObjectName("subtitle_label")
        subtitle.setAlignment(Qt.AlignCenter)
        layout.addSpacing(16)
        layout.addWidget(subtitle)

        layout.addSpacing(30)

        card = QFrame()
        card.setObjectName("start_card")
        card.setFixedWidth(432)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(26, 22, 26, 24)
        card_layout.setSpacing(13)

        def add_form_row(caption, field, refresh_btn):
            row = QHBoxLayout()
            row.setSpacing(10)
            cap = QLabel(caption)
            cap.setObjectName("form_caption")
            cap.setFixedWidth(44)
            refresh_btn.setObjectName("ghost_small_btn")
            row.addWidget(cap)
            row.addWidget(field, 1)
            row.addWidget(refresh_btn)
            card_layout.addLayout(row)

        self.dynasty_input = QLineEdit()
        self.dynasty_input.setReadOnly(True)
        self.dynasty_btn = QPushButton("另换")
        add_form_row("国号", self.dynasty_input, self.dynasty_btn)

        self.emperor_input = QLineEdit()
        self.emperor_input.setReadOnly(True)
        self.emperor_btn = QPushButton("另换")
        add_form_row("帝名", self.emperor_input, self.emperor_btn)

        self.year_number_input = QLineEdit()
        self.year_number_input.setReadOnly(True)
        self.year_number_btn = QPushButton("另换")
        add_form_row("年号", self.year_number_input, self.year_number_btn)

        # 字辈：下拉备选 + 可刷新随机
        self.zibei_combo = QComboBox()
        self.zibei_combo.setEditable(False)
        self.zibei_combo.addItems(self.zibei_options)
        self.zibei_combo.setCurrentIndex(0)
        self.zibei_btn = QPushButton("另换")
        add_form_row("字辈", self.zibei_combo, self.zibei_btn)

        layout.addWidget(card, 0, Qt.AlignHCenter)

        # 开始按钮
        self.start_btn = QPushButton("开 始 游 戏")
        self.start_btn.setObjectName("primary_btn")
        self.start_btn.setFixedWidth(432)
        self.start_btn.setMinimumHeight(44)
        layout.addSpacing(18)
        layout.addWidget(self.start_btn, 0, Qt.AlignHCenter)

        # 取义行：随国号/年号另换实时更新（「国号取『明』重明照世之义 · 年号取…」；
        # 无释可取时退回随机提示）
        self.meaning_hint = QLabel("国号、帝名、年号与字辈皆随机生成，可逐项另换")
        self.meaning_hint.setObjectName("hint_label")
        self.meaning_hint.setAlignment(Qt.AlignCenter)
        self.meaning_hint.setWordWrap(True)
        layout.addSpacing(12)
        layout.addWidget(self.meaning_hint)

        layout.addStretch(4)

        # Connect signals
        self.dynasty_btn.clicked.connect(self._on_start_dynasty_refresh)
        self.emperor_btn.clicked.connect(self.emperor_change_name)
        self.year_number_btn.clicked.connect(self._on_start_nianhao_refresh)
        self.zibei_btn.clicked.connect(self.zibei_change_poem)
        self.start_btn.clicked.connect(self.start_game_from_ui)

    def _on_start_dynasty_refresh(self):
        self.dynasty_change_name()
        self.update_start_meaning_hint()

    def _on_start_nianhao_refresh(self):
        self.yearNumber_change_name()
        self.update_start_meaning_hint()

    def update_start_meaning_hint(self):
        """开始页取义行：国号与年号各释一字之义；无释则退回随机提示。"""
        bits = []
        gm = fl.guohao_meaning(self.dynasty_input.text())
        nm = fl.nianhao_meaning(self.year_number_input.text())
        if gm:
            bits.append("国号" + gm)
        if nm:
            bits.append("年号" + nm)
        self.meaning_hint.setText(
            "　·　".join(bits)
            if bits
            else "国号、帝名、年号与字辈皆随机生成，可逐项另换"
        )

    def start_game_from_ui(self):
        self.zibei_poem = self.zibei_combo.currentText().strip() or self.zibei_options[0]
        if not self.dynasty_input.text().strip():
            self.dynasty_change_name()
        if not self.emperor_input.text().strip():
            self.emperor_change_name()
        if not self.year_number_input.text().strip():
            self.yearNumber_change_name()

        self.dynasty = self.dynasty_input.text().strip()
        self.emperor = self.emperor_input.text().strip()
        self.yearNumber = self.year_number_input.text().strip()
        self.gamestart()
        # 定鼎序幕：开国之叙（出身、定都、国号取义），一局一现
        self.show_founding_prologue()

    def show_founding_prologue(self):
        """定鼎序幕：本朝开基一页（出身/起兵/国号取义/宗庙/尊号大封）。

        文案由 flavor 成句（founding_prologue_paragraphs），数据掷于
        gamestart（founding_origin/region）；读档不弹，惟新开局有之。
        """
        paras = fl.founding_prologue_paragraphs(
            self.dynasty, self.yearNumber, self.emperor_zunhao,
            getattr(self, "founding_origin_text", ""),
            getattr(self, "founding_region", ""),
            has_jue=bool(getattr(self, "military_jue_history", None)),
        )
        dialog, layout, footer = create_popup_dialog(
            self, f"定鼎 · {self.dynasty}", 560, 480,
            close_text=None,
        )

        seal = QLabel("定\n鼎")
        seal.setObjectName("seal_label")
        seal.setAlignment(Qt.AlignCenter)
        seal.setFixedSize(84, 116)
        layout.addWidget(seal, 0, Qt.AlignHCenter)

        title = QLabel(f"开基定鼎 · 大{self.dynasty}太祖")
        title.setObjectName("title_label")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        origin_cap = QLabel(
            f"本朝故事：太祖{getattr(self, 'founding_origin', '')}出身"
            + (f"，起兵于{getattr(self, 'founding_region', '')}" if getattr(self, "founding_region", "") else "")
        )
        origin_cap.setObjectName("hint_label")
        origin_cap.setAlignment(Qt.AlignCenter)
        layout.addWidget(origin_cap)
        layout.addSpacing(8)

        for para in paras:
            lbl = QLabel(para)
            lbl.setWordWrap(True)
            lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
            layout.addWidget(lbl)
            layout.addSpacing(4)

        note = QLabel("出身与起兵之地各局掷定，史馆谓之「本朝故事」。")
        note.setObjectName("hint_label")
        note.setAlignment(Qt.AlignCenter)
        layout.addWidget(note)

        btn = QPushButton("入主社稷")
        btn.setObjectName("primary_btn")
        btn.clicked.connect(dialog.accept)
        footer.addStretch(1)
        footer.addWidget(btn, 0, Qt.AlignHCenter)

        dialog.exec()

    def show_history_search_dialog(self):
        """Open a snapshot-based, read-only search across this game's ledgers."""
        dialog = HistorySearchDialog(self, self)
        dialog.personActivated.connect(self._on_person_link_activated)
        dialog.exec()

    def achange(self, value):
        self.amuse = value
        self.hardworking = 100 - self.amuse
        self.hardworking_slider.setValue(self.hardworking)

    def bchange(self, value):
        self.hardworking = value
        self.amuse = 100 - self.hardworking
        self.amuse_slider.setValue(self.amuse)

    def dio2(self):
        self._close_rebel_decision_dialog()
        self.auto_run = False
        self.timer.stop()
        self.auto_run_btn.setText("自动运行")
        DynastyLogicMixin.dio2(self)
        self._refresh_rebel_decision_ui()

    def gamemin(self):
        if not self.ongame or self.dynasty_die:
            return
        if self.pending_rebel_decision:
            self._pause_for_rebel_decision()
            return
        if self.annual_rebellion_year is not None:
            self.resume_rebel_decision_year()
            return
        # 结束弹窗可同步重开；本年度只可向进入时的历史账落点。
        annual_history = self.dynasty_hp_history

        def annual_stopped():
            # 重开替换历史对象后，旧年度连最后刷新也不可作用于新局。
            if self.dynasty_hp_history is not annual_history:
                return True
            if not self.ongame or self.dynasty_die:
                # 终局已自行关账、记史、停表；只保留本局最后一次刷新。
                self.update_ui()
                return True
            return False

        # 上年实际终值：须在事件、财政、战事等任何本年变化之前冻结。
        # 保留至下一次年结开始，重复刷新/存读档均不改动本年的比较基准。
        self.dims_year_start = dict(self.dims)
        self.year += 1
        self.event_happen()
        self.gamemin_family_aging_death()
        self.gamemin_emperor()
        if annual_stopped():
            return
        self.gamemin_dynasty()
        if annual_stopped():
            return

        if self.emperor_die and self.next_emperor_pid is not None:
            self.auto_accession()

        self.gamemin_family_marriage_birth()
        self.update_crown_prince() # Calls update_heirs internally
        self.gamemin_family_shihao_titles()
        # 宗室政治：贤王辅政/愚王生事（爵位既定、四维之前）
        self._clan_politics()
        # 党争先于朝廷演化：党争去职腾出的缺，同年即由递补链填补
        self.gamemin_party()
        self.gamemin_court()
        self.gamemin_exam()
        self.gamemin_local_gov()
        self.gamemin_military()
        self.gamemin_eunuch()
        # 后妃外戚 → 度支预结 → 流寇 → 外患；战费随后计入当岁，终局亦先收尾。
        self.gamemin_harem()
        self.gamemin_finance(defer_war=True)
        self.gamemin_rebellion()
        if annual_stopped():
            return
        if self.pending_rebel_decision:
            self.annual_rebellion_year = self.year
            self._pause_for_rebel_decision()
            return
        self._complete_annual_after_rebellion(annual_history)

    def _complete_annual_after_rebellion(self, annual_history):
        """原年度后半段；仅普通路径或剿抚续结入口调用一次。"""
        self.gamemin_foreign()
        if self.dynasty_hp_history is not annual_history:
            return
        if not self.ongame or self.dynasty_die:
            self.update_ui()
            return
        self.finish_fiscal_year()
        self.gamemin_omen()
        self.prune_unimportant_people()
        self.dynasty_function_st()
        # 四维结算殿后：当年诸事皆毕，且在 dynasty_function_st 之后补注大势
        self.gamemin_dimensions()
        if self.dynasty_hp_history is annual_history and self.ongame and not self.dynasty_die:
            # 年末仍在位者的实际国运纳入峰谷；不追改已盖棺先帝。
            self.track_reign_dynasty_fortune()
            self.record_dynasty_hp_history()
        self.update_ui()
        # 仅在所有年度系统、年末史账与界面刷新均成功后做非阻断式快照。
        # I/O 异常由 auto_save_after_year 内部吞并并反馈，不影响已结算年度。
        if self.dynasty_hp_history is annual_history and self.ongame and not self.dynasty_die:
            self.auto_save_after_year()

    def update_ui(self):

        self._refresh_rebel_decision_ui()
        # 朝代年号匾额
        era = "元" if self.jinian == 1 else cn_year(self.jinian)
        reign_text = fl.reign_banner_text(self.dynasty, self.yearNumber, era, self.year)
        self.reign_banner.setText(reign_text)

        # 国势随色：主题随国运档位微移（隆平朱暖、危世朱黯纸灰；档内不重施）
        band = theme_band_for_hp(self.dynasty_hp)
        if band != getattr(self, "_style_band", None):
            self._style_band = band
            self.apply_stylesheet(self.dynasty_hp)

        # Update Tab 1
        self.dynasty_label.setText(self.dynasty)
        self.emperor_label.setText(self.emperor)
        self.year_number_label.setText(self.yearNumber)
        self.jinian_label.setText(era)
        self.dynasty_st_label.setText(self.dynasty_st)
        self.emperor_hp_label.setText(fl.hp_display(self.emperor_hp))

        # Event Table：仅显示最新 50 条；完整历史仍保留在 event_happened（结束界面展示全部）
        events = self.event_happened[1:]
        display_events = events[-50:] if len(events) > 50 else events
        # 改元可能原地修改已显示事件的时间字段，增量刷新难以捕捉，
        # 表格至多 50 行，直接全量重建简单可靠
        self.event_table.setRowCount(0)
        for i, ev in enumerate(display_events):
            self.event_table.insertRow(i)
            self.event_table.setItem(i, 0, QTableWidgetItem(ev.get("time", "")))
            self.event_table.setItem(i, 1, QTableWidgetItem(ev.get("emperor", "")))
            self.event_table.setItem(i, 2, QTableWidgetItem(ev.get("event", "")))
            _cat = fl.event_category(ev.get("event", ""))
            _hex = fl.EVENT_CATEGORY_COLORS.get(_cat)
            if _hex and self.event_table.item(i, 2) is not None:
                self.event_table.item(i, 2).setForeground(QColor(_hex))
        if display_events:
            self.event_table.scrollToBottom()

        # Update Tab 2
        self.emp_name_label.setText(self.emperor)
        self.emp_zunhao_label.setText(self.emperor_zunhao)
        self.emp_age_label.setText(fl.age_display(self.emperor_age))
        self.emp_hp_label.setText(fl.hp_display(self.emperor_hp))
        self.emp_ab_label.setText(fl.ab_display(self.emperor_ab))
        traits = self.emperor_traits()
        if hasattr(self, "emp_trait_label"):
            self.emp_trait_label.setText(fl.emperor_traits_text(traits))
            self.emp_trait_label.setToolTip(
                "；".join(fl.EMPEROR_TRAITS[t] for t in traits if t in fl.EMPEROR_TRAITS)
            )
        if hasattr(self, "harem_panel_labels"):
            self.update_harem_ui()

        # Update Tab 3
        self.dyn_name_label.setText(self.dynasty)
        self.dyn_age_label.setText(str(self.dynasty_age))
        self.dyn_st_label.setText(self.dynasty_st)
        if hasattr(self, "dim_bars"):
            self.update_dims_ui()
            self.update_crisis_ui()

        self._emperor_table_fill(self.emperor_list_table)

        # 宗亲/宗藩 UI 较重：仅当前 Tab 或每 5 年全量刷新
        tab_idx = self.tabs.currentIndex() if hasattr(self, "tabs") else 0
        need_family = tab_idx in (3, 4) or (self.year % 5 == 0)
        if need_family and hasattr(self, "family_table"):
            self.family_table.setUpdatesEnabled(False)
            self.family_table.setRowCount(0)
            # 在世 + 有爵/谥/帝系；未封已故支系不入表。
            # 女系宗室（公主/郡主/县主）另列其后（在世或已受封者）
            males = [
                p for p in self.people
                if p.gender == "M" and self.is_important_person(p)
            ]
            females = [
                p for p in self.people
                if p.gender == "F" and (p.is_alive or p.female_rank or p.title_name)
            ]
            rows = males + females
            rows.sort(key=lambda p: (
                0 if self.get_guobie(p) != "未封" else 1,
                self.get_guobie(p),
                p.generation,
                -p.age,
            ))
            for row_idx, p in enumerate(rows):
                self.family_table.insertRow(row_idx)
                self.family_table.setItem(row_idx, 0, QTableWidgetItem(str(p.id)))
                self.family_table.setItem(row_idx, 1, QTableWidgetItem(p.name))
                self.family_table.setItem(row_idx, 2, QTableWidgetItem(str(p.age)))
                title_text = p.title
                if p.gender == "F" and p.married:
                    title_text = (title_text + "　" if title_text else "") + \
                        (f"和亲可汗{p.married}" if p.married == getattr(self, "steppe_heqin_khan", "") and p.married
                         else f"适{p.married}")
                self.family_table.setItem(row_idx, 3, QTableWidgetItem(title_text))
                self.family_table.setItem(row_idx, 4, QTableWidgetItem(self.get_guobie(p)))
                self.family_table.setItem(row_idx, 5, QTableWidgetItem("存活" if p.is_alive else "已故"))
                self.family_table.setItem(row_idx, 6, QTableWidgetItem(p.shihao))
                self.family_table.setItem(row_idx, 7, QTableWidgetItem(str(p.generation)))
                self.family_table.setItem(row_idx, 8, QTableWidgetItem("绝嗣" if p.extinct else ""))
            self.family_table.setUpdatesEnabled(True)
            self.update_family_tree()

        if need_family:
            self.update_fief_list()

        # 朝廷 Tab 同样节流：当前页或每 5 年刷新
        need_court = tab_idx == 5 or (self.year % 5 == 0)
        if need_court and hasattr(self, "court_table"):
            self.update_court_ui()
            if hasattr(self, "eunuch_table"):
                self.update_eunuch_ui()

        # 朋党 Tab 同样节流：当前页或每 5 年刷新
        need_party = tab_idx == 6 or (self.year % 5 == 0)
        if need_party and hasattr(self, "party_table"):
            self.update_party_ui()

        # 地方 Tab 同样节流：当前页或每 5 年刷新
        need_local = tab_idx == 7 or (self.year % 5 == 0)
        if need_local and hasattr(self, "local_table"):
            self.update_local_gov_ui()

        # 武备 Tab 同样节流：当前页或每 5 年刷新
        need_military = tab_idx == 8 or (self.year % 5 == 0)
        if need_military and hasattr(self, "military_table"):
            self.update_military_ui()

        # 科举 Tab 同样节流：当前页或每 5 年刷新
        need_exam = tab_idx == 9 or (self.year % 5 == 0)
        if need_exam and hasattr(self, "exam_table"):
            self.update_exam_ui()

    def update_dims_ui(self):
        """国势四维与国库度支（国祚 Tab，逐年刷新）。"""
        for dim_name, bar in self.dim_bars.items():
            value = self.get_dim(dim_name)
            bar.setValue(int(round(value)))
            grade = self.dim_grade(dim_name)
            prev_value = (getattr(self, "dims_year_start", None) or {}).get(dim_name, value)
            self.dim_value_labels[dim_name].setText(
                fl.dim_bar_text(dim_name, value, prev_value)
            )
        self.treasury_label.setText(fl.fiscal_summary_text(
            getattr(self, "last_fiscal_income", 0.0),
            getattr(self, "last_fiscal_expense", 0.0),
            self.treasury,
            mine_tax=bool(getattr(self, "mine_tax_active", False)),
            extra_tax=bool(getattr(self, "_extra_tax_active", False)),
        ))
        # 民生一行：京师米价 + 民谚（观民瘼之镜）
        if hasattr(self, "livelihood_label"):
            self.livelihood_label.setText(fl.livelihood_summary_text(
                self.get_dim("民力"), self.get_dim("财赋"),
            ))

    def update_crisis_ui(self):
        """危局：边患一行字 + 流寇表（国祚 Tab，逐年刷新）。"""
        parts = []
        if self.steppe_khan:
            s = self.steppe_strength
            grade = "诸部渐附" if s < 45 else ("控弦数十万" if s < 75 else "势凌中原")
            parts.append(fl.steppe_strength_text(self.steppe_khan, self.steppe_strength))
        else:
            parts.append(fl.steppe_strength_text(self.steppe_khan, self.steppe_strength))
        if self.wokou_active:
            parts.append("海上：倭警未息，沿海戒严")
        if self.dynasty_die and self.dynasty_fall_reason:
            parts.append(f"国祚已终：{self.dynasty_st}")
        self.crisis_label.setText("　·　".join(parts))

        self.rebel_table.setRowCount(0)
        rebels = [r for r in self.rebels if r.status == "猖獗"]
        rebels.sort(key=lambda r: -r.strength)
        for i, r in enumerate(rebels):
            self.rebel_table.insertRow(i)
            self.rebel_table.setItem(i, 0, QTableWidgetItem(r.leader_name))
            self.rebel_table.setItem(i, 1, QTableWidgetItem(f"「{r.banner}」"))
            self.rebel_table.setItem(i, 2, QTableWidgetItem(r.region))
            self.rebel_table.setItem(i, 3, QTableWidgetItem(fl.rebel_strength_text(r.strength, r.status)))
        if not rebels:
            self.rebel_table.insertRow(0)
            self.rebel_table.setItem(0, 0, QTableWidgetItem("—— 海内无寇 ——"))
            self.rebel_table.setItem(0, 1, QTableWidgetItem(""))
            self.rebel_table.setItem(0, 2, QTableWidgetItem(""))
            self.rebel_table.setItem(0, 3, QTableWidgetItem(""))

    def update_local_gov_ui(self):
        from dynasty.mixins.local_gov import (
            REGIONS, ZONGDU_AREAS, POST_ZONGDU, region_seats, post_with_seat,
        )

        self.local_summary_label.setText(fl.local_summary_text(self.get_dim("吏治")))
        self.local_table.setRowCount(0)
        row = 0
        # 总督辖区在前（跨省军务），次两京一十三省自高至低（府皆专名）
        for area in ZONGDU_AREAS:
            o = self.get_post_official(area, POST_ZONGDU, 0)
            self.local_table.insertRow(row)
            self._set_local_post_item(row, area, "总督", (area, POST_ZONGDU, 0))
            self._fill_local_table_row(row, o)
            row += 1
        for region in REGIONS:
            for post, seat in region_seats(region):
                o = self.get_post_official(region, post, seat)
                self.local_table.insertRow(row)
                self._set_local_post_item(
                    row, region, post_with_seat(post, seat), (region, post, seat)
                )
                self._fill_local_table_row(row, o)
                row += 1

    def _set_local_post_item(self, row, prov, post, key):
        """地方表省份/职位列：职位项携带席位键，点击弹出该席历任。"""
        self.local_table.setItem(row, 0, QTableWidgetItem(prov))
        post_item = QTableWidgetItem(post)
        post_item.setData(Qt.UserRole, key)
        post_item.setToolTip("点击职位查看该席历任")
        self.local_table.setItem(row, 1, post_item)

    def _fill_local_table_row(self, row, o):
        """地方表一行的官员数据填充（虚位画「—」）。"""
        if o is None:
            self.local_table.setItem(row, 2, QTableWidgetItem("（虚位）"))
            for c in range(3, 8):
                self.local_table.setItem(row, c, QTableWidgetItem("—"))
            return
        name_item = QTableWidgetItem(o.name)
        name_item.setData(Qt.UserRole, o.id)
        name_item.setToolTip("点击姓名查看详情")
        self.local_table.setItem(row, 2, name_item)
        self.local_table.setItem(row, 3, QTableWidgetItem(str(o.age)))
        self.local_table.setItem(row, 4, QTableWidgetItem(fl.ab_table_text(o.ability)))
        self.local_table.setItem(row, 5, QTableWidgetItem(str(max(0, self.year - o.post_since_year))))
        self.local_table.setItem(row, 6, QTableWidgetItem(str(max(0, self.year - o.entry_year))))
        merit_item = QTableWidgetItem(fl.kaoji_band(o.merit))
        merit_item.setToolTip(fl.kaoji_detail_text(o.merit, "政绩"))
        self.local_table.setItem(row, 7, merit_item)

    def on_local_table_clicked(self, row, column):
        # 点姓名 → 官员详情；点职位等其它列 → 该席历任名录
        if column == 2:
            name_item = self.local_table.item(row, 2)
            if name_item:
                oid = name_item.data(Qt.UserRole)
                if oid is not None:
                    self.show_local_official_detail_dialog(int(oid))
                    return
        post_item = self.local_table.item(row, 1)
        if not post_item:
            return
        key = post_item.data(Qt.UserRole)
        if key:
            self.show_local_seat_history_dialog(key)

    def show_local_seat_history_dialog(self, key):
        """弹出某地方席位的历任名录（姓名、能力、任期、去向、谥号）。"""
        from dynasty.mixins.court import format_term_years
        from dynasty.mixins.local_gov import LOCAL_EXIT_LABELS, post_with_seat

        prov, post, index = key
        history = self.local_post_history.get(key) or []
        if isinstance(index, str) and index:
            seat_label = f"{prov} · {post_with_seat(post, index)}"
        else:
            seat_label = f"{prov}{post}"

        dialog, layout, _footer = create_popup_dialog(
            self, f"历任 · {seat_label}", 640, 460,
        )

        section = QLabel(f"历任 · {seat_label}")
        section.setObjectName("section_label")
        layout.addWidget(section)

        holder = self.get_post_official(prov, post, index)
        if holder is not None:
            tenure = max(0, self.year - holder.post_since_year)
            career = max(0, self.year - holder.entry_year)
            holder_row = QHBoxLayout()
            holder_row.setContentsMargins(0, 0, 0, 0)
            holder_row.setSpacing(0)
            holder_prefix = QLabel("现任：")
            holder_row.addWidget(holder_prefix)
            holder_btn = QPushButton(holder.name)
            holder_btn.setFlat(True)
            holder_btn.setCursor(Qt.PointingHandCursor)
            holder_btn.setToolTip("点击姓名查看详情")
            holder_btn.clicked.connect(
                lambda _=False, oid=holder.id: self.show_local_official_detail_dialog(oid)
            )
            holder_row.addWidget(holder_btn)
            holder_suffix = QLabel(
                f"　·　能力 {holder.ability}　·　本任 {tenure} 年　·　仕途 {career} 年"
            )
            holder_row.addWidget(holder_suffix)
            holder_row.addStretch(1)
            layout.addLayout(holder_row)
        else:
            layout.addWidget(QLabel("现任：（虚位）"))

        table = QTableWidget()
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setColumnCount(5)
        table.setHorizontalHeaderLabels(["姓名", "能力", "任期", "去向", "谥号"])
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setRowCount(0)
        for i, rec in enumerate(history):
            table.insertRow(i)
            name_item = QTableWidgetItem(rec["name"])
            name_item.setData(Qt.UserRole, rec.get("mid"))
            name_item.setToolTip("点击姓名查看详情")
            table.setItem(i, 0, name_item)
            table.setItem(i, 1, self._ability_cell(rec.get("ability")))
            table.setItem(
                i, 2,
                QTableWidgetItem(format_term_years(rec["start_year"], rec["end_year"], self.year)),
            )
            exit_txt = LOCAL_EXIT_LABELS.get(rec["exit"], rec["exit"]) or "在任"
            table.setItem(i, 3, QTableWidgetItem(exit_txt))
            person = self.resolve_official_anywhere(rec.get("mid"))
            shi = ""
            if person is not None and not person.is_alive and person.shihao:
                shi = person.shihao
            table.setItem(i, 4, QTableWidgetItem(shi or "—"))
        if history:
            table.scrollToBottom()

        def on_hist_clicked(row, column):
            if column != 0:
                return
            item = table.item(row, 0)
            if not item:
                return
            oid = item.data(Qt.UserRole)
            if oid is not None:
                self.show_local_official_detail_dialog(int(oid))

        table.cellClicked.connect(on_hist_clicked)
        layout.addWidget(table, 1)

        dialog.exec()

    def format_year_era(self, year):
        """绝对纪年 → 年号纪年（如「贞观十二年」）；开国前已任标「开国前」。

        逐年国运账（dynasty_hp_history）在每年结算时记下当年年号与纪年，
        据此可还原历任就任之年的年号；未及入账的年份按当前年号推算。
        纪年以汉字书就，与主界面年号匾额一致。
        """
        if year is None:
            return ""
        if year < 0:
            return "开国前"
        for rec in getattr(self, "dynasty_hp_history", None) or []:
            if rec.get("year") == year:
                nianhao = rec.get("nianhao") or ""
                if not nianhao:
                    return rec.get("time") or ""
                jinian = rec.get("jinian") or self._jinian_from_time(rec.get("time") or "")
                return nianhao + ("元年" if jinian == 1 else f"{cn_year(jinian)}年")
        if year == self.year:
            return self.yearNumber + ("元年" if self.jinian == 1 else f"{cn_year(self.jinian)}年")
        return f"立国{cn_year(year)}年"

    def _jinian_from_time(self, time_str):
        """从旧格式纪年串（如「永元20年」/「贞观元年」）解析纪年数。"""
        if not time_str or time_str.endswith("元年"):
            return 1
        digits = "".join(ch for ch in time_str if ch.isdigit())
        return int(digits) if digits else 1

    def format_appoint_label(self, start_year, birth_year):
        """就任之年与就任年龄（如「贞观十二年·48岁」），供履历表「就任」列。"""
        era = self.format_year_era(start_year)
        age = ""
        if start_year is not None and birth_year is not None:
            age = f"{start_year - birth_year}岁"
        if era and age:
            return f"{era}·{age}"
        return era or age

    def show_local_official_detail_dialog(self, oid):
        """弹出地方官个人详情：履历、材具、政绩、去向等。"""
        from dynasty.mixins.court import format_term_years
        from dynasty.mixins.local_gov import (
            LOCAL_EXIT_LABELS, LOCAL_POST_PINJI, local_official_title, post_with_seat,
        )

        person = self.resolve_official_anywhere(oid)
        if person is None:
            return
        # 该人现为武官（不应发生，武官不与文官互转，防误弹）：改弹武臣详情
        if getattr(person, "is_military", False):
            self.show_military_detail_dialog(person.id)
            return
        # 该人当前已在朝堂为朝臣（升迁后）：改弹朝臣详情
        if not hasattr(person, "province"):
            self.show_minister_detail_dialog(person.id)
            return
        o = person

        dialog, pages = create_detail_dialog(self,
            f"地方官 · {o.name}", 560, 660,
            ("人物详情", "仕途履历", "生平纪略"),
        )
        layout = pages["人物详情"]

        add_detail_heading(layout, "地方官详情")

        form = QFormLayout()
        form.addRow("姓名:", QLabel(o.name))
        self._add_zi_hao_rows(form, o)
        if getattr(o, "origin", ""):
            form.addRow("籍贯:", QLabel(o.origin))
        if getattr(o, "exam_origin", ""):
            form.addRow("出身:", QLabel(o.exam_origin))
        form.addRow("职位:", QLabel(local_official_title(o)))
        form.addRow("品级:", QLabel(LOCAL_POST_PINJI.get(o.post, "—")))
        full_label = QLabel(self.full_official_title(o))
        full_label.setWordWrap(True)
        form.addRow("全衔:", full_label)
        age_now = self.year - o.birth_year if o.is_alive else (
            o.death_year - o.birth_year if o.death_year >= 0 else o.age
        )
        form.addRow("年龄:", QLabel(str(age_now)))
        life = f"{o.birth_year}—{o.death_year}" if o.death_year >= 0 else f"{o.birth_year}—"
        form.addRow("生卒:", QLabel(life))
        if o.is_alive and not o.retired and getattr(o, "awaiting_court", False):
            status = "候擢京朝（征诣阙下）"
        elif o.is_alive and not o.retired:
            status = "在任"
        elif o.is_alive and o.retired:
            status = "去职闲居"
        else:
            status = "已故"
        form.addRow("状态:", QLabel(status))
        form.addRow("能力:", QLabel(str(o.ability)))
        form.addRow(
            fl.KAO_LABEL,
            QLabel(fl.person_kao(
                o.ability, getattr(o, "ambition", None),
                getattr(o, "integrity", None),
                personality=getattr(o, "personality", None),
            )),
        )
        pers_lbl = QLabel(fl.personality_text(getattr(o, "personality", None)))
        if pers_lbl.text():
            pers_lbl.setToolTip(fl.personality_desc(o.personality))
            form.addRow("性情:", pers_lbl)
        jiaoyou_txt = self._jiaoyou_label(o)
        if jiaoyou_txt:
            jiaoyou_lbl = QLabel(jiaoyou_txt)
            jiaoyou_lbl.setWordWrap(True)
            form.addRow("交游:", jiaoyou_lbl)
        form.addRow("考绩:", QLabel(fl.kaoji_detail_text(o.merit)))
        form.addRow("仕途年数:", QLabel(str(max(0, (o.death_year if o.death_year >= 0 else self.year) - o.entry_year))))
        if o.shihao:
            form.addRow("谥号:", QLabel(o.shihao))
        layout.addLayout(form)

        career_layout = pages["仕途履历"]
        add_detail_heading(career_layout, "仕途履历")

        career = []
        ids = getattr(o, "person_ids", {o.id})
        for key, recs in self.local_post_history.items():
            for rec in recs:
                if rec.get("mid") in ids:
                    career.append((key, rec))
        # 并入初等官职履历（及第观政/郎署/州县诸任）
        for rec in getattr(o, "junior_terms", None) or []:
            career.append(((rec.get("province") or None, rec.get("post"), ""), rec))
        # 并入朝堂履历：按身份账（含历次贬谪/升迁）反查
        hist_all = getattr(self, "post_history", None) or {}
        for post in ALL_POSTS:
            for rec in hist_all.get(post) or []:
                if rec.get("mid") in ids:
                    career.append(((None, post, None), rec))
        career.sort(key=lambda x: x[1]["start_year"])

        table = QTableWidget()
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setColumnCount(6)
        table.setHorizontalHeaderLabels(["省份", "官职", "能力", "就任", "任期", "去向"])
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setRowCount(0)
        for i, (key, rec) in enumerate(career):
            prov, post, _ = key
            table.insertRow(i)
            table.setItem(i, 0, QTableWidgetItem(prov or "朝廷"))
            if prov is None:
                post_txt = post_display(post)
            else:
                post_txt = post_with_seat(post, rec.get("seat", ""))
            table.setItem(i, 1, QTableWidgetItem(post_txt))
            table.setItem(i, 2, self._ability_cell(rec.get("ability")))
            table.setItem(
                i, 3,
                QTableWidgetItem(self.format_appoint_label(rec.get("start_year"), o.birth_year)),
            )
            table.setItem(
                i, 4,
                QTableWidgetItem(format_term_years(rec["start_year"], rec["end_year"], self.year)),
            )
            exit_txt = LOCAL_EXIT_LABELS.get(rec.get("exit") or "", rec.get("exit") or "") or "在任"
            table.setItem(i, 5, QTableWidgetItem(exit_txt))
        keep_detail_table_visible(table)
        career_layout.addWidget(table, 1)

        chronicle_layout = pages["生平纪略"]
        self._add_chronicle_section(
            chronicle_layout,
            self.collect_person_chronicle(o.name, getattr(o, "person_ids", {o.id})),
        )

        dialog.exec()

    def update_military_ui(self):
        from dynasty.mixins.court import format_term_years
        from dynasty.mixins.military import (
            MILITARY_EXIT_LABELS, military_post_display, military_seat_keys,
        )
        from dynasty.mixins.nobility import military_jue_display

        # 武备形势一句（勋爵之数、九边虚实、军备评语）
        from dynasty.mixins.military import POST_ZONGBING
        n_vacant_zongbing = sum(
            1 for (_st, post, _i), mid in (self.military_posts or {}).items()
            if mid is None and post == POST_ZONGBING
        )
        self.military_summary_label.setText(fl.military_summary_text(
            len(self.alive_jue_holders()), n_vacant_zongbing, self.get_dim("军备"),
        ))

        # 勋臣世爵：当世公侯伯（爵崇者在前）
        self.jue_table.setRowCount(0)
        for row, w in enumerate(self.alive_jue_holders()):
            self.jue_table.insertRow(row)
            jue_item = QTableWidgetItem(military_jue_display(w))
            self.jue_table.setItem(row, 0, jue_item)
            name_item = QTableWidgetItem(w.name)
            name_item.setData(Qt.UserRole, w.id)
            name_item.setToolTip("点击姓名查看详情")
            self.jue_table.setItem(row, 1, name_item)
            post_txt = (
                military_post_display(w.station, w.post)
                if w.post else "冠带闲住"
            )
            self.jue_table.setItem(row, 2, QTableWidgetItem(post_txt))
            self.jue_table.setItem(
                row, 3, QTableWidgetItem(self.format_year_era(w.jue_year))
            )
            self.jue_table.setItem(
                row, 4, QTableWidgetItem("在任" if not w.retired else "闲住")
            )
            self.jue_table.setItem(
                row, 5,
                QTableWidgetItem("世袭罔替" if w.jue_hereditary else "流爵"),
            )

        # 武臣花名册：都督在前、总兵在后
        self.military_table.setRowCount(0)
        row = 0
        for key in military_seat_keys():
            station, post, _ = key
            w = self.get_military_post_official(station, post, 0)
            self.military_table.insertRow(row)
            post_item = QTableWidgetItem(military_post_display(station, post))
            post_item.setData(Qt.UserRole, key)
            self.military_table.setItem(row, 0, post_item)
            if w is None:
                self.military_table.setItem(row, 1, QTableWidgetItem("（虚位）"))
                for c in range(2, 8):
                    self.military_table.setItem(row, c, QTableWidgetItem("—"))
            else:
                name_item = QTableWidgetItem(w.name)
                name_item.setData(Qt.UserRole, w.id)
                name_item.setToolTip("点击姓名查看详情")
                self.military_table.setItem(row, 1, name_item)
                self.military_table.setItem(row, 2, QTableWidgetItem(military_jue_display(w) or "—"))
                self.military_table.setItem(row, 3, QTableWidgetItem(str(w.age)))
                self.military_table.setItem(row, 4, QTableWidgetItem(fl.ab_table_text(w.ability)))
                self.military_table.setItem(row, 5, QTableWidgetItem(str(max(0, self.year - w.post_since_year))))
                self.military_table.setItem(row, 6, QTableWidgetItem(str(max(0, self.year - w.entry_year))))
                merit_item = QTableWidgetItem(fl.kaoji_band(w.merit))
                merit_item.setToolTip(fl.kaoji_detail_text(w.merit, "军功"))
                self.military_table.setItem(row, 7, merit_item)
            row += 1

    def on_jue_table_clicked(self, row, column):
        # 点姓名 → 勋臣详情
        if column == 1:
            name_item = self.jue_table.item(row, 1)
            if name_item:
                wid = name_item.data(Qt.UserRole)
                if wid is not None:
                    self.show_military_detail_dialog(int(wid))

    def on_military_table_clicked(self, row, column):
        # 点姓名 → 武臣详情；点职位等其它列 → 该席历任名录
        if column == 1:
            name_item = self.military_table.item(row, 1)
            if name_item:
                wid = name_item.data(Qt.UserRole)
                if wid is not None:
                    self.show_military_detail_dialog(int(wid))
                    return
        post_item = self.military_table.item(row, 0)
        if not post_item:
            return
        key = post_item.data(Qt.UserRole)
        if key:
            self.show_military_seat_history_dialog(key)

    def show_military_detail_dialog(self, wid):
        """弹出武臣个人详情：履历、武略、军功、封爵、去向等。"""
        from dynasty.mixins.court import format_term_years
        from dynasty.mixins.military import (
            MILITARY_EXIT_LABELS, MILITARY_POST_PINJI, military_post_display,
        )
        from dynasty.mixins.nobility import (
            military_jue_display, military_jue_title_display,
        )

        w = self.get_military_by_id(wid)
        if w is None:
            return

        dialog, pages = create_detail_dialog(self,
            f"武臣 · {w.name}", 560, 720,
            ("人物详情", "军旅履历", "生平纪略"),
        )
        layout = pages["人物详情"]

        add_detail_heading(layout, "武臣详情")

        form = QFormLayout()
        form.addRow("姓名:", QLabel(w.name))
        self._add_zi_hao_rows(form, w)
        post_txt = (
            military_post_display(w.station, w.post) if w.post else "冠带闲住"
        )
        form.addRow("职位:", QLabel(post_txt))
        form.addRow("品级:", QLabel(MILITARY_POST_PINJI.get(w.post, "—") if w.post else "—"))
        if getattr(w, "jiaxian", ""):
            form.addRow("加衔:", QLabel(w.jiaxian))
        jue = military_jue_title_display(w)   # 身后者爵谥合称（魏国武宁公）
        if jue:
            jue_note = "世袭罔替" if getattr(w, "jue_hereditary", False) else "流爵"
            form.addRow("爵位:", QLabel(f"{jue}（{jue_note}）"))
            form.addRow("授爵:", QLabel(self.format_year_era(getattr(w, "jue_year", 0))))
        if getattr(w, "zengguan", ""):
            form.addRow("赠官:", QLabel(w.zengguan))
        age_now = self.year - w.birth_year if w.is_alive else (
            w.death_year - w.birth_year if w.death_year >= 0 else w.age
        )
        form.addRow("年龄:", QLabel(str(age_now)))
        life = f"{w.birth_year}—{w.death_year}" if w.death_year >= 0 else f"{w.birth_year}—"
        form.addRow("生卒:", QLabel(life))
        if w.is_alive and not w.retired:
            status = "在任"
        elif w.is_alive and w.retired:
            status = "去职闲住"
        else:
            status = "已故"
        form.addRow("状态:", QLabel(status))
        form.addRow("武略:", QLabel(str(w.ability)))
        form.addRow(
            fl.KAO_LABEL,
            QLabel(fl.person_kao(
                w.ability, military=True,
                personality=getattr(w, "personality", None),
            )),
        )
        pers_lbl = QLabel(fl.personality_text(getattr(w, "personality", None)))
        if pers_lbl.text():
            pers_lbl.setToolTip(fl.personality_desc(w.personality))
            form.addRow("性情:", pers_lbl)
        form.addRow("军功:", QLabel(fl.kaoji_detail_text(w.merit, "军功")))
        form.addRow("行伍年数:", QLabel(str(max(0, (w.death_year if w.death_year >= 0 else self.year) - w.entry_year))))
        if getattr(w, "disgraced", False):
            form.addRow("名声:", QLabel("曾以罪去职"))
        if w.shihao:
            form.addRow("谥号:", QLabel(w.shihao))
        layout.addLayout(form)

        career_layout = pages["军旅履历"]
        add_detail_heading(career_layout, "军旅履历")

        career = self.get_military_career(wid)
        table = QTableWidget()
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setColumnCount(6)
        table.setHorizontalHeaderLabels(["职位", "武略", "就任", "任期", "去向", "就任时军功"])
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setRowCount(0)
        for i, rec in enumerate(career):
            table.insertRow(i)
            table.setItem(
                i, 0,
                QTableWidgetItem(military_post_display(rec.get("station", ""), rec.get("post", ""))),
            )
            table.setItem(i, 1, self._ability_cell(rec.get("ability")))
            table.setItem(
                i, 2,
                QTableWidgetItem(self.format_appoint_label(rec.get("start_year"), w.birth_year)),
            )
            table.setItem(
                i, 3,
                QTableWidgetItem(format_term_years(rec["start_year"], rec["end_year"], self.year)),
            )
            exit_txt = MILITARY_EXIT_LABELS.get(rec.get("exit") or "", rec.get("exit") or "") or "在任"
            table.setItem(i, 4, QTableWidgetItem(exit_txt))
            merit_item = QTableWidgetItem(fl.kaoji_band(rec.get("merit", 0)))
            merit_item.setToolTip(fl.kaoji_detail_text(rec.get("merit", 0), "就任时军功"))
            table.setItem(i, 5, merit_item)
        if career:
            table.scrollToBottom()
        keep_detail_table_visible(table)
        career_layout.addWidget(table, 1)

        # 封爵沿革：授封/承袭/进封/追封/削夺之账（见 nobility.py）
        jue_recs = self.get_military_jue_history(wid)
        if jue_recs:
            add_detail_heading(career_layout, "封爵沿革")
            jue_table = QTableWidget()
            jue_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            jue_table.setColumnCount(4)
            jue_table.setHorizontalHeaderLabels(["爵位", "授爵", "终年", "缘由"])
            jue_table.verticalHeader().setVisible(False)
            jue_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            jue_table.setMaximumHeight(140)
            jue_table.setRowCount(0)
            for i, rec in enumerate(jue_recs):
                jue_table.insertRow(i)
                jue_table.setItem(
                    i, 0,
                    QTableWidgetItem(f"{rec.get('hao', '')}{rec.get('rank_name', '')}"),
                )
                jue_table.setItem(
                    i, 1,
                    QTableWidgetItem(self.format_year_era(rec.get("start_year", 0))),
                )
                if rec.get("end_year") is None:
                    jue_table.setItem(i, 2, QTableWidgetItem("—"))
                    jue_table.setItem(i, 3, QTableWidgetItem("现承其爵"))
                else:
                    jue_table.setItem(
                        i, 2, QTableWidgetItem(self.format_year_era(rec["end_year"])),
                    )
                    jue_table.setItem(
                        i, 3, QTableWidgetItem(rec.get("end_reason") or "—"),
                    )
            career_layout.addWidget(jue_table)

        chronicle_layout = pages["生平纪略"]
        self._add_chronicle_section(
            chronicle_layout,
            self.collect_person_chronicle(w.name, {w.id}),
        )

        dialog.exec()

    def show_jue_history_dialog(self):
        """弹出勋臣世爵录：有明确承袭关系者贯为一门，同号复授另列。
        点姓名看武臣详情；旧账证据不足时不推断世系。"""
        from dynasty.mixins.nobility import JUE_RANK_NAMES

        history = list(getattr(self, "military_jue_history", None) or [])
        dialog, layout, _footer = create_popup_dialog(
            self, "勋臣世爵录", 680, 560,
        )

        section = QLabel(f"勋臣世爵录 · 历代封爵凡 {len(history)} 授")
        section.setObjectName("section_label")
        layout.addWidget(section)

        table = QTableWidget()
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setColumnCount(5)
        table.setHorizontalHeaderLabels(["姓名", "授爵", "去任", "缘由", "谥号"])
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setRowCount(0)

        # 同号不等于同门：仅以「卒，子袭」闭账、同年接授和袭者身份账
        # 共同证明承袭。纯显示分组，不补写旧账，也不限制合法的同号复授。
        groups = {}
        for rec in sorted(history, key=lambda r: r["start_year"]):
            lineages = groups.setdefault((rec["rank"], rec["hao"]), [])
            holder = self.get_military_by_id(rec["mid"])
            ancestor_ids = set(getattr(holder, "person_ids", {rec["mid"]}))
            matches = [
                lineage for lineage in lineages
                if lineage[-1].get("end_reason") == "卒，子袭"
                and lineage[-1].get("end_year") == rec["start_year"]
                and lineage[-1]["mid"] != rec["mid"]
                and lineage[-1]["mid"] in ancestor_ids
            ]
            if len(matches) == 1:
                matches[0].append(rec)
            else:
                lineages.append([rec])
        ordered = sorted(
            ((key, recs) for key, lineages in groups.items() for recs in lineages),
            key=lambda kv: (kv[0][0], kv[1][0]["start_year"]),
        )
        row = 0
        for (rank, hao), recs in ordered:
            recs.sort(key=lambda r: r["start_year"])
            label = (
                f"{hao}{JUE_RANK_NAMES.get(rank, '')}"
                f"　始封{self.format_year_era(recs[0]['start_year'])}"
                f"　始封者{recs[0]['name']}（ID {recs[0]['mid']}）"
            )
            if len(recs) > 1:
                label += f"　·　历{len(recs)}世"
            table.insertRow(row)
            head = QTableWidgetItem(label)
            head_font = head.font()
            head_font.setBold(True)
            head.setFont(head_font)
            table.setItem(row, 0, head)
            table.setSpan(row, 0, 1, 5)
            row += 1
            for rec in recs:
                table.insertRow(row)
                name_item = QTableWidgetItem(rec["name"])
                name_item.setData(Qt.UserRole, rec["mid"])
                name_item.setToolTip("点击姓名查看详情")
                table.setItem(row, 0, name_item)
                table.setItem(
                    row, 1,
                    QTableWidgetItem(self.format_year_era(rec["start_year"])),
                )
                if rec.get("end_year") is None:
                    table.setItem(row, 2, QTableWidgetItem("—"))
                    table.setItem(row, 3, QTableWidgetItem("现承其爵"))
                else:
                    table.setItem(
                        row, 2,
                        QTableWidgetItem(self.format_year_era(rec["end_year"])),
                    )
                    table.setItem(
                        row, 3, QTableWidgetItem(rec.get("end_reason") or "—"),
                    )
                w = self.get_military_by_id(rec["mid"])
                # 谥号自封爵账取（身后闭账并谥入账），旧账无谥则回查其人
                shi = rec.get("shihao") or (
                    w.shihao if w is not None and not w.is_alive else ""
                )
                table.setItem(row, 4, QTableWidgetItem(shi or "—"))
                row += 1
        if history:
            table.resizeColumnToContents(0)

        def on_jue_hist_clicked(r, c):
            if c != 0:
                return
            item = table.item(r, 0)
            if not item:
                return
            wid = item.data(Qt.UserRole)
            if wid is not None:
                self.show_military_detail_dialog(int(wid))

        table.cellClicked.connect(on_jue_hist_clicked)
        layout.addWidget(table, 1)

        dialog.exec()

    def show_military_seat_history_dialog(self, key):
        """弹出某武职席位的历任名录（姓名、武略、任期、去向、谥号）。"""
        from dynasty.mixins.court import format_term_years
        from dynasty.mixins.military import MILITARY_EXIT_LABELS, military_post_display

        station, post, _ = key
        history = self.military_post_history.get(key) or []
        title_post = military_post_display(station, post)

        dialog, layout, _footer = create_popup_dialog(
            self, f"历任 · {title_post}", 640, 460,
        )

        section = QLabel(f"历任 · {title_post}")
        section.setObjectName("section_label")
        layout.addWidget(section)

        holder = self.get_military_post_official(station, post, 0)
        if holder is not None:
            tenure = max(0, self.year - holder.post_since_year)
            career = max(0, self.year - holder.entry_year)
            holder_row = QHBoxLayout()
            holder_row.setContentsMargins(0, 0, 0, 0)
            holder_row.setSpacing(0)
            holder_prefix = QLabel("现任：")
            holder_row.addWidget(holder_prefix)
            holder_btn = QPushButton(holder.name)
            holder_btn.setFlat(True)
            holder_btn.setCursor(Qt.PointingHandCursor)
            holder_btn.setToolTip("点击姓名查看详情")
            holder_btn.clicked.connect(
                lambda _=False, wid=holder.id: self.show_military_detail_dialog(wid)
            )
            holder_row.addWidget(holder_btn)
            holder_suffix = QLabel(
                f"　·　武略 {holder.ability}　·　本任 {tenure} 年　·　行伍 {career} 年"
            )
            holder_row.addWidget(holder_suffix)
            holder_row.addStretch(1)
            layout.addLayout(holder_row)
        else:
            layout.addWidget(QLabel("现任：（虚位）"))

        table = QTableWidget()
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setColumnCount(5)
        table.setHorizontalHeaderLabels(["姓名", "武略", "任期", "去向", "谥号"])
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setRowCount(0)
        for i, rec in enumerate(history):
            table.insertRow(i)
            name_item = QTableWidgetItem(rec["name"])
            name_item.setData(Qt.UserRole, rec.get("mid"))
            name_item.setToolTip("点击姓名查看详情")
            table.setItem(i, 0, name_item)
            table.setItem(i, 1, self._ability_cell(rec.get("ability")))
            table.setItem(
                i, 2,
                QTableWidgetItem(format_term_years(rec["start_year"], rec["end_year"], self.year)),
            )
            exit_txt = MILITARY_EXIT_LABELS.get(rec["exit"], rec["exit"]) or "在任"
            table.setItem(i, 3, QTableWidgetItem(exit_txt))
            person = self.resolve_official_anywhere(rec.get("mid"))
            shi = ""
            if person is not None and not person.is_alive and person.shihao:
                shi = person.shihao
            table.setItem(i, 4, QTableWidgetItem(shi or "—"))
        if history:
            table.scrollToBottom()

        def on_hist_clicked(row, column):
            if column != 0:
                return
            item = table.item(row, 0)
            if not item:
                return
            wid = item.data(Qt.UserRole)
            if wid is not None:
                self.show_military_detail_dialog(int(wid))

        table.cellClicked.connect(on_hist_clicked)
        layout.addWidget(table, 1)

        dialog.exec()

    # —— 科举 Tab ——

    def update_exam_ui(self):
        # 本科盛况信息条
        latest = self.exam_sessions[-1] if self.exam_sessions else None
        if latest is not None:
            self.exam_latest_label.setText(latest["label"])
            self.exam_chief_label.setText(latest["chief_txt"])
            self.exam_zy_label.setText(latest["zhuangyuan"])
            self.exam_total_label.setText(str(latest["total"]))
        else:
            self.exam_latest_label.setText("—")
            self.exam_chief_label.setText("—")
            self.exam_zy_label.setText("—")
            self.exam_total_label.setText("—")

        # 历科会试表
        self.exam_table.setRowCount(0)
        for i, sess in enumerate(self.exam_sessions):
            self.exam_table.insertRow(i)
            label_item = QTableWidgetItem(sess["label"])
            label_item.setData(Qt.UserRole, sess["year"])
            label_item.setToolTip("点击科份翻阅登科录")
            self.exam_table.setItem(i, 0, label_item)
            self.exam_table.setItem(i, 1, QTableWidgetItem(sess["time"]))
            self.exam_table.setItem(i, 2, QTableWidgetItem(sess["chief_txt"]))
            self.exam_table.setItem(i, 3, QTableWidgetItem(sess["zhuangyuan"]))
            self.exam_table.setItem(i, 4, QTableWidgetItem(sess["bangyan"]))
            self.exam_table.setItem(i, 5, QTableWidgetItem(sess["tanhua"]))
            self.exam_table.setItem(i, 6, QTableWidgetItem(str(sess["total"])))
            self.exam_table.setItem(i, 7, QTableWidgetItem(sess.get("note", "")))
        if self.exam_sessions:
            self.exam_table.scrollToBottom()

        # 在仕进士表（及第授职未至大用者；释褐与身后者见各科登科录）
        self.scholar_table.setRowCount(0)
        waiting = self.get_waiting_scholars()
        waiting.sort(key=lambda s: (-s.exam_year, s.rank))
        for i, s in enumerate(waiting):
            self.scholar_table.insertRow(i)
            name_item = QTableWidgetItem(s.name)
            name_item.setData(Qt.UserRole, s.id)
            name_item.setToolTip("点击姓名查看详情")
            self.scholar_table.setItem(i, 0, name_item)
            self.scholar_table.setItem(i, 1, QTableWidgetItem(str(s.age)))
            self.scholar_table.setItem(i, 2, QTableWidgetItem(scholar_rank_display(s)))
            self.scholar_table.setItem(i, 3, QTableWidgetItem(scholar_tier_display(s.tier)))
            self.scholar_table.setItem(i, 4, QTableWidgetItem(s.origin))
            self.scholar_table.setItem(i, 5, QTableWidgetItem(fl.ab_table_text(s.ability)))
            self.scholar_table.setItem(i, 6, QTableWidgetItem(scholar_waiting_status_display(s)))

    def on_exam_table_clicked(self, row, column):
        item = self.exam_table.item(row, 0)
        if not item:
            return
        year = item.data(Qt.UserRole)
        if year is not None:
            self.show_exam_session_dialog(int(year))

    def show_exam_session_dialog(self, year):
        """弹出某科登科录：三鼎甲与入录进士的名次、出身、籍贯、去向。"""
        from dynasty.models import (
            SCHOLAR_STATUS_AGED_OUT, SCHOLAR_STATUS_APPOINTED,
            SCHOLAR_STATUS_DEAD,
        )

        session = None
        for sess in self.exam_sessions:
            if sess["year"] == year:
                session = sess
                break
        if session is None:
            return

        dialog, layout, _footer = create_popup_dialog(
            self, f"登科录 · {session['label']}", 680, 500,
        )

        # 金榜横批：黄绫底墨字（杏榜题名之式），下列信息行与策问
        banner = QLabel(
            f"{session['label']}科　金榜　·　取士"
            + (fl.cn_num(session["total"]) if session["total"] < 100 else str(session["total"]))
            + "人"
            + (f"　·　{session.get('note', '')}" if session.get("note") else "")
        )
        banner.setObjectName("jinbang_banner")
        layout.addWidget(banner)

        section = QLabel(
            f"{session['label']}（{session['time']}）· 主考 {session['chief_txt']}"
        )
        section.setObjectName("section_label")
        section.setWordWrap(True)
        layout.addWidget(section)

        # 殿试策问（按当朝局势选题；旧档无策问则不书）
        cewen = session.get("cewen") or ""
        if cewen:
            cewen_lbl = QLabel(f"策问（{session.get('cewen_theme', '问治')}）：{cewen}")
            cewen_lbl.setObjectName("section_label")
            cewen_lbl.setWordWrap(True)
            layout.addWidget(cewen_lbl)

        table = QTableWidget()
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setObjectName("jinbang_table")
        table.setColumnCount(6)
        table.setHorizontalHeaderLabels(["名次", "姓名", "等第", "籍贯", "才学", "去向"])
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setDefaultSectionSize(28)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setRowCount(0)
        _dingjia_font = QFont()
        _dingjia_font.setBold(True)
        for i, sid in enumerate(session["scholar_ids"]):
            s = self.get_scholar_by_id(sid)
            if s is None:
                continue
            table.insertRow(i)
            table.setItem(i, 0, QTableWidgetItem(scholar_rank_display(s)))
            name_item = QTableWidgetItem(s.name)
            name_item.setData(Qt.UserRole, s.id)
            name_item.setToolTip("点击姓名查看详情")
            table.setItem(i, 1, name_item)
            table.setItem(i, 2, QTableWidgetItem(scholar_tier_display(s.tier)))
            table.setItem(i, 3, QTableWidgetItem(s.origin))
            table.setItem(i, 4, QTableWidgetItem(str(s.ability)))
            # 去向：现任初职 / 释褐现任（跨系统反查） / 身后
            dest = ""
            if s.status == SCHOLAR_STATUS_APPOINTED:
                person = self.resolve_official_anywhere(s.id)
                if person is not None and person.id != s.id:
                    post_txt = getattr(person, "post", "")
                    prov = getattr(person, "province", "")
                    suffix = "" if person.is_alive else "（已故）"
                    dest = f"{s.appoint_note}，今{prov}{post_txt}{suffix}" if prov else \
                        f"{s.appoint_note}，今{post_txt}{suffix}"
                else:
                    dest = s.appoint_note
            elif s.status == SCHOLAR_STATUS_AGED_OUT:
                dest = scholar_aged_out_display(s)
            elif s.status == SCHOLAR_STATUS_DEAD:
                dest = f"卒（终年{s.death_year - s.birth_year}）"
            else:
                dest = scholar_waiting_status_display(s)
            table.setItem(i, 5, QTableWidgetItem(dest))
            # 鼎甲一行金绫衬底、墨字加粗（一甲三人，金榜题名）
            if s.tier == 1:
                for c in range(6):
                    it = table.item(i, c)
                    if it is not None:
                        it.setFont(_dingjia_font)
                        it.setBackground(QColor("#f7ecc9"))

        def on_grad_clicked(row, column):
            if column != 1:
                return
            item = table.item(row, 1)
            if not item:
                return
            sid = item.data(Qt.UserRole)
            if sid is not None:
                self.show_scholar_detail_dialog(int(sid))

        table.cellClicked.connect(on_grad_clicked)
        layout.addWidget(table, 1)

        dialog.exec()

    def on_scholar_table_clicked(self, row, column):
        item = self.scholar_table.item(row, 0)
        if not item:
            return
        sid = item.data(Qt.UserRole)
        if sid is not None:
            self.show_scholar_detail_dialog(int(sid))

    def show_scholar_detail_dialog(self, sid):
        """弹出进士详情：科第、才学与去向；已释褐者径直跳转官员详情。"""
        from dynasty.models import (
            SCHOLAR_STATUS_AGED_OUT, SCHOLAR_STATUS_APPOINTED,
            SCHOLAR_STATUS_DEAD, SCHOLAR_STATUS_WAITING,
        )

        s = self.get_scholar_by_id(sid)
        if s is None:
            return
        # 释褐者：跨系统反查其现任官员对象，跳转对应详情弹窗
        if s.status == SCHOLAR_STATUS_APPOINTED:
            person = self.resolve_official_anywhere(s.id)
            if person is not None and person.id != s.id:
                if getattr(person, "is_military", False):
                    self.show_military_detail_dialog(person.id)
                elif hasattr(person, "province"):
                    self.show_local_official_detail_dialog(person.id)
                else:
                    self.show_minister_detail_dialog(person.id)
                return

        label = None
        for sess in self.exam_sessions:
            if sess["year"] == s.exam_year:
                label = sess
                break
        exam_label = label["label"] if label is not None else ""

        dialog, pages = create_detail_dialog(self,
            f"进士 · {s.name}", 520, 540,
            ("人物详情", "仕途履历"),
        )
        layout = pages["人物详情"]

        add_detail_heading(layout, "进士详情")

        form = QFormLayout()
        form.addRow("姓名:", QLabel(s.name))
        self._add_zi_hao_rows(form, s)
        form.addRow("科份:", QLabel(f"{exam_label}（{s.exam_year} 年开科）" if exam_label else str(s.exam_year)))
        form.addRow("名次:", QLabel(scholar_rank_display(s)))
        form.addRow("等第:", QLabel(scholar_tier_display(s.tier)))
        form.addRow("籍贯:", QLabel(s.origin))
        age_now = self.year - s.birth_year if s.is_alive else (
            s.death_year - s.birth_year if s.death_year >= 0 else s.age
        )
        form.addRow("年龄:", QLabel(str(age_now)))
        life = f"{s.birth_year}—{s.death_year}" if s.death_year >= 0 else f"{s.birth_year}—"
        form.addRow("生卒:", QLabel(life))
        form.addRow("才学:", QLabel(str(s.ability)))
        # 现任初等官职（及第即授）：官职 + 品级 + 明式全衔
        junior_disp = self.scholar_junior_display(s)
        if junior_disp:
            from dynasty.mixins.career import junior_grade_of
            grade_txt = PIN_DISPLAY.get(junior_grade_of(s.junior_post), "")
            form.addRow("现任:", QLabel(
                f"{junior_disp}（{grade_txt}）" if grade_txt else junior_disp
            ))
            if s.is_alive:
                full_label = QLabel(self.full_official_title(s))
                full_label.setWordWrap(True)
                form.addRow("全衔:", full_label)
        status_map = {
            SCHOLAR_STATUS_WAITING: f"{scholar_waiting_status_display(s)}（待擢用）",
            SCHOLAR_STATUS_APPOINTED: s.appoint_note or "已释褐授官",
            SCHOLAR_STATUS_AGED_OUT: f"{scholar_aged_out_display(s)}，未至大用",
            SCHOLAR_STATUS_DEAD: "未至大用而卒",
        }
        form.addRow("状态:", QLabel(status_map.get(s.status, s.status)))
        layout.addLayout(form)

        # 仕途履历：观政/郎署/翰苑/州县诸任（现任在末行）
        junior_terms = [dict(r) for r in getattr(s, "junior_terms", None) or []]
        career_layout = pages["仕途履历"]
        add_detail_heading(career_layout, "仕途履历")
        if junior_terms or junior_disp:
            table = QTableWidget()
            table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            table.setColumnCount(4)
            table.setHorizontalHeaderLabels(["官职", "就任", "任期", "去向"])
            table.verticalHeader().setVisible(False)
            table.verticalHeader().setDefaultSectionSize(28)
            table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            table.setRowCount(0)
            from dynasty.mixins.court import EXIT_LABELS, format_term_years
            for i, rec in enumerate(junior_terms):
                table.insertRow(i)
                post_txt = rec.get("post", "")
                if rec.get("province"):
                    post_txt = f"{rec['province']}{post_txt}"
                table.setItem(i, 0, QTableWidgetItem(post_txt))
                table.setItem(
                    i, 1,
                    QTableWidgetItem(self.format_appoint_label(rec.get("start_year"), s.birth_year)),
                )
                table.setItem(
                    i, 2,
                    QTableWidgetItem(format_term_years(rec["start_year"], rec["end_year"], self.year)),
                )
                exit_txt = EXIT_LABELS.get(rec.get("exit") or "", "") or rec.get("exit") or "在任"
                table.setItem(i, 3, QTableWidgetItem(exit_txt))
            if junior_terms:
                table.scrollToBottom()
            keep_detail_table_visible(table)
            career_layout.addWidget(table, 1)
        else:
            career_layout.addWidget(QLabel("暂无仕途履历"))

        dialog.exec()

    def update_court_ui(self):
        from dynasty.mixins.court import (
            EXIT_LABELS, POST_SHOUFU, POST_CIFU, QUNFU_POSTS, format_term_years,
        )

        # 朝堂形势一句（首辅秉政 / 阁臣部院虚实 / 党势）
        shoufu = self.get_shoufu()
        ge_posts = [self.court_posts.get(p) for p in (
            [POST_SHOUFU, POST_CIFU] + QUNFU_POSTS
        )]
        n_gechen = sum(
            1 for mid in ge_posts
            if mid is not None and (m := self.get_minister_by_id(mid))
            and m.is_alive and not m.retired
        )
        n_vacant = sum(1 for mid in (self.court_posts or {}).values() if mid is None)
        self.court_summary_label.setText(fl.court_summary_text(
            shoufu.name if shoufu is not None else "",
            max(0, self.year - shoufu.post_since_year) if shoufu is not None else 0,
            n_gechen,
            n_vacant,
            len(self.active_parties()),
        ))

        self.court_table.setRowCount(0)
        for i, post in enumerate(ALL_POSTS):
            m = self.get_post_holder(post)
            self.court_table.insertRow(i)
            post_item = QTableWidgetItem(post_display(post))
            post_item.setData(Qt.UserRole, post)
            self.court_table.setItem(i, 0, post_item)
            if m is None:
                self.court_table.setItem(i, 1, QTableWidgetItem("（虚位）"))
                for col in (2, 3, 4, 5, 6):
                    self.court_table.setItem(i, col, QTableWidgetItem("—"))
                continue
            name_item = QTableWidgetItem(m.name)
            name_item.setData(Qt.UserRole, m.id)
            name_item.setToolTip("点击姓名查看详情")
            self.court_table.setItem(i, 1, name_item)
            self.court_table.setItem(i, 2, QTableWidgetItem(str(m.age)))
            self.court_table.setItem(i, 3, QTableWidgetItem(fl.ab_table_text(m.ability)))
            self.court_table.setItem(i, 4, QTableWidgetItem(str(max(0, self.year - m.post_since_year))))
            self.court_table.setItem(i, 5, QTableWidgetItem(str(max(0, self.year - m.entry_year))))
            merit = getattr(m, "merit", 0)
            merit_item = QTableWidgetItem(fl.kaoji_band(merit))
            merit_item.setToolTip(fl.kaoji_detail_text(merit, "政绩"))
            self.court_table.setItem(i, 6, merit_item)

        self.shoufu_table.setRowCount(0)
        for i, rec in enumerate(self.shoufu_history):
            self.shoufu_table.insertRow(i)
            name_item = QTableWidgetItem(rec["name"])
            name_item.setData(Qt.UserRole, rec.get("mid"))
            name_item.setToolTip("点击姓名查看详情")
            self.shoufu_table.setItem(i, 0, name_item)
            self.shoufu_table.setItem(i, 1, QTableWidgetItem(fl.ab_table_text(rec["ability"])))
            self.shoufu_table.setItem(
                i, 2, QTableWidgetItem(format_term_years(rec["start_year"], rec["end_year"], self.year))
            )
            exit_txt = EXIT_LABELS.get(rec["exit"], rec["exit"]) or "在任"
            person = self.resolve_official_anywhere(rec.get("mid"))
            if person is not None and not person.is_alive and person.shihao:
                exit_txt += f"，谥{person.shihao}"
            self.shoufu_table.setItem(i, 3, QTableWidgetItem(exit_txt))
        if self.shoufu_history:
            self.shoufu_table.scrollToBottom()

    def update_eunuch_ui(self):
        from dynasty.mixins.eunuch import EUNUCH_POSTS, eunuch_post_display

        self.eunuch_table.setRowCount(0)
        for i, post in enumerate(EUNUCH_POSTS):
            e = self.get_eunuch_post_holder(post)
            self.eunuch_table.insertRow(i)
            post_item = QTableWidgetItem(eunuch_post_display(post))
            post_item.setData(Qt.UserRole, post)
            post_item.setToolTip("点击职位查看该席历任")
            self.eunuch_table.setItem(i, 0, post_item)
            if e is None:
                self.eunuch_table.setItem(i, 1, QTableWidgetItem("（虚位）"))
                for c in range(2, 7):
                    self.eunuch_table.setItem(i, c, QTableWidgetItem("—"))
                continue
            name_item = QTableWidgetItem(e.name)
            name_item.setData(Qt.UserRole, e.id)
            name_item.setToolTip("点击姓名查看详情")
            self.eunuch_table.setItem(i, 1, name_item)
            self.eunuch_table.setItem(i, 2, QTableWidgetItem(str(e.age)))
            self.eunuch_table.setItem(i, 3, QTableWidgetItem(fl.ab_table_text(e.ability)))
            self.eunuch_table.setItem(i, 4, QTableWidgetItem(str(max(0, self.year - e.post_since_year))))
            self.eunuch_table.setItem(i, 5, QTableWidgetItem(str(max(0, self.year - e.entry_year))))
            merit_item = QTableWidgetItem(fl.kaoji_band(e.merit))
            merit_item.setToolTip(fl.kaoji_detail_text(e.merit, "贤否"))
            self.eunuch_table.setItem(i, 6, merit_item)

    def on_eunuch_table_clicked(self, row, column):
        # 点姓名 → 内臣详情；点职位等其它列 → 该席历任名录
        if column == 1:
            name_item = self.eunuch_table.item(row, 1)
            if name_item:
                eid = name_item.data(Qt.UserRole)
                if eid is not None:
                    self.show_eunuch_detail_dialog(int(eid))
                    return
        post_item = self.eunuch_table.item(row, 0)
        if not post_item:
            return
        post = post_item.data(Qt.UserRole)
        if not post:
            return
        self.show_eunuch_post_history_dialog(post)

    def show_eunuch_post_history_dialog(self, post):
        """弹出某内臣职席的历任名录（姓名、干才、任期、去向；内臣无谥）。"""
        from dynasty.mixins.court import format_term_years
        from dynasty.mixins.eunuch import (
            BINGBI_POSTS, EUNUCH_EXIT_LABELS, eunuch_post_display,
        )

        history = self.eunuch_post_history.get(post) or []
        title_post = eunuch_post_display(post)
        if post in BINGBI_POSTS:
            # 两席界面统称秉笔太监，弹窗标明席次以免混淆
            seat = {"秉笔太监一": "一席", "秉笔太监二": "二席"}.get(post, "")
            title_post = f"司礼监秉笔太监（{seat}）" if seat else "司礼监秉笔太监"

        dialog, layout, _footer = create_popup_dialog(
            self, f"历任 · {title_post}", 640, 480,
        )

        section = QLabel(f"历任 · {title_post}")
        section.setObjectName("section_label")
        layout.addWidget(section)

        holder = self.get_eunuch_post_holder(post)
        if holder is not None:
            tenure = max(0, self.year - holder.post_since_year)
            palace = max(0, self.year - holder.entry_year)
            holder_row = QHBoxLayout()
            holder_row.setContentsMargins(0, 0, 0, 0)
            holder_row.setSpacing(0)

            holder_prefix = QLabel("现任：")
            holder_row.addWidget(holder_prefix)

            holder_btn = QPushButton(holder.name)
            holder_btn.setFlat(True)
            holder_btn.setCursor(Qt.PointingHandCursor)
            holder_btn.setToolTip("点击姓名查看详情")
            holder_btn.clicked.connect(
                lambda _=False, eid=holder.id: self.show_eunuch_detail_dialog(eid)
            )
            holder_row.addWidget(holder_btn)

            holder_suffix = QLabel(
                f"　·　干才 {holder.ability}　·　本任 {tenure} 年　·　入宫 {palace} 年"
            )
            holder_row.addWidget(holder_suffix)
            holder_row.addStretch(1)
            layout.addLayout(holder_row)
        else:
            hint = QLabel("现任：（虚位）")
            layout.addWidget(hint)

        table = QTableWidget()
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setColumnCount(4)
        table.setHorizontalHeaderLabels(["姓名", "干才", "任期", "去向"])
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setRowCount(0)
        for i, rec in enumerate(history):
            table.insertRow(i)
            name_item = QTableWidgetItem(rec["name"])
            name_item.setData(Qt.UserRole, rec.get("mid"))
            name_item.setToolTip("点击姓名查看详情")
            table.setItem(i, 0, name_item)
            table.setItem(i, 1, self._ability_cell(rec.get("ability")))
            table.setItem(
                i, 2,
                QTableWidgetItem(format_term_years(rec["start_year"], rec["end_year"], self.year)),
            )
            exit_txt = EUNUCH_EXIT_LABELS.get(rec["exit"], rec["exit"]) or "在任"
            table.setItem(i, 3, QTableWidgetItem(exit_txt))
        if history:
            table.scrollToBottom()

        def on_hist_clicked(row, column):
            if column != 0:
                return
            item = table.item(row, 0)
            if not item:
                return
            eid = item.data(Qt.UserRole)
            if eid is not None:
                self.show_eunuch_detail_dialog(int(eid))

        table.cellClicked.connect(on_hist_clicked)
        layout.addWidget(table, 1)

        dialog.exec()

    def show_eunuch_detail_dialog(self, eid):
        """弹出内臣个人详情：职任、干才、贤否、去向等（内臣无谥）。"""
        from dynasty.mixins.court import format_term_years
        from dynasty.mixins.eunuch import EUNUCH_EXIT_LABELS, eunuch_post_display

        e = self.get_eunuch_by_id(eid)
        if e is None:
            return

        dialog, pages = create_detail_dialog(self,
            f"内臣 · {e.name}", 520, 640,
            ("人物详情", "内廷履历", "生平纪略"),
        )
        layout = pages["人物详情"]

        add_detail_heading(layout, "内臣详情")

        form = QFormLayout()
        form.addRow("姓名:", QLabel(e.name))
        self._add_zi_hao_rows(form, e)
        form.addRow("职任:", QLabel(eunuch_post_display(e.post)))
        age_now = self.year - e.birth_year if e.is_alive else (
            e.death_year - e.birth_year if e.death_year >= 0 else e.age
        )
        form.addRow("年龄:", QLabel(str(age_now)))
        life = f"{e.birth_year}—{e.death_year}" if e.death_year >= 0 else f"{e.birth_year}—"
        form.addRow("生卒:", QLabel(life))
        if e.is_alive and not e.retired:
            status = "在任"
        elif e.is_alive and e.retired:
            status = "退闲"
        else:
            status = "已故"
        form.addRow("状态:", QLabel(status))
        form.addRow("干才:", QLabel(str(e.ability)))
        form.addRow("贤否:", QLabel(fl.kaoji_detail_text(e.merit, "贤否")))
        pers_lbl = QLabel(fl.personality_text(getattr(e, "personality", None)))
        if pers_lbl.text():
            pers_lbl.setToolTip(fl.personality_desc(e.personality))
            form.addRow("性情:", pers_lbl)
        form.addRow("入宫年数:", QLabel(str(max(0, (e.death_year if e.death_year >= 0 else self.year) - e.entry_year))))
        if e.quanhuan:
            form.addRow("权柄:", QLabel("曾批红专擅"))
        if getattr(e, "disgraced", False):
            form.addRow("名声:", QLabel("曾以罪去职"))
        layout.addLayout(form)

        career_layout = pages["内廷履历"]
        add_detail_heading(career_layout, "内廷履历")

        career = self.get_eunuch_career(eid)
        table = QTableWidget()
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setColumnCount(5)
        table.setHorizontalHeaderLabels(["职任", "干才", "就任", "任期", "去向"])
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setRowCount(0)
        for i, rec in enumerate(career):
            table.insertRow(i)
            table.setItem(i, 0, QTableWidgetItem(eunuch_post_display(rec.get("post", ""))))
            table.setItem(i, 1, self._ability_cell(rec.get("ability")))
            table.setItem(
                i, 2,
                QTableWidgetItem(self.format_appoint_label(rec.get("start_year"), e.birth_year)),
            )
            table.setItem(
                i, 3,
                QTableWidgetItem(format_term_years(rec["start_year"], rec["end_year"], self.year)),
            )
            exit_txt = EUNUCH_EXIT_LABELS.get(rec.get("exit") or "", rec.get("exit") or "") or "在任"
            table.setItem(i, 4, QTableWidgetItem(exit_txt))
        if career:
            table.scrollToBottom()
        keep_detail_table_visible(table)
        career_layout.addWidget(table, 1)

        chronicle_layout = pages["生平纪略"]
        self._add_chronicle_section(
            chronicle_layout,
            self.collect_person_chronicle(e.name, getattr(e, "person_ids", {e.id})),
        )

        dialog.exec()

    # ── 人名链接（党争页事件/创始人等叙述文本中的人名 → 详情弹窗）──

    def open_official_detail(self, oid):
        """任一在册官员/内臣 id → 对应详情弹窗。

        循身份账反查（resolve_official_anywhere），跨「朝堂↔地方↔武备」
        转任与存殁均有效。
        """
        person = self.resolve_official_anywhere(oid)
        if person is None:
            return
        if getattr(person, "is_eunuch", False):
            self.show_eunuch_detail_dialog(person.id)
        elif getattr(person, "is_military", False):
            self.show_military_detail_dialog(person.id)
        elif hasattr(person, "province"):
            self.show_local_official_detail_dialog(person.id)
        else:
            self.show_minister_detail_dialog(person.id)

    def _on_person_link_activated(self, href):
        if href.startswith("person:"):
            try:
                self.open_official_detail(int(href[len("person:"):]))
            except ValueError:
                pass

    @staticmethod
    def _person_anchor(oid, name):
        """人名链接片段：朱色下划线（Qt 富文本对 <a> 默认配色无stylesheet权重，
        内联 span 方能压过全局样式表）。"""
        return (
            f'<a href="person:{oid}">'
            f'<span style="color:#8f2f22; text-decoration:underline;">'
            f"{html.escape(name)}</span></a>"
        )

    def _person_link_label(self, html_text, tooltip=None):
        """富文本 QLabel：内嵌人名链接可点。"""
        lbl = QLabel()
        lbl.setTextFormat(Qt.RichText)
        lbl.setTextInteractionFlags(Qt.LinksAccessibleByMouse)
        lbl.setOpenExternalLinks(False)
        lbl.linkActivated.connect(self._on_person_link_activated)
        lbl.setText(html_text)
        if tooltip:
            lbl.setToolTip(tooltip)
        return lbl

    def _official_name_index(self):
        """全名录人名索引 {name: [对象]}（含存殁，按年缓存）。

        供旧档纪事（无 people 账）反查人名；新档纪事落账了涉及
        人物 id，不走此索引。
        """
        cached = getattr(self, "_official_name_index_cache", None)
        if cached and cached[0] == self.year:
            return cached[1]
        idx = {}
        for o in (
            list(getattr(self, "ministers", []))
            + list(getattr(self, "local_officials", []))
            + list(getattr(self, "military_officials", []))
            + list(getattr(self, "eunuchs", []))
        ):
            name = getattr(o, "name", "")
            if name:
                idx.setdefault(name, []).append(o)
        self._official_name_index_cache = (self.year, idx)
        return idx

    def _pick_holder_id(self, holders, year):
        """同名多人择一：事件当年在世者从优，其次今存者。"""
        def rank(o):
            born = getattr(o, "birth_year", 0)
            alive = bool(getattr(o, "is_alive", True))
            died = getattr(o, "death_year", -1)
            fits = born <= year and (alive or died == -1 or died >= year)
            return (0 if fits else 1, 0 if alive else 1)
        return min(holders, key=rank).id

    def _names_to_links_html(self, text, mapping):
        """mapping {name: oid}：文本中各人名（不重叠命中）转为 <a> 链接。"""
        esc = html.escape
        hits = []
        for name, oid in mapping.items():
            start = text.find(name)
            while start != -1:
                hits.append((start, len(name), name))
                start = text.find(name, start + len(name))
        if not hits:
            return esc(text)
        hits.sort(key=lambda h: (h[0], -h[1]))
        parts, pos, last_end = [], 0, -1
        for start, ln, name in hits:
            if start < last_end:      # 与先前命中重叠（长名优先已被取）
                continue
            parts.append(esc(text[pos:start]))
            parts.append(self._person_anchor(mapping[name], name))
            pos = start + ln
            last_end = pos
        parts.append(esc(text[pos:]))
        return "".join(parts)

    def _linkify_names_html(self, text, people=None, year=None):
        """叙述文本 → 富文本：其中的官员/内臣人名转为可点链接。

        people 为事件落账的涉及人物（新档，精确）；旧档无此账，
        则在文本上滑窗截取 2–5 字片段反查全名录（长名优先，
        同名取事件当年在世者）。查无命中则原样转义返回。
        """
        if not text:
            return ""
        if people:
            mapping = {}
            for p in people:
                if p.get("id") is not None and p.get("name") and p["name"] in text:
                    mapping.setdefault(p["name"], p["id"])
            return self._names_to_links_html(text, mapping)

        idx = self._official_name_index()
        if not idx:
            return html.escape(text)
        year = self.year if year is None else year
        mapping = {}
        n = len(text)
        i = 0
        while i < n:
            hit = None
            for ln in range(min(5, n - i), 1, -1):
                holders = idx.get(text[i:i + ln])
                if holders:
                    hit = (text[i:i + ln], holders)
                    break
            if hit is None:
                i += 1
                continue
            name, holders = hit
            mapping.setdefault(name, self._pick_holder_id(holders, year))
            i += len(name)
        return self._names_to_links_html(text, mapping)

    # ── 生平纪略（subject/人物账落库之纪事，按人检索）──────────────

    def _ability_cell(self, ability):
        """表格能力格：九品雅化（空值画「—」）。"""
        if ability in (None, ""):
            return QTableWidgetItem("—")
        return QTableWidgetItem(fl.ab_table_text(ability))

    def _chronicle_year_lookup(self):
        """纪时串 → 绝对纪年映射（国运图标记与生平排序共用）。

        映射取自逐年国运账（dynasty_hp_history）之纪时；另备干支反查表
        （改元之年旧纪时串不入映射者，以岁次干支兜底）。
        """
        cached = getattr(self, "_chronicle_year_cache", None)
        if cached and cached[0] == self.year:
            return cached[1], cached[2]
        time_map, ganzhi_map = {}, {}
        for rec in self.dynasty_hp_history:
            t = rec.get("time") or ""
            y = rec.get("year")
            if not t or y is None:
                continue
            time_map[t] = y
            gz = t.rsplit("·", 1)[1] if "·" in t else ""
            if gz:
                ganzhi_map.setdefault(gz, []).append(y)
        self._chronicle_year_cache = (self.year, time_map, ganzhi_map)
        return time_map, ganzhi_map

    def collect_person_chronicle(self, name, ids=None, limit=0):
        """某人历年之事：天下纪事（subject 落账者精确命中；无 subject 者
        其名见于文本）+ 党争纪事（按人物账），时序合并去重。

        ids 为其身份账（person_ids）：党争纪事按 id 命中，跨转任不漏。
        默认返回完整生平；传入 limit 时仅保留最近若干条。
        """
        if not name:
            return []
        ids = {i for i in (ids or ()) if i is not None}
        time_map, ganzhi_map = self._chronicle_year_lookup()

        def year_of(time_str, explicit):
            if explicit is not None:
                return explicit
            y = time_map.get(time_str)
            if y is not None:
                return y
            gz = time_str.rsplit("·", 1)[1] if "·" in time_str else ""
            ys = ganzhi_map.get(gz) or []
            return ys[0] if len(ys) == 1 else None

        def event_people(ev):
            """取可用于身份判定的 people；旧档缺键仍是匿名副本。"""
            result = []
            for person in ev.get("people") or []:
                if not isinstance(person, dict) or person.get("id") is None:
                    continue
                result.append(dict(person))
            return result

        identity_accounts = {}
        for holder in (
                list(getattr(self, "ministers", []))
                + list(getattr(self, "local_officials", []))
                + list(getattr(self, "military_officials", []))
                + list(getattr(self, "eunuchs", []))
        ):
            holder_ids = frozenset(getattr(holder, "person_ids", {holder.id}))
            for holder_id in holder_ids:
                identity_accounts.setdefault(holder_id, holder_ids)

        def identity_token(official_id):
            """把转任产生的旧 id 归入同一身份账，独立官员仍各自保留。"""
            return identity_accounts.get(official_id, frozenset({official_id}))

        # 同一条党争事迹会同时存在于天下账与 party_events。先在所有来源
        # 上归并：精确副本压过匿名副本；不同明确参与者保留为不同记录。
        # 这样不会因遍历顺序让旧的贫信息副本覆盖新的身份账。
        grouped = {}
        for source in (self.event_happened[1:], getattr(self, "party_events", None) or []):
            for ev in source:
                text = ev.get("event", "")
                if not text:
                    continue
                people = event_people(ev)
                base = (ev.get("time", ""), text)
                grouped.setdefault(base, []).append((ev, people))

        candidates = []
        for entries in grouped.values():
            explicit = {}
            anonymous = []
            for ev, people in entries:
                if people:
                    # 旧朝/地方 id 可能是同一人的转任身份；不同明确身份
                    # （即使姓名相同）仍形成不同 key，不盲合并。
                    identity_key = frozenset(identity_token(p["id"]) for p in people)
                    # 相同显示纪时/文案不等于同一绝对年份的事件；有 year
                    # 时必须进入去重键，避免合法的同人跨年事件互相覆盖。
                    explicit_key = (identity_key, ev.get("year"))
                    old = explicit.get(explicit_key)
                    if old is None:
                        explicit[explicit_key] = (ev, people)
                    else:
                        # 同一身份账的副本取纪年较完整者；people 本身仍保留。
                        old_ev, old_people = old
                        old_score = (old_ev.get("year") is not None,
                                     sum(bool(p.get("name")) for p in old_people))
                        new_score = (ev.get("year") is not None,
                                     sum(bool(p.get("name")) for p in people))
                        if new_score > old_score:
                            explicit[explicit_key] = (ev, people)
                else:
                    anonymous.append((ev, people))
            if explicit:
                candidates.extend(explicit.values())
            elif anonymous:
                # 全是旧匿名副本时也只保留一条，但优先保留带 year 的记录。
                candidates.append(max(
                    anonymous,
                    key=lambda pair: pair[0].get("year") is not None,
                ))

        def unique_holder(person_name, event_year):
            """旧档按最长姓名与当年存殁状态解析；并列时不猜身份。"""
            index = self._official_name_index()
            holders = index.get(person_name, [])
            if not holders:
                return None
            event_year = self.year if event_year is None else event_year
            fitting = []
            for holder in holders:
                born = getattr(holder, "birth_year", 0)
                died = getattr(holder, "death_year", -1)
                alive = bool(getattr(holder, "is_alive", True))
                if born <= event_year and (alive or died == -1 or died >= event_year):
                    fitting.append(holder)
            fitting_accounts = {}
            for holder in fitting:
                fitting_accounts.setdefault(identity_token(holder.id), holder)
            if len(fitting_accounts) == 1:
                return next(iter(fitting_accounts.values()))
            all_accounts = {}
            for holder in holders:
                all_accounts.setdefault(identity_token(holder.id), holder)
            if len(all_accounts) == 1:
                return next(iter(all_accounts.values()))
            return None

        def matches_identity(holder):
            holder_ids = {getattr(holder, "id", None)} | set(
                getattr(holder, "person_ids", {getattr(holder, "id", None)})
            )
            return not ids or bool(holder_ids & ids)

        def legacy_text_match(text, event_year):
            """匿名旧账只按不重叠的最长姓名匹配，不把长名拆成前缀。"""
            index = self._official_name_index()
            if not index:
                return (name in text, [])
            names = sorted(index, key=len, reverse=True)
            i = 0
            while i < len(text):
                hit = next((candidate for candidate in names
                            if text.startswith(candidate, i)), None)
                if hit is None:
                    i += 1
                    continue
                if hit == name:
                    holder = unique_holder(hit, event_year)
                    if holder is None or not matches_identity(holder):
                        return False, []
                    return True, [{"id": holder.id, "name": holder.name}]
                i += len(hit)
            return False, []

        rows = []
        for ev, people in candidates:
            text = ev.get("event", "")
            event_year = ev.get("year")
            if people:
                # 一旦有明确 people，就绝不再用正文的姓名子串扩大归属。
                # people 的姓名同时隔离宗室与官员的独立数值 ID 空间；
                # 缺姓名的旧精确载荷无法证明归属，宁可不串入另一种人物传记。
                if not ids or not any(
                    p.get("id") in ids and p.get("name") == name
                    for p in people
                ):
                    continue
                row_people = people
            else:
                subject = ev.get("subject") or ""
                if subject == name:
                    holder = unique_holder(name, event_year)
                    if holder is not None and matches_identity(holder):
                        row_people = [{"id": holder.id, "name": holder.name}]
                    elif not self._official_name_index():
                        row_people = []
                    else:
                        continue
                elif not subject:
                    matched, row_people = legacy_text_match(text, event_year)
                    if not matched:
                        continue
                else:
                    continue
            rows.append({"time": ev.get("time", ""), "event": text,
                         "year": year_of(ev.get("time", ""), event_year),
                         "people": row_people})
        rows.sort(key=lambda r: (r["year"] if r["year"] is not None else 0, ))
        return rows[-limit:] if limit else rows

    def _add_chronicle_section(self, layout, rows, title="生平纪略"):
        """详情页的完整纪事：表格占满余下空间，长文随列宽换行。"""
        layout.addLayout(self.make_section(title, f"凡 {len(rows)} 条"))
        if not rows:
            empty = QLabel("暂无相关纪事")
            empty.setObjectName("hint_label")
            layout.addWidget(empty)
            layout.addStretch(1)
            return
        table = ChronicleTable()
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setColumnCount(2)
        table.setHorizontalHeaderLabels(["纪年", "纪事"])
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setDefaultSectionSize(28)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        table.setMinimumHeight(160)
        table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            time_item = QTableWidgetItem(r["time"])
            time_item.setTextAlignment(Qt.AlignLeft | Qt.AlignTop)
            table.setItem(i, 0, time_item)
            text = r["event"]
            label = self._person_link_label(
                self._linkify_names_html(text, r.get("people"), r.get("year")),
                tooltip=text,
            )
            label.setWordWrap(True)
            label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            label.setTextInteractionFlags(
                label.textInteractionFlags()
                | Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard
                | Qt.LinksAccessibleByKeyboard
            )
            table.setCellWidget(i, 1, label)
        layout.addWidget(table, 1)

    # ── 朋党（党争）UI ──────────────────────────────────────

    def update_party_ui(self):
        """朋党页：各党概览（现存前、已散后）+ 党争纪事（最近 60 条）。"""
        if not hasattr(self, "party_table"):
            return

        parties = sorted(
            self.parties,
            key=lambda p: (p.disbanded, -p.power, p.founded_year),
        )
        # 单遍扫描官员名录：各党在任人数 + 无党人数（名录逾万，不做逐党扫描）
        active_counts = {p.id: 0 for p in self.parties}
        unaffiliated = 0
        for o in getattr(self, "ministers", []) + getattr(self, "local_officials", []):
            if not o.is_alive or o.retired:
                continue
            if o.party_id is None:
                unaffiliated += 1
            elif o.party_id in active_counts:
                active_counts[o.party_id] += 1
        active_n = sum(1 for p in self.parties if not p.disbanded)
        active_civil_n = sum(active_counts.values()) + unaffiliated
        self.party_summary_label.setText(
            f"现存 {active_n} 党　·　在任文官 {active_civil_n} 人，"
            f"其中无党籍 {unaffiliated} 人"
        )
        self.party_table.setRowCount(0)
        for i, p in enumerate(parties):
            self.party_table.insertRow(i)
            leader = self.resolve_official_anywhere(p.leader_id)
            items = [
                p.name,
                p.style,
                leader.name if leader is not None else "（虚悬）",
                str(active_counts.get(p.id, 0)) if not p.disbanded else "—",
                str(p.power) if not p.disbanded else "—",
                self.format_year_era(p.founded_year),
                ("已散" if p.disbanded else "存") + (
                    "·附阉" if getattr(p, "eunuch_allied", False) else ""
                ),
            ]
            for col, text in enumerate(items):
                item = QTableWidgetItem(text)
                if col == 0:
                    item.setData(Qt.UserRole, p.id)
                    item.setToolTip("点击党名查看成员名录与党争始末")
                if col == 2 and leader is not None:
                    item.setData(Qt.UserRole, leader.id)
                    item.setToolTip("点击姓名查看详情")
                if col == 6:
                    item.setForeground(
                        QColor("#8b8071") if p.disbanded else QColor("#8f2f22")
                    )
                self.party_table.setItem(i, col, item)

        self.party_event_table.setRowCount(0)
        events = self.party_events[-60:]
        for i, ev in enumerate(reversed(events)):
            self.party_event_table.insertRow(i)
            self.party_event_table.setItem(i, 0, QTableWidgetItem(ev.get("time", "")))
            party_item = QTableWidgetItem(ev.get("party", ""))
            if ev.get("party_id") is not None:
                party_item.setData(Qt.UserRole, ev["party_id"])
                party_item.setToolTip("点击党名查看成员名录与党争始末")
            self.party_event_table.setItem(i, 1, party_item)
            ev_text = ev.get("event", "")
            self.party_event_table.setCellWidget(
                i, 2,
                self._person_link_label(
                    self._linkify_names_html(
                        ev_text, ev.get("people"), ev.get("year")
                    ),
                    tooltip=ev_text,
                ),
            )
        if events:
            self.party_event_table.scrollToTop()

    def on_party_table_clicked(self, row, column):
        if column == 2:     # 党魁姓名 → 人物详情
            item = self.party_table.item(row, 2)
            if item and item.data(Qt.UserRole) is not None:
                self.open_official_detail(int(item.data(Qt.UserRole)))
            return
        item = self.party_table.item(row, 0)
        if not item:
            return
        pid = item.data(Qt.UserRole)
        if pid is not None:
            self.show_party_detail_dialog(int(pid))

    def on_party_event_clicked(self, row, column):
        # 党名 → 党派详情；纪事中的人名为链接（linkActivated），不在此处理
        if column != 1:
            return
        item = self.party_event_table.item(row, 1)
        if item and item.data(Qt.UserRole) is not None:
            self.show_party_detail_dialog(int(item.data(Qt.UserRole)))

    def show_party_detail_dialog(self, pid):
        """弹出党派详情：沿革（势力折线图 + 历任党魁）、成员名录与党争始末。"""
        from dynasty.mixins.court import post_display
        from dynasty.mixins.local_gov import local_official_title
        from dynasty.party_chart import PartyPowerChartWidget

        p = self.get_party_by_id(pid)
        if p is None:
            return

        dialog, layout, _footer = create_popup_dialog(
            self, f"朋党 · {p.name}", 780, 680, scrollable=False,
        )

        section = QLabel(f"「{p.name}」")
        section.setObjectName("section_label")
        layout.addWidget(section)

        members = self.party_members(p.id)
        active_members = [o for o in members if o.is_alive and not o.retired]
        leader = self.resolve_official_anywhere(p.leader_id)
        leader_history = getattr(p, "leader_history", None) or []
        power_history = getattr(p, "power_history", None) or []
        peak_power = max([r.get("power", 0) for r in power_history], default=0)
        leader_years = 0
        for rec in leader_history:
            if rec.get("end_year") is None:
                leader_years = self.year - rec.get("start_year", self.year)
                break

        tabs = QTabWidget()
        layout.addWidget(tabs, 1)

        # —— 页一「沿革」：具体信息 + 势力折线图 + 历任党魁 ——
        origin_tab = QWidget()
        org_v = QVBoxLayout(origin_tab)
        org_v.setContentsMargins(6, 8, 6, 6)
        form = QFormLayout()
        form.addRow("党风:", QLabel(p.style))
        if leader is not None:
            form.addRow(
                "党魁:",
                self._person_link_label(
                    self._person_anchor(leader.id, leader.name)
                    + f"（在魁 {leader_years} 年）",
                    tooltip="点击姓名查看详情",
                ),
            )
        else:
            form.addRow("党魁:", QLabel("（虚悬）"))
        # 立党者即首任党魁（leader_history 首笔）；旧档无开账则按名录反查
        founder_obj = None
        if leader_history:
            founder_obj = self.resolve_official_anywhere(
                leader_history[0].get("mid")
            )
        if founder_obj is None and p.founder_name:
            holders = self._official_name_index().get(p.founder_name)
            if holders:
                founder_obj = self.resolve_official_anywhere(
                    self._pick_holder_id(holders, p.founded_year)
                )
        if founder_obj is not None:
            form.addRow(
                "立党:",
                self._person_link_label(
                    f"{self.format_year_era(p.founded_year)}（"
                    + self._person_anchor(founder_obj.id, founder_obj.name)
                    + "所创）",
                    tooltip="点击姓名查看详情",
                ),
            )
        else:
            form.addRow(
                "立党:",
                QLabel(f"{self.format_year_era(p.founded_year)}（{p.founder_name}所创）"),
            )
        if p.disbanded:
            form.addRow("党散:", QLabel(self.format_year_era(p.disbanded_year)))
        form.addRow("人数:", QLabel(f"在任 {len(active_members)} / 总 {len(members)}"))
        form.addRow(
            "势力:",
            QLabel(
                f"今 {p.power}　·　峰 {peak_power}"
                if not p.disbanded else f"—（峰值 {peak_power}）"
            ),
        )
        form.addRow("胜绩:", QLabel(f"党争得手 {p.strife_wins} 次"))
        form.addRow("魁替:", QLabel(f"历任党魁 {len(leader_history)} 人"))
        if getattr(p, "eunuch_allied", False):
            form.addRow(
                "附阉:",
                QLabel(
                    f"{self.format_year_era(p.eunuch_allied_year)}附司礼监为奥援"
                    if p.eunuch_allied_year else "附司礼监为奥援"
                ),
            )
        org_v.addLayout(form)
        tabs.addTab(origin_tab, "沿革")

        # 势力图单独成页，避免和党风、历任党魁表争抢纵向空间。
        power_tab = QWidget()
        power_v = QVBoxLayout(power_tab)
        power_v.setContentsMargins(6, 8, 6, 6)
        chart_section = QLabel("势力沿革")
        chart_section.setObjectName("section_label")
        power_v.addWidget(chart_section)
        chart_hint = QLabel(
            "上标历任党魁分段，◆ 竖线为党争要事（悬停查看逐年势力与纪事）"
        )
        chart_hint.setObjectName("hint_label")
        power_v.addWidget(chart_hint)
        chart = PartyPowerChartWidget(
            power_history,
            leader_history,
            [e for e in self.party_events if e.get("party_id") == p.id],
            year_fmt=self.format_year_era,
        )
        chart_scroll = QScrollArea()
        chart_scroll.setWidget(chart)
        chart_scroll.setWidgetResizable(False)
        chart_scroll.setAlignment(Qt.AlignCenter)
        power_v.addWidget(chart_scroll, 1)
        # 默认滚到最右（近年）；显示后再校一次，防布局未定时值不生效
        def _scroll_chart_end():
            bar = chart_scroll.horizontalScrollBar()
            bar.setValue(bar.maximum())
        chart_scroll.horizontalScrollBar().rangeChanged.connect(
            lambda _lo, _hi: _scroll_chart_end()
        )
        _scroll_chart_end()
        tabs.addTab(power_tab, "势力沿革")

        leaders_tab = QWidget()
        leaders_v = QVBoxLayout(leaders_tab)
        leaders_v.setContentsMargins(6, 8, 6, 6)
        leaders_section = QLabel("历任党魁")
        leaders_section.setObjectName("section_label")
        leaders_v.addWidget(leaders_section)
        lead_table = QTableWidget()
        lead_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        lead_table.setColumnCount(5)
        lead_table.setHorizontalHeaderLabels(
            ["起任", "迄任", "党魁", "时任官职", "去位缘由"]
        )
        lead_table.verticalHeader().setVisible(False)
        lead_table.setColumnWidth(0, 110)
        lead_table.setColumnWidth(1, 110)
        lead_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        lead_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        lead_table.setColumnWidth(4, 90)
        lead_table.setRowCount(0)
        for i, rec in enumerate(reversed(leader_history)):
            lead_table.insertRow(i)
            lead_table.setItem(
                i, 0, QTableWidgetItem(self.format_year_era(rec.get("start_year")))
            )
            lead_table.setItem(
                i, 1,
                QTableWidgetItem(
                    "在任" if rec.get("end_year") is None
                    else self.format_year_era(rec.get("end_year"))
                ),
            )
            name_item = QTableWidgetItem(rec.get("name", ""))
            name_item.setData(Qt.UserRole, rec.get("mid"))
            name_item.setToolTip("点击姓名查看详情")
            lead_table.setItem(i, 2, name_item)
            lead_table.setItem(i, 3, QTableWidgetItem(rec.get("post", "") or "—"))
            lead_table.setItem(
                i, 4,
                QTableWidgetItem(
                    "在任" if rec.get("end_year") is None
                    else (rec.get("end_reason") or "—")
                ),
            )

        def on_leader_clicked(row, column):
            if column != 2:
                return
            item = lead_table.item(row, 2)
            if item and item.data(Qt.UserRole) is not None:
                self.open_official_detail(int(item.data(Qt.UserRole)))

        lead_table.cellClicked.connect(on_leader_clicked)
        leaders_v.addWidget(lead_table, 1)
        tabs.addTab(leaders_tab, "历任党魁")

        # —— 页二「成员」：党内名录（可点开个人详情）——
        member_tab = QWidget()
        mem_v = QVBoxLayout(member_tab)
        mem_v.setContentsMargins(6, 8, 6, 6)
        if members:
            table = QTableWidget()
            table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            table.setColumnCount(5)
            table.setHorizontalHeaderLabels(["出身", "官职", "姓名", "能力", "状态"])
            table.verticalHeader().setVisible(False)
            table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            table.setRowCount(0)
            ordered = sorted(
                members,
                key=lambda o: (
                    0 if (o.is_alive and not o.retired) else 1,
                    -(o.ability or 0),
                ),
            )
            for i, o in enumerate(ordered):
                table.insertRow(i)
                is_local = hasattr(o, "province")
                if is_local:
                    post_txt = local_official_title(o)
                else:
                    post_txt = post_display(o.post) if o.post else "—"
                if getattr(o, "awaiting_court", False):
                    post_txt += "（候擢）"
                status = (
                    "在任" if (o.is_alive and not o.retired)
                    else ("去职" if o.is_alive else "已故")
                )
                table.setItem(i, 0, QTableWidgetItem("地方" if is_local else "朝堂"))
                table.setItem(i, 1, QTableWidgetItem(post_txt))
                name_item = QTableWidgetItem(o.name)
                name_item.setData(Qt.UserRole, o.id)
                name_item.setToolTip("点击姓名查看详情")
                table.setItem(i, 2, name_item)
                table.setItem(i, 3, QTableWidgetItem(fl.ab_table_text(o.ability)))
                table.setItem(i, 4, QTableWidgetItem(status))

            def on_member_clicked(row, column):
                if column != 2:
                    return
                item = table.item(row, 2)
                if item and item.data(Qt.UserRole) is not None:
                    self.open_official_detail(int(item.data(Qt.UserRole)))

            table.cellClicked.connect(on_member_clicked)
            mem_v.addWidget(table, 1)
        else:
            mem_v.addWidget(QLabel("（无成员记录）"))
        tabs.addTab(member_tab, f"成员（{len(members)}）")

        # —— 页三「纪事」：党争始末 ——
        events_tab = QWidget()
        ev_v = QVBoxLayout(events_tab)
        ev_v.setContentsMargins(6, 8, 6, 6)
        ev_table = QTableWidget()
        ev_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        ev_table.setColumnCount(2)
        ev_table.setHorizontalHeaderLabels(["纪年", "纪事"])
        ev_table.verticalHeader().setVisible(False)
        ev_table.setColumnWidth(0, 130)
        ev_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        ev_table.setRowCount(0)
        evs = [e for e in self.party_events if e.get("party_id") == p.id][-40:]
        for i, ev in enumerate(reversed(evs)):
            ev_table.insertRow(i)
            ev_table.setItem(i, 0, QTableWidgetItem(ev.get("time", "")))
            ev_text = ev.get("event", "")
            ev_table.setCellWidget(
                i, 1,
                self._person_link_label(
                    self._linkify_names_html(
                        ev_text, ev.get("people"), ev.get("year")
                    ),
                    tooltip=ev_text,
                ),
            )
        ev_v.addWidget(ev_table, 1)
        tabs.addTab(events_tab, f"纪事（{len(evs)}）")

        dialog.exec()

    def on_court_table_clicked(self, row, column):
        # 点姓名 → 官员详情；点职位等其它列 → 该职历任名录
        if column == 1:
            name_item = self.court_table.item(row, 1)
            if name_item:
                mid = name_item.data(Qt.UserRole)
                if mid is not None:
                    self.show_minister_detail_dialog(int(mid))
                    return
        post_item = self.court_table.item(row, 0)
        if not post_item:
            return
        post = post_item.data(Qt.UserRole)
        if not post:
            return
        self.show_post_history_dialog(post)

    def on_shoufu_table_clicked(self, row, column):
        name_item = self.shoufu_table.item(row, 0)
        if not name_item:
            return
        mid = name_item.data(Qt.UserRole)
        if mid is not None:
            self.show_minister_detail_dialog(int(mid))

    def _add_zi_hao_rows(self, form, person):
        """表字/绰号/别号三行（有则书；各详情弹窗共用）。"""
        zi = getattr(person, "zi", "")
        if zi:
            form.addRow("表字:", QLabel(zi))
        if getattr(person, "nickname", ""):
            form.addRow("绰号:", QLabel(f"「{person.nickname}」"))
        if getattr(person, "hao", ""):
            form.addRow("别号:", QLabel(person.hao))

    def _jiaoyou_label(self, o):
        """交游一行（详情弹窗）：同年、座主/门生、党籍、姻亲与政敌。

        纯展示拼装：同年与座主由 exam_year／开科账反查（与党争同源），
        党籍由 party_id，姻亲由外戚账，政敌由党争纪事人物账互见；
        无据则返回空串不书。
        """
        bits = []
        exam_year = getattr(o, "exam_year", None)
        if exam_year is not None:
            roster = self.ministers + self.local_officials
            same_year = [
                p for p in roster
                if p is not o and getattr(p, "exam_year", None) == exam_year
            ]
            pool = [p for p in same_year if p.is_alive and not p.retired] or same_year
            if pool:
                pool.sort(key=lambda p: -p.ability)
                names = "、".join(p.name for p in pool[:2])
                more = f"等{fl.cn_num(len(pool))}人" if len(pool) > 2 else ""
                bits.append(f"同年{names}{more}")
            sess = next(
                (s for s in self.exam_sessions if s["year"] == exam_year), None
            )
            if sess is not None:
                chief_mid = sess.get("chief_mid")
                if chief_mid and chief_mid in getattr(o, "person_ids", {o.id}):
                    n_disciples = sum(
                        1 for p in roster
                        if getattr(p, "exam_year", None) == exam_year and p is not o
                    )
                    if n_disciples:
                        bits.append(f"尝知贡举，得士{fl.cn_num(n_disciples)}人皆其门生")
                elif sess.get("chief"):
                    bits.append(f"座主{sess['chief']}")
        party = self.get_party_by_id(getattr(o, "party_id", None)) \
            if getattr(o, "party_id", None) is not None else None
        if party is not None and not getattr(party, "disbanded", False):
            bits.append(f"隶{party.name}")
        for w in getattr(self, "waiqi", None) or []:
            if w.get("name") == o.name and w.get("relation"):
                bits.append(f"后族（{w['relation']}）")
                break
        # 政敌：党争纪事人物账互见（弹劾/大狱/倾轧而同见一账者，取最频者）
        ids = getattr(o, "person_ids", {o.id})
        rivals = {}
        for ev in self.party_events:
            people = ev.get("people") or []
            text = ev.get("event", "")
            if not people or not any(k in text for k in ("劾", "狱", "逐", "倾轧", "攻")):
                continue
            if not any(pe.get("id") in ids for pe in people):
                continue
            for pe in people:
                if pe.get("id") in ids:
                    continue
                name = pe.get("name")
                if name:
                    rivals[name] = rivals.get(name, 0) + 1
        jibe = fl.jiaoyou_jibe(max(rivals, key=rivals.get)) if rivals else ""
        if not bits and not jibe:
            return ""
        text = "，".join(bits[:3])
        if jibe:
            text = f"{text}，{jibe}" if text else jibe
        elif text:
            text += "。"
        return text

    def show_minister_detail_dialog(self, mid):
        """弹出朝臣个人详情：履历、材具、去向等。"""
        from dynasty.mixins.court import (
            EXIT_LABELS, POST_PINJI, format_term_years, post_display,
        )
        from dynasty.mixins.local_gov import LOCAL_EXIT_LABELS

        person = self.resolve_official_anywhere(mid)
        if person is None:
            return
        # 该人现为武官（不应发生，武官不与文官互转，防误弹）：改弹武臣详情
        if getattr(person, "is_military", False):
            self.show_military_detail_dialog(person.id)
            return
        # 该人当前已在地方为地方官（贬谪后）：改弹地方官详情
        if hasattr(person, "province"):
            self.show_local_official_detail_dialog(person.id)
            return
        m = person

        dialog, pages = create_detail_dialog(self,
            f"朝臣 · {m.name}", 560, 680,
            ("人物详情", "仕途履历", "生平纪略"),
        )
        layout = pages["人物详情"]

        add_detail_heading(layout, "朝臣详情")

        form = QFormLayout()
        form.addRow("姓名:", QLabel(m.name))
        self._add_zi_hao_rows(form, m)
        if getattr(m, "origin", ""):
            form.addRow("籍贯:", QLabel(m.origin))
        if getattr(m, "exam_origin", ""):
            form.addRow("出身:", QLabel(m.exam_origin))
        age_now = self.year - m.birth_year if m.is_alive else (
            m.death_year - m.birth_year if m.death_year >= 0 else m.age
        )
        form.addRow("年龄:", QLabel(str(age_now)))
        if m.death_year >= 0:
            life = f"{m.birth_year}—{m.death_year}"
        else:
            life = f"{m.birth_year}—"
        form.addRow("生卒:", QLabel(life))
        if m.is_alive and not m.retired:
            status = "在任"
        elif m.is_alive and m.retired:
            status = "去职闲居"
        else:
            status = "已故"
        form.addRow("状态:", QLabel(status))
        post_label = post_display(m.post) if m.post else "—"
        if getattr(m, "dianGe", ""):
            post_label = f"{m.dianGe}大学士（{post_label}）" if post_label != "群辅" \
                else f"{m.dianGe}大学士（内阁群辅）"
        form.addRow("现任/末任:", QLabel(post_label))
        form.addRow("品级:", QLabel(POST_PINJI.get(m.post, "—")))
        full_label = QLabel(self.full_official_title(m))
        full_label.setWordWrap(True)
        form.addRow("全衔:", full_label)
        if getattr(m, "jiaxian", ""):
            form.addRow("加衔:", QLabel(m.jiaxian))
        if getattr(m, "zengguan", ""):
            form.addRow("赠官:", QLabel(m.zengguan))
        form.addRow("能力:", QLabel(str(m.ability)))
        form.addRow(
            fl.KAO_LABEL,
            QLabel(fl.person_kao(
                m.ability, getattr(m, "ambition", None),
                getattr(m, "integrity", None),
                personality=getattr(m, "personality", None),
            )),
        )
        pers_lbl = QLabel(fl.personality_text(getattr(m, "personality", None)))
        if pers_lbl.text():
            pers_lbl.setToolTip(fl.personality_desc(m.personality))
            form.addRow("性情:", pers_lbl)
        jiaoyou_txt = self._jiaoyou_label(m)
        if jiaoyou_txt:
            jiaoyou_lbl = QLabel(jiaoyou_txt)
            jiaoyou_lbl.setWordWrap(True)
            form.addRow("交游:", jiaoyou_lbl)
        form.addRow("考绩:", QLabel(fl.kaoji_detail_text(m.merit)))
        form.addRow("仕途年数:", QLabel(str(max(0, (m.death_year if m.death_year >= 0 else self.year) - m.entry_year))))
        if m.quanchen:
            form.addRow("权柄:", QLabel("曾威权震主"))
        if getattr(m, "disgraced", False):
            form.addRow("名声:", QLabel("曾以罪去职"))
        if m.shihao:
            form.addRow("谥号:", QLabel(m.shihao))
        layout.addLayout(form)

        career_layout = pages["仕途履历"]
        add_detail_heading(career_layout, "仕途履历")

        career = self.get_minister_career(mid)
        table = QTableWidget()
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setColumnCount(5)
        table.setHorizontalHeaderLabels(["官职", "能力", "就任", "任期", "去向"])
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setRowCount(0)
        for i, rec in enumerate(career):
            table.insertRow(i)
            post_txt = post_display(rec.get("post", ""))
            if rec.get("province"):
                post_txt = f"{rec['province']}{post_txt}"
            table.setItem(i, 0, QTableWidgetItem(post_txt))
            table.setItem(i, 1, self._ability_cell(rec.get("ability")))
            table.setItem(
                i, 2,
                QTableWidgetItem(self.format_appoint_label(rec.get("start_year"), m.birth_year)),
            )
            table.setItem(
                i, 3,
                QTableWidgetItem(format_term_years(rec["start_year"], rec["end_year"], self.year)),
            )
            exit_txt = (EXIT_LABELS.get(rec.get("exit") or "", "")
                        or LOCAL_EXIT_LABELS.get(rec.get("exit") or "", "")
                        or rec.get("exit") or "在任")
            table.setItem(i, 4, QTableWidgetItem(exit_txt))
        if career:
            table.scrollToBottom()
        keep_detail_table_visible(table)
        career_layout.addWidget(table, 1)

        chronicle_layout = pages["生平纪略"]
        self._add_chronicle_section(
            chronicle_layout,
            self.collect_person_chronicle(m.name, getattr(m, "person_ids", {m.id})),
        )

        dialog.exec()

    def show_post_history_dialog(self, post):
        """弹出某官职的历任名录（姓名、能力、任期、去向、谥号）。"""
        from dynasty.mixins.court import EXIT_LABELS, QUNFU_POSTS, format_term_years

        history = self.get_post_history(post)
        title_post = post_display(post)
        if post in QUNFU_POSTS:
            # 三席界面统称群辅，弹窗标明席次以免混淆
            seat = {"群辅一": "一席", "群辅二": "二席", "群辅三": "三席"}.get(post, "")
            title_post = f"群辅（{seat}）" if seat else "群辅"

        dialog, layout, _footer = create_popup_dialog(
            self, f"历任 · {title_post}", 640, 480,
        )

        section = QLabel(f"历任 · {title_post}")
        section.setObjectName("section_label")
        layout.addWidget(section)

        holder = self.get_post_holder(post)
        if holder is not None:
            tenure = max(0, self.year - holder.post_since_year)
            career = max(0, self.year - holder.entry_year)
            holder_row = QHBoxLayout()
            holder_row.setContentsMargins(0, 0, 0, 0)
            holder_row.setSpacing(0)

            holder_prefix = QLabel("现任：")
            holder_row.addWidget(holder_prefix)

            holder_btn = QPushButton(holder.name)
            holder_btn.setFlat(True)
            holder_btn.setCursor(Qt.PointingHandCursor)
            holder_btn.setToolTip("点击姓名查看详情")
            holder_btn.clicked.connect(lambda _=False, mid=holder.id: self.show_minister_detail_dialog(mid))
            holder_row.addWidget(holder_btn)

            holder_suffix = QLabel(
                f"　·　能力 {holder.ability}　·　本任 {tenure} 年　·　仕途 {career} 年"
            )
            holder_row.addWidget(holder_suffix)
            holder_row.addStretch(1)
            layout.addLayout(holder_row)
        else:
            hint = QLabel("现任：（虚位）")
            layout.addWidget(hint)

        table = QTableWidget()
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setColumnCount(5)
        table.setHorizontalHeaderLabels(["姓名", "能力", "任期", "去向", "谥号"])
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setRowCount(0)
        for i, rec in enumerate(history):
            table.insertRow(i)
            name_item = QTableWidgetItem(rec["name"])
            name_item.setData(Qt.UserRole, rec.get("mid"))
            name_item.setToolTip("点击姓名查看详情")
            table.setItem(i, 0, name_item)
            table.setItem(i, 1, self._ability_cell(rec.get("ability")))
            table.setItem(
                i, 2,
                QTableWidgetItem(format_term_years(rec["start_year"], rec["end_year"], self.year)),
            )
            exit_txt = EXIT_LABELS.get(rec["exit"], rec["exit"]) or "在任"
            table.setItem(i, 3, QTableWidgetItem(exit_txt))
            person = self.resolve_official_anywhere(rec.get("mid"))
            shi = ""
            if person is not None and not person.is_alive and person.shihao:
                shi = person.shihao
            table.setItem(i, 4, QTableWidgetItem(shi or "—"))
        if history:
            table.scrollToBottom()

        def on_hist_clicked(row, column):
            if column != 0:
                return
            item = table.item(row, 0)
            if not item:
                return
            mid = item.data(Qt.UserRole)
            if mid is not None:
                self.show_minister_detail_dialog(int(mid))

        table.cellClicked.connect(on_hist_clicked)
        layout.addWidget(table, 1)

        dialog.exec()

    def update_family_tree(self):
        tree = self.family_tree_widget
        updates_enabled = tree.updatesEnabled()
        tree.setUpdatesEnabled(False)
        try:
            tree.clear()

            # 树只展示重要人物（在世/有爵/帝系），避免未封已故支系撑爆 UI
            males = [
                p for p in self.people
                if p.gender == "M" and self.is_important_person(p)
            ]
            if not males:
                return

            # 补全祖先链，保证树不断档
            id_all = {p.id: p for p in self.people if p.gender == "M"}
            shown = {p.id: p for p in males}
            for p in list(males):
                cur = p
                while cur and cur.father_id is not None and cur.father_id not in shown:
                    father = id_all.get(cur.father_id)
                    if not father:
                        break
                    shown[father.id] = father
                    cur = father
            males = list(shown.values())

            # 按父系构建世系树（开国皇帝为根）
            id_map = {p.id: p for p in males}
            children_map = {p.id: [] for p in males}
            roots = []
            for p in males:
                fid = p.father_id
                if fid in id_map:
                    children_map[fid].append(p)
                else:
                    roots.append(p)

            for cid in children_map:
                children_map[cid].sort(key=lambda x: (x.birth_year, x.id))

            seen = set()

            def make_node(parent, person):
                # 支系沿父链向下传递；访问防护与展开层数相互独立。
                pending = [(parent, person, 0, self.get_clan_branch(person))]
                while pending:
                    parent_item, person, depth, branch = pending.pop()
                    if person.id in seen:
                        continue
                    seen.add(person.id)
                    is_now = (person.id == self.current_emperor_pid)
                    title_str = f" {person.title}" if person.title else ""
                    name_str = ("★ " if is_now else "") + person.name + ("（今上）" if is_now else "") + title_str
                    status = "存活" if person.is_alive else "已故"
                    if person.extinct:
                        status += "·绝嗣"
                    shimiao = ""
                    if person.miaohao:
                        shimiao = f"庙号 {person.miaohao}"
                    elif person.shihao:
                        shimiao = person.shihao
                    if person.zunhao and person.is_alive:
                        shimiao = (shimiao + "　" if shimiao else "") + f"尊号 {person.zunhao}"
                    # 与 get_guobie 一致，但不为每个节点重复上溯祖先。
                    if is_now or person.title in ("皇帝", "太子") or person.miaohao:
                        guobie = "皇室"
                    else:
                        guobie = person.title_name or branch or "未封"
                    node = QTreeWidgetItem(parent_item, [
                        name_str, guobie, status, shimiao, str(person.generation),
                    ])
                    node.setData(0, Qt.UserRole, person.id)
                    # 默认只展开前两代，减少布局开销；不限制实际树深。
                    node.setExpanded(depth < 2)
                    child_branch = (person.title_name
                                    if person.title_name and person.title_rank in (1, 2)
                                    else branch)
                    for child in reversed(children_map.get(person.id, [])):
                        pending.append((node, child, depth + 1, child_branch))

            # 开国皇帝（无父者）为根；其余旁支归入“旁系”
            roots.sort(key=lambda x: (0 if x.father_id is None else 1, x.generation, x.birth_year, x.id))
            main_root = None
            side_roots = []
            for r in roots:
                if r.father_id is None and main_root is None:
                    main_root = r
                else:
                    side_roots.append(r)

            if main_root is not None:
                make_node(tree, main_root)
            if side_roots:
                side_item = QTreeWidgetItem(tree, ["旁系 / 来源不详", "", "", "", ""])
                side_item.setExpanded(True)
                for r in side_roots:
                    make_node(side_item, r)
        finally:
            tree.setUpdatesEnabled(updates_enabled)

    def update_fief_list(self):
        if not hasattr(self, "fief_table"):
            return
        fiefs = self.collect_fiefs()
        alive_fiefs = sum(1 for f in fiefs if not f["extinct"])
        if hasattr(self, "fief_count_label"):
            self.fief_count_label.setText(
                f"存续 {alive_fiefs}　·　共计 {len(fiefs)}"
            )
        self.fief_table.setRowCount(0)
        for i, fief in enumerate(fiefs):
            self.fief_table.insertRow(i)
            current = fief["current"]
            current_name = current.name if current else "—"
            rank_label = self.get_rank_label(fief["rank"])
            rank_short = self.get_rank_short(fief["rank"]) if fief["rank"] else "—"
            full_title = self.format_enfeoffed_title(fief["name"], fief["rank"]) if fief["rank"] else fief["name"]
            status = "绝" if fief["extinct"] else "存"
            # 就国之省（封国挂靠政区，见 titles._assign_fief_region）
            region = fief["region"]
            display_name = f"{fief['name']}（{region}）" if region else fief["name"]
            # 同名回池再授为独立封次，表项可区分且选择键不随排序变化。
            display_name += f" · 始封 {fief['holders'][0].name}"
            items = [display_name, rank_short, current_name, status]
            for col, text in enumerate(items):
                item = QTableWidgetItem(text)
                if col == 0:
                    item.setData(Qt.UserRole, fief["id"])
                    tip = full_title or fief["name"]
                    if region:
                        tip += f"　之国于{region}"
                    if current:
                        tip += f"　国主 {current.name}"
                    tip += f"　在世 {fief['alive_count']}/{fief['total_count']}"
                    item.setToolTip(tip)
                if col == 3 and fief["extinct"]:
                    item.setForeground(QColor("#8f2f22"))
                self.fief_table.setItem(i, col, item)
        # 若当前选中的封国仍在，刷新右侧世系；否则清空
        if hasattr(self, "_selected_fief_name") and self._selected_fief_name:
            names = {f["id"] for f in fiefs}
            if self._selected_fief_name in names:
                for row in range(self.fief_table.rowCount()):
                    if self.fief_table.item(row, 0).data(Qt.UserRole) == self._selected_fief_name:
                        self.fief_table.selectRow(row)
                        break
                self.show_fief_lineage(self._selected_fief_name)
            else:
                self.fief_lineage_tree.clear()
                self.fief_detail_label.setText("点选左侧封国，查看该支世系")
                self._selected_fief_name = None

    def build_lineage_tree_widget(self, root_person, fief_name=None):
        """构建以 root 为根的男系世系树。"""
        tree = QTreeWidget()
        tree.setColumnCount(4)
        tree.setHeaderLabels(["姓名 / 称号", "状态", "谥号", "代数"])
        tree.setColumnWidth(0, 220)
        tree.setColumnWidth(1, 80)
        tree.setColumnWidth(2, 140)
        tree.setColumnWidth(3, 50)
        tree.setAlternatingRowColors(True)

        if not root_person:
            return tree

        def node_label(p):
            title_str = f" {p.title}" if p.title else ""
            mark = ""
            if p.id == self.current_emperor_pid:
                mark = "★ "
            if fief_name and p.is_alive and p.has_title and p.title_name == fief_name:
                mark = "◆ " + mark
            return mark + p.name + title_str

        def status_of(p):
            s = "存活" if p.is_alive else "已故"
            if p.extinct:
                s += "·绝嗣"
            if p.is_heir:
                s += "·世子"
            return s

        def shimiao_of(p):
            if p.miaohao:
                return f"庙号 {p.miaohao}"
            return p.shihao or ""

        seen = set()
        pending = [(tree, root_person, 0)]
        while pending:
            parent_item, person, depth = pending.pop()
            if person.id in seen:
                continue
            seen.add(person.id)
            item = QTreeWidgetItem(parent_item, [
                node_label(person),
                status_of(person),
                shimiao_of(person),
                str(person.generation),
            ])
            item.setData(0, Qt.UserRole, person.id)
            item.setExpanded(depth < 6)
            sons = []
            for cid in person.children:
                child = self.get_person_by_id(cid)
                if child and child.gender == "M":
                    sons.append(child)
            sons.sort(key=lambda c: (c.birth_year, c.id))
            for son in reversed(sons):
                pending.append((item, son, depth + 1))

        tree.itemDoubleClicked.connect(self.on_lineage_tree_person_clicked)
        return tree

    def on_lineage_tree_person_clicked(self, item, column):
        pid = item.data(0, Qt.UserRole)
        if pid is None:
            return
        self.show_person_detail_dialog(int(pid))

    def on_family_tree_item_clicked(self, item, column):
        pid = item.data(0, Qt.UserRole)
        if pid is None:
            return
        self.show_person_detail_dialog(int(pid))

    def on_family_table_clicked(self, row, column):
        pid_item = self.family_table.item(row, 0)
        if not pid_item:
            return
        try:
            pid = int(pid_item.text())
        except ValueError:
            return
        self.show_person_detail_dialog(pid)

    def on_fief_table_clicked(self, row, column):
        name_item = self.fief_table.item(row, 0)
        if not name_item:
            return
        fief_name = name_item.data(Qt.UserRole) or name_item.text()
        self._selected_fief_name = fief_name
        self.show_fief_lineage(fief_name)

    def show_fief_lineage(self, fief_name):
        if not hasattr(self, "fief_lineage_tree"):
            return
        fiefs = {f["id"]: f for f in self.collect_fiefs()}
        fief = fiefs.get(fief_name)
        self.fief_lineage_tree.clear()
        if not fief:
            self.fief_detail_label.setText("封国不存在")
            return

        rank_label = self.get_rank_label(fief["rank"])
        full_title = (
            self.format_enfeoffed_title(fief["name"], fief["rank"])
            if fief["rank"] else fief["name"]
        )
        current = fief["current"]
        current_txt = current.name if current else "—"
        status = (fief["reason"] or "绝封") if fief["extinct"] else "存续"
        history = " → ".join(h.name for h in fief["holders"])
        self.fief_detail_label.setText(
            f"{full_title}（{rank_label}）　·　国主 {current_txt}　·　"
            f"在世 {fief['alive_count']}/{fief['total_count']}　·　{status}"
            f"　·　历任 {history}"
        )

        # 世系：以最早受封者为根，展示其男系后裔；同封国者加标记
        root = self.find_fief_lineage_root(fief_name)
        lineage_people = self.fief_lineage_people(fief_name)
        if not root:
            return

        # 重建到内嵌树
        self.fief_lineage_tree.setUpdatesEnabled(False)
        self.fief_lineage_tree.clear()

        holders_ids = {h.id for h in fief["holders"]}

        def node_label(p):
            title_str = (" " + self.format_enfeoffed_title(fief["name"], fief["rank"])) if p.id in holders_ids else ""
            mark = ""
            if current and p.id == current.id:
                mark = "◆ "
            elif p.id in holders_ids:
                mark = "· "
            return mark + p.name + title_str

        def status_of(p):
            s = "存活" if p.is_alive else "已故"
            if p.extinct:
                s += "·绝嗣"
            if p.is_heir:
                s += "·世子"
            if current and p.id == current.id:
                s += "·国主"
            return s

        def shimiao_of(p):
            if p.miaohao:
                return f"庙号 {p.miaohao}"
            return p.shihao or ""

        def add_node(parent_item, person, depth=0):
            # 只展示：本封国持有者，或其后裔中有本封国者（保持世系连通）
            item = QTreeWidgetItem(parent_item if parent_item is not None else self.fief_lineage_tree, [
                node_label(person),
                status_of(person),
                shimiao_of(person),
                str(person.generation),
            ])
            # 裁剪后仍保留最小历史，但不产生指向已不存在人物的链接。
            if self.get_person_by_id(person.id) is not None:
                item.setData(0, Qt.UserRole, person.id)
            item.setExpanded(True)
            sons = []
            for cid in person.children:
                child = lineage_people.get(cid)
                if child and child.gender == "M":
                    sons.append(child)
            sons.sort(key=lambda c: (c.birth_year, c.id))
            for son in sons:
                add_node(item, son, depth + 1)

        add_node(None, root)
        self.fief_lineage_tree.setUpdatesEnabled(True)

    def show_person_detail_dialog(self, pid):
        person = self.get_person_by_id(pid)
        if not person:
            return

        dialog, pages = create_detail_dialog(self,
            f"人物 · {person.name}", 720, 700,
            ("人物详情", "生平纪略", "家族世系"),
        )
        layout = pages["人物详情"]

        # —— 基本信息 ——
        add_detail_heading(layout, "人物详情")

        form = QFormLayout()
        form.addRow("姓名:", QLabel(person.name))
        form.addRow("年龄:", QLabel(str(person.age)))
        form.addRow("生卒:", QLabel(self.format_person_year(person)))
        form.addRow("状态:", QLabel("存活" if person.is_alive else "已故"))
        form.addRow("代数:", QLabel(str(person.generation)))
        form.addRow("字辈:", QLabel(self.get_zibei_char(person.generation) if self.zibei_poem else "—"))
        form.addRow("称号:", QLabel(person.title or "—"))
        form.addRow("国别:", QLabel(self.get_guobie(person)))
        form.addRow("封号:", QLabel(person.title_name or "—"))
        form.addRow("爵位:", QLabel(self.get_rank_label(person.title_rank) if person.title_rank else "—"))
        form.addRow("世子:", QLabel("是" if person.is_heir else "否"))
        form.addRow("在封:", QLabel("是" if person.has_title else "否"))
        form.addRow("能力:", QLabel(str(person.ability)))
        form.addRow(fl.KAO_LABEL, QLabel(fl.person_kao(person.ability)))
        form.addRow("父亲:", QLabel(self.get_father_name(person)))
        form.addRow("子嗣:", QLabel(self.get_children_summary(person)))
        if person.miaohao:
            form.addRow("庙号:", QLabel(person.miaohao))
        if person.shihao:
            form.addRow("谥号:", QLabel(person.shihao))
        if person.zunhao:
            form.addRow("尊号:", QLabel(person.zunhao))
        # 性习（帝系独有；登基掷定）
        if getattr(person, "traits", None):
            form.addRow("性习:", QLabel(fl.emperor_traits_text(person.traits)))
        if person.extinct:
            form.addRow("绝嗣:", QLabel("是"))
        if person.adopted_from is not None:
            adp = self.get_person_by_id(person.adopted_from)
            form.addRow("过继自:", QLabel(adp.name if adp else str(person.adopted_from)))
        layout.addLayout(form)

        chronicle_layout = pages["生平纪略"]
        self._add_chronicle_section(
            chronicle_layout,
            self.collect_person_chronicle(person.name, {person.id}),
            title="生平纪略",
        )

        # —— 家族树（图示：中心 ±2 代，可展开 / 全屏）——
        family_layout = pages["家族世系"]
        add_detail_heading(family_layout, "家族树（男系）")

        chart_panel = LineageChartPanel(
            get_person_by_id=self.get_person_by_id,
            center_person=person,
            focus_id=person.id,
            current_emperor_pid=self.current_emperor_pid,
            compact=True,
        )
        chart_panel.personActivated.connect(self.show_person_detail_dialog)
        family_layout.addWidget(chart_panel, 1)

        dialog.exec()

    def show_family_tree_dialog(self, row, column):
        """兼容旧双击入口 → 人物详情。"""
        self.on_family_table_clicked(row, column)

    # —— 历代帝王列表与实录（国祚 tab / 结束弹窗共用） ——

    def _emperor_table_fill(self, table):
        """历代帝王两处列表共用的填表：庙谥、史评、性习（悬浮）与葬陵并陈。"""
        table.setRowCount(0)
        for i, emp in enumerate(self.listjson):
            table.insertRow(i)
            table.setItem(i, 0, QTableWidgetItem(str(emp.get("id", i + 1))))
            table.setItem(i, 1, QTableWidgetItem(emp.get("miaohao", "")))
            table.setItem(i, 2, QTableWidgetItem(emp.get("shihao", "")))
            table.setItem(i, 3, QTableWidgetItem(emp.get("name", "")))
            table.setItem(i, 4, QTableWidgetItem(str(emp.get("age", ""))))
            table.setItem(i, 5, QTableWidgetItem(emp.get("nianhao", "")))
            table.setItem(i, 6, QTableWidgetItem(str(emp.get("jinian", ""))))
            table.setItem(i, 7, QTableWidgetItem(fl.ab_table_text(emp.get("ab", 5))))
            verdict_item = QTableWidgetItem(emp.get("verdict", ""))
            traits = emp.get("traits") or []
            if traits:
                verdict_item.setToolTip(fl.emperor_traits_text(traits))
            table.setItem(i, 8, verdict_item)
            ling = emp.get("ling", "")
            if ("ling" not in emp and self.dynasty_die
                    and emp.get("pid") is not None
                    and emp["pid"] == self.current_emperor_pid):
                # 旧档仅凭亡国标志和末帝身份确认无陵，不牵连先帝。
                ling = None
            if ling:
                ling_txt = f"葬{ling}"
            elif ling is None:
                ling_txt = "无所葬"
            else:
                ling_txt = "—"
            table.setItem(i, 9, QTableWidgetItem(ling_txt))

    def on_emperor_table_clicked(self, row, column):
        """历代帝王列表：点击行翻阅本帝实录。"""
        if 0 <= row < len(self.listjson):
            self.show_emperor_shilu_dialog(self.listjson[row])

    def show_emperor_shilu_dialog(self, emp):
        """实录：一帝一生之档案（庙谥并释、性习、年号沿革、国运始末、
        葬陵、「史臣曰」与生平纪略）。"""
        miaohao = emp.get("miaohao", "")
        shihao = emp.get("shihao", "")
        name = emp.get("name", "")
        title_bits = [b for b in (miaohao, shihao, name) if b]
        dialog, pages = create_detail_dialog(self,
            "实录 · " + "　".join(title_bits), 560, 720,
            ("帝纪", "在位纪略"),
        )
        layout = pages["帝纪"]

        add_detail_heading(layout, "帝纪")

        form = QFormLayout()
        if emp.get("zunhao"):
            form.addRow("尊号:", QLabel(emp["zunhao"]))
        if miaohao or shihao:
            gloss_bits = []
            mg = fl.miaohao_gloss(miaohao)
            sg = fl.shihao_gloss(shihao)
            if mg:
                gloss_bits.append(mg)
            if sg:
                gloss_bits.append(sg)
            body = f"{miaohao}{'　' if miaohao and shihao else ''}{shihao}"
            if gloss_bits:
                body += "（" + "；".join(gloss_bits) + "）"
            form.addRow("庙谥:", QLabel(body))
        form.addRow("享年:", QLabel(f"春秋{fl.cn_num(emp.get('age', 0))}"))
        form.addRow(
            "在位:",
            QLabel(f"{fl.cn_num(emp.get('jinian', 0))}年" if emp.get("jinian") else "—"),
        )
        if emp.get("nianhao"):
            form.addRow("年号:", QLabel(emp["nianhao"]))
        if emp.get("empress"):
            form.addRow("皇后:", QLabel(emp["empress"]))
        traits = emp.get("traits") or []
        if traits:
            form.addRow("性习:", QLabel(fl.emperor_traits_text(traits)))
        if emp.get("dynasty_hp_start") is not None:
            form.addRow(
                "国运:",
                QLabel(
                    f"始{emp.get('dynasty_hp_start', 0):.0f}　终{emp.get('dynasty_hp_end', 0):.0f}"
                    f"　峰{emp.get('dynasty_hp_peak', 0):.0f}　谷{emp.get('dynasty_hp_trough', 0):.0f}"
                ),
            )
        # 旧档缺键与列表同为未记；亡国无陵须有明确标记或末帝依据。
        ling = emp.get("ling", "")
        if ("ling" not in emp and self.dynasty_die
                and emp.get("pid") is not None
                and emp["pid"] == self.current_emperor_pid):
            # 缺键本身不是亡国证据；须同时确认本条为亡国时的末帝。
            ling = None
        if ling:
            form.addRow("葬陵:", QLabel(f"{emp['ling']}（山陵之制，一朝不重名）"))
        elif ling is None:
            # ling=None 专为亡国之君所记（崩后未及营陵）
            form.addRow("葬陵:", QLabel("国亡，无所葬"))
        else:
            form.addRow("葬陵:", QLabel("—"))
        layout.addLayout(form)

        shichen = emp.get("shichen", "")
        if shichen:
            shichen_lbl = QLabel(f"<i>{shichen}</i>")
            shichen_lbl.setWordWrap(True)
            layout.addWidget(shichen_lbl)

        pid = emp.get("pid")
        if pid:
            chronicle_layout = pages["在位纪略"]
            self._add_chronicle_section(
                chronicle_layout,
                self.collect_person_chronicle(name, {pid}),
                title="在位纪略",
            )
        else:
            pages["在位纪略"].addWidget(QLabel("暂无在位纪略"))

        dialog.exec()

    def show_end_game_dialog(self):

        self._emperor_table_fill(self.dialog_emperor_list_table)

        self.dialog_event_table.setRowCount(0)
        for i, ev in enumerate(self.event_happened[1:]):
            self.dialog_event_table.insertRow(i)
            self.dialog_event_table.setItem(i, 0, QTableWidgetItem(ev.get("time", "")))
            self.dialog_event_table.setItem(i, 1, QTableWidgetItem(ev.get("emperor", "")))
            self.dialog_event_table.setItem(i, 2, QTableWidgetItem(ev.get("event", "")))
            _cat = fl.event_category(ev.get("event", ""))
            _hex = fl.EVENT_CATEGORY_COLORS.get(_cat)
            if _hex and self.dialog_event_table.item(i, 2) is not None:
                self.dialog_event_table.item(i, 2).setForeground(QColor(_hex))

        self._populate_liezhuan()
        self._populate_shifan()

        if self.auto_run:
            self.toggle_auto_run()

        self.end_game_dialog.exec()

    # —— 名臣列传（终局页） ——

    def _compose_liezhuan(self, o):
        """一人一传：名号、履历之概、历年之事与史臣按语（富文本）。

        返回 (名录标签, 传文 HTML)。
        """
        from dynasty.mixins.court import post_display
        from dynasty.mixins.local_gov import local_official_title
        from dynasty.mixins.military import military_post_display
        from dynasty.mixins.nobility import military_jue_title_display

        is_eunuch = getattr(o, "is_eunuch", False)
        is_military = getattr(o, "is_military", False)
        if is_military:
            post_txt = (
                military_post_display(o.station, o.post) if getattr(o, "post", "") else ""
            )
        elif is_eunuch:
            from dynasty.mixins.eunuch import eunuch_post_display
            post_txt = eunuch_post_display(getattr(o, "post", ""))
        elif hasattr(o, "province"):
            post_txt = local_official_title(o)
        else:
            post_txt = post_display(getattr(o, "post", "")) if getattr(o, "post", "") else ""

        head = o.name
        jue = military_jue_title_display(o) if is_military else ""
        shihao = getattr(o, "shihao", "")   # 内臣不获谥，无此字段
        parts = []
        if getattr(o, "nickname", ""):
            parts.append(f"人号「{o.nickname}」")
        if jue:
            parts.append(jue)
        if shihao:
            parts.append(f"谥{shihao}")
        if parts:
            head += "（" + "，".join(parts) + "）"

        life = (
            f"{self.format_year_era(o.birth_year)}—{self.format_year_era(o.death_year)}"
            if getattr(o, "death_year", -1) >= 0
            else f"{self.format_year_era(o.birth_year)}—在世"
        )
        meta = [f"生卒：{life}"]
        if getattr(o, "zi", ""):
            meta.append(f"字{o.zi}")
        if post_txt:
            meta.append(f"官至：{post_txt}")
        if getattr(o, "origin", ""):
            meta.append(f"籍贯：{o.origin}")
        if getattr(o, "exam_origin", ""):
            meta.append(f"出身：{o.exam_origin}")
        if getattr(o, "hao", ""):
            meta.append(f"自号{o.hao}")
        pers_txt = fl.personality_text(getattr(o, "personality", None))
        if pers_txt:
            meta.append(pers_txt)

        kao = fl.person_kao(
            o.ability,
            getattr(o, "ambition", None),
            getattr(o, "integrity", None),
            military=is_military,
            personality=getattr(o, "personality", None),
        )

        chronicle_ids = (
            {o.id} if is_military
            else getattr(o, "person_ids", {o.id})
        )
        rows = self.collect_person_chronicle(o.name, chronicle_ids, limit=0)
        if len(rows) > 8:
            step = len(rows) / 8
            picked = [rows[int(i * step)] for i in range(8)]
        else:
            picked = rows
        chron_html = "<br/>".join(
            f"{r['time']}　{self._linkify_names_html(r['event'], r.get('people'), r.get('year'))}"
            for r in picked
        ) or "——"

        comment = fl.liezhuan_comment(
            getattr(o, "merit", 0), shihao,
            getattr(o, "disgraced", False), military=is_military,
        )
        label = f"{o.name}·{post_txt[:6]}" if post_txt else o.name
        html = (
            f"<h3>{head}</h3>"
            f"<p>{'　·　'.join(meta)}　·　{fl.KAO_LABEL}：{kao}</p>"
            f"<p>{chron_html}</p>"
            f"<p><i>史臣曰：{comment}</i></p>"
        )
        return label, html

    def _liezhuan_entries(self):
        """终局列传之选：朝臣（谥/权/绰/首辅/材具政绩著者）、勋臣武将、权宦。"""
        entries = []
        cands = [
            m for m in self.ministers
            if (
                m.shihao or getattr(m, "quanchen", False)
                or getattr(m, "nickname", "")
                or any(rec.get("mid") in getattr(m, "person_ids", {m.id})
                       for rec in self.shoufu_history)
                or m.ability >= 8 or m.merit >= 6
            )
        ]
        cands.sort(key=lambda m: (-m.merit, -m.ability, m.birth_year))
        for m in cands[:24]:
            entries.append(self._compose_liezhuan(m))
        wcands = [
            w for w in self.military_officials
            if getattr(w, "jue_rank", 0) or w.shihao
        ]
        wcands.sort(key=lambda w: (getattr(w, "jue_rank", 0) or 9, -w.merit))
        for w in wcands[:12]:
            entries.append(self._compose_liezhuan(w))
        ecands = [e for e in self.eunuchs if getattr(e, "quanhuan", False)]
        for e in ecands[:6]:
            entries.append(self._compose_liezhuan(e))
        return entries

    def _populate_liezhuan(self):
        self._bio_html = []
        self.bio_list.clear()
        entries = self._liezhuan_entries()
        self._liezhuan_count = len(entries)   # 国史凡例列传卷数之据
        if not entries:
            self.bio_text.setHtml("<p>（无可传之人）</p>")
            return
        for label, html_txt in entries:
            self._bio_html.append(html_txt)
            self.bio_list.addItem(label)
        self.bio_list.setCurrentRow(0)
        self.bio_text.setHtml(self._bio_html[0])

    def _on_bio_selected(self, row):
        if 0 <= row < len(getattr(self, "_bio_html", [])):
            self.bio_text.setHtml(self._bio_html[row])

    # —— 国史凡例（终局第四签：一朝既亡，新朝修史） ——

    def _populate_shifan(self):
        """国史凡例：由一朝实况数出本纪/志/表/列传卷数，成《某书》修史之叙。

        志目因事开列（有河患者书《河渠志》、有科第书《选举志》……），
        表目随勋臣有无增减，列传即「名臣列传」诸篇之数——纯终局风味，
        不落状态。
        """
        events_txt = [e.get("event", "") for e in self.event_happened]

        def _any(*kws):
            return any(any(k in t for k in kws) for t in events_txt)

        zhi = ["食货志"]
        if _any("河决", "河患", "漕渠"):
            zhi.append("河渠志")
        if _any("日食", "彗星", "地震", "星陨", "大旱", "蝗", "地动", "灾异"):
            zhi.append("五行志")
        if self.exam_sessions:
            zhi.append("选举志")
        if _any("入犯", "犯边", "大捷", "出塞", "会剿", "破关", "破京"):
            zhi.append("兵志")
        if any(getattr(p, "title_rank", 0) for p in self.people):
            zhi.append("宗藩志")
        biao = ["宰辅年表", "宗室世表"]
        if getattr(self, "military_jue_history", None):
            biao.append("功臣世表")
        benji = len(self.listjson)
        liezhuan = getattr(self, "_liezhuan_count", None)
        if liezhuan is None:
            liezhuan = len(self._liezhuan_entries())
        total = benji + len(zhi) + len(biao) + liezhuan

        def _row(name, note):
            return (
                f"<tr>"
                f"<td style='padding:2px 14px 2px 0; color:#8b8071; "
                f"white-space:nowrap;'>《{name}》</td>"
                f"<td style='padding:2px 0;'>{note}</td>"
                f"</tr>"
            )

        zhi_rows = "".join(_row(z, fl.SHIFAN_ZHI_NOTES[z]) for z in zhi)
        biao_rows = "".join(_row(b, fl.SHIFAN_BIAO_NOTES[b]) for b in biao)
        html = (
            f"<h3>《{self.dynasty}书》凡例</h3>"
            f"<p>{fl.guoshi_fanli_text(self.dynasty, benji, zhi, biao, liezhuan, total)}</p>"
            f"<p><b>志目</b></p>"
            f"<table width='100%'>{zhi_rows}</table>"
            f"<p><b>表目</b></p>"
            f"<table width='100%'>{biao_rows}</table>"
            f"<p><i>——列传即本局「名臣列传」诸篇；志表之数，皆据一朝实况计出。</i></p>"
        )
        self.shifa_text.setHtml(html)

    def make_stat_block(self, caption, value_label):
        """数据条单元：小字注释在上，墨字数值在下。"""
        block = QVBoxLayout()
        block.setSpacing(2)
        cap = QLabel(caption)
        cap.setObjectName("stat_caption")
        cap.setAlignment(Qt.AlignCenter)
        value_label.setObjectName("stat_value")
        value_label.setAlignment(Qt.AlignCenter)
        block.addWidget(cap)
        block.addWidget(value_label)
        return block

    def make_stat_vline(self):
        line = QFrame()
        line.setObjectName("stat_vline")
        line.setFrameShape(QFrame.NoFrame)
        line.setFixedSize(1, 30)
        return line

    def make_section(self, title, hint=None):
        """节标题行：朱钉一粒，右侧可附淡字提示。"""
        row = QHBoxLayout()
        row.setSpacing(10)
        section = QLabel(title)
        section.setObjectName("section_label")
        row.addWidget(section)
        if hint:
            h = QLabel(hint)
            h.setObjectName("hint_label")
            row.addWidget(h, 0, Qt.AlignBottom)
        row.addStretch(1)
        return row

    def setup_main_game_screen(self):
        layout = QVBoxLayout(self.main_game_screen)
        layout.setContentsMargins(14, 10, 14, 12)
        layout.setSpacing(8)

        # 朝代年号匾额：全局页头，墨漆描金
        self.reign_banner = QLabel("　")
        self.reign_banner.setObjectName("reign_banner")
        layout.addWidget(self.reign_banner)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)

        # Tab 1: 天下（主界面）
        self.tab1 = QWidget()
        tab1_layout = QVBoxLayout(self.tab1)
        tab1_layout.setContentsMargins(18, 14, 18, 12)
        tab1_layout.setSpacing(10)

        # 要政数据条
        stat_strip = QFrame()
        stat_strip.setObjectName("stat_strip")
        strip_layout = QHBoxLayout(stat_strip)
        strip_layout.setContentsMargins(18, 12, 18, 12)
        strip_layout.setSpacing(18)

        self.dynasty_label = QLabel()
        self.emperor_label = QLabel()
        self.year_number_label = QLabel()
        self.jinian_label = QLabel()
        self.dynasty_st_label = QLabel()
        self.emperor_hp_label = QLabel()
        for i, (caption, label) in enumerate((
            ("国号", self.dynasty_label),
            ("今上", self.emperor_label),
            ("年号", self.year_number_label),
            ("纪年", self.jinian_label),
            ("国势", self.dynasty_st_label),
            ("天寿", self.emperor_hp_label),
        )):
            if i:
                strip_layout.addWidget(self.make_stat_vline())
            # 国势取值是长短语，给双倍弹性防挤压
            strip_layout.addLayout(self.make_stat_block(caption, label), 2 if caption == "国势" else 1)
        tab1_layout.addWidget(stat_strip)

        # 天下纪事
        event_heading = self.make_section("天下纪事", "最新五十条")
        self.history_search_btn = QPushButton("史馆检索")
        self.history_search_btn.setObjectName("ghost_small_btn")
        self.history_search_btn.setToolTip("检索当前一局的完整天下与朋党纪事")
        event_heading.addWidget(self.history_search_btn)
        tab1_layout.addLayout(event_heading)
        self.event_table = QTableWidget()
        self.event_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.event_table.setColumnCount(3)
        self.event_table.setHorizontalHeaderLabels(["时间", "皇帝", "事件"])
        self.event_table.verticalHeader().setVisible(False)
        self.event_table.verticalHeader().setDefaultSectionSize(30)
        self.event_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.event_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Interactive)
        self.event_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Interactive)
        self.event_table.setColumnWidth(0, 110)
        self.event_table.setColumnWidth(1, 150)
        tab1_layout.addWidget(self.event_table, 1)

        # 施政取舍：勤政 ↔ 声色
        sliders_layout = QHBoxLayout()
        sliders_layout.setSpacing(26)
        self.hardworking_slider = QSlider(Qt.Horizontal)
        self.hardworking_slider.setRange(0, 100)
        self.hardworking_slider.setValue(50)
        self.amuse_slider = QSlider(Qt.Horizontal)
        self.amuse_slider.setRange(0, 100)
        self.amuse_slider.setValue(50)
        for caption, slider in (("勤政爱民", self.hardworking_slider), ("声色犬马", self.amuse_slider)):
            group = QVBoxLayout()
            group.setSpacing(4)
            cap = QLabel(caption)
            cap.setObjectName("stat_caption")
            group.addWidget(cap)
            group.addWidget(slider)
            sliders_layout.addLayout(group, 1)
        tab1_layout.addLayout(sliders_layout)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        self.auto_run_btn = QPushButton("自动运行")
        self.auto_run_btn.setObjectName("primary_btn")
        btn_layout.addWidget(self.auto_run_btn)
        self.rebel_decision_btn = QPushButton("处理义军剿抚")
        self.rebel_decision_btn.setObjectName("primary_btn")
        self.rebel_decision_btn.hide()
        self.rebel_decision_btn.setEnabled(False)
        self.rebel_decision_btn.clicked.connect(self.show_rebel_decision_dialog)
        btn_layout.addWidget(self.rebel_decision_btn)
        self.rebel_decision_hint = QLabel("待决：义军剿抚 · 本年未结，自动运行已暂停")
        self.rebel_decision_hint.setObjectName("hint_label")
        self.rebel_decision_hint.setWordWrap(True)
        self.rebel_decision_hint.hide()
        tab1_layout.addWidget(self.rebel_decision_hint)
        # 倍速：1×/2×/4×/8×（缩短自动运行步进间隔）
        speed_cap = QLabel("倍速")
        speed_cap.setObjectName("stat_caption")
        btn_layout.addWidget(speed_cap)
        self.speed_combo = QComboBox()
        self.speed_combo.setEditable(False)
        self.speed_combo.addItems(["1×", "2×", "4×", "8×"])
        btn_layout.addWidget(self.speed_combo)
        self.save_game_btn = QPushButton("存档")
        btn_layout.addWidget(self.save_game_btn)
        self.load_game_btn = QPushButton("读档")
        btn_layout.addWidget(self.load_game_btn)
        # 翻阅国史模式下替换「自动运行」，平时隐藏
        self.restart_btn = QPushButton("重新开始")
        self.restart_btn.hide()
        btn_layout.addWidget(self.restart_btn)
        btn_layout.addStretch(1)
        tab1_layout.addLayout(btn_layout)

        # Connect Signals for Tab 1
        self.hardworking_slider.valueChanged.connect(self.bchange)
        self.amuse_slider.valueChanged.connect(self.achange)
        self.auto_run_btn.clicked.connect(self.toggle_auto_run)
        self.speed_combo.currentIndexChanged.connect(self.set_auto_speed)
        self.save_game_btn.clicked.connect(self.save_game_dialog)
        self.load_game_btn.clicked.connect(self.load_game_dialog)
        self.restart_btn.clicked.connect(self.dio2)
        self.history_search_btn.clicked.connect(self.show_history_search_dialog)
        self.tab1.setLayout(tab1_layout)

        # Tab 2: 今上（皇帝信息）
        self.tab2 = QWidget()
        tab2_layout = QVBoxLayout(self.tab2)
        tab2_layout.setContentsMargins(18, 14, 18, 14)
        tab2_layout.setSpacing(10)

        hero_card = QFrame()
        hero_card.setObjectName("stat_strip")
        hero_layout = QHBoxLayout(hero_card)
        hero_layout.setContentsMargins(26, 20, 26, 20)
        hero_layout.setSpacing(24)

        name_block = QVBoxLayout()
        name_block.setSpacing(4)
        name_cap = QLabel("今 上")
        name_cap.setObjectName("hero_caption")
        self.emp_name_label = QLabel()
        self.emp_name_label.setObjectName("hero_value")
        name_block.addWidget(name_cap)
        name_block.addWidget(self.emp_name_label)
        name_block.addStretch(1)
        hero_layout.addLayout(name_block, 2)
        hero_layout.addWidget(self.make_stat_vline())

        info_grid = QGridLayout()
        info_grid.setHorizontalSpacing(22)
        info_grid.setVerticalSpacing(10)
        self.emp_zunhao_label = QLabel()
        self.emp_zunhao_label.setObjectName("stat_value")
        self.emp_zunhao_label.setWordWrap(True)
        self.emp_zunhao_label.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        self.emp_age_label = QLabel()
        self.emp_hp_label = QLabel()
        self.emp_ab_label = QLabel()
        zunhao_cap = QLabel("尊号")
        zunhao_cap.setObjectName("stat_caption")
        info_grid.addWidget(zunhao_cap, 0, 0)
        info_grid.addWidget(self.emp_zunhao_label, 0, 1, 1, 3)
        for col, (caption, label) in enumerate((
            ("年龄", self.emp_age_label),
            ("天寿", self.emp_hp_label),
            ("治国手腕", self.emp_ab_label),
        )):
            cap = QLabel(caption)
            cap.setObjectName("stat_caption")
            label.setObjectName("stat_value")
            info_grid.addWidget(cap, 1, col * 2)
            info_grid.addWidget(label, 1, col * 2 + 1)
        # 性习（登基掷定，见 flavor.EMPEROR_TRAITS；悬浮见形似之状）
        trait_cap = QLabel("性习")
        trait_cap.setObjectName("stat_caption")
        self.emp_trait_label = QLabel()
        self.emp_trait_label.setObjectName("stat_value")
        self.emp_trait_label.setWordWrap(True)
        self.emp_trait_label.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        info_grid.addWidget(trait_cap, 2, 0)
        info_grid.addWidget(self.emp_trait_label, 2, 1, 1, 5)
        hero_layout.addLayout(info_grid, 5)
        tab2_layout.addWidget(hero_card)
        # 椒房小面板：中宫 · 妃嫔 · 太后 · 皇嗣 · 外戚（harem.harem_panel_texts 取文）
        harem_card = QFrame()
        harem_card.setObjectName("stat_strip")
        harem_layout = QHBoxLayout(harem_card)
        harem_layout.setContentsMargins(18, 12, 18, 12)
        harem_layout.setSpacing(18)
        self.harem_panel_labels = {}
        for i, caption in enumerate(("中宫", "妃嫔", "太后", "皇嗣", "外戚")):
            if i:
                harem_layout.addWidget(self.make_stat_vline())
            lbl = QLabel()
            harem_layout.addLayout(self.make_stat_block(caption, lbl), 1)
            self.harem_panel_labels[caption] = lbl
        tab2_layout.addWidget(harem_card)
        tab2_layout.addStretch(1)
        self.tab2.setLayout(tab2_layout)

        # Tab 3: 国祚（王朝信息）
        self.tab3 = QWidget()
        tab3_layout = QVBoxLayout(self.tab3)
        tab3_layout.setContentsMargins(18, 14, 18, 12)
        tab3_layout.setSpacing(10)

        dyn_strip = QFrame()
        dyn_strip.setObjectName("stat_strip")
        dyn_strip_layout = QHBoxLayout(dyn_strip)
        dyn_strip_layout.setContentsMargins(18, 12, 18, 12)
        dyn_strip_layout.setSpacing(18)
        self.dyn_name_label = QLabel()
        self.dyn_age_label = QLabel()
        self.dyn_st_label = QLabel()
        for i, (caption, label) in enumerate((
            ("国号", self.dyn_name_label),
            ("国祚", self.dyn_age_label),
            ("天下大势", self.dyn_st_label),
        )):
            if i:
                dyn_strip_layout.addWidget(self.make_stat_vline())
            dyn_strip_layout.addLayout(self.make_stat_block(caption, label), 1)
        tab3_layout.addWidget(dyn_strip)

        fortune_btn_row = QHBoxLayout()
        self.fortune_chart_btn = QPushButton("查看国运图")
        self.fortune_chart_btn.clicked.connect(self.show_fortune_chart_dialog)
        fortune_btn_row.addWidget(self.fortune_chart_btn)
        self.dimension_chart_btn = QPushButton("查看国势四维曲线")
        self.dimension_chart_btn.setToolTip("查看民力、吏治、军备、财赋的逐年历史快照")
        self.dimension_chart_btn.clicked.connect(self.show_dimension_chart_dialog)
        fortune_btn_row.addWidget(self.dimension_chart_btn)
        self.province_map_btn = QPushButton("查看舆图")
        self.province_map_btn.setToolTip("两京一十三省形势示意：流寇、灾异与边警，悬停见近年之事")
        self.province_map_btn.clicked.connect(self.show_province_map_dialog)
        fortune_btn_row.addWidget(self.province_map_btn)
        fortune_btn_row.addStretch(1)
        tab3_layout.addLayout(fortune_btn_row)

        # 国势四维 + 国库度支（dimensions.py / finance.py）
        tab3_layout.addLayout(self.make_section("国势四维 · 国库度支", "民力/吏治/军备/财赋，六十为中平"))
        dims_row = QHBoxLayout()
        dims_row.setSpacing(14)
        self.dim_bars = {}
        self.dim_value_labels = {}
        for dim_name in ("民力", "吏治", "军备", "财赋"):
            col = QVBoxLayout()
            col.setSpacing(2)
            cap = QLabel(dim_name)
            cap.setObjectName("stat_caption")
            cap.setAlignment(Qt.AlignCenter)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setTextVisible(False)
            bar.setFixedHeight(8)
            val = QLabel()
            val.setObjectName("stat_value")
            val.setAlignment(Qt.AlignCenter)
            col.addWidget(cap)
            col.addWidget(bar)
            col.addWidget(val)
            dims_row.addLayout(col, 1)
            self.dim_bars[dim_name] = bar
            self.dim_value_labels[dim_name] = val
        tab3_layout.addLayout(dims_row)
        self.treasury_label = QLabel()
        self.treasury_label.setObjectName("stat_value")
        self.treasury_label.setAlignment(Qt.AlignCenter)
        tab3_layout.addWidget(self.treasury_label)
        # 民生一行：京师米价 + 民谚（度支史笔之侧，观民瘼之镜）
        self.livelihood_label = QLabel()
        self.livelihood_label.setObjectName("stat_value")
        self.livelihood_label.setAlignment(Qt.AlignCenter)
        self.livelihood_label.setWordWrap(True)
        tab3_layout.addWidget(self.livelihood_label)

        # 危局：流寇与边患（rebellion.py / foreign.py）
        tab3_layout.addLayout(self.make_section("危局 · 流寇边患", "民变与边衅之消长"))
        self.crisis_label = QLabel()
        self.crisis_label.setObjectName("stat_value")
        self.crisis_label.setWordWrap(True)
        tab3_layout.addWidget(self.crisis_label)
        self.rebel_table = QTableWidget()
        self.rebel_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.rebel_table.setColumnCount(4)
        self.rebel_table.setHorizontalHeaderLabels(["渠帅", "旗号", "蜂起之地", "兵势 / 状态"])
        self.rebel_table.verticalHeader().setVisible(False)
        self.rebel_table.verticalHeader().setDefaultSectionSize(28)
        self.rebel_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.rebel_table.setFixedHeight(96)
        tab3_layout.addWidget(self.rebel_table)

        tab3_layout.addLayout(self.make_section("历代帝王", "点击行可翻阅本帝实录"))
        self.emperor_list_table = QTableWidget()
        self.emperor_list_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.emperor_list_table.setColumnCount(10)
        self.emperor_list_table.setHorizontalHeaderLabels(
            ["序号", "庙号", "谥号", "姓名", "年龄", "年号", "纪年", "治国手腕", "史书评价", "陵寝"]
        )
        self.emperor_list_table.verticalHeader().setVisible(False)
        self.emperor_list_table.verticalHeader().setDefaultSectionSize(30)
        self.emperor_list_table.cellClicked.connect(self.on_emperor_table_clicked)
        tab3_layout.addWidget(self.emperor_list_table, 1)

        self.tab3.setLayout(tab3_layout)

        # Tab 4: 宗亲（皇室宗亲）
        self.tab4 = QWidget()
        tab4_layout = QVBoxLayout(self.tab4)
        tab4_layout.setContentsMargins(18, 14, 18, 12)
        tab4_layout.setSpacing(8)

        tab4_layout.addLayout(self.make_section("皇室宗亲世系", "单击人名查看详情"))
        self.family_tree_widget = QTreeWidget()
        self.family_tree_widget.setColumnCount(5)
        self.family_tree_widget.setHeaderLabels(["宗亲", "国别", "状态", "谥号 / 庙号", "代数"])
        self.family_tree_widget.setColumnWidth(0, 200)
        self.family_tree_widget.setColumnWidth(1, 80)
        self.family_tree_widget.setColumnWidth(2, 90)
        self.family_tree_widget.setColumnWidth(3, 180)
        self.family_tree_widget.setColumnWidth(4, 50)
        self.family_tree_widget.setAlternatingRowColors(True)
        tab4_layout.addWidget(self.family_tree_widget, 3)

        tab4_layout.addLayout(self.make_section("宗亲录", "单击姓名查看详情与家族树"))
        self.family_table = QTableWidget()
        self.family_table.setColumnCount(9)
        self.family_table.setHorizontalHeaderLabels(["ID", "姓名", "年龄", "称号", "国别", "状态", "谥号", "代数", "绝嗣"])
        self.family_table.verticalHeader().setVisible(False)
        self.family_table.verticalHeader().setDefaultSectionSize(28)
        self.family_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.family_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        tab4_layout.addWidget(self.family_table, 2)
        self.tab4.setLayout(tab4_layout)

        self.family_table.cellClicked.connect(self.on_family_table_clicked)
        self.family_table.cellDoubleClicked.connect(self.show_family_tree_dialog)
        self.family_tree_widget.itemClicked.connect(self.on_family_tree_item_clicked)

        # Tab 5: 宗藩（左侧精简列表 + 右侧世系主区）
        self.tab5 = QWidget()
        tab5_layout = QVBoxLayout(self.tab5)
        tab5_layout.setContentsMargins(12, 10, 12, 10)
        tab5_layout.setSpacing(6)

        fief_header = QHBoxLayout()
        fief_header.setContentsMargins(0, 0, 0, 0)
        fief_header.setSpacing(10)
        fief_title = QLabel("宗藩")
        fief_title.setObjectName("fief_title")
        self.fief_count_label = QLabel("")
        self.fief_count_label.setObjectName("fief_count_label")
        fief_header.addWidget(fief_title, 1)
        fief_header.addWidget(self.fief_count_label, 0, Qt.AlignBottom)
        tab5_layout.addLayout(fief_header)

        fief_splitter = QSplitter(Qt.Horizontal)
        fief_splitter.setObjectName("fief_splitter")
        fief_splitter.setChildrenCollapsible(False)
        fief_splitter.setHandleWidth(4)

        left_fief = QWidget()
        left_fief.setObjectName("fief_list_panel")
        left_fief.setMaximumWidth(300)
        left_fief.setMinimumWidth(200)
        left_layout = QVBoxLayout()
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(4)
        left_hint = QLabel("封国一览")
        left_hint.setObjectName("fief_panel_caption")
        left_layout.addWidget(left_hint)
        self.fief_table = QTableWidget()
        self.fief_table.setObjectName("fief_table")
        self.fief_table.setColumnCount(4)
        self.fief_table.setHorizontalHeaderLabels(["封国", "爵", "国主", "态"])
        self.fief_table.verticalHeader().setVisible(False)
        self.fief_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.fief_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.fief_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.fief_table.setShowGrid(False)
        self.fief_table.setAlternatingRowColors(True)
        self.fief_table.setWordWrap(False)
        self.fief_table.horizontalHeader().setStretchLastSection(False)
        self.fief_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.fief_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.fief_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.fief_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.fief_table.verticalHeader().setDefaultSectionSize(26)
        left_layout.addWidget(self.fief_table)
        left_fief.setLayout(left_layout)

        right_fief = QWidget()
        right_fief.setObjectName("fief_lineage_panel")
        right_layout = QVBoxLayout()
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(4)

        self.fief_detail_label = QLabel("点选左侧封国，查看该支世系")
        self.fief_detail_label.setObjectName("fief_detail_banner")
        self.fief_detail_label.setWordWrap(True)
        right_layout.addWidget(self.fief_detail_label)

        lineage_hint = QLabel("◆ 现任国主　　· 本封成员　　双击人名查看详情")
        lineage_hint.setObjectName("fief_lineage_hint")
        right_layout.addWidget(lineage_hint)

        self.fief_lineage_tree = QTreeWidget()
        self.fief_lineage_tree.setObjectName("fief_lineage_tree")
        self.fief_lineage_tree.setColumnCount(4)
        self.fief_lineage_tree.setHeaderLabels(["姓名 / 称号", "状态", "谥号", "代数"])
        self.fief_lineage_tree.setColumnWidth(0, 240)
        self.fief_lineage_tree.setColumnWidth(1, 88)
        self.fief_lineage_tree.setColumnWidth(2, 130)
        self.fief_lineage_tree.setColumnWidth(3, 48)
        self.fief_lineage_tree.setAlternatingRowColors(True)
        self.fief_lineage_tree.setUniformRowHeights(True)
        self.fief_lineage_tree.itemDoubleClicked.connect(self.on_lineage_tree_person_clicked)
        right_layout.addWidget(self.fief_lineage_tree, 1)
        right_fief.setLayout(right_layout)

        fief_splitter.addWidget(left_fief)
        fief_splitter.addWidget(right_fief)
        fief_splitter.setStretchFactor(0, 0)
        fief_splitter.setStretchFactor(1, 1)
        fief_splitter.setSizes([240, 720])
        tab5_layout.addWidget(fief_splitter, 1)
        self.tab5.setLayout(tab5_layout)
        self._selected_fief_name = None
        self.fief_table.cellClicked.connect(self.on_fief_table_clicked)

        # Tab 6: 朝堂（内阁六部九卿花名册 + 历任首辅）
        self.tab6 = QWidget()
        tab6_layout = QVBoxLayout(self.tab6)
        tab6_layout.setContentsMargins(18, 14, 18, 12)
        tab6_layout.setSpacing(8)

        tab6_layout.addLayout(self.make_section("内阁、六部与九卿", "点姓名看详情，点职位看历任"))
        self.court_summary_label = QLabel("　")
        self.court_summary_label.setObjectName("hint_label")
        self.court_summary_label.setWordWrap(True)
        tab6_layout.addWidget(self.court_summary_label)
        self.court_table = QTableWidget()
        self.court_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.court_table.setColumnCount(7)
        self.court_table.setHorizontalHeaderLabels(["职位", "姓名", "年龄", "能力", "本任年数", "仕途年数", "考绩"])
        self.court_table.verticalHeader().setVisible(False)
        self.court_table.verticalHeader().setDefaultSectionSize(30)
        self.court_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.court_table.setToolTip("点击姓名查看官员详情；点击职位等列查看该职历任名录")
        self.court_table.cellClicked.connect(self.on_court_table_clicked)
        tab6_layout.addWidget(self.court_table, 3)

        tab6_layout.addLayout(self.make_section("历任首辅", "点姓名看详情"))
        self.shoufu_table = QTableWidget()
        self.shoufu_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.shoufu_table.setColumnCount(4)
        self.shoufu_table.setHorizontalHeaderLabels(["姓名", "能力", "任期", "去向"])
        self.shoufu_table.verticalHeader().setVisible(False)
        self.shoufu_table.verticalHeader().setDefaultSectionSize(28)
        self.shoufu_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.shoufu_table.setToolTip("点击姓名查看官员详情")
        self.shoufu_table.cellClicked.connect(self.on_shoufu_table_clicked)
        tab6_layout.addWidget(self.shoufu_table, 2)

        tab6_layout.addLayout(self.make_section("司礼监（内廷）", "掌批红；点姓名看详情，点职位看历任"))
        self.eunuch_table = QTableWidget()
        self.eunuch_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.eunuch_table.setColumnCount(7)
        self.eunuch_table.setHorizontalHeaderLabels(["职位", "姓名", "年龄", "干才", "本任年数", "入宫年数", "贤否"])
        self.eunuch_table.verticalHeader().setVisible(False)
        self.eunuch_table.verticalHeader().setDefaultSectionSize(28)
        self.eunuch_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.eunuch_table.setToolTip("点击姓名查看内臣详情；点击职位等列查看该席历任名录")
        self.eunuch_table.cellClicked.connect(self.on_eunuch_table_clicked)
        tab6_layout.addWidget(self.eunuch_table, 1)
        self.tab6.setLayout(tab6_layout)

        # Tab 6.5: 朋党（党争：各党概览 + 党争纪事）
        self.tab_party = QWidget()
        tab_party_layout = QVBoxLayout(self.tab_party)
        tab_party_layout.setContentsMargins(18, 14, 18, 12)
        tab_party_layout.setSpacing(8)

        tab_party_layout.addLayout(
            self.make_section("朋党之争", "点党名看成员名录；党同伐异，朝政之所系")
        )
        self.party_summary_label = QLabel("　")
        self.party_summary_label.setObjectName("hint_label")
        tab_party_layout.addWidget(self.party_summary_label)
        self.party_table = QTableWidget()
        self.party_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.party_table.setColumnCount(7)
        self.party_table.setHorizontalHeaderLabels(
            ["党名", "党风", "党魁", "人数", "势力", "立党", "状态"]
        )
        self.party_table.verticalHeader().setVisible(False)
        self.party_table.verticalHeader().setDefaultSectionSize(30)
        self.party_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.party_table.setToolTip("点击党名查看该党成员名录与党争始末")
        self.party_table.cellClicked.connect(self.on_party_table_clicked)
        tab_party_layout.addWidget(self.party_table, 3)

        tab_party_layout.addLayout(self.make_section("党争纪事", "立党、招纳、倾轧、党狱与清算"))
        self.party_event_table = QTableWidget()
        self.party_event_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.party_event_table.setColumnCount(3)
        self.party_event_table.setHorizontalHeaderLabels(["纪年", "党", "纪事"])
        self.party_event_table.verticalHeader().setVisible(False)
        self.party_event_table.verticalHeader().setDefaultSectionSize(28)
        self.party_event_table.setColumnWidth(0, 130)
        self.party_event_table.setColumnWidth(1, 90)
        self.party_event_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.party_event_table.setToolTip("纪事中人名可点击查看详情，点击党名查看该党")
        self.party_event_table.cellClicked.connect(self.on_party_event_clicked)
        tab_party_layout.addWidget(self.party_event_table, 2)
        self.tab_party.setLayout(tab_party_layout)

        # Tab 7: 地方（两京一十三省：总督/巡抚/藩臬/府尹/知府）
        self.tab7 = QWidget()
        tab7_layout = QVBoxLayout(self.tab7)
        tab7_layout.setContentsMargins(18, 14, 18, 12)
        tab7_layout.setSpacing(8)

        tab7_layout.addLayout(
            self.make_section("地方治理（两京一十三省 · 总督 · 巡抚 · 藩臬 · 知府）", "点姓名看详情，点职位看该席历任")
        )
        self.local_summary_label = QLabel("　")
        self.local_summary_label.setObjectName("hint_label")
        self.local_summary_label.setWordWrap(True)
        tab7_layout.addWidget(self.local_summary_label)
        self.local_table = QTableWidget()
        self.local_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.local_table.setColumnCount(8)
        self.local_table.setHorizontalHeaderLabels(["政区", "职位", "姓名", "年龄", "能力", "本任年数", "仕途年数", "考绩"])
        self.local_table.verticalHeader().setVisible(False)
        self.local_table.verticalHeader().setDefaultSectionSize(30)
        self.local_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.local_table.setToolTip("点击姓名查看官员详情；点击职位等列查看该席历任名录")
        self.local_table.cellClicked.connect(self.on_local_table_clicked)
        tab7_layout.addWidget(self.local_table, 1)
        self.tab7.setLayout(tab7_layout)

        # Tab 8: 武备（五军都督府 / 九边总兵 / 锦衣卫）
        self.tab8 = QWidget()
        tab8_layout = QVBoxLayout(self.tab8)
        tab8_layout.setContentsMargins(18, 14, 18, 12)
        tab8_layout.setSpacing(8)

        # 勋臣世爵：当世公侯伯（功臣封爵见 mixins/nobility.py）
        jue_section = self.make_section(
            "勋臣世爵", "点姓名看详情；历代承袭见「历代勋臣录」"
        )
        jue_hist_btn = QPushButton("历代勋臣录")
        jue_hist_btn.setCursor(Qt.PointingHandCursor)
        jue_hist_btn.setToolTip("历代封爵授袭之全账，按爵位分世系")
        jue_hist_btn.clicked.connect(self.show_jue_history_dialog)
        jue_section.addWidget(jue_hist_btn)
        tab8_layout.addLayout(jue_section)
        self.jue_table = QTableWidget()
        self.jue_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.jue_table.setColumnCount(6)
        self.jue_table.setHorizontalHeaderLabels(
            ["爵位", "姓名", "官职", "授爵", "状态", "世袭"]
        )
        self.jue_table.verticalHeader().setVisible(False)
        self.jue_table.verticalHeader().setDefaultSectionSize(28)
        self.jue_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.jue_table.setMaximumHeight(190)
        self.jue_table.setToolTip("当世功臣封爵（开国世袭罔替，新封例为流爵）")
        self.jue_table.cellClicked.connect(self.on_jue_table_clicked)
        tab8_layout.addWidget(self.jue_table)

        tab8_layout.addLayout(
            self.make_section("五军都督府、九边总兵与锦衣卫", "点姓名看详情，点职位看该席历任")
        )
        self.military_summary_label = QLabel("　")
        self.military_summary_label.setObjectName("hint_label")
        self.military_summary_label.setWordWrap(True)
        tab8_layout.addWidget(self.military_summary_label)
        self.military_table = QTableWidget()
        self.military_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.military_table.setColumnCount(8)
        self.military_table.setHorizontalHeaderLabels(
            ["职位", "姓名", "爵位", "年龄", "武略", "本任年数", "行伍年数", "军功"]
        )
        self.military_table.verticalHeader().setVisible(False)
        self.military_table.verticalHeader().setDefaultSectionSize(30)
        self.military_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.military_table.setToolTip("点击姓名查看武臣详情；点击职位等列查看该席历任名录")
        self.military_table.cellClicked.connect(self.on_military_table_clicked)
        tab8_layout.addWidget(self.military_table, 1)
        self.tab8.setLayout(tab8_layout)

        # Tab 9: 科举（历科会试 + 候铨进士）
        self.tab9 = QWidget()
        tab9_layout = QVBoxLayout(self.tab9)
        tab9_layout.setContentsMargins(18, 14, 18, 12)
        tab9_layout.setSpacing(8)

        exam_strip = QFrame()
        exam_strip.setObjectName("stat_strip")
        exam_strip_layout = QHBoxLayout(exam_strip)
        exam_strip_layout.setContentsMargins(18, 12, 18, 12)
        exam_strip_layout.setSpacing(18)
        self.exam_latest_label = QLabel()
        self.exam_chief_label = QLabel()
        self.exam_zy_label = QLabel()
        self.exam_total_label = QLabel()
        for i, (caption, label) in enumerate((
            ("最近开科", self.exam_latest_label),
            ("主考", self.exam_chief_label),
            ("状元", self.exam_zy_label),
            ("取士之数", self.exam_total_label),
        )):
            if i:
                exam_strip_layout.addWidget(self.make_stat_vline())
            exam_strip_layout.addLayout(self.make_stat_block(caption, label), 1)
        tab9_layout.addWidget(exam_strip)

        tab9_layout.addLayout(
            self.make_section("历科会试", "点击科份翻阅登科录；三年一科，间有恩科")
        )
        self.exam_table = QTableWidget()
        self.exam_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.exam_table.setColumnCount(8)
        self.exam_table.setHorizontalHeaderLabels(
            ["科份", "纪年", "主考", "状元", "榜眼", "探花", "取士", "备注"]
        )
        self.exam_table.verticalHeader().setVisible(False)
        self.exam_table.verticalHeader().setDefaultSectionSize(30)
        self.exam_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.exam_table.setToolTip("点击科份查看该科登科录")
        self.exam_table.cellClicked.connect(self.on_exam_table_clicked)
        tab9_layout.addWidget(self.exam_table, 3)

        tab9_layout.addLayout(
            self.make_section("在仕进士", "及第授职之新科进士（翰苑/郎署/州县），候朝堂郡府之擢；点姓名看详情")
        )
        self.scholar_table = QTableWidget()
        self.scholar_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.scholar_table.setColumnCount(7)
        self.scholar_table.setHorizontalHeaderLabels(
            ["姓名", "年龄", "名次", "等第", "籍贯", "才学", "身份"]
        )
        self.scholar_table.verticalHeader().setVisible(False)
        self.scholar_table.verticalHeader().setDefaultSectionSize(28)
        self.scholar_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.scholar_table.setToolTip("点击姓名查看进士详情")
        self.scholar_table.cellClicked.connect(self.on_scholar_table_clicked)
        tab9_layout.addWidget(self.scholar_table, 2)
        self.tab9.setLayout(tab9_layout)

        # Add tabs
        self.tabs.addTab(self.tab1, "天下")
        self.tabs.addTab(self.tab2, "今上")
        self.tabs.addTab(self.tab3, "国祚")
        self.tabs.addTab(self.tab4, "宗亲")
        self.tabs.addTab(self.tab5, "宗藩")
        self.tabs.addTab(self.tab6, "朝堂")
        self.tabs.addTab(self.tab_party, "朋党")
        self.tabs.addTab(self.tab7, "地方")
        self.tabs.addTab(self.tab8, "武备")
        self.tabs.addTab(self.tab9, "科举")
        self.tabs.currentChanged.connect(self.on_main_tab_changed)

    def update_harem_ui(self):
        """椒房小面板（今上 Tab）：中宫 / 妃嫔 / 太后 / 皇嗣 / 外戚五格。"""
        empress, consorts, dowager, heirs, waiqi = self.harem_panel_texts()
        self.harem_panel_labels["中宫"].setText(empress)
        self.harem_panel_labels["妃嫔"].setText(consorts)
        self.harem_panel_labels["太后"].setText(dowager)
        self.harem_panel_labels["皇嗣"].setText(heirs)
        self.harem_panel_labels["外戚"].setText(waiqi)

    def show_fortune_chart_dialog(self):
        """弹出王朝国运折线图（标注在位皇帝与年号；灾异嘉祥以点识之）。"""
        history = getattr(self, "dynasty_hp_history", None) or []
        dialog = FortuneChartDialog(
            history, self.dynasty, markers=self._fortune_chart_markers())
        dialog.exec()

    def show_dimension_chart_dialog(self):
        """弹出国势四维历史曲线；仅读取年度快照，不触碰游戏状态。"""
        history = getattr(self, "dynasty_hp_history", None) or []
        dialog = DimensionChartDialog(history, self.dynasty, parent=self)
        try:
            dialog.exec()
        finally:
            # 只保留本次展示副本，反复开图不在主窗口下累积整段历史。
            dialog.deleteLater()

    def show_province_map_dialog(self):
        """以当前只读快照打开舆图；不推进年份或触碰模拟随机数。"""
        from dynasty.map_chart import ProvinceMapDialog
        from dynasty.mixins.local_gov import (
            LOCAL_POST_PINJI, REGION_FU, REGIONS, local_post_display,
            region_seats,
        )

        officials_by_id = {
            getattr(official, "id", None): official
            for official in (getattr(self, "local_officials", None) or [])
            if getattr(official, "id", None) is not None
        }
        local_posts = getattr(self, "local_posts", None) or {}
        administration = {}
        for region in REGIONS:
            seats = []
            for post, seat in region_seats(region):
                title = local_post_display(region, post, seat)
                pinji = LOCAL_POST_PINJI.get(post, "品级未载")
                oid = local_posts.get((region, post, seat))
                if oid is None:
                    seats.append({"title": title, "rank": pinji, "vacant": True})
                    continue
                try:
                    official = officials_by_id.get(oid)
                except TypeError:
                    official = None
                if official is None:
                    seats.append({
                        "title": title, "rank": pinji, "unknown": True,
                    })
                else:
                    seats.append({
                        "title": title, "rank": pinji,
                        "name": str(getattr(official, "name", "") or "姓名不详"),
                    })
            administration[region] = {
                "prefectures": list(REGION_FU.get(region, ())),
                "officials": seats,
            }

        events_snapshot = [
            dict(event) for event in (getattr(self, "event_happened", None) or [])
            if isinstance(event, dict)
        ]
        rebels_snapshot = [
            {
                "region": str(getattr(rebel, "region", "") or ""),
                "status": str(getattr(rebel, "status", "") or ""),
                "leader_name": str(getattr(rebel, "leader_name", "") or ""),
            }
            for rebel in (getattr(self, "rebels", None) or [])
        ]
        dialog = ProvinceMapDialog(
            events=events_snapshot,
            rebels=rebels_snapshot,
            wokou_active=bool(getattr(self, "wokou_active", False)),
            steppe_khan=getattr(self, "steppe_khan", ""),
            steppe_strength=float(getattr(self, "steppe_strength", 0.0)),
            year=int(getattr(self, "year", 0)),
            minli=self.get_dim("民力"),
            administration=administration,
        )
        timer_was_active = self.timer.isActive()
        timer_interval = self.timer.interval()
        if timer_was_active:
            self.timer.stop()
        try:
            dialog.exec()
        finally:
            if timer_was_active:
                self.timer.start(timer_interval)

    def _fortune_chart_markers(self):
        """国运图逐年标记：灾异（朱）/嘉祥（金）之年 → 事件分类集。

        纪事之年优先取落账 year（新档），缺则按纪时串查国运账，末以岁次干支兜底。
        """
        time_map, ganzhi_map = self._chronicle_year_lookup()
        idx_of_year = {}
        for i, rec in enumerate(getattr(self, "dynasty_hp_history", None) or []):
            y = rec.get("year")
            if y is not None and y not in idx_of_year:
                idx_of_year[y] = i
        markers = {}
        for ev in self.event_happened[1:]:
            cat = fl.event_category(ev.get("event", ""))
            if cat not in ("灾", "贺"):
                continue
            time_str = ev.get("time", "")
            y = ev.get("year")
            if y is None:
                y = time_map.get(time_str)
            if y is None:
                gz = time_str.rsplit("·", 1)[1] if "·" in time_str else ""
                ys = ganzhi_map.get(gz) or []
                y = ys[0] if len(ys) == 1 else None
            i = idx_of_year.get(y) if y is not None else None
            if i is None:
                continue
            markers.setdefault(i, set()).add(cat)
        return markers

    def on_main_tab_changed(self, index):
        """切到宗亲/宗藩/朝堂/朋党/地方/武备/科举时立即刷新，避免节流看到过期数据。"""
        if index in (3, 4, 5, 6, 7, 8, 9) and self.ongame and self.people:
            self.update_ui()

    def save_game_dialog(self):
        """存档：默认存于 ./saves/，文件名带朝代与纪年。"""
        if not self.people:
            return
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        default_name = f"{self.dynasty}_{self.yearNumber}{self.jinian}年_第{self.emperor_id}帝.json"
        path, _ = QFileDialog.getSaveFileName(
            self, "存档", os.path.join(self.default_save_dir(), default_name),
            "王朝存档 (*.json)",
        )
        if not path:
            return
        try:
            self.save_game_to_path(path)
            QMessageBox.information(self, "存档", f"已存档：\n{path}")
        except OSError as exc:
            QMessageBox.warning(self, "存档失败", str(exc))

    def load_game_dialog(self):
        """读档：整局还原（含人物、官制、科举、朋党、四维、财赋诸账）。"""
        from PySide6.QtWidgets import QFileDialog, QMessageBox, QInputDialog
        choice = QMessageBox(self)
        choice.setWindowTitle("读档")
        choice.setText("选择存档来源")
        manual_btn = choice.addButton("手动存档…", QMessageBox.AcceptRole)
        auto_btn = choice.addButton("自动存档…", QMessageBox.ActionRole)
        choice.addButton("取消", QMessageBox.RejectRole)
        choice.exec()
        selected = choice.clickedButton()
        if selected is auto_btn:
            snapshots = self.list_auto_saves()
            if not snapshots:
                QMessageBox.information(self, "自动存档", "尚无自动存档。")
                return
            labels = []
            for item in snapshots:
                if item["valid"]:
                    labels.append(f"第 {item['year']} 年　·　{item['saved_at']}")
                else:
                    labels.append(f"损坏/不可读　·　{os.path.basename(item['path'])}　·　{item['error']}")
            label, accepted = QInputDialog.getItem(
                self, "恢复自动存档", "快照（最新在前；损坏档仍可选择并查看错误）:",
                labels, 0, False,
            )
            if not accepted:
                return
            path = snapshots[labels.index(label)]["path"]
        elif selected is manual_btn:
            path, _ = QFileDialog.getOpenFileName(
                self, "读档", self.default_save_dir(), "王朝存档 (*.json)",
            )
        else:
            return
        if not path:
            return
        try:
            if self.auto_run:
                self.toggle_auto_run()
            self.load_game_from_path(path)
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
            QMessageBox.warning(self, "读档失败", f"{exc}")
            return
        # 还原界面：未亡之局回主界面，已亡之局入翻阅国史模式
        self.stacked_widget.setCurrentIndex(1)
        if self.ongame:
            self.exit_history_browse_mode()
        else:
            self.enter_history_browse_mode()
        self.update_ui()
        QMessageBox.information(self, "读档", f"已读档：\n{path}")

    def auto_run_interval(self):
        """当前步进间隔（毫秒）：按宗室规模放缓，按倍速缩短（下限 60ms）。"""
        n = len(self.people)
        base = 900 if n > 150 else (700 if n > 100 else 500)
        return max(60, int(base / max(1, self.auto_speed)))

    def toggle_auto_run(self):
        if self.pending_rebel_decision and self.ongame and not self.dynasty_die:
            self._pause_for_rebel_decision()
            return
        self.auto_run = not self.auto_run
        if self.auto_run:
            self.auto_run_btn.setText("停止运行")
            self.timer.start(self.auto_run_interval())
        else:
            self.auto_run_btn.setText("自动运行")
            self.timer.stop()

    def set_auto_speed(self, index):
        """倍速切换：1×/2×/4×/8×（运行中即时生效）。"""
        self.auto_speed = (1, 2, 4, 8)[index] if 0 <= index < 4 else 1
        if self.auto_run:
            self.timer.setInterval(self.auto_run_interval())

    def auto_run_step(self):
        if self.ongame and self.auto_run:
            self.gamemin()
            if self.auto_run:
                self.timer.setInterval(self.auto_run_interval())
