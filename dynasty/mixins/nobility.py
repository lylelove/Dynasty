# -*- coding: utf-8 -*-
"""功臣封爵：明制武臣世爵（国公/侯/伯）的授晋、追封、削夺与承袭。

明制风味：爵以酬功，非军功不封——文臣非旷世之勋不获（王守仁以平藩功
封新建伯而已），武臣则积功递进。开国之初大封功臣，公侯伯皆赐铁券、
世袭罔替；其后边功新封例为流爵，止其身而已。勋臣岁禄有定制，世爵
承袭则与宗禄并为度支之累。封爵账（military_jue_history）与爵号去重
（used_military_jue_hao）见 state.py；军功（merit）之积累见
mixins/military.py；宗禄之例见 mixins/finance.py。
"""
import math
import random

from dynasty.models import MilitaryOfficial
from dynasty import flavor as fl
from dynasty.mixins.military import (
    POST_DUDUTONGZHI, POST_SHOUBEI, POST_TIDU_JINGYING,
    POST_ZONGBING, POST_ZUODUDU, WU_SHIHAO_COMMON, WU_SHIHAO_MODEST,
    WU_SHIHAO_TOP, military_post_display,
)

# 爵等（1=国公 2=侯 3=伯；0=无爵。数字小者爵崇，与宗室 title_rank 同向）
JUE_GONG, JUE_HOU, JUE_BO = 1, 2, 3
JUE_RANK_NAMES = {1: "国公", 2: "侯", 3: "伯"}

# 封号池：国公用古国名（魏国公、鄂国公故事），侯伯用军功美名/地名
# （武安侯、西平侯、新建伯、宁远伯故事）
JUE_HAO_GONG = [
    "魏", "鄂", "曹", "郑", "韩", "宋", "燕", "越", "梁", "楚",
    "秦", "晋", "齐", "赵", "吴", "陈", "卫", "蜀", "凉", "耿",
]
JUE_HAO_HOU = [
    "武安", "武靖", "武宁", "西平", "平江", "永宁", "恭顺", "安乡",
    "伏波", "顺义", "彰武", "定西", "平羌", "镇远", "兴宁", "怀柔",
    "奉天", "灵璧", "安陆", "武进",
]
JUE_HAO_BO = [
    "新建", "宁远", "靖远", "威宁", "武定", "平湖", "安远", "武强",
    "靖安", "定远", "宣城", "武平", "宁晋", "长宁", "镇朔", "靖虏",
    "定襄", "武成", "平蛮", "奉翊",
]
JUE_HAO_POOLS = {
    JUE_GONG: JUE_HAO_GONG,
    JUE_HOU: JUE_HAO_HOU,
    JUE_BO: JUE_HAO_BO,
}

# 授爵门槛（军功之积，见 military._military_merit：良将年均 +1，大捷 +2）
JUE_MIN_MERIT = {JUE_BO: 8, JUE_HOU: 15, JUE_GONG: 22}
# 岁考候选之武略下限（庸帅虽久不论爵）
JUE_MIN_ABILITY = 7
# 基本行伍年数（新进骤封则爵轻）
JUE_MIN_SERVICE = 8
# 晋爵须在旧爵上再立新功：爵龄不足者不晋
JUE_MIN_RANK_AGE = 4
# 岁考授爵/晋爵之率（合格候选者中每年抽授，保爵赏不滥）
JUE_GRANT_CHANCE = 0.20
# 大捷即封：边镇出塞大捷，主将无爵而军功卓著者，可即以边功封伯
JUE_WAR_MERIT = 6
JUE_WAR_CHANCE = 0.30
# 在世勋臣之限（明初六公、侯伯数十员，其后浸少；限数以保公爵之贵）
JUE_CAP = {JUE_GONG: 3, JUE_HOU: 6, JUE_BO: 10}
# 开国大封之数（如明初六公故事，开局即有勋臣当国）
JUE_FOUNDER_COUNTS = {JUE_GONG: 3, JUE_HOU: 5, JUE_BO: 4}
# 罪废削爵不得超过授爵人数的五分之一。开局必有十二名功臣受封；旧档
# 或小型模拟局也以此为最低分母，避免首个罪案就被算作“百分之百削爵”。
JUE_STRIP_MAX_SHARE = 0.20
JUE_STRIP_MIN_DENOMINATOR = sum(JUE_FOUNDER_COUNTS.values())

