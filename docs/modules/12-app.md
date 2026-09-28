# app.py — 主窗口与界面

**路径：** `dynasty/app.py`  
**类：** `DynastyApp`  
**职责：** PySide6 主窗口；组合全部 Mixin；搭建界面；编排 `gamemin`；刷新表格/树与对话框。

---

## 1. 类继承顺序

```text
DynastyApp(
  ResourcesMixin, GameStateMixin, StylesMixin,
  NamingMixin, TitlesMixin, FamilyMixin, SuccessionMixin,
  EventsMixin, CourtMixin, EmperorMixin, DynastyLogicMixin,
  LocalGovMixin, MilitaryMixin, EunuchMixin,
  ExamMixin, PartyMixin,
  DimensionsMixin, FinanceMixin, RebellionMixin, ForeignMixin,
  HaremMixin, PersistenceMixin,
  QMainWindow,
)
```

MRO 保证：业务方法来自各 Mixin；窗口基类为 `QMainWindow`。  
`super().__init__()` 初始化 Qt 窗口。

---

## 2. `__init__` 启动顺序

1. `init_game_state`（含资源）  
2. `QStackedWidget`：开始页 / 主游戏页  
3. `setup_start_screen` / `setup_main_game_screen`  
4. `setup_dialogs`（新皇、结束）  
5. `apply_stylesheet`  
6. `QTimer` 绑定 `auto_run_step`  

---

## 3. 界面结构

### 开始页

- 朱文印章「王/朝」为视觉中心，表单收于素笺卡片：国号 / 帝名 / 年号 / 字辈（各行「另换」随机刷新）  
- 「开 始 游 戏」→ `start_game_from_ui` → `gamestart`  

### 主界面结构

- 全局页头：墨漆描金匾额（朝代 · 年号 + 汉字纪年，如「玄 · 元始九年」）  
- 主界面 Tab（双字名）：

| Tab | 内容 |
|-----|------|
| 天下 | 要政数据条（国号/今上/年号/纪年/国势/天寿）、天下纪事表、勤政/声色滑块、自动运行与**倍速**（1×/2×/4×/8×）、**存档/读档** |
| 今上 | 大字帝名卡片：尊号、年龄、天寿、治国手腕；**后妃外戚行**（皇后/太后垂帘/外戚之势，见 [24-harem.md](./24-harem.md)） |
| 国祚 | 数据条、「查看国运图」、**国势四维·国库度支**（四条进度条+存银净入）、**危局·流寇边患**（边患行+流寇表）、历代帝王表 |
| 宗亲 | 父系世系树 + 宗亲表（点击详情） |
| 宗藩 | 封国表 + 选中封国世系树 |
| 朝堂 | 内阁六部九卿卿贰花名册 + 历任首辅 + 司礼监（内廷） |
| 朋党 | 各党概览（党风/党魁/人数/势力/立党之年/附阉标注，点党名看成员名录与党争始末）+ 党争纪事表 |
| 地方 | 地方官花名册（两京一十三省：总督/巡抚/藩臬/府尹/知府，知府系具体府名）：点姓名看详情，点职位看该席历任 |
| 武备 | 武官花名册（都督府/同知/九边总兵/都司/锦衣卫）：点姓名看详情，点职位看该席历任 |
| 科举 | 本科盛况信息条 + 历科会试表（点科份翻登科录）+ 在仕进士表（及第授职未至大用者，点姓名看详情） |

### 对话框

