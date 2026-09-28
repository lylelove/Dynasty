# 21 财赋（mixins/finance.py）

对应源码：`dynasty/mixins/finance.py` · 状态：`state.py` 财赋段 · UI：`app.py` 国祚 Tab「国库度支」

## 职责

国库度支的纯自动演化：**岁入岁出**（田赋盐税随民力吏治浮动；官俸军饷宗禄
有定制）、**亏空连锁**（连续亏空则加派、库竭则欠饷）、**发粟赈济**与
**矿监税使之祸**。国库存银折算「财赋」一维（见 [20-dimensions.md](./20-dimensions.md)）。

明制背景：国家岁入有常而用度无常——宗室岁禄随人口蕃衍而浩繁
（明中叶宗禄几近度支之半），边警河工皆临时聚敛；矿监税使名为开源，
实为苛政。

## 常数（finance.py 顶部）

| 常数 | 值 | 含义 |
|------|-----|------|
| `TAX_BASE` | 400 万两 | 岁入基准（两京一十三省田赋盐课） |
| `OFFICIAL_PAY_PER_HEAD` | 0.4 | 在任文武官每员岁俸 |
| `TROOP_PAY_PER_SEAT` | 4.0 | 每武官席位所部粮饷 |
| `CLAN_STIPEND_BY_RANK` | 亲王 8 → 奉国中尉 0.4 | 宗禄（万两/人·年，按爵等） |
| `DEFICIT_LOW_TREASURY` | 200 | 净入为负且存银低于此视同亏空之年 |
| `TREASURY_RELIEF_LEVEL` | 600 | 存银至此而民力不裕，可发粟赈济（费 100） |
| `MINE_TAX_TREASURY_LEVEL` | 150 | 存银枯竭至此，矿监税使之议起 |
| `MINE_TAX_STOP_LEVEL` | 400 | 存银回盈至此，诏罢矿税 |

## 年度流程（`gamemin_finance`，在诸官制系统之后：官席宗口皆为本年之数）

1. **岁入** `_fiscal_income`：`400 × (0.5+0.5×民力/60) × (0.7+0.3×吏治/60)`，
   加派在征 ×1.25（民力愈凋则户口垦复愈差，吏治愈弛则催征愈疲）。
2. **岁出** `_fiscal_expense`：在任文武官俸 + 每武官席位军饷 +
   **在世宗室按爵等宗禄**（宗口膨胀则度支日蹙——与 family.py 的人口上限
   互为表里）+ 当年**临时军费**（边警剿饷，由 foreign/rebellion 经
   `charge_war_cost` 累入，年终清零）。
3. **亏空连锁** `_finance_deficit_chain`：连续 2 年亏空则**加派**
   （岁入 ×1.25 而民力 −2，纪事）；存银竭则**欠饷**（军备 −3，纪事
   「京营边镇饷银积欠经年」）。
4. **赈济** `_finance_relief`：存银 ≥600 而民力 <50，发帑金赈济（民力 +3）。
5. **矿监税使** `_finance_mine_tax`：存银 <150 且掌印干才 ≥5（或主暗）→ 开征
   （岁入 +60 而民力 −2、吏治 −1）；存银 ≥400 或权宦失势 → 诏罢。
6. **财赋折算**：`财赋维 = 20 + 存银/8`（存银 640 万两则满值）。

## 纪事

加派、欠饷、赈济、矿税兴罢诸事入天下纪事（`_append_finance_event`，
要者 `notable=True`）。

## 重置

三处同步：`state.init_game_state()`、`dynasty_logic.gamemin_dynasty_new()`。
字段：`treasury`（初始 800）、`last_fiscal_net`、`deficit_years`、
`mine_tax_active`、`mine_tax_year`、`_extra_tax_active`、`_war_cost_this_year`。

## UI

国祚 Tab「国势四维 · 国库度支」：`国库存银 X 万两 · 去岁净入 ±Y 万两`，
矿税在征/加派方殷随注。

## V2 扩展点

漕运与河道岁修、盐引茶马专税、分省税基（丰歉按区）、内帑与太仓分账
（皇帝私库）、白银通缩事件。

## V1.60 增补

- 女封岁禄入度支：公主 0.6 / 郡主 0.4 / 县主 0.25（万两/人·年，`FEMALE_STIPEND_BY_RANK`）。
- 宗禄占岁入之比逐年结算为 `_clan_stipend_ratio`（family 生育闸门取用，
  见 [07-family.md](./07-family.md) 宗禄软约束）。
- 欠饷兵变（`_finance_mutiny_check`）：库竭（存银 ≤1）而军备 ≤30，戍卒鼓噪索饷
  ——军备 −2、民力 −1、国运 −1，纪事入档。

## V1.90 四期增补：性习挂钩与山陵之费

- **性习挂钩**（皇帝性习见 [10-emperor.md](./10-emperor.md)）：
  - 帝性「恭俭」→ 岁出省浮费 4%（`_fiscal_expense` 末乘 0.96）；
  - 帝性「好货」→ 矿监税使触发率 +0.15（`_finance_mine_tax`，
    中官之请易从）。
- **山陵之费**：帝崩之岁国库出 20 万两（营陵，见 emperor `gamemin_emperor`
  崩支；亡国之崩不经此支）。
