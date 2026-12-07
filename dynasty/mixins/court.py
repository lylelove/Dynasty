# -*- coding: utf-8 -*-
"""朝廷：内阁、六部（尚书/侍郎）、都察院、通政司、大理寺、翰林院、
詹事府、太仆寺、太常寺、光禄寺、鸿胪寺、国子监、钦天监、尚宝司及
六科都给事中的自动演化（老病致仕、卒于任、递补拜相），另辖三公三孤
加衔与卒后赠官。"""
import math
import random

from dynasty.models import Minister
from dynasty.mixins.career import combined_jiaxian
from dynasty import flavor as fl

# 官职（明制）：既有内阁、六部、九卿、卿贰、寺监、翰苑、科道，及各衙门属官。
POST_SHOUFU = "首辅"
POST_CIFU = "次辅"
QUNFU_POSTS = ["群辅一", "群辅二", "群辅三"]   # 内阁大学士（不分先后，界面统称群辅）
SIX_MINISTRIES = ["吏部尚书", "户部尚书", "礼部尚书", "兵部尚书", "刑部尚书", "工部尚书"]
POST_LIBU_SHANGSHU = "礼部尚书"   # 知贡举：科举主考例行由礼部尚书充任
SIX_DEPUTIES = ["吏部侍郎", "户部侍郎", "礼部侍郎", "兵部侍郎", "刑部侍郎", "工部侍郎"]
# 九卿之列（六部之外）：都御史掌纠劾，通政使掌章奏出纳，大理寺卿掌谳狱，
# 太常寺卿掌郊庙礼乐，光禄寺卿掌祭祀宴享，鸿胪寺卿掌朝会宾赞
POST_YUSHI_LEFT = "左都御史"
POST_YUSHI_RIGHT = "右都御史"
FUDUYUSHI_POSTS = ["左副都御史", "右副都御史"]
POST_TONGZHENGSHI = "通政使"
POST_TONGZHENG_RIGHT = "右通政"
POST_TONGZHENG_LEFT_COUNCILLOR = "左参议"
POST_TONGZHENG_RIGHT_COUNCILLOR = "右参议"
POST_DALISIQING = "大理寺卿"
POST_DALISHAOQING = "大理寺少卿"
POST_TAICHANG = "太常寺卿"
POST_TAICHANG_SHAOQING = "太常寺少卿"
POST_GUANGLU = "光禄寺卿"
POST_GUANGLU_SHAOQING = "光禄寺少卿"
POST_HONGLU = "鸿胪寺卿"
POST_HONGLU_SHAOQING = "鸿胪寺少卿"
JIUQING_EXTRA_POSTS = [
    POST_YUSHI_LEFT, POST_YUSHI_RIGHT, POST_TONGZHENGSHI, POST_DALISIQING,
    POST_TAICHANG, POST_GUANGLU, POST_HONGLU,
]
# 卿贰之池：侍郎、副都御史与清华清要 / 寺监 / 东宫 / 科道之职（储相之地）
# —— 翰苑（掌院）、东宫（詹事/少詹事/左庶子）、监寺（太仆/国子祭酒/钦天监正/尚宝卿）、科道（都给事中）
POST_HANLIN = "掌院学士"
POST_ZHANSHI = "詹事"
POST_TAIPU = "太仆寺卿"
POST_JIJIU = "国子监祭酒"
POST_QINTIAN = "钦天监正"
POST_SHANGBAO = "尚宝司卿"
POST_SHAOZHANSHI = "少詹事"
POST_ZUOSHUZI = "左庶子"
POST_DOUJISHIZHONG = "都给事中"
POST_TAIPU_SHAOQING = "太仆寺少卿"
TONGZHENG_DEPUTIES = [
    POST_TONGZHENG_RIGHT,
    POST_TONGZHENG_LEFT_COUNCILLOR,
    POST_TONGZHENG_RIGHT_COUNCILLOR,
]
TEMPLE_DEPUTIES = [
    POST_DALISHAOQING,
    POST_TAICHANG_SHAOQING,
    POST_GUANGLU_SHAOQING,
    POST_HONGLU_SHAOQING,
    POST_TAIPU_SHAOQING,
]
QINGYI_POOL = SIX_DEPUTIES + FUDUYUSHI_POSTS + [
    POST_HANLIN, POST_ZHANSHI, POST_TAIPU,
    POST_JIJIU, POST_QINTIAN, POST_SHANGBAO,
    POST_SHAOZHANSHI, POST_ZUOSHUZI, POST_DOUJISHIZHONG,
    *TONGZHENG_DEPUTIES, *TEMPLE_DEPUTIES,
]
ALL_POSTS = (
    [POST_SHOUFU, POST_CIFU] + QUNFU_POSTS + SIX_MINISTRIES
    + JIUQING_EXTRA_POSTS + QINGYI_POOL
)

# 殿阁大学士名号（明制：中极/建极/文华/武英/文渊阁/东阁；华盖为中极前名）
DIANGE_NAMES = ["中极殿", "建极殿", "文华殿", "武英殿", "文渊阁", "东阁", "华盖殿"]

# 三公三孤（虚衔：柄国重臣加官，卒后赠官；不设席位）
SANGONG_TITLES = ["太师", "太傅", "太保"]
SANGU_TITLES = ["少师", "少傅", "少保"]

# 品级（明制，供详情弹窗与文档展示；总督/巡抚为差衔见 local_gov）
POST_PINJI = {
    POST_SHOUFU: "正五品（殿阁大学士）",
    POST_CIFU: "正五品（殿阁大学士）",
    **{p: "正五品（殿阁大学士）" for p in QUNFU_POSTS},
    **{p: "正二品" for p in SIX_MINISTRIES},
    **{p: "正三品" for p in SIX_DEPUTIES},
    POST_YUSHI_LEFT: "正二品",
    POST_YUSHI_RIGHT: "正二品",
    **{p: "正三品" for p in FUDUYUSHI_POSTS},
    POST_TONGZHENGSHI: "正三品",
    POST_TONGZHENG_RIGHT: "正四品",
    POST_TONGZHENG_LEFT_COUNCILLOR: "正五品",
    POST_TONGZHENG_RIGHT_COUNCILLOR: "正五品",
    POST_DALISIQING: "正三品",
    POST_DALISHAOQING: "正四品",
    POST_TAICHANG: "正三品",
    POST_TAICHANG_SHAOQING: "正四品",
    POST_GUANGLU: "从三品",
    POST_GUANGLU_SHAOQING: "从四品",
    POST_HONGLU: "正四品",
    POST_HONGLU_SHAOQING: "从五品",
    POST_HANLIN: "正五品",
    POST_ZHANSHI: "正三品",
    POST_TAIPU: "从三品",
    POST_TAIPU_SHAOQING: "从四品",
    POST_JIJIU: "从四品",
    POST_QINTIAN: "正五品",
    POST_SHANGBAO: "正五品",
    POST_SHAOZHANSHI: "正四品",
    POST_ZUOSHUZI: "正五品",
    POST_DOUJISHIZHONG: "正七品",
}

# 致仕：65 起逐年概率上升，75 强制（首辅恋栈：概率减半，78 强制）
RETIRE_AGE = 65
RETIRE_FORCE_AGE = 75
RETIRE_FORCE_AGE_SHOUFU = 78

# 朝臣谥号（文臣以「文」字为首；文正为极品，历代不轻授）
MINISTER_SHIHAO_TOP = ["文正", "文贞", "文成", "文忠"]
MINISTER_SHIHAO_COMMON = [
    "文端", "文定", "文简", "文懿", "文肃", "文毅", "文宪", "文庄",
    "文敬", "文裕", "文节", "文靖", "文穆", "文昭", "文恪", "文恭",
    "文襄", "文清", "文安", "文和", "文敏", "文通", "文达", "文直",
    "文惠", "文良", "文静", "文慎", "文介", "文修", "文洁", "文确",
]
# 材具平庸者亦有身后之谥（略次一等，仍以文臣常谥）
MINISTER_SHIHAO_MODEST = [
    "文勤", "文恪", "文敏", "文直", "文惠", "文良", "文通", "文达",
    "文静", "文慎", "文介", "文确", "文端", "文定", "文简", "文懿",
    "文肃", "文毅", "文宪", "文庄", "文敬", "文裕", "文节", "文靖",
    "文穆", "文昭", "文恭", "文襄", "文清", "文安", "文和", "文修",
]

