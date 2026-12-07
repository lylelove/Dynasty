# -*- coding: utf-8 -*-
"""仕途履历与结衔系统（明制）：

- **初等官职**（观政进士 / 郎署 / 翰苑 / 科道 / 州县）：不占朝堂与地方席位
  （不入 court_posts / local_posts），只写入人物履历——进士及第**立即授职**
  （一甲例入翰林，二甲前列选庶吉士，余授主事/中书/评事/知县/推官等），
  逐年考满循资升转，至郎中 / 知州 / 侍讲学士等资地后，经既有释褐擢用通道
  入朝堂或守郡府（见 exam.py）。
- **招募回溯**：凭空招募的官员按初仕年回溯补全履历
  （知县 → 主事 → 郎中 → 侍郎 → …），使仕途首尾完整。
- **结衔**：文散阶（初授 / 升授）与文勋十级按本品合成全衔，如
  「大明诰授光禄大夫柱国少师兼太子太师吏部尚书华盖殿大学士」
  「大明特进光禄大夫柱国少师兼太子太师吏部尚书建极殿大学士赠太师」。
"""
import math
import random

# —— 品级数值：正一品=18，从一品=17，……正九品=2，从九品=1；0=未入流 ——
PIN_DISPLAY = {
    18: "正一品", 17: "从一品", 16: "正二品", 15: "从二品",
    14: "正三品", 13: "从三品", 12: "正四品", 11: "从四品",
    10: "正五品", 9: "从五品", 8: "正六品", 7: "从六品",
    6: "正七品", 5: "从七品", 4: "正八品", 3: "从八品",
    2: "正九品", 1: "从九品", 0: "未入流",
}

# 文散阶（明制，品级 → (初授, 升授)；考满三年由初授进升授）
WEN_SANJIE = {
    18: ("特进荣禄大夫", "特进光禄大夫"),
    17: ("荣禄大夫", "光禄大夫"),
    16: ("资善大夫", "资政大夫"),
    15: ("中奉大夫", "通奉大夫"),
    14: ("嘉议大夫", "通议大夫"),
    13: ("亚中大夫", "中大夫"),
    12: ("中顺大夫", "中宪大夫"),
    11: ("朝列大夫", "朝议大夫"),
    10: ("奉议大夫", "奉政大夫"),
    9: ("奉训大夫", "奉直大夫"),
    8: ("承直郎", "承德郎"),
    7: ("承务郎", "儒林郎"),
    6: ("承事郎", "文林郎"),
    5: ("从仕郎", "征仕郎"),
    4: ("迪功郎", "修职郎"),
    3: ("迪功佐郎", "修职佐郎"),
    2: ("将仕郎", "登仕郎"),
    1: ("将仕佐郎", "登仕佐郎"),
}

# 文勋十级（从五品以上得勋）
WEN_XUN = {
    18: "左柱国", 17: "柱国", 16: "正治上卿", 15: "正治卿",
    14: "资治尹", 13: "资治少尹", 12: "赞治尹", 11: "赞治少尹",
    10: "修正庶尹", 9: "协正庶尹",
}

# 诰敕之别：从五品以上用诰命（诰授），正六品以下用敕命（敕授）
GAO_GRADE_MIN = 9

# 公孤宫衔品级（本品 = 职事官与加衔中之最高者）
GONGGU_GRADE = {
    "太师": 18, "太傅": 18, "太保": 18,
    "少师": 17, "少傅": 17, "少保": 17,
    "太子太师": 17, "太子太傅": 17, "太子太保": 17,
}

# 公孤加衔例兼宫衔（如「少师兼太子太师」）
GONGXIAN_OF = {
    "太师": "太子太师", "太傅": "太子太傅", "太保": "太子太保",
    "少师": "太子太师", "少傅": "太子太傅", "少保": "太子太保",
}


def combined_jiaxian(title):
    """公孤加衔合成宫衔式全称：少师 → 少师兼太子太师。"""
    gong = GONGXIAN_OF.get(title, "")
    return f"{title}兼{gong}" if gong else title


