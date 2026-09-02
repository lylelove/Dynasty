# -*- coding: utf-8 -*-
"""主窗口、各界面 Tab、对话框与 UI 刷新；编排年度循环。"""
import os

from PySide6.QtWidgets import (
    QMainWindow, QStackedWidget, QWidget, QVBoxLayout,
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QFormLayout, QDialog,
    QHeaderView, QTabWidget, QTableWidget, QSlider, QTableWidgetItem,
    QTreeWidget, QTreeWidgetItem, QComboBox, QSplitter, QAbstractItemView,
    QPlainTextEdit, QApplication, QFrame, QGridLayout, QProgressBar,
    QScrollArea,
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor

from dynasty.lineage_chart import LineageChartPanel
from dynasty.fortune_chart import FortuneChartDialog
from dynasty.mixins.career import (
    CareerMixin, PIN_DISPLAY, scholar_aged_out_display,
)
from dynasty.mixins.court import ALL_POSTS, CourtMixin, post_display
from dynasty.mixins.dynasty_logic import DynastyLogicMixin
from dynasty.mixins.emperor import EmperorMixin
from dynasty.mixins.eunuch import EunuchMixin
from dynasty.mixins.events import EventsMixin
from dynasty.mixins.exam import ExamMixin, scholar_rank_display, scholar_tier_display, scholar_waiting_status_display
from dynasty.mixins.family import FamilyMixin
from dynasty.mixins.history_prompt import HistoryPromptMixin
from dynasty.mixins.local_gov import LocalGovMixin
from dynasty.mixins.military import MilitaryMixin
from dynasty.mixins.naming import NamingMixin
from dynasty.mixins.party import PartyMixin
from dynasty.mixins.succession import SuccessionMixin
from dynasty.mixins.titles import TitlesMixin
from dynasty.mixins.dimensions import DimensionsMixin
from dynasty.mixins.finance import FinanceMixin
from dynasty.mixins.rebellion import RebellionMixin
from dynasty.mixins.foreign import ForeignMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin
from dynasty.styles import StylesMixin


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
    CourtMixin,
    EmperorMixin,
    DynastyLogicMixin,
    HistoryPromptMixin,
    LocalGovMixin,
    MilitaryMixin,
    EunuchMixin,
    CareerMixin,
    ExamMixin,
    PartyMixin,
    DimensionsMixin,
    FinanceMixin,
    RebellionMixin,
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

        # 古风主题样式（墨底金边 · 朱漆宫墙）
        self.apply_stylesheet()

        # Auto-run timer
        self.auto_run = False
        self.auto_speed = 1          # 倍速（1/2/4/8×：缩短步进间隔）
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.auto_run_step)

    def setup_dialogs(self):
        # End Game Dialog
        self.end_game_dialog = QDialog(self)
        self.end_game_dialog.setWindowTitle("结束")
        self.end_game_dialog.resize(600, 400)
        end_game_layout = QVBoxLayout()

        self.end_game_tabs = QTabWidget()

        # Emperor List Tab
        self.end_game_emp_tab = QWidget()
        end_game_emp_layout = QVBoxLayout()
        self.dialog_emperor_list_table = QTableWidget()
        self.dialog_emperor_list_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.dialog_emperor_list_table.setColumnCount(9)
        self.dialog_emperor_list_table.setHorizontalHeaderLabels(["序号", "庙号", "谥号", "姓名", "年龄", "年号", "纪年", "治国手腕", "史书评价"])
        self.dialog_emperor_list_table.verticalHeader().setVisible(False)
        self.dialog_emperor_list_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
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

        self.end_game_tabs.addTab(self.end_game_emp_tab, "皇帝列表")
        self.end_game_tabs.addTab(self.end_game_event_tab, "王朝纪事")
        end_game_layout.addWidget(self.end_game_tabs)

        end_btn_row = QHBoxLayout()
        self.end_game_restart_btn = QPushButton("重新开始")
        self.end_game_restart_btn.setObjectName("primary_btn")
        self.end_game_browse_btn = QPushButton("翻阅国史")
        self.end_game_export_btn = QPushButton("导出提示词")
        end_btn_row.addWidget(self.end_game_restart_btn)
        end_btn_row.addWidget(self.end_game_browse_btn)
        end_btn_row.addWidget(self.end_game_export_btn)
        end_game_layout.addLayout(end_btn_row)

        self.end_game_dialog.setLayout(end_game_layout)
        self.end_game_restart_btn.clicked.connect(self.dio2)
        # 「翻阅国史」与点 X 关闭同走 rejected：留在主界面翻阅本局史料
        self.end_game_browse_btn.clicked.connect(self.end_game_dialog.reject)
        self.end_game_export_btn.clicked.connect(self.show_history_prompt_dialog)
        self.end_game_dialog.rejected.connect(self.enter_history_browse_mode)

    def enter_history_browse_mode(self):
        """亡国后翻阅国史：主界面下方显示「重新开始」与「一键导出国史提示词」。"""
        self.auto_run_btn.hide()
        self.export_prompt_btn.show()
        self.restart_btn.show()

    def exit_history_browse_mode(self):
        self.restart_btn.hide()
        self.auto_run_btn.show()
        self.export_prompt_btn.show()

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

        hint = QLabel("国号、帝名、年号与字辈皆随机生成，可逐项另换")
        hint.setObjectName("hint_label")
        hint.setAlignment(Qt.AlignCenter)
        layout.addSpacing(12)
        layout.addWidget(hint)

        layout.addStretch(4)

        # Connect signals
        self.dynasty_btn.clicked.connect(self.dynasty_change_name)
        self.emperor_btn.clicked.connect(self.emperor_change_name)
        self.year_number_btn.clicked.connect(self.yearNumber_change_name)
        self.zibei_btn.clicked.connect(self.zibei_change_poem)
        self.start_btn.clicked.connect(self.start_game_from_ui)

    def start_game_from_ui(self):
        self.zibei_poem = self.zibei_combo.currentText().strip() or self.zibei_options[0]
        if not self.dynasty_input.text().strip():
            self.dynasty_change_name()
        if not self.emperor_input.text().strip():
            self.emperor_change_name()
        if not self.year_number_input.text().strip():
            self.yearNumber_change_name()

        self.dynasty = self.dynasty_input.text()
        self.emperor = self.emperor_input.text()
        self.yearNumber = self.year_number_input.text()
        self.gamestart()

    def achange(self, value):
        self.amuse = value
        self.hardworking = 100 - self.amuse
        self.hardworking_slider.setValue(self.hardworking)

    def bchange(self, value):
        self.hardworking = value
        self.amuse = 100 - self.hardworking
        self.amuse_slider.setValue(self.amuse)

    def gamemin(self):
        self.year += 1
        self.event_happen()
        self.gamemin_family_aging_death()
        self.gamemin_emperor()
        self.gamemin_dynasty()
        if not self.ongame:
            # 亡国当年仍结算朝廷（卒/谥/致仕终老），避免终局花名册「超寿犹在」
            if self.court_posts:
                self.gamemin_court()
            if self.local_posts:
                self.gamemin_local_gov()
            if self.military_posts:
                self.gamemin_military()
            if self.eunuch_posts:
                self.gamemin_eunuch()
            if self.scholars:
                self.gamemin_exam()
            self.update_ui()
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
        # 后妃外戚 → 财赋 → 流寇 → 外患：官制既定而后度支，度支既定
        # 而后乱萌（剿饷边费入当年岁出），最后由国势四维总扎
        self.gamemin_harem()
        self.gamemin_finance()
        self.gamemin_rebellion()
        self.gamemin_foreign()
        self.prune_unimportant_people()
        self.dynasty_function_st()
        # 四维结算殿后：当年诸事皆毕，且在 dynasty_function_st 之后补注大势
        self.gamemin_dimensions()
        self.update_ui()

    def update_ui(self):

        # 朝代年号匾额
        era = "元" if self.jinian == 1 else cn_year(self.jinian)
        reign_text = f"　{self.dynasty}　·　{self.yearNumber}{era}年　"
        self.reign_banner.setText(reign_text)

        # Update Tab 1
        self.dynasty_label.setText(self.dynasty)
        self.emperor_label.setText(self.emperor)
        self.year_number_label.setText(self.yearNumber)
        self.jinian_label.setText(era)
        self.dynasty_st_label.setText(self.dynasty_st)
        self.emperor_hp_label.setText(str(round(self.emperor_hp)))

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
        if display_events:
            self.event_table.scrollToBottom()

        # Update Tab 2
        self.emp_name_label.setText(self.emperor)
        self.emp_zunhao_label.setText(self.emperor_zunhao)
        self.emp_age_label.setText(str(self.emperor_age))
        self.emp_hp_label.setText(str(round(self.emperor_hp)))
        self.emp_ab_label.setText(str(self.emperor_ab))
        if hasattr(self, "harem_label"):
            self.harem_label.setText(self.harem_summary_text())

        # Update Tab 3
        self.dyn_name_label.setText(self.dynasty)
        self.dyn_age_label.setText(str(self.dynasty_age))
        self.dyn_st_label.setText(self.dynasty_st)
        if hasattr(self, "dim_bars"):
            self.update_dims_ui()
            self.update_crisis_ui()

        self.emperor_list_table.setRowCount(0)
        for i, emp in enumerate(self.listjson):
            self.emperor_list_table.insertRow(i)
            self.emperor_list_table.setItem(i, 0, QTableWidgetItem(str(emp["id"])))
            self.emperor_list_table.setItem(i, 1, QTableWidgetItem(emp["miaohao"]))
            self.emperor_list_table.setItem(i, 2, QTableWidgetItem(emp["shihao"]))
            self.emperor_list_table.setItem(i, 3, QTableWidgetItem(emp["name"]))
            self.emperor_list_table.setItem(i, 4, QTableWidgetItem(str(emp["age"])))
            self.emperor_list_table.setItem(i, 5, QTableWidgetItem(emp["nianhao"]))
            self.emperor_list_table.setItem(i, 6, QTableWidgetItem(str(emp["jinian"])))
            self.emperor_list_table.setItem(i, 7, QTableWidgetItem(str(emp["ab"])))
            self.emperor_list_table.setItem(i, 8, QTableWidgetItem(emp["verdict"]))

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
            self.dim_value_labels[dim_name].setText(f"{value:.0f} · {grade}")
        mine_tax = "　矿监税使在征" if getattr(self, "mine_tax_active", False) else ""
        extra_tax = "　加派方殷" if getattr(self, "_extra_tax_active", False) else ""
        self.treasury_label.setText(
            f"国库存银 {self.treasury:.0f} 万两　·　去岁净入 "
            f"{self.last_fiscal_net:+.0f} 万两{mine_tax}{extra_tax}"
        )

    def update_crisis_ui(self):
        """危局：边患一行字 + 流寇表（国祚 Tab，逐年刷新）。"""
        parts = []
        if self.steppe_khan:
            s = self.steppe_strength
            grade = "诸部渐附" if s < 45 else ("控弦数十万" if s < 75 else "势凌中原")
            parts.append(f"北虏：{self.steppe_khan}一统诸部，{grade}（兵势 {s:.0f}）")
        else:
            parts.append(f"北虏：诸部离散，互市相安（兵势 {self.steppe_strength:.0f}）")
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
            self.rebel_table.setItem(i, 3, QTableWidgetItem(f"兵势 {r.strength:.0f} · {r.status}"))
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
        self.local_table.setItem(row, 4, QTableWidgetItem(str(o.ability)))
        self.local_table.setItem(row, 5, QTableWidgetItem(str(max(0, self.year - o.post_since_year))))
        self.local_table.setItem(row, 6, QTableWidgetItem(str(max(0, self.year - o.entry_year))))
        merit_txt = str(o.merit)
        if o.merit > 0:
            merit_txt = "+" + merit_txt
        self.local_table.setItem(row, 7, QTableWidgetItem(merit_txt))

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

        dialog = QDialog(self)
        dialog.setWindowTitle(f"历任 · {seat_label}")
        dialog.resize(640, 460)
        layout = QVBoxLayout()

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
            table.setItem(i, 1, QTableWidgetItem(str(rec["ability"])))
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

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignRight)

        dialog.setLayout(layout)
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

        dialog = QDialog(self)
        dialog.setWindowTitle(f"地方官 · {o.name}")
        dialog.resize(560, 480)
        layout = QVBoxLayout()

        section = QLabel("地方官详情")
        section.setObjectName("section_label")
        layout.addWidget(section)

        form = QFormLayout()
        form.addRow("姓名:", QLabel(o.name))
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
        form.addRow("政绩:", QLabel(str(o.merit)))
        form.addRow("仕途年数:", QLabel(str(max(0, (o.death_year if o.death_year >= 0 else self.year) - o.entry_year))))
        if o.shihao:
            form.addRow("谥号:", QLabel(o.shihao))
        layout.addLayout(form)

        career_section = QLabel("仕途履历")
        career_section.setObjectName("section_label")
        layout.addWidget(career_section)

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
            table.setItem(i, 2, QTableWidgetItem(str(rec.get("ability", ""))))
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
        layout.addWidget(table, 1)

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignRight)

        dialog.setLayout(layout)
        dialog.exec()

    def update_military_ui(self):
        from dynasty.mixins.court import format_term_years
        from dynasty.mixins.military import (
            MILITARY_EXIT_LABELS, military_post_display, military_seat_keys,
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
                for c in range(2, 7):
                    self.military_table.setItem(row, c, QTableWidgetItem("—"))
            else:
                name_item = QTableWidgetItem(w.name)
                name_item.setData(Qt.UserRole, w.id)
                name_item.setToolTip("点击姓名查看详情")
                self.military_table.setItem(row, 1, name_item)
                self.military_table.setItem(row, 2, QTableWidgetItem(str(w.age)))
                self.military_table.setItem(row, 3, QTableWidgetItem(str(w.ability)))
                self.military_table.setItem(row, 4, QTableWidgetItem(str(max(0, self.year - w.post_since_year))))
                self.military_table.setItem(row, 5, QTableWidgetItem(str(max(0, self.year - w.entry_year))))
                merit_txt = str(w.merit)
                if w.merit > 0:
                    merit_txt = "+" + merit_txt
                self.military_table.setItem(row, 6, QTableWidgetItem(merit_txt))
            row += 1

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
        """弹出武臣个人详情：履历、武略、军功、去向等。"""
        from dynasty.mixins.court import format_term_years
        from dynasty.mixins.military import (
            MILITARY_EXIT_LABELS, MILITARY_POST_PINJI, military_post_display,
        )

        w = self.get_military_by_id(wid)
        if w is None:
            return

        dialog = QDialog(self)
        dialog.setWindowTitle(f"武臣 · {w.name}")
        dialog.resize(560, 500)
        layout = QVBoxLayout()

        section = QLabel("武臣详情")
        section.setObjectName("section_label")
        layout.addWidget(section)

        form = QFormLayout()
        form.addRow("姓名:", QLabel(w.name))
        form.addRow("职位:", QLabel(military_post_display(w.station, w.post)))
        form.addRow("品级:", QLabel(MILITARY_POST_PINJI.get(w.post, "—")))
        if getattr(w, "jiaxian", ""):
            form.addRow("加衔:", QLabel(w.jiaxian))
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
        merit_txt = str(w.merit)
        if w.merit > 0:
            merit_txt = "+" + merit_txt
        form.addRow("军功:", QLabel(merit_txt))
        form.addRow("行伍年数:", QLabel(str(max(0, (w.death_year if w.death_year >= 0 else self.year) - w.entry_year))))
        if getattr(w, "disgraced", False):
            form.addRow("名声:", QLabel("曾以罪去职"))
        if w.shihao:
            form.addRow("谥号:", QLabel(w.shihao))
        layout.addLayout(form)

        career_section = QLabel("军旅履历")
        career_section.setObjectName("section_label")
        layout.addWidget(career_section)

        career = self.get_military_career(wid)
        table = QTableWidget()
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setColumnCount(6)
        table.setHorizontalHeaderLabels(["职位", "武略", "就任", "任期", "去向", "军功"])
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setRowCount(0)
        for i, rec in enumerate(career):
            table.insertRow(i)
            table.setItem(
                i, 0,
                QTableWidgetItem(military_post_display(rec.get("station", ""), rec.get("post", ""))),
            )
            table.setItem(i, 1, QTableWidgetItem(str(rec.get("ability", ""))))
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
            rec_merit = rec.get("merit", 0)
            rec_merit_txt = ("+" + str(rec_merit)) if rec_merit > 0 else str(rec_merit)
            table.setItem(i, 5, QTableWidgetItem(rec_merit_txt))
        if career:
            table.scrollToBottom()
        layout.addWidget(table, 1)

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignRight)

        dialog.setLayout(layout)
        dialog.exec()

    def show_military_seat_history_dialog(self, key):
        """弹出某武职席位的历任名录（姓名、武略、任期、去向、谥号）。"""
        from dynasty.mixins.court import format_term_years
        from dynasty.mixins.military import MILITARY_EXIT_LABELS, military_post_display

        station, post, _ = key
        history = self.military_post_history.get(key) or []
        title_post = military_post_display(station, post)

        dialog = QDialog(self)
        dialog.setWindowTitle(f"历任 · {title_post}")
        dialog.resize(640, 460)
        layout = QVBoxLayout()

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
            table.setItem(i, 1, QTableWidgetItem(str(rec["ability"])))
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

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignRight)

        dialog.setLayout(layout)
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
            self.scholar_table.setItem(i, 5, QTableWidgetItem(str(s.ability)))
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

        dialog = QDialog(self)
        dialog.setWindowTitle(f"登科录 · {session['label']}")
        dialog.resize(680, 500)
        layout = QVBoxLayout()

        section = QLabel(
            f"{session['label']}（{session['time']}）· 主考 {session['chief_txt']}"
            f"　·　取士 {session['total']} 人"
            + (f"　·　{session.get('note', '')}" if session.get("note") else "")
        )
        section.setObjectName("section_label")
        section.setWordWrap(True)
        layout.addWidget(section)

        table = QTableWidget()
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setColumnCount(6)
        table.setHorizontalHeaderLabels(["名次", "姓名", "等第", "籍贯", "才学", "去向"])
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setDefaultSectionSize(28)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setRowCount(0)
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

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignRight)

        dialog.setLayout(layout)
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

        dialog = QDialog(self)
        dialog.setWindowTitle(f"进士 · {s.name}")
        dialog.resize(520, 540)
        layout = QVBoxLayout()

        section = QLabel("进士详情")
        section.setObjectName("section_label")
        layout.addWidget(section)

        form = QFormLayout()
        form.addRow("姓名:", QLabel(s.name))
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
        if junior_terms or junior_disp:
            career_section = QLabel("仕途履历")
            career_section.setObjectName("section_label")
            layout.addWidget(career_section)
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
            layout.addWidget(table, 1)
        else:
            layout.addStretch(1)

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignRight)

        dialog.setLayout(layout)
        dialog.exec()

    def update_court_ui(self):
        from dynasty.mixins.court import EXIT_LABELS, format_term_years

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
            self.court_table.setItem(i, 3, QTableWidgetItem(str(m.ability)))
            self.court_table.setItem(i, 4, QTableWidgetItem(str(max(0, self.year - m.post_since_year))))
            self.court_table.setItem(i, 5, QTableWidgetItem(str(max(0, self.year - m.entry_year))))
            merit = getattr(m, "merit", 0)
            merit_txt = ("+" + str(merit)) if merit > 0 else str(merit)
            self.court_table.setItem(i, 6, QTableWidgetItem(merit_txt))

        self.shoufu_table.setRowCount(0)
        for i, rec in enumerate(self.shoufu_history):
            self.shoufu_table.insertRow(i)
            name_item = QTableWidgetItem(rec["name"])
            name_item.setData(Qt.UserRole, rec.get("mid"))
            name_item.setToolTip("点击姓名查看详情")
            self.shoufu_table.setItem(i, 0, name_item)
            self.shoufu_table.setItem(i, 1, QTableWidgetItem(str(rec["ability"])))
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
            self.eunuch_table.setItem(i, 0, QTableWidgetItem(eunuch_post_display(post)))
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
            self.eunuch_table.setItem(i, 3, QTableWidgetItem(str(e.ability)))
            self.eunuch_table.setItem(i, 4, QTableWidgetItem(str(max(0, self.year - e.post_since_year))))
            self.eunuch_table.setItem(i, 5, QTableWidgetItem(str(max(0, self.year - e.entry_year))))
            merit_txt = str(e.merit)
            if e.merit > 0:
                merit_txt = "+" + merit_txt
            self.eunuch_table.setItem(i, 6, QTableWidgetItem(merit_txt))

    def on_eunuch_table_clicked(self, row, column):
        if column != 1:
            return
        name_item = self.eunuch_table.item(row, 1)
        if not name_item:
            return
        eid = name_item.data(Qt.UserRole)
        if eid is not None:
            self.show_eunuch_detail_dialog(int(eid))

    def show_eunuch_detail_dialog(self, eid):
        """弹出内臣个人详情：职任、干才、贤否、去向等（内臣无谥）。"""
        from dynasty.mixins.court import format_term_years
        from dynasty.mixins.eunuch import EUNUCH_EXIT_LABELS, eunuch_post_display

        e = self.get_eunuch_by_id(eid)
        if e is None:
            return

        dialog = QDialog(self)
        dialog.setWindowTitle(f"内臣 · {e.name}")
        dialog.resize(520, 420)
        layout = QVBoxLayout()

        section = QLabel("内臣详情")
        section.setObjectName("section_label")
        layout.addWidget(section)

        form = QFormLayout()
        form.addRow("姓名:", QLabel(e.name))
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
        merit_txt = str(e.merit)
        if e.merit > 0:
            merit_txt = "+" + merit_txt
        form.addRow("贤否:", QLabel(merit_txt))
        form.addRow("入宫年数:", QLabel(str(max(0, (e.death_year if e.death_year >= 0 else self.year) - e.entry_year))))
        if e.quanhuan:
            form.addRow("权柄:", QLabel("曾批红专擅"))
        if getattr(e, "disgraced", False):
            form.addRow("名声:", QLabel("曾以罪去职"))
        layout.addLayout(form)

        career_section = QLabel("内廷履历")
        career_section.setObjectName("section_label")
        layout.addWidget(career_section)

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
            table.setItem(i, 1, QTableWidgetItem(str(rec.get("ability", ""))))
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
        layout.addWidget(table, 1)

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignRight)

        dialog.setLayout(layout)
        dialog.exec()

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
            self.party_event_table.setItem(i, 1, QTableWidgetItem(ev.get("party", "")))
            self.party_event_table.setItem(i, 2, QTableWidgetItem(ev.get("event", "")))
        if events:
            self.party_event_table.scrollToTop()

    def on_party_table_clicked(self, row, column):
        item = self.party_table.item(row, 0)
        if not item:
            return
        pid = item.data(Qt.UserRole)
        if pid is not None:
            self.show_party_detail_dialog(int(pid))

    def show_party_detail_dialog(self, pid):
        """弹出党派详情：沿革（势力折线图 + 历任党魁）、成员名录与党争始末。"""
        from dynasty.mixins.court import post_display
        from dynasty.mixins.local_gov import local_official_title
        from dynasty.party_chart import PartyPowerChartWidget

        p = self.get_party_by_id(pid)
        if p is None:
            return

        dialog = QDialog(self)
        dialog.setWindowTitle(f"朋党 · {p.name}")
        dialog.resize(780, 680)
        layout = QVBoxLayout()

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
        form.addRow(
            "党魁:",
            QLabel(
                f"{leader.name}（在魁 {leader_years} 年）"
                if leader is not None else "（虚悬）"
            ),
        )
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

        chart_section = QLabel("势力沿革")
        chart_section.setObjectName("section_label")
        org_v.addWidget(chart_section)
        chart_hint = QLabel(
            "上标历任党魁分段，◆ 竖线为党争要事（悬停查看逐年势力与纪事）"
        )
        chart_hint.setObjectName("hint_label")
        org_v.addWidget(chart_hint)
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
        org_v.addWidget(chart_scroll)
        # 默认滚到最右（近年）；显示后再校一次，防布局未定时值不生效
        def _scroll_chart_end():
            bar = chart_scroll.horizontalScrollBar()
            bar.setValue(bar.maximum())
        chart_scroll.horizontalScrollBar().rangeChanged.connect(
            lambda _lo, _hi: _scroll_chart_end()
        )
        _scroll_chart_end()

        leaders_section = QLabel("历任党魁")
        leaders_section.setObjectName("section_label")
        org_v.addWidget(leaders_section)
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
            if not item:
                return
            oid = item.data(Qt.UserRole)
            if oid is None:
                return
            person = self.resolve_official_anywhere(int(oid))
            if person is None:
                return
            if getattr(person, "is_military", False):
                self.show_military_detail_dialog(person.id)
            elif hasattr(person, "province"):
                self.show_local_official_detail_dialog(person.id)
            else:
                self.show_minister_detail_dialog(person.id)

        lead_table.cellClicked.connect(on_leader_clicked)
        org_v.addWidget(lead_table)
        tabs.addTab(origin_tab, "沿革")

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
                table.setItem(i, 3, QTableWidgetItem(str(o.ability)))
                table.setItem(i, 4, QTableWidgetItem(status))

            def on_member_clicked(row, column):
                if column != 2:
                    return
                item = table.item(row, 2)
                if not item:
                    return
                oid = item.data(Qt.UserRole)
                if oid is None:
                    return
                person = self.resolve_official_anywhere(int(oid))
                if person is None:
                    return
                if getattr(person, "is_military", False):
                    self.show_military_detail_dialog(person.id)
                elif hasattr(person, "province"):
                    self.show_local_official_detail_dialog(person.id)
                else:
                    self.show_minister_detail_dialog(person.id)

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
            ev_table.setItem(i, 1, QTableWidgetItem(ev.get("event", "")))
        ev_v.addWidget(ev_table, 1)
        tabs.addTab(events_tab, f"纪事（{len(evs)}）")

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignRight)

        dialog.setLayout(layout)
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

        dialog = QDialog(self)
        dialog.setWindowTitle(f"朝臣 · {m.name}")
        dialog.resize(560, 520)
        layout = QVBoxLayout()

        section = QLabel("朝臣详情")
        section.setObjectName("section_label")
        layout.addWidget(section)

        form = QFormLayout()
        form.addRow("姓名:", QLabel(m.name))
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
        merit_txt = str(m.merit)
        if m.merit > 0:
            merit_txt = "+" + merit_txt
        form.addRow("政绩:", QLabel(merit_txt))
        form.addRow("仕途年数:", QLabel(str(max(0, (m.death_year if m.death_year >= 0 else self.year) - m.entry_year))))
        if m.quanchen:
            form.addRow("权柄:", QLabel("曾威权震主"))
        if getattr(m, "disgraced", False):
            form.addRow("名声:", QLabel("曾以罪去职"))
        if m.shihao:
            form.addRow("谥号:", QLabel(m.shihao))
        layout.addLayout(form)

        career_section = QLabel("仕途履历")
        career_section.setObjectName("section_label")
        layout.addWidget(career_section)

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
            table.setItem(i, 1, QTableWidgetItem(str(rec.get("ability", ""))))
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
        layout.addWidget(table, 1)

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignRight)

        dialog.setLayout(layout)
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

        dialog = QDialog(self)
        dialog.setWindowTitle(f"历任 · {title_post}")
        dialog.resize(640, 480)
        layout = QVBoxLayout()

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
            table.setItem(i, 1, QTableWidgetItem(str(rec["ability"])))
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

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignRight)

        dialog.setLayout(layout)
        dialog.exec()

    def update_family_tree(self):
        tree = self.family_tree_widget
        tree.setUpdatesEnabled(False)
        tree.clear()

        # 树只展示重要人物（在世/有爵/帝系），避免未封已故支系撑爆 UI
        males = [
            p for p in self.people
            if p.gender == "M" and self.is_important_person(p)
        ]
        if not males:
            tree.setUpdatesEnabled(True)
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

        def make_node(parent, person, depth=0):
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
            node = QTreeWidgetItem(parent, [
                name_str,
                self.get_guobie(person),
                status,
                shimiao,
                str(person.generation),
            ])
            node.setData(0, Qt.UserRole, person.id)
            # 默认只展开前两代，减少布局开销
            node.setExpanded(depth < 2)
            for child in children_map.get(person.id, []):
                make_node(node, child, depth + 1)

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

        tree.setUpdatesEnabled(True)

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
            region = ""
            for h in fief["holders"]:
                if getattr(h, "fief_region", ""):
                    region = h.fief_region
                    break
            display_name = f"{fief['name']}（{region}）" if region else fief["name"]
            items = [display_name, rank_short, current_name, status]
            for col, text in enumerate(items):
                item = QTableWidgetItem(text)
                if col == 0:
                    item.setData(Qt.UserRole, fief["name"])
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
            names = {f["name"] for f in fiefs}
            if self._selected_fief_name in names:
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

        def add_node(parent_item, person, depth=0):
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
            for son in sons:
                add_node(item, son, depth + 1)

        add_node(tree, root_person)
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
        fiefs = {f["name"]: f for f in self.collect_fiefs()}
        fief = fiefs.get(fief_name)
        self.fief_lineage_tree.clear()
        if not fief:
            self.fief_detail_label.setText("封国不存在")
            return

        rank_label = self.get_rank_label(fief["rank"])
        full_title = (
            self.format_enfeoffed_title(fief_name, fief["rank"])
            if fief["rank"] else fief_name
        )
        current = fief["current"]
        current_txt = current.name if current else "—"
        status = "绝封" if fief["extinct"] else "存续"
        self.fief_detail_label.setText(
            f"{full_title}（{rank_label}）　·　国主 {current_txt}　·　"
            f"在世 {fief['alive_count']}/{fief['total_count']}　·　{status}"
        )

        # 世系：以最早受封者为根，展示其男系后裔；同封国者加标记
        root = self.find_fief_lineage_root(fief_name)
        if not root:
            return

        # 重建到内嵌树
        self.fief_lineage_tree.setUpdatesEnabled(False)
        self.fief_lineage_tree.clear()

        holders_ids = {h.id for h in fief["holders"]}

        def node_label(p):
            title_str = f" {p.title}" if p.title else ""
            mark = ""
            if p.is_alive and p.has_title and p.title_name == fief_name:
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
            if p.title_name == fief_name and p.has_title and p.is_alive:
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
            item.setData(0, Qt.UserRole, person.id)
            item.setExpanded(True)
            sons = []
            for cid in person.children:
                child = self.get_person_by_id(cid)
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

        dialog = QDialog(self)
        dialog.setWindowTitle(f"人物 · {person.name}")
        dialog.resize(720, 700)
        layout = QVBoxLayout()

        # —— 基本信息 ——
        info_section = QLabel("人物详情")
        info_section.setObjectName("section_label")
        layout.addWidget(info_section)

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
        form.addRow("父亲:", QLabel(self.get_father_name(person)))
        form.addRow("子嗣:", QLabel(self.get_children_summary(person)))
        if person.miaohao:
            form.addRow("庙号:", QLabel(person.miaohao))
        if person.shihao:
            form.addRow("谥号:", QLabel(person.shihao))
        if person.zunhao:
            form.addRow("尊号:", QLabel(person.zunhao))
        if person.extinct:
            form.addRow("绝嗣:", QLabel("是"))
        if person.adopted_from is not None:
            adp = self.get_person_by_id(person.adopted_from)
            form.addRow("过继自:", QLabel(adp.name if adp else str(person.adopted_from)))
        layout.addLayout(form)

        # —— 家族树（图示：中心 ±2 代，可展开 / 全屏）——
        tree_section = QLabel("家族树（男系）")
        tree_section.setObjectName("section_label")
        layout.addWidget(tree_section)

        chart_panel = LineageChartPanel(
            get_person_by_id=self.get_person_by_id,
            center_person=person,
            focus_id=person.id,
            current_emperor_pid=self.current_emperor_pid,
            compact=True,
        )
        chart_panel.personActivated.connect(self.show_person_detail_dialog)
        layout.addWidget(chart_panel, 1)

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)
        dialog.setLayout(layout)
        dialog.exec()

    def show_family_tree_dialog(self, row, column):
        """兼容旧双击入口 → 人物详情。"""
        self.on_family_table_clicked(row, column)

    def show_end_game_dialog(self):

        self.dialog_emperor_list_table.setRowCount(0)
        for i, emp in enumerate(self.listjson):
            self.dialog_emperor_list_table.insertRow(i)
            self.dialog_emperor_list_table.setItem(i, 0, QTableWidgetItem(str(emp["id"])))
            self.dialog_emperor_list_table.setItem(i, 1, QTableWidgetItem(emp["miaohao"]))
            self.dialog_emperor_list_table.setItem(i, 2, QTableWidgetItem(emp["shihao"]))
            self.dialog_emperor_list_table.setItem(i, 3, QTableWidgetItem(emp["name"]))
            self.dialog_emperor_list_table.setItem(i, 4, QTableWidgetItem(str(emp["age"])))
            self.dialog_emperor_list_table.setItem(i, 5, QTableWidgetItem(emp["nianhao"]))
            self.dialog_emperor_list_table.setItem(i, 6, QTableWidgetItem(str(emp["jinian"])))
            self.dialog_emperor_list_table.setItem(i, 7, QTableWidgetItem(str(emp["ab"])))
            self.dialog_emperor_list_table.setItem(i, 8, QTableWidgetItem(emp["verdict"]))

        self.dialog_event_table.setRowCount(0)
        for i, ev in enumerate(self.event_happened[1:]):
            self.dialog_event_table.insertRow(i)
            self.dialog_event_table.setItem(i, 0, QTableWidgetItem(ev.get("time", "")))
            self.dialog_event_table.setItem(i, 1, QTableWidgetItem(ev.get("emperor", "")))
            self.dialog_event_table.setItem(i, 2, QTableWidgetItem(ev.get("event", "")))

        if self.auto_run:
            self.toggle_auto_run()

        self.end_game_dialog.exec()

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
        tab1_layout.addLayout(self.make_section("天下纪事", "最新五十条"))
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
        self.export_prompt_btn = QPushButton("一键导出国史提示词")
        btn_layout.addWidget(self.export_prompt_btn)
        # 翻阅国史模式下替换上面两个按钮，平时隐藏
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
        self.export_prompt_btn.clicked.connect(self.show_history_prompt_dialog)
        self.restart_btn.clicked.connect(self.dio2)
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
        hero_layout.addLayout(info_grid, 5)
        tab2_layout.addWidget(hero_card)
        # 后妃外戚一行字（harem.py）：皇后 · 太后垂帘（若摄政）· 外戚之势
        self.harem_label = QLabel()
        self.harem_label.setObjectName("stat_value")
        self.harem_label.setWordWrap(True)
        tab2_layout.addWidget(self.harem_label)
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

        tab3_layout.addLayout(self.make_section("历代帝王", "点击庙号谥号可翻阅史册"))
        self.emperor_list_table = QTableWidget()
        self.emperor_list_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.emperor_list_table.setColumnCount(9)
        self.emperor_list_table.setHorizontalHeaderLabels(["序号", "庙号", "谥号", "姓名", "年龄", "年号", "纪年", "治国手腕", "史书评价"])
        self.emperor_list_table.verticalHeader().setVisible(False)
        self.emperor_list_table.verticalHeader().setDefaultSectionSize(30)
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
        self.court_table = QTableWidget()
        self.court_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.court_table.setColumnCount(7)
        self.court_table.setHorizontalHeaderLabels(["职位", "姓名", "年龄", "能力", "本任年数", "仕途年数", "政绩"])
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

        tab6_layout.addLayout(self.make_section("司礼监（内廷）", "掌批红；点姓名看详情"))
        self.eunuch_table = QTableWidget()
        self.eunuch_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.eunuch_table.setColumnCount(7)
        self.eunuch_table.setHorizontalHeaderLabels(["职位", "姓名", "年龄", "干才", "本任年数", "入宫年数", "贤否"])
        self.eunuch_table.verticalHeader().setVisible(False)
        self.eunuch_table.verticalHeader().setDefaultSectionSize(28)
        self.eunuch_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.eunuch_table.setToolTip("点击姓名查看内臣详情")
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
        self.local_table = QTableWidget()
        self.local_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.local_table.setColumnCount(8)
        self.local_table.setHorizontalHeaderLabels(["政区", "职位", "姓名", "年龄", "能力", "本任年数", "仕途年数", "政绩"])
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

        tab8_layout.addLayout(
            self.make_section("五军都督府、九边总兵与锦衣卫", "点姓名看详情，点职位看该席历任")
        )
        self.military_table = QTableWidget()
        self.military_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.military_table.setColumnCount(7)
        self.military_table.setHorizontalHeaderLabels(["职位", "姓名", "年龄", "武略", "本任年数", "行伍年数", "军功"])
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

    def show_fortune_chart_dialog(self):
        """弹出王朝国运折线图（标注在位皇帝与年号）。"""
        history = getattr(self, "dynasty_hp_history", None) or []
        dialog = FortuneChartDialog(history, self.dynasty, self)
        dialog.exec()

    def show_history_prompt_dialog(self):
        """据本局模拟结果生成国史写作提示词，供预览与一键复制到剪贴板。"""
        prompt_text = self.build_history_prompt()

        dialog = QDialog(self)
        dialog.setWindowTitle("国史提示词 · 可复制到 AI")
        dialog.resize(720, 640)
        layout = QVBoxLayout()

        section = QLabel("国史提示词")
        section.setObjectName("section_label")
        layout.addWidget(section)
        hint = QLabel("将下面的提示词复制到任意 AI 对话（如 ChatGPT、Claude、豆包等），即可生成一部完整国史。")
        hint.setObjectName("hint_label")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        text_edit = QPlainTextEdit()
        text_edit.setPlainText(prompt_text)
        text_edit.setReadOnly(True)
        layout.addWidget(text_edit, 1)

        btn_row = QHBoxLayout()
        copy_btn = QPushButton("复制到剪贴板")
        copy_btn.setObjectName("primary_btn")
        close_btn = QPushButton("关闭")
        btn_row.addWidget(copy_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

        def do_copy():
            clipboard = QApplication.clipboard()
            clipboard.setText(prompt_text)
            copy_btn.setText("已复制 ✓")
            QTimer.singleShot(1500, lambda: copy_btn.setText("复制到剪贴板"))

        copy_btn.clicked.connect(do_copy)
        close_btn.clicked.connect(dialog.accept)

        dialog.setLayout(layout)
        dialog.exec()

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
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        path, _ = QFileDialog.getOpenFileName(
            self, "读档", self.default_save_dir(), "王朝存档 (*.json)",
        )
        if not path:
            return
        try:
            if self.auto_run:
                self.toggle_auto_run()
            self.load_game_from_path(path)
        except (OSError, ValueError, KeyError) as exc:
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
        if self.ongame:
            self.gamemin()
            if self.auto_run:
                self.timer.setInterval(self.auto_run_interval())
