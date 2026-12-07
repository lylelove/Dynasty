# -*- coding: utf-8 -*-
"""科举系统：三年一科（会试+殿试）开科取士、恩科与科场案、候铨进士
老化、及第即授初等官职（修撰/编修/庶吉士/主事/知县等）、考满循资升转、
释褐擢用（知府外放 / 卿贰擢用），进士经升迁链可至封疆拜相。"""
import math
import random

from dynasty.models import (
    LocalOfficial, Minister, Scholar, SCHOLAR_STATUS_AGED_OUT,
    SCHOLAR_STATUS_APPOINTED, SCHOLAR_STATUS_DEAD, SCHOLAR_STATUS_WAITING,
)
from dynasty.mixins.career import PROV_BASES, junior_base
from dynasty.mixins.court import (
    POST_LIBU_SHANGSHU, POST_SHOUFU, post_display,
)
from dynasty.mixins.local_gov import POST_ZHIFU, REGIONS, post_with_seat
from dynasty import flavor as fl

# 三年一科：开局之年（year=0）为开国，次年初开恩例之科；此后每逢 year % 3 == 1
EXAM_INTERVAL = 3
EXAM_FIRST_YEAR = 1

# 每科入登科录（受跟踪）人数：一甲 3 人，二甲 4–6 人，三甲 2–4 人
TIANYA_COUNT = 3
ERJIA_MIN, ERJIA_MAX = 4, 6
SANJIA_MIN, SANJIA_MAX = 2, 4
# 取士总数（风味数）：含未入登科录的bulk进士
TOTAL_MIN, TOTAL_MAX = 220, 350

# 才学（ability）区间：一甲 7–9（状元取三者之最），二甲 5–8，三甲 3–6
TIANYA_AB_RANGE = (7, 9)
ERJIA_AB_RANGE = (5, 8)
SANJIA_AB_RANGE = (3, 6)

# 候铨池：逾此龄未释褐者「老于候选」，不再入铨选
SCHOLAR_AGED_OUT_AGE = 55

# 恩科：新君即位，诏开恩科以示庆成（次年开科）
ENKE_CHANCE = 0.30
# 科场案：主上暗弱（能力≤3）时每年小概率事发，主考获罪
SCANDAL_EMPEROR_AB_MAX = 3
SCANDAL_CHANCE = 0.03
SCANDAL_LOOKBACK_YEARS = 2

# 释褐年龄上限（地方 / 朝堂）
SCHOLAR_LOCAL_MAX_AGE = 50
SCHOLAR_COURT_MIN_AGE = 30
SCHOLAR_COURT_MAX_AGE = 58

# 散进士回溯：登科录外 bulk 进士的科名分布（二甲后段三成、三甲七成）
BULK_ERJIA_CHANCE = 0.30
BULK_ERJIA_RANK_MIN, BULK_ERJIA_RANK_MAX = 14, 90
BULK_SANJIA_RANK_MIN, BULK_SANJIA_RANK_MAX = 20, 99

# 天干地支（科份命名用，如「壬戌科」；开局年定为甲子）
TIANGAN = "甲乙丙丁戊己庚辛壬癸"
DIZHI = "子丑寅卯辰巳午未申酉戌亥"

_CN_DIGITS = "零一二三四五六七八九"


def _cn_num(n):
    """小数字转汉字（一、十二、二十三），供二甲第几名等文案。"""
    if n <= 0 or n >= 100:
        return str(n)
    if n < 10:
        return _CN_DIGITS[n]
    if n == 10:
        return "十"
    if n < 20:
        return "十" + _CN_DIGITS[n % 10]
    tens, ones = divmod(n, 10)
    return _CN_DIGITS[tens] + "十" + (_CN_DIGITS[ones] if ones else "")


def exam_ganzhi_label(year):
    """科份干支名：开局年为甲子年，故以 year 对 60 甲子取余。"""
    return TIANGAN[year % 10] + DIZHI[year % 12] + "科"


def scholar_rank_display(s):
    """名次文案：状元 / 榜眼 / 探花 / 二甲第X名 / 三甲第X名。"""
    if s.rank == 1:
        return "状元"
    if s.rank == 2:
        return "榜眼"
    if s.rank == 3:
        return "探花"
    tier_cn = {1: "一甲", 2: "二甲", 3: "三甲"}.get(s.tier, "")
    return f"{tier_cn}第{_cn_num(s.rank)}名"


def scholar_tier_display(tier):
    """等第出身：一甲赐进士及第，二甲赐进士出身，三甲赐同进士出身。"""
    return {1: "赐进士及第", 2: "赐进士出身", 3: "赐同进士出身"}.get(tier, "赐同进士出身")


