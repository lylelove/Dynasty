# -*- coding: utf-8 -*-
"""内臣系统：司礼监（掌印/秉笔太监）与提督东厂的任免、贤否与权宦之祸。

明制：司礼监掌「批红」，与内阁「拟票」相维；中叶以后主上暗弱，
「相权转归之寺人」，遂有权宦之祸。东厂缉事，与锦衣卫表里。
"""
import math
import random

from dynasty.models import EunuchOfficial

# 内臣职（司礼监为宦官最高机构，秉笔一二席界面统称「秉笔太监」）
POST_ZHANGYIN = "掌印太监"
BINGBI_POSTS = ["秉笔太监一", "秉笔太监二"]
POST_DONGCHANG = "东厂太监"
EUNUCH_POSTS = [POST_ZHANGYIN] + BINGBI_POSTS + [POST_DONGCHANG]

# 品级（内官无外廷品秩，掌印礼绝百官）
EUNUCH_PINJI = {
    POST_ZHANGYIN: "内官之首（无外廷品秩）",
    **{p: "司礼监随堂（无外廷品秩）" for p in BINGBI_POSTS},
    POST_DONGCHANG: "提督东厂（无外廷品秩）",
}

# 去职去向（内臣专有：退闲、守陵、调南京）
EUNUCH_EXIT_LABELS = {
    "卒": "卒于任",
    "暴卒": "暴卒于任",
    "退闲": "告老退闲",
    "病免": "以疾退闲",
    "罢": "斥退",
    "贬": "谪凤阳守陵",
    "南京": "调南京闲住",
    "赐死": "赐死",
    "伏诛": "伏诛",
    "升迁": "递进",
    "": "在任",
}
EUNUCH_EXIT_DEATH_LIKE = frozenset({"卒", "暴卒", "赐死", "伏诛"})

# 退闲：内臣亦老病去位（掌印恋权：概率减半）
EUNUCH_RETIRE_AGE = 62
EUNUCH_RETIRE_FORCE_AGE = 72
EUNUCH_RETIRE_FORCE_AGE_ZHANGYIN = 76

# 权宦：主弱（帝能力≤3）而掌印干才≥7 且久任
QUANHUAN_EMPEROR_AB_MAX = 3
QUANHUAN_ZHANGYIN_AB_MIN = 7
QUANHUAN_MIN_TENURE = 4


def eunuch_post_display(post):
    """界面/纪事用职名：秉笔一二统称「秉笔太监」。"""
    if post == POST_ZHANGYIN:
        return "司礼监掌印太监"
    if post in BINGBI_POSTS:
        return "司礼监秉笔太监"
    if post == POST_DONGCHANG:
        return "提督东厂太监"
    return post


def min_palace_years(post):
    """就任该职前至少须有的内廷年资（内臣以年资序进）。"""
    if post == POST_ZHANGYIN:
        return 30
    return 24


def empty_eunuch_post_history():
    """内臣各席历任账空表：{post: [{eid, name, ability, start_year, end_year, exit}]}。"""
    return {p: [] for p in EUNUCH_POSTS}