# —— 初等官职目录（base 名 → 品级；院司全称另查 JUNIOR_FULL）——
JUNIOR_GRADE = {
    # 翰林
    "修撰": 7, "编修": 6, "检讨": 5, "侍读": 8, "侍讲": 8,
    "侍读学士": 9, "侍讲学士": 9, "庶吉士": 0,
    # 部寺（主事/员外郎/郎中前冠六部名，如「吏部主事」）
    "主事": 8, "员外郎": 9, "郎中": 10,
    # 科道与京秩
    "给事中": 5, "监察御史": 6, "中书舍人": 5, "评事": 6,
    "行人": 5, "经历": 5,
    # 外任（带政区）
    "知县": 6, "推官": 7, "知州": 9,
    "按察司佥事": 10, "按察司副使": 12,
    # 教职
    "助教": 3, "学正": 2,
}

# 院司全称（base → 履历展示名）
JUNIOR_FULL = {
    "修撰": "翰林院修撰", "编修": "翰林院编修", "检讨": "翰林院检讨",
    "侍读": "翰林院侍读", "侍讲": "翰林院侍讲",
    "侍读学士": "翰林院侍读学士", "侍讲学士": "翰林院侍讲学士",
    "庶吉士": "翰林院庶吉士",
    "给事中": "给事中", "监察御史": "监察御史", "中书舍人": "中书舍人",
    "评事": "大理寺评事", "行人": "行人司行人", "经历": "通政司经历",
    "知县": "知县", "推官": "推官", "知州": "知州",
    "按察司佥事": "按察司佥事", "按察司副使": "按察司副使",
    "助教": "国子监助教", "学正": "国子监学正",
}

# 考满升转链（base → 可擢 base 元组；空元组为资地之顶，候朝堂/郡府擢用）
JUNIOR_NEXT = {
    "庶吉士": ("编修", "检讨", "主事", "给事中", "监察御史"),  # 三年散馆之选
    "检讨": ("编修",),
    "编修": ("修撰",),
    "修撰": ("侍读", "侍讲"),
    "侍读": ("侍读学士",),
    "侍讲": ("侍讲学士",),
    "侍读学士": (), "侍讲学士": (),
    "主事": ("员外郎",),
    "员外郎": ("郎中",),
    "郎中": (),
    "中书舍人": ("主事", "给事中"),
    "行人": ("主事", "监察御史"),
    "评事": ("员外郎", "按察司佥事"),
    "经历": ("主事", "员外郎"),
    "给事中": ("按察司佥事", "员外郎"),
    "监察御史": ("按察司佥事",),
    "按察司佥事": ("按察司副使",),
    "按察司副使": (),
    "知县": ("知州",),
    "推官": ("知州", "员外郎"),
    "知州": (),
    "助教": ("知县", "主事"),
    "学正": ("助教", "知县"),
}

# 带政区之职（履历与结衔冠省名，如「浙江知县」「山东按察司佥事」）
PROV_BASES = frozenset({"知县", "推官", "知州", "按察司佥事", "按察司副使"})

# 回溯中级任职也会落在地方官职上。新记录的 ``province`` 与 ``post``
# 始终分栏；此集合只用于识别旧档中明确的「省名 + 裸职名」同构记录，
# 不对任意带地名的复合官名作猜测性裁剪。
PROVINCE_TERM_BASES = frozenset({
    *PROV_BASES, "总督", "巡抚", "布政使", "按察使", "知府", "府尹",
})

# 老于候选的按途称谓（翰苑 / 郎署 / 科道 / 州县 / 教职）
JUNIOR_TRACK_LABEL = {
    "翰苑": ("修撰", "编修", "检讨", "侍读", "侍讲", "侍读学士", "侍讲学士", "庶吉士"),
    "郎署": ("主事", "员外郎", "郎中", "中书舍人", "评事", "行人", "经历"),
    "科道": ("给事中", "监察御史", "按察司佥事", "按察司副使"),
    "州县": ("知县", "推官", "知州"),
    "教职": ("助教", "学正"),
}
TRACK_OF_BASE = {
    base: label
    for label, bases in JUNIOR_TRACK_LABEL.items()
    for base in bases
}

