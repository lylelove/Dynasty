# 18 科举（mixins/exam.py）

对应源码：`dynasty/mixins/exam.py` · 模型：`models.Scholar` ·
状态：`state.py` 科举段 · UI：`app.py` 科举 Tab

## 职责

明制科举的纯自动演化：三年一科（会试 + 殿试）开科取士，新科进士入候铨池；
间有恩科（新君即位）与科场案（主上暗弱、主考获罪）；候铨进士老化出局；
**释褐入仕**——知府外放与朝堂卿贰擢用，进士经既有升迁链
（知府 → 府尹/按察使 → … → 巡抚 → 入朝；翰林 → 詹事 → 侍郎 → 尚书）可至封疆拜相。
无玩家交互；科举 Tab 可翻阅历科登科录与在野进士。

## 开科节奏与规模

- **三年一科**（`EXAM_INTERVAL=3`）：开局之年（`year=0`）为开国，次年首开，
  此后每逢 `year % 3 == 1`；科份以干支命名（`exam_ganzhi_label`，开局年为甲子），
  如「壬戌科」。
- **主考**（`_pick_chief_examiner`）：礼部尚书知贡举；虚位则首辅；
  再虚位则「翰林宿儒」（风味文案）。科场案的主考追责以此为据。
- **每科入登科录（受跟踪）约 9–13 人**：一甲 3 人（状元/榜眼/探花，才学 7–9，
  **才学定名次**——状元为三者之最）、二甲 4–6 人（5–8）、三甲 2–4 人（3–6）；
  名次顺延（二甲第X名、三甲第X名）。
- **取士总数**（风味数）220–350 人：未入登科录者为 bulk，不入人物系统。
- **纪事**：一科一笔（主考、状元榜眼探花、取士之数）；状元才学 9 追加
  「大魁天下，才震京师」。国运 +1（帝勤政 ≥60 则 +2）。

## 进士（`models.Scholar`）

独立账本 `self.scholars`（**登科录**，含已释褐/卒/老于候选者，只增不减）；
id 与文武官员共用 `next_official_id`；`person_ids` 身份账与
`Minister`/`LocalOfficial` 跨系统反查同构（释褐后新官员继承此账）。

关键字段：`exam_year`（及第之年 = 初仕之年起算）、`tier`（1/2/3 = 一甲/二甲/三甲）、
`rank`（总名次，1 状元 2 榜眼 3 探花）、`origin`（籍贯省）、`ability`（才学）、
`status`（候铨 / 释褐 / 老于候选 / 卒）、`appoint_note`（释褐去向）。

登科年龄 22–42（少年得意 55% / 春秋鼎盛 35% / 大器晚成 10%），
保证释褐后 `entry_age ∈ [18, 42]` 与现有断言一致。
候铨池内的风味身份（`scholar_waiting_status_display`）：
状元 = 翰林院修撰、榜眼/探花 = 翰林院编修、二甲 = 观政进士、三甲 = 候铨进士。

## 年度流程（`gamemin_exam`，在 `gamemin_court` 之后、`gamemin_local_gov` 之前）

1. **到科开科**（`_exam_schedule_check`）：`year >= next_exam_year` 则开科，
   开科后 `next_exam_year = year + 3`（恩科之年亦自该年顺延三年）。
   亡国年不开新科（`ongame=False` 时仅做池维护）。
2. **特殊事件**（`_exam_special_events`）：
   - **恩科**：新君即位（`emperor_id` 变化）30% 概率诏开，次年开科
     （若次年本有常科则不另开）；以 `_enke_pending` 显式标记，科份备注「恩科」。
   - **科场案**（`_trigger_exam_scandal`）：帝能力 ≤3 时每年 3%——近两科内、
     主考仍在原任者**下狱削籍**（复用 `_remove_from_post`，exit=削职），
     国运 −3（下限 1.0），该科备注「科场案」。
3. **候铨池维护**（`_scholar_pool_maintenance`）：计龄——至 `death_age` 卒
   （未仕而卒）；逾 55 岁未释褐者**老于候选**（出局，不再入铨选）。

## 释褐通道（进士 → 官员系统的两个入口）

| 入口 | 调用方 | 条件 | 择优 |
|------|--------|------|------|
| `_appoint_scholar_to_local(post, prov, seat)` | `local_gov._local_gov_fill_vacancies`（知府空缺，在招募新人之前） | 在世候铨；知府：及第满 12 年（该职最低仕途）、二甲以上（一甲二甲）、才学 ≥4；年龄 ≤50 | 才学 ↓、名次 ↑、年长优先 |
| `_appoint_scholar_to_court(post)` | `court._court_fill_vacancies`（QINGYI_POOL 空缺；**翰林/詹事先试进士**再试地方擢用，余职地方擢用之后再试） | 在世候铨；年龄 30–58；及第满该职最低仕途（翰林 10 / 余 12 年）；才学达该职门槛 | 科名（等第↑名次↑）、才学、年资 |

