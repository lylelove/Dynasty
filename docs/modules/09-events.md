# events.py — 年度随机事件

**路径：** `dynasty/mixins/events.py`  
**类：** `EventsMixin`  
**职责：** 每年抽取一条事件，写入纪事，修正皇帝天寿与国祚，极端情况下改元。

---

## 1. 流程：`event_happen`

1. `event_id_chose`：**条件化加权抽取**（见下节）  
2. 生成时间串：`{年号}元年` 或 `{年号}{jinian}年`  
3. 取事件文案，并记在位皇帝**尊号**（`emperor_zunhao`，无则姓名）到 `emperor` 字段，append 到 `event_happened`  
4. `record_current_year_for_nianhao`（皇帝模块）累计本段年号年数  
5. `event_change` 读取该事件的数值变化  
6. 应用到 `emperor_hp`、`dynasty_hp`  
7. **改元判定**（混合制，见 `dynasty/nianhao.should_gaiyuan`）：  
   - `|dynasty_hp_change| ≥ 5`，且本段年号已满 ≥2 年，且本帝段数 < 5  
   - 首次改元约 18%（大冲击 +8%），再次改元约 8%  
   - 新年号走**语义主题链**（与本帝已用号共享主题字；灾异偏弭灾向，祥瑞/武功偏吉祥向）  
    - `commit_nianhao` + `begin_next_nianhao_segment`  
    - **改元当年 = 新年号元年**：`jinian = 1`，本年事件改记新年号；再 `record_current_year_for_nianhao`（不重复记入旧号）  
    - 随后 `gamemin_emperor` 中 `jinian += 1`，故**次年事件为二年**（避免连续两个「元年」）  
    - 纪事文案区分灾异改元 / 祥瑞改元  
8. **上尊号礼**（`naming.try_offer_zunhao`）：治世（国运 ≥60）或本年大功（国运变化 ≥+5）之年，群臣或请加尊号；受则尊号增一段并记纪事，辞则「帝谦抑固辞」亦记纪事（详见 `05-naming.md`）
9. **四维联动与连锁旗标**：事件模板可带 `dim_change`（四维增减）、
   `set_flag` / `clear_flag`（点燃/了结连锁，如「河患→流民」）、
   落选后按此应用（见下节与 [20-dimensions.md](./20-dimensions.md)）  

---

## 1.1 条件化加权抽取（V1.50）

`event_id_chose` 不再均匀掷取，而是**先过滤后加权**：

| 模板键（均可选） | 语义 |
|------|------|
| `weight` | 抽取权重（默认 1；「今年无事」条目即权重 1 的稀释项） |
| `hp_min` / `hp_max` | 国运门槛（盛衰阶段解锁事件池） |
| `dim_min` / `dim_max` | 国势四维门槛 `{维名: 阈值}`（min 须 ≥、max 须 ≤） |
| `need_flag` | 须先经 `set_flag` 事件点燃连锁方 eligible |
| `set_flag` / `clear_flag` | 抽中后点燃/了结连锁旗标（存 `state.event_chain_flags`） |
| `dim_change` | 抽中后对四维的增减 `{维名: ±值}` |

既有事件的四维影响由 `state.init_game_state` 中的 `_event_dim_overlay`
（文案前缀 → 维度增减）批量叠加；**条件事件**（盛世之庆/末世之象/邪教
连环等）直接写在模板里。无一 eligible 时退回均匀抽取（无事条目永
eligible，实不至此）。


---

## 2. 事件数据来源

模板在 `state.init_game_state` 的 `event_list`：

```python
# 模板（state.event_list）
{
  "time": "",
  "event": "……",
  "emperor_hp_change": int,
  "dynasty_hp_change": int,
}
# 落库（event_happened 每条）
{
  "time": "贞观元年",
  "emperor": "圣神文武皇帝",  # 在位尊号
  "emperor_id": 3,           # 第几帝
  "event": "……",
}
```

前若干条为「今年无事发生」（0 变化），用于稀释坏/好事件频率。