_SIX_MINISTRIES_CN = ("吏部", "户部", "礼部", "兵部", "刑部", "工部")
_MINISTRY_SUFFIXES = ("主事", "员外郎", "郎中")

# 院司全称 → base 名（「翰林院修撰」→「修撰」）
FULL_TO_BASE = {full: base for base, full in JUNIOR_FULL.items()}


def junior_base(post):
    """履历官职名 → 目录 base 名（「翰林院修撰」→「修撰」；
    「吏部员外郎」→「员外郎」；未知返回空）。"""
    if not post:
        return ""
    if post in JUNIOR_GRADE:
        return post
    if post in FULL_TO_BASE:
        return FULL_TO_BASE[post]
    for suf in _MINISTRY_SUFFIXES:
        if post.endswith(suf):
            return suf
    return ""


def junior_grade_of(post):
    """履历官职名 → 品级数值（未知返回 0）。"""
    return JUNIOR_GRADE.get(junior_base(post), 0)


def canonical_junior_term(term):
    """返回初等履历项的规范副本，兼容旧档重复存省名的记录。

    旧版回溯曾把 ``province`` 同时写进 ``post``。只有当省份字段非空、
    官职确实以同一省份开头、且去掉前缀后是已知地方官职时才拆开；
    已经分离的记录以及合法复合官名保持原样。
    """
    normalized = dict(term)
    province = normalized.get("province")
    post = normalized.get("post")
    if not isinstance(province, str) or not province \
            or not isinstance(post, str) or not post.startswith(province):
        return normalized
    from dynasty.mixins.local_gov import REGIONS
    if province not in REGIONS:
        return normalized
    bare_post = post[len(province):]
    if bare_post in PROVINCE_TERM_BASES:
        normalized["post"] = bare_post
    return normalized


def junior_display(base, ministry="", province=""):
    """base → 履历展示名；部寺职冠部名，外任职冠政区名。"""
    if not base:
        return ""
    if base in _MINISTRY_SUFFIXES:
        return f"{ministry or random.choice(_SIX_MINISTRIES_CN)}{base}"
    name = JUNIOR_FULL.get(base, base)
    if base in PROV_BASES and province:
        return f"{province}{name}"
    return name


def junior_track_label(post):
    """现任初等官职的途别（翰苑/郎署/科道/州县/教职；未知为空）。"""
    return TRACK_OF_BASE.get(junior_base(post), "")


def scholar_aged_out_display(s):
    """老于候选的按途文案：老于翰苑 / 老于郎署 / 老于州县……"""
    track = junior_track_label(getattr(s, "junior_post", ""))
    return f"老于{track}" if track else "老于候选"


