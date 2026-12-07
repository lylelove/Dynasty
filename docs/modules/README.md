# 模块说明总览

本文档说明如何将原先单体 `main.py`（约 2600 行）按功能拆分为 `dynasty` 包。  
**历史背景：**初次模块拆分时行为与 V0.18 逻辑保持一致，仅做结构重组，便于阅读与维护；当前版本演进见[根 README 版本史](../../README.md#版本演进历史)。

## 目录结构

```
Dynasty/
├── main.py                 # 程序入口（极薄）
├── test_run.py             # 无界面冒烟测试
├── dynasty/                # 游戏主包
│   ├── __init__.py         # 对外导出 DynastyApp / Person
│   ├── models.py           # 数据模型 Person、roll_ability
│   ├── resources.py        # 姓名/爵位/庙谥等静态资源
│   ├── flavor.py           # 风味词库（干支/年号释义/槽位/变体池/史笔/性习绰号/谥法陵名/策问诏敕）
│   ├── state.py            # 一局游戏运行时状态
│   ├── styles.py           # 古风 QSS 主题
│   ├── app.py              # 主窗口 UI + 年度循环编排
│   └── mixins/             # 按领域拆分的逻辑 Mixin
│       ├── naming.py       # 姓名、字辈、年号、尊号
│       ├── titles.py       # 爵位、封号、宗室谥号
│       ├── family.py       # 宗室、婚育、过继、封国
│       ├── succession.py   # 嫡长继承、储君、皇位继承
│       ├── events.py       # 年度随机事件（条件化加权 + 连锁）
│       ├── emperor.py      # 皇帝寿命、庙谥、登基、帝德（教育/堕落）
│       ├── court.py        # 朝廷（内阁+六部+九卿）自动演化
│       ├── local_gov.py    # 地方官（两京一十三省）自动演化
│       ├── military.py     # 武官（都督府/九边总兵/锦衣卫）自动演化
│       ├── nobility.py     # 功臣封爵（公侯伯：授晋/追封/削夺/世袭）
│       ├── eunuch.py       # 内臣（司礼监/东厂）自动演化
│       ├── career.py       # 仕途履历与结衔（初等官职/考满升转/全衔）
│       ├── exam.py         # 科举（取士/恩科/科场案/进士释褐）
│       ├── party.py        # 朋党（党争/同年网络/京察/阉党）
│       ├── omen.py        # 天人感应（灾异/祥瑞/谶谣）
│       ├── dimensions.py   # 国势四维（民力/吏治/军备/财赋）
│       ├── finance.py      # 财赋（国库度支/宗禄军饷/矿监税使）
│       ├── rebellion.py    # 流寇（蜂起/会剿/受抚/破京）
│       ├── foreign.py      # 外患（草原一统/入寇/倭警/朝贡）
│       ├── harem.py        # 后妃外戚（册后/太后摄政/外戚之祸）
│       ├── persistence.py  # 存档读档（JSON 快照，引用保序）
│       └── dynasty_logic.py# 国祚、开局、覆灭重置（多样终局）
└── docs/modules/           # 本说明目录（各文件详见下文）
```

## 设计原则

1. **按职责拆分，不按“文件大小”硬切**  
   例如“取名”与“继承法”分开，避免改名时误伤继承逻辑。

2. **Mixin 组合，主类只做编排**  
   `DynastyApp` 多重继承各 Mixin + `QMainWindow`，自身负责：
   - 界面搭建与信号连接  
   - `gamemin()` 年度主循环顺序  
   - 表格/树刷新与对话框展示  

3. **数据与逻辑分离**  
   - `Person`：纯数据对象  
   - `resources`：词库与池子  
   - `state`：本局变量  
   - mixins：规则与演算  

4. **依赖方向（推荐心智模型）**

```
main.py
   └── app.DynastyApp
          ├── UI 控件 / update_ui
          ├── mixins.* （规则）
          ├── state / resources / styles
          └── models.Person
```

## 年度主循环（`gamemin`）

每次自动运行年度步进时依次执行：

| 顺序 | 调用 | 所在模块 | 作用 |
|------|------|----------|--------|
| 1 | `year += 1` | app | 推进游戏年 |
| 2 | `event_happen` | events | 随机事件（**条件化加权**，记尊号），改国祚/天寿/四维，可能改元 |
| 3 | `gamemin_family_aging_death` | family | 宗室（非今上）衰老、死亡 |
| 4 | `gamemin_emperor` | emperor | 皇帝年龄/天寿与**帝德**（教育/堕落）与**性习**（性习之笔、危局求言诏）；驾崩则庙谥、山陵与**自动登基** |
| 5 | `gamemin_dynasty` | dynasty_logic | 国祚结算（含四维牵动）；归零则**多样终局** `_dynasty_collapse` |
| 6 | `gamemin_family_marriage_birth` | family | 婚配与生育 |
| 7 | `update_crown_prince` | succession | 嫡长/代位 → 太子与世子 |
| 8 | `gamemin_family_shihao_titles` | titles | 成年授爵（含女封）、谥号、封爵继承/过继；随后 `_clan_politics`（family）宗室政治：贤王辅政/愚王生事 |
| 9 | `gamemin_party` | party | 朋党演化：立党、招纳（**同年网络**）、倾轧/党狱、**京察**、**阉党**、裁抑、解散 |
| 10 | `gamemin_court` | court | 朝廷演化：致仕/卒、递补拜相、起复、权臣 |
| 11 | `gamemin_exam` | exam | 科举演化：到科开科（**及第即授初职**）、恩科/科场案、候铨池老化、考满升转 |
| 12 | `gamemin_local_gov` | local_gov | 地方演化：致仕/卒、考绩、候擢池、知府升巡抚 |
| 13 | `gamemin_military` | military | 武备演化：边警战事、总兵升都督、降用、**功臣封爵**（开国大封/边功即封/岁考递晋/追封/削爵/世袭，见 nobility） |
| 14 | `gamemin_eunuch` | eunuch | 内臣演化：掌印/秉笔/东厂、权宦之祸 |
| 15 | `gamemin_harem` | harem | 后妃外戚：册后、太后摄政、妃嫔宠衰（位号/晋位/妒争）、外戚消长 |
| 16 | `gamemin_finance` | finance | 财赋：岁入岁出、亏空连锁、矿监税使；折算财赋维 |
| 17 | `gamemin_rebellion` | rebellion | 流寇：蜂起、坐大、会剿、受抚、破京（民变终局） |
| 18 | `gamemin_foreign` | foreign | 外患：草原消长、入寇攻防、倭警、朝贡（边衅终局） |
| 19 | `gamemin_omen` | omen | 天人感应：灾异/祥瑞（或牵国运四维）、谶谣；大凶置「天变」旗标 |
| 20 | `prune_unimportant_people` | family | 清理不重要人物 |
| 21 | `dynasty_function_st` | dynasty_logic | 天下大势文案 |
| 22 | `gamemin_dimensions` | dimensions | 国势四维漂移与大势补注（殿后总扎） |
| 23 | `update_ui` | app | 刷新全部界面 |

主界面仅「自动运行」推进年份（无「继续」按钮）；换代无弹窗。

## 各模块文档索引

| 文档 | 对应源码 | 一句话 |
|------|----------|--------|
| [01-models.md](./01-models.md) | `dynasty/models.py` | 人物实体与能力掷骰 |
| [02-resources.md](./02-resources.md) | `dynasty/resources.py` | 词库与封号/庙谥资源池 |
| [03-state.md](./03-state.md) | `dynasty/state.py` | 本局状态变量 |
| [04-styles.md](./04-styles.md) | `dynasty/styles.py` | 古风主题样式 |
| [05-naming.md](./05-naming.md) | `mixins/naming.py` | 姓名字辈年号尊号 |
| [06-titles.md](./06-titles.md) | `mixins/titles.py` | 爵位封号宗室谥号 |
| [07-family.md](./07-family.md) | `mixins/family.py` | 宗室婚育过继封国 |
| [08-succession.md](./08-succession.md) | `mixins/succession.py` | 继承法与储君 |
| [09-events.md](./09-events.md) | `mixins/events.py` | 随机事件与改元 |
| [10-emperor.md](./10-emperor.md) | `mixins/emperor.py` | 皇帝与登基 |
| [11-dynasty-logic.md](./11-dynasty-logic.md) | `mixins/dynasty_logic.py` | 国祚与开局/重开 |
| [12-app.md](./12-app.md) | `dynasty/app.py` | 主窗口与 UI |
| [14-court.md](./14-court.md) | `mixins/court.py` | 朝廷（内阁+六部+九卿）自动演化 |
| [15-local-gov.md](./15-local-gov.md) | `mixins/local_gov.py` | 地方官（两京一十三省：总督/巡抚/藩臬/府尹/知府）自动演化 |
| [16-military.md](./16-military.md) | `mixins/military.py` | 武官（都督府/九边总兵/都司/锦衣卫）自动演化 |
| [17-eunuch.md](./17-eunuch.md) | `mixins/eunuch.py` | 内臣（司礼监/东厂）自动演化 |
| [18-exam.md](./18-exam.md) | `mixins/exam.py` | 科举（三年一科取士/恩科/科场案/进士释褐） |
| [19-party.md](./19-party.md) | `mixins/party.py` | 朋党（党争：立党/招纳/倾轧/党狱/清算 + 同年/京察/阉党） |
| [20-dimensions.md](./20-dimensions.md) | `mixins/dimensions.py` | 国势四维（民力/吏治/军备/财赋）与事件条件化 |
| [21-finance.md](./21-finance.md) | `mixins/finance.py` | 财赋（国库度支/亏空连锁/矿监税使） |
| [22-rebellion.md](./22-rebellion.md) | `mixins/rebellion.py` | 流寇（蜂起/会剿/受抚/破京终局） |
| [23-foreign.md](./23-foreign.md) | `mixins/foreign.py` | 外患（草原一统/入寇/倭警/朝贡/边衅终局） |
| [24-harem.md](./24-harem.md) | `mixins/harem.py` | 后妃外戚（册后/太后摄政/妃嫔位号宠衰/外戚之祸） |
| [25-persistence.md](./25-persistence.md) | `mixins/persistence.py` | 存档读档（JSON 快照）与自动运行倍速 |
| [26-career.md](./26-career.md) | `mixins/career.py` | 仕途履历与结衔（初等官职/考满升转/文散阶勋官全衔） |
| [27-flavor.md](./27-flavor.md) | `dynasty/flavor.py` | 风味词库与史笔（纪时/槽位/文案变体） |
| [28-nobility.md](./28-nobility.md) | `mixins/nobility.py` | 功臣封爵（公侯伯：开国大封/边功即封/岁考递晋/追封/削爵/世袭承袭） |
| [29-map-chart.md](./29-map-chart.md) | `dynasty/map_chart.py` | 舆图（两京一十三省形势示意：流寇/灾异/虏警/倭警，悬停见近事） |

## 入口与兼容

- 运行游戏：`python main.py`（与原先相同）  
- 包导入：`from dynasty import DynastyApp`  
- 兼容：`from main import DynastyApp` 仍可用（入口文件 re-export）  

## 修改指南（常见需求）

| 想改什么 | 去哪里 |
|----------|--------|
| 生育率 / 成婚率 | `mixins/family.py` → `gamemin_family_marriage_birth` |
| 国祚衰减公式 | `mixins/dynasty_logic.py` → `gamemin_dynasty` |
| 事件文案与数值 | `state.py` 中 `event_list`（含条件/权重/四维/连锁键） |
| 姓名字库 / 字辈诗 | `resources.py` → `init_tang_resources` |
| 爵位等级与封号名 | `resources.py` 明制八等 + `mixins/titles.py` 命名 |
| 庙号谥号规则 | `mixins/emperor.py` → `gamemin_shihao` |
| 朝廷官职 / 权臣 / 朝臣谥号 | `mixins/court.py` 顶部常量与 `gamemin_court` |
| 地方官职 / 考绩 / 民情事件 | `mixins/local_gov.py` 顶部常量与 `gamemin_local_gov` |
| 武官官职 / 边警 / 武臣谥号 | `mixins/military.py` 顶部常量与 `gamemin_military` |
| 功臣封爵门槛 / 爵禄 / 封号池 | `mixins/nobility.py` 顶部常量与 `_military_jue_check` |
| 科举节奏 / 取士规模 / 恩科概率 | `mixins/exam.py` 顶部常量与 `gamemin_exam` |
| 初等官职目录 / 升转链 / 散阶勋官 / 全衔 | `mixins/career.py` 顶部数据表与 `CareerMixin` |
| 四维漂移与国运牵动系数 | `mixins/dimensions.py` 顶部常量 |
| 岁入岁出 / 宗禄军饷 / 矿税 | `mixins/finance.py` 顶部常量 |
| 流寇蜂起与会剿强度 | `mixins/rebellion.py` 顶部常量 |
| 草原兵势 / 入寇 / 倭警 | `mixins/foreign.py` 顶部常量 |
| 后妃外戚 / 摄政 / 外戚之祸 | `mixins/harem.py` 顶部常量 |
| 京察周期 / 阉党门槛 | `mixins/party.py` 顶部常量 |
| 存档兼容性 | `mixins/persistence.py` → `SAVE_VERSION`（v1 旧档自动补默认值迁移） |
| 批量模拟（调参回归） | `tools/batch_sim.py` → `--games/--seed/--csv` |
| 界面布局 / 新 Tab | `app.py` → `setup_main_game_screen` |
| 主题颜色 | `styles.py` → `apply_stylesheet`（国势随色改 `THEME_BANDS` 四档） |
| 舆图省色 / 警讯口径 | `dynasty/map_chart.py` → `PROVINCE_GRID`/`collect_signals` |
