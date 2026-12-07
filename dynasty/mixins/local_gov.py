# -*- coding: utf-8 -*-
"""地方官系统（明中叶·两京一十三省）：总督、巡抚、布政使、按察使、府尹、
知府的任免、考核与国运影响。政区下至府一级，府皆专名，不再细分州县。"""
import math
import random

from dynasty.models import LocalOfficial
from dynasty.mixins.court import (
    EXIT_DEATH_LIKE, EXIT_LABELS, EXIT_NO_SHIHAO,
    MINISTER_SHIHAO_COMMON, MINISTER_SHIHAO_MODEST, MINISTER_SHIHAO_TOP,
)
from dynasty import flavor as fl

# 官职：总督例兼都御史衔，巡抚总一省钱谷刑名，藩司掌民政，臬司掌刑名；
# 京府置尹，列郡置知府（最低层级止于府，直隶州与州县从略）
POST_ZONGDU = "总督"
POST_XUNFU = "巡抚"
POST_BUZHENGSHI = "布政使"
POST_ANCHASHI = "按察使"
POST_FUYIN = "府尹"
POST_ZHIFU = "知府"
LOCAL_POSTS = [
    POST_ZONGDU, POST_XUNFU, POST_BUZHENGSHI,
    POST_ANCHASHI, POST_FUYIN, POST_ZHIFU,
]

# 总督辖区（跨省军务，例兼右副都御史衔；明中叶常设五员）
ZONGDU_AREAS = ["蓟辽", "宣大", "三边", "两广", "川湖贵"]

# 两京一十三省（明中叶政区：京师即北直隶，南京即南直隶，直隶于六部不设藩臬）
CAPITAL_REGIONS = ["京师", "南京"]
PROVINCES = [
    "山东", "山西", "河南", "陕西", "四川",
    "湖广", "浙江", "江西", "福建", "广东", "广西", "云南", "贵州",
]
REGIONS = CAPITAL_REGIONS + PROVINCES

# 各政区所领之府（明中叶实有府名，首府为京府/省会；边地土府从略）
REGION_FU = {
    "京师": ["顺天府", "保定府", "河间府", "真定府", "顺德府", "广平府", "大名府", "永平府"],
    "南京": ["应天府", "苏州府", "松江府", "常州府", "镇江府", "淮安府", "扬州府",
             "庐州府", "凤阳府", "安庆府", "徽州府", "宁国府", "池州府", "太平府"],
    "山东": ["济南府", "兖州府", "东昌府", "青州府", "登州府", "莱州府"],
    "山西": ["太原府", "平阳府", "潞安府", "大同府"],
    "河南": ["开封府", "河南府", "归德府", "彰德府", "卫辉府", "怀庆府", "南阳府", "汝宁府"],
    "陕西": ["西安府", "凤翔府", "汉中府", "延安府", "庆阳府", "平凉府", "巩昌府", "临洮府"],
    "四川": ["成都府", "保宁府", "顺庆府", "夔州府", "重庆府", "叙州府", "马湖府"],
    "湖广": ["武昌府", "汉阳府", "黄州府", "承天府", "德安府", "岳州府", "荆州府",
             "襄阳府", "郧阳府", "长沙府", "常德府", "衡州府", "永州府", "宝庆府", "辰州府"],
    "浙江": ["杭州府", "嘉兴府", "湖州府", "严州府", "绍兴府", "宁波府", "台州府",
             "金华府", "衢州府", "处州府", "温州府"],
    "江西": ["南昌府", "瑞州府", "九江府", "南康府", "饶州府", "广信府", "建昌府",
             "抚州府", "吉安府", "临江府", "袁州府", "赣州府", "南安府"],
    "福建": ["福州府", "兴化府", "泉州府", "漳州府", "延平府", "建宁府", "汀州府", "邵武府"],
    "广东": ["广州府", "肇庆府", "韶州府", "惠州府", "潮州府", "高州府", "雷州府",
             "廉州府", "琼州府"],
    "广西": ["桂林府", "平乐府", "梧州府", "浔州府", "柳州府", "庆远府", "南宁府",
             "太平府", "思恩府"],
    "云南": ["云南府", "大理府", "临安府", "楚雄府", "澄江府", "曲靖府", "蒙化府", "永昌府"],
    "贵州": ["程番府", "思南府", "思州府", "镇远府", "铜仁府", "黎平府", "都匀府", "石阡府"],
}

# 京府（两京首府）置府尹而非知府
CAPITAL_FU = {"顺天府", "应天府"}

# 省会/京府：各政区首府（布政使司治所；两京即京府）
REGION_SEAT = {region: fus[0] for region, fus in REGION_FU.items()}

# 品级（明制；总督/巡抚为差衔，例兼都宪衔）
LOCAL_POST_PINJI = {
    POST_ZONGDU: "差衔（例兼右副都御史，正三品）",
    POST_XUNFU: "差衔（例兼右佥都御史，正四品）",
    POST_BUZHENGSHI: "从二品",
    POST_ANCHASHI: "正三品",
    POST_FUYIN: "正三品",
    POST_ZHIFU: "正四品",
}

# 致仕年龄（与朝臣同制）
LOCAL_RETIRE_AGE = 65
LOCAL_RETIRE_FORCE_AGE = 75

# 任期（最短任期后逐年有调任/升迁/罢黜机会）
TERM_MIN_ZONGDU = 4
TERM_MIN_XUNFU = 4
TERM_MIN_BUZHENGSHI = 4
TERM_MIN_ANCHASHI = 3
TERM_MIN_FUYIN = 3
TERM_MIN_ZHIFU = 3
TERM_END_BASE = 0.10
TERM_END_EXTRA = 0.06

