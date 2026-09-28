# emperor.py — 皇帝寿命、庙谥、登基

**路径：** `dynasty/mixins/emperor.py`  
**类：** `EmperorMixin`  
**职责：** 年号纪年记录、皇帝每年老化与驾崩、**按在位全程功绩**认定庙号谥号史评、新君数值继承、登基确认。

---

## 1. 年号段历史

| 方法 | 作用 |
|------|------|
| `start_new_emperor_nianhao_history` | 新帝开始时初始化段列表 |
| `record_current_year_for_nianhao` | 每年给当前年号段 `years+1` |
| `begin_next_nianhao_segment` | 改元时开新段 |
| `build_nianhao_summary` | 史书展示如「贞观23年、永徽5年」 |

---

## 2. 年度：`gamemin_emperor`

国祚仍 >0 时：

- 若天寿 >0：年龄+1、纪年+1、天寿-1，同步到今上 `Person`  
- 若天寿 ≤0：  
  1. 标记人物死亡  
  2. `gamemin_shihao` 生成庙号/谥号/史评，写回 Person  
  3. `_record_emperor` 入 `listjson`（经 `gamemin_emperor_change`）  
  4. `find_successor`：  
     - 无、且帝年 ≥14 → `spawn_posthumous_heir` 遗腹子承统（见 2.1），仍无继者才亡国  
     - 无 → 亡国 + 结束对话框（**绝嗣终局**：走 `dynasty_logic._dynasty_collapse("绝嗣")`，
       亡国缘由见 [11-dynasty-logic.md](./11-dynasty-logic.md)）  
     - 有 → 收回继位者私封，自动登基  
- 帝在位期间逐年调用 `_emperor_growth_and_decadence`（**帝德消长**，见第 8 节）  

### 2.1 `spawn_posthumous_heir` — 遗腹子承统（兜底）

帝崩无嗣且宗室无男丁时的最后保障（天不绝嗣）：

- 生成大行皇帝之遗腹子（生于帝崩当年），立为储君并记入编年纪事  
- 保底享年 35（`Person.survival_floor`），`emperor_new_hp(successor)` 登基
  重掷终年时取此下限且不触发幼帝短祚分支——幼君至少成长至诞育之年，
  不致国初数帝短祚而宗庙无主  
- 帝年 <14 者无从遗腹，仍按绝嗣终局  

---

## 3. 在位国运轨迹

| 方法 / 状态 | 作用 |
|-------------|------|
| `initial_dynasty_hp` | 登基时国祚快照 |
| `reign_peak_dynasty_hp` | 在位期间国运峰值 |
| `reign_trough_dynasty_hp` | 在位期间国运谷值 |
| `track_reign_dynasty_fortune` | 事件结算后、国祚年度结算后更新峰谷 |
| `reset_reign_fortune_tracking` | 新君登基时重置轨迹 |

轨迹维度：**登基国祚 → 峰值/谷值 → 崩时/亡国时国祚**，再叠加**在位年数**与**治国手腕**。

---

## 4. `evaluate_reign_merit` — 全程功绩分

```text
merit ≈
  国运净变(end-start)/4
  + 中兴/守成盛世加成
  − 深谷/末年崩坏/亡国惩罚
  + 在位年数（久任放大功过）
  + (能力-5)×0.85
```

同时产出标签：`founder` / `shengshi` / `zhongxing` / `shoucheng` / `shuai` / `fallen` / `duanzuo` / `jiuren` 等。

**不再**使用旧公式 `ability + Δ国祚/5` 作为唯一标准。

---

## 5. `gamemin_shihao` — 庙号、谥号、史评

入口：驾崩或亡国时调用 → `evaluate_reign_merit` → 分派庙/谥/评。

### 庙号

- 第 1 帝：开国池（高祖/太祖…）  
- 亡国或 merit < -8：末代池（哀宗、昭宗…）  
- merit ≥ 8 或盛世/中兴标签：盛世池（太宗、玄宗…）  
- merit ≥ -3：守成池（顺宗、代宗…）  
- 否则末代池；再兜底  
- **享年/在位约束**（仿谥法）：`殇宗` 仅享年 <20；`端宗` 宜幼主或短祚；`恭宗` 不宜久任高寿

### 谥号

- 开国固定褒谥  
- 亡国或 merit < -6：恶谥  
- merit ≥ 10 或盛世/强中兴：褒谥；极盛且在位 ≥15 年、享年 ≥30 可出长谥
- merit ≥ -2：中谥  
- 偏衰但未至恶：中谥；merit < -4 可用恶谥  
- **享年约束**：`殇` 仅未成年早夭；`少` 仅少年；`冲/沖` 仅幼冲；`悼` 不宜高寿（<45）

### 史评 `verdict`

按标签与 merit 选措辞（开国 / 盛世 / 中兴 / 守成 / 短祚 / 昏庸 / 亡国等），并体现在位长短。

### 史书记录 `_record_emperor`

