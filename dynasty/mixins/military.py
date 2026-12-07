# -*- coding: utf-8 -*-
"""武官系统：五军都督府（左都督/都督同知/都督佥事）、九边总兵、
各省都指挥使、京营提督、南京守备与锦衣卫（指挥使/镇抚使）的任免、
军功、边警与升黜。"""
import math
import random

from dynasty.models import MilitaryOfficial
from dynasty import flavor as fl
from dynasty.mixins.court import (
    EXIT_DEATH_LIKE, EXIT_LABELS, EXIT_NO_SHIHAO,
)

# 官职（明制）
POST_ZUODUDU = "左都督"     # 五军都督府各一员（武臣极品）
POST_DUDUTONGZHI = "都督同知"  # 五军都督府各一员（从一品，府之贰）
POST_DUDUQIANSHI = "都督佥事"  # 五军都督府各一员（正二品，府之参贰）
POST_ZONGBING = "总兵官"    # 边镇总兵（挂印镇守）
POST_DUZHIHUISHI = "都指挥使"  # 各省都指挥使司（掌一省军政卫所）
POST_JINYIWEI = "指挥使"    # 锦衣卫指挥使（天子亲军，缉事诏狱）
POST_ZHENFUSHI = "镇抚使"    # 锦衣卫镇抚使（北镇抚司，诏狱亲理）
POST_TIDU_JINGYING = "提督"  # 京营提督（总督京营戎政）
POST_SHOUBEI = "守备"      # 南京守备（留都宿卫）

# 五军都督府（京师）、九边（边镇）、各省都司、京营、留都与锦衣卫（亲军）
DUDU_COURTS = ["中军", "左军", "右军", "前军", "后军"]
BORDER_STATIONS = [
    "辽东", "宣府", "大同", "延绥", "宁夏", "甘肃",
    "蓟州", "山西", "固原",
]
DUZHUI_PROVINCES = ["浙江", "江西", "湖广", "福建", "山东", "河南", "陕西", "四川"]
JINYIWEI_STATION = "锦衣卫"
JINGYING_STATION = "京营"
NANJING_STATION = "南京"

# 品级（明制：都督从一品、都司正二品、锦衣卫指挥使正三品；总兵挂印无定品）
MILITARY_POST_PINJI = {
    POST_ZUODUDU: "从一品",
    POST_DUDUTONGZHI: "从一品",
    POST_DUDUQIANSHI: "正二品",
    POST_ZONGBING: "挂印镇守（例加都督佥事衔）",
    POST_DUZHIHUISHI: "正二品",
    POST_JINYIWEI: "正三品",
    POST_ZHENFUSHI: "正五品",
    POST_TIDU_JINGYING: "从一品（提督京营戎政）",
    POST_SHOUBEI: "正二品（南京守备）",
}

# 致仕：老将宽限，都督尤然（与朝臣同制）
MILITARY_RETIRE_AGE = 65
MILITARY_RETIRE_FORCE_AGE = 75
MILITARY_RETIRE_FORCE_AGE_DUDU = 78

# 任期（最短任期后逐年有升迁/罢黜机会；缇帅久任）
TERM_MIN_DUDU = 4
TERM_MIN_TONGZHI = 4
TERM_MIN_QIANSHI = 3
TERM_MIN_ZONGBING = 4
TERM_MIN_DUZHUI = 4
TERM_MIN_JINYIWEI = 5
TERM_MIN_TIDU = 4
TERM_MIN_ZHENFU = 4
TERM_MIN_SHOUBEI = 4
TERM_END_BASE = 0.10
TERM_END_EXTRA = 0.05

# 去向文案：复用朝臣去向，另加武官专有去向
MILITARY_EXIT_LABELS = {
    **EXIT_LABELS,
    "战殁": "力战殉国",
    "降": "降用",
    "移镇": "移镇他镇",
}
MILITARY_EXIT_DEATH_LIKE = frozenset(EXIT_DEATH_LIKE | {"战殁"})
# 罪废不谥之外，降用者亦难获美谥
MILITARY_EXIT_NO_SHIHAO = frozenset(EXIT_NO_SHIHAO | {"降"})

# 武臣谥号（以「武」「忠」字为首；忠武为历代武臣极品，非大功不授）
WU_SHIHAO_TOP = ["忠武", "武宁", "武穆", "忠烈"]
WU_SHIHAO_COMMON = [
    "武毅", "武襄", "武靖", "武庄", "武敏", "武惠", "武勇", "武烈",
    "武恪", "武顺", "武僖", "武肃", "武壮", "武果", "忠毅", "忠勇",
    "忠襄", "忠敏",
]
WU_SHIHAO_MODEST = [
    "武信", "武宣", "武懿", "武敬", "武桓", "武安", "武定", "武和",
    "武康", "忠靖", "忠惠", "忠庄",
]


def military_post_display(station, post):
    """界面/纪事用职名：中军都督府左都督 / 中军都督府都督同知 /
    中军都督府都督佥事 / 辽东总兵 / 浙江都指挥使 /
    锦衣卫指挥使 / 锦衣卫镇抚使 / 京营提督 / 南京守备。"""
    if post == POST_ZUODUDU:
        return f"{station}都督府左都督"
    if post == POST_DUDUTONGZHI:
        return f"{station}都督府都督同知"
    if post == POST_DUDUQIANSHI:
        return f"{station}都督府都督佥事"
    if post == POST_ZONGBING:
        return f"{station}总兵"
    if post == POST_DUZHIHUISHI:
        return f"{station}都指挥使"
    if post == POST_JINYIWEI:
        return f"{station}指挥使"
    if post == POST_ZHENFUSHI:
        return f"{station}镇抚使"
    if post == POST_TIDU_JINGYING:
        return f"{station}提督"
    if post == POST_SHOUBEI:
        return f"{station}守备"
    return f"{station}{post}"


