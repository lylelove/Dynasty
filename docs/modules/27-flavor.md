# 27. flavor.py —— 风味词库与史笔（V1.90）

纯数据 + 纯函数：所有文案变体词池与成句助手集中一处，mixin 只司调度。

## 1. 纪时与纪年

- `ganzhi_of(year)`：绝对纪年干支（开局=甲子，与科份同法）。
- `era_time(year, nianhao, jinian)`：`「洪武三年·庚戌」`。
- `cn_num(n)`：汉字数字（一/十/二十三），横幅、年岁、享国共用。

## 2. 年号释义

`nianhao_meaning(name)` 逐字取 `NIANHAO_CHAR_GLOSS` 释义
（取「永」绵长、「昌」炽盛之义），改元与建元纪事自动缀注。

## 3. 事件槽位

`resolve_slots(text, game)`：`{省}{府}{名臣}{尚书}{巡抚}{知府}{首辅}
{党}{妃}{皇子}{亲王}{将}{渠帅}` → 当岁真实实体；失败退原文。

## 4. 编年骨架文案池

- 帝崩 `emperor_death_text`（壮盛/冲龄/寿考三体 + 谥庙）；
- 即位 `accession_text`（储承/皇子/弟及/代位/旁支 + 建元释义 + 冲龄注）；
- 册储 `crown_prince_text`（初立/更立/皇太孙）；
- 皇子 `prince_birth_text`/`prince_death_text`、太子薨 `crown_prince_death_text`；
- 封藩 `enfeoff_text`/`inherit_fief_text`/`extinct_fief_text`。

## 5. 史臣曰

- `shichen_yu_reign(eval)`：在位总评（由 `evaluate_reign_merit` 标签组合）。
- `shichen_yu_fall(...)`：整朝终论（享国/历帝/亡因），亡国年末笔。

## 6. 高频纪事变体池

拜相/权臣/加衔/特进/卒（暴卒·薨位·里第）、册后、司礼监三体、东厂二体、
边镇四体、锦衣卫二体、流寇七体、草原八体、倭警二体、朝贡——
`mixins/*.py` 经 AST 重写改由本库取词。

## 7. 天人感应与谶谣

`OMEN_AUSPICIOUS`（凤凰/嘉禾/醴泉/庆云/白鹿/河清/灵芝）、
`OMEN_OMINOUS`（日食/彗星/地震/星陨/六月霜/太白经天/宫火/河决/大旱/
蝗/妖星）、`BALLAD_POOLS`（流寇/垂尽/倭警/虏势）——词池在此，
年度结算见 `mixins/omen.py`。

## 8. 雅化助手（app.py 取用）

`hp_display`（天寿缀圣躬康豫…）、`age_display`（春秋X）、
`ab_display`/`ab_table_text`（九品）、`dim_bar_text`（四维评语+趋势箭头）、
`person_kao`（人物一句考语：材略雄伟/清操绝俗……）、`KAO_LABEL`。

## 9. 二期增补（V1.70 续）

- `dynasty_state_text(hp, ab, reclusive)`：天下大势词池（dynasty_logic 取用）；
- `EVENT_CATEGORY_KEYWORDS` / `EVENT_CATEGORY_COLORS` / `event_category(text)`：
  纪事分类与着色（app.py 主表与结束弹窗取用；灾朱/丧灰/军金/贺青）；
- 财赋（加派/库竭/哗变/发帑/矿监立罢）、科举登科、地方（卒于任/乞骸骨/民变）、
  后妃（太后崩/垂帘/外戚之祸）变体池；
- 「天变」旗标：大凶灾异（omen hp≤−2）置标，次年 `should_gaiyuan(chance_bonus=0.15)`。

## 10. 三期增补（V1.90，年记之外的风味）

- **性情**：`PERSONALITY_POOLS`（文臣/武臣/内臣三池）+ `roll_personality(kind)`
  （入仕掷定，互斥之性不同取）、`personality_text`/`personality_desc`；
  `person_kao(..., personality=)` 阴鸷/耿直者考语从其性。字段在
  models（Minister/LocalOfficial/MilitaryOfficial/EunuchOfficial.personality），
  旧档经 persistence `_OBJ_FIELD_DEFAULTS` 补空。