除原有字段外写入：`merit`、`dynasty_hp_start/end/peak/trough`、
`empress`（皇后名，见 [24-harem.md](./24-harem.md)）、
`traits`（性习）、`ling`（葬陵；`null`=亡国无所葬）、
`shichen`（「史臣曰」原文——实录弹窗取用，见 [12-app.md](./12-app.md)）。

---

## 6. 新君：`auto_accession` / `dio`

驾崩有嗣时**不弹窗**，直接 `auto_accession`：

1. 姓名取储君 `succ.name`  
2. `suggest_accession_nianhao` + `commit_nianhao`  
3. `dio` → `gamemin_emperor_new`：国祚 -2（保底 1），纪年归 1，继承年龄/能力/hp，title=皇帝，清旧封，生成新尊号，**重置在位国运轨迹**  
4. 记新年号史、`emperor_id+1`、`ongame=True`  

无继承人时的年龄/hp 后备：`emperor_new_age` / `emperor_new_hp(successor)`
（后者接受继位人，遗腹子等带 `survival_floor` 保底者终年取下限）。

---

## 7. 依赖

- 继承：`succession.find_successor`  
- 取名年号：`naming`  
- 结束 UI：`app.show_end_game_dialog`  
- 轨迹更新：`events.event_happen`、`dynasty_logic.gamemin_dynasty`  

---

## 8. 帝德：幼帝教育与怠政堕落（V1.50）

治国手腕不再「登基定终身」（`emperor_ab` 登基继承储君 ability 后可变，
`_adjust_emperor_ability` 调整并同步回 Person）：

- **幼帝教育** `_settle_emperor_education`：冲年（<14 岁）践祚者
  （`minor_accession`），二十岁亲政时结算——
  - 帝师（现任掌院学士/詹事之最优者）能力 ≥7 → `+1~2`；
  - 师儒 ≤3 或太后垂帘在政（`harem.harem_regency_active`）→ `−1`；
  - 纪事「帝冠礼亲政，始揽万机」。状态：`minor_accession` /
    `education_done`（换代时于 `gamemin_emperor_new` 重置）。
- **怠政堕落** `_emperor_decadence_check`：声色滑块 ≥70 相寻则
  `reclusion_years` 累加；满 5 年入**深居禁中**状态
  （`emperor_reclusive=True`，勤政 ≤50 则解脱）——每年 20% 能力 `−1`
  （纪事「章奏多留中不下」）。`emperor_reclusive` 为权宦之祸的触发条件
  之一（见 [17-eunuch.md](./17-eunuch.md)）与吏治漂移的负项
  （见 [20-dimensions.md](./20-dimensions.md)）。

## 9. 新君换代与帝德状态的复位

`gamemin_emperor_new` 末尾重置帝德状态：`minor_accession =（新君龄 <14）`、
`education_done`、`reclusion_years = 0`、`emperor_reclusive = False`、
`_qiuyan_emperor_id = None`。

## 10. 性习（V1.90 四期）

- **掷定**：登基时 `fl.roll_emperor_traits()` 掷一至二条（互斥者不同取：
  恭俭↔好货、好学↔耽于逸乐、仁柔↔猜忌），存 `Person.traits`，终身不易
  （开国帝在 `gamestart` 掷，旧档在位者不补掷）。
- **轻挂钩**（各系统经 `emperor_traits()` 取用）：
  - `耽于逸乐` → 怠政阈值视同声色 +10（`_emperor_decadence_check`）；
  - `好学` → 亲政结算正增益 +1（`_settle_emperor_education`）；
  - `好货` → 矿监税使触发率 +0.15（finance，见 [21-finance.md](./21-finance.md)）；
  - `恭俭` → 岁出省浮费 4%（finance）；
  - `耽于逸乐` → 大兴土木纪事多营「豹房」之目（flavor `{宫}` 槽位）。
- **性习之笔** `_emperor_trait_events`（年度至多一笺，纯风味不动国运）：
  好神仙（建醮/服丹）、喜营造（缮西苑）、精骑射（校猎/大阅）、
  工诗善书（御制颁赐）、恭俭（减膳撤乐）、猜忌（杖谴左右）。
- **展示**：今上 Tab「性习」行（悬浮形似之状）、人物详情、皇帝列表悬浮、
  实录弹窗、`listjson["traits"]`。

## 11. 求言诏与山陵（V1.90 四期）

- **求言诏** `_qiuyan_check`（`gamemin_emperor` 岁首）：国运 ≤35 而本帝
  未下诏者下诏求直言（一帝一诏，`_qiuyan_emperor_id` 记档；国运 +1，
  言路既开人情稍安）。
- **山陵**：`gamemin_shihao` 末 `_assign_mausoleum` 择未用陵名
  （`fl.MAUSOLEUM_POOL`，一朝不重名；亡国之岁无所葬），存 `_current_ling`；
  帝崩纪事缀「葬于某陵」，崩岁国库出山陵营建之费 20 万两。
- **实录**：`listjson` 增 `traits` / `ling`（亡国为 `null`）/ `shichen`
  （「史臣曰」在位总评原文，崩纪与实录共用一次成文），供 app 实录弹窗。
