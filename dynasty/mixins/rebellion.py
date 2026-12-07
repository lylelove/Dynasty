# -*- coding: utf-8 -*-
"""流寇义军：民力凋敝时蜂起的动态叛乱势力。

明制风味：岁祲加派相寻，饥民揭竿，流劫诸郡——渠帅或出饥民，或竟为
屡试不第之老儒（黄巢、洪秀全之目）。官军会剿则兵势消长，胜则斩获、
败则丧师费饷；或赦罪受抚。若养成大患、国运又蹙，则竟有「流贼破京」
之局——王朝不止一种死法（亡国缘由见 dynasty_logic._dynasty_collapse）。
"""
import random

from dynasty.models import (
    RebelArmy, REBEL_STATUS_ACTIVE, REBEL_STATUS_EXTERMINATED,
    REBEL_STATUS_AMNESTY, REBEL_STATUS_COLLAPSED,
    SCHOLAR_STATUS_AGED_OUT,
)
from dynasty.mixins.dimensions import DIM_MINLI, DIM_LIZHI, DIM_JUNBEI
from dynasty.mixins.military import POST_ZONGBING
from dynasty import flavor as fl

# 蜂起条件与节奏
REBEL_FIRST_YEAR = 15             # 开国仓卒之岁民未困，不起义军
REBEL_MINLI_LEVEL = 30.0          # 民力跌破此值方有蜂起之虞
REBEL_RISE_COOLDOWN = 8           # 两次蜂起最小间隔（年）
REBEL_MAX_ACTIVE = 2              # 同时猖獗之数
REBEL_BASE_CHANCE = 0.08          # 民力低至阈值时的基础概率（愈低愈频）

# 兵势消长
REBEL_STRENGTH_MAX = 120.0
REBEL_CAPITAL_LEVEL = 100.0       # 兵势至此而有问鼎之志
REBEL_CAPITAL_OVERRUN = 116.0     # 兵势滔天至如此，纵国运未蹇亦可破京
REBEL_CAPITAL_HP_MAX = 40         # 且国运蹇促至此，方有破京之危
REBEL_CAPITAL_CHANCE = 0.15
REBEL_AMNESTY_STRENGTH = 25.0     # 兵势衰于此值方可议抚
REBEL_AMNESTY_MINLI = 45.0        # 民力稍复，抚局乃可成

REBEL_BANNERS = [
    "均田免赋", "扫贪除暴", "替天安民", "劫富济贫", "苟富贵勿相忘",
]

NORTHERN_REGIONS = ["陕西", "山西", "河南", "山东", "京师"]


