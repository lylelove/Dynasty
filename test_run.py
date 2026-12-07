import sys
import math
import random
from PySide6.QtWidgets import QApplication
from main import DynastyApp


def assert_court_entry_contract(window):
    # 无统一 42 岁上限：年龄上界由授职时年龄减该职最低资历决定。
    for m in window.ministers:
        assert m.entry_year <= m.post_since_year <= window.year, "初仕/授职年序异常"
        need = window._min_career_before_post(m.post)
        entry_age = m.entry_year - m.birth_year
        assert 18 <= entry_age <= m.post_since_year - m.birth_year - need, \
            f"{m.name} 初仕年龄/授职资历异常: age={entry_age}, need={need}"


TRANSFER_IDENTITY_FIELDS = ("personality", "zi", "nickname", "hao")


def assert_transfer_identity_contract(before, after):
    """A transfer changes the office object, not lifetime identity traits."""
    for field in TRANSFER_IDENTITY_FIELDS:
        assert getattr(after, field) == before[field], f"转任丢失终身属性: {field}"


def assert_career_tail_contract(terms, entry_year, office_start_year, allowed_gaps=()):
    """Require a complete backfilled tail; only explicitly attributed gaps pass."""
    assert terms, "有初仕与现任间隔的官员必须有履历"
    ordered = sorted(terms, key=lambda rec: rec["start_year"])
    assert ordered[0]["start_year"] == entry_year, "履历未从初仕年起"
    for rec in ordered:
        assert rec["start_year"] < rec["end_year"], f"履历任期为空/倒置: {rec}"
    for previous, following in zip(ordered, ordered[1:]):
        gap = (previous["end_year"], following["start_year"], previous.get("exit", ""))
        assert previous["end_year"] == following["start_year"] or gap in set(allowed_gaps), \
            f"履历出现无归因空洞: {gap}"
    assert ordered[-1]["end_year"] == office_start_year, \
        f"履历尾段未接现职: {ordered[-1]} -> {office_start_year}"


def assert_scholar_qualification_contract(window, scholars, waiting_status,
                                         appointed_status, aged_out_status,
                                         dead_status, aged_out_age):
    """Waiting age is current; appointment age is reconstructed from its first real term."""
    for scholar in scholars:
        if scholar.status == waiting_status:
            actual_age = window.year - scholar.birth_year
            assert scholar.is_alive and scholar.age == actual_age, \
                f"候铨年龄缓存失真: {scholar.name}"
            assert actual_age <= aged_out_age, f"候铨池存在超龄者: {scholar.name}"
            assert actual_age < scholar.death_age, f"候铨池存在到寿者: {scholar.name}"
        elif scholar.status == appointed_status:
            person = window.resolve_official_anywhere(scholar.id)
            assert person is not None, f"释褐进士无当前身份: {scholar.name}"
            ids = set(getattr(person, "person_ids", {person.id}))
            office_starts = [
                record["start_year"]
                for history in (window.post_history, window.local_post_history)
                for records in history.values()
                for record in records
                if record.get("mid") in ids
            ]
            assert office_starts, f"释褐进士无授官任期可核: {scholar.name}"
            appointment_age = min(office_starts) - scholar.birth_year
            assert 18 <= appointment_age <= aged_out_age, \
                f"释褐时年龄超限: {scholar.name} age={appointment_age}"
            assert appointment_age < scholar.death_age, \
                f"到寿进士仍被授官: {scholar.name}"
        elif scholar.status == aged_out_status:
            assert scholar.age > aged_out_age, f"未超龄却列老于候选: {scholar.name}"
        elif scholar.status == dead_status:
            assert not scholar.is_alive and scholar.age >= scholar.death_age, \
                f"卒者年龄/状态不符: {scholar.name}"


def assert_jue_founder_distribution(founder_records, rank_names):
    from collections import Counter

    counts = Counter(record["rank"] for record in founder_records)
    expected = {rank: count for rank, count in rank_names.items()}
    assert counts == expected, f"开国爵位分布错误: {counts} != {expected}"


def assert_jue_expense_delta(with_jue, without_jue, expected_stipend):
    assert math.isclose(with_jue - without_jue, expected_stipend,
                        rel_tol=0.0, abs_tol=0.05), \
        f"爵禄岁出差额错误: {with_jue} - {without_jue} != {expected_stipend}"


def assert_military_jue_fiscal_contract(window, expected_stipend):
    ranks = {official.id: official.jue_rank for official in window.military_officials}
    pending_war = getattr(window, "_war_cost_this_year", 0.0)
    try:
        # Hold every non-jue input fixed; the second real calculation removes only
        # living holders' ranks, so the expense delta has a narrow oracle.
        window._war_cost_this_year = 0.0
        with_jue = window._fiscal_expense()
        for official in window.military_officials:
            if official.is_alive:
                official.jue_rank = 0
        without_jue = window._fiscal_expense()
        assert_jue_expense_delta(with_jue, without_jue, expected_stipend)
    finally:
        for official in window.military_officials:
            if official.id in ranks:
                official.jue_rank = ranks[official.id]
        window._war_cost_this_year = pending_war


def assert_military_jue_lineage(window, holders):
    for holder in holders:
        if not holder.jue_hereditary:
            continue
        records = window.get_military_jue_history(holder.id)
        assert records and records[0]["start_year"] == 0, \
            f"世袭爵未溯至开国: {holder.name}"
        for previous, following in zip(records, records[1:]):
            if previous.get("end_reason") == "卒，子袭":
                assert previous["end_year"] is not None \
                    and following["start_year"] == previous["end_year"], \
                    f"世袭爵账未闭合承接: {previous} -> {following}"
                assert (following["rank"], following["hao"]) == \
                    (previous["rank"], previous["hao"]), "承袭爵等/爵号改变"
        opened = [record for record in records if record["end_year"] is None]
        assert len(opened) == 1 and (opened[0]["rank"], opened[0]["hao"]) == \
            (holder.jue_rank, holder.jue_hao), f"在世世爵账与持爵人不符: {holder.name}"


def assert_no_criminal_gifts(window):
    rosters = (
        {p.id: p for p in getattr(window, "ministers", [])},
        {p.id: p for p in getattr(window, "local_officials", [])},
        {p.id: p for p in getattr(window, "military_officials", [])},
    )
    histories = (
        getattr(window, "post_history", {}) or {},
        getattr(window, "local_post_history", {}) or {},
        getattr(window, "military_post_history", {}) or {},
    )
    for roster, history in zip(rosters, histories):
        for records in history.values():
            for record in records or []:
                if record.get("exit") in ("赐死", "伏诛"):
                    person = roster.get(record.get("mid"))
                    assert person is not None and not getattr(person, "zengguan", ""), \
                        f"罪死者不得赠官: {record}"


def build_party_chart_if_available(window, chart_type):
    """A legal no-party state has no party-specific chart to draw."""
    if not window.parties:
        return None
    party = window.parties[0]
    return chart_type(
        party.power_history, party.leader_history,
        [event for event in window.party_events if event.get("party_id") == party.id],
        year_fmt=window.format_year_era,
    )


