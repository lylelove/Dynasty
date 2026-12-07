# -*- coding: utf-8 -*-
"""国势四维：民力 / 吏治 / 军备 / 财赋。

国运（dynasty_hp）之外的第二层状态：各系统不再只往国运上叠加减号，
而是各归其位——灾荒贪墨伤民力吏治，边警弛备伤军备，度支盈缩定财赋。
四维逐年漂移（回归中平 + 系统输入），再以小系数牵动国运；
低维触发条件事件与流寇蜂起（见 state.event_list 与 rebellion.py）。
"""
import math

from dynasty import flavor as fl

# 四维名（存取键，与 state.dims / 事件 dim_change 一致）
DIM_MINLI = "民力"
DIM_LIZHI = "吏治"
DIM_JUNBEI = "军备"
DIM_CAIFU = "财赋"
DIM_NAMES = (DIM_MINLI, DIM_LIZHI, DIM_JUNBEI, DIM_CAIFU)

# 大势补注文案（词随维走，归 flavor.DIM_HINT_TEXT；此处保留别名供既有导入）
DIM_HINT_TEXT = fl.DIM_HINT_TEXT

# 中平值与回归速率：无事之岁诸维缓缓回归中平
DIM_BASE = 60.0
DIM_REVERSION = 0.08

# 四维对国运的年度牵动系数（对 60 的偏差 × 系数；极值时合计约 ±0.8/年）
DIM_FORTUNE_FACTORS = {
    DIM_MINLI: 0.008,
    DIM_LIZHI: 0.006,
    DIM_JUNBEI: 0.004,
    DIM_CAIFU: 0.004,
}

# 大势补注阈值：某维跌破此值则在「天下大势」句尾缀一笔
DIM_HINT_LEVEL = 30.0

# 深度崩坏（< 20）超线性惩罚：每低 1 点再 −0.02/年。
# 民力凋敝至 4、军备废弛至 5 之局，四维合计可达约 −2/年——海内鼎沸，
# 王朝气数自尽，不至堕入「百业俱废而国运久悬」的僵尸之局
# （地方善政/开科取士诸正向之泵约 +0.5/年，压不过深度崩坏之罚）。
DIM_COLLAPSE_LEVEL = 20.0
DIM_COLLAPSE_PENALTY = 0.02


class DimensionsMixin:
    """国势四维的存取、年度漂移与对国运的牵动。"""

    # —— 存取 ——

    def get_dim(self, name):
        """取某一维当前值（未知维名返回中平，不致崩坏）。"""
        return float(self.dims.get(name, DIM_BASE))

    def set_dim(self, name, value):
        if name in DIM_NAMES:
            self.dims[name] = max(0.0, min(100.0, float(value)))

    def bump_dim(self, name, delta):
        """增减某一维（事件/系统直接调用；夹紧 0–100）。"""
        if name not in DIM_NAMES or not delta:
            return
        self.dims[name] = max(0.0, min(100.0, self.dims[name] + float(delta)))

    def dims_fortune_delta(self):
        """四维对国运的年度牵动量（正=诸维康泰扶保国祚，负=积弊蚀运）。

        线性牵动之外，深度崩坏（某维 < 20）另计超线性之罚——
        诸维凋敝相寻则国势自溃，不为正向之泵所久悬。
        """
        total = 0.0
        for name, factor in DIM_FORTUNE_FACTORS.items():
            value = self.get_dim(name)
            total += (value - DIM_BASE) * factor
            if value < DIM_COLLAPSE_LEVEL:
                total -= (DIM_COLLAPSE_LEVEL - value) * DIM_COLLAPSE_PENALTY
        return total

    # —— 年度演化 ——

    def gamemin_dimensions(self):
        """年度四维结算（在诸系统之后调用，当年事当 年结）：

        1. 诸维回归中平（无事之岁积弊渐销、善政渐泯）；
        2. 吏治受朝堂/地方贤庸牵引，党争侵蚀之；
        3. 军备受武臣贤庸与边镇虚位牵引；
        4. 财赋由国库存银折算（见 finance.py）；
        5. 「天下大势」句尾按最坏之维补注一笔。
        """
        if not self.ongame and self.dynasty_die:
            return
        for name in DIM_NAMES:
            if name != DIM_CAIFU:  # 财赋由国库折算，不走回归
                self.bump_dim(name, (DIM_BASE - self.get_dim(name)) * DIM_REVERSION)

        self._dim_drift_minli()
        self._dim_drift_lizhi()
        self._dim_drift_junbei()

        # 度支后的钞掠、倭警及当年军费已结清；此时才更新年末投影，
        # 不改变战事等中间调用读取的财政阶段财赋。
        self.sync_caifu_from_treasury()
        self._append_dim_hint()
        # 保留最近年末终值供旧调用方取用；本年 UI 趋势只读年初冻结的 dims_year_start。
        self.dims_prev = dict(self.dims)

    def _dim_drift_lizhi(self):
        """吏治：贤臣在位则肃，庸吏蠹政则弛；朋党交攻，朝纲为之不振。"""
        delta = (self._court_avg_ability() - 5.0) * 0.7
        delta += (self._local_gov_avg_ability() - 5.0) * 0.45
        delta -= 0.25 * len(self.active_parties())
        if getattr(self, "mine_tax_active", False):
            delta -= 1.0      # 矿监四出，有司侧目
        if getattr(self, "emperor_reclusive", False):
            delta -= 0.8      # 帝深居禁中，章奏壅滞
        self.bump_dim(DIM_LIZHI, delta)

    def _dim_drift_minli(self):
        """民力：良牧安民则户口垦复（地方贤庸之正反馈，免崩坏尽属天数）；
        帝勤政则劝课得力，声色之主则征役无度。"""
        delta = (self._local_gov_avg_ability() - 5.0) * 0.35
        delta += (self.hardworking - 50) * 0.02
        self.bump_dim(DIM_MINLI, delta)

    def _dim_drift_junbei(self):
        """军备：良将镇边则饬，庸帅丧师则弛；边镇虚位则烽燧不警。"""
        delta = (self._military_avg_ability() - 5.0) * 0.5
        from dynasty.mixins.military import POST_ZONGBING
        # military_posts 键为 (station, post, index)：按键统计总兵虚位
        empty_zongbing = sum(
            1 for (_station, post, _idx), mid in (self.military_posts or {}).items()
            if mid is None and post == POST_ZONGBING
        )
        delta -= 0.8 * empty_zongbing
        if getattr(self, "wokou_active", False):
            delta -= 0.5      # 倭警未息，海备耗敝
        self.bump_dim(DIM_JUNBEI, delta)

    def _append_dim_hint(self):
        """天下大势句尾补注：最坏之维跌破阈值则缀一笔（至多两条）。"""
        hints = [
            text for name, text in DIM_HINT_TEXT.items()
            if self.get_dim(name) < DIM_HINT_LEVEL
        ]
        if hints:
            self.dynasty_st = (self.dynasty_st or "天下多故") + "，" + "、".join(hints[:2])

    # —— 展示 ——

    def dim_grade(self, name):
        """四维评语（界面小字）：殷/平/耗/敝四档。"""
        v = self.get_dim(name)
        if v >= 75:
            return "殷"
        if v >= 50:
            return "平"
        if v >= 30:
            return "耗"
        return "敝"
