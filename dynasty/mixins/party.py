# -*- coding: utf-8 -*-
"""朋党系统：文官依科第年谊、地缘乡党与政见声气结党，党同伐异。

明制风味：中叶科第渐盛，座主门生、同年第谊辗转援引，遂有浙党、齐党、
东林之目。党争轻则交章弹劾、去一二人而止；重则兴诏狱、逐尽异党，
朝野震恐。主上明察则抑其锋，主上暗弱则党势浸炽。
"""
import random

from dynasty.models import Party
from dynasty import flavor as fl
from dynasty.mixins.court import (
    POST_SHOUFU, POST_CIFU, QUNFU_POSTS, SIX_MINISTRIES,
    POST_YUSHI_LEFT, POST_YUSHI_RIGHT, post_display,
)
from dynasty.mixins.eunuch import POST_ZHANGYIN
from dynasty.mixins.local_gov import (
    POST_ZONGDU, POST_XUNFU, POST_BUZHENGSHI, POST_ANCHASHI,
    POST_FUYIN, POST_ZHIFU,
)

# 党名词根（明史朋党之目；一朝内不重名，词根用尽后方许复用）
PARTY_NAME_ROOTS = [
    "东林", "浙", "齐", "楚", "昆", "宣", "江右", "秦",
    "晋", "蜀", "闽", "洛", "湘", "粤",
]
# 党风（词池归 flavor.PARTY_STYLES；此处保留别名供既有导入）
PARTY_STYLES = fl.PARTY_STYLES

# 并存党派上限 / 最早立党之年 / 两次立党最小间隔 / 解散成员下限
PARTY_MAX_ACTIVE = 4
PARTY_FIRST_YEAR = 12
PARTY_FOUND_GAP = 6
PARTY_MIN_MEMBERS = 2
# 倾轧冷却（年）：同一党连年攻人不休则刷屏
PARTY_STRIFE_COOLDOWN = 2
# 大狱冷却（年）与门槛：优势党势力须压倒对方 1.6 倍方可兴狱
PARTY_PURGE_COOLDOWN = 15
PARTY_PURGE_DOMINANCE = 1.6
PARTY_PURGE_CHANCE = 0.15
# 京察：六年一典（巳亥京察）；明君澄汰庸碌，主暗则借察倾轧
JINGCHA_INTERVAL = 6
# 阉党：掌印干才 ≥6 且主暗（能力 ≤5）时，或拥一党为奥援（附阉）
EUNUCH_PARTY_ZY_AB = 6
EUNUCH_PARTY_EMPEROR_AB_MAX = 5
EUNUCH_PARTY_CHANCE = 0.10

# 官权（势力权重）：阁臣 > 九卿 > 卿贰 > 封疆 > 列郡；无党之权不在党
COURT_POST_WEIGHTS = {
    POST_SHOUFU: 10,
    **{p: 8 for p in [POST_CIFU] + QUNFU_POSTS},
    **{p: 7 for p in SIX_MINISTRIES + [POST_YUSHI_LEFT]},
    **{p: 6 for p in [POST_YUSHI_RIGHT]},
    # 侍郎、副都御史、掌院学士、詹事、太仆寺卿等卿贰
}
COURT_DEPUTY_WEIGHT = 4
LOCAL_POST_WEIGHTS = {
    POST_ZONGDU: 7,
    POST_XUNFU: 6,
    POST_BUZHENGSHI: 5,
    POST_ANCHASHI: 4,
    POST_FUYIN: 4,
    POST_ZHIFU: 2,
}
AWAITING_WEIGHT = 2   # 候擢京朝者（离任在途）之权


def official_weight(o):
    """官员势力权重：据现任官职定（非现任者为零，不入势力）。"""
    if not o.is_alive or o.retired:
        return 0
    if getattr(o, "awaiting_court", False):
        return AWAITING_WEIGHT
    if hasattr(o, "province"):
        return LOCAL_POST_WEIGHTS.get(o.post, 2)
    return COURT_POST_WEIGHTS.get(o.post, COURT_DEPUTY_WEIGHT)


def official_power(o):
    """官员势力 = 官权 × 材具。"""
    return official_weight(o) * o.ability