class RebellionMixin:
    """流寇义军年度演化：蜂起、坐大、会剿、受抚与破京亡国。"""

    def active_rebels(self):
        return [r for r in self.rebels if r.status == REBEL_STATUS_ACTIVE]

    def gamemin_rebellion(self):
        """年度流寇演化（在军备财赋之后调用：剿饷已入当年度支）。"""
        if self.dynasty_die:
            return
        if self.pending_rebel_decision is not None:
            return False
        if self.rebel_year_cursor is None:
            self._rebel_rise_check()
            self.rebel_year_cursor = {
                "year": self.year, "remaining": [r.id for r in self.active_rebels()],
            }
        cursor = self.rebel_year_cursor
        if cursor["year"] != self.year:
            raise ValueError("义军年度游标与纪年不符")
        while cursor["remaining"]:
            # 起兵/列表快照后若已终局，停止当前批次。
            if self.dynasty_die:
                break
            rebel_id = cursor["remaining"].pop(0)
            rebel = next((r for r in self.active_rebels() if r.id == rebel_id), None)
            if rebel is None:
                continue
            self._rebel_yearly_evolve(rebel)
            if self.pending_rebel_decision is not None:
                return False
        self.rebel_year_cursor = None
        return True

    # —— 蜂起 ——

    def _rebel_rise_check(self):
        """蜂起：民力凋敝、吏治复坏之地，饥民相聚为盗。

        首领人选：先于「老于候选」的落第进士中觅之——屡试不第、
        白首科场者，胸中块垒正待浇灌（黄巢本盐枭亦屡举进士不第）。
        """
        if self.year < REBEL_FIRST_YEAR:
            return
        if len(self.active_rebels()) >= REBEL_MAX_ACTIVE:
            return
        if self.year - self.rebel_last_rise_year < REBEL_RISE_COOLDOWN:
            return
        minli = self.get_dim(DIM_MINLI)
        if minli > REBEL_MINLI_LEVEL:
            return
        chance = REBEL_BASE_CHANCE + (REBEL_MINLI_LEVEL - minli) * 0.008
        if self.get_dim(DIM_LIZHI) < 35.0:
            chance += 0.04      # 吏治败坏，有司抚绥无力
        if getattr(self, "treasury", 999.0) <= 100.0:
            chance += 0.03      # 库竭饷绝，饥民益无所恃（国库联动）
        if getattr(self, "_extra_tax_active", False):
            chance += 0.02      # 加派方殷，官逼民反
        if random.random() >= chance:
            return

        leader_name, leader_ab, origin_note = self._pick_rebel_leader()
        region = random.choice(NORTHERN_REGIONS if random.random() < 0.6 else list(self._rebel_regions()))
        banner = random.choice(REBEL_BANNERS)
        rebel = RebelArmy(self.next_rebel_id, leader_name, leader_ab, region, banner, self.year)
        rebel.strength = 14.0 + random.random() * 14.0
        rebel.origin_note = origin_note
        self.next_rebel_id += 1
        self.rebels.append(rebel)
        self.rebel_last_rise_year = self.year
        self.bump_dim(DIM_MINLI, -2.0)
        self._append_rebel_event(
            fl.rebel_rise_text(region, leader_name, banner, origin_note),
            notable=True,
        )

    def _pick_rebel_leader(self):
        """渠帅之选：落第老儒与草泽枭雄各半。"""
        aged = [
            s for s in getattr(self, "scholars", [])
            if s.is_alive and s.status == SCHOLAR_STATUS_AGED_OUT
        ]
        if aged and random.random() < 0.6:
            s = random.choice(aged)
            return s.name, s.ability, f"以屡试不第之身，煽饥民为乱"
        name = self.generate_minister_name()
        return name, 4 + random.randrange(5), "起于陇亩，狡悍有胆略"

    def _rebel_regions(self):
        from dynasty.mixins.local_gov import REGION_FU
        return REGION_FU.keys()

    # —— 消长 ——

    def _rebel_yearly_evolve(self, rebel):
        if (self.pending_rebel_decision is not None or self.dynasty_die
                or rebel.status != REBEL_STATUS_ACTIVE):
            return
        # 旧档可能仍有兵势耗尽的活跃记录；先收束，不令其受抚或重新坐大。
        if self._rebel_scatter_if_exhausted(rebel):
            return
        minli = self.get_dim(DIM_MINLI)

        # 抚：民力稍复而贼势已衰，可赦罪散众
        if (
            rebel.strength <= REBEL_AMNESTY_STRENGTH
            and minli >= REBEL_AMNESTY_MINLI
            and random.random() < 0.25
        ):
            self.pending_rebel_decision = {
                "id": f"{self.year}:{rebel.id}",
                "year": self.year, "rebel_id": rebel.id,
            }
            return

        self._rebel_evolve_without_amnesty(rebel)

    def _rebel_accept_amnesty(self, rebel):
        """原受抚结算，不重掷已通过的议抚判定。"""
        rebel.status = REBEL_STATUS_AMNESTY
        rebel.end_year = self.year
        self.bump_dim(DIM_MINLI, 1.0)
        self._append_rebel_event(
            fl.rebel_amnesty_text(rebel.region, rebel.leader_name), notable=True,
        )

    def _rebel_evolve_without_amnesty(self, rebel):
        """原非受抚路径；保留坐大、破京、兵势≥30才会剿及星散规则。"""
        minli = self.get_dim(DIM_MINLI)
        lizhi = self.get_dim(DIM_LIZHI)
        # 坐大：民困则附者日众
        growth = max(0.0, (REBEL_MINLI_LEVEL + 5 - minli) * 0.25) + random.uniform(-2.0, 3.0)
        if lizhi < 35.0:
            growth += 2.0       # 有司框怯，剿抚皆失宜
        rebel.strength = max(0.0, min(REBEL_STRENGTH_MAX, rebel.strength + growth))
        if self._rebel_scatter_if_exhausted(rebel):
            return

        # 问鼎：养成大患而国运蹇促，竟有破京之局。
        # 兵势滔天（≥112）则纵国运未至山穷，积年不能制的流寇亦足倾社稷
        # ——免堕入「百业俱废而流寇横行、国运却久悬不死」的僵尸之局
        if (
            rebel.strength >= REBEL_CAPITAL_LEVEL
            and (
                self.dynasty_hp <= REBEL_CAPITAL_HP_MAX
                or rebel.strength >= REBEL_CAPITAL_OVERRUN
            )
            and random.random() < REBEL_CAPITAL_CHANCE
        ):
            rebel.status = REBEL_STATUS_EXTERMINATED  # 贼亦随之建号称制，非复流寇
            rebel.end_year = self.year
            self._rebel_breach_capital(rebel)
            return

        # 会剿：兵势既张，官军不能坐视
        if rebel.strength >= 30.0:
            self._rebel_campaign(rebel)
        elif minli >= 55.0:
            # 民力既复，附者星散
            rebel.strength = max(0.0, rebel.strength - 8.0)
            self._rebel_scatter_if_exhausted(rebel)

    def resolve_rebel_decision(self, decision_id, choice):
        """一次性消费指定题本；纯领域入口，不推进年度、不碰 UI/存档。"""
        pending = self.pending_rebel_decision
        if (not pending or pending["id"] != decision_id
                or pending["year"] != self.year or self.dynasty_die
                or not self.ongame or choice not in ("amnesty", "suppress")):
            return None
        rebel = next((r for r in self.active_rebels()
                      if r.id == pending["rebel_id"]), None)
        if rebel is None:
            return None
        before = (rebel.strength, self.get_dim(DIM_MINLI),
                  self.get_dim(DIM_JUNBEI), self.dynasty_hp,
                  getattr(self, "_war_cost_this_year", 0.0))
        # 先消费再结算，重复点击/旧窗口回调均不能重入同一题本。
        self.pending_rebel_decision = None
        if choice == "amnesty":
            self._rebel_accept_amnesty(rebel)
        else:
            self._rebel_evolve_without_amnesty(rebel)
        label = "受抚" if choice == "amnesty" else "继续会剿"
        text = (
            f"议定{rebel.region}{rebel.leader_name}部：{label}。"
            f"兵势 {before[0]:.1f}→{rebel.strength:.1f}，{rebel.status}；"
            f"民力 {self.get_dim(DIM_MINLI) - before[1]:+.1f}，"
            f"军备 {self.get_dim(DIM_JUNBEI) - before[2]:+.1f}，"
            f"国运 {self.dynasty_hp - before[3]:+.1f}，"
            f"剿饷 {getattr(self, '_war_cost_this_year', 0.0) - before[4]:.1f} 万两。"
        )
        self._append_rebel_event(text, notable=True)
        return {"id": decision_id, "choice": choice, "text": text}

    def _rebel_scatter_if_exhausted(self, rebel):
        """自然耗尽即星散；会剿终态的余兵仍保留其原有语义。"""
        if rebel.strength > 0.0:
            return False
        rebel.strength = 0.0
        rebel.status = REBEL_STATUS_COLLAPSED
        rebel.end_year = self.year
        self._append_rebel_event(
            fl.rebel_scatter_text(rebel.region, rebel.leader_name),
        )
        return True

    def _rebel_campaign(self, rebel):
        """会剿：官军与流寇的年度攻防（武备四维 + 边将之良莠）。"""
        general = self._best_zongbing()
        general_ab = general.ability if general is not None else 3
        general_name = general.name if general is not None else "诸道会剿之师"
        suppress = self.get_dim(DIM_JUNBEI) / 10.0 + general_ab * 2.5 + random.uniform(0, 25)
        rebel_power = rebel.strength * 0.8 + rebel.leader_ability * 3.0 + random.uniform(0, 25)
        self.charge_war_cost(40.0 + rebel.strength * 0.5)  # 剿饷
        if suppress > rebel_power:
            rebel.strength -= random.uniform(14.0, 24.0)
            self.bump_dim(DIM_JUNBEI, 1.0)
            if general is not None:
                general.merit += 2
            # 胜后不逾一次星散减员（8）的残部可穷追擒渠；不为低兵势另启会剿。
            if rebel.strength <= 8.0:
                rebel.status = REBEL_STATUS_EXTERMINATED
                rebel.end_year = self.year
                self.dynasty_hp = min(100.0, self.dynasty_hp + 2.0)
                self._append_rebel_event(
            fl.rebel_capture_text(rebel.region, rebel.leader_name),
            notable=True,
        )
            else:
                self._append_rebel_event(
            fl.rebel_push_text(rebel.region),
        )
        else:
            rebel.strength = min(REBEL_STRENGTH_MAX, rebel.strength + 5.0)
            self.bump_dim(DIM_JUNBEI, -2.5)
            self.bump_dim(DIM_MINLI, -1.5)
            self.dynasty_hp = max(1.0, self.dynasty_hp - 1.0)
            if general is not None:
                general.merit -= 2
            self._append_rebel_event(
            fl.rebel_lose_text(rebel.region),
            notable=True,
        )

    def _best_zongbing(self):
        """现任总兵中武略最著者（会剿之选）。"""
        best = None
        for (station, post, idx), mid in (self.military_posts or {}).items():
            if post != POST_ZONGBING or mid is None:
                continue
            w = self.get_military_by_id(mid) if hasattr(self, "get_military_by_id") else None
            if w is None or not w.is_alive or w.retired:
                continue
            if best is None or w.ability > best.ability:
                best = w
        return best

    def _rebel_breach_capital(self, rebel):
        """流贼破京：社稷倾覆（多样终局之一）。"""
        self._append_rebel_event(
            fl.rebel_breach_text(rebel.leader_name),
            notable=True,
        )
        self.dynasty_hp = 0.0
        self._dynasty_collapse("民变")

    # —— 纪事 ——

    def _append_rebel_event(self, text, notable=False):
        time_str = self.era_time_now()
        entry = {
            "time": time_str,
            "emperor": self.emperor_zunhao or self.emperor or "",
            "emperor_id": self.emperor_id,
            "event": text,
        }
        if notable:
            self.event_happened.append(entry)