- **新皇登基**：姓名/年号（有储君则姓名只读）  
- **结束**：历代皇帝 + 王朝纪事；底部双按钮——「重新开始」重置回开始页、「翻阅国史」（或点 X 关闭）进入翻阅模式  
- **人物详情**：字段表 + 男系世系图（卡片节点 / 父子连线）  
- **官员详情**（朝臣/地方官/武臣/内臣）：履历表均含**「就任」列**——年号纪年＋就任年龄（如「永元二十一年·48岁」），由 `format_year_era`（逐年国运账还原年号）与 `format_appoint_label` 生成；开国前已任标「开国前」；文官（朝臣/地方官）另显**「全衔」行**（明式结衔，前缀随国号冠「大」——夏→大夏，如「大夏诰授光禄大夫柱国少师兼太子太师吏部尚书建极殿大学士」）且履历表**并入初等官职诸任**（知县/主事/郎中……外任冠省名，见 [26-career.md](./26-career.md)）  
- **进士详情**：现任初职（含品级）与全衔、仕途履历表（初等官职诸任）；已释褐者跨系统反查后直接跳转官员详情  
- **党派详情**：党风/党魁/势力/立党之年 + 成员名录（点姓名入官员详情）+ 党争始末  
- **国运图**：`FortuneChartDialog`（`fortune_chart.py`）——逐年国运折线，顶部标在位皇帝分段、底部标年号更迭（▲），悬浮查看单年数值；数据来自 `dynasty_hp_history`（`dynasty_logic.record_dynasty_hp_history`）  

自动运行时：新皇对话框自动刷新并确认；结束时会停自动运行。

**翻阅国史模式**：结束弹窗以「翻阅国史」或 X 关闭后（`rejected` → `enter_history_browse_mode`），主界面 Tab1 下方隐藏「自动运行」，显示「重新开始」；`dio2` 里 `exit_history_browse_mode` 恢复为「自动运行」。

---

## 4. 年度编排：`gamemin`