# 升迁来源：高位虚位优先自下级擢任
# （知府 → 府尹/按察使 → 布政使 → 巡抚 → 总督；知府之缺自进士/贬谪/招募补）
LOCAL_PROMOTION_SOURCE = {
    POST_ZONGDU: (POST_XUNFU,),
    POST_XUNFU: (POST_BUZHENGSHI,),
    POST_BUZHENGSHI: (POST_ANCHASHI,),
    POST_ANCHASHI: (POST_ZHIFU, POST_FUYIN),
    POST_FUYIN: (POST_ZHIFU,),
}

# 职级序（候擢池外补时限制降级幅度：巡抚不外补按察使，资地相称）
LOCAL_POST_RANK = {
    POST_ZHIFU: 0,
    POST_FUYIN: 1,
    POST_ANCHASHI: 1,
    POST_BUZHENGSHI: 2,
    POST_XUNFU: 3,
    POST_ZONGDU: 4,
}

# 地方民情事发概率：列郡守臣以百三十余席，一府一概率则纪事泛滥，故远低于藩臬
LOCAL_EVENT_CHANCE = {
    POST_ZONGDU: 0.05,
    POST_XUNFU: 0.04,
    POST_BUZHENGSHI: 0.04,
    POST_ANCHASHI: 0.04,
    POST_FUYIN: 0.02,
    POST_ZHIFU: 0.008,
}


def local_min_term(post):
    """各职最短任期。"""
    return {
        POST_ZONGDU: TERM_MIN_ZONGDU,
        POST_XUNFU: TERM_MIN_XUNFU,
        POST_BUZHENGSHI: TERM_MIN_BUZHENGSHI,
        POST_ANCHASHI: TERM_MIN_ANCHASHI,
        POST_FUYIN: TERM_MIN_FUYIN,
        POST_ZHIFU: TERM_MIN_ZHIFU,
    }.get(post, TERM_MIN_ZHIFU)


def fu_post(fu):
    """府之守臣：京府置尹，列郡置知府。"""
    return POST_FUYIN if fu in CAPITAL_FU else POST_ZHIFU


def region_seats(region):
    """一政区全部席位（自高至低）：巡抚 → 布政使 → 按察使（两京不设藩臬）→ 各府。

    席位键第三位为「席位号」：府级席位即府名（专名），其余为 0。
    """
    seats = [(POST_XUNFU, 0)]
    if region in PROVINCES:
        seats.append((POST_BUZHENGSHI, 0))
        seats.append((POST_ANCHASHI, 0))
    for fu in REGION_FU[region]:
        seats.append((fu_post(fu), fu))
    return seats


def post_with_seat(post, seat):
    """带府名的官职名：兖州府知府 / 顺天府尹 / 巡抚。"""
    if isinstance(seat, str) and seat:
        return f"{seat}尹" if post == POST_FUYIN else f"{seat}{post}"
    return post


def local_post_display(region, post, seat=""):
    """席位全称（纪事/弹窗用）：蓟辽总督 / 山东巡抚 / 京师顺天府尹 / 山东兖州府知府。"""
    if isinstance(seat, str) and seat:
        return f"{region}{post_with_seat(post, seat)}"
    return f"{region}{post}"


def local_official_title(o):
    """据地方官对象取其席位全称。"""
    return local_post_display(o.province, o.post, getattr(o, "prefecture", ""))


# 去向文案：复用朝臣去向并增加「调任他省」
LOCAL_EXIT_LABELS = {
    **EXIT_LABELS,
    "调任": "调任他省",
}


def empty_local_post_history():
    """各辖区各职历任账空表：key=(region, post, seat)；总督以辖区为「省」。"""
    history = {}
    for area in ZONGDU_AREAS:
        history[(area, POST_ZONGDU, 0)] = []
    for region in REGIONS:
        for post, seat in region_seats(region):
            history[(region, post, seat)] = []
    return history