- **绰号**：`roll_nickname(...)`——权臣（「刘棉花」）、庸相（「三旨相公」「纸糊阁老」）、
  救时（「救时宰相」「有脚阳春」）、模棱（「苏模棱」）；court.py 拜相与权成时授
  （`_grant_nickname_if_worthy`），存 Minister.nickname。
- **轻机制挂钩**（party.py）：圆滑易附党、耿直耻于朋比（入党概率 ±）；
  耿直易为怨府（倾轧的选权重 +1）。
- **三表形势行**：`court_summary_text`/`local_summary_text`/`military_summary_text`
  （朝堂/地方/武备 tab 顶部一句总述，app.py 三处 update_*_ui 取用）。
- **度支史笔**：`fiscal_summary_text(岁入, 岁出, 帑藏, 矿监, 加派)`——
  `TREASURY_GRADES` 五档太仓虚实之评；finance.py 落 `last_fiscal_income/expense`。
- **椒房面板**：`dowager_status_text`/`waiqi_power_grade`（原 harem 内联文案归此）；
  app 今上 tab 四格（中宫/太后/皇嗣/外戚），harem.py `harem_panel_texts` 供文。
- **列传按语**：`liezhuan_comment(...)`——终局「名臣列传」页（app 弹窗三签之第三签）
  一传一句史评；传文由 app `_compose_liezhuan` 拼装（性情/绰号/考语/历年之事）。
- **生平纪略**：app.py `collect_person_chronicle`——天下纪事（subject 落账精确命中，
  无 subject 者按名于文本）+ 党争纪事（人物账）按时序合并去重；五个详情弹窗
  共用 `_add_chronicle_section`。`_chronicle_year_lookup` 供纪时串→绝对纪年反查。
- **国运图标记**：fortune_chart 接 `markers`——灾异朱点（线上方）/嘉祥金点（线下方），
  悬停缀「灾异/嘉祥」；app `_fortune_chart_markers` 自纪事分类聚合（year 落账优先，
  纪时映射次之，岁次干支兜底）。events/omen 纪事落 `year` 字段即为此备。
- **词池归一**：party.py 全部内联文案改由本库成句（`party_founded_text` 等 13 函数；
  文案变体保持党争图短签关键词：兴大狱/把持/裁抑/尽逐/星散/附司礼监/遂成/交章弹劾）；
  `PARTY_STYLES` 与 dimensions 大势补注 `DIM_HINT_TEXT` 归此（原处留别名）。

## 11. 四期增补（V1.90 续，年记之外的风味二期）

- **皇帝性习**：`EMPEROR_TRAITS`（工诗善书/精骑射/好神仙/喜营造/耽于逸乐/
  恭俭/好货/猜忌/仁柔/好学）+ `roll_emperor_traits`（登基掷一至二条，
  `EMPEROR_TRAIT_CONFLICTS` 互斥不同取）、`emperor_traits_text`。
  轻挂钩：耽于逸乐→怠政阈值（emperor）、好货→矿税率（finance）、
  恭俭→岁出省 4%（finance）、好学→亲政增益（emperor）、耽于逸乐→
  「豹房」之目（`{宫}` 槽位）。字段在 `Person.traits`，旧档补空。
- **绰号扩展**：`roll_nickname_eunuch`（权宦「九千岁」「立皇帝」「内相」，
  eunuch 权宦成时授）、`roll_nickname_military_hero/loser`（名将「铁面都督」
  之目/败军「长腿将军」之讥，military 大捷·失律时授）、
  `qingguan_nickname`（「况青天」式，local_gov 立德政碑时授）、
  `tanguan_nickname`（「钱痨」「某剥皮」式，local_gov 贪墨案发时授）。
  字段：Minister/LocalOfficial/MilitaryOfficial/EunuchOfficial.nickname。