转任（`_scholar_to_*`）继承姓名/生年/才学/天寿，`entry_year = exam_year`
（**仕途自及第起算**，释褐者天然满足资历断言），`exam_origin = 「壬戌科状元」`
之类的出身文案写入官员记录；`person_ids` 合并，登科录中 `status=释褐` 并记
`appoint_note`。状元/榜眼/探花释褐（或入朝）各记一笔纪事。

**出身标签的传递**：`Minister.exam_origin` / `LocalOfficial.exam_origin`；
地方官擢入朝堂（`_local_to_minister`）时随身份账一并继承，
朝臣详情与地方官详情弹窗的「出身」行展示。
**及第之年 `exam_year`**（V1.50）：释褐进士取 `Scholar.exam_year`，散进士
回溯得科第者取对齐后的科年（荐举辟召者 None）——为朋党**同年网络与
座主门生**之据（见 [19-party.md](./19-party.md)）；跨系统转任随人转移。
不变量：凡有 `exam_origin` 者 `exam_year == entry_year`（必为某科之年）。

**散进士回溯**（`roll_recruit_jinshi_origin(entry_year, birth_year, max_p)`）：
每科取士二三百人而登科录只跟踪十余员，其余「散进士」不入账——补缺时
凭空招募的文官（`court.recruit_minister` / `local_gov.recruit_official`）
由此回溯科第出身：前朝入仕或本朝未开科者为荐举辟召（空出身）；本朝入仕者
科第概率随及第之年递升（入仕 12 年前约 10%，其后每年 +3 个百分点，
地方官封顶 85%、朝臣 90%），**开国数十年荐举为主、其后十之八九出科第**。
得科第者初仕年对齐到最近一科的真实科年（不早于 18 岁），出身文案如
「壬子科三甲第六十八名」（散进士只取二甲后段/三甲，一甲必入登科录）。
不变量：凡有 `exam_origin` 者 `entry_year` 必为某科之年。

## 升迁贯通（与既有系统的化学反应）

进士释褐后完全走既有演化与升迁链，无特权：

- **郡府之路**：三甲候铨多入朝途，二甲进士外授知府（系具体府名）→ 考绩擢
  府尹/按察使 → … → 巡抚/总督
  （`LOCAL_PROMOTION_SOURCE`）→ 治行卓异征诣阙下 → 拜相入阁
  （`_promote_local_to_court`）。
- **翰林之路**：一甲（状元/榜眼/探花）候铨十年上下 → 翰林院掌院学士/詹事
  （清华清要之职优先科第擢）→ 侍郎 → 尚书 → 入阁。

## 历科账（`exam_sessions`）

`{year, label（干支科份）, time（年号纪年）, chief/chief_txt/chief_mid/chief_post,
zhuangyuan/bangyan/tanhua, total, note（恩科/科场案）, scholar_ids}`。
国史提示词【八、科举】节按科输出一行（主考/状元/取士/备注），
超 60 科压缩中段；科第名臣之尤著者（鼎甲且今在任者）另列小传素材。

## 重置

三处必须同步：`state.init_game_state()`、`dynasty_logic.gamemin_dynasty_new()`
（重开）。字段：`exam_sessions`、`scholars`、`next_exam_year`、
`exam_last_emperor_id`（另 `_enke_pending` 于 `init_exam()` 清）。ID 与文武官员
共用 `next_official_id`。

## UI

科举 Tab（第 9 页）：
- **本科盛况**信息条：最近开科的科份 / 主考 / 状元 / 取士之数。
- **历科会试**表（科份/纪年/主考/状元/榜眼/探花/取士/备注）：点击科份 →
  `show_exam_session_dialog` 登科录弹窗（名次/等第/籍贯/才学/去向；点姓名 →
  `show_scholar_detail_dialog`）。
- **候铨进士**表（姓名/年龄/名次/等第/籍贯/才学/身份）：在野待铨者，
  按科份新者在前；点姓名看详情。
- 进士详情弹窗：已释褐者经 `resolve_official_anywhere` 跨系统反查后
  **直接跳转**朝臣/地方官详情弹窗。

刷新节流与朝堂/地方/武备一致：当前 Tab 或每 5 年（`tab_idx == 8`）。

## V2 扩展点

乡试/会试分层与会元、庶吉士教习、武举联动武备系统、科场党争（考官门生
关系网）、恩诏增额。
