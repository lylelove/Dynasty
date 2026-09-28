# 24 后妃外戚（mixins/harem.py）

对应源码：`dynasty/mixins/harem.py` · 状态：`state.py` 后妃外戚段 ·
UI：`app.py` 今上 Tab 后妃行 · 帝德另见 [10-emperor.md](./10-emperor.md)

## 职责

后妃与外戚的纯自动演化：**册后纳妃**（新君临朝）、**太后摄政**（帝冲年
践祚）、**外戚推恩与外戚之祸**（主暗则势倾朝野）、**新君清算**（簿录
前朝外戚第宅奴婢）。后妃不单列实体入 `people`（男系世系之设），只存
名与势；**外戚为虚衔人物，不入朝堂席位**（不扰 26 职常满之不变量）。

明制背景：帝即位则册皇后、纳诸妃；皇后父兄例得推恩（承恩公之类）。
主少国疑则太后临朝；主上暗弱则外戚浸盛——始则请托宦寺，继则交通朝臣，
终则威福自专。

## 状态（state.py）

| 变量 | 含义 |
|------|------|
| `empress_name` / `consort_names` | 今皇后 / 诸妃姓名 |
| `dowager_name` / `dowager_alive` | 太后（先帝后，低概率逐年崩逝） |
| `waiqi` | 外戚 `[{name, relation, power, alive, jue}]`（爵：承恩公…） |
| `emperor_empress` | `{emperor_id: 皇后名}`（史册：`listjson[i]["empress"]`、国史帝系表「皇后」行） |

## 年度流程（`gamemin_harem`，在官制系统之后）

1. **新君察后** `_harem_new_emperor_check`（检测 `emperor_id` 变化；首代亦经此）：
   - 清算前朝外戚（50%）：存者放归田里（吏治 +1，纪事）；
   - 前朝皇后进为太后；
   - **册后纳妃**：后妃姓氏取自百家姓而避国姓（女名词库见
     [02-resources.md](./02-resources.md)）；皇后之父例封承恩公（40% 再推恩
   一兄弟），外戚初始势 5–10。
2. **太后摄政** `_harem_dowager_regency`：太后逐年 4% 崩逝；帝 <16 岁而
   太后在则**垂帘**（吏治 −0.5/年；6%/年纪事「诏令皆出宫闱」）。
   `harem_regency_active()` 供帝德（幼帝教育结算）取用。
3. **外戚消长** `_harem_waiqi_yearly`：逐年 3% 身故。主暗（能力 ≤4）则
   势 `+6~9/年`；势 ≥50 时 35% **外戚干政**（吏治 −2、国运 −1，纪事
   「交通中官，请托公行」）。主明则恩礼有加而无权（势 −3/年）。

## 与帝德的耦合

- 幼帝教育结算（`emperor._settle_emperor_education`）取 `harem_regency_active()`：
  冲年践祚而政在宫闱者，亲政时治国手腕倾向 −1（详见 [10-emperor.md](./10-emperor.md)）。

## 重置

三处同步：`state.init_game_state()`、`dynasty_logic.gamemin_dynasty_new()`。

## UI

今上 Tab 帝卡之下的椒房面板五格（`harem_panel_texts`）：中宫 / 妃嫔 / 太后 /
皇嗣 / 外戚。妃嫔格以宠为序举前二（位号+姓，如「贵妃廖氏」），缀总人数。

## V2 扩展点

后妃实体化（入 `people` 女系）、储位争夺（母宠系子）、外戚入朝占席（废帝立新之局）。

## V1.60 增补

帝系子女的生母归属在 family 落库（`_pick_child_mother`：皇后所出为嫡），
本模块的 `empress_name` / `consort_names` 即其取材来源——后妃由此与宗室世系接榫
（嫡庶承统见 [08-succession.md](./08-succession.md)）。

## V1.90 四期增补：妃嫔位号与宠衰

- **位号账** `state.consorts`：`[{name, surname, title, favor}]`（新君纳妃时
  `_roll_new_consorts` 立，位号自 `fl.CONSORT_TITLE_POOL` 取不相重者，
  宠遇 30–70 中平掷定）；`consort_names` 为其姓名视图（槽位 `{妃}` 与
  生母之选取用），两表同源同步。旧档读入经 `_after_load_fixups` →
  `rebuild_consorts_from_names` 按名单补立（宠遇中平）。
- **宠衰** `_harem_consort_yearly`（年度，纯风味）：宠 ±6 随机消长；
  - **晋位**：宠 ≥78 而位号犹卑者 12% 进位（取在位未占之更尊者，
    纪事「进某为贵妃」）；
  - **母以子贵**：family `_pick_child_mother` 妃所出者加宠 +18（经
    `_harem_mother_boost`），宠极则随生进位（纪事「以皇子之贵」）；
  - **妒争**（3%）：两妃相倾之笔；**失宠**（3%）：宠 <30 者屏居别宫之笔。
- 均走 `_append_harem_event` 通道入编年，不动国运四维。