- **谥法庙号释义**：`SHIFA_CHAR_GLOSS`/`MIAOHAO_CHAR_GLOSS` +
  `shihao_gloss`/`miaohao_gloss`——实录弹窗庙谥行缀注
  （「文」经纬天地、「厉」杀戮无辜之类）。
- **帝陵**：`MAUSOLEUM_POOL` + `assign_mausoleum`（一朝不重名）、
  `ling_burial_text`——emperor 崩时营陵赐名（国库出山陵之费 20 万两），
  崩纪缀「葬于某陵」，皇帝列表增陵寝列，亡国之君书「国亡，无所葬」。
- **表字别号**：`roll_zi`（伯仲元彦+美德之字，四类官员及进士入仕授字，
  `Minister.zi` 等字段）、`roll_hao`（「某居士」「某山人」——
  致仕/病免/终养者 40% 自号，court/local_gov 去职分支授）。
- **策问**：`CEWEN_POOLS`（边饷/河工/理财/吏治/朋党/礼乐六目各二道）+
  `exam_cewen`（四维最耗处先问，党盛问朋党，承平问礼乐）——exam 开科
  掷题存 `session["cewen"]`，登科录卷首展示。
- **诏敕**：`zuiji_edict_text`/`qiuyan_edict_text`（引文体）——
  罪己诏于「天变」旗标之岁下（events，与改元祈福同源；国运 +1）、
  求言诏于国运 ≤35 时下（emperor `_qiuyan_check`，一帝一诏）。
- **民生一行**：`rice_price_text`（米价四档）/`MINYAO_BY_BAND`+`minyao_text`
  （丰平苦乱四档民谚）/`livelihood_summary_text`——国祚 tab 度支史笔之侧。
- **妃嫔位号**：`CONSORT_TITLE_POOL`/`consort_title_display`/
  `consorts_panel_text`（椒房格以宠为序）+ `consort_promote_text`/
  `consort_birth_promote_text`/`consort_cool_text`/`consort_rivalry_text`
  （晋位/母以子贵/失宠/妒争之笔）——账在 `state.consorts`，见 24-harem。
- **丹书铁券**：`roll_tiequan`（世券二至三死、流券一死）、
  `tiequan_note`、`jue_strip_note`（「券虽在而法不可贷」）——
  授爵即授券、削爵夺券，见 28-nobility。
- **宫殿**：`PALACE_POOL`/`PALACE_LEISURE_POOL` + `{宫}` 槽位——
  大兴土木纪事营建有名（「营建豹房」），耽于逸乐之主专属别苑之目。

## 12. 五期增补（V1.95，界面与仪式之风味）

- **国号释义**：`GUOHAO_GLOSS` + `guohao_meaning(name)`——开始页取义行与
  定鼎序幕取用（「取『明』重明照世，日月丽天之义」）。
- **考绩四等**：`KAOJI_LABELS` + `kaoji_band`（卓异≥12／称职≥4／平常≥−2／下考）
  + `kaoji_detail_text(merit, label)`——四表考绩格与四详情弹窗
  （政绩/军功/贤否各从其名，裸数转悬浮）。
- **开国故事**：`FOUNDING_ORIGINS`（布衣/将门/世吏/豪强）+ `FOUNDING_ORIGIN_TEXT`
  + `roll_founding_origin()`（gamestart 掷定）+ `founding_prologue_paragraphs(...)`
  （定鼎序幕四段：出身起兵→定鼎建元缀国号年号取义→宗庙纲纪→尊号大封）。
- **国史凡例**：`SHIFAN_ZHI_NOTES`/`SHIFAN_BIAO_NOTES` +
  `guoshi_fanli_text(dynasty, benji, zhi, biao, liezhuan, total)`——
  终局第四签主段（志表之目因事开列，卷数自实况计出）。
- **交游互评**：`JIAOYOU_JIBES` + `jiaoyou_jibe(rival)`——政敌一讥
  （详情弹窗交游行末笔；同年/座主/党籍拼装在 app `_jiaoyou_label`）。
