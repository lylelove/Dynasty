# state.py — 一局游戏状态

**路径：** `dynasty/state.py`  
**类：** `GameStateMixin`  
**职责：** `init_game_state()` 初始化（或重置前的默认）全部运行时变量。

---

## 1. 人物与皇位指针

| 变量 | 含义 |
|------|------|
| `people` | `Person` 列表 |
| `next_pid` | 下一个可用人物 ID |
| `current_emperor_pid` | 今上 ID |
| `next_emperor_pid` | 预定储君/继位者 ID |

---

## 2. 游戏开关与皇帝/国祚数值

| 变量 | 含义 |
|------|------|
| `ongame` | 是否允许继续推进一年（换代/亡国时暂 False） |
| `emperor_die` / `dynasty_die` | 驾崩/亡国标志 |
| `emperor_id` | 第几位皇帝（从 1 起） |
| `emperor_age` / `emperor_hp` / `emperor_ab` | 年龄、天寿、治国手腕 |
| `dynasty_age` / `dynasty_hp` / `dynasty_st` | 国祚年数、国运值、天下大势文案 |
| `jinian` | 当前年号下第几年（元年 = 1） |
| `dynasty` / `emperor` / `yearNumber` | 朝名、帝名、年号字符串 |
| `emperor_zunhao` | 当前尊号 |
| `amuse` / `hardworking` | 声色 / 勤政（滑块，和为 100） |
| `year` | 全局游戏年计数 |
| `listjson` | 已故/卸任皇帝史书记录列表 |
| `current_emperor_nianhao_history` | 本帝各年号段及年数 |
| `dynasty_hp_history` | 逐年国运轨迹（年份/国运/在位皇帝/年号/纪年），供王朝国运图与履历「就任」列的年号还原 |
| `initial_dynasty_hp` | 本帝登基时国祚快照 |
| `reign_peak_dynasty_hp` | 本帝在位期间国运峰值 |
| `reign_trough_dynasty_hp` | 本帝在位期间国运谷值 |

---

## 3. 去重与词库引用

| 变量 | 含义 |
|------|------|
| `dynasty_name` | 可选朝代名 |
| `yearNumber_list` | 历史年号名列表（来自 `nianhao_data.NIANHAO_NAMES`） |
| `used_shihao` / `used_miaohao` | 已用谥号、庙号 |
| `used_emperor_names` / `used_person_names` | 已用帝名、人名 |
| `used_nianhao` | 已用年号（仅确认登基/改元时登记） |
| `used_zunhao` | 已用尊号（`generate_zunhao` 查重，防编年归档撞号） |

并调用 `init_tang_resources()` 加载资源。年号结构化数据见 `dynasty/nianhao_data.py`。

---

## 4. 朝廷与地方官状态

| 变量 | 含义 |
|------|------|
| `ministers` | `Minister` 列表（朝臣，含已故/致仕） |
| `next_official_id` | 朝臣与地方官共用 ID 计数（跨系统引用唯一可查） |
| `court_posts` | `{官职: minister_id}`，None=虚位 |
| `post_history` | 各职历任账（`shoufu_history` = `post_history["首辅"]`） |
| `used_minister_shihao` | 已授朝臣谥号（一朝不重谥） |
| `court_last_emperor_id` | 察觉换代用（新君或罢前朝首辅） |
| `local_officials` | `LocalOfficial` 列表（两京一十三省总督/巡抚/藩臬/府尹/知府，含已故/致仕） |
| `local_posts` | `{(region, post, seat): official_id}`，None=虚位；府级席位 seat=府名 |
| `local_post_history` | 地方各职历任账 |
| `used_local_shihao` | 已授地方官谥号（一朝不重谥） |

---

## 5. 事件系统初值

| 变量 | 含义 |
|------|------|
| `event_id` | 当前抽中的事件下标 |
| `event_happened` | 纪事列表（首项占位空事件） |
| `event_list` | 事件模板：文案 + 对皇帝 hp / 国祚的增减 |
| `data_emperor_hp_change` / `data_dynasty_hp_change` | 本年度事件结算值 |
| `d_time` / `d_event` / `d_event_id` | 展示用当前事件快照 |

