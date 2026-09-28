# -*- coding: utf-8 -*-
"""天人感应：灾异·祥瑞·谶谣（风味层，轻度牵动国运与四维）。

德政则嘉瑞见，失德则灾异臻——灾异亦是史官议论时政之笔（六月霜、
彗星扫文昌之类，皆有所指）。谶谣先于祸而作：流寇未破京而谣已
流传，回看国运图者悚然。词池见 flavor.py，本类只司年度结算。
"""
import random

from dynasty import flavor as fl


class OmenMixin:
    """灾异·祥瑞与谶谣的年度结算（gamemin_omen，逐年一至零条）。"""

    OMEN_YEARLY_CHANCE = 0.40
    BALLAD_YEARLY_CHANCE = 0.22

    def gamemin_omen(self):
        """天人感应年度结算：至多一条灾异/祥瑞 + 至多一条谶谣。"""
        if self.dynasty_die:
            return
        self._omen_yearly()
        self._ballad_yearly()

    # —— 灾异 · 祥瑞 ——

    def _omen_eligible(self, omen):
        """资格核验：国运门槛 + 四维门槛（与年度事件同法）。"""
        hp = self.dynasty_hp
        if "hp_min" in omen and hp < omen["hp_min"]:
            return False
        if "hp_max" in omen and hp > omen["hp_max"]:
            return False
        for dim, threshold in (omen.get("dim_min") or {}).items():
            if self.get_dim(dim) < threshold:
                return False
        for dim, threshold in (omen.get("dim_max") or {}).items():
            if self.get_dim(dim) > threshold:
                return False
        return True

    def _omen_yearly(self):
        if random.random() >= self.OMEN_YEARLY_CHANCE:
            return
        pool = [
            o for o in fl.OMEN_AUSPICIOUS + fl.OMEN_OMINOUS
            if self._omen_eligible(o)
        ]
        if not pool:
            return
        total = sum(o.get("weight", 1) for o in pool)
        r = random.random() * total
        acc = 0.0
        chosen = pool[-1]
        for o in pool:
            acc += o.get("weight", 1)
            if r <= acc:
                chosen = o
                break
        self.event_happened.append({
            "time": self.era_time_now(),
            "year": self.year,
            "emperor": self.emperor_zunhao or self.emperor or "",
            "emperor_id": self.emperor_id,
            "event": fl.resolve_slots(chosen["text"], self),
        })
        hp_delta = chosen.get("hp", 0)
        if hp_delta:
            # 灾异不至于直接亡国（下不破 1），祥瑞不致越界
            self.dynasty_hp = max(1.0, min(100.0, self.dynasty_hp + hp_delta))
        if chosen.get("emperor_hp"):
            self.emperor_hp += chosen["emperor_hp"]
        for dim, delta in (chosen.get("dims") or {}).items():
            self.bump_dim(dim, delta)
        if hp_delta <= -2:
            # 大凶之象：置「天变」旗标，次年改元祈福概率上浮（events 消费）
            self.event_chain_flags["天变"] = True

    # —— 谶谣 ——

    def _ballad_yearly(self):
        """谶谣触发：流寇坐大、国运垂尽、倭警、虏势滔天则谣先为之。"""
        pools = []
        if any(
            getattr(r, "status", "") == "猖獗" and r.strength >= 35.0
            for r in self.rebels
        ):
            pools.append("rebel")
        if self.dynasty_hp <= 25.0:
            pools.append("doom")
        if getattr(self, "wokou_active", False):
            pools.append("wokou")
        if self.steppe_khan and self.steppe_strength >= 70.0:
            pools.append("steppe")
        if not pools or random.random() >= self.BALLAD_YEARLY_CHANCE:
            return
        used = self.used_ballads
        for _ in range(4):
            text = fl.ballad_text(random.choice(pools))
            if text and text not in used:
                used.append(text)
                self.event_happened.append({
                    "time": self.era_time_now(),
                    "year": self.year,
                    "emperor": self.emperor_zunhao or self.emperor or "",
                    "emperor_id": self.emperor_id,
                    "event": text,
                })
                return