def empty_military_post_history():
    """武官各席位历任账空表：key=(station, post, 0)。"""
    history = {}
    for court in DUDU_COURTS:
        history[(court, POST_ZUODUDU, 0)] = []
        history[(court, POST_DUDUTONGZHI, 0)] = []
        history[(court, POST_DUDUQIANSHI, 0)] = []
    for station in BORDER_STATIONS:
        history[(station, POST_ZONGBING, 0)] = []
    for prov in DUZHUI_PROVINCES:
        history[(prov, POST_DUZHIHUISHI, 0)] = []
    history[(JINYIWEI_STATION, POST_JINYIWEI, 0)] = []
    history[(JINYIWEI_STATION, POST_ZHENFUSHI, 0)] = []
    history[(JINGYING_STATION, POST_TIDU_JINGYING, 0)] = []
    history[(NANJING_STATION, POST_SHOUBEI, 0)] = []
    return history


def military_seat_keys():
    """全部席位键（都督/同知/佥事在前、总兵居中、都司次之、京营/留都/缇帅在后，与界面排序一致）。"""
    return (
        [(court, POST_ZUODUDU, 0) for court in DUDU_COURTS]
        + [(court, POST_DUDUTONGZHI, 0) for court in DUDU_COURTS]
        + [(court, POST_DUDUQIANSHI, 0) for court in DUDU_COURTS]
        + [(station, POST_ZONGBING, 0) for station in BORDER_STATIONS]
        + [(prov, POST_DUZHIHUISHI, 0) for prov in DUZHUI_PROVINCES]
        + [(JINGYING_STATION, POST_TIDU_JINGYING, 0)]
        + [(NANJING_STATION, POST_SHOUBEI, 0)]
        + [(JINYIWEI_STATION, POST_JINYIWEI, 0)]
        + [(JINYIWEI_STATION, POST_ZHENFUSHI, 0)]
    )