---

## 6. 注意

- **重开一局**主要在 `gamemin_dynasty_new`（`dynasty_logic`）里清空，并不整段重跑 `init_game_state`；两者字段应保持语义一致。  
- 改事件平衡：优先编辑本文件中的 `event_list` 条目数值。  
- 状态与 UI 控件是分离的：状态在 mixins 改，显示靠 `update_ui` 读这些字段。
<!-- 内臣（司礼监/东厂）：eunuchs / eunuch_posts / eunuch_post_history /
     eunuch_last_emperor_id，重开三处同步，见 17-eunuch.md -->
<!-- 科举：exam_sessions（历科账）/ scholars（登科录，含已释褐与卒者）/
     next_exam_year / exam_last_emperor_id，重开三处同步，见 18-exam.md -->

## 7. 国势四维 / 财赋 / 流寇 / 外患 / 后妃外戚 / 帝德（V1.50 新增）

重开时须在 `dynasty_logic.gamemin_dynasty_new()` 同步重置，详见各模块文档：

| 变量 | 含义 | 文档 |
|------|------|------|
| `dims` | 国势四维 `{民力, 吏治, 军备, 财赋}`（各 0–100，60 中平） | [20-dimensions.md](./20-dimensions.md) |
| `event_chain_flags` | 事件连锁旗标（流民/邪教诸链条开关） | [09-events.md](./09-events.md) |
| `treasury` / `last_fiscal_net` / `deficit_years` / `mine_tax_active` 等 | 国库存银（初始 800 万两）与亏空连锁 | [21-finance.md](./21-finance.md) |
| `rebels` / `next_rebel_id` / `rebel_last_rise_year` | 流寇义军账 | [22-rebellion.md](./22-rebellion.md) |
| `steppe_khan` / `steppe_strength` / `wokou_active` / `tributary_names` | 草原兵势、倭警与朝贡 | [23-foreign.md](./23-foreign.md) |
| `empress_name` / `consort_names` / `dowager_*` / `waiqi` / `emperor_empress` | 后妃外戚 | [24-harem.md](./24-harem.md) |
| `minor_accession` / `education_done` / `reclusion_years` / `emperor_reclusive` | 帝德（幼帝教育/怠政堕落） | [10-emperor.md](./10-emperor.md) |
| `last_jingcha_year` | 京察六年一典之账 | [19-party.md](./19-party.md) |
| `dynasty_fall_reason` | 亡国缘由（天命/绝嗣/民变/边衅） | [11-dynasty-logic.md](./11-dynasty-logic.md) |

## V1.60 增补：状态权威表

全部可变状态收进 `state.STATE_FIELD_DEFAULTS`（字段名 → 默认值工厂）：

- 开局 `init_game_state()`、亡国重开 `gamemin_dynasty_new()`、读档缺省迁移
  （`persistence.apply_save_payload` 先 init 再覆写）三处共用一张表，
  「三处同步」的人工清单不复存在——新增状态字段只须登记一行。
- 新增字段：`clan_regent_pid` / `clan_regent_emperor_id`（宗室辅政）、
  `steppe_heqin_khan` / `steppe_heqin_year` / `heqin_last_year`（和亲）、
  `_clan_stipend_ratio`（宗禄占岁入之比）。

## V1.90 四期增补

权威表新增：`consorts`（妃嫔位号账 `[{name, surname, title, favor}]`，
`consort_names` 为其姓名视图，见 [24-harem.md](./24-harem.md)）、
`_current_ling`（当岁营建之陵名，emperor 崩支编排）、
`_last_shichen`（「史臣曰」在位总评原文，崩纪与实录共用）、
`_qiuyan_emperor_id`（求言诏已下之帝，一帝一诏）。

## V1.95 五期增补

权威表新增（开国故事，掷于 `gamestart`，定鼎序幕取用；旧档自动补空）：
`founding_origin`（出身之目：布衣/将门/世吏/豪强）、
`founding_origin_text`（出身叙事一句）、
`founding_region`（起兵之省）。纯风味不入机制，读档随档还原。