class PartyMixin:
    """朋党系统：立党、招纳、倾轧、党狱、新君清算与解散的年度演化。"""

    # —— 查询 ——

    def get_party_by_id(self, pid):
        if pid is None:
            return None
        for p in self.parties:
            if p.id == pid:
                return p
        return None

    def party_of(self, o):
        """官员所属党派（None=无党）。"""
        return self.get_party_by_id(getattr(o, "party_id", None))

    def active_parties(self):
        return [p for p in self.parties if not p.disbanded]

    def party_members(self, pid, active_only=False):
        """某党全部成员（朝臣 + 地方官，含已故/去职，按身份账自动覆盖转任）。"""
        members = []
        for m in getattr(self, "ministers", []):
            if m.party_id == pid:
                members.append(m)
        for o in getattr(self, "local_officials", []):
            if o.party_id == pid:
                members.append(o)
        if active_only:
            members = [x for x in members if x.is_alive and not x.retired]
        return members

    def active_civil_officials(self):
        """在任文官（朝臣 + 地方官，不含候擢离任者之外的去职者）。"""
        out = []
        for m in getattr(self, "ministers", []):
            if m.is_alive and not m.retired:
                out.append(m)
        for o in getattr(self, "local_officials", []):
            if o.is_alive and not o.retired:
                out.append(o)
        return out

    def _post_of_minister(self, m):
        """朝臣现任官职名（非现任返回 None）。"""
        for post, mid in (self.court_posts or {}).items():
            if mid == m.id:
                return post
        return None

    # —— 年度演化 ——

    def gamemin_party(self):
        """每年：新君察党 → 立党 → 招纳 → 势力重算 → 倾轧/党狱/裁抑 → 解散。

        置于 gamemin_court 之前：党争去职腾出的缺，同年即由朝廷递补链填补。
        党争前/后各一次建成员桶；招纳另核当前身份、清算另核现任席位，
        不以陈旧成员桶代替在任依据。
        """
        if not getattr(self, "parties", None) and self.year < PARTY_FIRST_YEAR:
            return
        self._party_new_emperor_check()
        self._party_eunuch_alliance_check()
        self._party_emergence_check()
        self._party_membership_drift()
        self._party_update_leaders_and_power()
        self._party_strife()
        self._party_jingcha_check()
        self._party_curb_dominant()
        self._party_update_leaders_and_power()
        self._party_disband_check()

    def _party_rebuild_buckets(self):
        """单遍扫描官员名录，重建各党成员桶与无党在任名单。

        桶只含现存党；解散党的成员 party_id 已被褫除，不会入桶。
        """
        buckets = {p.id: {"active": [], "all": []} for p in self.active_parties()}
        unaffiliated = []
        for m in getattr(self, "ministers", []):
            pid = getattr(m, "party_id", None)
            if pid is None:
                if m.is_alive and not m.retired:
                    unaffiliated.append(m)
            elif pid in buckets:
                buckets[pid]["all"].append(m)
                if m.is_alive and not m.retired:
                    buckets[pid]["active"].append(m)
        for o in getattr(self, "local_officials", []):
            pid = getattr(o, "party_id", None)
            if pid is None:
                if o.is_alive and not o.retired:
                    unaffiliated.append(o)
            elif pid in buckets:
                buckets[pid]["all"].append(o)
                if o.is_alive and not o.retired:
                    buckets[pid]["active"].append(o)
        self._party_buckets = buckets
        self._party_unaffiliated = unaffiliated
        return buckets

    # —— 立党 ——

    def _party_emergence_check(self):
        """立党：开国班底为潜邸旧人，科第渐盛、声气相通而后党成。"""
        if len(self.active_parties()) >= PARTY_MAX_ACTIVE:
            return
        if self.year < PARTY_FIRST_YEAR:
            return
        if self.year - self.party_last_found_year < PARTY_FOUND_GAP:
            return
        if random.random() >= 0.22:
            return
        # 择立党之魁：无党朝臣中官权材具最高者，年齿须有威望
        candidates = [
            m for m in getattr(self, "ministers", [])
            if m.party_id is None and m.is_alive and not m.retired
            and 38 <= (self.year - m.birth_year) <= 66
        ]
        if not candidates:
            return
        candidates.sort(key=lambda m: -official_power(m))
        founder = candidates[0]
        # 附骥者：无党在任官员数人即时入党（党羽初成）
        others = [
            m for m in candidates[1:]
            if random.random() < 0.40
        ][:4]
        party = self._found_party(founder)
        for m in others:
            m.party_id = party.id
        self.party_last_found_year = self.year
        names = "、".join(m.name for m in others)
        self._append_party_event(
            party,
            fl.party_founded_text(founder.name, names, party.name, party.style),
            notable=True,
            actors=[founder, *others],
        )

    def _found_party(self, founder):
        """建 Party 对象并登记立党者（党名一朝不重，词根尽后方许复用）。"""
        unused = [r for r in PARTY_NAME_ROOTS if r + "党" not in self.used_party_names]
        roots = unused or PARTY_NAME_ROOTS
        name = random.choice(roots) + "党"
        self.used_party_names.add(name)
        party = Party(self.next_party_id, name, random.choice(fl.PARTY_STYLES), self.year)
        self.next_party_id += 1
        party.founder_name = founder.name
        party.leader_id = founder.id
        founder.party_id = party.id
        # 立党者即首任党魁，开党魁账
        party.leader_history.append({
            "mid": founder.id,
            "name": founder.name,
            "post": post_display(founder.post) if getattr(founder, "post", "") else "",
            "start_year": self.year,
            "end_year": None,
            "end_reason": "",
        })
        self.parties.append(party)
        return party

    # —— 招纳 ——

    def _party_membership_drift(self):
        """士人趋附：无党在任官员逐年或投入某党门下（声势大者多附，
        然次线性以免一家独吸；人杰不甘居人下，各择其主）。

        用上一年成员桶中的无党名单（桶余新科官员来岁再议），
        候选先按身份账解析到当前名册对象，再验在任资格；转任不失资格，
        真正新官仍待来岁，同一身份一年只议一次。
        """
        parties = self.active_parties()
        if not parties:
            return
        # 次线性声势：党愈大引力愈强，但边际递减，小党犹可得人
        weights = [max(1.0, p.power) ** 0.5 for p in parties]
        current = {o.id: o for o in (
            list(getattr(self, "ministers", []))
            + list(getattr(self, "local_officials", []))
        )}
        court_ids = set((self.court_posts or {}).values())
        local_ids = set((self.local_posts or {}).values())
        seen = set()
        for cached in list(getattr(self, "_party_unaffiliated", None) or []):
            o = current.get(cached.id)
            if o is None:
                o = self.resolve_official_anywhere(cached.id)
            if o is None or current.get(o.id) is not o or o.id in seen:
                continue
            seen.add(o.id)
            if o.party_id is not None or not o.is_alive or o.retired:
                continue
            if hasattr(o, "province"):
                if o.id not in local_ids and not getattr(o, "awaiting_court", False):
                    continue
            elif o.id not in court_ids:
                continue
            age = self.year - o.birth_year
            chance = 0.03
            if age <= 45:
                chance += 0.03
            if o.ability >= 7:
                chance += 0.02
            if self.year - o.entry_year >= 10:
                chance += 0.02
            if self.year > 40:
                chance += 0.02     # 科第渐盛，门户之见浸深
            # 野心热中者易于趋附；清望极高者孤介自守，耻于攀援；
            # 圆滑者见风使舵，耿直者耻于朋比（性情轻挂钩）
            ambition = getattr(o, "ambition", 5)
            integrity = getattr(o, "integrity", 5)
            if ambition >= 7:
                chance += 0.02
            if integrity >= 8:
                chance -= 0.03
            pers = getattr(o, "personality", None) or []
            if "圆滑" in pers:
                chance += 0.02
            if "耿直" in pers:
                chance -= 0.02
            if random.random() >= max(0.0, chance):
                continue
            # 同年网络与座主门生：科第渊源先于声势（见 _party_same_year_bias）；
            # 唯人杰（≥8）三停之数不甘俯仰随人
            party = self._party_same_year_bias(o)
            if party is not None:
                if o.ability >= 8 and len(parties) > 1 and random.random() < 0.3:
                    party = random.choice(parties)
            elif o.ability >= 7 and len(parties) > 1:
                # 人杰不趋炎：各党等概率择主，免强党尽收天下士
                party = random.choice(parties)
            else:
                party = self._weighted_party_choice(parties, weights)
            o.party_id = party.id
            # 尚书级以上入党记一笔，余不刷屏
            if official_weight(o) >= 7 and random.random() < 0.6:
                leader = self.resolve_official_anywhere(party.leader_id)
                self._append_party_event(
                    party,
                    fl.party_join_text(
                        post_display(o.post), o.name, party.name,
                        leader.name if leader is not None else None,
                    ),
                    actors=[o] + ([leader] if leader is not None else []),
                )

    def _weighted_party_choice(self, parties, weights):
        total = sum(weights)
        r = random.random() * total
        acc = 0.0
        for p, w in zip(parties, weights):
            acc += w
            if r <= acc:
                return p
        return parties[-1]

    # —— 科第渊源：同年与座主门生 ——

    def _party_same_year_bias(self, o):
        """该投何党（None=无科第渊源）：

        - 同年之谊：同科及第者已成列于某党（在任 ≥2 人），则同年十九从之；
        - 座主门生：其科知贡举主考见在某党，则门生从座主。
        官员的及第之年由 exam_year 落库（释褐进士与散进士回溯皆有，
        荐举辟召者为 None），见 exam.py / court.py / local_gov.py。
        """
        ey = getattr(o, "exam_year", None)
        if ey is None:
            return None
        buckets = getattr(self, "_party_buckets", None) or {}
        counts = {}
        for pid, bucket in buckets.items():
            n = sum(
                1 for m in bucket["active"]
                if getattr(m, "exam_year", None) == ey
            )
            if n >= 2:
                counts[pid] = n
        if counts:
            party = self.get_party_by_id(max(counts, key=lambda k: counts[k]))
            if party is not None and not party.disbanded:
                return party
        for s in getattr(self, "exam_sessions", None) or []:
            if s.get("year") == ey:
                chief_mid = s.get("chief_mid")
                if chief_mid:
                    chief = self.resolve_official_anywhere(chief_mid)
                    if chief is not None:
                        party = self.party_of(chief)
                        if party is not None and not party.disbanded:
                            return party
                break
        return None

    # —— 党魁与势力 ——

    def _party_update_leaders_and_power(self):
        """重建成员桶并重算各党势力（成员官权×材具之和）与党魁（势最大者）。

        势力逐年落账（power_history），党魁易人则闭旧账开新账
        （leader_history），供党派详情弹窗的势力折线图与历任党魁表取用。
        """
        buckets = self._party_rebuild_buckets()
        for p in self.active_parties():
            members = buckets[p.id]["active"]
            p.power = sum(official_power(o) for o in members)
            best = None
            for o in members:
                if hasattr(o, "province"):
                    continue     # 党魁例以朝臣为之（封疆大吏遥附而已）
                if best is None or official_power(o) > official_power(best):
                    best = o
            self._set_party_leader(p, best.id if best is not None else None, best)
            self._record_party_power(p, len(members))

    def _new_leader_rec(self, o):
        """党魁账开账记录（存名与所居官职，不存引用）。"""
        return {
            "mid": o.id,
            "name": o.name,
            "post": post_display(o.post) if getattr(o, "post", "") else "",
            "start_year": self.year,
            "end_year": None,
            "end_reason": "",
        }

    def _leader_exit_reason(self, old_id):
        """党魁去位缘由考：按其人存殁去留推断（卒/去职/势衰）。"""
        person = self.resolve_official_anywhere(old_id) if old_id is not None else None
        if person is None:
            return "身故"
        if not getattr(person, "is_alive", False):
            return "卒"
        if getattr(person, "retired", False):
            return "去职"
        return "势衰"

    def _seal_leader_ledger(self, party, new_id, end_reason):
        """解散记账兜底：无魁之党（leader_id 已 None）或账面无在开条目时，
        末账亦以「党散」闭之——解散之党末账缘由必为党散（见 test_run）。"""
        if not end_reason or new_id is not None or not party.leader_history:
            return
        last = party.leader_history[-1]
        if last.get("end_year") is None:
            last["end_year"] = self.year
        last["end_reason"] = end_reason

    def _set_party_leader(self, party, new_id, new_obj, end_reason=None):
        """党魁沿革落账：易人则闭旧账（缘由见 _leader_exit_reason）开新账。

        旧档迁移：有现任而无开账者（leader_history 为空）自本年补开一笔。
        解散时以 end_reason="党散" 闭账，不再开新账。
        """
        if new_id == party.leader_id:
            if new_id is not None and not any(
                rec.get("end_year") is None for rec in party.leader_history
            ):
                party.leader_history.append(self._new_leader_rec(new_obj))
            self._seal_leader_ledger(party, new_id, end_reason)
            return
        for rec in reversed(party.leader_history):
            if rec.get("end_year") is None:
                rec["end_year"] = self.year
                rec["end_reason"] = end_reason or self._leader_exit_reason(
                    party.leader_id
                )
                break
        party.leader_id = new_id
        if new_obj is not None:
            party.leader_history.append(self._new_leader_rec(new_obj))
        self._seal_leader_ledger(party, new_id, end_reason)

    def _record_party_power(self, party, members_n):
        """势力轨迹落账：每年一点（年内二次重算，后者覆写前者）。"""
        hist = party.power_history
        if hist and hist[-1].get("year") == self.year:
            hist[-1]["power"] = party.power
            hist[-1]["members"] = members_n
        else:
            hist.append({
                "year": self.year,
                "power": party.power,
                "members": members_n,
            })

    # —— 倾轧与党狱 ——

    def _party_strife(self):
        parties = self.active_parties()
        if len(parties) < 2:
            return
        # 主暗则党炽，主明则党戢
        chance = 0.16 + max(0, 5 - self.emperor_ab) * 0.04
        if self.emperor_ab >= 7:
            chance -= 0.06
        if random.random() >= chance:
            return
        # 兴党之党：优势党发难居多（倚势攻人）
        by_power = sorted(parties, key=lambda p: -p.power)
        attacker = by_power[0] if random.random() < 0.6 else random.choice(parties)
        rivals = [p for p in parties if p is not attacker and p.power > 0]
        if not rivals:
            return
        rival = max(rivals, key=lambda p: p.power)
        if self.year - attacker.last_strife_year < PARTY_STRIFE_COOLDOWN:
            return
        # 大狱：优势压倒 + 对方朝臣成列 + 冷却已过。
        # 主暗则狱易兴（门槛降）：嘉靖大议礼、天启诏狱皆主暗时
        dominance = PARTY_PURGE_DOMINANCE if self.emperor_ab >= 5 else 1.3
        if (
            attacker.power >= rival.power * dominance
            and self.year - attacker.last_purge_year >= PARTY_PURGE_COOLDOWN
            and len(self._rival_court_holders(rival)) >= 2
            and random.random() < PARTY_PURGE_CHANCE
        ):
            self._party_purge(attacker, rival)
            return
        self._party_attack(attacker, rival)

    def _rival_court_holders(self, party):
        """某党在朝堂现任官职者（按官权降序，攻击之的）。"""
        holders = []
        for post, mid in (self.court_posts or {}).items():
            m = self.get_minister_by_id(mid)
            if m is None or m.party_id != party.id:
                continue
            if not m.is_alive or m.retired:
                continue
            holders.append((COURT_POST_WEIGHTS.get(post, COURT_DEPUTY_WEIGHT), post, m))
        holders.sort(key=lambda x: -x[0])
        return holders

    def _party_attack(self, attacker, rival):
        """交章弹劾：攻党发难，逐对方一现任大员（劾罢）。

        攻防皆取势力之 0.6 次幂（次线性）：巨党倚势而攻者胜面大，
        然小党犹可背城借一，不至每战必北。
        """
        # 内臣在党争之后年结并即时补缺；直接消费攻防前也须验原奥援，
        # 不能让同年接任者承接旧关系，亦不让已清算党的陈旧引用继续攻人。
        self._party_eunuch_patron_loss_check([attacker, rival])
        if attacker.disbanded or rival.disbanded:
            return
        holders = self._rival_court_holders(rival)
        if not holders:
            return
        attacker.last_strife_year = self.year
        # 的选：官高者危（权重抽签）
        target_post, target = self._pick_target(holders)
        atk = attacker.power ** 0.6 + random.random() * 30
        dfn = rival.power ** 0.6 * 0.9 + target.ability * 3 + random.random() * 30
        if self._party_eunuch_patron_status(attacker) is True:
            atk += 12       # 阉党有内廷奥援，风闻易于上达
        if self._party_eunuch_patron_status(rival) is True:
            dfn += 8        # 东厂逻卒为其耳目，先发制人
        if getattr(target, "quanchen", False):
            dfn += 10       # 权臣威福自固，急切动不得
        if self.emperor_ab >= 7:
            dfn += 15       # 明君察党，曲直自断
        elif self.emperor_ab <= 3:
            atk += 10       # 主暗而党炽，攻者易售其奸
        title = post_display(target_post)
        if atk > dfn:
            attacker.strife_wins += 1
            leader = self.resolve_official_anywhere(attacker.leader_id)
            if leader is not None:
                leader.merit += 1
            self.dynasty_hp = max(1.0, self.dynasty_hp - 0.3)
            notable = (
                target_post in ([POST_SHOUFU, POST_CIFU] + QUNFU_POSTS + SIX_MINISTRIES)
                or target.ability >= 8
            )
            self._append_party_event(
                attacker,
                fl.party_attack_win_text(attacker.name, title, target.name, rival.name),
                notable=notable,
                actors=[target],
            )
            self._remove_from_post(target, target_post, "劾罢")
        else:
            # 攻之不克，反遭切责
            bucket = getattr(self, "_party_buckets", {}).get(attacker.id)
            fail_members = bucket["active"] if bucket else []
            if fail_members:
                random.choice(fail_members).merit -= 1
            self._append_party_event(
                attacker,
                fl.party_attack_fail_text(attacker.name, title, target.name),
                actors=[target],
            )

    def _party_curb_dominant(self):
        """帝察党盛：一党之势逾其余各党总和二倍而主上不暗，则罢其党魁以裁抑。

        尾大不掉，古今同忌；此为朋党生态之负反馈，免一家永盛。
        """
        parties = self.active_parties()
        if len(parties) < 2 or self.emperor_ab <= 4:
            return
        by_power = sorted(parties, key=lambda p: -p.power)
        top = by_power[0]
        rest = sum(p.power for p in by_power[1:])
        if top.power <= rest * 2 or top.power <= 0:
            return
        if self.year - top.last_strife_year < 6:
            return
        if random.random() >= 0.15:
            return
        leader = self.resolve_official_anywhere(top.leader_id)
        if (
            leader is None
            or getattr(leader, "retired", True)
            or not getattr(leader, "is_alive", False)
            or hasattr(leader, "province")
        ):
            return
        post = self._post_of_minister(leader)
        if post is None:
            return
        top.last_strife_year = self.year
        self._remove_from_post(leader, post, "劾罢")
        self.dynasty_hp = min(100.0, self.dynasty_hp + 0.3)
        self._append_party_event(
            top,
            fl.party_curb_text(top.name, post_display(post), leader.name),
            notable=True,
            actors=[leader],
        )

    def _pick_target(self, holders):
        """的选：官权为权抽一人（官愈高愈危）；耿直者易为怨府，权外另加。"""
        def weight(entry):
            w, _, m = entry
            if "耿直" in (getattr(m, "personality", None) or []):
                return w + 1
            return w
        weights = [weight(h) for h in holders]
        total = sum(weights)
        r = random.random() * total
        acc = 0.0
        for (_, post, m), w in zip(holders, weights):
            acc += w
            if r <= acc:
                return post, m
        w, post, m = holders[-1]
        return post, m

    def _party_purge(self, attacker, rival):
        """兴诏狱：优势党大狱迭兴，对方大员削籍去位，朝野震恐。"""
        holders = self._rival_court_holders(rival)
        n_remove = 1 + (1 if random.random() < 0.5 else 0)
        victims = []
        for _, post, m in holders[:n_remove]:
            victims.append((post, m))
        if not victims:
            return
        attacker.last_strife_year = self.year
        attacker.last_purge_year = self.year
        attacker.strife_wins += 2
        names = "、".join(f"{post_display(p)}{m.name}" for p, m in victims)
        self.dynasty_hp = max(1.0, self.dynasty_hp - 1.5)
        self._append_party_event(
            attacker,
            fl.party_purge_text(attacker.name, names, rival.name),
            notable=True,
            actors=[m for _, m in victims],
        )
        for post, m in victims:
            self._remove_from_post(m, post, "削职")

    # —— 京察（六年一典） ——

    def _party_jingcha_check(self):
        """京察：六年一察百官。

        主明（能力 ≥7）则计典澄清——不问党籍，澄汰庸碌者一二员，吏治为肃；
        主暗则优势党把持察典，异己者坐以「不谨」「浮躁」而黜——
        党争由弹劾一二人升级为周期性清洗（明末京察之局）。
        """
        if self.year - self.last_jingcha_year < JINGCHA_INTERVAL:
            return
        parties = self.active_parties()
        if not parties:
            return
        self.last_jingcha_year = self.year
        if self.emperor_ab >= 7:
            candidates = [
                m for m in getattr(self, "ministers", [])
                if m.is_alive and not m.retired and m.ability <= 3
                and self.year - m.post_since_year >= 2
            ]
            if not candidates:
                return
            candidates.sort(key=lambda m: m.ability)
            victims = candidates[:2]
            names = "、".join(
                f"{post_display(self._post_of_minister(m) or m.post)}{m.name}"
                for m in victims
            )
            self.bump_dim("吏治", 2.0)
            for m in victims:
                post = self._post_of_minister(m)
                if post is not None:
                    self._remove_from_post(m, post, "劾罢")
            self._append_party_event(
                None,
                fl.party_jingcha_clear_text(names),
                notable=True,
                actors=victims,
            )
            return
        by_power = sorted(parties, key=lambda p: -p.power)
        attacker = by_power[0]
        rivals = [p for p in by_power[1:] if p.power > 0]
        if not rivals:
            return
        rival = rivals[0]
        holders = self._rival_court_holders(rival)
        if not holders:
            return
        n_remove = 1 + (1 if attacker.power >= rival.power * 1.5 else 0)
        victims = [m for _, post, m in holders[:n_remove]]
        names = "、".join(
            f"{post_display(post)}{m.name}" for _, post, m in holders[:n_remove]
        )
        attacker.strife_wins += 1
        attacker.last_strife_year = self.year
        self.bump_dim("吏治", -1.5)
        self.dynasty_hp = max(1.0, self.dynasty_hp - 0.5)
        self._append_party_event(
            attacker,
            fl.party_jingcha_strife_text(attacker.name, names),
            notable=True,
            actors=[m for _, post, m in holders[:n_remove]],
        )
        for _, post, m in holders[:n_remove]:
            self._remove_from_post(m, post, "削职")

    # —— 阉党（内臣与文官合流） ——

    def _party_eunuch_patron_status(self, party):
        """原奥援仍掌印=True，确已失援=False，旧档身份不明=None。

        旧档只从附阉当年、同党的明确附阉纪事及人物 ID/姓名恢复原人，
        不按现任或能力猜测。未能确证者保留历史附阉标记、暂停加成，
        有现任时不据此清算；真虚位则无论原人是谁皆已失援。
        """
        if party.disbanded or not getattr(party, "eunuch_allied", False):
            return None
        patron_id = getattr(party, "eunuch_patron_id", None)
        if patron_id is None:
            candidates = set()
            eunuchs = {e.id: e for e in getattr(self, "eunuchs", [])}
            allied_year = getattr(party, "eunuch_allied_year", None)
            for event in getattr(self, "party_events", []) if allied_year is not None else []:
                if event.get("party_id") != party.id or event.get("year") != allied_year:
                    continue
                for actor in event.get("people", []):
                    e = eunuchs.get(actor.get("id"))
                    if e is None or actor.get("name") != e.name:
                        continue
                    if event.get("event", "").startswith((
                        f"{party.name}附司礼监{e.name}为奥援，",
                        f"{party.name}附司礼监{e.name}为外应，",
                    )):
                        candidates.add(e.id)
            if len(candidates) == 1:
                patron_id = party.eunuch_patron_id = candidates.pop()
        zhangyin = (self.get_eunuch_post_holder(POST_ZHANGYIN)
                    if hasattr(self, "get_eunuch_post_holder") else None)
        if (zhangyin is None or not zhangyin.is_alive or zhangyin.retired
                or zhangyin.disgraced):
            return False
        if patron_id is None:
            return None
        return zhangyin.id == patron_id

    def _party_eunuch_patron_loss_check(self, parties=None):
        """年检与攻防消费共用失援清算；未知旧关系不凭继任者定罪。"""
        lost = False
        for party in self.active_parties() if parties is None else parties:
            if self._party_eunuch_patron_status(party) is False:
                self._party_punitive_dissolve(party, fl.party_eunuch_ruin_text(party.name))
                lost = True
        if lost:
            self.bump_dim("吏治", 1.0)
        return lost

    def _party_eunuch_alliance_check(self):
        """阉党：权宦在位而主暗，或拥一党为奥援；权宦败则其党俱散。

        附阉之党攻伐得内廷之助（见 _party_attack 加成）；掌印失势、
        新君临朝，则其党为朝议所穷治（新君之逐见 _party_new_emperor_check）。
        """
        zhangyin = None
        if hasattr(self, "get_eunuch_post_holder"):
            zhangyin = self.get_eunuch_post_holder(POST_ZHANGYIN)
        zy_in_power = (
            zhangyin is not None
            and getattr(zhangyin, "is_alive", False)
            and not getattr(zhangyin, "retired", False)
            and not getattr(zhangyin, "disgraced", False)
        )
        # 原奥援既失即清算，即使新掌印已经补位；本次不随即另结新盟。
        if self._party_eunuch_patron_loss_check():
            return
        allied = [p for p in self.active_parties() if getattr(p, "eunuch_allied", False)]
        if (
            zy_in_power
            and zhangyin.ability >= EUNUCH_PARTY_ZY_AB
            and self.emperor_ab <= EUNUCH_PARTY_EMPEROR_AB_MAX
            and not allied
            and random.random() < EUNUCH_PARTY_CHANCE
        ):
            candidates = self.active_parties()
            if not candidates:
                return
            # 附阉者多为「依附权要」之党，其次声势最弱、急于觅奥援者
            pick = None
            for p in candidates:
                if "依附权要" in p.style:
                    pick = p
                    break
            if pick is None:
                pick = min(candidates, key=lambda p: p.power)
            pick.eunuch_allied = True
            pick.eunuch_allied_year = self.year
            pick.eunuch_patron_id = zhangyin.id
            self._append_party_event(
                pick,
                fl.party_eunuch_ally_text(pick.name, zhangyin.name),
                notable=True,
                actors=[zhangyin],
            )

    # —— 新君与党势 ——

    def _party_new_emperor_check(self):
        """新君临朝：或清算前朝权党，或申诫百官以抑党争。"""
        if self.party_last_emperor_id is None:
            self.party_last_emperor_id = self.emperor_id
            return
        if self.emperor_id == self.party_last_emperor_id:
            return
        self.party_last_emperor_id = self.emperor_id
        # 新君临朝，例逐前朝阉党（其势倚权宦，主少国疑之首患）
        for p in self.active_parties():
            if not getattr(p, "eunuch_allied", False):
                continue
            if random.random() < 0.6:
                self._party_punitive_dissolve(
                    p,
                    fl.party_new_emperor_eunuch_purge_text(p.name),
                )
                self.dynasty_hp = min(100.0, self.dynasty_hp + 0.5)
                self.bump_dim("吏治", 1.5)
                return
        # 清算：前朝首辅为权臣且素有党援 → 尽逐其党
        for p in self.active_parties():
            leader = self.resolve_official_anywhere(p.leader_id)
            if leader is None or not getattr(leader, "quanchen", False):
                continue
            if not getattr(leader, "is_alive", False) or getattr(leader, "retired", False):
                # 权臣已去位/身故，而其党犹在：新君顺藤清算
                self._party_punitive_dissolve(
                    p, fl.party_new_emperor_quan_purge_text(p.name, leader_alive=False),
                )
                self.dynasty_hp = min(100.0, self.dynasty_hp + 0.5)
                return
            if random.random() < 0.4:
                self._party_punitive_dissolve(
                    p, fl.party_new_emperor_quan_purge_text(p.name, leader_alive=True),
                )
                self.dynasty_hp = min(100.0, self.dynasty_hp + 0.5)
                return
        # 明君抑党：申诫百官，各党攻讦稍戢
        if self.emperor_ab >= 7 and self.active_parties() and random.random() < 0.3:
            for p in self.active_parties():
                p.last_strife_year = self.year + 4
            self.dynasty_hp = min(100.0, self.dynasty_hp + 0.3)
            self._append_party_event(
                None,
                fl.party_new_emperor_warn_text(),
                notable=True,
            )

    # —— 解散 ——

    def _party_punitive_dissolve(self, party, event_text):
        """清算先逐现任，再散党；历史对象与陈旧成员桶不作在任依据。"""
        ministers = {m.id: m for m in getattr(self, "ministers", [])}
        officials = {o.id: o for o in getattr(self, "local_officials", [])}
        for post, mid in list((self.court_posts or {}).items()):
            m = ministers.get(mid)
            if m is not None and m.party_id == party.id and m.is_alive and not m.retired:
                # 沿用党争劾罢合同，不起复原官，亦不另造永久禁叙政策。
                self._remove_from_post(m, post, "劾罢")
        for key, oid in list((self.local_posts or {}).items()):
            o = officials.get(oid)
            if o is not None and o.party_id == party.id and o.is_alive and not o.retired:
                self._remove_local_official(o, key, "劾罢")
        self._party_dissolve(party, event_text)

    def _party_disband_check(self):
        """解散成员不足之党（用党争后重算的成员桶，不另做全量扫描）。"""
        buckets = getattr(self, "_party_buckets", {}) or {}
        for p in list(self.active_parties()):
            bucket = buckets.get(p.id)
            if bucket is None or len(bucket["active"]) < PARTY_MIN_MEMBERS:
                self._party_dissolve(p, None)

    def _party_dissolve(self, party, event_text):
        """解散：成员党籍尽褫（存殁皆清），党入史册。"""
        party.disbanded = True
        party.disbanded_year = self.year
        party.power = 0
        self._set_party_leader(party, None, None, end_reason="党散")
        self._record_party_power(party, 0)
        for m in getattr(self, "ministers", []):
            if m.party_id == party.id:
                m.party_id = None
        for o in getattr(self, "local_officials", []):
            if o.party_id == party.id:
                o.party_id = None
        text = event_text or fl.party_natural_disband_text(party.name)
        self._append_party_event(party, text, notable=bool(event_text) or party.strife_wins >= 2)

    # —— 纪事 ——

    def _append_party_event(self, party, text, notable=False, actors=None):
        """党争纪事：全员入朋党档案（党派页可查），要者入天下纪事与国史。

        actors 为事件涉及人物（官员/内臣对象）：落账其 id 与名，
        供党争页将纪事中人名转为可点链接；旧档无 people 键，页面自会按
        名录反查兜底。
        """
        time_str = self.era_time_now()
        people = []
        if actors:
            seen = set()
            for o in actors:
                oid = getattr(o, "id", None)
                if oid is None or oid in seen:
                    continue
                seen.add(oid)
                people.append({"id": oid, "name": o.name})
        self.party_events.append({
            "time": time_str,
            "year": self.year,
            "party_id": party.id if party is not None else None,
            "party": party.name if party is not None else "",
            "event": text,
            "notable": notable,   # 党派势力图之标注（旧档无此键，取默认 False）
            "people": people,     # 涉及人物账（旧档无此键，页面按名录反查）
        })
        if notable:
            self.event_happened.append({
                "time": time_str,
                "year": self.year,
                "emperor": self.emperor_zunhao or self.emperor or "",
                "emperor_id": self.emperor_id,
                "event": text,
                # 天下纪事是党争纪事的副本；身份账不可在搬运时丢失。
                # 复制而非共享列表，避免任一页的旧档兼容处理反写另一份。
                "people": [dict(p) for p in people],
            })