事件文案按朝政制度、民生经济、边疆外交、宗室礼制、文化与灾异等题材配置。
新增文案应尽量提供可进入国史的具体叙事钩子（机构、地域、政务或社会反应），
同时避免绑定某一真实朝代、真实帝王或确定年份，以适配随机生成的王朝。

---

## 3. 与其他系统

- 国祚最终是否归零：看 `dynasty_logic.gamemin_dynasty`（本事件只做加减）  
- 史书评价：皇帝驾崩时用整段国祚变化，不只看单次事件  
- UI：主界面「天下纪事」仅显示最新 50 条（`event_happened[1:][-50:]`）；完整历史仍保留在 `event_happened`，结束界面「王朝纪事」展示全部  

---

## 4. 扩展

- 加事件：往 `event_list` 追加字典即可（可带条件/权重/连锁/四维键），无需改本模块逻辑。  
- 数值范围：现有事件的皇帝天寿影响为 `-2～+1`，国运影响为 `-7～+5`；新增事件宜维持同一量级。  
- 加权与门槛：模板 `weight` / `hp_min` / `dim_min` 等键即插即用。  
- 禁用改元：注释/调整 `event_happen` 末尾条件。

## V1.60 增补：人物绑定纪事

新增 `EventsMixin.record_person_event(text, subject, subject_role, ...)`：
各系统记**绑定具体人物**的纪事（贪墨/善政/夺情/辅政/和亲/驸马……），
条目多带 `subject`（当事姓名）与 `subject_role`（身份）两键，供史馆检索
取材；匿名国家事件照旧无此二键。


## V1.70 增补：纪时干支与事件槽位

- **纪时**：`EventsMixin.era_time_now()` 统一纪时为「洪武三年·丙寅」——
  年号纪年与岁次干支并举（开局年定为甲子，与科份干支同法）；各 mixin
  的纪事兜底公式已全部收敛到该助手，`d_time` 由 `event_happen` 经
  `flavor.era_time()` 生成。
- **槽位**：事件文案可带 `{省}/{府}/{名臣}/{尚书}/{巡抚}/{知府}/{首辅}/
  {党}/{妃}/{皇子}/{亲王}/{将}/{渠帅}` 槽位，`flavor.resolve_slots()`
  在抽取当年解析为真实政区与在任人物；解析失败整句退回原文。
  词池文案若挂四维联动（`dim_change` 前缀匹配），**前缀字样必须保持在
  句首**，槽位只可加在 prefix 之后。
- **灾异·祥瑞·谶谣**：`mixins/omen.py`（OmenMixin）逐年至多一条灾异/
  祥瑞（`flavor.OMEN_AUSPICIOUS/OMEN_OMINOUS`，hp/dim 门槛与年度事件
  同法）与至多一条谶谣（流寇坐大/国运垂尽/倭警/虏势四类触发，见
  `flavor.BALLAD_POOLS`）；主循环在 `gamemin_foreign` 之后调用
  `gamemin_omen`。
- **变体池**：高频纪事（拜相/首辅卒/权臣/册后/权宦/东厂/边镇/锦衣卫/
  流寇/草原/倭警/朝贡）改由 `flavor` 成句函数取词（各 2–3 变体），
  消除长局复读。
## V1.90 四期增补：{宫} 槽位与罪己诏

- **{宫} 槽位**：`flavor._slot_palace`——大兴土木纪事作「营建{宫}」，
  自 `PALACE_POOL` 取殿苑名；帝性习「耽于逸乐」者多得「豹房」「南城离宫」
  之目（武宗豹房故事）。槽位解析失败退原文，与他槽同法。
- **罪己诏**：大凶灾异置「天变」旗标（omen），`event_happen` 岁末取旗时
  帝下诏罪己（`fl.zuiji_edict_text`，引诏书一语入纪事；国运 +1，
  天意稍回），随后同支改元祈福概率上浮——罪己与改元同一灾源、先后成文。