# 权臣：主弱（帝能力≤3）而相强（首辅能力≥8、野心≥7）且秉政有年
# ——才足以震主，志又在焉，方成威福之局（野心不足者虽才高亦不过能臣）
QUANCHEN_EMPEROR_AB_MAX = 3
QUANCHEN_SHOUFU_AB_MIN = 8
QUANCHEN_SHOUFU_AMBITION_MIN = 7
QUANCHEN_MIN_TENURE = 5

# 夺情：重臣丁忧而朝局倚之，诏夺情墨绖视事（言官必哗然）
DUOQING_AB_MIN = 7

# 去向文案（历任表 / 弹窗 / 国史）——仿史实：不止致仕与升迁
# 码值短而稳；展示文案可随朝代语感微调
EXIT_LABELS = {
    "卒": "卒于任",
    "暴卒": "暴卒于任",
    "致仕": "致仕",
    "病免": "以疾致仕",
    "终养": "乞终养",
    "丁忧": "丁忧去位",
    "罢": "罢黜",
    "劾罢": "为言官所劾罢",
    "削职": "削职闲住",
    "外放": "外放边郡",
    "谪贬": "谪贬",
    "赐死": "赐死",
    "伏诛": "伏诛",
    "升迁": "升迁",
    "": "在任",
}

# 去职大类
EXIT_DEATH_LIKE = frozenset({"卒", "暴卒", "赐死", "伏诛"})
EXIT_NO_SHIHAO = frozenset({"伏诛", "赐死"})  # 罪死多不获美谥


def post_display(post):
    """界面/纪事用职名：群辅一/二/三统称「群辅」；都御史冠以院名，寺监冠全称。"""
    if post in QUNFU_POSTS:
        return "群辅"
    if post == POST_YUSHI_LEFT:
        return "都察院左都御史"
    if post == POST_YUSHI_RIGHT:
        return "都察院右都御史"
    if post in FUDUYUSHI_POSTS:
        return f"都察院{post}"
    if post == POST_HANLIN:
        return "翰林院掌院学士"
    if post in TONGZHENG_DEPUTIES:
        return f"通政司{post}"
    if post in TEMPLE_DEPUTIES:
        return post
    if post == POST_ZHANSHI:
        return "詹事府詹事"
    if post == POST_SHAOZHANSHI:
        return "詹事府少詹事"
    if post == POST_ZUOSHUZI:
        return "詹事府左庶子"
    if post == POST_JIJIU:
        return "国子监祭酒"
    if post == POST_QINTIAN:
        return "钦天监监正"
    if post == POST_SHANGBAO:
        return "尚宝司卿"
    if post == POST_TAICHANG:
        return "太常寺卿"
    if post == POST_GUANGLU:
        return "光禄寺卿"
    if post == POST_HONGLU:
        return "鸿胪寺卿"
    if post == POST_DOUJISHIZHONG:
        return "六科都给事中"
    if post == POST_TAIPU:
        return "太仆寺卿"
    return post


def empty_post_history():
    """各官职历任账空表。"""
    return {p: [] for p in ALL_POSTS}


def format_term_years(start_year, end_year, current_year):
    """历任表任期文案：不用绝对年号（开局 year=0 回溯会成负数）。"""
    end = end_year if end_year is not None else current_year
    years = max(0, end - start_year)
    if end_year is None:
        if start_year < 0:
            return f"在任 {years} 年（开国前已任）"
        return f"在任 {years} 年"
    if years <= 0:
        return "未满一年"
    if start_year < 0:
        return f"任 {years} 年（开国前起）"
    return f"任 {years} 年"