def bulk_rank_display(tier, rank):
    """散进士科名文案：二甲第X名 / 三甲第X名（登科录外的 bulk 进士）。"""
    tier_cn = {2: "二甲", 3: "三甲"}.get(tier, "三甲")
    return f"{tier_cn}第{_cn_num(rank)}名"


def scholar_waiting_status_display(s):
    """候铨池内的现任身份：以所授初等官职为实（旧档无职者退回风味称谓）。"""
    post = getattr(s, "junior_post", "")
    if post:
        if junior_base(post) in PROV_BASES and getattr(s, "junior_province", ""):
            return f"{s.junior_province}{post}"
        return post
    if s.tier == 1:
        return "翰林院修撰" if s.rank == 1 else "翰林院编修"
    if s.tier == 2:
        return "观政进士"
    return "候铨进士"


class ExamMixin:
    """科举：开科取士、恩科与科场案、候铨进士的维护与释褐入仕。"""

    # —— 查询 ——

    def get_scholar_by_id(self, sid):
        if sid is None:
            return None
        for s in self.scholars:
            if s.id == sid:
                return s
        return None

    def get_waiting_scholars(self):
        """本年可铨进士；补缺早于池维护，须按实龄排除已到天年/逾龄者。

        这里只筛选，不提前落状态或闭账，仍由年度池维护统一办理。
        """
        return [
            s for s in self.scholars
            if s.is_alive and s.status == SCHOLAR_STATUS_WAITING
            and self.year - s.birth_year < s.death_age
            and self.year - s.birth_year <= SCHOLAR_AGED_OUT_AGE
        ]

    def scholar_exam_origin(self, s):
        """科举出身文案：如「壬戌科状元」「壬戌科二甲第十二名」。"""
        return exam_ganzhi_label(s.exam_year) + scholar_rank_display(s)

    # —— 组建 ——

    def init_exam(self):
        """开局定科：次年首开科举，此后三年一科。"""
        self.exam_last_emperor_id = self.emperor_id
        self.next_exam_year = EXAM_FIRST_YEAR
        self._enke_pending = False

    def _pick_chief_examiner(self):
        """主考官：礼部尚书知贡举；虚位则首辅；再虚位则翰林宿儒（风味）。"""
        m = self.get_post_holder(POST_LIBU_SHANGSHU)
        if m is not None and m.is_alive and not m.retired:
            return m, POST_LIBU_SHANGSHU
        m = self.get_shoufu()
        if m is not None and m.is_alive and not m.retired:
            return m, POST_SHOUFU
        return None, None

    def _roll_exam_age(self):
        """登科年龄：多在弱冠至而立，间有不惑方成进士者。"""
        r = random.random()
        if r < 0.55:
            return 22 + math.floor(random.random() * 8)    # 22–29 少年得意
        if r < 0.90:
            return 30 + math.floor(random.random() * 8)    # 30–37 春秋鼎盛
        return 38 + math.floor(random.random() * 5)        # 38–42 大器晚成

    def _roll_scholar(self, tier, rank):
        """生成一名登科进士：才学按等第掷取，终年晚于登科之龄。"""
        lo, hi = {1: TIANYA_AB_RANGE, 2: ERJIA_AB_RANGE, 3: SANJIA_AB_RANGE}[tier]
        age = self._roll_exam_age()
        s = Scholar(
            self.next_official_id,
            self.generate_minister_name(),
            self.year - age,
            self.year,
            tier,
            rank,
            random.choice(REGIONS),
        )
        self.next_official_id += 1
        s.ability = lo + math.floor(random.random() * (hi - lo + 1))
        if s.death_age < age + 2:
            s.death_age = age + 2 + math.floor(random.random() * 8)
        return s

    def _hold_exam_session(self, is_enke):
        """开科：会试天下贡士，殿试策试，赐进士及第出身有差。"""
        chief, chief_post = self._pick_chief_examiner()
        if chief is not None:
            chief_txt = f"{post_display(chief_post)}{chief.name}"
        else:
            chief_txt = "翰林宿儒"

        # 一甲三人：才学定名次（状元为三者之最）
        tianya = [self._roll_scholar(1, r) for r in (1, 2, 3)]
        tianya.sort(key=lambda s: -s.ability)
        for i, s in enumerate(tianya):
            s.rank = i + 1
        # 二甲、三甲：名次紧随其后
        erjia_n = ERJIA_MIN + math.floor(random.random() * (ERJIA_MAX - ERJIA_MIN + 1))
        sanjia_n = SANJIA_MIN + math.floor(random.random() * (SANJIA_MAX - SANJIA_MIN + 1))
        grads = tianya + [
            self._roll_scholar(2, TIANYA_COUNT + i + 1) for i in range(erjia_n)
        ] + [
            self._roll_scholar(3, TIANYA_COUNT + erjia_n + i + 1)
            for i in range(sanjia_n)
        ]
        for s in grads:
            self.scholars.append(s)

        # 及第即授职（明制）：一甲例入翰林，二甲才优者选庶吉士，余授郎署州县
        for s in grads:
            self.assign_graduation_post(s)

        total = TOTAL_MIN + math.floor(random.random() * (TOTAL_MAX - TOTAL_MIN + 1))
        # 殿试策问：四维最耗处先问，党盛问朋党，承平问礼乐（登科录卷首展示）
        cewen_theme, cewen_text = fl.exam_cewen(
            self.dims, len([p for p in self.parties if not p.disbanded_year]),
        )
        session = {
            "year": self.year,
            "label": exam_ganzhi_label(self.year),
            "time": self._exam_time_str(),
            "chief": chief.name if chief is not None else "",
            "chief_txt": chief_txt,
            "chief_mid": chief.id if chief is not None else None,
            "chief_post": chief_post,
            "zhuangyuan": tianya[0].name,
            "bangyan": tianya[1].name,
            "tanhua": tianya[2].name,
            "total": total,
            "note": "恩科" if is_enke else "",
            "cewen_theme": cewen_theme,
            "cewen": cewen_text,
            "scholar_ids": [s.id for s in grads],
        }
        self.exam_sessions.append(session)

        # 纪事：一科一笔，恩科另起缘由；附一甲授职与馆选之命
        enke_txt = "新君嗣位，诏开恩科以示庆成。" if is_enke else ""
        self._append_exam_event(
            fl.exam_session_text(enke_txt, chief_txt, total, tianya[0].name, tianya[1].name, tianya[2].name),
        )
        shuji_count = sum(
            1 for s in grads if getattr(s, "junior_post", "") == "翰林院庶吉士"
        )
        if shuji_count:
            names = "、".join(
                s.name for s in grads
                if getattr(s, "junior_post", "") == "翰林院庶吉士"
            )
            self._append_exam_event(
                f"选新科进士{names}为庶吉士，入翰林院读书，以储台阁之选。"
            )
        zy = tianya[0]
        if zy.ability >= 9:
            self._append_exam_event(
                f"状元{zy.name}大魁天下，策论传诵一时，士林目为奇才。"
            )
        # 广开科目、人才辈出，国运小济；帝勤政则得人尤盛
        bonus = 2 if getattr(self, "hardworking", 50) >= 60 else 1
        self.dynasty_hp = self.dynasty_hp + bonus

    def _exam_time_str(self):
        return self.era_time_now()

    def _append_exam_event(self, text):
        """科举纪事：结构与 _append_court_event 一致，流入纪事表。"""
        self.event_happened.append({
            "time": self._exam_time_str(),
            "emperor": self.emperor_zunhao or self.emperor or "",
            "emperor_id": self.emperor_id,
            "event": text,
        })

    # —— 特殊事件：恩科与科场案 ——

    def _exam_special_events(self):
        # 恩科：新君即位，诏开恩科（次年；若次年本有常科则不另开）
        if self.exam_last_emperor_id != self.emperor_id:
            self.exam_last_emperor_id = self.emperor_id
            if (
                random.random() < ENKE_CHANCE
                and self.year + 1 < self.next_exam_year
            ):
                self.next_exam_year = self.year + 1
                self._enke_pending = True
        # 科场案：主上暗弱，近科弊端事发，主考获罪
        if (
            getattr(self, "emperor_ab", 5) <= SCANDAL_EMPEROR_AB_MAX
            and random.random() < SCANDAL_CHANCE
        ):
            self._trigger_exam_scandal()

    def _trigger_exam_scandal(self):
        """科场舞弊事发：近科主考仍在原任者下狱削籍，国运受损。"""
        if not self.exam_sessions:
            return
        session = self.exam_sessions[-1]
        if session.get("scandal") or self.year - session["year"] > SCANDAL_LOOKBACK_YEARS:
            return
        mid = session.get("chief_mid")
        post = session.get("chief_post")
        if mid is None or post is None:
            return
        m = self.get_minister_by_id(mid)
        if m is None or not m.is_alive or m.retired:
            return
        if self.court_posts.get(post) != mid:
            return  # 主考已离任，旧事不究
        session["scandal"] = True
        session["note"] = "科场案"
        self._remove_from_post(
            m, post, "削职",
            f"科场舞弊事发，言官交章论劾，{post_display(post)}{m.name}下狱削籍，"
            f"中式者多所黜落，天下哗然。",
        )
        self.dynasty_hp = max(1.0, self.dynasty_hp - 3)

    # —— 候铨池维护 ——

    def _scholar_pool_maintenance(self):
        """候铨进士计龄：至天年而卒；逾龄未仕者老于候选（按途称翰苑/郎署/州县）。"""
        for s in self.scholars:
            if not s.is_alive or s.status == SCHOLAR_STATUS_APPOINTED:
                continue
            s.age = self.year - s.birth_year
            if s.age >= s.death_age:
                s.is_alive = False
                s.death_year = self.year
                s.status = SCHOLAR_STATUS_DEAD
                self._close_scholar_junior(s, "卒")
            elif (
                s.status == SCHOLAR_STATUS_WAITING
                and s.age > SCHOLAR_AGED_OUT_AGE
            ):
                s.status = SCHOLAR_STATUS_AGED_OUT
                self._close_scholar_junior(s, "老于候选")

    # —— 释褐通道 ——

    def _scholar_death_guard(self, person, age):
        """释褐转任后的终年保底：至少在任二年。"""
        if person.death_age < age + 2:
            person.death_age = age + 2 + math.floor(random.random() * 8)

    # —— 招募回溯：散进士科第出身 ——

    def roll_recruit_jinshi_origin(self, entry_year, birth_year, max_p=0.85):
        """为凭空招募的文官回溯科第出身（登科录外的散进士，无 Scholar 记录）。

        每科取士二三百人而登科录只跟踪一甲与两甲前列者十余员，
        其余散进士分布于中外文秩——招募补缺的官员多由此出。
        明制开国之初荐举征辟为盛，科第渐开后中外文官遂多以科第进，
        故概率随入仕之年递升（至多约十之八九，余为荐举/辟召/荫袭）。
        得科第者初仕年对齐到其及第之科（不早于十八岁）。
        返回 (entry_year, exam_origin)；无科第者原样返回空出身。
        """
        sessions = getattr(self, "exam_sessions", None) or []
        floor_year = birth_year + 18
        past = [
            s for s in sessions
            if floor_year <= s["year"] <= entry_year
        ]
        if not past:
            return entry_year, ""  # 前朝入仕或本朝未开科：荐举辟召之流
        session = past[-1]
        exam_y = session["year"]
        p = 0.10 if exam_y < 12 else min(max_p, 0.10 + (exam_y - 12) * 0.03)
        if random.random() >= p:
            return entry_year, ""
        if random.random() < BULK_ERJIA_CHANCE:
            rank = BULK_ERJIA_RANK_MIN + math.floor(
                random.random() * (BULK_ERJIA_RANK_MAX - BULK_ERJIA_RANK_MIN + 1)
            )
            origin = session["label"] + bulk_rank_display(2, rank)
        else:
            rank = BULK_SANJIA_RANK_MIN + math.floor(
                random.random() * (BULK_SANJIA_RANK_MAX - BULK_SANJIA_RANK_MIN + 1)
            )
            origin = session["label"] + bulk_rank_display(3, rank)
        return exam_y, origin

    def _appoint_scholar_to_local(self, post, province, seat):
        """进士释褐外放：知府缺以历任初等官职（观政有年、考满资深）的
        候铨进士授之。一甲例入翰林不外放郡县。成功返回 True。
        """
        min_career = self._min_career_before_local_post(post)
        min_ab = self._min_ability_for_local_post(post)
        if post == POST_ZHIFU:
            min_ab += 1
        candidates = []
        for s in self.get_waiting_scholars():
            if post == POST_ZHIFU and s.tier == 1:
                continue  # 一甲例入翰林，不外放郡县
            s_age = self.year - s.birth_year
            if s_age > SCHOLAR_LOCAL_MAX_AGE:
                continue
            if s.ability < min_ab:
                continue
            if self.year - s.exam_year < min_career:
                continue
            candidates.append(s)
        if not candidates:
            return False
        # 择优：才学高者先，次取科名高者（名次靠前），再取年长者（资深先铨）
        candidates.sort(key=lambda s: (-s.ability, s.rank, s.birth_year))
        s = candidates[0]
        prefecture = seat if isinstance(seat, str) else ""
        o = LocalOfficial(
            self.next_official_id,
            s.name,
            s.birth_year,
            s.exam_year,
            post,
            province,
            prefecture,
        )
        self.next_official_id += 1
        o.ability = s.ability
        o.death_age = s.death_age
        o.age = self.year - s.birth_year
        o.post_since_year = self.year
        o.exam_origin = self.scholar_exam_origin(s)
        o.exam_year = s.exam_year
        o.origin = s.origin
        if isinstance(getattr(s, "zi", None), str) and s.zi.strip():
            o.zi = s.zi
        o.person_ids = set(s.person_ids) | {o.id}
        # 初等官职履历随人转入（现任以「升迁」闭合）
        self.carry_junior_terms(s, o)
        self._scholar_death_guard(o, o.age)
        self.local_officials.append(o)
        self.local_posts[(province, post, seat)] = o.id
        self._open_local_term(o, province, post, seat)
        # 登科录销名：由初等官职考满擢任（无初职者退回「释褐」旧辞）
        s.status = SCHOLAR_STATUS_APPOINTED
        jun = self.scholar_junior_display(s)
        s.appoint_note = (
            f"由{jun}任满，擢{province}{post_with_seat(post, seat)}"
            if jun else f"释褐授{province}{post_with_seat(post, seat)}"
        )
        if s.rank <= 3:
            self._append_exam_event(
                f"以{self.scholar_exam_origin(s)}{s.name}{s.appoint_note}。"
            )
        return True

    def _appoint_scholar_to_court(self, post):
        """进士入朝：卿贰之缺以及第有年、才具达标的候铨进士擢用。
        一甲翰林之选优先（翰林院掌院学士尤为清要）。成功返回 True。
        """
        min_career = self._min_career_before_post(post)
        min_ab = self._min_ability_for_post(post)
        candidates = []
        for s in self.get_waiting_scholars():
            s_age = self.year - s.birth_year
            if not (SCHOLAR_COURT_MIN_AGE <= s_age <= SCHOLAR_COURT_MAX_AGE):
                continue
            if s.ability < min_ab:
                continue
            if self.year - s.exam_year < min_career:
                continue
            candidates.append(s)
        if not candidates:
            return False
        # 卿贰清要之地：先取科名（一甲优先），次取才学，再取年资
        candidates.sort(key=lambda s: (s.tier, s.rank, -s.ability, s.birth_year))
        s = candidates[0]
        m = Minister(
            self.next_official_id,
            s.name,
            s.birth_year,
            s.exam_year,
            post,
        )
        self.next_official_id += 1
        m.ability = s.ability
        m.death_age = s.death_age
        m.age = self.year - s.birth_year
        m.post_since_year = self.year
        m.exam_origin = self.scholar_exam_origin(s)
        m.exam_year = s.exam_year
        m.origin = s.origin
        if isinstance(getattr(s, "zi", None), str) and s.zi.strip():
            m.zi = s.zi
        m.person_ids = set(s.person_ids) | {m.id}
        self._apply_post_ability_floor(m, post)
        # 初等官职履历随人转入（现任以「升迁」闭合）
        self.carry_junior_terms(s, m)
        self._scholar_death_guard(m, m.age)
        self.ministers.append(m)
        self.court_posts[post] = m.id
        self._open_post_term(m, post)
        s.status = SCHOLAR_STATUS_APPOINTED
        jun = self.scholar_junior_display(s)
        s.appoint_note = (
            f"由{jun}任满，擢{post_display(post)}"
            if jun else f"擢授{post_display(post)}"
        )
        if s.rank <= 3 or s.ability >= 8:
            self._append_exam_event(
                f"以{self.scholar_exam_origin(s)}{s.name}为{post_display(post)}，"
                f"士林荣之。"
            )
        return True

    # —— 年度演化 ——

    def gamemin_exam(self):
        """每年：到科开科（恩科可提前）→ 恩科预定/科场案 → 候铨池老化 →
        初等官职考满升转。"""
        if getattr(self, "ongame", True):
            self._exam_schedule_check()
            self._exam_special_events()
        self._scholar_pool_maintenance()
        self.scholar_junior_advancement()

    def _exam_schedule_check(self):
        """到科之年开科；开科后顺延三年。恩科之年显式标记
        （不依年份取模推断——恩科可能与常科年份重合）。"""
        if self.year < self.next_exam_year:
            return
        is_enke = bool(getattr(self, "_enke_pending", False))
        self._enke_pending = False
        self._hold_exam_session(is_enke)
        self.next_exam_year = self.year + EXAM_INTERVAL