class LocalGovMixin:
    """地方官系统：总督、巡抚、布政使、按察使、府尹、知府的任免、考核与国运影响。"""

    # —— 查询 ——

    def _local_official_lookup_begin(self):
        """建立本年度地方官流程专用的 ID 索引，保留重复 ID 首项语义。"""
        officials = self.local_officials
        first_by_id = {}
        for official in officials:
            first_by_id.setdefault(official.id, official)
        self._local_official_lookup_state = (
            officials, len(officials), first_by_id,
        )

    def _local_official_lookup_end(self):
        """年度流程结束后丢弃临时索引，避免跨阶段缓存陈旧。"""
        self.__dict__.pop("_local_official_lookup_state", None)

    def get_official_by_id(self, oid):
        if oid is None:
            return None
        state = getattr(self, "_local_official_lookup_state", None)
        if state is not None:
            officials = self.local_officials
            if state[0] is not officials or state[1] != len(officials):
                # 地方流程内的招募、贬谪补缺、进士授地方官均向列表追加；
                # 列表整体替换（如跨系统升迁/读档）亦在此处安全重建。
                first_by_id = {}
                for official in officials:
                    first_by_id.setdefault(official.id, official)
                state = (officials, len(officials), first_by_id)
                self._local_official_lookup_state = state
            try:
                return state[2].get(oid)
            except TypeError:
                # 保留原线性实现对不可哈希查询值的「未找到」行为。
                for official in officials:
                    if official.id == oid:
                        return official
                return None
        for o in self.local_officials:
            if o.id == oid:
                return o
        return None

    def get_local_official_by_minister_id(self, mid):
        """据朝臣 id 反查其贬谪出京后的地方官（供跨系统履历/弹窗用）。

        支持多跳转任：若此人已再次升迁回朝，则返回到期终对应的地方官（可能为空）。
        """
        if mid is None:
            return None
        # 现任地方官直接按 from_minister_id 匹配
        for o in self.local_officials:
            if getattr(o, "from_minister_id", None) == mid:
                return o
        # 多跳：按身份账追溯
        for o in self.local_officials:
            if mid in getattr(o, "person_ids", {o.id}):
                return o
        return None

    def get_local_official_by_person_ids(self, person_ids):
        """按身份账任意 id 集反查当前地方官对象。"""
        if not person_ids:
            return None
        ids = set(person_ids)
        for o in self.local_officials:
            if o.id in ids or ids & getattr(o, "person_ids", {o.id}):
                return o
        return None

    def get_post_official(self, region, post, seat=0):
        oid = self.local_posts.get((region, post, seat))
        return self.get_official_by_id(oid)

    def _local_post_keys(self):
        keys = [(area, POST_ZONGDU, 0) for area in ZONGDU_AREAS]
        for region in REGIONS:
            for post, seat in region_seats(region):
                keys.append((region, post, seat))
        return keys

    def _local_gov_avg_ability(self):
        """在职地方官均能力（1–9）；未组建时返回中平 5.0。"""
        abilities = []
        for key in self._local_post_keys():
            o = self.get_post_official(*key)
            if o is not None and o.is_alive and not o.retired:
                abilities.append(o.ability)
        if not abilities:
            return 5.0
        return sum(abilities) / len(abilities)

    def _best_eligible_for_post(self, post):
        """资历达标（任下级职满最短任期、能力高出该职门槛一级、仕途满足要求）
        的最优候选人，供升任 post。巡抚自布政使、布政使自按察使、
        按察使自知府/府尹擢。"""
        sources = LOCAL_PROMOTION_SOURCE.get(post, ())
        if not sources:
            return None
        best = None
        for key in self._local_post_keys():
            region, src_post, seat = key
            if src_post not in sources:
                continue
            o = self.get_post_official(region, src_post, seat)
            if o is None or not o.is_alive or o.retired:
                continue
            if o.ability < self._min_ability_for_local_post(post) + 1:
                continue
            if self.year - o.post_since_year < local_min_term(src_post):
                continue
            # 升任后，仕途年数须不低于该职门槛
            if self.year - o.entry_year < self._min_career_before_local_post(post):
                continue
            if best is None or o.ability > best.ability or (
                o.ability == best.ability
                and (self.year - o.post_since_year)
                > (self.year - best.post_since_year)
            ):
                best = o
        return best

    # —— 组建与补员 ——

    def _min_career_before_local_post(self, post):
        """就任该职前至少须有的仕途年数（自初仕起算）。"""
        if post == POST_ZONGDU:
            return 20
        if post == POST_XUNFU:
            return 18
        if post == POST_BUZHENGSHI:
            return 15
        if post == POST_ANCHASHI or post == POST_FUYIN:
            return 13
        return 12

    def _min_ability_for_local_post(self, post):
        """该职最低材具门槛。"""
        if post == POST_ZONGDU:
            return 5
        if post == POST_XUNFU or post == POST_BUZHENGSHI or post == POST_FUYIN:
            return 4
        return 3

    def _roll_local_entry_year(self, age, post, prior_tenure=0):
        """据现年、官职与已任年数，回溯初仕年。

        地方官由科举历练而来，不可「初释褐即任知府」。
        初仕约 22–30 岁；任知府至少约 12 年仕途、府尹/按察使 13 年、
        布政使 15 年、巡抚 18 年、总督 20 年。
        """
        min_before_post = self._min_career_before_local_post(post)
        tenure = max(0, int(prior_tenure))
        min_total_career = min_before_post + tenure
        earliest_entry_age = 22
        latest_entry_age = age - min_total_career
        if latest_entry_age < earliest_entry_age:
            # 年龄撑不起「初仕上限 + 授职最低资历」：初仕提前（不低于 18），
            # 保证仕途年数达标；recruit_official 已保证 age ≥ 18 + min_total
            entry_age = max(18, latest_entry_age)
        else:
            span = latest_entry_age - earliest_entry_age
            entry_age = earliest_entry_age + (
                math.floor(random.random() * (span + 1)) if span > 0 else 0
            )
        return self.year - (age - entry_age)

    def _apply_local_post_floor(self, o, post):
        """高位能力保底：巡抚/府尹不得过庸。"""
        floor = self._min_ability_for_local_post(post)
        if o.ability < floor:
            o.ability = floor + math.floor(random.random() * max(1, 9 - floor + 1))
            o.ability = min(9, max(floor, o.ability))

    def recruit_official(self, post, region, seat=0,
                         min_age=38, max_age=52, prior_tenure=0):
        """招募一名地方官就任某政区某职（default 按知府资历）。

        府级席位的 seat 为府名（专名），并写入 prefecture。
        """
        age = min_age + math.floor(random.random() * (max_age - min_age + 1))
        tenure = max(0, int(prior_tenure))
        min_age_needed = 18 + self._min_career_before_local_post(post) + tenure
        if age < min_age_needed:
            age = min_age_needed
        birth_year = self.year - age
        entry_year = self._roll_local_entry_year(age, post, prior_tenure=tenure)
        # 散进士回溯：中后期招募的守臣多为科第出身（见 exam.py）
        entry_year, exam_origin = self.roll_recruit_jinshi_origin(entry_year, birth_year)
        prefecture = seat if isinstance(seat, str) else ""
        o = LocalOfficial(
            self.next_official_id,
            self.generate_minister_name(),
            birth_year,
            entry_year,
            post,
            region,
            prefecture,
        )
        o.exam_origin = exam_origin
        # 科第渊源：得科第者 entry_year 已对齐科年（同年网络之据，见 party.py）
        o.exam_year = entry_year if exam_origin else None
        # 籍贯：招募者无从考据，随机行省（释褐者随登科录带入）
        o.origin = random.choice(REGIONS)
        self._apply_local_post_floor(o, post)
        post_since = self.year - tenure
        min_before = self._min_career_before_local_post(post)
        earliest_post = entry_year + min_before
        if post_since < earliest_post:
            post_since = earliest_post
        if post_since > self.year:
            post_since = self.year
        o.post_since_year = post_since
        # 回溯初等官职履历：守臣多起家州县（知县→知州→……），
        # 藩臬督抚间有自郎署/科道转任者
        if post in (POST_ZONGDU, POST_XUNFU):
            track = random.choice(("local", "bu", "kedao"))
            mid_bases = ("布政使", "侍郎", "按察使")
        elif post in (POST_BUZHENGSHI, POST_ANCHASHI):
            track = "local"
            mid_bases = ("知府", "按察司副使")
        else:
            track = random.choice(("local", "local", "bu"))
            mid_bases = ("按察司副使", "郎中")
        self.backfill_junior_career(
            o, entry_year, post_since, track=track, mid_bases=mid_bases,
        )
        o.age = age
        # 终年须晚于「现职起算之年」时的年龄，避免开局回溯后立刻卒于任
        age_at_post = post_since - birth_year
        min_death = max(age, age_at_post) + 2
        if o.death_age < min_death:
            o.death_age = min_death + math.floor(random.random() * 8)
        self.next_official_id += 1
        self.local_officials.append(o)
        self.local_posts[(region, post, seat)] = o.id
        self._open_local_term(o, region, post, seat, start_year=post_since)
        return o

    def init_local_gov(self):
        """开国组建地方：蓟辽/宣大/三边/两广/川湖贵各置总督；
        两京一十三省各授一巡抚（直隶不设藩臬，十三省另授布政使、按察使）；
        各府置守臣（京府为府尹，列郡为知府）。"""
        if not getattr(self, "local_post_history", None):
            self.local_post_history = empty_local_post_history()
        for area in ZONGDU_AREAS:
            prior = 1 + math.floor(random.random() * 6)
            self.recruit_official(POST_ZONGDU, area, seat=0,
                                  min_age=48, max_age=60, prior_tenure=prior)
        for region, fus in REGION_FU.items():
            prior = 1 + math.floor(random.random() * 6)
            self.recruit_official(POST_XUNFU, region, seat=0,
                                  min_age=45, max_age=58, prior_tenure=prior)
            if region in PROVINCES:
                prior = 1 + math.floor(random.random() * 6)
                self.recruit_official(POST_BUZHENGSHI, region, seat=0,
                                      min_age=43, max_age=55, prior_tenure=prior)
                prior = 1 + math.floor(random.random() * 6)
                self.recruit_official(POST_ANCHASHI, region, seat=0,
                                      min_age=40, max_age=52, prior_tenure=prior)
            for fu in fus:
                post = fu_post(fu)
                lo, hi = (42, 54) if post == POST_FUYIN else (38, 50)
                prior = 1 + math.floor(random.random() * 6)
                self.recruit_official(post, region, seat=fu,
                                      min_age=lo, max_age=hi, prior_tenure=prior)

    # —— 朝堂→地方贬谪通道 ——

    def _find_local_key(self, o):
        """据地方官对象反查其在 local_posts 中的席位键。"""
        for key, oid in self.local_posts.items():
            if oid == o.id:
                return key
        return None

    def _minister_to_local(self, m, post, region, seat=0):
        """朝臣（被罢/外放）转任地方官：继承姓名/生年/初仕/能力/天寿。"""
        prefecture = seat if isinstance(seat, str) else ""
        o = LocalOfficial(
            self.next_official_id,
            m.name,
            m.birth_year,
            m.entry_year,
            post,
            region,
            prefecture,
        )
        self.next_official_id += 1
        o.ability = m.ability
        o.death_age = m.death_age
        o.age = m.age
        o.death_year = m.death_year
        o.post_since_year = self.year
        o.from_minister_id = m.id
        o.ambition = getattr(m, "ambition", 5)
        o.integrity = getattr(m, "integrity", 5)
        o.exam_origin = getattr(m, "exam_origin", "")
        o.exam_year = getattr(m, "exam_year", None)
        o.origin = getattr(m, "origin", "")
        # 终身性情与已有字号随人转移；旧数据无可用字段时保留构造默认。
        personality = getattr(m, "personality", None)
        if isinstance(personality, list):
            o.personality = list(personality)
        for field in ("zi", "nickname", "hao"):
            value = getattr(m, field, None)
            if isinstance(value, str):
                setattr(o, field, value)
        # 党籍随人转移（朋党跨朝堂/地方不因贬谪而脱党）
        o.party_id = getattr(m, "party_id", None)
        # 身份账：继承原朝臣历次 id（含其升迁来源），保证跨系统任意反查
        o.person_ids = set(getattr(m, "person_ids", {m.id})) | {o.id}
        # 初等官职履历随人转移（升迁/贬谪不丢履历）
        o.junior_terms = list(getattr(m, "junior_terms", None) or [])
        return o

    def _fill_vacancy_with_minister(self, post, region, seat):
        """朝堂→地方贬谪通道：以被罢黜/外放的朝臣补地方虚位。成功返回 True。"""
        candidates = [
            m for m in self.ministers
            if getattr(m, "available_local", False) and m.is_alive
        ]
        if not candidates:
            return False
        # 高位（巡抚/布政使）须能力较高且资历足够；按察使/府尹/知府要求较低
        min_ab = self._min_ability_for_local_post(post)
        if post == POST_XUNFU:
            min_ab += 1
        candidates = [
            m for m in candidates
            if m.ability >= min_ab
            and (self.year - m.entry_year) >= self._min_career_before_local_post(post)
        ]
        if not candidates:
            return False
        candidates.sort(key=lambda m: (-m.ability, m.birth_year))
        m = candidates[0]
        # 移出朝臣簿（其朝堂任期已在 _remove_from_post 闭合）
        m.available_local = False
        self.ministers = [x for x in self.ministers if x.id != m.id]
        # 转入地方簿
        o = self._minister_to_local(m, post, region, seat)
        self.local_officials.append(o)
        self.local_posts[(region, post, seat)] = o.id
        self._open_local_term(o, region, post, seat)
        self._append_local_event(
            f"{local_post_display(region, post, seat)}出缺，"
            f"起废闲居大臣{m.name}出补其任，以裨地方。"
        )
        return True

    # —— 年度演化 ——

    def gamemin_local_gov(self):
        """每年：老/病/政争去职 → 任期考绩 → 候擢池维护 → 林下终老 → 递补 → 政绩与民变。"""
        if not self.local_posts:
            return
        self._local_official_lookup_begin()
        try:
            self._local_gov_aging_and_exit()
            self._local_gov_term_reassign()
            self._pending_court_pool_maintenance()
            self._local_gov_offstage_deaths()
            self._local_gov_fill_vacancies()
            self._local_gov_merit()
            self._local_gov_events()
        finally:
            self._local_official_lookup_end()

    def _local_gov_aging_and_exit(self):
        for key in list(self.local_posts.keys()):
            oid = self.local_posts.get(key)
            o = self.get_official_by_id(oid)
            if o is None or not o.is_alive or o.retired:
                continue
            region, post, seat = key
            o.age = self.year - o.birth_year
            if o.age >= o.death_age:
                reason = "暴卒" if random.random() < 0.08 else "卒"
                self._remove_local_official(o, key, reason)
                if post in (POST_ZONGDU, POST_XUNFU, POST_BUZHENGSHI, POST_FUYIN):
                    shi = f"，谥{o.shihao}" if o.shihao else ""
                    self._append_local_event(
                        fl.local_official_die_text(
                            local_post_display(region, post, seat), o.name, shi
                        ),
                        official=o,
                    )
                continue
            if o.age >= LOCAL_RETIRE_AGE:
                chance = 0.10 + 0.05 * (o.age - LOCAL_RETIRE_AGE)
                if o.age >= LOCAL_RETIRE_FORCE_AGE or random.random() < chance:
                    reason = random.choice(["致仕", "病免"])
                    self._remove_local_official(o, key, reason)
                    if post in (POST_ZONGDU, POST_XUNFU, POST_FUYIN):
                        self._append_local_event(
                            fl.local_official_retire_text(
                                local_post_display(region, post, seat), o.name
                            ),
                            official=o,
                        )
                    continue
            # 中途：丁忧、病免、劾罢、罢黜
            if random.random() < 0.03:
                reason = random.choice(["丁忧", "病免", "劾罢", "罢"])
                self._remove_local_official(o, key, reason)

    def _local_gov_term_reassign(self):
        """任期考绩：满最短任期后，逐年按材具/政绩升迁、调任或罢黜。

        卓异者不入「假升迁」：总督/巡抚/布政使/按察使/府尹/知府治绩为最者
        征诣阙下，入候擢池待朝堂虚位擢用（_promote_local_to_court），
        原任所以「升迁」闭合并腾出席位；庸劣者罢黜；中平者真调任他省
        同职（_transfer_local_official：空缺迁补，无缺则对调；两头闭账
        开账，人才不灭失；皆无则致仕）。
        """
        awaiting_now = self._awaiting_pool()
        for key in list(self.local_posts.keys()):
            oid = self.local_posts.get(key)
            o = self.get_official_by_id(oid)
            if o is None or not o.is_alive or o.retired:
                continue
            region, post, seat = key
            tenure = self.year - o.post_since_year
            min_term = local_min_term(post)
            if tenure < min_term:
                continue
            chance = TERM_END_BASE + (tenure - min_term) * TERM_END_EXTRA
            if random.random() >= chance:
                continue
            is_distinct = (
                o.ability >= 7 and o.merit >= (
                    1 if post in (POST_ZONGDU, POST_XUNFU) else 2
                )
            )
            if is_distinct and len(awaiting_now) < 3:
                # 征诣阙下，候朝堂擢用（池满则留任，来岁再议）
                self._close_local_term(o, key, "升迁")
                self.local_posts[key] = None
                o.awaiting_court = True
                o.awaiting_since_year = self.year
                awaiting_now.append(o)
                if post in (POST_ZONGDU, POST_XUNFU, POST_BUZHENGSHI):
                    self._append_local_event(
                        f"{local_post_display(region, post, seat)}{o.name}治行优异，征诣阙下，候朝堂擢用。"
                    )
            elif o.ability <= 3 or o.merit <= -2:
                reason = random.choice(["罢", "劾罢"])
                self._remove_local_official(o, key, reason)
            else:
                new_key, swap = self._transfer_local_official(o, key)
                if new_key is not None and post in (POST_ZONGDU, POST_XUNFU):
                    old_display = local_post_display(region, post, seat)
                    if swap is None:
                        self._append_local_event(
                            f"{old_display}{o.name}考满，"
                            f"调任{local_post_display(*new_key)}。"
                        )
                    else:
                        partner, p_old_key = swap
                        self._append_local_event(
                            f"{old_display}{o.name}考满，"
                            f"与{local_post_display(*p_old_key)}{partner.name}对调。"
                        )
                elif new_key is None:
                    # 他省同职无缺亦无可对调（残局偶发），退而致仕
                    self._remove_local_official(o, key, "致仕")

    def _awaiting_pool(self):
        """候擢池：治绩征诣阙下、离任待朝堂擢用者。"""
        return [
            o for o in self.local_officials
            if getattr(o, "awaiting_court", False)
            and o.is_alive and not o.retired
        ]

    def _best_awaiting_for_post(self, post):
        """候擢池中堪任该职者：资历/能力达标、年齿未衰，择最优。

        外补不降逾一级：巡抚候阙者不补按察使之缺（资地相称，史称「外补」
        多为平级或降一级）。
        """
        best = None
        target_rank = LOCAL_POST_RANK.get(post, 0)
        for o in self._awaiting_pool():
            if (self.year - o.birth_year) > 62:
                continue
            # 降逾一级不补：巡抚至多外补布政使，布政使至多外补按察使
            if LOCAL_POST_RANK.get(o.post, 0) - target_rank > 1:
                continue
            if self.year - o.entry_year < self._min_career_before_local_post(post):
                continue
            if o.ability < self._min_ability_for_local_post(post):
                continue
            if best is None or (o.ability, o.merit) > (best.ability, best.merit):
                best = o
        return best

    def _pending_court_pool_maintenance(self):
        """候擢池维护：计龄；病卒、老至、久候无成者出池。

        候阙逾六年者外补——候擢池成员优先补地方虚位（见
        _local_gov_fill_vacancies），此处只处理彻底出池者。
        """
        for o in list(self.local_officials):
            if not getattr(o, "awaiting_court", False):
                continue
            if not o.is_alive or o.retired:
                o.awaiting_court = False
                continue
            o.age = self.year - o.birth_year
            if o.age >= o.death_age:
                o.is_alive = False
                o.death_year = self.year
                o.awaiting_court = False
                self._grant_local_official_shihao(o)
                continue
            if o.age >= LOCAL_RETIRE_AGE:
                o.retired = True
                o.awaiting_court = False
                if o.post in (POST_ZONGDU, POST_XUNFU, POST_BUZHENGSHI):
                    self._append_local_event(
                        f"前{local_official_title(o)}候阙岁久，年齿浸衰，诏许致仕。",
                        official=o,
                    )
                continue
            if self.year - getattr(o, "awaiting_since_year", self.year) >= 6:
                o.retired = True
                o.awaiting_court = False
                if o.post in (POST_ZONGDU, POST_XUNFU, POST_BUZHENGSHI):
                    self._append_local_event(
                        f"前{local_official_title(o)}久候阙下，终不得一官，怏怏归里。",
                        official=o,
                    )

    def _local_gov_offstage_deaths(self):
        """去职仍在世者林下终老：继续计龄，至天年而卒。"""
        for o in self.local_officials:
            if not o.is_alive or not o.retired:
                continue
            o.age = self.year - o.birth_year
            if o.age >= o.death_age:
                o.is_alive = False
                o.death_year = self.year
                self._grant_local_official_shihao(o)

    def _local_gov_fill_vacancies(self):
        """递补：先高职后低职——总督 → 巡抚 → 布政使 → 按察使 → 府尹。

        升迁腾出的下级席位可能早于当前遍历位置，同遍招募会漏掉该位，
        故按职级自高到低逐职完成全部擢升，再统一补缺。空缺优先用被罢黜
        朝臣（贬谪通道），次用候擢池久候者（外补），再擢下一级在任者，
        知府之缺可由候铨进士释褐外授，最后招募新人。
        """
        # 高位在职者升迁腾位：逐级擢升（总督自巡抚、巡抚自布政使……）
        for post in (POST_ZONGDU, POST_XUNFU, POST_BUZHENGSHI, POST_ANCHASHI, POST_FUYIN):
            for key in self._local_post_keys():
                region, key_post, seat = key
                if key_post != post:
                    continue
                if self.local_posts.get(key) is not None:
                    continue
                best = self._best_eligible_for_post(post)
                if best is not None:
                    self._move_local_official(best, key)
                    if post == POST_ZONGDU:
                        self._append_local_event(
                            f"以{best.province}巡抚{best.name}整饬边备有功，"
                            f"擢总督{region}军务，兼右副都御史。"
                        )
                    else:
                        self._append_local_event(
                            f"擢{local_official_title(best)}为"
                            f"{local_post_display(region, post, seat)}，朝廷以之善治。"
                        )

        for key in self._local_post_keys():
            region, post, seat = key
            if self.local_posts.get(key) is not None:
                continue
            if self._fill_vacancy_with_minister(post, region, seat):
                continue
            pool_cand = self._best_awaiting_for_post(post)
            if pool_cand is not None:
                self._seat_awaiting_official(pool_cand, key)
                if post == POST_XUNFU:
                    self._append_local_event(
                        f"起候阙旧臣{pool_cand.name}巡抚{region}，资地相称。"
                    )
                continue
            if post == POST_ZHIFU:
                # 知府之缺：进士候选久者亦得外授（科第正途），再行招募
                if self._appoint_scholar_to_local(post, region, seat):
                    continue
                self.recruit_official(post, region, seat=seat,
                                      min_age=38, max_age=52)
            elif post == POST_FUYIN:
                self.recruit_official(post, region, seat=seat,
                                      min_age=42, max_age=54)
            else:
                self.recruit_official(post, region, seat=seat,
                                      min_age=38, max_age=52)

    def _seat_awaiting_official(self, o, new_key):
        """候擢池成员外补/起任地方虚位：出池、就席、开新任期。"""
        o.awaiting_court = False
        self.local_posts[new_key] = o.id
        o.post = new_key[1]
        o.province = new_key[0]
        o.prefecture = new_key[2] if isinstance(new_key[2], str) else ""
        o.post_since_year = self.year
        self._apply_local_post_floor(o, new_key[1])
        self._open_local_term(o, *new_key)

    def _move_local_official(self, o, new_key, exit_reason="升迁"):
        """在任地方官移任（升迁/调任）：须先寻得现席，防误清他人席位。"""
        old_key = self._find_local_key(o)
        if old_key is None:
            return
        self._close_local_term(o, old_key, exit_reason)
        self.local_posts[old_key] = None
        self.local_posts[new_key] = o.id
        o.post = new_key[1]
        o.province = new_key[0]
        o.prefecture = new_key[2] if isinstance(new_key[2], str) else ""
        o.post_since_year = self.year
        self._apply_local_post_floor(o, new_key[1])
        self._open_local_term(o, *new_key)

    def _transfer_local_official(self, o, key):
        """考满中平者真调任他省同职：先迁他省空缺，无缺则与他省在任者对调。

        返回 (new_key, swap)：swap 为 (对方, 对方原席) 或 None（空缺迁补）；
        new_key 为 None 表示他省同职既无空缺亦无可对调者（残局偶发），
        调用方退而致仕。
        """
        region, post, _ = key
        vacancies = []
        partners = []
        for k in self._local_post_keys():
            if k[1] != post or k[0] == region:
                continue
            oid = self.local_posts.get(k)
            if oid is None:
                vacancies.append(k)
                continue
            p = self.get_official_by_id(oid)
            if (p is not None and p.is_alive and not p.retired
                    and self.year - p.post_since_year >= 1):
                partners.append((k, p))
        if vacancies:
            new_key = random.choice(vacancies)
            self._move_local_official(o, new_key, "调任")
            return new_key, None
        if partners:
            p_key, p = random.choice(partners)
            # 对调：双方同时离席互换；_move_local_official 依赖在位映射，
            # 一方先行落席会使另一方「无席可寻」，故两头闭账后手工互易
            self._close_local_term(o, key, "调任")
            self._close_local_term(p, p_key, "调任")
            self.local_posts[key] = p.id
            self.local_posts[p_key] = o.id
            for off, new_key in ((o, p_key), (p, key)):
                off.province = new_key[0]
                off.prefecture = (
                    new_key[2] if isinstance(new_key[2], str) else ""
                )
                off.post_since_year = self.year
                self._open_local_term(off, *new_key)
            return p_key, (p, p_key)
        return None, None

    def _local_gov_merit(self):
        """政绩累计：贤能加绩，庸劣减绩（候擢者离任在途，不计）。"""
        for o in self.local_officials:
            if not o.is_alive or o.retired:
                continue
            if getattr(o, "awaiting_court", False):
                continue
            if o.ability >= 6:
                o.merit += 1
            elif o.ability <= 3:
                o.merit -= 1

    def _local_gov_events(self):
        """地方民情：贪墨、善政、民变（皆扣/益国运，入纪事）。

        贪墨系于清望（integrity≤3 者手滑），善政须才望兼备
        （能力≥7 且清望≥5——能吏而贪者不立德政碑）。
        两京一十三省府至百余，若一府一概率则纪事泛滥，故守臣
        （府尹/知府）之事发概率远低于藩臬（见 LOCAL_EVENT_CHANCE）；
        民变仍系巡抚之责。
        """
        for key in self._local_post_keys():
            region, post, seat = key
            o = self.get_post_official(*key)
            if o is None or not o.is_alive or o.retired:
                continue
            tenure = self.year - o.post_since_year
            chance = LOCAL_EVENT_CHANCE.get(post, 0.04)
            integrity = getattr(o, "integrity", 5)
            if integrity <= 3 and random.random() < chance:
                self.dynasty_hp = max(1.0, self.dynasty_hp - 1.5)
                o.merit -= 2
                # 贪墨之讥：民间自有公论（「钱痨」「某剥皮」之流）
                if not getattr(o, "nickname", "") and random.random() < 0.5:
                    o.nickname = fl.tanguan_nickname(self.infer_surname_from_name(o.name))
                if post in (POST_ZHIFU, POST_FUYIN):
                    self.record_person_event(
                        f"御史巡按{region}，发{post_with_seat(post, seat)}{o.name}贪墨案，"
                        f"诏逮下狱。",
                        subject=o.name,
                        subject_role=post_with_seat(post, seat),
                    )
                else:
                    self.record_person_event(
                        f"御史按{region}，发守臣{o.name}贪墨案，诏逮下狱。",
                        subject=o.name,
                        subject_role=f"{region}{post}",
                    )
            elif o.ability >= 7 and integrity >= 4 and tenure >= 3 and random.random() < chance * 1.25:
                self.dynasty_hp = min(100.0, self.dynasty_hp + 1.5)
                o.merit += 2
                # 清官之目：百姓奉以「青天」之号（立德政碑者十之四五）
                if not getattr(o, "nickname", "") and random.random() < 0.45:
                    o.nickname = fl.qingguan_nickname(self.infer_surname_from_name(o.name))
                if post in (POST_ZHIFU, POST_FUYIN):
                    self.record_person_event(
                        f"{seat}境内大治，百姓为{o.post}{o.name}立德政碑。",
                        subject=o.name,
                        subject_role=post_with_seat(post, seat),
                    )
                else:
                    self.record_person_event(
                        f"{region}境内大治，百姓为{o.post}{o.name}立德政碑。",
                        subject=o.name,
                        subject_role=f"{region}{post}",
                    )
            elif (post == POST_XUNFU and self.dynasty_hp < 30
                    and o.ability <= 4 and random.random() < 0.05):
                self.dynasty_hp = max(1.0, self.dynasty_hp - 2)
                o.merit -= 1
                self._append_local_event(
                    fl.local_minbian_text(region, o.name),
                    official=o,
                )

    # —— 身后谥号 ——

    def _grant_local_official_shihao(self, o):
        """身后追谥（复用朝臣谥号池，独立查重）。

        清望与才具并衡：极品之谥（文正等）须才著而名节无亏。
        """
        if o.shihao:
            return
        integrity = getattr(o, "integrity", 5)
        if o.ability >= 7 and integrity >= 6 and random.random() < 0.35:
            pool = MINISTER_SHIHAO_TOP
        elif o.ability >= 5 and integrity > 3:
            pool = MINISTER_SHIHAO_COMMON
        elif integrity <= 3:
            pool = MINISTER_SHIHAO_MODEST
        else:
            pool = MINISTER_SHIHAO_COMMON if o.ability >= 5 else MINISTER_SHIHAO_MODEST
        used = self.used_local_shihao
        candidates = [s for s in pool if s not in used]
        if not candidates:
            candidates = list(dict.fromkeys(
                MINISTER_SHIHAO_COMMON + MINISTER_SHIHAO_MODEST
            ))
        o.shihao = random.choice(candidates)
        used.add(o.shihao)

    # —— 任期账 ——

    def _new_local_record(self, o):
        return {
            "mid": o.id,
            "name": o.name,
            "ability": o.ability,
            "province": o.province,
            "post": o.post,
            "seat": getattr(o, "prefecture", ""),
            "start_year": self.year,
            "end_year": None,
            "exit": "",
        }

    def _open_local_term(self, o, region, post, seat, start_year=None):
        key = (region, post, seat)
        hist = self.local_post_history.setdefault(key, [])
        rec = self._new_local_record(o)
        if start_year is not None:
            rec["start_year"] = start_year
        rec["province"] = region
        rec["post"] = post
        rec["seat"] = seat if isinstance(seat, str) else ""
        rec["ability"] = o.ability
        hist.append(rec)

    def _close_local_term(self, o, key, exit_reason):
        hist = self.local_post_history.get(key) or []
        for i in range(len(hist) - 1, -1, -1):
            rec = hist[i]
            if rec.get("mid") == o.id and rec["end_year"] is None:
                if exit_reason == "升迁" and rec["start_year"] == self.year:
                    hist.pop(i)
                else:
                    rec["end_year"] = self.year
                    rec["exit"] = exit_reason
                break

    def _remove_local_official(self, o, key, exit_reason, event_text=None):
        """统一卸任：闭合任期、清空席位、按去向处理生死/致仕。"""
        self.local_posts[key] = None
        self._close_local_term(o, key, exit_reason)
        if exit_reason in EXIT_DEATH_LIKE:
            o.is_alive = False
            o.death_year = self.year
            o.retired = True
            if exit_reason not in EXIT_NO_SHIHAO:
                self._grant_local_official_shihao(o)
        else:
            o.retired = True
            # 致仕/病免：归里林下，或自取别号（与朝臣同风）
            if exit_reason in ("致仕", "病免") and not getattr(o, "hao", "") \
                    and random.random() < 0.4:
                o.hao = fl.roll_hao()
        if event_text:
            self._append_local_event(event_text)

    def _append_local_event(self, text, official=None):
        """地方纪事：结构同 event_happen()，自动流入纪事表。

        仅明确绑定人物的退亡、致仕、民变等纪事补入身份账与绝对纪年；
        纯政区/匿名纪事继续按旧格式落账，供旧档兼容逻辑降级处理。
        """
        time_str = self.era_time_now()
        entry = {
            "time": time_str,
            "emperor": self.emperor_zunhao or self.emperor or "",
            "emperor_id": self.emperor_id,
            "event": text,
        }
        official_id = getattr(official, "id", None)
        official_name = getattr(official, "name", None)
        if official_id is not None and isinstance(official_name, str) and official_name:
            entry["year"] = self.year
            entry["people"] = [{"id": official_id, "name": official_name}]
        self.event_happened.append(entry)