# A28c-F5: relational oracles, also AST-loaded by the bounded table-driven
# tests/test_a28c_f5_contracts.py (never import this legacy long-running CLI).
def a28c_terminal_snapshot(window):
    """Freeze authoritative terminal ledgers, including nested model state."""
    from copy import deepcopy

    def plain(value):
        if isinstance(value, dict):
            return {key: plain(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [plain(item) for item in value]
        if isinstance(value, set):
            return sorted(plain(item) for item in value)
        return plain(vars(value)) if hasattr(value, "__dict__") else value

    fields = (
        "year", "dynasty_age", "ongame", "dynasty_die", "dynasty_hp",
        "dynasty_fall_reason", "dynasty_st", "emperor_id", "emperor",
        "current_emperor_pid", "next_emperor_pid", "emperor_hp", "emperor_die",
        "treasury", "last_fiscal_income", "last_fiscal_expense", "last_fiscal_net",
        "_war_cost_this_year", "_fiscal_year_open", "dims", "dims_year_start",
        "event_happened", "dynasty_hp_history", "listjson", "people",
        "rebels", "steppe_strength", "steppe_khan", "steppe_heqin_khan",
        "steppe_heqin_year", "heqin_last_year", "wokou_active",
        "court_posts", "post_history", "local_posts", "local_post_history",
        "military_posts", "military_post_history", "ministers", "local_officials",
        "military_officials", "eunuchs", "eunuch_posts", "scholars", "parties",
    )
    return deepcopy({name: plain(getattr(window, name, None)) for name in fields})


def assert_a28c_fiscal_contract(window, income, expense, treasury):
    for field, expected in (
        ("last_fiscal_income", income), ("last_fiscal_expense", expense),
        ("last_fiscal_net", round(income - expense, 1)), ("treasury", treasury),
        ("_war_cost_this_year", 0.0),
    ):
        assert math.isclose(getattr(window, field), expected, rel_tol=0, abs_tol=1e-9), \
            f"当岁财政跨账不一致: {field} != {expected}"
    assert window._fiscal_year_open is False, "年度结账后仍开放"
    expected_caifu = max(0.0, min(100.0, 20.0 + window.treasury / 8.0))
    assert math.isclose(window.get_dim("财赋"), expected_caifu, abs_tol=0.01), \
        "终局/结账财赋未映射最终国库"


def assert_a28c_war_contract(window, expected_rebels, expected_flags):
    actual = [(r.id, r.status, r.strength, r.end_year) for r in window.rebels]
    assert actual == expected_rebels, f"战争转移关系错误: {actual} != {expected_rebels}"
    for rebel in window.rebels:
        if rebel.status == "猖獗":
            assert rebel.strength > 0, "活跃股兵势必须为正"
    for field, expected in expected_flags.items():
        assert getattr(window, field) == expected, f"战争终止旗标错误: {field}"


def assert_a28c_terminal_contract(window, reason, identity, displayed):
    pid, name, emperor_id = identity
    assert window.dynasty_die and not window.ongame
    assert window.dynasty_fall_reason == reason and window.dynasty_hp == 0
    point = window.dynasty_hp_history[-1]
    assert (point["year"], point["hp"], point["emperor_id"]) == \
        (window.year, window.dynasty_hp, emperor_id), "终局与最后史点口径不一致"
    assert len(window.listjson) == 1, "末帝重复或漏记"
    record = window.listjson[-1]
    assert (record["pid"], record["name"], record["id"]) == identity, "末帝身份串账"
    person = next(p for p in window.people if p.id == pid)
    assert person.name == name and not person.is_alive and person.hp == 0
    assert person.death_year == window.year
    assert "史臣曰" in window.event_happened[-1]["event"], "终论不是末笔"
    assert window.event_happened[-1]["emperor_id"] == emperor_id
    assert a28c_terminal_snapshot(window) == displayed, "终局展示后仍改写必要账目"


def assert_a28c_heqin_contract(window, woman, expected_rank, title_name,
                               expected_marriage, expected_stipend):
    assert woman.female_rank == expected_rank, "和亲授封结果错误"
    label = {1: "公主", 2: "郡主", 3: "县主"}[expected_rank]
    assert (woman.title_name, woman.title) == (title_name, title_name + label)
    assert woman.married == expected_marriage
    assert woman.title_rank == 0 and not woman.has_title
    if expected_marriage:
        assert window.steppe_heqin_khan == expected_marriage
        assert window.steppe_heqin_year == window.heqin_last_year == 61
    assert math.isclose(window._clan_stipend_total, expected_stipend, abs_tol=1e-9), \
        "次年女封岁禄未按公主 0.6 入账"


def assert_official_ledgers(window):
    """全量身份、现任开放任期与同年调任合同，不以能否解析为检查前提。"""
    from dynasty.mixins.court import ALL_POSTS

    roster = window.ministers + window.local_officials
    identities = set()
    for person in roster:
        ids = set(person.person_ids)
        assert person.id in ids and not identities.intersection(ids), "人物身份账冲突"
        identities.update(ids)
        assert all(window.resolve_official_anywhere(i) is person for i in ids), \
            "人物身份账反查不一致"
    local_keys = set(window._local_post_keys())
    for seats, history, expected, lookup in (
        (window.court_posts, window.post_history, set(ALL_POSTS), window.get_post_holder),
        (window.local_posts, window.local_post_history, local_keys,
         lambda key: window.get_post_official(*key)),
    ):
        assert set(seats) == expected and set(history) == expected, "席位/任期账缺键"
        for key in expected:
            holder = lookup(key)
            assert holder is not None and holder.is_alive and not holder.retired, \
                f"{key} 现任人物不存在或非在任"
            records = history[key]
            assert records, f"{key} 缺任期"
            for rec in records:
                assert window.resolve_official_anywhere(rec.get("mid")) is not None, \
                    f"{key} 历任人物消失: {rec.get('mid')}"
                end = rec["end_year"]
                assert rec["start_year"] <= (window.year if end is None else end) <= window.year, \
                    f"{key} 任期年序异常"
            opened = [r for r in records if r["end_year"] is None]
            assert len(opened) == 1, f"{key} 现任须恰有一条开放任期"
            assert opened[0]["mid"] == holder.id \
                and opened[0]["start_year"] == holder.post_since_year, \
                f"{key} 开放任期不匹配现任"
    seated = set(window.local_posts.values())
    for key, records in window.local_post_history.items():
        for rec in records:
            current = window.resolve_official_anywhere(rec["mid"])
            assert current is not None, f"历任人物消失: {rec['mid']}"
            if rec.get("exit") == "升迁" and hasattr(current, "province") \
                    and current.is_alive and not current.retired:
                assert current.id in seated or current.awaiting_court, "升迁者未入朝/候擢/外补"
            if rec.get("exit") == "调任":
                assert rec["end_year"] is not None, "调任必须闭合旧任期"
                arrivals = [
                    (k, r) for k, terms in window.local_post_history.items() for r in terms
                    if r is not rec and r["mid"] == rec["mid"]
                    and r["start_year"] == rec["end_year"]
                    and k[0] != key[0] and k[1] == key[1]
                ]
                assert arrivals, f"{rec['name']} 调任须同年出省同职承接"


def assert_military_seats(window):
    from dynasty.mixins.military import military_seat_keys, MILITARY_POST_PINJI

    # 独立制度预期，不从生产列表拼回其自身；防枚举与消费者共同漏掉新席。
    expected = {(c, p, 0) for c in ("中军", "左军", "右军", "前军", "后军")
                for p in ("左都督", "都督同知", "都督佥事")}
    expected.update((s, "总兵官", 0) for s in
                    ("辽东", "宣府", "大同", "延绥", "宁夏", "甘肃", "蓟州", "山西", "固原"))
    expected.update((s, "都指挥使", 0) for s in
                    ("浙江", "江西", "湖广", "福建", "山东", "河南", "陕西", "四川"))
    expected.update({("京营", "提督", 0), ("南京", "守备", 0),
                     ("锦衣卫", "指挥使", 0), ("锦衣卫", "镇抚使", 0)})
    keys = military_seat_keys()
    assert len(keys) == len(set(keys)) == 36 and set(keys) == expected, "武官制度须为完整 36 席"
    assert set(window.military_posts) == expected, "武官席位映射缺键"
    floors = {"左都督": (5, 18), "都督同知": (4, 16), "都督佥事": (4, 13),
              "总兵官": (3, 12), "都指挥使": (4, 14), "指挥使": (4, 16),
              "镇抚使": (3, 12), "提督": (4, 16), "守备": (4, 13)}
    assert set(floors) <= set(MILITARY_POST_PINJI), "military pinji table incomplete"
    for key in keys:
        w = window.get_military_post_official(*key)
        assert w is not None and w.is_alive and not w.retired, f"{key} should be filled"
        ability, service = floors[key[1]]
        assert w.ability >= ability, f"{key} 武略不足"
        assert window.year - w.entry_year >= service, f"{key} 行伍年数不足"


def assert_startup_contract(window, expected_names):
    assert window.year == window.dynasty_age == 0, "开局须为第 0 年"
    assert window.ongame and not window.dynasty_die, "开局须在进行中"
    assert (window.dynasty, window.emperor, window.yearNumber) == expected_names, "开局输入未落库"
    assert window.get_person_by_id(window.current_emperor_pid) is not None, "开国帝身份缺失"
    assert len(window.dynasty_hp_history) == 1 \
        and window.dynasty_hp_history[0]["year"] == 0, "开局须立即记国运"
    assert_court_entry_contract(window)
    assert_official_ledgers(window)
    assert_military_seats(window)


def run_to_terminal(window, safety_limit, seed):
    assert safety_limit > 0 and window.ongame and not window.dynasty_die, "须从未终局开始"
    for _ in range(safety_limit):
        before = window.year
        window.gamemin()
        assert window.year == before + 1, f"年度未推进: seed={seed}, year={before}"
        if not window.ongame:
            assert window.dynasty_die and window.dynasty_hp == 0, "停局却未亡国"
            assert window.dynasty_fall_reason in {"天命", "绝嗣", "民变", "边衅"}, "终局缘由缺失"
            assert window.dynasty_hp_history[-1]["year"] == window.year \
                and window.dynasty_hp_history[-1]["hp"] == 0, "终局未记史"
            return
        assert not window.dynasty_die, "未终局状态矛盾"
        assert window.dynasty_hp_history[-1]["year"] == window.year, "年度未记史"
    assert False, f"安全上限未终局: limit={safety_limit}, seed={seed}, year={window.year}"


# 频率不是单局不变量；分支概率由 tests/test_a28a_contracts.py 的定点样本检查。
SMOKE_SEED = 20261201
random.seed(SMOKE_SEED)
app = QApplication(sys.argv)
window = DynastyApp()

# Stub out the blocking end-game dialog so this can run headless.
window.show_end_game_dialog = lambda: None
# 定鼎序幕同为阻塞弹窗（新开局一现），一并打桩
window.show_founding_prologue = lambda: None

window.dynasty_input.setText("唐")
window.emperor_input.setText("李世民")
window.year_number_input.setText("贞观")
window.start_game_from_ui()

# 开局快照不得被年度补员治愈；安全上限不是成功终止。
assert_startup_contract(window, ("唐", "李世民", "贞观"))
run_to_terminal(window, safety_limit=5000, seed=SMOKE_SEED)

# Spot-check: chronicle rows carry emperor honorific when present
events = [e for e in window.event_happened[1:] if e.get("event")]
assert events, "expected chronicle events"
assert any(e.get("emperor") for e in events), "chronicle should record emperor (尊号)"

# 朝廷：26 职常满、首辅有更替记录、纪事含拜相
from dynasty.mixins.court import (
    ALL_POSTS, POST_SHOUFU, POST_CIFU, QUNFU_POSTS, SIX_MINISTRIES,
    JIUQING_EXTRA_POSTS, QINGYI_POOL, POST_PINJI,
)
assert window.court_posts, "court should be initialized"
holders = [window.get_post_holder(p) for p in ALL_POSTS]
assert all(m is not None for m in holders), "all 26 court posts should be filled"
assert all(m.is_alive and not m.retired for m in holders), "post holders should be active"
assert window.shoufu_history, "shoufu history should be recorded"
assert any("首辅" in e.get("event", "") for e in events), "chronicle should record 首辅 events"
assert all(m.name[0] != window.emperor_firstname for m in window.ministers), \
    "ministers should not share the imperial surname"
# 品级表覆盖全部官职
assert all(p in POST_PINJI for p in ALL_POSTS), \
    f"missing pinji for {[p for p in ALL_POSTS if p not in POST_PINJI]}"

# 仕途资历：阁臣/尚书/九卿/卿贰不得「刚入仕」；初仕早于（或等于）现职，仕途年数达标
assert_court_entry_contract(window)
# 现任者仕途年数达标——绝无「本任尚书、入仕 0 年」
for post in ALL_POSTS:
    m = window.get_post_holder(post)
    assert (window.year - m.entry_year) >= window._min_career_before_post(post), \
        f"{post} holder career years = {window.year - m.entry_year}"
# 高位能力门槛
shoufu = window.get_post_holder(POST_SHOUFU)
assert shoufu.ability >= 6, f"首辅 ability {shoufu.ability} < 6"
for post in [POST_CIFU] + QUNFU_POSTS:
    m = window.get_post_holder(post)
    assert m.ability >= 5, f"{post} ability {m.ability} < 5"
for post in JIUQING_EXTRA_POSTS + QINGYI_POOL:
    m = window.get_post_holder(post)
    assert m.ability >= 3, f"{post} ability {m.ability} < 3"
# 阁臣皆有殿阁名号；三公三孤加衔只在受衔者身上出现（公孤例兼宫衔）
for post in [POST_SHOUFU, POST_CIFU] + QUNFU_POSTS:
    m = window.get_post_holder(post)
    assert getattr(m, "dianGe", ""), f"{post} holder should carry a 殿阁 name"
KNOWN_JIAXIAN = {"太师", "太傅", "太保", "少师", "少傅", "少保"}
import re
JIAXIAN_RE = re.compile(r"^[太少][师傅保]兼太子太[师傅保]$")
for m in window.ministers:
    if getattr(m, "jiaxian", ""):
        assert m.jiaxian in KNOWN_JIAXIAN or JIAXIAN_RE.match(m.jiaxian), \
            f"unknown jiaxian {m.jiaxian}"
    if m.is_alive:
        assert not getattr(m, "zengguan", ""), "living ministers should have no 赠官"
    if getattr(m, "zengguan", ""):
        assert not m.is_alive and m.zengguan in KNOWN_JIAXIAN
# 同年级联升迁的 0 年中间职不应残留
for p in ALL_POSTS:
    for rec in window.post_history[p]:
        if rec["exit"] == "升迁" and rec["end_year"] is not None:
            assert rec["end_year"] > rec["start_year"], \
                f"zero-year 升迁 residual in {p}: {rec}"

# 朝臣寿数与致仕：终年必须晚于就任之年；致仕者也会终老（不能长生不死）
assert all(m.death_age > (m.entry_year - m.birth_year) for m in window.ministers), \
    "minister death_age should exceed entry age"
retired_alive_over = [
    m for m in window.ministers
    if m.retired and m.is_alive and (window.year - m.birth_year) >= m.death_age
]
assert not retired_alive_over, "retired ministers past their death_age should be dead"

# 死后多有谥号（伏诛/赐死不谥；获罪罢黜者亦多不谥）
from dynasty.mixins.court import EXIT_LABELS, EXIT_NO_SHIHAO
dead = [m for m in window.ministers if not m.is_alive]
assert dead, "expected some deceased ministers after a full run"
for m in dead:
    career_exits = {
        r.get("exit")
        for r in window.get_minister_career(m.id)
        if r.get("exit")
    }
    if career_exits & EXIT_NO_SHIHAO:
        continue
    if getattr(m, "disgraced", False):
        continue  # 罪废之臣身后多不获谥
    assert m.shihao, f"{m.name} deceased without 谥号 (exits={career_exits})"
alive_with_shihao = [m for m in window.ministers if m.is_alive and m.shihao]
assert not alive_with_shihao, "living ministers should not yet have 谥号"

# 单局仅查去职码值；多样性在独立测试中逐分支确定性覆盖。
all_exits = []
for p in ALL_POSTS:
    for rec in window.post_history[p]:
        if rec.get("exit"):
            all_exits.append(rec["exit"])
assert all_exits, "expected some closed terms with exit reasons"
exit_set = set(all_exits)
# 码值均在已知表内
unknown = exit_set - set(EXIT_LABELS.keys())
assert not unknown, f"unknown exit codes: {unknown}"

# 各职历任账：11 职皆有记录；shoufu_history 与 post_history["首辅"] 同一列表
assert hasattr(window, "post_history") and window.post_history, "post_history required"
assert all(p in window.post_history for p in ALL_POSTS), "every post should have a history list"
assert all(len(window.post_history[p]) >= 1 for p in ALL_POSTS), \
    "every post should have at least one term recorded"
assert window.shoufu_history is window.post_history["首辅"], \
    "shoufu_history should alias post_history['首辅']"

# 首辅任期记录闭合：除最后在任者外，均应有 end_year
open_terms = [rec for rec in window.shoufu_history if rec["end_year"] is None]
assert len(open_terms) <= 1, "at most one shoufu term should be open"
assert all(rec.get("mid") for rec in window.shoufu_history), \
    "shoufu records should carry minister id"
# 非首辅职亦应正确闭合（在职者至多一任未闭）
for p in ALL_POSTS:
    open_p = [r for r in window.post_history[p] if r["end_year"] is None]
    assert len(open_p) <= 1, f"at most one open term for {p}"

# 朝堂↔地方通道：升迁贬谪共享 ID 池、身份引用一致、贬谪官员就任地方
mid_set = {m.id for m in window.ministers}
oid_set = {o.id for o in window.local_officials}
assert not (mid_set & oid_set), "minister/local ids must not collide (shared counter)"
# 每个由地方升入朝堂的朝臣，须有 from_local_official_id 且来源不在地方簿
for m in window.ministers:
    if m.from_local_official_id is not None:
        assert m.from_local_official_id not in oid_set, \
            "promoted official's source id should not be a live local id"
# 被贬谪出守者：地方簿中必有对应 from_minister_id 引用
for o in window.local_officials:
    if o.from_minister_id is not None:
        assert o.from_minister_id not in mid_set, \
            "demoted official's source id should not be a live minister id"

# 地方官：5 总督 + 两京一十三省各席常满（两京不设藩臬）、知府必系具体府名、
# 避国姓、资历达标、谥号合理
from dynasty.mixins.local_gov import (
    REGIONS, PROVINCES, CAPITAL_REGIONS, ZONGDU_AREAS, POST_ZONGDU, POST_XUNFU,
    POST_BUZHENGSHI, POST_ANCHASHI, POST_ZHIFU, POST_FUYIN, REGION_FU, CAPITAL_FU,
    region_seats, fu_post, LOCAL_POST_PINJI, LOCAL_EXIT_LABELS,
)
assert window.local_posts, "local government should be initialized"
assert REGIONS == CAPITAL_REGIONS + PROVINCES and len(PROVINCES) == 13, \
    "两京一十三省：政区表应为 2 直隶 + 13 省"
filled_local = 0
for area in ZONGDU_AREAS:
    o = window.get_post_official(area, POST_ZONGDU, 0)
    assert o is not None and o.is_alive and not o.retired, \
        f"总督{area} should be filled"
    assert o.ability >= 5, f"总督{area} ability {o.ability} < 5"
    assert (window.year - o.entry_year) >= 20, f"总督{area}仕途年数不足"
    filled_local += 1
for region in REGIONS:
    posts_seen = {post for post, _ in region_seats(region)}
    if region in PROVINCES:
        assert POST_BUZHENGSHI in posts_seen and POST_ANCHASHI in posts_seen, \
            f"{region} 十三省应设布政使/按察使"
    else:
        assert POST_BUZHENGSHI not in posts_seen and POST_ANCHASHI not in posts_seen, \
            f"{region} 两京直隶不应设藩臬"
    for post, seat in region_seats(region):
        o = window.get_post_official(region, post, seat)
        assert o is not None and o.is_alive and not o.retired, \
            f"{region}{post}{seat} should be filled"
        if post in (POST_ZHIFU, POST_FUYIN):
            assert isinstance(seat, str) and seat in REGION_FU[region], \
                f"{region} 守臣席位须系该政区具体府名: {seat}"
            assert o.prefecture == seat, \
                f"{region}{seat} 守臣府名不符: {o.prefecture}"
        filled_local += 1
    # 各府恰一席；京府为府尹，余府为知府
    fu_posts = {fu: fu_post(fu) for fu in REGION_FU[region]}
    for fu, post in fu_posts.items():
        assert (region, post, fu) in window.local_posts, f"{region}{fu} 席位缺失"
    assert len(fu_posts) == len(REGION_FU[region])
assert filled_local == len(ZONGDU_AREAS) + sum(
    len(region_seats(r)) for r in REGIONS
), "all local seats should be filled"
assert all(o.name[0] != window.emperor_firstname for o in window.local_officials), \
    "local officials should not share the imperial surname"
for post in (POST_ZONGDU, POST_XUNFU, POST_BUZHENGSHI, POST_ANCHASHI,
             POST_FUYIN, POST_ZHIFU):
    assert post in LOCAL_POST_PINJI, f"local pinji table incomplete: {post}"
# 同一政区内府名唯一（跨政区同名府史实并存，如南京/广西各有太平府）；
# 两京首府为京府（府尹）
for r, fus in REGION_FU.items():
    assert len(fus) == len(set(fus)), f"{r} 内府名重复"
assert {REGION_FU[r][0] for r in CAPITAL_REGIONS} == CAPITAL_FU, \
    "京府应为两京首府"
for o in window.local_officials:
    assert o.entry_year <= o.post_since_year, "初仕不得晚于现职就任"
    entry_age = o.entry_year - o.birth_year
    assert 18 <= entry_age <= 42, f"{o.name} 初仕年龄异常: {entry_age}"
    if o.post in (POST_ZHIFU, POST_FUYIN):
        assert o.prefecture, "知府/府尹必系具体府名"
    else:
        assert not o.prefecture, "藩臬巡抚不系府名"
# 现任者仕途年数达标（巡抚≥18、布政使≥15、按察使/府尹≥13、知府≥12）
for region in REGIONS:
    for post, seat in region_seats(region):
        o = window.get_post_official(region, post, seat)
        need = window._min_career_before_local_post(post)
        assert (window.year - o.entry_year) >= need, \
            f"{region}{post}仕途年数不足（需 {need}）"
# 身后谥号：在世者无谥，卒于任者有谥
alive_local_shihao = [o for o in window.local_officials if o.is_alive and o.shihao]
assert not alive_local_shihao, "living local officials should not yet have 谥号"
# 去职原因多样，码值已知
local_exits = []
for key, recs in window.local_post_history.items():
    for rec in recs:
        if rec.get("exit"):
            local_exits.append(rec["exit"])
assert local_exits, "expected some closed local terms"
unknown_local = set(local_exits) - set(LOCAL_EXIT_LABELS.keys())
assert not unknown_local, f"unknown local exit codes: {unknown_local}"

# 候擢池：征诣阙下者不得同时占据地方席位；池内不得有已故/致仕者
seated_ids = {oid for oid in window.local_posts.values() if oid is not None}
awaiting = [o for o in window.local_officials if getattr(o, "awaiting_court", False)]
for o in awaiting:
    assert o.id not in seated_ids, f"awaiting official {o.name} still holds a seat"
    assert o.is_alive and not o.retired, f"awaiting official {o.name} should be active"
# 「升迁」离任者若未入朝，则应在候擢池或已出池（卒/致仕/外补再任），不可凭空消失
awaiting_ids = {o.id for o in awaiting}
for key, recs in window.local_post_history.items():
    for rec in recs:
        if rec.get("exit") != "升迁":
            continue
        rid = rec.get("mid")
        if rid in awaiting_ids:
            continue
        # 已出池：须已卒/致仕，或外补后重新在任（跨系统者由 person_ids 反查）
        cur = window.resolve_official_anywhere(rid)
        assert cur is not None, f"promoted-away official {rec['name']} vanished without a trace"
        if hasattr(cur, "province") and cur.is_alive and not cur.retired:
            assert cur.id in seated_ids, \
                f"promoted-away official {rec['name']} vanished without a trace"

# 「调任」离任者须真调他省同职：历任账中必有紧随其后的新任期（出省且不变职）
for key, recs in window.local_post_history.items():
    for rec in recs:
        if rec.get("exit") != "调任":
            continue
        rid = rec.get("mid")
        successors = [
            (k2, r2)
            for k2, recs2 in window.local_post_history.items()
            for r2 in recs2
            if r2 is not rec and r2.get("mid") == rid
            and rec["end_year"] is not None and r2["start_year"] == rec["end_year"]
        ]
        assert successors, \
            f"transferred official {rec['name']} never arrived anywhere"
        k2, _r2 = min(successors, key=lambda kr: (kr[1]["start_year"], kr[0]))
        assert k2[0] != key[0], f"{rec['name']} 调任未出省（{key} -> {k2}）"
        assert k2[1] == key[1], f"{rec['name']} 调任变了官职（{key} -> {k2}）"

assert_official_ledgers(window)

# 科第渐盛：有科第出身者初仕年必为某科之年；开国之初荐举为主，
# 王朝中后期入仕的文官大多有科第出身（散进士回溯，见 exam.py）
session_years = {s["year"] for s in window.exam_sessions}
for p in window.ministers + window.local_officials:
    if getattr(p, "exam_origin", ""):
        assert p.entry_year in session_years, \
            f"{p.name} 科第出身而初仕年非科年: {p.entry_year}"
# 不对单局科第比例设硬阈值；独立测试固定随机输入覆盖早/晚期概率边界。

# 武官：现行 36 席；权威枚举须与独立制度预期一致。
from dynasty.mixins.military import (
    BORDER_STATIONS, DUDU_COURTS, DUZHUI_PROVINCES, JINYIWEI_STATION,
    POST_ZONGBING, POST_ZUODUDU, POST_DUDUTONGZHI, POST_DUZHIHUISHI,
    POST_JINYIWEI, MILITARY_POST_PINJI,
    MILITARY_EXIT_LABELS, WU_SHIHAO_TOP, WU_SHIHAO_COMMON, WU_SHIHAO_MODEST,
)
assert_military_seats(window)
assert all(w.name[0] != window.emperor_firstname for w in window.military_officials), \
    "military officials should not share the imperial surname"
# 武官 ID 与文官共用计数器，不得冲突
wid_set = {w.id for w in window.military_officials}
assert not (wid_set & mid_set) and not (wid_set & oid_set), \
    "military ids must not collide with civil ids (shared counter)"
# 在世者无谥；非罪死者皆有谥（降用/伏诛/赐死不谥）
alive_wu_shihao = [w for w in window.military_officials if w.is_alive and w.shihao]
assert not alive_wu_shihao, "living military officials should not yet have 谥号"
known_wu_shihao = set(WU_SHIHAO_TOP + WU_SHIHAO_COMMON + WU_SHIHAO_MODEST)
for w in window.military_officials:
    if not w.is_alive and w.shihao:
        assert w.shihao in known_wu_shihao, f"unknown military shihao: {w.shihao}"
# 去向码值已知；战殁/升迁等专有码在表内
wu_exits = []
for key, recs in window.military_post_history.items():
    for rec in recs:
        if rec.get("exit"):
            wu_exits.append(rec["exit"])
unknown_wu = set(wu_exits) - set(MILITARY_EXIT_LABELS.keys())
assert not unknown_wu, f"unknown military exit codes: {unknown_wu}"
# 战殁者必有谥（力战殉国例得美谥）
for key, recs in window.military_post_history.items():
    for rec in recs:
        if rec.get("exit") == "战殁":
            person = window.resolve_official_anywhere(rec.get("mid"))
            assert person is not None and person.shihao, \
                f"战殁将领 {rec['name']} 应有追谥"

# 功臣封爵：开国大封、封爵账完整、爵等上限、在世爵号不重、爵禄入度支
from dynasty.mixins.nobility import (
    JUE_RANK_NAMES, JUE_CAP, JUE_STIPEND_BY_RANK, military_jue_display,
)
assert window.military_jue_history, "封爵账应有记录（开国大封）"
founder_recs = [r for r in window.military_jue_history if r["start_year"] == 0]
assert len(founder_recs) == 12, f"开国应封 12 员（公3侯5伯4），实为 {len(founder_recs)}"
from dynasty.mixins.nobility import JUE_FOUNDER_COUNTS
assert_jue_founder_distribution(founder_recs, JUE_FOUNDER_COUNTS)
for rec in window.military_jue_history:
    assert rec["rank"] in JUE_RANK_NAMES and rec["hao"], f"封爵账字段异常: {rec}"
    assert rec["end_year"] is None or rec["end_year"] >= rec["start_year"], \
        f"封爵账年序倒置: {rec}"
    assert window.get_military_by_id(rec["mid"]) is not None, \
        f"封爵账 mid {rec['mid']} 无法反查"
alive_jue = window.alive_jue_holders()
assert alive_jue, "长局应有在世勋臣"
from collections import Counter as _Counter
_jue_cnt = _Counter(w.jue_rank for w in alive_jue)
for _r, _cap in JUE_CAP.items():
    assert _jue_cnt.get(_r, 0) <= _cap, f"爵等 {_r} 超上限（{_jue_cnt.get(_r, 0)} > {_cap}）"
_jue_haos = [w.jue_hao for w in alive_jue]
assert len(_jue_haos) == len(set(_jue_haos)), "在世勋臣爵号重复"
for w in alive_jue:
    assert military_jue_display(w).endswith(JUE_RANK_NAMES[w.jue_rank]), \
        f"爵名拼接异常: {military_jue_display(w)}"
    # 世袭者皆开国血脉（首封之年为开局年）；流爵不传袭
    assert isinstance(w.jue_hereditary, bool)
assert_military_jue_lineage(window, alive_jue)
# 爵谥并载：身后闭账者谥入封爵账；勋臣之谥从优（不获次等谥）；爵谥合称成式
from dynasty.mixins.nobility import military_jue_title_display
for rec in window.military_jue_history:
    if rec.get("end_reason") in ("卒", "卒，子袭", "追封"):
        _w = window.get_military_by_id(rec["mid"])
        assert rec.get("shihao") == (_w.shihao if _w else ""), \
            f"封爵账未并谥入账: {rec}"
for w in window.military_officials:
    if w.jue_rank and not w.is_alive and w.shihao:
        assert w.shihao in set(WU_SHIHAO_TOP + WU_SHIHAO_COMMON), \
            f"勋臣谥应从优: {w.name} 谥{w.shihao}"
        _merged = military_jue_title_display(w)
        assert w.shihao in _merged and _merged.endswith(JUE_RANK_NAMES[w.jue_rank]), \
            f"爵谥合称异常: {_merged}"
_jue_stipend = sum(
    JUE_STIPEND_BY_RANK.get(w.jue_rank, 0.0)
    for w in window.military_officials if w.is_alive and w.jue_rank
)
assert_military_jue_fiscal_contract(window, _jue_stipend)
assert_no_criminal_gifts(window)
# 武备页 UI：勋臣世爵表与花名册爵位列（离屏构建不崩）
window.update_military_ui()
assert window.jue_table.rowCount() == len(alive_jue), \
    f"勋臣世爵表行数 {window.jue_table.rowCount()} 与在世勋臣 {len(alive_jue)} 不符"
assert window.military_table.columnCount() == 8, "花名册应有爵位列"
# 详情弹窗（含封爵沿革段）与历代勋臣录：exec 打桩防阻塞
from PySide6.QtWidgets import QDialog as _QDialog
_orig_exec = _QDialog.exec
_QDialog.exec = lambda self: 0
try:
    window.show_military_detail_dialog(alive_jue[0].id)
    window.show_jue_history_dialog()
finally:
    _QDialog.exec = _orig_exec

# 内臣：司礼监掌印一、秉笔二、东厂一常满；无谥号；ID 与文武官不冲突
from dynasty.mixins.eunuch import (
    EUNUCH_POSTS, POST_ZHANGYIN, BINGBI_POSTS, POST_DONGCHANG,
    EUNUCH_EXIT_LABELS, min_palace_years,
)
assert window.eunuch_posts, "eunuch system should be initialized"
for post in EUNUCH_POSTS:
    e = window.get_eunuch_post_holder(post)
    assert e is not None and e.is_alive and not e.retired, \
        f"{post} should be filled"
    assert (window.year - e.entry_year) >= min_palace_years(post), \
        f"{post} 入宫年资不足"
zy = window.get_eunuch_post_holder(POST_ZHANGYIN)
assert zy.ability >= 4, f"掌印太监 ability {zy.ability} < 4"
assert all(e.name[0] != window.emperor_firstname for e in window.eunuchs), \
    "eunuchs should not share the imperial surname"
eid_set = {e.id for e in window.eunuchs}
assert not (eid_set & mid_set) and not (eid_set & oid_set) and not (eid_set & wid_set), \
    "eunuch ids must not collide with civil/military ids (shared counter)"
# 内臣身后无谥号（史实：寺人不获文谥）
assert all(not e.shihao if hasattr(e, "shihao") else True for e in window.eunuchs)
# 去向码值已知
eu_exits = []
for post, recs in window.eunuch_post_history.items():
    for rec in recs or []:
        if rec.get("exit"):
            eu_exits.append(rec["exit"])
unknown_eu = set(eu_exits) - set(EUNUCH_EXIT_LABELS.keys())
assert not unknown_eu, f"unknown eunuch exit codes: {unknown_eu}"

# 科举：三年一科、进士避国姓、释褐者初仕=及第之年、候铨池无超龄、ID 不冲突
from dynasty.models import (
    Scholar, SCHOLAR_STATUS_AGED_OUT, SCHOLAR_STATUS_APPOINTED,
    SCHOLAR_STATUS_DEAD, SCHOLAR_STATUS_WAITING,
)
from dynasty.mixins.exam import (
    EXAM_INTERVAL, EXAM_FIRST_YEAR, SCHOLAR_AGED_OUT_AGE,
    exam_ganzhi_label, scholar_rank_display, scholar_waiting_status_display,
)
assert window.exam_sessions, "exam sessions should be recorded"
assert window.scholars, "scholars should be recorded"
# 历科年份：首科在开局次年（year=1），科距不超过三年（恩科只会提前）
prev_year = None
for sess in window.exam_sessions:
    assert sess["year"] >= EXAM_FIRST_YEAR, "first exam should come after founding year"
    assert sess["label"] == exam_ganzhi_label(sess["year"]), "ganzhi label mismatch"
    assert sess["zhuangyuan"] and sess["bangyan"] and sess["tanhua"], "三鼎甲必须齐备"
    assert sess["total"] >= 1 and len(sess["scholar_ids"]) >= 3, "登科录至少含一甲三人"
    if prev_year is not None:
        assert 1 <= sess["year"] - prev_year <= EXAM_INTERVAL, \
            f"exam interval broken: {prev_year} -> {sess['year']}"
    prev_year = sess["year"]
# 进士账：状态合法、避国姓、及第年龄合理、候铨池无超龄者
KNOWN_STATUS = {
    SCHOLAR_STATUS_WAITING, SCHOLAR_STATUS_APPOINTED,
    SCHOLAR_STATUS_AGED_OUT, SCHOLAR_STATUS_DEAD,
}
for s in window.scholars:
    assert s.status in KNOWN_STATUS, f"unknown scholar status: {s.status}"
    assert s.name[0] != window.emperor_firstname, \
        "scholars should not share the imperial surname"
    entry_age = s.exam_year - s.birth_year
    assert 18 <= entry_age <= 42, f"{s.name} 登科年龄异常: {entry_age}"
    assert 1 <= s.tier <= 3 and s.rank >= 1, f"{s.name} 等第/名次异常"
    if s.tier == 1:
        assert 1 <= s.rank <= 3, f"一甲名次应在三鼎甲之内: {s.rank}"
    if s.status == SCHOLAR_STATUS_WAITING:
        assert s.is_alive, f"候铨进士 {s.name} 不应在世标志为否"
        assert (window.year - s.birth_year) <= SCHOLAR_AGED_OUT_AGE, \
            f"候铨池存在超龄者: {s.name}"
    if s.status == SCHOLAR_STATUS_DEAD:
        assert not s.is_alive and s.death_year >= 0, f"{s.name} 卒者标记不一致"
    if s.status == SCHOLAR_STATUS_APPOINTED:
        assert s.appoint_note, f"释褐进士 {s.name} 缺释褐去向"
assert_scholar_qualification_contract(
    window, window.scholars, SCHOLAR_STATUS_WAITING, SCHOLAR_STATUS_APPOINTED,
    SCHOLAR_STATUS_AGED_OUT, SCHOLAR_STATUS_DEAD, SCHOLAR_AGED_OUT_AGE,
)
# 每科一甲恰三人，名次为 1/2/3 且才学定名次（状元 ≥ 榜眼 ≥ 探花）
for sess in window.exam_sessions:
    grads = [window.get_scholar_by_id(sid) for sid in sess["scholar_ids"]]
    grads = [g for g in grads if g is not None]
    tianya = sorted([g for g in grads if g.tier == 1], key=lambda g: g.rank)
    assert len(tianya) == 3, f"{sess['label']} 一甲应恰三人，实为 {len(tianya)}"
    assert [g.rank for g in tianya] == [1, 2, 3]
    assert tianya[0].ability >= tianya[1].ability >= tianya[2].ability, \
        f"{sess['label']} 三鼎甲才学序异常"
    assert sess["zhuangyuan"] == tianya[0].name, "状元姓名与一甲第一名不符"
# 释褐者：初仕=及第之年；跨系统可反查其现任官员对象
appointed = [s for s in window.scholars if s.status == SCHOLAR_STATUS_APPOINTED]
assert appointed, "expected some appointed scholars after a full run"
for s in appointed:
    person = window.resolve_official_anywhere(s.id)
    assert person is not None, f"释褐进士 {s.name} 无法跨系统反查"
    if person.id != s.id:  # 已转为朝臣/地方官
        assert person.entry_year == s.exam_year, \
            f"{s.name} 释褐后初仕年（{person.entry_year}）应等于及第之年（{s.exam_year}）"
        assert getattr(person, "exam_origin", ""), f"{s.name} 释褐后应有科举出身标签"
# 进士 ID 与各系统共用计数器，不得冲突
sid_set = {s.id for s in window.scholars}
assert not (sid_set & mid_set) and not (sid_set & oid_set) \
    and not (sid_set & wid_set) and not (sid_set & eid_set), \
    "scholar ids must not collide with civil/military/eunuch ids (shared counter)"
# 开科纪事入天下纪事
assert any("知贡举" in e.get("event", "") for e in events), \
    "chronicle should record exam sessions"

# —— 初等官职与履历（career.py）：及第即授职、考满升转、释褐携带履历 ——
from dynasty.mixins.career import (
    JUNIOR_GRADE, JUNIOR_NEXT, junior_base, scholar_aged_out_display,
)
# 全衔朝代前缀随国号（唐→大唐）
_dyn_prefix = window.dynasty if window.dynasty.startswith("大") else "大" + window.dynasty
# 及第即授职：候铨池中人人有现任初等官职；一甲必入翰林（状元修撰/榜眼探花编修）
for s in window.scholars:
    if s.status == SCHOLAR_STATUS_WAITING:
        assert s.junior_post, f"候铨进士 {s.name} 未授初等官职"
        assert junior_base(s.junior_post) in JUNIOR_GRADE, \
            f"{s.name} 初职不在目录: {s.junior_post}"
    if s.junior_terms:
        # 初任之年 = 及第之年（及第即授，不候铨空等）
        assert s.junior_terms[0]["start_year"] == s.exam_year, \
            f"{s.name} 及第之年未即授职"
        if s.tier == 1:
            expect = "翰林院修撰" if s.rank == 1 else "翰林院编修"
            assert s.junior_terms[0]["post"] == expect, \
                f"{s.name} 一甲初职应为{expect}: {s.junior_terms[0]['post']}"
        # 任期账完整：起止有序、官职非空
        for rec in s.junior_terms:
            assert rec["post"], f"{s.name} 履历含空官职"
            assert rec["end_year"] is None or rec["end_year"] >= rec["start_year"], \
                f"{s.name} 任期倒置: {rec}"
        # 至多一条未闭合（不重复开账）
        open_recs = [r for r in s.junior_terms if r["end_year"] is None]
        assert len(open_recs) <= 1, f"{s.name} 初等官职任期多重开账"
        if s.status == SCHOLAR_STATUS_APPOINTED:
            assert not open_recs, f"{s.name} 释褐后初等职任期未闭合"
        if s.status == SCHOLAR_STATUS_WAITING and s.junior_post:
            assert window.full_official_title(s).startswith(_dyn_prefix), \
                f"{s.name} 在仕进士全衔异常"
for p in window.ministers + window.local_officials:
    open_recs = [r for r in getattr(p, "junior_terms", None) or [] if r["end_year"] is None]
    assert not open_recs, f"{p.name} 官员履历不应有未闭合初等职任期"
# 考满升转确实发生，且升转链合法（相邻两任符合 JUNIOR_NEXT）
advanced = [s for s in window.get_waiting_scholars() if len(s.junior_terms) >= 2]
assert advanced, "expected junior advancement in scholar pool"
for s in advanced:
    bases = [junior_base(r["post"]) for r in s.junior_terms]
    for a, b in zip(bases, bases[1:]):
        assert b in JUNIOR_NEXT.get(a, ()), \
            f"{s.name} 升转链断裂: {a} -> {b}"
# 一甲不外放知府（翰林清贵不郡县）
zhifu_notes = [s for s in appointed if "知府" in s.appoint_note]
assert all(s.tier != 1 for s in zhifu_notes), "一甲不应外放知府"
# 释褐者履历随人：转任朝臣/地方官后 junior_terms 不丢，且不早于初仕；
# 籍贯随人带入（登科录 origin → 官员 origin）
carried = [
    p for p in window.ministers + window.local_officials
    if getattr(p, "junior_terms", None)
]
assert carried, "officials should carry junior career history"
for p in carried:
    assert p.junior_terms[0]["start_year"] >= p.entry_year, \
        f"{p.name} 回溯履历早于初仕"
for s in appointed:
    person = window.resolve_official_anywhere(s.id)
    if person is not None and person.id != s.id:
        assert getattr(person, "junior_terms", None), \
            f"释褐进士 {s.name} 的初等官职履历在转任后丢失"
        assert getattr(person, "origin", "") == s.origin, \
            f"释褐进士 {s.name} 的籍贯未随人带入"
# 在任官员人人有籍贯且为合法政区
from dynasty.mixins.local_gov import REGIONS as _ALL_REGIONS
for p in window.ministers + window.local_officials:
    assert getattr(p, "origin", "") in _ALL_REGIONS, \
        f"{p.name} 籍贯异常: {getattr(p, 'origin', '')!r}"
# 全衔：以「大+国号」起、含散阶；加衔者为宫衔式；身后衔有赠官
shoufu = window.get_post_holder(POST_SHOUFU)
title = window.full_official_title(shoufu)
assert title.startswith(_dyn_prefix) and ("大夫" in title or "郎" in title), \
    f"首辅全衔格式异常: {title}"
if shoufu.jiaxian:
    assert "兼太子太" in shoufu.jiaxian, f"加衔应为宫衔式: {shoufu.jiaxian}"
for m in window.ministers:
    if not m.is_alive and getattr(m, "zengguan", ""):
        assert window.full_official_title(m).endswith(f"赠{m.zengguan}"), \
            f"{m.name} 身后全衔应殿以赠官"
# 老于候选者按途称谓（老于翰苑/郎署/州县……）
for s in window.scholars:
    if s.status == SCHOLAR_STATUS_AGED_OUT:
        assert scholar_aged_out_display(s).startswith("老于"), \
            f"{s.name} 老于候选文案异常"

# 朋党：立党有年、成员真实、党魁在党、党籍不悬空、纪事入档
from dynasty.mixins.party import (
    PARTY_MAX_ACTIVE, PARTY_FIRST_YEAR, PARTY_MIN_MEMBERS,
    PARTY_NAME_ROOTS, PARTY_STYLES, official_weight,
)
assert window.parties or window.year < PARTY_FIRST_YEAR + 20, \
    "long-running dynasty should have seen parties form"
# 朝廷演化在党争之后（补缺），官职变动会使势力账滞后一年，断言前先重算；
# 成员亦可能于年中凋零跌破下限，补跑一次解散检查（与年度演化同构）
window._party_update_leaders_and_power()
window._party_disband_check()
active_parties = [p for p in window.parties if not p.disbanded]
assert len(active_parties) <= PARTY_MAX_ACTIVE, "too many concurrent parties"
window._party_update_leaders_and_power()
valid_party_ids = {p.id for p in active_parties}
for p in window.parties:
    assert p.name.endswith("党") and p.name[:-1] in PARTY_NAME_ROOTS, \
        f"unknown party name: {p.name}"
    assert p.style in PARTY_STYLES, f"unknown party style: {p.style}"
    assert p.founded_year >= PARTY_FIRST_YEAR, f"{p.name} founded too early"
    if p.disbanded:
        assert p.disbanded_year is not None, "disbanded party should record the year"
        continue
    members = window.party_members(p.id, active_only=True)
    assert len(members) >= PARTY_MIN_MEMBERS, f"{p.name} should keep min members or disband"
    assert all(o.party_id == p.id for o in members)
    assert p.power == sum(official_weight(o) * o.ability for o in members), \
        f"{p.name} power should equal sum of member powers"
    if p.leader_id is not None:
        leader = window.resolve_official_anywhere(p.leader_id)
        assert leader is not None and getattr(leader, "party_id", None) == p.id, \
            f"{p.name} leader should be a party member"
        assert not hasattr(leader, "province"), "party leader should be a court official"
# 党魁沿革账（党派详情弹窗之据）：首任即立党者，除末任外皆已闭账，
# 解散之党末账缘由为「党散」且闭于解散之年
for p in window.parties:
    lh = p.leader_history
    assert lh, f"{p.name} should keep a leader ledger"
    assert lh[0]["start_year"] == p.founded_year, \
        f"{p.name} first leader should date from founding"
    assert lh[0]["name"] == p.founder_name, "first leader should be the founder"
    for i, rec in enumerate(lh):
        assert rec["end_year"] is None or rec["end_year"] >= rec["start_year"], \
            f"{p.name} leader term years inverted"
        if i + 1 < len(lh):
            assert rec["end_year"] is not None, \
                f"{p.name} only the last leader term may stay open"
            assert lh[i + 1]["start_year"] >= rec["start_year"], \
                f"{p.name} leader ledger out of order"
    if p.disbanded:
        assert lh[-1]["end_year"] is not None, \
            f"{p.name} disbanded party must close its leader ledger"
        assert lh[-1]["end_reason"] == "党散"
    elif p.leader_id is not None:
        assert lh[-1]["end_year"] is None, "active leader term should stay open"
# 纪事人物账（党争页人名可点之据）：涉及人物均可反查、其名见于文本，
# 且链接渲染确有产出；无人物的纪事（如党散套话）不落账
_party_people_events = 0
for ev in window.party_events:
    for pe in ev.get("people", []):
        _obj = window.resolve_official_anywhere(pe["id"])
        assert _obj is not None and _obj.name == pe["name"], \
            f"party event person {pe} should resolve to a roster official"
        assert pe["name"] in ev["event"], \
            f"person {pe['name']} should appear in event text"
    if ev.get("people"):
        _party_people_events += 1
        _ev_html = window._linkify_names_html(
            ev.get("event", ""), ev.get("people"), ev.get("year"))
        assert "<a href=" in _ev_html, "people-bearing event should render links"
assert _party_people_events or window.year < PARTY_FIRST_YEAR + 40, \
    "long-running dynasty should record people on party events"
# 旧档兜底：剥去 people 账后链接渲染不崩，人名仍可自名录反查命中
_ev0 = next((e for e in window.party_events if e.get("people")), None)
if _ev0 is not None:
    _legacy = dict(_ev0, people=None)
    _legacy_html = window._linkify_names_html(
        _legacy["event"], None, _legacy.get("year"))
    assert "<a href=" in _legacy_html, "legacy event should still linkify via roster lookup"
# 党争页 UI 与党派详情弹窗：构建不崩（弹窗 exec 打桩防阻塞）
from PySide6.QtWidgets import QDialog
window.update_party_ui()
if window.parties:
    _orig_exec = QDialog.exec
    QDialog.exec = lambda self: 0
    try:
        window.show_party_detail_dialog(window.parties[0].id)
    finally:
        QDialog.exec = _orig_exec
# 势力轨迹：每年一点、年序无重，起于立党、终于党散之年/今年；党散岁末势归零
for p in window.parties:
    ph = p.power_history
    assert ph, f"{p.name} should keep a power ledger"
    years = [r["year"] for r in ph]
    assert years == sorted(years) and len(set(years)) == len(years), \
        f"{p.name} power ledger years must be unique and ordered"
    assert ph[0]["year"] == p.founded_year, \
        f"{p.name} power ledger should start at founding"
    end_year = p.disbanded_year if p.disbanded else window.year
    assert ph[-1]["year"] == end_year, \
        f"{p.name} power ledger should reach {end_year}, got {ph[-1]['year']}"
    if p.disbanded:
        assert ph[-1]["power"] == 0, \
            f"{p.name} power should drop to zero in its final year"
# 党派势力图组件：以真实党派数据构建并离屏渲染一帧（烟测绘制路径）
from dynasty.party_chart import PartyPowerChartWidget, event_short_label
assert event_short_label("某党交章弹劾某官") == "弹劾"
assert event_short_label("某党势倾朝野，兴大狱") == "党狱"
chart_w = build_party_chart_if_available(window, PartyPowerChartWidget)
if chart_w is not None:
    assert chart_w.grab() and not chart_w.grab().isNull(), "chart should render headless"
# 党籍不悬空：任何官员的 party_id 必指向现存党（解散即褫籍）
for o in window.ministers + window.local_officials:
    if o.party_id is not None:
        assert o.party_id in valid_party_ids, \
            f"{o.name} carries stale party_id {o.party_id}"
# 党争纪事入档且格式完备；要事流入天下纪事
#（短祚之局或未及立党：与上文 parties 断言同一年份守卫）
assert window.party_events or window.year < PARTY_FIRST_YEAR + 20, \
    "long-running dynasty should have recorded party events"
for ev in window.party_events[-30:]:
    assert ev.get("time") and ev.get("event"), "party event rows should carry time/text"
    if ev.get("party_id") is not None:
        assert window.get_party_by_id(ev["party_id"]) is not None
assert any(
    ("党" in e.get("event", "") and ("朋" in e["event"] or "狱" in e["event"] or "逐" in e["event"]))
    for e in events
) or not window.parties, "chronicle should record notable party strife"

# ===== 国势四维 / 财赋 / 流寇 / 外患 / 后妃外戚 / 帝德（V1.50 新系统）=====
from dynasty.mixins.dimensions import DIM_NAMES, DIM_BASE, DIM_FORTUNE_FACTORS
# 四维取值合法且逐年入账（国运点位带 dims 快照）
for name in DIM_NAMES:
    assert 0.0 <= window.get_dim(name) <= 100.0, f"dim {name} out of range"
assert window.dynasty_hp_history, "fortune history should exist"
for pt in window.dynasty_hp_history[-5:]:
    assert set(pt.get("dims", {}).keys()) == set(DIM_NAMES), \
        "fortune history points should snapshot all four dims"
# 财赋维与国库折算一致（finance.py 口径：20 + treasury/8，夹 0–100）；
# 亡国后 finance 不再结算而外患犹可动库银，故只对局中校验折算、亡后查值域
if window.ongame:
    expected_caifu = max(0.0, min(100.0, 20.0 + window.treasury / 8.0))
    assert abs(window.get_dim("财赋") - expected_caifu) < 0.01, \
        "财赋 dim should track the treasury"
assert 0.0 <= window.get_dim("财赋") <= 100.0
# 国势四维对国运的牵动为有限量（线性项 + 深度崩坏超线性罚的上界）
from dynasty.mixins.dimensions import DIM_COLLAPSE_LEVEL, DIM_COLLAPSE_PENALTY
_fortune_bound = (
    sum(DIM_FORTUNE_FACTORS.values()) * DIM_BASE
    + len(DIM_NAMES) * DIM_COLLAPSE_LEVEL * DIM_COLLAPSE_PENALTY
)
assert abs(window.dims_fortune_delta()) <= _fortune_bound + 1e-9

# 财赋系统：国库非负、宗禄军饷已入度支、亏空连锁有据
assert window.treasury >= 0.0, "treasury should never go negative"
assert isinstance(window.last_fiscal_net, float)
if window.mine_tax_active:
    assert window.mine_tax_year <= window.year, "mine tax year should be in the past"

# 流寇：兵势与状态合法；若已破京则终局缘由为民变
from dynasty.models import (
    REBEL_STATUS_ACTIVE, REBEL_STATUS_EXTERMINATED,
    REBEL_STATUS_AMNESTY, REBEL_STATUS_COLLAPSED,
)
_VALID_REBEL_STATUS = {
    REBEL_STATUS_ACTIVE, REBEL_STATUS_EXTERMINATED,
    REBEL_STATUS_AMNESTY, REBEL_STATUS_COLLAPSED,
}
for r in window.rebels:
    assert r.status in _VALID_REBEL_STATUS, f"unknown rebel status {r.status}"
    assert r.leader_name and r.region and r.banner
    if r.status == REBEL_STATUS_ACTIVE:
        assert 0.0 < r.strength <= 120.0
    else:
        assert r.end_year is not None

# 外患：草原兵势有界；可汗名号非空字符串
assert 10.0 <= window.steppe_strength <= 100.0, "steppe strength out of range"
assert isinstance(window.steppe_khan, str)

# 后妃外戚：今上有后、史册有据、外戚名单良构
assert window.empress_name, "an empress should have been enthroned"
assert window.empress_name in window.emperor_empress.values()
for w in window.waiqi:
    assert w.get("name") and w.get("relation")
    assert 0.0 <= w.get("power", 0.0) <= 100.0
# 帝德：幼帝登基者亲政后教育已结算；怠政计数有界
assert isinstance(window.minor_accession, bool)
assert isinstance(window.reclusion_years, int) and window.reclusion_years >= 0
if window.minor_accession and window.emperor_age >= 20:
    assert window.education_done, "minor emperor should settle education at majority"

# 党争深化：科第出身者的及第年必须与初仕年一致（同年网络之据）
for o in window.ministers + window.local_officials:
    if getattr(o, "exam_origin", ""):
        assert getattr(o, "exam_year", None) == o.entry_year, \
            f"{o.name} exam_year {getattr(o, 'exam_year', None)} != entry {o.entry_year}"
    else:
        assert getattr(o, "exam_year", None) is None, \
            f"{o.name} without exam origin should carry no exam_year"
# 京察有账且不超前
assert window.last_jingcha_year <= window.year
# 阉党标记只在现存党上
assert all(
    isinstance(getattr(p, "eunuch_allied", False), bool)
    for p in window.parties
)

# 亡国缘由口径
if window.dynasty_die:
    assert window.dynasty_fall_reason in {"天命", "绝嗣", "民变", "边衅"}, \
        f"unknown fall reason {window.dynasty_fall_reason!r}"

print(f"Passed: ran to year {window.year}, dynasty "
      f"{'ended' if window.dynasty_die else 'still standing'}, "
      f"{len(window.listjson)} emperors recorded, "
      f"{len(events)} chronicle rows, "
      f"{len(window.ministers)} ministers, {len(window.shoufu_history)} 首辅, "
      f"{len(window.local_officials)} 地方官, {len(window.military_officials)} 武臣, "
      f"{len(window.eunuchs)} 内臣, "
      f"{len(active_parties)} 党（历 {len(window.parties)} 党）, "
      f"{len(window.exam_sessions)} 科, {len(window.scholars)} 进士, "
      f"{len(window.rebels)} 股义军, "
      f"国库 {window.treasury:.0f} 万两, "
      f"四维 {'/'.join(f'{window.get_dim(n):.0f}' for n in DIM_NAMES)}"
      + (f"，亡于「{window.dynasty_fall_reason}」" if window.dynasty_die else ""))

# 重开路径：朝廷清空
window.gamemin_dynasty_new()
assert window.ministers == [] and window.court_posts == {} and window.shoufu_history == [], \
    "restart should reset the court"
assert all(window.post_history.get(p) == [] for p in ALL_POSTS), \
    "restart should clear all post histories"
assert window.shoufu_history is window.post_history["首辅"], \
    "restart should re-alias shoufu_history"
assert window.used_minister_shihao == set() and window.court_last_emperor_id is None, \
    "restart should reset court bookkeeping"
# 重开路径：地方官清空
assert window.local_officials == [] and window.local_posts == {}, \
    "restart should reset local government"
assert all(window.local_post_history.get(k) == [] for k in window.local_post_history), \
    "restart should clear all local post histories"
assert window.used_local_shihao == set(), "restart should reset local shihao bookkeeping"
# 重开路径：武官清空
assert window.military_officials == [] and window.military_posts == {}, \
    "restart should reset the military"
assert all(window.military_post_history.get(k) == [] for k in window.military_post_history), \
    "restart should clear all military post histories"
assert window.used_military_shihao == set(), "restart should reset military shihao bookkeeping"
assert window.military_jue_history == [] and window.used_military_jue_hao == set(), \
    "restart should reset jue bookkeeping"
# 重开路径：内臣清空
assert window.eunuchs == [] and window.eunuch_posts == {}, \
    "restart should reset the eunuch system"
assert all(window.eunuch_post_history.get(k) == [] for k in window.eunuch_post_history), \
    "restart should clear all eunuch post histories"
assert window.eunuch_last_emperor_id is None, \
    "restart should reset eunuch emperor tracking"
# 重开路径：科举清空
assert window.exam_sessions == [] and window.scholars == [], \
    "restart should reset the exam system"
assert window.next_exam_year == 1 and window.exam_last_emperor_id is None, \
    "restart should reset exam bookkeeping"
# 重开路径：朋党清空
assert window.parties == [] and window.party_events == [], \
    "restart should reset the party system"
assert window.next_party_id == 1 and window.used_party_names == set(), \
    "restart should reset party bookkeeping"
assert window.party_last_found_year == 0 and window.party_last_emperor_id is None, \
    "restart should reset party tracking"
# 重开路径：宗室谥号簿与明君保底标记清空
assert getattr(window, "used_prince_shihao", None) == set(), \
    "restart should reset prince shihao bookkeeping"
assert getattr(window, "_reign_mingjun_floor_used", None) is False, \
    "restart should reset the brilliant-ruler floor flag"
assert window.d_time == "", "restart should clear the yearly event snapshot"
# 重开路径：国势四维/财赋/流寇/外患/后妃/帝德清空
assert window.dims == {"民力": 60.0, "吏治": 60.0, "军备": 60.0, "财赋": 60.0}, \
    "restart should reset the four dims"
assert window.event_chain_flags == {} and window.treasury == 800.0
assert window.deficit_years == 0 and not window.mine_tax_active
assert window.rebels == [] and window.next_rebel_id == 1
assert window.steppe_khan == "" and 10.0 <= window.steppe_strength <= 40.0
assert not window.wokou_active
assert window.empress_name == "" and window.waiqi == [] and window.consort_names == []
assert window.emperor_empress == {} and not window.dowager_alive
assert not window.minor_accession and window.education_done
assert window.reclusion_years == 0 and not window.emperor_reclusive
assert window.last_jingcha_year == -6 and window.dynasty_fall_reason == ""
# 重开路径：宗室政治 / 和亲 / 宗禄占比复位（V1.60 状态权威表）
assert window.clan_regent_pid is None and window.clan_regent_emperor_id is None, \
    "restart should reset clan politics"
assert window.steppe_heqin_khan == "" and window.steppe_heqin_year == 0 \
    and window.heqin_last_year == 0, "restart should reset heqin bookkeeping"
assert getattr(window, "_clan_stipend_ratio", None) == 0.0, \
    "restart should reset the clan stipend ratio"

# ===== 存档/读档：整局回环（新开局短跑 → 存 → 读 → 再跑三年）=====
import json as _json
window.dynasty_input.setText("周")
window.emperor_input.setText("郭威")
window.year_number_input.setText("显德")
window.start_game_from_ui()
for _ in range(40):
    if not window.ongame:
        break
    window.gamemin()
assert window.ongame and window.year >= 30, "fresh dynasty should survive 40 years"

saved_year = window.year
saved_people = len(window.people)
saved_empress = window.empress_name
saved_treasury = window.treasury
saved_events = len(window.event_happened)
payload = window.build_save_payload()
payload = _json.loads(_json.dumps(payload))  # 经真实 JSON 序列化回环
# 已存载荷已与窗口脱离；先扰动值、拆开别名并清空索引，空操作 loader 不得蒙混过关。
window.treasury = saved_treasury + 1.0
window.shoufu_history = list(window.shoufu_history)
window.people_by_id = {}
window.apply_save_payload(payload)
# 严格回环：存 → 读 → 再存，两份载荷逐字段一致（引用保序、骰值不重掷的硬校验）
payload2 = _json.loads(_json.dumps(window.build_save_payload()))
_p1, _p2 = dict(payload), dict(payload2)
_p1.pop("saved_at", None)
_p2.pop("saved_at", None)
assert _p1 == _p2, "save→load→save payloads should be identical (modulo timestamp)"
# 还原后：引用别名与索引缓存就绪
assert window.shoufu_history is window.post_history["首辅"], \
    "load should re-alias shoufu_history"
assert window.year == saved_year and len(window.people) == saved_people
assert window.empress_name == saved_empress and window.treasury == saved_treasury
assert len(window.event_happened) == saved_events
assert window.get_person_by_id(window.current_emperor_pid) is not None, \
    "load should rebuild people_by_id index"
assert len(window.people_by_id) == len(window.people) and all(
    window.people_by_id.get(p.id) is p for p in window.people
), "load index should reference the loaded people"
# 读档后继续推进三年：系统照常演化。
# 读档后三年内亡国亦为合法演化之果（天寿将尽之局），只核年份推进与终局账目，
# 不以「必须活满三年」判读档有损。
for _ in range(3):
    if not window.ongame:
        break
    window.gamemin()
assert window.year >= saved_year + 1, "loaded dynasty should keep stepping years"
if window.ongame:
    assert window.year == saved_year + 3
else:
    assert window.dynasty_die and window.dynasty_fall_reason, \
        "ended run should carry a fall reason"
# 对象引用保序：朋党成员桶与官员名录为同一批实例
if window.parties:
    window._party_rebuild_buckets()
    some_official = next(
        (o for o in window.ministers if o.party_id is not None), None
    )
    if some_official is not None:
        bucket = window._party_buckets.get(some_official.party_id)
        assert bucket and any(o is some_official for o in bucket["all"]), \
            "party buckets should share instances with the minister roster"

print(f"Save/load roundtrip OK: year {saved_year} → {window.year}, "
      f"{saved_people} people, empress {saved_empress or '（无）'}, "
      f"treasury {saved_treasury:.0f} 万两")

# ===== V1.60 新系统：女性宗室 / 嫡庶 / 志节 / 宗室政治 / 和亲 =====
from dynasty.models import FEMALE_RANK_LABEL
females = [p for p in window.people if p.gender == "F"]
assert females, "长局应育有女性宗室（公主/郡主/县主/宗女）"
for p in females:
    assert p.female_rank in (0, 1, 2, 3), f"unknown female_rank {p.female_rank}"
    if p.female_rank and p.age >= 10:
        assert p.title_name, f"受封女宗室 {p.name} 应有封号"
        label = FEMALE_RANK_LABEL[p.female_rank]
        assert not p.title or p.title.endswith(label), \
            f"{p.name} 称号 {p.title!r} 与女封 {label} 不符"
    if p.married:
        assert isinstance(p.married, str) and p.married, "婚配对象须记名"
# 男不冒女封、女不冒男爵
for p in window.people:
    if p.gender == "M":
        assert p.female_rank == 0, f"{p.name}（男）不应有女封"
    else:
        assert p.title_rank == 0, f"{p.name}（女）不应有男系爵等"
# 嫡庶：帝系诸子嫡先于庶、再按长幼
emp_person = window.get_person_by_id(window.current_emperor_pid)
if emp_person is not None:
    sons_order = [s.is_diborn for s in window.get_sons_by_birth(emp_person, alive_only=False)]
    if True in sons_order and False in sons_order:
        _first_common = sons_order.index(False)
        assert all(not x for x in sons_order[_first_common:]), \
            "嫡子须整体先于庶子（承统序）"
    if any(sons_order):
        diborn_sons = [s for s in window.get_sons_by_birth(emp_person) if s.is_diborn]
        if diborn_sons and window.next_emperor_pid is not None:
            heir = window.get_person_by_id(window.next_emperor_pid)
            assert heir is not None and heir.is_alive and heir.gender == "M", \
                "储君须为在世男系宗室"
            # 非帝宗室之子不记嫡庶；代位皇孙须查其所属的帝之子支。
            heir_branch = heir
            _heir_ancestors = set()
            while heir_branch.father_id != emp_person.id:
                assert heir_branch.id not in _heir_ancestors, "储君父系不得成环"
                _heir_ancestors.add(heir_branch.id)
                _child_id = heir_branch.id
                heir_branch = window.get_person_by_id(heir_branch.father_id)
                assert heir_branch is not None and heir_branch.gender == "M" \
                    and _child_id in heir_branch.children, "储君须出自皇帝男系子支"
                assert not heir_branch.is_alive, "代位不得越过在世父祖"
            assert heir_branch.id in emp_person.children and heir_branch.is_diborn, \
                "有嫡子在，储君须出自嫡支（可由已故嫡子之后代位）"
# 官员志节字段：野心/清望皆在 1–9 量纲
for o in window.ministers + window.local_officials:
    assert 1 <= getattr(o, "ambition", 5) <= 9, f"{o.name} ambition out of range"
    assert 1 <= getattr(o, "integrity", 5) <= 9, f"{o.name} integrity out of range"
# 人物绑定纪事：subject 字段结构合法（触发与否系于时势，不强制存在）
for e in window.event_happened:
    if "subject" in e:
        assert e.get("subject"), "subject 字段不应为空"
# 和亲账目：年份不超前、公主已字
if window.steppe_heqin_year:
    assert window.steppe_heqin_khan and window.steppe_heqin_year <= window.year
    heqin_princesses = [
        p for p in window.people
        if p.gender == "F" and p.married == window.steppe_heqin_khan
    ]
    assert heqin_princesses, "和亲在约而公主未字可汗"
# 宗室辅政：辅政王须为在世亲王
if window.clan_regent_pid is not None:
    regent = window.get_person_by_id(window.clan_regent_pid)
    assert regent is not None and regent.is_alive and regent.gender == "M" \
        and regent.title_rank == 1, "辅政王须为在世亲王"
    assert window.clan_regent_emperor_id == window.emperor_id
# 宗禄/岁入是费用收入比，入不敷出时可超过 1；缺字段/非数/非有限/负值仍为坏数据。
# 此处不按现名册重算：度支之后宗室可能已经生卒、晋封，已不是同一账期。
_clan_stipend_ratio = getattr(window, "_clan_stipend_ratio", None)
assert isinstance(_clan_stipend_ratio, (int, float)) \
    and not isinstance(_clan_stipend_ratio, bool) \
    and math.isfinite(_clan_stipend_ratio) and _clan_stipend_ratio >= 0.0, \
    "宗禄占岁入之比须为有限非负数（可超过 1）"

# ===== 旧档迁移：v1 存档缺新字段，读入自动补默认值并可继续演化 =====
old_payload = _json.loads(_json.dumps(payload))
old_payload["save_version"] = 1
_v160_state_fields = {
    "steppe_heqin_khan", "steppe_heqin_year", "heqin_last_year",
    "clan_regent_pid", "clan_regent_emperor_id", "_clan_stipend_ratio",
    "_clan_stipend_total",
    # V1.80（功臣封爵）状态字段：v1 旧档一并剥除，验证自动补默认
    "military_jue_history", "used_military_jue_hao",
}
old_payload["attrs"] = {
    k: v for k, v in old_payload["attrs"].items() if k not in _v160_state_fields
}
_v160_person_fields = (
    "is_diborn", "mother_name", "female_rank", "married", "fief_region", "reckless_count",
)
# V1.70（仕途履历与结衔）对象字段：v1 旧档一并剥除，验证自动补默认
_v170_fields = {
    "Minister": ("junior_terms", "tejin", "benguan", "origin"),
    "LocalOfficial": ("junior_terms", "origin"),
    "Scholar": ("junior_post", "junior_province", "junior_since_year", "junior_terms"),
}
# V1.80（功臣封爵）对象字段
_v180_fields = {
    "MilitaryOfficial": ("jue_rank", "jue_hao", "jue_year", "jue_hereditary"),
}
for od in old_payload["objs"]:
    if od["cls"] in ("Minister", "LocalOfficial"):
        od["f"].pop("ambition", None)
        od["f"].pop("integrity", None)
        for fn in _v170_fields.get(od["cls"], ()):
            od["f"].pop(fn, None)
    elif od["cls"] == "Scholar":
        for fn in _v170_fields["Scholar"]:
            od["f"].pop(fn, None)
    elif od["cls"] == "MilitaryOfficial":
        for fn in _v180_fields["MilitaryOfficial"]:
            od["f"].pop(fn, None)
    elif od["cls"] == "Person":
        for fn in _v160_person_fields:
            od["f"].pop(fn, None)
window.apply_save_payload(old_payload)
assert window.steppe_heqin_khan == "" and window.clan_regent_pid is None
assert window.heqin_last_year == 0
for o in window.ministers + window.local_officials:
    assert 1 <= getattr(o, "ambition", 5) <= 9, "旧档朝臣应补默认野心"
    assert 1 <= getattr(o, "integrity", 5) <= 9, "旧档朝臣应补默认清望"
    assert getattr(o, "junior_terms", None) == [], "旧档官员应补空初等官职履历"
    assert getattr(o, "origin", "") == "", "旧档官员应补空籍贯"
for m in window.ministers:
    assert getattr(m, "tejin", False) is False
    assert getattr(m, "benguan", "") == ""
for s in window.scholars:
    assert getattr(s, "junior_post", "") == "" and getattr(s, "junior_terms", None) == []
    # 旧档候铨进士身份列退回风味称谓而非报错
    assert scholar_waiting_status_display(s)
for p in window.people:
    assert hasattr(p, "female_rank") and p.female_rank in (0, 1, 2, 3)
    assert isinstance(getattr(p, "is_diborn", False), bool)
# V1.80 旧档迁移：武臣爵位字段补默认（无爵），封爵账补空
assert window.military_jue_history == [] and window.used_military_jue_hao == set()
for w in window.military_officials:
    assert getattr(w, "jue_rank", None) == 0, "旧档武臣应补无爵默认"
    assert getattr(w, "jue_hao", "") == "" and getattr(w, "jue_hereditary", False) is False
window.gamemin()  # 迁移后继续演化一年不崩
print("V1.60 systems OK: 女性宗室 %d（受封 %d）、旧档迁移补默认值通过"
      % (len(females), sum(1 for p in females if p.female_rank)))
sys.exit(0)
