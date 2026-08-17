# -*- coding: utf-8 -*-
"""财赋系统：国库度支、宗禄军饷、亏空连锁与矿监税使。

明制风味：国家岁入有常而用度无常——官俸军饷有定制，宗室岁禄随人口
蕃衍而浩繁（明中叶宗禄几近度支之半），边警河工皆临时聚敛。国库
亏空则欠饷、加派相寻，民力凋敝；权宦借「矿监税使」名目敛财济用，
国库稍纾而四海骚然。国库存银折算「财赋」一维（见 dimensions.py）。
"""
import random

from dynasty.mixins.dimensions import DIM_CAIFU, DIM_MINLI, DIM_LIZHI, DIM_JUNBEI
from dynasty.mixins.eunuch import POST_ZHANGYIN

# 岁入基准（万两）：两京一十三省田赋盐税之入，随民力吏治丰歉浮动
TAX_BASE = 400.0
# 各项常例岁出（万两）
OFFICIAL_PAY_PER_HEAD = 0.4    # 官俸：朝臣/地方/武官每员岁俸
TROOP_PAY_PER_SEAT = 4.0       # 军饷：每武官席位所部粮饷（都督/总兵/都司/缇帅）
# 宗禄（万两/人·年）：亲王之国岁禄万石，郡王减半，将军中尉递减
CLAN_STIPEND_BY_RANK = {1: 8.0, 2: 4.0, 3: 1.5, 4: 1.2, 5: 1.0, 6: 0.6, 7: 0.5, 8: 0.4}

# 亏空连锁阈值
DEFICIT_LOW_TREASURY = 200.0   # 存银低于此视同亏空之年
DEFICIT_EXTRA_TAX_MIN_YEARS = 2   # 连续亏空方行加派（一时周转不至此）
TREASURY_RELIEF_LEVEL = 600.0  # 存银充盈至此而民力不裕，可发粟赈济
TREASURY_RELIEF_COST = 100.0
MINE_TAX_TREASURY_LEVEL = 150.0  # 存银枯竭至此，矿监税使之议起
MINE_TAX_STOP_LEVEL = 400.0      # 存银回盈至此，诏罢矿税
MINE_TAX_YEARLY_GAIN = 60.0