class CareerMixin:
    """仕途履历与结衔：及第授职、考满升转、招募回溯、全衔合成。"""

    # —— 工具 ——

    def _junior_province(self):
        from dynasty.mixins.local_gov import REGIONS
        return random.choice(REGIONS)

    def scholar_junior_display(self, s):
        """进士现任初等官职的全称（外任冠政区名）。"""
        post = getattr(s, "junior_post", "")
        if not post:
            return ""
        if junior_base(post) in PROV_BASES and getattr(s, "junior_province", ""):
            return f"{s.junior_province}{post}"
        return post

    # —— 就任 / 离任初等官职 ——

    def _open_scholar_junior(self, s, post, province=""):
        s.junior_post = post
        s.junior_province = province or ""
        s.junior_since_year = self.year
        s.junior_terms.append({
            "post": post,
            "province": province or "",
            "start_year": self.year,
            "end_year": None,
            "exit": "",
            "ability": s.ability,
        })

    def _close_scholar_junior(self, s, exit_reason):
        for rec in reversed(getattr(s, "junior_terms", None) or []):
            if rec.get("end_year") is None:
                rec["end_year"] = self.year
                rec["exit"] = exit_reason
                return

    def assign_graduation_post(self, s):
        """新科进士授职（明制）：一甲例入翰林（状元修撰、榜眼探花编修）；
        二甲才学优者选庶吉士入馆读书；余观政后授郎署（主事/中书/评事/行人）
        或州县（知县/推官）；三甲多授知县、推官与教职。及第之年即授。"""
        if s.tier == 1:
            post = "翰林院修撰" if s.rank == 1 else "翰林院编修"
            self._open_scholar_junior(s, post)
            return post
        if s.tier == 2:
            if s.ability >= 7 and random.random() < 0.45:
                self._open_scholar_junior(s, "翰林院庶吉士")
                return "翰林院庶吉士"
            r = random.random()
            if r < 0.34:
                post = junior_display("主事")
            elif r < 0.46:
                post = "中书舍人"
            elif r < 0.54:
                post = "大理寺评事"
            elif r < 0.62:
                post = "行人司行人"
            elif r < 0.84:
                post, prov = "知县", self._junior_province()
            else:
                post, prov = "推官", self._junior_province()
            if post in ("知县", "推官"):
                self._open_scholar_junior(s, post, prov)
            else:
                self._open_scholar_junior(s, post)
            return post
        r = random.random()
        if r < 0.46:
            post, prov = "知县", self._junior_province()
        elif r < 0.64:
            post, prov = "推官", self._junior_province()
        elif r < 0.76:
            post, prov = "国子监助教", ""
        elif r < 0.84:
            post, prov = "国子监学正", ""
        elif r < 0.92:
            post, prov = "中书舍人", ""
        else:
            post, prov = junior_display("主事"), ""
        self._open_scholar_junior(s, post, prov)
        return post

    def _promote_junior(self, s, next_base):
        """考满擢任下一初等官职：部寺职沿本部升转，外任职另择政区。"""
        cur = s.junior_post
        cur_base = junior_base(cur)
        ministry = ""
        for pref in _SIX_MINISTRIES_CN:
            if cur.startswith(pref):
                ministry = pref
                break
        if next_base in _MINISTRY_SUFFIXES and not ministry:
            ministry = random.choice(_SIX_MINISTRIES_CN)
        prov = ""
        if next_base in PROV_BASES:
            prov = self._junior_province()
        post = junior_display(next_base, ministry=ministry, province="")
        self._close_scholar_junior(s, "升迁")
        self._open_scholar_junior(s, post, prov)
        return post

    def _shuguan_disperse(self, s):
        """庶吉士散馆（三年学成）：优者留馆授编修/检讨，次授主事/科道，
        又次出为知县。"""
        if s.ability >= 7:
            nxt = random.choice(("编修", "检讨"))
        elif s.ability >= 5:
            nxt = random.choice(("给事中", "监察御史", "主事"))
        else:
            nxt = random.choice(("知县", "主事"))
        return self._promote_junior(s, nxt)

    def scholar_junior_advancement(self):
        """逐年考满：任满三年始议升转，才高者迁速；资地之顶（郎中/知州/
        侍讲学士等）不复升，候朝堂郡府之擢。"""
        for s in self.get_waiting_scholars():
            post = getattr(s, "junior_post", "")
            base = junior_base(post)
            if not base:
                continue
            tenure = self.year - getattr(s, "junior_since_year", self.year)
            if base == "庶吉士":
                if tenure >= 3 and random.random() < 0.5:
                    self._shuguan_disperse(s)
                continue
            if tenure < 3:
                continue
            nxts = JUNIOR_NEXT.get(base)
            if not nxts:
                continue
            chance = min(0.32, 0.08 + 0.035 * max(0, s.ability - 3))
            if random.random() >= chance:
                continue
            self._promote_junior(s, random.choice(nxts))

    def carry_junior_terms(self, scholar, official):
        """释褐擢用：初等官职履历随人转入朝臣/地方官（现任以「升迁」闭合；
        登科录侧的开账同步闭合，防转任后残留重复记录）。"""
        terms = [canonical_junior_term(r)
                 for r in getattr(scholar, "junior_terms", None) or []]
        if getattr(scholar, "junior_post", ""):
            for rec in reversed(terms):
                if rec.get("end_year") is None:
                    rec["end_year"] = self.year
                    rec["exit"] = "升迁"
                    break
            else:
                terms.append({
                    "post": scholar.junior_post,
                    "province": getattr(scholar, "junior_province", "") or "",
                    "start_year": scholar.junior_since_year,
                    "end_year": self.year,
                    "exit": "升迁",
                    "ability": scholar.ability,
                })
        official.junior_terms = terms
        self._close_scholar_junior(scholar, "升迁")

    # —— 招募回溯 ——

    def backfill_junior_career(self, obj, entry_year, upto_year,
                               track=None, mid_bases=None):
        """为凭空招募的官员回溯初仕以来的履历：循升转链逐任补记
        （三至六年一迁），余岁补一任中级官（侍郎/知府/布政使之类），
        使「初仕 → 现职」之间不致空白。"""
        if upto_year is None or upto_year <= entry_year:
            obj.junior_terms = []
            return
        if track is None:
            track = random.choice(("bu", "local", "kedao", "hanlin"))
        start = {
            "local": "知县", "bu": "主事", "kedao": "中书舍人", "hanlin": "编修",
        }.get(track, "主事")
        terms = []
        cur_year = entry_year
        base = start
        for _ in range(4):
            nxts = JUNIOR_NEXT.get(base)
            if not nxts:
                break
            dur = 3 + math.floor(random.random() * 4)
            if cur_year + dur > upto_year - 1:
                break
            prov = self._junior_province() if base in PROV_BASES else ""
            terms.append({
                "post": junior_display(base, province=prov) if base in _MINISTRY_SUFFIXES
                else (JUNIOR_FULL.get(base, base)),
                "province": prov,
                "start_year": cur_year,
                "end_year": cur_year + dur,
                "exit": "升迁",
                "ability": obj.ability,
            })
            cur_year += dur
            base = random.choice(nxts)
        if cur_year == upto_year - 1:
            if terms:
                # 半开区间余一年，沿用末任到现职开账，不另掷一次中级官职。
                terms[-1]["end_year"] = upto_year
            else:
                # 初仕至现职本来仅一年：仍须有一任，不能留下整段空白。
                prov = self._junior_province() if base in PROV_BASES else ""
                terms.append({
                    "post": junior_display(base, province=prov) if base in _MINISTRY_SUFFIXES
                    else JUNIOR_FULL.get(base, base),
                    "province": prov,
                    "start_year": cur_year,
                    "end_year": upto_year,
                    "exit": "升迁",
                    "ability": obj.ability,
                })
        elif mid_bases and cur_year < upto_year - 1:
            mid = random.choice(mid_bases)
            prov = ""
            post = mid
            if mid == "侍郎":
                post = random.choice(_SIX_MINISTRIES_CN) + "侍郎"
            elif mid == "副都御史":
                post = "都察院右副都御史"
            elif mid == "郎中":
                post = random.choice(_SIX_MINISTRIES_CN) + "郎中"
            elif mid in PROV_BASES or mid in ("布政使", "按察使", "巡抚", "知府"):
                prov = self._junior_province()
                # 政区独立存入 province；详情消费端只负责冠一次省名。
                post = mid
            terms.append({
                "post": post,
                "province": prov,
                "start_year": cur_year,
                "end_year": upto_year,
                "exit": "升迁",
                "ability": obj.ability,
            })
        obj.junior_terms = terms

    # —— 全衔合成 ——

    def _gechen_benguan(self, m):
        """阁臣本官（职事）：最近所任六部尚书；无则例兼礼部尚书
        （明制大学士多带尚书衔以重其位）。"""
        if getattr(m, "benguan", ""):
            return m.benguan
        from dynasty.mixins.court import SIX_MINISTRIES
        ids = set(getattr(m, "person_ids", {m.id}))
        best_post, best_year = "", None
        for post in SIX_MINISTRIES:
            for rec in self.post_history.get(post) or []:
                if rec.get("mid") in ids and (
                    best_year is None or rec.get("start_year", 0) >= best_year
                ):
                    best_post, best_year = post, rec.get("start_year", 0)
        return best_post or "礼部尚书"

    def _post_grade_num(self, person):
        """职事官品级数值：朝臣 / 地方官 / 在仕进士三套表。"""
        from dynasty.mixins.court import POST_PINJI
        from dynasty.mixins.local_gov import (
            POST_ZONGDU, POST_XUNFU, POST_BUZHENGSHI,
            POST_ANCHASHI, POST_FUYIN, POST_ZHIFU,
        )
        from dynasty.mixins.military import (
            POST_ZUODUDU, POST_DUDUTONGZHI, POST_DUDUQIANSHI, POST_ZONGBING,
            POST_DUZHIHUISHI, POST_JINYIWEI, POST_ZHENFUSHI,
            POST_TIDU_JINGYING, POST_SHOUBEI,
        )
        military_grade = {
            POST_ZUODUDU: 17, POST_DUDUTONGZHI: 17, POST_DUDUQIANSHI: 16,
            POST_ZONGBING: 14, POST_DUZHIHUISHI: 16, POST_JINYIWEI: 14,
            POST_ZHENFUSHI: 10, POST_TIDU_JINGYING: 17, POST_SHOUBEI: 16,
        }
        local_grade = {
            POST_ZONGDU: 14, POST_XUNFU: 12, POST_BUZHENGSHI: 15,
            POST_ANCHASHI: 14, POST_FUYIN: 14, POST_ZHIFU: 12,
        }
        post = getattr(person, "post", "")
        if hasattr(person, "province"):
            return local_grade.get(post, 0)
        if hasattr(person, "is_military"):
            return military_grade.get(post, 0)
        if hasattr(person, "exam_year") and not hasattr(person, "entry_year"):
            # 在仕进士：现任初等官职在 junior_post（Scholar 无 post 字段）
            return junior_grade_of(getattr(person, "junior_post", ""))
        # 朝臣沿用席位定义与详情的品级权威，不另维护易分歧的数值表。
        # 阁臣的括注仅作说明；未知旧官名仍按未入流处理，不猜测别名。
        pinji = POST_PINJI.get(post, "").split("（", 1)[0]
        return next((grade for grade, label in PIN_DISPLAY.items() if label == pinji), 0)

    def _zhishi_display(self, person):
        """职事官段（全衔之「吏部尚书建极殿大学士」部分）。"""
        from dynasty.mixins.court import (
            POST_SHOUFU, POST_CIFU, QUNFU_POSTS, post_display,
        )
        from dynasty.mixins.local_gov import local_official_title
        post = getattr(person, "post", "")
        if hasattr(person, "province"):
            return local_official_title(person)
        if hasattr(person, "exam_year") and not hasattr(person, "entry_year"):
            disp = self.scholar_junior_display(person)
            return disp or post
        if post in ([POST_SHOUFU, POST_CIFU] + QUNFU_POSTS):
            dianGe = getattr(person, "dianGe", "")
            head = self._gechen_benguan(person)
            return f"{head}{dianGe}大学士" if dianGe else f"{head}大学士"
        return post_display(post) if post else ""

    def dynasty_honor_prefix(self):
        """结衔朝代前缀：国号冠「大」（夏→大夏、唐→大唐）；已冠者不叠。"""
        name = (getattr(self, "dynasty", "") or "").strip() or "明"
        return name if name.startswith("大") else f"大{name}"

    def full_official_title(self, person, dynasty_prefix=None):
        """合成明式全衔：朝代 + [诰授/敕授] + 文散阶 + 文勋 + 加衔（含宫衔）
        + 职事官（阁臣冠本官与殿阁）+ 身后赠官。朝代前缀随国号
        （夏→大夏、唐→大唐；缺省取本局 `self.dynasty`）。例：

        - 大明诰授光禄大夫柱国少师兼太子太师吏部尚书华盖殿大学士
        - 大明特进光禄大夫柱国少师兼太子太师吏部尚书建极殿大学士赠太师

        品级（本品）取职事官与加衔中之最高者；特进为权臣殊恩，
        散阶越至正一品（特进光禄大夫）。
        """
        if person is None:
            return ""
        if dynasty_prefix is None:
            dynasty_prefix = self.dynasty_honor_prefix()
        grade = self._post_grade_num(person)
        jiaxian = getattr(person, "jiaxian", "")
        for title in sorted(GONGGU_GRADE, key=len, reverse=True):
            if jiaxian.startswith(title):
                grade = max(grade, GONGGU_GRADE[title])
                break
        # 任现职满三年者由初授进升授
        is_scholar = hasattr(person, "exam_year") and not hasattr(person, "entry_year")
        if is_scholar:
            since = getattr(person, "junior_since_year", self.year)
        else:
            since = getattr(person, "post_since_year", self.year)
        until = self.year
        if not is_scholar and not hasattr(person, "province") and not hasattr(person, "is_military"):
            # 朝臣留存末任官职；闭任后不可把闲居/身后年份计入考满。
            # 同职起复须匹配本次起任年，不能误用早先已经闭合的任期。
            since = getattr(person, "post_since_year", None)
            ids = set(getattr(person, "person_ids", None) or ())
            ids.add(getattr(person, "id", None))
            history = (getattr(self, "post_history", None) or {}).get(
                getattr(person, "post", ""), []
            ) or []
            term = next((rec for rec in reversed(history)
                         if rec.get("mid") in ids
                         and (since is None or rec.get("start_year") == since)), None)
            if term is not None:
                since = term.get("start_year", since)
            if since is None:
                since = self.year
            end = term.get("end_year") if term is not None else None
            if end is not None:
                until = min(until, end)
            elif (getattr(person, "retired", False)
                  or not getattr(person, "is_alive", True)
                  or getattr(person, "available_local", False)
                  or getattr(person, "recall_ready_year", 0)
                  or (term is not None and term.get("exit"))):
                # 旧档缺闭任年：不编造退职时间，保守地不凭观察年累资。
                # 仅明确未退职而身故、且有卒年的记录可用卒年封顶。
                death = getattr(person, "death_year", -1)
                until = (min(until, death)
                         if not getattr(person, "retired", False)
                         and not getattr(person, "is_alive", True)
                         and not getattr(person, "available_local", False)
                         and not getattr(person, "recall_ready_year", 0)
                         and isinstance(death, int) and death >= 0
                         else since)
        tenured = (until - since) >= 3
        if getattr(person, "tejin", False):
            sanjie = "特进光禄大夫"
        else:
            pair = WEN_SANJIE.get(grade)
            # 未入流（庶吉士）无散阶，径署职名
            sanjie = (pair[1] if tenured else pair[0]) if pair else ""
        parts = [dynasty_prefix]
        if sanjie:
            if not sanjie.startswith("特进"):
                parts.append("诰授" if grade >= GAO_GRADE_MIN else "敕授")
            parts.append(sanjie)
            xun = WEN_XUN.get(grade, "") if grade >= GAO_GRADE_MIN else ""
            if xun:
                parts.append(xun)
        if jiaxian:
            parts.append(jiaxian)
        zhishi = self._zhishi_display(person)
        if zhishi:
            parts.append(zhishi)
        zengguan = getattr(person, "zengguan", "")
        if zengguan and not person.is_alive:
            parts.append(f"赠{zengguan}")
        return "".join(parts)