# 爵禄（万两/人·年）：公五千石、侯千五百石、伯千石，折算同宗禄之例
JUE_STIPEND_BY_RANK = {JUE_GONG: 4.0, JUE_HOU: 1.2, JUE_BO: 0.8}

# 起复：闲住勋臣武略可堪一面者，遇都督/总兵之缺例得起用（勋臣掌五府故事）
JUE_RECALL_ABILITY = 6


def military_jue_display(w):
    """界面/纪事用爵名：魏国公 / 武安侯 / 新建伯；无爵者空串。"""
    rank = getattr(w, "jue_rank", 0)
    if not rank:
        return ""
    return f"{getattr(w, 'jue_hao', '')}{JUE_RANK_NAMES.get(rank, '')}"


def military_jue_title_display(w):
    """身后爵谥合称（明制「中山武宁王」之式，同宗藩爵谥并题之例）：
    魏国武宁公 / 武安武毅侯；生者与无谥者同 military_jue_display。"""
    base = military_jue_display(w)
    shihao = getattr(w, "shihao", "")
    if base and not getattr(w, "is_alive", True) and shihao:
        return f"{w.jue_hao}{shihao}{JUE_RANK_NAMES.get(w.jue_rank, '')}"
    return base


class NobilityMixin:
    """功臣封爵：开国大封、边功即封、岁考递晋、身后追封、罪废削夺、
    世爵承袭与勋臣起复。年度钩子由 military.gamemin_military 调用。"""

    # —— 开国大封 ——

    def init_nobility(self):
        """开国大封：论定策元从之功，封公侯伯，赐铁券，世袭罔替。

        于初代武将中择秩崇武略者递授（都督/提督为上，总兵次之），
        一桩大典总叙于纪事。
        """
        if not self.military_officials:
            return
        top_posts = {POST_ZUODUDU, POST_TIDU_JINGYING}
        second_posts = {POST_DUDUTONGZHI, POST_SHOUBEI}
        pool = sorted(
            (w for w in self.military_officials if w.is_alive),
            key=lambda w: (
                w.post in top_posts, w.post in second_posts,
                w.ability, w.merit,
            ),
            reverse=True,
        )
        idx = 0
        granted = []
        for rank in (JUE_GONG, JUE_HOU, JUE_BO):
            for _ in range(JUE_FOUNDER_COUNTS[rank]):
                if idx >= len(pool):
                    break
                self._grant_military_jue(pool[idx], rank, "开国", hereditary=True)
                granted.append(pool[idx])
                idx += 1
        if granted:
            names = "、".join(
                f"{military_jue_display(w)}{w.name}" for w in granted
            )
            self._append_military_event(
                f"大封功臣：封{names}，皆赐铁券，世袭罔替。"
            )

    # —— 封号 ——

    def _draw_jue_hao(self, rank):
        """抽封号：在世勋臣所领之号不复用（一朝不重号）；其爵既绝
        （前主皆故）则其号可复授——明制武定侯绝而复封故事。本等罄则
        借邻等美名（侯伯名号相通）。"""
        held = {
            w.jue_hao for w in self.military_officials
            if w.is_alive and w.jue_hao
        }
        used = self.used_military_jue_hao
        pool = JUE_HAO_POOLS[rank]
        # 1) 本等从未用之号
        candidates = [h for h in pool if h not in used]
        # 2) 本等曾用而前主皆故之号（绝封复授）
        if not candidates:
            candidates = [h for h in pool if h not in held]
        # 3) 跨等从未用之号
        if not candidates:
            candidates = [
                h for h in JUE_HAO_HOU + JUE_HAO_BO + JUE_HAO_GONG
                if h not in used
            ]
        # 4) 跨等前主皆故之号
        if not candidates:
            candidates = [
                h for h in JUE_HAO_HOU + JUE_HAO_BO + JUE_HAO_GONG
                if h not in held
            ]
        # 5) 极久之局：在世者占尽诸号，重号从权
        if not candidates:
            candidates = list(pool)
        hao = random.choice(candidates)
        used.add(hao)
        return hao

    # —— 授爵 / 晋爵 ——

    def _open_jue_record(self, w):
        """新开一笔封爵账（承袭/授封共用）。"""
        self.military_jue_history.append({
            "mid": w.id,
            "name": w.name,
            "rank": w.jue_rank,
            "rank_name": JUE_RANK_NAMES[w.jue_rank],
            "hao": w.jue_hao,
            "start_year": w.jue_year,
            "end_year": None,
            "end_reason": "",
            "shihao": "",      # 身后闭账时录谥（见 _close_jue_record）
        })

    def _close_jue_record(self, w, end_reason):
        """闭合此人当前未闭之封爵账（晋爵/卒/削爵共用）。

        身后闭账者并录其谥（爵谥并载，勋臣谥从优见
        military._grant_military_shihao）；生前闭账（进封/削爵）无谥。
        """
        for rec in reversed(self.military_jue_history):
            if rec.get("mid") == w.id and rec["end_year"] is None:
                rec["end_year"] = self.year
                rec["end_reason"] = end_reason
                rec["shihao"] = w.shihao if not w.is_alive else ""
                return
        return

    def _grant_military_jue(self, w, rank, reason, hereditary=False, event=None):
        """授爵/晋爵：晋者闭旧账、另锡新号（如流爵进封，改题美名）。

        reason ∈ 开国/边功/岁考/追封，仅作账目与文案口径之别。
        """
        if w.jue_rank:
            self._close_jue_record(w, "进封")
        w.jue_rank = rank
        w.jue_hao = self._draw_jue_hao(rank)
        w.jue_year = self.year
        w.jue_hereditary = bool(hereditary or w.jue_hereditary)
        # 丹书铁券：世券二至三死，流券一死（晋爵者换锡新券）
        w.tiequan = fl.roll_tiequan(w.jue_hereditary)
        self._open_jue_record(w)
        if event:
            self._append_military_event(event)

    def _military_jue_check(self):
        """岁考论功：军功积而爵赏随之——伯→侯→公递晋，无爵宿将新封为伯。

        在世各有定员（JUE_CAP），满员则俟缺；合格候选者中岁抽一授，
        爵赏不滥。军功既纪而后论爵（见 military.gamemin_military 之序）。
        """
        alive_by_rank = {JUE_GONG: 0, JUE_HOU: 0, JUE_BO: 0}
        for w in self.military_officials:
            if w.is_alive and w.jue_rank:
                alive_by_rank[w.jue_rank] += 1
        # 递晋：侯→公、伯→侯（晋爵改封新号，流世袭之身自旧爵）
        for rank, lower in ((JUE_GONG, JUE_HOU), (JUE_HOU, JUE_BO)):
            if alive_by_rank[rank] >= JUE_CAP[rank]:
                continue
            cands = [
                w for w in self.military_officials
                if w.is_alive and not w.retired and not w.disgraced
                and w.jue_rank == lower
                and w.merit >= JUE_MIN_MERIT[rank]
                and (self.year - w.jue_year) >= JUE_MIN_RANK_AGE
            ]
            if cands and random.random() < JUE_GRANT_CHANCE:
                w = max(cands, key=lambda x: (x.merit, x.ability))
                old = military_jue_display(w)
                self._grant_military_jue(w, rank, "岁考")
                self._append_military_event(
                    f"{w.name}勋绩日隆，自{old}进封{military_jue_display(w)}，"
                    f"赐铁券。"
                )
                alive_by_rank[rank] += 1
                alive_by_rank[lower] -= 1
        # 新封：无爵宿将积功至伯（流爵，止其身）
        if alive_by_rank[JUE_BO] >= JUE_CAP[JUE_BO]:
            return
        cands = [
            w for w in self.military_officials
            if w.is_alive and not w.retired and not w.disgraced
            and not w.jue_rank
            and w.ability >= JUE_MIN_ABILITY
            and w.merit >= JUE_MIN_MERIT[JUE_BO]
            and (self.year - w.entry_year) >= JUE_MIN_SERVICE
        ]
        if cands and random.random() < JUE_GRANT_CHANCE:
            w = max(cands, key=lambda x: (x.merit, x.ability))
            self._grant_military_jue(w, JUE_BO, "岁考")
            self._append_military_event(
                f"{military_post_display(w.station, w.post)}{w.name}"
                f"勋绩日隆，封{military_jue_display(w)}，赐铁券。"
            )

    def _military_jue_war_grant(self, w):
        """边功即封：出塞大捷，将无爵而军功茂者，即以边功封伯（流爵）。

        由 military._military_events 大捷分支调用（merit 已加）。
        """
        if w.jue_rank or w.disgraced or not w.is_alive:
            return
        # 与岁考同计在世爵主（含闲住），不以已故爵主或历史爵账占额。
        if sum(holder.is_alive and holder.jue_rank == JUE_BO
               for holder in self.military_officials) >= JUE_CAP[JUE_BO]:
            return
        if w.merit < JUE_WAR_MERIT or random.random() >= JUE_WAR_CHANCE:
            return
        self._grant_military_jue(w, JUE_BO, "边功")
        self._append_military_event(
            f"{w.name}以边功封{military_jue_display(w)}，赐铁券。"
        )

    # —— 身后追封 ——

    def _military_jue_posthumous(self, w, fallen_in_battle=False):
        """身后追封：无爵而卒，军功茂者例得追爵，录其后而不世袭。

        由 military._grant_military_posthumous 调用（卒于任/战殁之臣；
        罪废者不封，与赠官同限）。战殁者恤典从厚。
        """
        if w.jue_rank or w.disgraced:
            return
        merit = w.merit + (2 if fallen_in_battle else 0)
        if merit >= 10 and random.random() < 0.4:
            rank = JUE_HOU
        elif merit >= JUE_WAR_MERIT and random.random() < 0.4:
            rank = JUE_BO
        else:
            return
        self._grant_military_jue(w, rank, "追封")
        # 追封者恤典从厚：卒时初谥次等者，改谥美谥（明制加谥故事）
        if w.shihao in WU_SHIHAO_MODEST:
            used = self.used_military_shihao
            used.discard(w.shihao)
            pool = [
                s for s in WU_SHIHAO_COMMON + WU_SHIHAO_TOP if s not in used
            ] or list(dict.fromkeys(WU_SHIHAO_COMMON))
            w.shihao = random.choice(pool)
            used.add(w.shihao)
        self._close_jue_record(w, "追封")
        self._append_military_event(
            f"{military_post_display(w.station, w.post)}{w.name}"
            f"追封{military_jue_display(w)}。"
        )

    # —— 罪废削爵 ——

    def _military_jue_strip_quota_available(self, w):
        """按曾受爵的不同武将计配额；晋爵不会重复扩大分母。"""
        history = list(getattr(self, "military_jue_history", None) or [])
        awardees = {
            rec.get("mid") for rec in history if rec.get("mid") is not None
        }
        awardees.update(
            holder.id for holder in getattr(self, "military_officials", [])
            if getattr(holder, "jue_rank", 0)
        )
        total_awards = max(
            JUE_STRIP_MIN_DENOMINATOR,
            len(awardees),
        )
        stripped_ids = {
            rec.get("mid") for rec in history
            if rec.get("mid") is not None and rec.get("end_reason") == "削爵"
        }
        return len(stripped_ids | {w.id}) <= math.floor(
            total_awards * JUE_STRIP_MAX_SHARE + 1e-9
        )

    def _military_jue_strip(self, w):
        """罪废夺爵：国法所加，爵亦随之（账目以「削爵」闭之）。

        由 military._remove_military_official 罪废分支调用；
        赐死/伏诛等罪死亦经此夺爵。削爵总量受授爵人数两成之限。
        """
        if not w.jue_rank:
            return False
        if not self._military_jue_strip_quota_available(w):
            return False
        display = military_jue_display(w)
        self._close_jue_record(w, "削爵")
        w.jue_rank = 0
        w.jue_hao = ""
        w.jue_year = 0
        w.jue_hereditary = False
        w.tiequan = 0
        self._append_military_event(
            f"{display}{w.name}坐罪夺爵。{fl.jue_strip_note()}"
        )
        return True

    # —— 世爵承袭 ——

    def _military_jue_on_death(self, w, exit_reason):
        """爵主身故之分野：罪死按削爵配额处理；世爵子承；流爵止其身。

        由 military._remove_military_official 身故分支调用（谥先于追封
        已授，故此处可并谥入纪）。
        """
        if not w.jue_rank:
            return
        if exit_reason in ("赐死", "伏诛"):
            # 配额已尽时不再扩大削爵比例，依世爵承袭闭合旧人的爵账。
            # 仍有配额时，罪死照例削爵且不立嗣。
            if not self._military_jue_strip(w):
                self._military_jue_inherit(w)
            return
        if not w.jue_hereditary:
            # 流爵止其身：账目闭之，并谥入纪（勋臣之卒例得书谥）
            self._close_jue_record(w, "卒")
            shi = f"，谥{w.shihao}" if w.shihao else ""
            self._append_military_event(
                f"{military_jue_display(w)}{w.name}卒{shi}。"
            )
            return
        self._military_jue_inherit(w)

    def _military_jue_inherit(self, w):
        """世爵承袭：子入武册冠带闲住（遇缺起复），爵号世袭罔替。

        袭爵者承父姓另取名，身份账（person_ids）与父合并以追溯世爵家系；
        军旅履历和生平纪事仍按个人 id 展示。
        """
        rank, hao = w.jue_rank, w.jue_hao
        self._close_jue_record(w, "卒，子袭")
        surname = self.infer_surname_from_name(w.name)
        if not surname:
            surname = random.choice(self.tang_surnames)
        name = self.generate_full_name(gender="M", surname=surname, use_zibei=False)
        self.register_person_name(name)
        # 勋卫子弟自十六岁入伍，承袭时已是有资历的将门武官，方能遇缺授职；
        # 不再一律以十几岁闲住，导致一代代有爵而无官。
        age = 34 + math.floor(random.random() * 9)
        heir = MilitaryOfficial(
            self.next_official_id, name, self.year - age, self.year, "", "",
        )
        # 将家余荫：勋卫子弟略娴韬钤
        heir.ability = min(9, max(JUE_RECALL_ABILITY, heir.ability + 1))
        heir.age = age
        # 勋卫子弟年十六入行伍；承袭时已积累足供低阶武职任用的行伍年资。
        heir.entry_year = heir.birth_year + 16
        heir.post_since_year = heir.entry_year
        heir.retired = True                # 冠带闲住（未任官职，遇缺起复）
        heir.person_ids = {heir.id} | getattr(w, "person_ids", {w.id})
        self.next_official_id += 1
        self.military_officials.append(heir)
        heir.jue_rank = rank
        heir.jue_hao = hao
        heir.jue_year = self.year
        heir.jue_hereditary = True
        # 铁券世承：其家之券随爵递传（免死之数不改）
        heir.tiequan = getattr(w, "tiequan", 1)
        self._open_jue_record(heir)
        # 明史笔：卒于位者书谥（谥先于袭已授，见 military 去职分支之序）
        shi = f"，谥{w.shihao}" if w.shihao else ""
        self._append_military_event(
            f"{military_jue_display(w)}{w.name}卒{shi}，子{name}袭爵。"
        )

    # —— 勋臣起复 ——

    def _jue_idle_for_recall(self, min_service=0):
        """堪起复之闲住勋臣：在世、冠带闲住、武略可堪一面且行伍满年资者
        （与所补之职同门槛，勋卫子弟虽袭爵未满年资不起复），
        以武略军功为序（爵高者亦列其中，勋臣掌五府故事）。
        """
        cands = [
            w for w in self.military_officials
            if w.is_alive and w.retired and not w.disgraced
            and w.jue_rank and not w.post
            and w.ability >= JUE_RECALL_ABILITY
            and (self.year - w.entry_year) >= min_service
        ]
        if not cands:
            return None
        return max(cands, key=lambda x: (x.ability, x.merit))

    def _recall_military_jue(self, w, key):
        """起复闲住勋臣就任某席（开新任期，自闲住转入在任）。"""
        w.retired = False
        self._move_military_official(w, None, key, "起复")

    def _jue_recall_for_zongbing(self, station):
        """总兵缺：起复勋臣或 None（无堪用者则由军政司另募）。"""
        return self._jue_recall_for_post(station, POST_ZONGBING)

    def _jue_recall_for_post(self, station, post):
        """各类武职有缺时，按该职年资起复闲住世爵武臣。"""
        w = self._jue_idle_for_recall(
            min_service=self._min_career_before_military_post(post),
        )
        if w is None:
            return None
        self._recall_military_jue(w, (station, post, 0))
        self._append_military_event(
            f"起复{military_jue_display(w)}{w.name}为"
            f"{military_post_display(station, post)}，复掌军务。"
        )
        return w

    def _jue_recall_for_dudu(self, court):
        """左都督缺：起复勋臣或 None（勋臣掌五府故事）。"""
        return self._jue_recall_for_post(court, POST_ZUODUDU)

    # —— 查询 ——

    def get_military_jue_history(self, wid):
        """某武官（含袭爵先人）之封爵账，按授年排序。"""
        w = self.get_military_by_id(wid)
        ids = set(getattr(w, "person_ids", {wid})) if w is not None else {wid}
        recs = [
            rec for rec in self.military_jue_history if rec.get("mid") in ids
        ]
        recs.sort(key=lambda r: r.get("start_year", 0))
        return recs

    def alive_jue_holders(self):
        """当世勋臣：在世有爵者，爵崇者在前、同爵以授年早者为先。"""
        holders = [w for w in self.military_officials if w.is_alive and w.jue_rank]
        holders.sort(key=lambda w: (w.jue_rank, w.jue_year))
        return holders