class FinanceMixin:
    """国库度支年度演化：岁入岁出、亏空连锁、赈济与矿监税使。"""

    def gamemin_finance(self):
        """年度财赋结算（在诸官制系统之后调用，官席宗口皆为本年之数）。"""
        if not self.ongame and self.dynasty_die:
            return
        income = self._fiscal_income()
        expense = self._fiscal_expense()
        net = income - expense
        self.treasury = max(0.0, self.treasury + net)
        self.last_fiscal_net = round(net, 1)

        self._finance_deficit_chain()
        self._finance_relief()
        self._finance_mine_tax()

        # 财赋一维由国库折算：存银八百万则满，枯竭则近于零
        self.set_dim(DIM_CAIFU, 20.0 + self.treasury / 8.0)

    # —— 岁入岁出 ——

    def _fiscal_income(self):
        """岁入：田赋盐课为基，随民力（户口垦复）与吏治（催征得力）浮动。"""
        factor = (0.5 + 0.5 * self.get_dim(DIM_MINLI) / 60.0) * (
            0.7 + 0.3 * self.get_dim(DIM_LIZHI) / 60.0
        )
        extra = getattr(self, "_extra_tax_active", False)
        if extra:
            factor *= 1.25      # 加派：税外之征，涸泽而渔
        return TAX_BASE * max(0.3, min(1.35, factor))

    def _fiscal_expense(self):
        """岁出：官俸有定、军饷随边警、宗禄随宗室人口蕃衍而浩繁。"""
        heads = (
            len([m for m in self.ministers if m.is_alive and not m.retired])
            + len([o for o in self.local_officials if o.is_alive and not o.retired])
            + len([w for w in self.military_officials if w.is_alive and not w.retired])
        )
        expense = heads * OFFICIAL_PAY_PER_HEAD
        expense += len(self.military_posts or {}) * TROOP_PAY_PER_SEAT
        # 宗禄：在世宗室按爵等支岁禄
        stipend = 0.0
        for p in self.people:
            if not p.is_alive or p.title_rank <= 0:
                continue
            stipend += CLAN_STIPEND_BY_RANK.get(p.title_rank, 0.3)
        expense += stipend
        # 边警剿饷：本年外衅流寇之耗（foreign/rebellion 直接累入）
        expense += getattr(self, "_war_cost_this_year", 0.0)
        self._war_cost_this_year = 0.0
        return expense

    # —— 亏空连锁 ——

    def _finance_deficit_chain(self):
        """亏空连锁：连续亏空则加派（伤民力），库竭则欠饷（伤军备）。"""
        net = self.last_fiscal_net
        if net < 0 and self.treasury < DEFICIT_LOW_TREASURY:
            self.deficit_years += 1
        else:
            self.deficit_years = 0
            self._extra_tax_active = False
            return
        if self.deficit_years >= DEFICIT_EXTRA_TAX_MIN_YEARS and not getattr(self, "_extra_tax_active", False):
            self._extra_tax_active = True
            self.bump_dim(DIM_MINLI, -2.0)
            self._append_finance_event(
                "国用不给，廷议额赋外增派，州县奉行，民间愁叹。", notable=True,
            )
        if self.treasury <= 1.0 and random.random() < 0.5:
            self.bump_dim(DIM_JUNBEI, -3.0)
            self._append_finance_event(
                "太仓库竭，京营边镇饷银积欠经年，士卒有菜色。",
            )

    def _finance_relief(self):
        """纾困：内帑稍充而民力不裕，发粟赈济（理财之正道）。"""
        if (
            self.treasury >= TREASURY_RELIEF_LEVEL
            and self.get_dim(DIM_MINLI) < 50.0
            and random.random() < 0.4
        ):
            self.treasury -= TREASURY_RELIEF_COST
            self.bump_dim(DIM_MINLI, 3.0)
            self._append_finance_event(
                "发帑金赈济被灾诸郡，蠲免逋赋，民情感悦。",
            )

    # —— 矿监税使 ——

    def _finance_mine_tax(self):
        """矿监税使：库竭而权宦用事，中使四出开矿征税——国库稍纾，四海骚然。"""
        zhangyin = self.get_eunuch_post_holder(POST_ZHANGYIN)
        quanhuang = (
            zhangyin is not None and zhangyin.is_alive and not zhangyin.retired
            and (zhangyin.ability >= 5 or self.emperor_ab <= 4)
        )
        if not self.mine_tax_active:
            if (
                self.treasury < MINE_TAX_TREASURY_LEVEL
                and quanhuang
                and random.random() < 0.35
            ):
                self.mine_tax_active = True
                self.mine_tax_year = self.year
                self._append_finance_event(
                    f"国用大匮，用中官言，遣矿监税使分行天下郡县，"
                    f"中官衔命四出，商民汹汹。",
                    notable=True,
                )
            return
        # 在征：岁入稍济而民力吏治两伤
        self.treasury += MINE_TAX_YEARLY_GAIN
        self.bump_dim(DIM_MINLI, -2.0)
        self.bump_dim(DIM_LIZHI, -1.0)
        if self.treasury >= MINE_TAX_STOP_LEVEL or not quanhuang or not self.ongame:
            self.mine_tax_active = False
            self._append_finance_event(
                "诏罢各处矿监税使，撤中官还京，商民称庆。", notable=True,
            )

    def charge_war_cost(self, amount):
        """边警剿饷等临时军费（foreign/rebellion 调用，并入当年岁出）。"""
        self._war_cost_this_year = getattr(self, "_war_cost_this_year", 0.0) + float(amount)

    # —— 纪事 ——

    def _append_finance_event(self, text, notable=False):
        time_str = self.d_time or (
            self.yearNumber + ("元年" if self.jinian == 1 else f"{self.jinian}年")
        )
        entry = {
            "time": time_str,
            "emperor": self.emperor_zunhao or self.emperor or "",
            "emperor_id": self.emperor_id,
            "event": text,
        }
        if notable:
            self.event_happened.append(entry)