class MilitaryMixin:
    """武官系统：五军都督府、九边总兵、各省都司与锦衣卫的组建、年度演化与国运影响。"""

    # —— 查询 ——

    def get_military_by_id(self, wid):
        if wid is None:
            return None
        for w in self.military_officials:
            if w.id == wid:
                return w
        return None

    def get_military_post_official(self, station, post, index=0):
        wid = self.military_posts.get((station, post, index))
        return self.get_military_by_id(wid)

    def _find_military_key(self, w):
        for key, wid in self.military_posts.items():
            if wid == w.id:
                return key
        return None

    def _military_avg_ability(self):
        """在职武官均武略（1–9）；未组建时返回中平 5.0。"""
        abilities = []
        for key in military_seat_keys():
            w = self.get_military_post_official(*key)
            if w is not None and w.is_alive and not w.retired:
                abilities.append(w.ability)
        if not abilities:
            return 5.0
        return sum(abilities) / len(abilities)

    # —— 组建与补员 ——

    def _min_career_before_military_post(self, post):
        """就任该职前至少须有的行伍年数（自初隶行伍起算）。"""
        if post == POST_ZUODUDU:
            return 18
        if post in (POST_DUDUTONGZHI, POST_JINYIWEI, POST_TIDU_JINGYING):
            return 16
        if post == POST_DUZHIHUISHI:
            return 14
        if post in (POST_DUDUQIANSHI, POST_SHOUBEI):
            return 13
        if post == POST_ZHENFUSHI:
            return 12
        return 12

    def _military_meets_service_floor(self, w, post):
        """校验候选人就任目标职前的行伍年资门槛。"""
        return (
            w is not None
            and (self.year - w.entry_year)
            >= self._min_career_before_military_post(post)
        )

    def _min_ability_for_military_post(self, post):
        """该职最低武略门槛。"""
        if post == POST_ZUODUDU:
            return 5
        if post in (POST_DUDUTONGZHI, POST_DUZHIHUISHI, POST_JINYIWEI, POST_TIDU_JINGYING):
            return 4
        if post in (POST_DUDUQIANSHI, POST_SHOUBEI):
            return 4
        if post == POST_ZHENFUSHI:
            return 3
        return 3

    def _roll_military_entry_year(self, age, post, prior_tenure=0):
        """据现年、官职与已任年数回溯出身之年（行伍/武举约 16–26 岁）。"""
        min_before_post = self._min_career_before_military_post(post)
        tenure = max(0, int(prior_tenure))
        min_total_career = min_before_post + tenure
        earliest_entry_age = 16
        latest_entry_age = max(earliest_entry_age, age - min_total_career)
        if latest_entry_age < earliest_entry_age:
            entry_age = max(14, age - min_total_career)
        else:
            span = latest_entry_age - earliest_entry_age
            entry_age = earliest_entry_age + (
                math.floor(random.random() * (span + 1)) if span > 0 else 0
            )
        return self.year - (age - entry_age)

    def _apply_military_post_floor(self, w, post):
        """高位武略保底：都督不可庸懦。"""
        floor = self._min_ability_for_military_post(post)
        if w.ability < floor:
            w.ability = floor + math.floor(random.random() * max(1, 9 - floor + 1))
            w.ability = min(9, max(floor, w.ability))

    def recruit_military(self, post, station, min_age=36, max_age=52, prior_tenure=0):
        """招募一名武官就任某席位（总兵资历；都督另行年长召用）。"""
        age = min_age + math.floor(random.random() * (max_age - min_age + 1))
        tenure = max(0, int(prior_tenure))
        min_age_needed = 16 + self._min_career_before_military_post(post) + tenure
        if age < min_age_needed:
            age = min_age_needed
        birth_year = self.year - age
        entry_year = self._roll_military_entry_year(age, post, prior_tenure=tenure)
        w = MilitaryOfficial(
            self.next_official_id,
            self.generate_minister_name(),
            birth_year,
            entry_year,
            post,
            station,
        )
        self._apply_military_post_floor(w, post)
        post_since = self.year - tenure
        earliest_post = entry_year + self._min_career_before_military_post(post)
        if post_since < earliest_post:
            post_since = earliest_post
        if post_since > self.year:
            post_since = self.year
        w.post_since_year = post_since
        w.age = age
        # 终年须晚于「现职起算之年」时的年龄，避免开局回溯后立刻卒于任
        age_at_post = post_since - birth_year
        min_death = max(age, age_at_post) + 2
        if w.death_age < min_death:
            w.death_age = min_death + math.floor(random.random() * 8)
        self.next_official_id += 1
        self.military_officials.append(w)
        self.military_posts[(station, post, 0)] = w.id
        self._open_military_term(w, station, post, start_year=post_since)
        return w

    def init_military(self):
        """开国组建武备：五军都督府各授左都督/同知/佥事，九边各置总兵，
        各省都司各授都指挥使，京营置提督，南京置守备，锦衣卫授指挥使与镇抚使。"""
        if not getattr(self, "military_post_history", None):
            self.military_post_history = empty_military_post_history()
        for court in DUDU_COURTS:
            prior = 1 + math.floor(random.random() * 6)
            self.recruit_military(POST_ZUODUDU, court,
                                   min_age=45, max_age=58, prior_tenure=prior)
            prior = 1 + math.floor(random.random() * 6)
            self.recruit_military(POST_DUDUTONGZHI, court,
                                   min_age=43, max_age=56, prior_tenure=prior)
            prior = 1 + math.floor(random.random() * 6)
            self.recruit_military(POST_DUDUQIANSHI, court,
                                   min_age=40, max_age=54, prior_tenure=prior)
        for station in BORDER_STATIONS:
            prior = 1 + math.floor(random.random() * 6)
            self.recruit_military(POST_ZONGBING, station,
                                   min_age=36, max_age=50, prior_tenure=prior)
        for prov in DUZHUI_PROVINCES:
            prior = 1 + math.floor(random.random() * 6)
            self.recruit_military(POST_DUZHIHUISHI, prov,
                                   min_age=40, max_age=54, prior_tenure=prior)
        prior = 1 + math.floor(random.random() * 6)
        self.recruit_military(POST_TIDU_JINGYING, JINGYING_STATION,
                               min_age=45, max_age=58, prior_tenure=prior)
        prior = 1 + math.floor(random.random() * 6)
        self.recruit_military(POST_SHOUBEI, NANJING_STATION,
                               min_age=43, max_age=56, prior_tenure=prior)
        prior = 1 + math.floor(random.random() * 6)
        self.recruit_military(POST_JINYIWEI, JINYIWEI_STATION,
                               min_age=40, max_age=54, prior_tenure=prior)
        prior = 1 + math.floor(random.random() * 6)
        self.recruit_military(POST_ZHENFUSHI, JINYIWEI_STATION,
                               min_age=38, max_age=52, prior_tenure=prior)

    # —— 年度演化 ——

    def gamemin_military(self):
        """每年：老病去职 → 考绩升黜 → 边警战事 → 林下终老 → 递补 → 军功 →
        功臣封爵 → 三孤加衔。

        边警先于递补：战殁腾出的总兵之位当年即补，不虚镇逾年。
        军功既纪而后论爵，爵崇而后加衔（封爵见 mixins/nobility.py）。
        """
        if not self.military_posts:
            return
        self._military_aging_and_exit()
        self._military_term_reassign()
        self._military_events()
        self._military_offstage_deaths()
        self._military_fill_vacancies()
        self._military_merit()
        self._military_jue_check()
        self._military_honorifics_check()

    def _military_honorifics_check(self):
        """三孤加衔：勋劳俱茂的宿将例得公孤（武臣多加太保/少保）。"""
        if random.random() >= 0.12:
            return
        candidates = [
            w for w in self.military_officials
            if w.is_alive and not w.retired and not w.jiaxian
            and w.post in (POST_ZUODUDU, POST_DUDUTONGZHI, POST_TIDU_JINGYING, POST_DUDUQIANSHI, POST_SHOUBEI)
            and w.ability >= 8 and w.merit >= 4
            and (self.year - w.post_since_year) >= 6
        ]
        if candidates:
            w = random.choice(candidates)
            w.jiaxian = random.choice(["太保", "少保"])
            self._append_military_event(
                f"{military_post_display(w.station, w.post)}{w.name}久历戎行，"
                f"勋劳茂著，加{w.jiaxian}衔。"
            )

    def _grant_military_posthumous(self, w, fallen_in_battle=False):
        """武臣卒后赠官（三孤视勋劳；罪废不赠），并及身后追封（见 nobility.py）。"""
        self._military_jue_posthumous(w, fallen_in_battle=fallen_in_battle)
        if getattr(w, "zengguan", "") or getattr(w, "disgraced", False):
            return
        if w.post == POST_ZUODUDU and w.ability >= 8 and w.merit >= 3:
            w.zengguan = random.choice(["太保", "少保"])
        elif w.ability >= 8 and w.merit >= 5:
            w.zengguan = "少保"

    def _mark_military_disgraced(self, w):
        """记罪并执行罪废夺爵副作用；适用于卸任与戴罪降用。"""
        w.disgraced = True
        self._military_jue_strip(w)

    def _remove_military_official(self, w, key, exit_reason, event_text=None,
                                  fallen_in_battle=False):
        """统一卸任：闭合任期、清空席位、按去向处理生死。"""
        self.military_posts[key] = None
        self._close_military_term(w, key, exit_reason)
        if exit_reason in MILITARY_EXIT_DEATH_LIKE:
            w.is_alive = False
            w.death_year = self.year
            w.retired = True
            criminal_death = exit_reason in ("赐死", "伏诛")
            if criminal_death:
                # 罪死先定罪，再结束身后荣典分支；不得让罪臣获得追封、赠官
                # 或谥号，也不得先写一笔随后再以「削爵」反转的爵账。
                self._mark_military_disgraced(w)
            else:
                # 谥先于赠官追封：身后封爵闭账录谥（见
                # nobility._close_jue_record）。罪死不进入此荣典分支。
                if exit_reason not in MILITARY_EXIT_NO_SHIHAO:
                    self._grant_military_shihao(w, fallen_in_battle=fallen_in_battle)
                self._grant_military_posthumous(w, fallen_in_battle=fallen_in_battle)
            # 身后之分野：罪死按削爵配额处理，世爵子承、流爵止其身。
            self._military_jue_on_death(w, exit_reason)
        else:
            w.retired = True
            if exit_reason in ("罢", "劾罢", "削职", "降", "谪贬"):
                self._mark_military_disgraced(w)
        if event_text:
            self._append_military_event(event_text)

    def _pick_military_age_exit_reason(self, w, key):
        """高年去位：武臣致仕为主，间以病免（老将请老还乡）。"""
        if w.age < 70 and random.random() < 0.35:
            return "病免"
        return "致仕"

    def _military_aging_and_exit(self):
        for key in list(self.military_posts.keys()):
            w = self.get_military_post_official(*key)
            if w is None or not w.is_alive or w.retired:
                continue
            station, post, _ = key
            w.age = self.year - w.birth_year
            if w.age >= w.death_age:
                reason = "暴卒" if random.random() < 0.08 else "卒"
                self._remove_military_official(w, key, reason)
                if post in (POST_ZUODUDU, POST_DUDUTONGZHI, POST_JINYIWEI):
                    zeng = f"，赠{w.zengguan}" if getattr(w, "zengguan", "") else ""
                    shi = f"，追谥{w.shihao}{zeng}" if w.shihao else zeng
                    self._append_military_event(
                        f"{military_post_display(station, post)}{w.name}卒于任{shi}。"
                    )
                continue
            if w.age >= MILITARY_RETIRE_AGE:
                chance = 0.10 + 0.05 * (w.age - MILITARY_RETIRE_AGE)
                force_age = (
                    MILITARY_RETIRE_FORCE_AGE_DUDU
                    if post in (POST_ZUODUDU, POST_DUDUTONGZHI, POST_JINYIWEI)
                    else MILITARY_RETIRE_FORCE_AGE
                )
                if w.age >= force_age or random.random() < chance:
                    reason = self._pick_military_age_exit_reason(w, key)
                    event = None
                    if post == POST_ZUODUDU:
                        event = f"{station}都督府左都督{w.name}累疏请老，帝赐金帛归第。"
                    elif post == POST_JINYIWEI:
                        event = f"锦衣卫指挥使{w.name}乞骸骨，帝加恩礼遣之归第。"
                    self._remove_military_official(w, key, reason, event)
                    continue
            # 中途：师老无功、言官劾其偾事、间以病免
            tenure = self.year - w.post_since_year
            if tenure < 2:
                continue
            base = 0.05 if post in (POST_ZUODUDU, POST_JINYIWEI) else 0.06
            if w.ability <= 3:
                base += 0.03
            if w.merit <= -3:
                base += 0.03
            if random.random() >= base:
                continue
            weights = {
                "劾罢": 16, "罢": 12, "病免": 14, "致仕": 6,
                "降": 10, "削职": 6,
            }
            if w.ability >= 7:
                weights["病免"] += 8
                weights["罢"] = max(0, weights["罢"] - 4)
                weights["降"] = max(0, weights["降"] - 4)
            if w.merit <= -3:
                weights["劾罢"] += 10
                weights["降"] += 8
            reason = self._military_weighted_choice(weights)
            texts = {
                "劾罢": f"言官劾{military_post_display(station, post)}{w.name}师老无功，诏罢其任。",
                "罢": f"诏罢{military_post_display(station, post)}{w.name}，还京师待命。",
                "病免": f"{military_post_display(station, post)}{w.name}以金创屡发，疏请解任调理。",
                "致仕": f"{military_post_display(station, post)}{w.name}上印绶请老，优诏许之。",
                "削职": f"{military_post_display(station, post)}{w.name}坐失机削职，充为事官。",
                "降": None,  # 降用需寻边镇虚位，另行纪事
            }
            notable = (
                post in (POST_ZUODUDU, POST_JINYIWEI)
                or w.ability >= 7 or reason == "削职"
            )
            event = texts.get(reason) if notable else None
            if reason == "降":
                # 降用：若有边镇虚位，降为总兵戴罪自效；否则罢免
                target = next(
                    (k for k in military_seat_keys()
                     if k[1] == POST_ZONGBING and self.military_posts.get(k) is None),
                    None,
                )
                if target is not None:
                    self._mark_military_disgraced(w)
                    self._move_military_official(w, key, target, "降")
                    self._append_military_event(
                        f"{military_post_display(station, post)}{w.name}偾事，"
                        f"降为{target[0]}总兵，戴罪自效。"
                    )
                    continue
                reason = "罢"
                event = f"边镇无虚位，诏罢{military_post_display(station, post)}{w.name}，放归田里。"
            self._remove_military_official(w, key, reason, event)

    def _military_weighted_choice(self, weights):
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

    def _best_zongbing_for_dudu(self):
        """堪升都督的在任总兵：武略≥5、行伍满年、有军功者，择最优。"""
        best = None
        for station in BORDER_STATIONS:
            w = self.get_military_post_official(station, POST_ZONGBING, 0)
            if w is None or not w.is_alive or w.retired:
                continue
            if w.ability < 5 or w.merit < 1:
                continue
            if (self.year - w.post_since_year) < TERM_MIN_ZONGBING:
                continue
            if not self._military_meets_service_floor(w, POST_ZUODUDU):
                continue
            if best is None or w.ability > best.ability or (
                w.ability == best.ability and w.merit > best.merit
            ):
                best = w
        return best

    def _best_duzhui_for_tongzhi(self, target_post=POST_DUDUTONGZHI):
        """堪升都督职位的在任都指挥使，按目标职位行伍门槛择优。"""
        best = None
        for prov in DUZHUI_PROVINCES:
            w = self.get_military_post_official(prov, POST_DUZHIHUISHI, 0)
            if w is None or not w.is_alive or w.retired:
                continue
            if w.ability < 4:
                continue
            if (self.year - w.post_since_year) < TERM_MIN_DUZHUI:
                continue
            if not self._military_meets_service_floor(w, target_post):
                continue
            if best is None or w.ability > best.ability or (
                w.ability == best.ability and w.merit > best.merit
            ):
                best = w
        return best

    def _best_zongbing_for_qianshi(self):
        """堪升佥事的在任总兵：武略≥4、行伍满年者，择最优。"""
        best = None
        for station in BORDER_STATIONS:
            w = self.get_military_post_official(station, POST_ZONGBING, 0)
            if w is None or not w.is_alive or w.retired:
                continue
            if w.ability < 4:
                continue
            if (self.year - w.post_since_year) < TERM_MIN_ZONGBING:
                continue
            if (self.year - w.entry_year) < self._min_career_before_military_post(POST_DUDUQIANSHI):
                continue
            if best is None or w.ability > best.ability or (
                w.ability == best.ability and w.merit > best.merit
            ):
                best = w
        return best

    def _best_duzhui_for_qianshi(self):
        """堪升佥事的在任都指挥使：武略≥4、行伍满年者，择最优。"""
        best = None
        for prov in DUZHUI_PROVINCES:
            w = self.get_military_post_official(prov, POST_DUZHIHUISHI, 0)
            if w is None or not w.is_alive or w.retired:
                continue
            if w.ability < 4:
                continue
            if (self.year - w.post_since_year) < TERM_MIN_DUZHUI:
                continue
            if (self.year - w.entry_year) < self._min_career_before_military_post(POST_DUDUQIANSHI):
                continue
            if best is None or w.ability > best.ability or (
                w.ability == best.ability and w.merit > best.merit
            ):
                best = w
        return best

    def _best_for_jingying_tidu(self):
        """堪任京营提督者：都督/佥事/总兵中武略≥5、军功≥1、行伍≥16年者择优。"""
        best = None
        for key in military_seat_keys():
            station, post, _ = key
            if post not in (POST_ZUODUDU, POST_DUDUTONGZHI, POST_DUDUQIANSHI, POST_ZONGBING, POST_DUZHIHUISHI):
                continue
            w = self.get_military_post_official(station, post, 0)
            if w is None or not w.is_alive or w.retired:
                continue
            if w.ability < 5 or w.merit < 1:
                continue
            if (self.year - w.entry_year) < self._min_career_before_military_post(POST_TIDU_JINGYING):
                continue
            if best is None or (w.ability, w.merit) > (best.ability, best.merit):
                best = w
        return best

    def _best_for_nanjing_shoubei(self):
        """堪任南京守备者：佥事/都司中武略≥4、行伍满年者择优。"""
        best = None
        for court in DUDU_COURTS:
            w = self.get_military_post_official(court, POST_DUDUQIANSHI, 0)
            if w is not None and w.is_alive and not w.retired and w.ability >= 4:
                if (self.year - w.entry_year) >= self._min_career_before_military_post(POST_SHOUBEI):
                    if best is None or w.ability > best.ability:
                        best = w
        for prov in DUZHUI_PROVINCES:
            w = self.get_military_post_official(prov, POST_DUZHIHUISHI, 0)
            if w is None or not w.is_alive or w.retired:
                continue
            if w.ability < 4:
                continue
            if (self.year - w.entry_year) < self._min_career_before_military_post(POST_SHOUBEI):
                continue
            if best is None or w.ability > best.ability:
                best = w
        return best

    def _military_term_reassign(self):
        """考绩升黜：总兵/都司功高者逢都督府虚位即擢；庸劣者罢黜。"""
        for key in list(self.military_posts.keys()):
            w = self.get_military_post_official(*key)
            if w is None or not w.is_alive or w.retired:
                continue
            station, post, _ = key
            tenure = self.year - w.post_since_year
            if post == POST_ZUODUDU:
                min_term = TERM_MIN_DUDU
            elif post == POST_DUDUTONGZHI:
                min_term = TERM_MIN_TONGZHI
            elif post == POST_DUDUQIANSHI:
                min_term = TERM_MIN_QIANSHI
            elif post == POST_DUZHIHUISHI:
                min_term = TERM_MIN_DUZHUI
            elif post == POST_JINYIWEI:
                min_term = TERM_MIN_JINYIWEI
            elif post == POST_TIDU_JINGYING:
                min_term = TERM_MIN_TIDU
            elif post == POST_ZHENFUSHI:
                min_term = TERM_MIN_ZHENFU
            elif post == POST_SHOUBEI:
                min_term = TERM_MIN_SHOUBEI
            else:
                min_term = TERM_MIN_ZONGBING
            if tenure < min_term:
                continue
            chance = TERM_END_BASE + (tenure - min_term) * TERM_END_EXTRA
            if random.random() >= chance:
                continue
            if (
                post == POST_ZONGBING
                and w.ability >= 7
                and w.merit >= 2
                and self._military_meets_service_floor(w, POST_ZUODUDU)
            ):
                # 功高等擢：今岁都督府有虚位方擢（虚位于 aging 阶段产生）
                vacant_dudu = next(
                    (k for k in military_seat_keys()
                     if k[1] == POST_ZUODUDU and self.military_posts.get(k) is None),
                    None,
                )
                if vacant_dudu is not None:
                    self._move_military_official(w, key, vacant_dudu, "升迁")
                    self._append_military_event(
                        f"以军功擢{station}总兵{w.name}为{vacant_dudu[0]}都督府左都督，"
                        f"节制京营。"
                    )
            elif w.ability <= 3 or w.merit <= -3:
                reason = "劾罢" if w.merit <= -3 else "罢"
                self._remove_military_official(w, key, reason)
            # 其余：仍守本镇，历事如故

    def _military_offstage_deaths(self):
        """去职仍在世者林下终老：继续计龄，至天年而卒。"""
        for w in self.military_officials:
            if not w.is_alive or not w.retired:
                continue
            w.age = self.year - w.birth_year
            if w.age >= w.death_age:
                w.is_alive = False
                w.death_year = self.year
                if not getattr(w, "disgraced", False) or random.random() >= 0.6:
                    self._grant_military_shihao(w)
                # 闲住而卒之世爵（袭爵者多冠带闲住）仍由子承袭
                self._military_jue_on_death(w, "卒")

    def _military_fill_vacancies(self):
        """递补：都督缺（本府同知序进 → 总兵择优 → 都司择优）；
        同知缺（佥事序进 → 总兵/都司择优）；佥事缺（总兵/都司择优）；
        总兵缺另募宿将；都司缺另简；京营/留都/缇帅缺专简亲信。"""
        for court in DUDU_COURTS:
            key = (court, POST_ZUODUDU, 0)
            if self.military_posts.get(key) is not None:
                continue
            # 府内序进：同知升左都督（五府故事，贰职递补）；佥事亦可序进同知后再进
            tongzhi = self.get_military_post_official(court, POST_DUDUTONGZHI, 0)
            if (
                tongzhi is not None
                and tongzhi.ability >= 5
                and self._military_meets_service_floor(tongzhi, POST_ZUODUDU)
            ):
                self._move_military_official(
                    tongzhi, (court, POST_DUDUTONGZHI, 0), key, "升迁",
                )
                self._append_military_event(
                    f"{court}都督府都督同知{tongzhi.name}序进左都督，节制京营。"
                )
                continue
            # 佥事序进（资深佥事亦堪大用）
            qianshi = self.get_military_post_official(court, POST_DUDUQIANSHI, 0)
            if (
                qianshi is not None
                and qianshi.ability >= 6
                and qianshi.merit >= 2
                and self._military_meets_service_floor(qianshi, POST_ZUODUDU)
            ):
                self._move_military_official(
                    qianshi, (court, POST_DUDUQIANSHI, 0), key, "升迁",
                )
                self._append_military_event(
                    f"{court}都督府都督佥事{qianshi.name}以边功序进左都督。"
                )
                continue
            best = self._best_zongbing_for_dudu()
            if best is None:
                best = self._best_duzhui_for_tongzhi(
                    target_post=POST_ZUODUDU,
                )
            if best is not None:
                src_station = best.station
                old_key = self._find_military_key(best)
                self._move_military_official(best, old_key, key, "升迁")
                self._append_military_event(
                    f"{src_station}守将{best.name}累著战功，"
                    f"擢为{court}都督府左都督。"
                )
                continue
            # 勋臣掌五府故事：无序进可擢者，先询闲住勋臣，而后另行召用
            if self._jue_recall_for_dudu(court) is None:
                self.recruit_military(POST_ZUODUDU, court,
                                       min_age=45, max_age=58)
        for court in DUDU_COURTS:
            key = (court, POST_DUDUTONGZHI, 0)
            if self.military_posts.get(key) is not None:
                continue
            # 佥事序进同知
            qianshi = self.get_military_post_official(court, POST_DUDUQIANSHI, 0)
            if qianshi is not None and qianshi.ability >= 5 and (
                self.year - qianshi.entry_year
            ) >= self._min_career_before_military_post(POST_DUDUTONGZHI):
                self._move_military_official(
                    qianshi, (court, POST_DUDUQIANSHI, 0), key, "升迁",
                )
                self._append_military_event(
                    f"{court}都督府都督佥事{qianshi.name}序进都督同知。"
                )
                continue
            best = self._best_zongbing_for_dudu() or self._best_duzhui_for_tongzhi()
            if best is not None:
                src_station = best.station
                old_key = self._find_military_key(best)
                self._move_military_official(best, old_key, key, "升迁")
                if best.ability >= 7:
                    self._append_military_event(
                        f"{src_station}守将{best.name}累著劳绩，"
                        f"擢为{court}都督府都督同知。"
                    )
                continue
            if self._recall_jue_for_vacancy(court, POST_DUDUTONGZHI):
                continue
            self.recruit_military(POST_DUDUTONGZHI, court,
                                   min_age=43, max_age=56)
        for court in DUDU_COURTS:
            key = (court, POST_DUDUQIANSHI, 0)
            if self.military_posts.get(key) is not None:
                continue
            best = self._best_zongbing_for_qianshi() or self._best_duzhui_for_qianshi()
            if best is not None:
                src_station = best.station
                old_key = self._find_military_key(best)
                self._move_military_official(best, old_key, key, "升迁")
                if best.ability >= 6:
                    self._append_military_event(
                        f"以军功擢{src_station}守将{best.name}为{court}都督府都督佥事。"
                    )
                continue
            if self._recall_jue_for_vacancy(court, POST_DUDUQIANSHI):
                continue
            self.recruit_military(POST_DUDUQIANSHI, court,
                                   min_age=40, max_age=54)
        for station in BORDER_STATIONS:
            key = (station, POST_ZONGBING, 0)
            if self.military_posts.get(key) is not None:
                continue
            # 闲住勋臣遇边镇之缺亦得起复（起复不得则另募宿将）
            if self._jue_recall_for_zongbing(station) is None:
                self.recruit_military(POST_ZONGBING, station,
                                       min_age=36, max_age=50)
        for prov in DUZHUI_PROVINCES:
            key = (prov, POST_DUZHIHUISHI, 0)
            if self.military_posts.get(key) is not None:
                continue
            if self._recall_jue_for_vacancy(prov, POST_DUZHIHUISHI):
                continue
            self.recruit_military(POST_DUZHIHUISHI, prov,
                                   min_age=40, max_age=54)
        # 京营提督：择优自五军都督/总兵，或专简勋戚宿将
        key = (JINGYING_STATION, POST_TIDU_JINGYING, 0)
        if self.military_posts.get(key) is None:
            best = self._best_for_jingying_tidu()
            if best is not None:
                old_key = self._find_military_key(best)
                src = best.station
                self._move_military_official(best, old_key, key, "升迁")
                self._append_military_event(
                    f"以宿将{best.name}提督京营戎政，总练五军三千神机诸营。"
                )
            else:
                if not self._recall_jue_for_vacancy(
                    JINGYING_STATION, POST_TIDU_JINGYING,
                ):
                    self.recruit_military(POST_TIDU_JINGYING, JINGYING_STATION,
                                           min_age=45, max_age=58)
        # 南京守备：留都重镇，择优自佥事/都司
        key = (NANJING_STATION, POST_SHOUBEI, 0)
        if self.military_posts.get(key) is None:
            best = self._best_for_nanjing_shoubei()
            if best is not None:
                old_key = self._find_military_key(best)
                self._move_military_official(best, old_key, key, "升迁")
                self._append_military_event(
                    f"以{best.station}宿将{best.name}守备南京，节制留都军务。"
                )
            else:
                if not self._recall_jue_for_vacancy(NANJING_STATION, POST_SHOUBEI):
                    self.recruit_military(POST_SHOUBEI, NANJING_STATION,
                                           min_age=43, max_age=56)
        key = (JINYIWEI_STATION, POST_JINYIWEI, 0)
        if self.military_posts.get(key) is None:
            if not self._recall_jue_for_vacancy(
                JINYIWEI_STATION, POST_JINYIWEI,
            ):
                self.recruit_military(POST_JINYIWEI, JINYIWEI_STATION,
                                       min_age=40, max_age=54)
        key = (JINYIWEI_STATION, POST_ZHENFUSHI, 0)
        if self.military_posts.get(key) is None:
            if not self._recall_jue_for_vacancy(
                JINYIWEI_STATION, POST_ZHENFUSHI,
            ):
                self.recruit_military(POST_ZHENFUSHI, JINYIWEI_STATION,
                                       min_age=38, max_age=52)
        # 兜底：仍空者直接简用宿将，保证 36 席常满（防极端情形下选才阈值过严而虚位逾年）
        for key in military_seat_keys():
            if self.military_posts.get(key) is None:
                station, post, _ = key
                if post == POST_ZUODUDU:
                    self.recruit_military(post, station, min_age=45, max_age=58)
                elif post == POST_DUDUTONGZHI:
                    self.recruit_military(post, station, min_age=43, max_age=56)
                elif post == POST_DUDUQIANSHI:
                    self.recruit_military(post, station, min_age=40, max_age=54)
                elif post == POST_ZONGBING:
                    self.recruit_military(post, station, min_age=36, max_age=50)
                elif post == POST_DUZHIHUISHI:
                    self.recruit_military(post, station, min_age=40, max_age=54)
                elif post == POST_TIDU_JINGYING:
                    self.recruit_military(post, station, min_age=45, max_age=58)
                elif post == POST_SHOUBEI:
                    self.recruit_military(post, station, min_age=43, max_age=56)
                elif post == POST_JINYIWEI:
                    self.recruit_military(post, station, min_age=40, max_age=54)
                elif post == POST_ZHENFUSHI:
                    self.recruit_military(post, station, min_age=38, max_age=52)
                else:
                    self.recruit_military(post, station)

    def _recall_jue_for_vacancy(self, station, post):
        """普通补员前先起复有资历的世爵武臣（兼容精简测试宿主）。"""
        recall = getattr(self, "_jue_recall_for_post", None)
        return bool(recall and recall(station, post))

    def _move_military_official(self, w, old_key, new_key, exit_reason):
        """移任（升迁/降用）：闭合旧任期、就任新席位。"""
        if old_key is not None:
            self._close_military_term(w, old_key, exit_reason)
            self.military_posts[old_key] = None
        self.military_posts[new_key] = w.id
        w.post = new_key[1]
        w.station = new_key[0]
        w.post_since_year = self.year
        self._apply_military_post_floor(w, new_key[1])
        self._open_military_term(w, *new_key)

    def _military_merit(self):
        """军功累计：良将教练士马，庸帅武备废弛。"""
        for w in self.military_officials:
            if not w.is_alive or w.retired:
                continue
            if w.ability >= 6:
                w.merit += 1
            elif w.ability <= 3:
                w.merit -= 1

    def _military_events(self):
        """边警：虏骑入寇、将帅失律、出塞大捷（皆扣/益国运，入纪事）。

        衰世（国运<30）边患更烈：庸帅亦不能免，御虏益艰。
        另有缇帅缉事：锦衣卫侦缉奸宄或罗织兴狱，亦系国运。
        """
        troubled_times = self.dynasty_hp < 30
        for station in BORDER_STATIONS:
            key = (station, POST_ZONGBING, 0)
            w = self.get_military_post_official(station, POST_ZONGBING, 0)
            if w is None or not w.is_alive or w.retired:
                if random.random() < 0.03:
                    self.dynasty_hp = max(1.0, self.dynasty_hp - 1.5)
                    self._append_military_event(
            fl.border_vacant_text(station),
        )
                continue
            weak = w.ability <= 3 or (troubled_times and w.ability <= 4)
            if weak and random.random() < 0.06:
                self.dynasty_hp = max(1.0, self.dynasty_hp - 2)
                w.merit -= 2
                if random.random() < 0.35:
                    # 战殁：总兵力战殉国，例得美谥
                    self._remove_military_official(
                        w, key, "战殁", fallen_in_battle=True,
                    )
                    zeng = f"，赠{w.zengguan}" if getattr(w, "zengguan", "") else ""
                    shi = f"，追谥{w.shihao}{zeng}" if w.shihao else zeng
                    self._append_military_event(
            fl.border_martyr_text(station, w.name, shi),
        )
                else:
                    # 败军之讥：丧师失律者，军中自有公论
                    if not getattr(w, "nickname", "") and random.random() < 0.5:
                        w.nickname = fl.roll_nickname_military_loser()
                    self._append_military_event(
            fl.border_lose_text(station, w.name),
        )
            elif w.ability >= 7 and w.merit >= 1 and random.random() < 0.05:
                self.dynasty_hp = min(100.0, self.dynasty_hp + 1.5)
                w.merit += 2
                # 名将之目：骁果大捷者或得军中之号
                if not getattr(w, "nickname", ""):
                    w.nickname = fl.roll_nickname_military_hero(w.ability, w.merit)
                self._append_military_event(
            fl.border_sortie_text(station, w.name),
        )
                # 大捷即封：军功茂者即以边功封爵（见 nobility.py）
                self._military_jue_war_grant(w)
        self._jinyiwei_events()

    def _jinyiwei_events(self):
        """缇帅缉事：锦衣卫指挥使侦缉奸宄或罗织诏狱（皆扣/益国运，入纪事）。

        干练之帅缉获谋逆，卫所肃然；苛刻之帅罗织成狱，朝野侧目。
        衰世奸宄萌生，缉事尤关紧要。
        """
        key = (JINYIWEI_STATION, POST_JINYIWEI, 0)
        w = self.get_military_post_official(JINYIWEI_STATION, POST_JINYIWEI, 0)
        if w is None or not w.is_alive or w.retired:
            return
        troubled_times = self.dynasty_hp < 30
        if w.ability >= 7 and (w.merit >= 1 or troubled_times) and random.random() < 0.05:
            self.dynasty_hp = min(100.0, self.dynasty_hp + 1.0)
            w.merit += 2
            self._append_military_event(
            fl.jinyiwei_good_text(w.name),
        )
        elif (w.ability <= 3 or (troubled_times and w.ability <= 4)) and random.random() < 0.05:
            self.dynasty_hp = max(1.0, self.dynasty_hp - 1.5)
            w.merit -= 2
            self._append_military_event(
            fl.jinyiwei_bad_text(w.name),
        )

    # —— 身后谥号 ——

    def _grant_military_shihao(self, w, fallen_in_battle=False):
        """身后追谥：武臣以「武」「忠」字为首；殉国者例得美谥；
        功臣有爵者谥必从优（勋臣不获次等之谥，见 nobility.py）。"""
        if w.shihao:
            return
        if fallen_in_battle:
            pool = WU_SHIHAO_TOP if (w.ability >= 6 or w.merit >= 2) else WU_SHIHAO_COMMON
        elif getattr(w, "jue_rank", 0):
            # 勋臣之谥从优：公侯伯卒，美谥常谥给之，次等不与
            pool = WU_SHIHAO_TOP if (w.ability >= 7 or w.merit >= 5) else WU_SHIHAO_COMMON
        elif w.ability >= 8 and w.merit >= 3 and random.random() < 0.5:
            pool = WU_SHIHAO_TOP
        elif w.ability >= 5 or w.merit >= 1:
            pool = WU_SHIHAO_COMMON
        else:
            pool = WU_SHIHAO_MODEST
        used = self.used_military_shihao
        candidates = [s for s in pool if s not in used]
        if not candidates and getattr(w, "jue_rank", 0):
            # 勋臣美谥亦尽：重谥美谥而不予次等（一朝不重谥，从权）
            candidates = list(dict.fromkeys(WU_SHIHAO_TOP + WU_SHIHAO_COMMON))
        if not candidates:
            all_pool = WU_SHIHAO_TOP + WU_SHIHAO_COMMON + WU_SHIHAO_MODEST
            candidates = [s for s in dict.fromkeys(all_pool) if s not in used]
        if not candidates:
            candidates = list(dict.fromkeys(WU_SHIHAO_COMMON + WU_SHIHAO_MODEST))
        w.shihao = random.choice(candidates)
        used.add(w.shihao)

    # —— 任期账 ——

    def _new_military_record(self, w):
        return {
            "mid": w.id,
            "name": w.name,
            "ability": w.ability,
            "merit": w.merit,
            "station": w.station,
            "post": w.post,
            "start_year": self.year,
            "end_year": None,
            "exit": "",
        }

    def _open_military_term(self, w, station, post, index=0, start_year=None):
        key = (station, post, index)
        hist = self.military_post_history.setdefault(key, [])
        rec = self._new_military_record(w)
        if start_year is not None:
            rec["start_year"] = start_year
        rec["station"] = station
        rec["post"] = post
        rec["ability"] = w.ability
        hist.append(rec)

    def _close_military_term(self, w, key, exit_reason):
        hist = self.military_post_history.get(key) or []
        for i in range(len(hist) - 1, -1, -1):
            rec = hist[i]
            if rec.get("mid") == w.id and rec["end_year"] is None:
                if exit_reason in ("升迁", "降") and rec["start_year"] == self.year:
                    hist.pop(i)
                else:
                    rec["end_year"] = self.year
                    rec["exit"] = exit_reason
                break

    def get_military_career(self, wid):
        """某武官本人各席履历，按就任年排序，不混入袭爵亲属履历。"""
        if wid is None:
            return []
        terms = []
        for key, recs in (getattr(self, "military_post_history", None) or {}).items():
            for rec in recs or []:
                if rec.get("mid") == wid:
                    terms.append({**rec, "station": key[0], "post": key[1]})
        terms.sort(key=lambda r: r.get("start_year", 0))
        return terms

    def _append_military_event(self, text):
        """武备纪事：结构与 event_happen() 一致，自动流入纪事表。"""
        time_str = self.era_time_now()
        self.event_happened.append({
            "time": time_str,
            "emperor": self.emperor_zunhao or self.emperor or "",
            "emperor_id": self.emperor_id,
            "event": text,
        })