class EunuchMixin:
    """内臣系统：司礼监与东厂的组建、年度演化与国运影响。"""

    # —— 查询 ——

    def get_eunuch_by_id(self, eid):
        if eid is None:
            return None
        for e in self.eunuchs:
            if e.id == eid:
                return e
        return None

    def get_eunuch_post_holder(self, post):
        return self.get_eunuch_by_id(self.eunuch_posts.get(post))

    def _best_bingbi_for_zhangyin(self):
        """堪升掌印的秉笔太监：干才≥5、年资足者择优。"""
        best = None
        for post in BINGBI_POSTS:
            e = self.get_eunuch_post_holder(post)
            if e is None or not e.is_alive or e.retired:
                continue
            if e.ability < 5:
                continue
            if (self.year - e.entry_year) < min_palace_years(POST_ZHANGYIN):
                continue
            if best is None or (e.ability, e.merit) > (best.ability, best.merit):
                best = e
        return best

    # —— 组建与补员 ——

    def _roll_palace_entry_year(self, age, post, prior_tenure=0):
        """回溯入宫之年（净身入内廷约 8–14 岁）。"""
        min_years = min_palace_years(post) + max(0, int(prior_tenure))
        latest_entry_age = max(8, age - min_years)
        earliest_entry_age = 8
        if latest_entry_age < earliest_entry_age:
            entry_age = max(6, age - min_years)
        else:
            span = latest_entry_age - earliest_entry_age
            entry_age = earliest_entry_age + (
                math.floor(random.random() * (span + 1)) if span > 0 else 0
            )
        return self.year - (age - entry_age)

    def recruit_eunuch(self, post, min_age=40, max_age=56, prior_tenure=0):
        """简一名内臣就任某席（掌印另以年长老成召用）。"""
        age = min_age + math.floor(random.random() * (max_age - min_age + 1))
        tenure = max(0, int(prior_tenure))
        min_age_needed = 8 + min_palace_years(post) + tenure
        if age < min_age_needed:
            age = min_age_needed
        birth_year = self.year - age
        entry_year = self._roll_palace_entry_year(age, post, prior_tenure=tenure)
        e = EunuchOfficial(
            self.next_official_id,
            self.generate_minister_name(),
            birth_year,
            entry_year,
            post,
        )
        # 干才保底：掌印秉笔不宜过庸
        floor = 4 if post == POST_ZHANGYIN else 3
        if e.ability < floor:
            e.ability = min(9, floor + math.floor(random.random() * (9 - floor + 1)))
        post_since = self.year - tenure
        earliest_post = entry_year + min_palace_years(post)
        if post_since < earliest_post:
            post_since = earliest_post
        if post_since > self.year:
            post_since = self.year
        e.post_since_year = post_since
        e.age = age
        # 终年须晚于现职起算之龄，避免开局回溯后立刻卒于任
        age_at_post = post_since - birth_year
        min_death = max(age, age_at_post) + 2
        if e.death_age < min_death:
            e.death_age = min_death + math.floor(random.random() * 8)
        self.next_official_id += 1
        self.eunuchs.append(e)
        self.eunuch_posts[post] = e.id
        self._open_eunuch_term(e, post, start_year=post_since)
        return e

    def init_eunuch(self):
        """开国简用内臣：掌印一、秉笔二、东厂一。"""
        if not getattr(self, "eunuch_post_history", None):
            self.eunuch_post_history = empty_eunuch_post_history()
        prior = 1 + math.floor(random.random() * 8)
        self.recruit_eunuch(POST_ZHANGYIN, min_age=50, max_age=64, prior_tenure=prior)
        for post in BINGBI_POSTS:
            prior = 1 + math.floor(random.random() * 8)
            self.recruit_eunuch(post, min_age=42, max_age=56, prior_tenure=prior)
        prior = 1 + math.floor(random.random() * 8)
        self.recruit_eunuch(POST_DONGCHANG, min_age=44, max_age=58, prior_tenure=prior)

    # —— 年度演化 ——

    def gamemin_eunuch(self):
        """每年：新君处置前朝近侍 → 老病去职 → 递补 → 贤否 → 权宦/东厂事件。"""
        if not self.eunuch_posts:
            return
        self._eunuch_new_emperor_check()
        self._eunuch_aging_and_exit()
        self._eunuch_offstage_deaths()
        self._eunuch_fill_vacancies()
        self._eunuch_merit()
        self._eunuch_events()

    def _eunuch_new_emperor_check(self):
        """新君临朝：权宦见忌（贬/诛为多）；寻常掌印亦间见斥换。"""
        if self.eunuch_last_emperor_id is None:
            self.eunuch_last_emperor_id = self.emperor_id
            return
        if self.emperor_id == self.eunuch_last_emperor_id:
            return
        self.eunuch_last_emperor_id = self.emperor_id
        zy = self.get_eunuch_post_holder(POST_ZHANGYIN)
        if zy is None:
            return
        if zy.quanhuan:
            reason = self._eunuch_weighted_choice(
                {"贬": 32, "赐死": 20, "伏诛": 18, "南京": 20, "罢": 10},
            )
        else:
            if random.random() >= 0.3:
                return
            reason = self._eunuch_weighted_choice(
                {"退闲": 30, "南京": 25, "贬": 20, "罢": 25},
            )
        texts = {
            "贬": f"新君临朝，谪权宦{zy.name}于凤阳守陵，中外称快。",
            "赐死": f"新君赐前朝近侍{zy.name}死，籍其家。",
            "伏诛": f"新君数{zy.name}罪恶，命戮于市，人心大快。",
            "南京": f"新君调{zy.name}南京闲住，不复预司礼监事。",
            "罢": f"新君斥退掌印太监{zy.name}，另简老成。",
            "退闲": f"新君优礼{zy.name}，许其告老退闲。",
        }
        self._remove_eunuch(zy, POST_ZHANGYIN, reason, texts.get(reason))

    def _eunuch_aging_and_exit(self):
        for post in EUNUCH_POSTS:
            e = self.get_eunuch_post_holder(post)
            if e is None or not e.is_alive or e.retired:
                continue
            e.age = self.year - e.birth_year
            if e.age >= e.death_age:
                reason = "暴卒" if random.random() < 0.08 else "卒"
                self._remove_eunuch(e, post, reason)
                if post == POST_ZHANGYIN:
                    self._append_eunuch_event(
                        f"司礼监掌印太监{e.name}卒于任，帝赙赐有加。"
                    )
                continue
            if e.age >= EUNUCH_RETIRE_AGE:
                chance = 0.10 + 0.05 * (e.age - EUNUCH_RETIRE_AGE)
                force_age = (
                    EUNUCH_RETIRE_FORCE_AGE_ZHANGYIN
                    if post == POST_ZHANGYIN else EUNUCH_RETIRE_FORCE_AGE
                )
                if e.age >= force_age or random.random() < chance:
                    reason = "退闲" if random.random() < 0.7 else "病免"
                    self._remove_eunuch(e, post, reason)
                    continue
            # 中途：内署倾轧、言官纠劾
            tenure = self.year - e.post_since_year
            if tenure < 2:
                continue
            base = 0.05
            if e.ability <= 3:
                base += 0.03
            if e.merit <= -3:
                base += 0.03
            if random.random() >= base:
                continue
            weights = {
                "罢": 16, "贬": 12, "南京": 12, "病免": 14,
                "赐死": 2, "伏诛": 1,
            }
            if e.merit <= -3:
                weights["贬"] += 10
                weights["罢"] += 8
            reason = self._eunuch_weighted_choice(weights)
            notable = post == POST_ZHANGYIN or e.ability >= 7 or e.quanhuan
            texts = {
                "罢": f"斥退{eunuch_post_display(post)}{e.name}，黜为净军。",
                "贬": f"{eunuch_post_display(post)}{e.name}坐赃，谪凤阳守陵。",
                "南京": f"调{eunuch_post_display(post)}{e.name}南京闲住。",
                "病免": f"{eunuch_post_display(post)}{e.name}以疾退闲。",
                "赐死": f"{eunuch_post_display(post)}{e.name}获罪，赐死。",
                "伏诛": f"{eunuch_post_display(post)}{e.name}以大逆伏诛。",
            }
            self._remove_eunuch(
                e, post, reason, texts.get(reason) if notable else None,
            )

    def _eunuch_offstage_deaths(self):
        """退闲内臣终老：计龄至天年而卒（无谥）。"""
        for e in self.eunuchs:
            if not e.is_alive or not e.retired:
                continue
            e.age = self.year - e.birth_year
            if e.age >= e.death_age:
                e.is_alive = False
                e.death_year = self.year

    def _eunuch_fill_vacancies(self):
        """递补：掌印缺自秉笔擢；秉笔/东厂缺简新内臣。"""
        if self.eunuch_posts.get(POST_ZHANGYIN) is None:
            best = self._best_bingbi_for_zhangyin()
            if best is not None:
                self._move_eunuch(best, best.post, POST_ZHANGYIN)
                self._append_eunuch_event(
                    f"以{best.name}为司礼监掌印太监，掌「批红」之事。"
                )
            else:
                self.recruit_eunuch(POST_ZHANGYIN, min_age=48, max_age=62)
        for post in BINGBI_POSTS + [POST_DONGCHANG]:
            if self.eunuch_posts.get(post) is None:
                self.recruit_eunuch(post, min_age=40, max_age=56)

    def _move_eunuch(self, e, from_post, to_post):
        self._close_eunuch_term(e, from_post, "升迁")
        self.eunuch_posts[from_post] = None
        self.eunuch_posts[to_post] = e.id
        e.post = to_post
        e.post_since_year = self.year
        self._open_eunuch_term(e, to_post)

    def _eunuch_merit(self):
        """贤否累计：谨干者有劳，贪纵者招怨。"""
        for e in self.eunuchs:
            if not e.is_alive or e.retired:
                continue
            if e.ability >= 6:
                e.merit += 1
            elif e.ability <= 3:
                e.merit -= 1

    def _eunuch_events(self):
        """权宦之祸与东厂缉事（皆扣/益国运，入纪事）。"""
        zy = self.get_eunuch_post_holder(POST_ZHANGYIN)
        if zy is not None and zy.is_alive and not zy.retired:
            # 权宦：批红之权尽归其手（每任至多记一次）
            tenure = self.year - zy.post_since_year
            if (
                not zy.quanhuan
                and (
                    self.emperor_ab <= QUANHUAN_EMPEROR_AB_MAX
                    # 帝深居禁中（怠政，见 emperor.py 帝德）：章奏尽付批红，权宦易炽
                    or getattr(self, "emperor_reclusive", False)
                )
                and zy.ability >= QUANHUAN_ZHANGYIN_AB_MIN
                and tenure >= QUANHUAN_MIN_TENURE
                and random.random() < 0.15
            ):
                zy.quanhuan = True
                self.dynasty_hp = max(1.0, self.dynasty_hp - 1.0)
                self._append_eunuch_event(
                    f"帝冲暗，批红之权尽归司礼监{zy.name}，"
                    f"「相权转归之寺人」，外廷仰其鼻息。"
                )
            # 权宦与首辅相倾轧：朝政日非
            elif (
                zy.quanhuan
                and self.get_shoufu() is not None
                and self.get_shoufu().ability >= 8
                and random.random() < 0.04
            ):
                self.dynasty_hp = max(1.0, self.dynasty_hp - 0.5)
                self._append_eunuch_event(
                    f"首辅{self.get_shoufu().name}与司礼监{zy.name}相倾轧，"
                    f"章奏数留中，朝政日非。"
                )
            # 贤珰：帝勤政而掌印谨干，批红平允，政令无壅
            elif zy.ability >= 7 and self.hardworking >= 60 and random.random() < 0.05:
                self.dynasty_hp = min(100.0, self.dynasty_hp + 0.5)
                self._append_eunuch_event(
                    f"司礼监{zy.name}谨恪辅政，批红平允，政令无所壅蔽。"
                )

        dc = self.get_eunuch_post_holder(POST_DONGCHANG)
        if dc is None or not dc.is_alive or dc.retired:
            return
        troubled_times = self.dynasty_hp < 30
        if dc.ability >= 7 and (dc.merit >= 1 or troubled_times) and random.random() < 0.05:
            self.dynasty_hp = min(100.0, self.dynasty_hp + 1.0)
            dc.merit += 2
            self._append_eunuch_event(
                f"东厂太监{dc.name}缉获妖言谋逆于萌芽，宥不及无辜，中外安之。"
            )
        elif (dc.ability <= 3 or (troubled_times and dc.ability <= 4)) and random.random() < 0.05:
            self.dynasty_hp = max(1.0, self.dynasty_hp - 1.0)
            dc.merit -= 2
            self._append_eunuch_event(
                f"东厂太监{dc.name}遣逻卒四出，侦及闺门，官民惴惴莫敢言。"
            )

    # —— 去职 ——

    def _eunuch_weighted_choice(self, weights):
        items = [(k, v) for k, v in weights.items() if v > 0]
        if not items:
            return "罢"
        total = sum(v for _, v in items)
        r = random.random() * total
        acc = 0.0
        for k, v in items:
            acc += v
            if r <= acc:
                return k
        return items[-1][0]

    def _remove_eunuch(self, e, post, exit_reason, event_text=None):
        """统一卸任：闭合任期、清空席位、按去向处理生死/退闲。"""
        self.eunuch_posts[post] = None
        self._close_eunuch_term(e, post, exit_reason)
        if exit_reason in EUNUCH_EXIT_DEATH_LIKE:
            e.is_alive = False
            e.death_year = self.year
            e.retired = True
        else:
            e.retired = True
            if exit_reason in ("罢", "贬", "南京", "赐死", "伏诛"):
                e.disgraced = True
        if event_text:
            self._append_eunuch_event(event_text)

    # —— 任期账 ——

    def _open_eunuch_term(self, e, post, start_year=None):
        hist = self.eunuch_post_history.setdefault(post, [])
        rec = {
            "mid": e.id,
            "name": e.name,
            "ability": e.ability,
            "start_year": self.year,
            "end_year": None,
            "exit": "",
        }
        if start_year is not None:
            rec["start_year"] = start_year
        hist.append(rec)

    def _close_eunuch_term(self, e, post, exit_reason):
        hist = self.eunuch_post_history.get(post) or []
        for i in range(len(hist) - 1, -1, -1):
            rec = hist[i]
            if rec.get("mid") == e.id and rec["end_year"] is None:
                if exit_reason == "升迁" and rec["start_year"] == self.year:
                    hist.pop(i)
                else:
                    rec["end_year"] = self.year
                    rec["exit"] = exit_reason
                break

    def get_eunuch_career(self, eid):
        """某内臣各席履历，按就任年排序。"""
        if eid is None:
            return []
        e = self.get_eunuch_by_id(eid)
        ids = set(getattr(e, "person_ids", {eid})) if e is not None else {eid}
        terms = []
        for post, recs in (getattr(self, "eunuch_post_history", None) or {}).items():
            for rec in recs or []:
                if rec.get("mid") in ids:
                    terms.append({**rec, "post": post})
        terms.sort(key=lambda r: r.get("start_year", 0))
        return terms

    def _append_eunuch_event(self, text):
        """内廷纪事：结构与 event_happen() 一致，自动流入纪事表与国史提示词。"""
        time_str = self.d_time or (
            self.yearNumber + ("元年" if self.jinian == 1 else f"{self.jinian}年")
        )
        self.event_happened.append({
            "time": time_str,
            "emperor": self.emperor_zunhao or self.emperor or "",
            "emperor_id": self.emperor_id,
            "event": text,
        })