class CourtMixin:
    """朝廷（内阁 + 六部 + 九卿）的组建、年度演化与国运影响。"""

    # —— 查询 ——

    def _court_lookup_begin(self):
        """建立一次递补链使用的短生命周期朝臣/席位索引。

        朝廷递补会在同一年内反复按 id 找朝臣，并检查身份账是否已占
        其它实席。索引只在 ``_court_fill_vacancies`` 的调用栈内存在，
        不写入游戏状态，因而不会跨年或跨读档变陈旧。
        """
        self._court_active_minister_lookup = {}
        self._court_active_minister_source = self.ministers
        self._court_active_minister_count = 0
        self._court_active_court_posts_source = self.court_posts
        for minister in self.ministers:
            # 保持原线性查找的语义：重复 id 时取列表中第一个对象。
            self._court_active_minister_lookup.setdefault(minister.id, minister)
            self._court_active_minister_count += 1
        self._court_active_seat_ids = {}
        self._court_active_identity_posts = {}
        for post, holder_id in (getattr(self, "court_posts", None) or {}).items():
            self._court_lookup_set_post(post, holder_id)

    def _court_lookup_rebuild(self):
        """列表被替换时，按当前朝臣列表重建递补链索引。"""
        self._court_active_minister_lookup = {}
        self._court_active_minister_source = self.ministers
        self._court_active_minister_count = 0
        self._court_active_court_posts_source = self.court_posts
        for minister in self.ministers:
            self._court_active_minister_lookup.setdefault(minister.id, minister)
            self._court_active_minister_count += 1
        self._court_active_seat_ids = {}
        self._court_active_identity_posts = {}
        for post, holder_id in (getattr(self, "court_posts", None) or {}).items():
            self._court_lookup_set_post(post, holder_id)

    def _court_lookup_ensure_current(self):
        lookup = getattr(self, "_court_active_minister_lookup", None)
        if lookup is None:
            return
        if (
            getattr(self, "_court_active_minister_source", None) is not self.ministers
            or getattr(self, "_court_active_court_posts_source", None) is not self.court_posts
            or len(self.ministers) < self._court_active_minister_count
        ):
            self._court_lookup_rebuild()
            return
        start = self._court_active_minister_count
        for minister in self.ministers[start:]:
            lookup.setdefault(minister.id, minister)
        self._court_active_minister_count = len(self.ministers)

    def _court_lookup_end(self):
        """销毁递补链临时索引，避免其成为可存档的派生状态。"""
        for name in (
            "_court_active_minister_lookup",
            "_court_active_minister_source",
            "_court_active_minister_count",
            "_court_active_court_posts_source",
            "_court_active_seat_ids",
            "_court_active_identity_posts",
        ):
            self.__dict__.pop(name, None)

    def _court_lookup_register_minister(self, minister):
        """把递补过程中追加的朝臣加入临时 ID 索引。"""
        lookup = getattr(self, "_court_active_minister_lookup", None)
        if lookup is not None:
            # 与 get_minister_by_id 的列表顺序语义一致，不覆盖首个对象。
            lookup.setdefault(minister.id, minister)
            self._court_active_minister_count = len(self.ministers)

    def _court_appoint_scholar(self, post):
        """用朝廷递补链的索引登记经科举 helper 新增的人选。"""
        if not self._appoint_scholar_to_court(post):
            return False
        self._court_lookup_ensure_current()
        self._court_lookup_set_post(post, self.court_posts.get(post))
        return True

    def _court_lookup_set_post(self, post, holder_id):
        """同步一个席位在临时身份索引中的占用情况。"""
        seat_ids = getattr(self, "_court_active_seat_ids", None)
        identity_posts = getattr(self, "_court_active_identity_posts", None)
        lookup = getattr(self, "_court_active_minister_lookup", None)
        if seat_ids is None or identity_posts is None or lookup is None:
            return
        old_ids = seat_ids.pop(post, ())
        for identity in old_ids:
            posts = identity_posts.get(identity)
            if posts is not None:
                posts.discard(post)
                if not posts:
                    identity_posts.pop(identity, None)
        holder = lookup.get(holder_id) if holder_id is not None else None
        if holder is None:
            return
        identities = set(getattr(holder, "person_ids", None) or ())
        holder_id = getattr(holder, "id", None)
        if holder_id is not None:
            identities.add(holder_id)
        seat_ids[post] = identities
        for identity in identities:
            identity_posts.setdefault(identity, set()).add(post)

    def get_minister_by_id(self, mid):
        if mid is None:
            return None
        self._court_lookup_ensure_current()
        active_lookup = getattr(self, "_court_active_minister_lookup", None)
        if active_lookup is not None:
            return active_lookup.get(mid)
        for m in self.ministers:
            if m.id == mid:
                return m
        return None

    def get_minister_by_local_official_id(self, oid):
        """据地方官 id 反查其升迁入朝后的朝臣（供跨系统履历/弹窗用）。

        支持多跳转任：若此人已再次贬谪出京，则返回到期终对应的地方官。
        """
        if oid is None:
            return None
        # 现任朝臣直接按 from_local_official_id 匹配
        for m in self.ministers:
            if getattr(m, "from_local_official_id", None) == oid:
                return m
        # 多跳：按身份账追溯。原 id 若在本朝臣的 person_ids 中，返回该朝臣
        for m in self.ministers:
            if oid in getattr(m, "person_ids", {m.id}):
                return m
        return None

    def get_any_official_by_person_ids(self, person_ids):
        """按身份账任意 id 集反查当前对象（朝臣/地方官/武官/内臣均可）。

        person_ids: 身份账内任意一个 id 的集合，或单 id。
        """
        if not person_ids:
            return None
        ids = set(person_ids)
        for m in self.ministers:
            if m.id in ids or ids & getattr(m, "person_ids", {m.id}):
                return m
        for o in getattr(self, "local_officials", []):
            if o.id in ids or ids & getattr(o, "person_ids", {o.id}):
                return o
        for w in getattr(self, "military_officials", []):
            if w.id in ids or ids & getattr(w, "person_ids", {w.id}):
                return w
        for e in getattr(self, "eunuchs", []):
            if e.id in ids or ids & getattr(e, "person_ids", {e.id}):
                return e
        # 候铨进士殿后：已释褐者的 id 在朝臣/地方官身份账中，先于登科录命中
        for s in getattr(self, "scholars", []):
            if s.id in ids or ids & getattr(s, "person_ids", {s.id}):
                return s
        return None

    def resolve_official_anywhere(self, any_id):
        """据任一 id（朝臣或地方官，含历次转任的旧 id）解析出该人当前对象。

        优先按身份账（person_ids）匹配，可跨越任意多次「朝堂↔地方」转任。
        """
        if any_id is None:
            return None
        return self.get_any_official_by_person_ids({any_id})

    def get_post_holder(self, post):
        return self.get_minister_by_id(self.court_posts.get(post))

    def get_shoufu(self):
        return self.get_post_holder(POST_SHOUFU)

    def get_post_history(self, post):
        """某职历任记录列表（可变引用）。"""
        hist = getattr(self, "post_history", None)
        if not hist:
            return []
        return hist.get(post, [])

    def get_minister_career(self, mid):
        """某朝臣各职履历，按就任年排序。每项含 post 字段。

        自地方官升入朝堂者，并入其地方任期；跨越多次转任者，
        按身份账（person_ids）合并其全部朝堂与地方任期；
        及第观政/郎署/州县的初等官职任期（junior_terms）一并并入，
        使弹窗与历任表能完整呈现「知县 → 郎中 → 侍郎 → 尚书」的完整仕途。
        """
        if mid is None:
            return []
        m = self.get_minister_by_id(mid)
        if m is None:
            # 历任账里的旧 id：罢黜→贬谪地方→再擢回朝堂等转任会换新 id，
            # 须按身份账反查现任对象，否则起复后的任期会从履历中丢失
            m = self.get_any_official_by_person_ids({mid})
        ids = set(getattr(m, "person_ids", {mid})) if m is not None else {mid}
        terms = []
        for rec in getattr(m, "junior_terms", None) or []:
            terms.append({**rec})
        hist_all = getattr(self, "post_history", None) or {}
        for post in ALL_POSTS:
            for rec in hist_all.get(post) or []:
                if rec.get("mid") in ids:
                    terms.append({**rec, "post": post})
        # 并入地方任期：按身份账在地方历任账中反查（省份已并入官职名）
        from dynasty.mixins.local_gov import post_with_seat
        local_hist = getattr(self, "local_post_history", None) or {}
        for recs in local_hist.values():
            for rec in recs:
                if rec.get("mid") in ids:
                    post_txt = post_with_seat(rec.get("post", ""), rec.get("seat", ""))
                    terms.append({
                        **rec,
                        "post": f"{rec.get('province', '')}{post_txt}",
                        "province": "",
                    })
        terms.sort(key=lambda r: (r.get("start_year", 0), ALL_POSTS.index(r["post"]) if r.get("post") in ALL_POSTS else 99))
        return terms

    def _court_avg_ability(self):
        """在职朝臣均能力（1–9）；朝廷未组建时返回中平 5.0。"""
        posts = getattr(self, "court_posts", None) or {}
        abilities = []
        for mid in posts.values():
            m = self.get_minister_by_id(mid)
            if m is not None and m.is_alive and not m.retired:
                abilities.append(m.ability)
        if not abilities:
            return 5.0
        return sum(abilities) / len(abilities)

    # —— 组建与补员 ——

    def _min_career_before_post(self, post):
        """就任该职前至少须有的仕途年数（自初仕起算）。"""
        if post == POST_SHOUFU or post == POST_CIFU or post in QUNFU_POSTS:
            return 20
        if post in SIX_MINISTRIES or post == POST_YUSHI_LEFT:
            return 15
        if post == POST_YUSHI_RIGHT or post in FUDUYUSHI_POSTS:
            return 13
        if post == POST_TONGZHENG_RIGHT:
            return 11
        if post in (POST_TONGZHENG_LEFT_COUNCILLOR,
                    POST_TONGZHENG_RIGHT_COUNCILLOR, POST_HONGLU_SHAOQING):
            return 8
        if post in (POST_DALISHAOQING, POST_TAICHANG_SHAOQING,
                    POST_GUANGLU_SHAOQING, POST_TAIPU_SHAOQING):
            return 10
        if post == POST_HANLIN:
            return 10
        # 寺监清要与东宫辅弼：詹事/少詹/庶子/祭酒略次于翰林，资历门槛稍低
        if post in (POST_ZHANSHI, POST_SHAOZHANSHI, POST_ZUOSHUZI, POST_JIJIU):
            return 11
        if post in (POST_TAICHANG, POST_GUANGLU, POST_HONGLU, POST_TAIPU):
            return 12
        # 钦天监正为技术官、都给事中为言官新锐，资历门槛最浅
        if post in (POST_QINTIAN, POST_DOUJISHIZHONG, POST_SHANGBAO):
            return 8
        return 12

    def _min_ability_for_post(self, post):
        """该职最低材具门槛（高位不宜庸才久居）。"""
        if post == POST_SHOUFU:
            return 6
        if post == POST_CIFU or post in QUNFU_POSTS:
            return 5
        if post == POST_YUSHI_LEFT or post == POST_YUSHI_RIGHT:
            return 4
        # 储相清要之地、东宫辅弼与祭酒、寺卿不宜庸流
        if post in (POST_HANLIN, POST_ZHANSHI, POST_SHAOZHANSHI, POST_ZUOSHUZI,
                    POST_JIJIU, POST_TAICHANG, POST_DALISHAOQING,
                    POST_TAICHANG_SHAOQING):
            return 4
        if post in (POST_TONGZHENG_RIGHT, POST_GUANGLU_SHAOQING,
                    POST_TAIPU_SHAOQING):
            return 3
        # 钦天监正以术业为先、都给事中以敢言为先，材具门槛略宽
        if post in (POST_QINTIAN, POST_DOUJISHIZHONG):
            return 3
        return 3

    def _roll_entry_year(self, age, post, prior_tenure=0):
        """据现年、官职与已任年数，回溯初仕年。

        尚书/阁臣皆由科第历练而来，不可「刚释褐即拜尚书」。
        初仕约 22–30 岁；至尚书至少约 15 年仕途、直接入阁至少约 20 年。
        若现职已回溯 prior_tenure 年，则初仕须更早，保证「授职时」已满资历。
        """
        min_before_post = self._min_career_before_post(post)
        tenure = max(0, int(prior_tenure))
        min_total_career = min_before_post + tenure
        earliest_entry_age = 22
        latest_entry_age = age - min_total_career
        if latest_entry_age < earliest_entry_age:
            # 年龄撑不起「初仕上限 + 授职最低资历」：初仕提前（不低于 18），
            # 保证仕途年数达标；recruit_minister 已保证 age ≥ 18 + min_total
            entry_age = max(18, latest_entry_age)
        else:
            span = latest_entry_age - earliest_entry_age
            entry_age = earliest_entry_age + (
                math.floor(random.random() * (span + 1)) if span > 0 else 0
            )
        return self.year - (age - entry_age)

    def _apply_post_ability_floor(self, m, post):
        """高位能力保底：首辅/阁臣不得过庸。"""
        floor = self._min_ability_for_post(post)
        if m.ability < floor:
            m.ability = floor + math.floor(random.random() * max(1, 9 - floor + 1))
            m.ability = min(9, max(floor, m.ability))

    # —— 地方→朝堂升迁通道 ——

    def _local_to_minister(self, o, post):
        """地方官（巡抚/知府）就地转任朝臣：继承姓名/生年/初仕/能力/天寿。"""
        m = Minister(
            self.next_official_id,
            o.name,
            o.birth_year,
            o.entry_year,
            post,
        )
        self.next_official_id += 1
        m.ability = o.ability
        m.death_age = o.death_age
        m.age = o.age
        m.death_year = o.death_year
        m.post_since_year = self.year
        m.merit = getattr(o, "merit", 0)
        m.ambition = getattr(o, "ambition", 5)
        m.integrity = getattr(o, "integrity", 5)
        m.from_local_official_id = o.id
        m.exam_origin = getattr(o, "exam_origin", "")
        m.exam_year = getattr(o, "exam_year", None)
        m.origin = getattr(o, "origin", "")
        # 终身性情与已有字号随人转移；旧数据无可用字段时保留构造默认。
        personality = getattr(o, "personality", None)
        if isinstance(personality, list):
            m.personality = list(personality)
        for field in ("zi", "nickname", "hao"):
            value = getattr(o, field, None)
            if isinstance(value, str):
                setattr(m, field, value)
        # 党籍随人转移（朋党跨朝堂/地方不因转任而脱党）
        m.party_id = getattr(o, "party_id", None)
        o.promoted_to_court_id = m.id
        # 身份账：继承原地方官历次 id（含其贬谪来源），保证跨系统任意反查
        m.person_ids = set(getattr(o, "person_ids", {o.id})) | {m.id}
        # 初等官职履历随人转移（升迁/贬谪不丢履历）
        m.junior_terms = list(getattr(o, "junior_terms", None) or [])
        return m

    def _promote_local_to_court(self, post):
        """地方→朝堂升迁通道：择优升任巡抚/知府入朝补缺。成功返回 True。

        优先取「候擢池」中治绩征诣阙下者（考绩卓异、虚位以待），
        次取在任地方官。要求：资历满足朝职、能力高出该职门槛一级。
        原地方任期以「升迁」闭合，人员移出地方簿、移入朝臣簿。
        """
        candidates = []
        for o in self.local_officials:
            if not o.is_alive or o.retired:
                continue
            if self._court_person_has_other_seat(o):
                continue
            awaiting = getattr(o, "awaiting_court", False)
            if not awaiting and self._find_local_key(o) is None:
                continue
            if self.year - o.entry_year < self._min_career_before_post(post):
                continue
            min_ab = self._min_ability_for_post(post)
            if o.ability < min_ab + 1:
                continue
            # 候擢者已在阙下，同年高者不复征（免老候无成）
            if awaiting and (self.year - o.birth_year) > 66:
                continue
            candidates.append(o)
        if not candidates:
            return False
        # 候擢者优先；同列则能力高者先，再取年长者
        candidates.sort(key=lambda o: (
            0 if getattr(o, "awaiting_court", False) else 1,
            -o.ability,
            o.birth_year,
        ))
        best = candidates[0]
        if getattr(best, "awaiting_court", False):
            # 候擢者无现席：任期已于入池时以「升迁」闭合
            best.awaiting_court = False
        else:
            key = self._find_local_key(best)
            if key is None:
                return False
            self._close_local_term(best, key, "升迁")
            self.local_posts[key] = None
        self.local_officials = [x for x in self.local_officials if x.id != best.id]
        # 转任朝堂
        from dynasty.mixins.local_gov import local_official_title
        m = self._local_to_minister(best, post)
        self._apply_post_ability_floor(m, post)
        self.ministers.append(m)
        self._court_lookup_register_minister(m)
        self.court_posts[post] = m.id
        self._court_lookup_set_post(post, m.id)
        self._open_post_term(m, post)
        self._append_court_event(
            f"以{local_official_title(best)}{best.name}治绩为天下最，"
            f"召入朝堂拜{post_display(post)}。"
        )
        return True

    def recruit_minister(self, post, min_age=42, max_age=55, prior_tenure=0):
        """招募一名新朝臣就任 post（默认按尚书资历：年长且已有仕途）。

        prior_tenure: 开国时可回溯现职已任年数（中途补缺则为 0）。
        阁职另掷殿阁名号（中极殿/建极殿/文华殿……大学士）。
        """
        age = min_age + math.floor(random.random() * (max_age - min_age + 1))
        tenure = max(0, int(prior_tenure))
        # 年龄须撑得住：初仕下限 18 + 授职前资历 + 已任年数
        min_age_needed = 18 + self._min_career_before_post(post) + tenure
        if age < min_age_needed:
            age = min_age_needed
        birth_year = self.year - age
        entry_year = self._roll_entry_year(age, post, prior_tenure=tenure)
        # 散进士回溯：中后期入朝者多为科第出身（卿贰尤甚，见 exam.py）
        entry_year, exam_origin = self.roll_recruit_jinshi_origin(entry_year, birth_year, max_p=0.90)
        m = Minister(
            self.next_official_id,
            self.generate_minister_name(),
            birth_year,
            entry_year,
            post,
        )
        m.exam_origin = exam_origin
        # 科第渊源：得科第者 entry_year 已对齐科年（同年网络之据，见 party.py）
        m.exam_year = entry_year if exam_origin else None
        # 籍贯：招募者无从考据，随机行省（释褐者随登科录带入）
        from dynasty.mixins.local_gov import REGIONS
        m.origin = random.choice(REGIONS)
        if post in ([POST_SHOUFU, POST_CIFU] + QUNFU_POSTS):
            m.dianGe = random.choice(DIANGE_NAMES)
        self._apply_post_ability_floor(m, post)
        # 现职就任年：补缺自本年；开国可回溯已任若干年（不得早于初仕+最低资历）
        post_since = self.year - tenure
        min_before = self._min_career_before_post(post)
        earliest_post = entry_year + min_before
        if post_since < earliest_post:
            post_since = earliest_post
        if post_since > self.year:
            post_since = self.year
        m.post_since_year = post_since
        # 回溯初等官职履历：初仕 → 现职之间的观政/郎署/州县/侍郎诸任
        # （阁臣多出翰苑，尚书侍郎多出郎署州县，寺监多出翰苑/国子，科道自成一途）
        if post in ([POST_SHOUFU, POST_CIFU] + QUNFU_POSTS + [POST_HANLIN, POST_ZHANSHI,
                                                               POST_SHAOZHANSHI, POST_ZUOSHUZI]):
            track = random.choice(("hanlin", "bu", "local", "hanlin"))
            mid_bases = ("侍郎", "副都御史", "布政使", "巡抚")
        elif post in SIX_MINISTRIES or post == POST_YUSHI_LEFT or post == POST_YUSHI_RIGHT:
            track = random.choice(("bu", "local", "bu", "kedao"))
            mid_bases = ("侍郎", "布政使", "巡抚", "知府")
        elif post in (POST_TAICHANG, POST_GUANGLU, POST_HONGLU, POST_JIJIU,
                      POST_DALISHAOQING, POST_TAICHANG_SHAOQING,
                      POST_GUANGLU_SHAOQING, POST_HONGLU_SHAOQING,
                      POST_TAIPU_SHAOQING):
            track = random.choice(("hanlin", "bu", "hanlin"))
            mid_bases = ("侍读学士", "郎中", "按察司副使", "知府")
        elif post in (POST_TONGZHENG_RIGHT, POST_TONGZHENG_LEFT_COUNCILLOR,
                      POST_TONGZHENG_RIGHT_COUNCILLOR):
            track = random.choice(("kedao", "bu", "kedao"))
            mid_bases = ("给事中", "监察御史", "郎中", "知府")
        elif post in (POST_QINTIAN, POST_SHANGBAO, POST_DOUJISHIZHONG):
            track = random.choice(("kedao", "bu", "hanlin"))
            mid_bases = ("给事中", "监察御史", "主事", "评事")
        else:
            track = random.choice(("bu", "local", "kedao"))
            mid_bases = ("郎中", "知府", "按察司副使")
        self.backfill_junior_career(
            m, entry_year, post_since, track=track, mid_bases=mid_bases,
        )
        m.age = age
        # 终年须晚于「现职起算之年」时的年龄，避免开局回溯后立刻卒于任
        age_at_post = post_since - birth_year
        min_death = max(age, age_at_post) + 2
        if m.death_age < min_death:
            m.death_age = min_death + math.floor(random.random() * 8)
        self.next_official_id += 1
        self.ministers.append(m)
        self._court_lookup_register_minister(m)
        self.court_posts[post] = m.id
        self._court_lookup_set_post(post, m.id)
        self._open_post_term(m, post, start_year=post_since)
        return m

    def init_court(self):
        """开国组建朝廷：目录所列各职各授一人；尚书已有资历，首辅偏年长。"""
        self.court_last_emperor_id = self.emperor_id
        if not getattr(self, "post_history", None):
            self.post_history = empty_post_history()
            self.shoufu_history = self.post_history[POST_SHOUFU]
        for post in ALL_POSTS:
            # 开国班底：现职已任 1–8 年，非「本年方授」
            prior = 1 + math.floor(random.random() * 8)
            if post == POST_SHOUFU:
                self.recruit_minister(post, min_age=50, max_age=62, prior_tenure=prior)
            elif post == POST_CIFU or post in QUNFU_POSTS:
                self.recruit_minister(post, min_age=48, max_age=58, prior_tenure=prior)
            elif post in SIX_MINISTRIES or post == POST_YUSHI_LEFT:
                self.recruit_minister(post, min_age=42, max_age=55, prior_tenure=prior)
            elif post in QINGYI_POOL:
                self.recruit_minister(post, min_age=38, max_age=52, prior_tenure=prior)
            else:
                self.recruit_minister(post, min_age=40, max_age=52, prior_tenure=prior)
        shoufu = self.get_shoufu()
        self._grant_nickname_if_worthy(shoufu, is_shoufu=True)
        self._append_court_event(
            fl.shoufu_appoint_text(shoufu.name),
        )

    # —— 年度演化 ——

    def gamemin_court(self):
        """每年：新君察相 → 老/病/政争去职 → 林下终老 → 递补 → 政绩 →
        权臣察验 → 三公三孤加衔。"""
        if not self.court_posts:
            return
        self._court_new_emperor_check()
        self._court_aging_and_exit()
        self._court_offstage_deaths()
        self._court_fill_vacancies()
        self._court_merit()
        self._court_quanchen_check()
        self._court_honorifics_check()

    def _court_merit(self):
        """政绩累计：贤能任职日久绩效自积，庸臣旷职贻误。"""
        for m in self.ministers:
            if not m.is_alive or m.retired:
                continue
            if m.ability >= 6:
                m.merit += 1
            elif m.ability <= 3:
                m.merit -= 1
            # 当年国运大涨大跌，辅政诸臣与有荣辱
            if self.data_dynasty_hp_change >= 4:
                m.merit += 1
            elif self.data_dynasty_hp_change <= -5:
                m.merit -= 1

    def _remove_from_post(self, m, post, exit_reason, event_text=None):
        """统一卸任：闭合任期、清空席位、按去向处理生死/致仕，可选纪事。"""
        self.court_posts[post] = None
        self._court_lookup_set_post(post, None)
        self._close_post_term(m, post, exit_reason)
        # 丁忧三年、病免/终养五年服阕病愈后可起复；罪废者终身不复
        m.recall_ready_year = {
            "丁忧": self.year + 3,
            "病免": self.year + 5,
            "终养": self.year + 5,
        }.get(exit_reason, 0)
        # 罪废/罪死均先记获罪，确保死亡分支的赠官判定也能排除罪臣。
        if exit_reason in ("罢", "削职", "谪贬", "伏诛", "赐死"):
            m.disgraced = True
        if exit_reason in EXIT_DEATH_LIKE:
            m.is_alive = False
            m.death_year = self.year
            m.retired = True
            self._grant_posthumous_office(m)
            if exit_reason not in EXIT_NO_SHIHAO:
                self._grant_minister_shihao(m)
        else:
            m.retired = True
            # 致仕/病免/终养：归田林下，或自取别号（放情山水之风）
            if exit_reason in ("致仕", "病免", "终养") and not getattr(m, "hao", "") \
                    and random.random() < 0.4:
                m.hao = fl.roll_hao()
            # 罢黜/外放/谪贬/削职：进入地方官待补池（贬谪通道）
            if exit_reason in ("罢", "削职", "外放", "谪贬"):
                m.available_local = True
        if event_text:
            self._append_court_event(event_text)

    def _pick_age_exit_reason(self, m, post):
        """高年去位：致仕为主，间以病免、终养（史实常见）。"""
        r = random.random()
        if m.age < 70 and r < 0.35:
            return "病免"
        if r < 0.12:
            return "终养"
        if r < 0.22:
            return "病免"
        return "致仕"

    def _pick_midcareer_exit(self, m, post):
        """中途去职（非高年强制）：按材具/权臣/职位略加权，仿史实分布。

        返回 (exit_reason, event_text|None)；不触发则 (None, None)。
        全院每年约 8–15% 有人因政争、丁忧、外放等去位，避免几乎全是致仕/升迁。
        """
        tenure = max(0, self.year - m.post_since_year)
        # 新任未满二年少动（站稳脚跟）
        if tenure < 2:
            return None, None
        # 基率：尚书略高、首辅略低（首辅去位更敏感，另有新君察相）
        if post == POST_SHOUFU:
            base = 0.04
        elif post == POST_CIFU or post in QUNFU_POSTS:
            base = 0.055
        else:
            base = 0.07
        # 材庸易劾；权臣易见忌；帝暗弱时政争略多
        if m.ability <= 3:
            base += 0.03
        elif m.ability >= 8:
            base -= 0.015
        if m.quanchen:
            base += 0.05
        if getattr(self, "emperor_ab", 5) <= 3:
            base += 0.02
        if random.random() >= base:
            return None, None

        # 加权抽取去向（升迁不在此列，由递补链产生）
        # 权臣：更多罢/削/死；能臣：更多外放/丁忧/病免
        weights = {
            "丁忧": 18,
            "病免": 16,
            "劾罢": 14,
            "外放": 12,
            "罢": 10,
            "削职": 8,
            "谪贬": 7,
            "终养": 6,
            "致仕": 5,   # 中年亦有急流勇退
            "赐死": 2,
            "伏诛": 1,
        }
        if m.quanchen:
            weights["罢"] += 12
            weights["削职"] += 8
            weights["赐死"] += 6
            weights["伏诛"] += 4
            weights["外放"] += 4
        if m.ability <= 3:
            weights["劾罢"] += 10
            weights["削职"] += 6
            weights["谪贬"] += 4
        if m.ability >= 7:
            weights["外放"] += 6
            weights["丁忧"] += 4
            weights["伏诛"] = max(0, weights["伏诛"] - 1)
            weights["赐死"] = max(0, weights["赐死"] - 1)
        if m.age < 50:
            weights["致仕"] = 0
            weights["终养"] = max(2, weights["终养"] // 2)
        if post == POST_SHOUFU:
            weights["外放"] = max(0, weights["外放"] // 2)  # 首辅少外放
            weights["罢"] += 4

        reason = self._weighted_choice(weights)
        title = post_display(post)
        events = {
            "丁忧": f"{title}{m.name}以亲丧丁忧，解职归里。",
            "病免": f"{title}{m.name}以疾疏请，准其回籍调理。",
            "劾罢": f"言官交章劾{title}{m.name}，诏罢其职。",
            "外放": f"{title}{m.name}出为边方巡抚，不复预中枢。",
            "罢": f"诏罢{title}{m.name}，放归田里。",
            "削职": f"{title}{m.name}坐事削职闲住。",
            "谪贬": f"{title}{m.name}谪贬外郡，以示薄惩。",
            "终养": f"{title}{m.name}疏乞终养，得请归侍。",
            "致仕": f"{title}{m.name}急流勇退，准予致仕。",
            "赐死": f"{title}{m.name}获罪，诏赐自尽。",
            "伏诛": f"{title}{m.name}以大逆伏诛，中外震悚。",
        }
        # 非首辅级且非死罪：多数不入总纪事（避免刷屏），仅首辅/死罪/名臣记一笔
        text = events.get(reason)
        notable = (
            post == POST_SHOUFU
            or reason in EXIT_DEATH_LIKE
            or (m.ability >= 8 and reason in ("劾罢", "削职", "谪贬", "外放"))
        )
        return reason, (text if notable else None)

    def _weighted_choice(self, weights):
        """weights: {key: non-negative weight} → 按权随机一键。"""
        items = [(k, w) for k, w in weights.items() if w > 0]
        if not items:
            return "罢"
        total = sum(w for _, w in items)
        r = random.random() * total
        acc = 0.0
        for k, w in items:
            acc += w
            if r <= acc:
                return k
        return items[-1][0]

    def _court_new_emperor_check(self):
        """新君临朝，或罢前朝首辅（权臣尤易见忌）；去向不必尽是「罢」。"""
        if self.court_last_emperor_id is None:
            self.court_last_emperor_id = self.emperor_id
            return
        if self.emperor_id == self.court_last_emperor_id:
            return
        self.court_last_emperor_id = self.emperor_id
        shoufu = self.get_shoufu()
        if shoufu is None:
            return
        chance = 0.5 if shoufu.quanchen else 0.18
        if random.random() >= chance:
            return
        # 新君处置前朝首辅：罢 / 削职 / 外放 / 闲住 / 偶赐死
        if shoufu.quanchen:
            reason = self._weighted_choice({
                "罢": 30, "削职": 25, "外放": 15, "谪贬": 10, "赐死": 12, "伏诛": 8,
            })
        else:
            reason = self._weighted_choice({
                "罢": 40, "外放": 25, "削职": 15, "病免": 12, "致仕": 8,
            })
        texts = {
            "罢": f"新君临朝，罢首辅{shoufu.name}政，放归田里。",
            "削职": f"新君既立，削首辅{shoufu.name}职，令其闲住。",
            "外放": f"新君调首辅{shoufu.name}出镇边方，不复入阁。",
            "谪贬": f"新君谪贬前朝首辅{shoufu.name}，以肃朝纲。",
            "赐死": f"新君忌前朝首辅{shoufu.name}威权，诏赐自尽。",
            "伏诛": f"新君以大逆罪诛前朝首辅{shoufu.name}。",
            "病免": f"新君优礼前朝首辅{shoufu.name}，准其以疾致仕。",
            "致仕": f"新君允首辅{shoufu.name}乞骸骨，赐驰驿归里。",
        }
        self._remove_from_post(shoufu, POST_SHOUFU, reason, texts.get(reason))

    def _court_aging_and_exit(self):
        for post in ALL_POSTS:
            m = self.get_post_holder(post)
            if m is None:
                continue
            m.age = self.year - m.birth_year
            if m.age >= m.death_age:
                # 任上病故为主，偶有暴卒
                reason = "暴卒" if random.random() < 0.08 else "卒"
                self._remove_from_post(m, post, reason)
                if post == POST_SHOUFU:
                    zeng = f"，赠{m.zengguan}" if getattr(m, "zengguan", "") else ""
                    shi = f"，追谥{m.shihao}" if m.shihao else ""
                    if reason == "暴卒":
                        self._append_court_event(
            fl.shoufu_sudden_text(m.name, zeng, shi),
        )
                    else:
                        self._append_court_event(
            fl.shoufu_die_text(m.name, zeng, shi),
        )
                continue
            # 高年致仕 / 病免 / 终养
            if m.age >= RETIRE_AGE:
                chance = 0.10 + 0.05 * (m.age - RETIRE_AGE)
                force_age = RETIRE_FORCE_AGE
                if post == POST_SHOUFU:
                    chance *= 0.5
                    force_age = RETIRE_FORCE_AGE_SHOUFU
                if m.age >= force_age or random.random() < chance:
                    reason = self._pick_age_exit_reason(m, post)
                    event = None
                    if post == POST_SHOUFU:
                        event = {
                            "致仕": f"首辅{m.name}乞骸骨，累疏获准，赐驰驿归里。",
                            "病免": f"首辅{m.name}以疾恳辞，准予回籍调理。",
                            "终养": f"首辅{m.name}疏乞终养，帝勉从之。",
                        }.get(reason, f"首辅{m.name}去位归里。")
                    self._remove_from_post(m, post, reason, event)
                    continue
            # 中途：丁忧、劾罢、外放、政争等
            reason, event = self._pick_midcareer_exit(m, post)
            if reason:
                if reason == "丁忧" and self._try_duoqing(m, post):
                    continue
                self._remove_from_post(m, post, reason, event)

    def _court_offstage_deaths(self):
        """去职仍在世者林下终老：继续计龄，至天年而卒（曾任首辅者记一笔）。

        罪废之臣身后多不获谥（间有平反追谥者）；清慎之臣则如制备谥。
        """
        for m in self.ministers:
            if not m.is_alive or not m.retired:
                continue
            m.age = self.year - m.birth_year
            if m.age >= m.death_age:
                m.is_alive = False
                m.death_year = self.year
                if getattr(m, "disgraced", False):
                    if random.random() >= 0.35:
                        continue
                    # 获罪而卒，间有身后昭雪追谥者
                    self._grant_minister_shihao(m)
                    if m.shihao and any(
                        rec.get("mid") == m.id for rec in self.shoufu_history
                    ):
                        self._append_court_event(
                            f"前首辅{m.name}卒于里第，帝念旧劳，昭雪追谥{m.shihao}。"
                        )
                    continue
                self._grant_posthumous_office(m)
                self._grant_minister_shihao(m)
                if m.shihao and any(
                    rec.get("mid") == m.id for rec in self.shoufu_history
                ):
                    zeng = f"，赠{m.zengguan}" if getattr(m, "zengguan", "") else ""
                    self._append_court_event(
            fl.shoufu_home_text(m.name, zeng, m.shihao),
        )

    def _grant_minister_shihao(self, m):
        """身后追谥：寻常卒后多得谥；材具高者更易得美谥之极（文正等）。

        清望（integrity）与才具并衡：名节有亏者（清望≤3）虽才高不入
        极品之池——文正不与贪墨之人；清望≥7而才著者，极品之门方开。
        """
        if m.shihao:
            return
        integrity = getattr(m, "integrity", 5)
        if m.ability >= 8 and integrity >= 7 and random.random() < 0.4:
            pool = MINISTER_SHIHAO_TOP
        elif m.ability >= 6 and integrity > 3:
            pool = MINISTER_SHIHAO_COMMON
        elif integrity <= 3:
            # 名节有亏：常谥之末流（文勤/文敏之类），极品常谥皆不与
            pool = MINISTER_SHIHAO_MODEST
        else:
            pool = MINISTER_SHIHAO_COMMON if m.ability >= 5 else MINISTER_SHIHAO_MODEST
        used = self.used_minister_shihao
        candidates = [s for s in pool if s not in used]
        if not candidates:
            # 去重只在本人的合资格范围内回退，不因池尽放宽才具/清望。
            regular_pool = MINISTER_SHIHAO_MODEST
            if m.ability >= 5 and integrity > 3:
                regular_pool = MINISTER_SHIHAO_COMMON + regular_pool
            allowed_pool = regular_pool
            if m.ability >= 8 and integrity >= 7:
                allowed_pool = MINISTER_SHIHAO_TOP + regular_pool
            candidates = list(dict.fromkeys(s for s in allowed_pool if s not in used))
            if not candidates:
                # 合资格谥号皆用：先复用常/次谥，极品仍尽量不重。
                candidates = list(dict.fromkeys(regular_pool or allowed_pool))
            if not candidates:
                return
        m.shihao = random.choice(candidates)
        used.add(m.shihao)

    def _grant_nickname_if_worthy(self, m, is_shoufu=False):
        """拜相/权成时掷绰号（一朝一定，已有者不改；不堪称者不授）。"""
        if m is None or getattr(m, "nickname", "") or not m.is_alive:
            return
        m.nickname = fl.roll_nickname(
            m.ability,
            getattr(m, "integrity", 5),
            m.merit,
            quanchen=m.quanchen,
            is_shoufu=is_shoufu,
        )

    def _court_quanchen_check(self):
        """权臣秉政：主上暗弱而首辅雄才怀志、久居揆席，则威权震主（每任首辅至多记一次）。

        才高（能力≥8）而志又在焉（野心≥7）方成权臣——才足以震主、
        志不在谦退者，始有「中外奏章皆决于私第」之局；才高而恬退者
        不过能臣，帝虽暗弱犹可信用。
        """
        shoufu = self.get_shoufu()
        if shoufu is None or shoufu.quanchen:
            return
        tenure = self.year - shoufu.post_since_year
        if (
            self.emperor_ab <= QUANCHEN_EMPEROR_AB_MAX
            and shoufu.ability >= QUANCHEN_SHOUFU_AB_MIN
            and getattr(shoufu, "ambition", 5) >= QUANCHEN_SHOUFU_AMBITION_MIN
            and tenure >= QUANCHEN_MIN_TENURE
            and random.random() < 0.25
        ):
            shoufu.quanchen = True
            self._grant_nickname_if_worthy(shoufu, is_shoufu=True)
            self._append_court_event(
            fl.quanchen_text(shoufu.name),
        )
            # 权柄下移：政务犹能运转（首辅之才补国运），然纲纪隳颓（略损）；
            # 国祚生死只在 gamemin_dynasty() 结算，此处不直接压到 0 以下
            self.dynasty_hp = max(1.0, self.dynasty_hp - 1.5)

    def _try_duoqing(self, m, post):
        """夺情：重臣丁忧而朝局倚之，诏夺情留任（言官交章论劭，吏治微伤）。

        返回 True 表示已夺情留任（不去职）。史称「墨绖视事」——
        张居正故事：夺情既行，翰林科道交章论劾，杖谪相寻。
        """
        if m.ability < DUOQING_AB_MIN:
            return False
        if post not in ([POST_SHOUFU, POST_CIFU] + QUNFU_POSTS + SIX_MINISTRIES):
            return False
        # 主上倚之愈切（暗弱/冲年），夺情愈顺；明君亦惜才而不轻夺人伦
        chance = 0.35 if self.emperor_ab <= 6 else 0.18
        if random.random() >= chance:
            return False
        self.bump_dim("吏治", -1.0)
        self.record_person_event(
            f"{post_display(post)}{m.name}丁忧，朝局倚之，诏夺情墨绖视事；"
            f"言官交章论劾，杖谪有差，中外侧目。",
            subject=m.name,
            subject_role=post_display(post),
            notable=True,
        )
        return True

    # —— 三公三孤：加衔与赠官 ——

    def _court_honorifics_check(self):
        """三公三孤加衔：柄国重臣年劳俱茂者加太师至少保（例兼宫衔，如
        「少师兼太子太师」；虚衔，中叶后浸滥）。首辅任久材高例得公孤；
        六部长贰之尤著者间加三孤。权臣/勋劳极盛者另加特进殊恩
        （散阶越至特进光禄大夫，见 career.py 全衔）。"""
        shoufu = self.get_shoufu()
        if shoufu is not None and not shoufu.jiaxian:
            tenure = self.year - shoufu.post_since_year
            if shoufu.ability >= 8 and tenure >= 8:
                pool = SANGONG_TITLES if (tenure >= 14 or shoufu.quanchen) else SANGU_TITLES
                shoufu.jiaxian = combined_jiaxian(random.choice(pool))
                self._append_court_event(
            fl.shoufu_jiaxian_text(shoufu.name, shoufu.jiaxian),
        )
        # 特进殊恩：任久勋著之首辅（权臣尤易蒙宠），散阶越至正一品
        if (
            shoufu is not None and not getattr(shoufu, "tejin", False)
            and shoufu.ability >= 8
            and (self.year - shoufu.post_since_year) >= 10
            and (shoufu.quanchen or shoufu.merit >= 6)
            and random.random() < 0.4
        ):
            shoufu.tejin = True
            self._append_court_event(
            fl.shoufu_tejin_text(shoufu.name),
        )
        # 六部长贰之尤著者间加三孤（低频，防衔满天下）
        if random.random() < 0.15:
            candidates = [
                m for m in self.ministers
                if m.is_alive and not m.retired and not m.jiaxian
                and m.post in (SIX_MINISTRIES + [POST_YUSHI_LEFT, POST_YUSHI_RIGHT])
                and m.ability >= 8 and m.merit >= 4
                and (self.year - m.post_since_year) >= 6
            ]
            if candidates:
                m = random.choice(candidates)
                m.jiaxian = combined_jiaxian(random.choice(SANGU_TITLES))
                self._append_court_event(
                    f"{post_display(m.post)}{m.name}夙夜在公，劳绩茂著，"
                    f"加{m.jiaxian}衔。"
                )

    def _grant_posthumous_office(self, m):
        """卒后赠官：三公三孤视材具勋劳（罪废者不赠；曾任首辅者赠公）。"""
        if getattr(m, "zengguan", "") or getattr(m, "disgraced", False):
            return
        was_shoufu = any(
            rec.get("mid") == m.id for rec in self.shoufu_history
        )
        if was_shoufu and m.ability >= 8:
            m.zengguan = random.choice(["太师", "太傅"])
        elif was_shoufu:
            m.zengguan = random.choice(SANGU_TITLES)
        elif m.ability >= 8 and m.merit >= 4:
            m.zengguan = random.choice(["少师", "少傅"])
        elif m.ability >= 7:
            m.zengguan = random.choice(["少傅", "少保"])

    def _court_fill_vacancies(self):
        self._court_lookup_begin()
        try:
            return self._court_fill_vacancies_impl()
        finally:
            self._court_lookup_end()

    def _court_fill_vacancies_impl(self):
        """递补链：次辅升首辅 → 群辅升次辅 → 尚书入阁 → 卿贰升尚书 →
        卿贰升九卿 → 择优递补。

        多职同年出缺时需级联多轮（如首辅、次辅同年卒），故循环至无缺可补。
        同年连升时中间职的 0 年记录由 `_close_post_term` 折叠删除。
        """
        for _ in range(len(ALL_POSTS)):
            moved = False

            if self.court_posts.get(POST_SHOUFU) is None:
                cifu = self.get_post_holder(POST_CIFU)
                if cifu is not None:
                    self._move_minister(cifu, POST_CIFU, POST_SHOUFU)
                    self._grant_nickname_if_worthy(cifu, is_shoufu=True)
                    self._append_court_event(f"拜{cifu.name}为内阁首辅，朝野属望。")
                    moved = True

            if self.court_posts.get(POST_CIFU) is None:
                best = self._best_holder_of(QUNFU_POSTS, for_post=POST_CIFU)
                if best is not None:
                    self._move_minister(best[0], best[1], POST_CIFU)
                    moved = True

            for post in QUNFU_POSTS:
                if self.court_posts.get(post) is None:
                    best = self._best_holder_of(SIX_MINISTRIES, for_post=post)
                    if best is not None:
                        self._move_minister(best[0], best[1], post)
                        moved = True
                        if best[0].ability >= 8:
                            self._append_court_event(
                                f"{best[0].name}以才望入阁预机务，时论许为名臣。"
                            )
                    elif self._promote_local_to_court(post):
                        moved = True

            for post in SIX_MINISTRIES:
                if self.court_posts.get(post) is None:
                    # 起复与外擢并重：约半数先起复丁忧服阕/病愈之前官，
                    # 余以地方→朝堂择优升任；两途皆不得，方自九卿卿贰擢任
                    if random.random() < 0.5 and self._court_recall_mourner(post):
                        moved = True
                        continue
                    if self._promote_local_to_court(post):
                        moved = True
                        continue
                    if self._court_recall_mourner(post):
                        moved = True
                        continue
                    # 九卿卿贰升尚书：台谏寺监之长、六部贰卿擢长本部
                    best = self._best_holder_of(
                        JIUQING_EXTRA_POSTS + QINGYI_POOL, for_post=post,
                    )
                    if best is not None:
                        self._move_minister(best[0], best[1], post)
                        moved = True
                        if best[0].ability >= 8:
                            self._append_court_event(
                                f"擢{post_display(best[1])}{best[0].name}为"
                                f"{post}，朝野重之。"
                            )
                        continue
                    # 新拜尚书：已有多年仕途的中年郎署之选
                    self.recruit_minister(post, min_age=42, max_age=55)
                    moved = True

            for post in JIUQING_EXTRA_POSTS:
                if self.court_posts.get(post) is None:
                    # 九卿之缺：地方→朝堂擢用为先，次自卿贰擢，末新拜
                    if self._promote_local_to_court(post):
                        moved = True
                        continue
                    best = self._best_holder_of(QINGYI_POOL, for_post=post)
                    if best is not None:
                        self._move_minister(best[0], best[1], post)
                        moved = True
                        continue
                    self.recruit_minister(post, min_age=40, max_age=52)
                    moved = True

            for post in QINGYI_POOL:
                if self.court_posts.get(post) is None:
                    # 翰林/詹事为清华清要之职：先自科第擢（状元探花、
                    # 馆选庶吉士之流），次地方擢用，末新拜（部寺迁转）
                    if (
                        post in (POST_HANLIN, POST_ZHANSHI)
                        and self._court_appoint_scholar(post)
                    ):
                        moved = True
                        continue
                    if self._promote_local_to_court(post):
                        moved = True
                        continue
                    if self._court_appoint_scholar(post):
                        moved = True
                        continue
                    self.recruit_minister(post, min_age=38, max_age=52)
                    moved = True

            if not moved:
                break

        # 极端情形（内阁连年凋零）：仍空的阁职直接招资深者，保证内阁常满
        for post in [POST_SHOUFU, POST_CIFU] + QUNFU_POSTS:
            if self.court_posts.get(post) is None:
                m = self.recruit_minister(post, min_age=48, max_age=60)
                if post == POST_SHOUFU:
                    self._grant_nickname_if_worthy(m, is_shoufu=True)
                    self._append_court_event(f"擢{m.name}入阁为首辅，以补台阁之虚。")
        # 兜底：遍历全部朝职，仍空者直接简用（防同年多缺、阈值过严等极端）
        for post in ALL_POSTS:
            if self.court_posts.get(post) is None:
                if post == POST_SHOUFU:
                    self.recruit_minister(post, min_age=50, max_age=62)
                elif post == POST_CIFU or post in QUNFU_POSTS:
                    self.recruit_minister(post, min_age=48, max_age=58)
                elif post in SIX_MINISTRIES or post == POST_YUSHI_LEFT:
                    self.recruit_minister(post, min_age=42, max_age=55)
                elif post in QINGYI_POOL:
                    self.recruit_minister(post, min_age=38, max_age=52)
                else:
                    self.recruit_minister(post, min_age=40, max_age=52)

    def _best_holder_of(self, posts, for_post=None):
        """诸职在任者中能力最高者；同能力先取政绩著者，再取本任更久者。

        for_post: 擢任目标职——仕途资历不足者不与选（如入阁须仕途满 20 年）。
        """
        best = None
        for post in posts:
            m = self.get_post_holder(post)
            if m is None:
                continue
            # 身份账可能把同一人重复挂在旧档的多个实席；不从另一现职再擢。
            if self._court_person_has_other_seat(m, excluding_post=post):
                continue
            if (
                for_post is not None
                and (self.year - m.entry_year) < self._min_career_before_post(for_post)
            ):
                continue
            tenure = self.year - m.post_since_year
            if best is None:
                best = (m, post, tenure)
                continue
            if m.ability > best[0].ability or (
                m.ability == best[0].ability
                and (m.merit, tenure) > (best[0].merit, best[2])
            ):
                best = (m, post, tenure)
        if best is None:
            return None
        return (best[0], best[1])

    def _court_recall_mourner(self, post):
        """起复：丁忧服阕/病愈/终养事竟的前朝旧臣，诏起原官（尚书缺专用）。

        史称「起复」，仿夺情故事但不夺情——须服阕方可。返回 True 表示已补。
        """
        candidates = [
            m for m in self.ministers
            if m.is_alive and m.retired
            and not self._court_person_has_other_seat(m)
            and getattr(m, "recall_ready_year", 0)
            and self.year >= m.recall_ready_year
            and not getattr(m, "disgraced", False)
            and not getattr(m, "available_local", False)
            and m.age < 68
            and m.ability >= 4
            and (self.year - m.entry_year) >= self._min_career_before_post(post)
        ]
        if not candidates:
            return False
        candidates.sort(key=lambda m: (-m.ability, -m.merit, m.birth_year))
        m = candidates[0]
        prev_post_display = post_display(m.post)
        m.retired = False
        m.recall_ready_year = 0
        m.post = post
        m.post_since_year = self.year
        self.court_posts[post] = m.id
        self._court_lookup_set_post(post, m.id)
        self._open_post_term(m, post)
        self._append_court_event(
            f"起复前{prev_post_display}{m.name}，仍掌本部事。"
        )
        return True

    def _move_minister(self, m, from_post, to_post):
        if (self.court_posts.get(from_post) != m.id
                or self.court_posts.get(to_post) is not None
                or self._court_person_has_other_seat(m, excluding_post=from_post)):
            return False
        self._close_post_term(m, from_post, "升迁")
        self.court_posts[from_post] = None
        self._court_lookup_set_post(from_post, None)
        self.court_posts[to_post] = m.id
        self._court_lookup_set_post(to_post, m.id)
        m.post = to_post
        m.post_since_year = self.year
        # 入阁者例加殿阁学士衔（已有着不改）；本官记其入阁前所任尚书
        if to_post in ([POST_SHOUFU, POST_CIFU] + QUNFU_POSTS):
            if not m.dianGe:
                m.dianGe = random.choice(DIANGE_NAMES)
            if from_post in SIX_MINISTRIES and not getattr(m, "benguan", ""):
                m.benguan = from_post
        # 升入更高职时抬升能力门槛（不降）
        self._apply_post_ability_floor(m, to_post)
        self._open_post_term(m, to_post)
        return True

    def _court_person_has_other_seat(self, person, excluding_post=None):
        """同一身份只能占一个朝堂实席；兼查跨对象转任留下的 person_ids。"""
        person_ids = set(getattr(person, "person_ids", None) or ())
        person_id = getattr(person, "id", None)
        if person_id is not None:
            person_ids.add(person_id)
        self._court_lookup_ensure_current()
        active_identity_posts = getattr(self, "_court_active_identity_posts", None)
        if active_identity_posts is not None:
            return any(
                any(post != excluding_post for post in active_identity_posts.get(identity, ()))
                for identity in person_ids
            )
        for post, holder_id in (getattr(self, "court_posts", None) or {}).items():
            if post == excluding_post or holder_id is None:
                continue
            holder = self.get_minister_by_id(holder_id)
            if holder is None:
                continue
            holder_ids = set(getattr(holder, "person_ids", None) or ())
            holder_id = getattr(holder, "id", None)
            if holder_id is not None:
                holder_ids.add(holder_id)
            if person_ids & holder_ids:
                return True
        return False

    def _new_post_record(self, m):
        return {
            "mid": m.id,
            "name": m.name,
            "ability": m.ability,
            "start_year": self.year,
            "end_year": None,
            "exit": "",
        }

    def _open_post_term(self, m, post, start_year=None):
        """就任某职：写入该职历任账（首辅账与 shoufu_history 为同一列表）。"""
        hist = self.post_history.setdefault(post, [])
        rec = self._new_post_record(m)
        if start_year is not None:
            rec["start_year"] = start_year
        # 升迁后能力可能被抬升，记录抬升后的材具
        rec["ability"] = m.ability
        hist.append(rec)

    def _close_post_term(self, m, post, exit_reason):
        """卸任某职：按 mid 闭合该职最近一任。

        同年级联升迁产生的 0 年中间职（start==end==本年 且 exit=升迁）直接删除，
        避免历任表出现「未任即迁」的噪声记录。
        """
        hist = self.post_history.get(post) or []
        for i in range(len(hist) - 1, -1, -1):
            rec = hist[i]
            if rec.get("mid") == m.id and rec["end_year"] is None:
                if (
                    exit_reason == "升迁"
                    and rec["start_year"] == self.year
                ):
                    hist.pop(i)
                else:
                    rec["end_year"] = self.year
                    rec["exit"] = exit_reason
                break

    def _append_court_event(self, text):
        """朝廷纪事：结构与 event_happen() 一致，自动流入纪事表。"""
        time_str = self.era_time_now()
        self.event_happened.append({
            "time": time_str,
            "emperor": self.emperor_zunhao or self.emperor or "",
            "emperor_id": self.emperor_id,
            "event": text,
        })