见 [总览 README](./README.md#年度主循环gamemin)。  
**只在本类定义顺序**；具体规则在对应 mixin。

---

## 5. UI 刷新要点

| 方法 | 作用 |
|------|------|
| `update_ui` | 刷新 Tab1～3 标签与表；调树与宗藩 |
| `update_family_tree` | 男系完整父系树（开国为根）；人物行背景浅色（见 styles） |
| `update_fief_list` / `show_fief_lineage` | 宗藩列表与右侧世系（人物行浅色底） |
| `build_lineage_tree_widget` | QTreeWidget 世系树（宗藩等仍用） |
| `LineageChartPanel` | 人物详情世系图：中心±2代、⊕展开、全屏；卡片底均为浅色（`lineage_chart.py`） |
| `show_person_detail_dialog` | 人物弹窗 |
| `toggle_auto_run` / `auto_run_step` | 自动运行（步进间隔按宗室规模 500–900ms 基准 ÷ `auto_speed` 倍速，下限 60ms） |
| `save_game_dialog` / `load_game_dialog` | 存档/读档入口（QFileDialog；读档后未亡回主界面、已亡入翻阅模式，见 [25-persistence.md](./25-persistence.md)） |
| `update_dims_ui` / `update_crisis_ui` | 国祚 Tab：四维进度条与国库度支行、危局（边患行 + 流寇表） |

滑块：`achange` / `bchange` 使勤政与声色互补为 100。

---

## 6. 入口

```text
main.py → DynastyApp → show → app.exec()
```

测试：`test_run.py` stub 掉阻塞对话框后循环 `gamemin`。

---

## 7. 加功能时放哪里

| 需求 | 位置 |
|------|------|
| 新按钮/新 Tab | 本文件 `setup_*` |
| 新规则数值 | 对应 mixin，不要塞进 `update_ui` |
| 新全局变量 | `state.init_game_state`（及重开清理） |
| 新词库 | `resources` |

## V1.90 四期增补：实录 · 性习 · 民生一行

- **今上 Tab**：帝卡增「性习」行（`emperor_traits()` →
  `fl.emperor_traits_text`；悬浮形似之状）；椒房面板四格扩五格
  （中宫/**妃嫔**/太后/皇嗣/外戚，妃嫔格以宠为序举前二）。
- **历代帝王列表**：增「陵寝」列（葬某陵 / 无所葬 / —），性习入史评悬浮；
  **点击行开实录弹窗** `show_emperor_shilu_dialog`——庙谥并释
  （`fl.miaohao_gloss`/`shihao_gloss`）、享年/在位/年号/皇后/性习/国运始末
  峰谷/葬陵、「史臣曰」原文（`listjson["shichen"]`）与「在位纪略」
  （`collect_person_chronicle`）。国祚 tab 与结束弹窗两处列表共用
  `_emperor_table_fill`。
- **国祚 Tab**：度支史笔之下增**民生一行**（`fl.livelihood_summary_text`）：
  京师米价（民力为主、财赋参酌四档）+ 民谚（丰/平/苦/乱四档）。
- **登科录弹窗**：卷首增策问行（见 [18-exam.md](./18-exam.md)）。
- **详情弹窗**：朝臣/地方/武臣/进士/内臣五弹窗共用 `_add_zi_hao_rows`
  （表字/绰号/别号三行，有则书）；人物详情（宗室）帝系者书性习。
- **名臣列传**：传文 meta 增「字某」「自号某」。

## V1.95 五期增补：界面与仪式之风味（年记之外）

- **开始页取义行**：`update_start_meaning_hint`——国号/年号另换即释一字之义
  （`fl.guohao_meaning`/`fl.nianhao_meaning`）；无释退回随机提示。`dio2` 回开始页同步重置。
- **定鼎序幕**：`show_founding_prologue`——新开局一现（`start_game_from_ui` → `gamestart`
  后弹），朱印「定鼎」+ 开基四段（出身起兵/定鼎建元缀国号年号取义/宗庙纲纪/尊号大封）。
  数据掷于 `gamestart`（`founding_origin`/`founding_origin_text`/`founding_region`，
  权威表登记，读档旧档自动补空）；读档不弹。**阻塞弹窗，测试须打桩**
  （test_run/test_flavor4/5 均已 stub `show_founding_prologue`）。
- **考绩雅化**：朝堂/地方/武备/内臣四表与四详情弹窗的政绩/军功/贤否裸数改四等
  （`fl.kaoji_band`：卓异≥12／称职≥4／平常≥−2／下考），裸数转悬浮
  （`fl.kaoji_detail_text`）；court/local 表头「政绩」改「考绩」。
- **交游一行**：`_jiaoyou_label(o)`——朝臣/地方官详情弹窗「交游」行：同年（exam_year
  反查）、座主/知贡举门生（exam_sessions 的 chief）、党籍、后族（外戚账）、政敌
  （党争纪事人物账互见取最频者，缀 `fl.jiaoyou_jibe` 一讥）；无据不书。
- **国史凡例（终局第四签）**：`end_game_shifa_tab`/`_populate_shifan`——亡国后修
  《某书》：本纪 N 卷（历帝数）、志目因事开列（食货必书，河渠/五行/选举/兵/宗藩
  按一朝实况）、表目（宰辅年表/宗室世表，有勋臣增功臣世表）、列传 N 卷
  （=名臣列传之数，`_liezhuan_count` 缓存）；总卷数成句（`fl.guoshi_fanli_text`）。
- **登科录金榜式**：`show_exam_session_dialog`——卷首增金榜横批（`jinbang_banner`
  黄绫底），表挂 `jinbang_table`（黄绫表头米色隔行），一甲三行加粗衬金绫底
  （`#f7ecc9`）；姓名可点不变。
- **国势随色**：`update_ui` 每岁比对 `theme_band_for_hp(self.dynasty_hp)`，
  过档才 `apply_stylesheet(hp)`（见 [04-styles.md](./04-styles.md) THEME_BANDS）。
- **舆图**：`show_province_map_dialog` + [29-map-chart.md](./29-map-chart.md)——
  国祚 Tab「查看舆图」按钮。
- **测试与截图**：`tools/test_flavor5.py`（五期十项 + 存档迁移）；
  `tools/shot_flavor5.py`（取义行/序幕/舆图/金榜/凡例/主题两档，`shot5_*.png`）。
