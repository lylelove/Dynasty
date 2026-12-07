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
from dynasty.mixins.nobility import JUE_STIPEND_BY_RANK
from dynasty import flavor as fl

# 岁入基准（万两）：两京一十三省田赋盐税之入，随民力吏治丰歉浮动
TAX_BASE = 400.0
# 各项常例岁出（万两）
OFFICIAL_PAY_PER_HEAD = 0.4    # 官俸：朝臣/地方/武官每员岁俸
TROOP_PAY_PER_SEAT = 4.0       # 军饷：每武官席位所部粮饷（都督/总兵/都司/缇帅）
# 宗禄（万两/人·年）：亲王之国岁禄万石，郡王减半，将军中尉递减
CLAN_STIPEND_BY_RANK = {1: 8.0, 2: 4.0, 3: 1.5, 4: 1.2, 5: 1.0, 6: 0.6, 7: 0.5, 8: 0.4}
# 女封岁禄（万两/人·年）：公主汤沐邑例厚，郡主县主递减
FEMALE_STIPEND_BY_RANK = {1: 0.6, 2: 0.4, 3: 0.25}
# 欠饷兵变：库竭而军备亦弛，戍卒哗变（边镇索饷）
MUTINY_JUNBEI_LEVEL = 30.0
MUTINY_CHANCE = 0.10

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

    def gamemin_finance(self, defer_war=False):
        """年度度支；年度编排可将依赖军费的亏空/欠饷判定延至战事之后。"""
        if not self.ongame and self.dynasty_die:
            return
        income = self._fiscal_income()
        expense = self._fiscal_expense()
        net = income - expense
        self.treasury = max(0.0, self.treasury + net)
        self.last_fiscal_net = round(net, 1)
        # 岁入岁出快照（国库史笔一行取用，见 app.update_dims_ui）
        self.last_fiscal_income = round(income, 1)
        self.last_fiscal_expense = round(expense, 1)
        # 宗禄占岁入之比（宗室生育闸门与裁禄之议取用，见 family.py）
        self._clan_stipend_ratio = round(self._clan_stipend_total / max(1.0, income), 3)

        self._fiscal_year_open = defer_war
        self._fiscal_raw_income = income
        self._fiscal_raw_expense = expense
        self._fiscal_war_factor = 0.96 if "恭俭" in self.emperor_traits() else 1.0
        self._fiscal_verdict_treasury = self.treasury
        if not defer_war:
            self._finance_deficit_chain()
            self._finance_mutiny_check()
        # 保留赈济/矿税的原阶段及战事可见的税后库银；不因军费错期重排它们。
        self._finance_relief()
        self._finance_mine_tax()
        self.sync_caifu_from_treasury()

    def sync_caifu_from_treasury(self):
        """只刷新国库的财赋投影，不重复度支或军费关账；沿用四维夹限。"""
        self.set_dim(DIM_CAIFU, 20.0 + self.treasury / 8.0)

    def finish_fiscal_year(self):
        """将本年乱萌产生的军费入账，并完成依赖最终岁出的财政判定。

        正常岁入/常例岁出先结，使其税后库银仍供本年战事读取；军费在
        战事结束后补入同一年度唯一账目。终局调用也可安全提前收尾。
        """
        opened = getattr(self, "_fiscal_year_open", False)
        pending = float(getattr(self, "_war_cost_this_year", 0.0))
        if not opened and not pending:
            return
        # 旧档待记费无原始归期：仅结清余额，不补跑全年、不改写历史。
        factor = self._fiscal_war_factor if opened else (0.96 if "恭俭" in self.emperor_traits() else 1.0)
        war_cost = pending * factor
        self._war_cost_this_year = 0.0
        self._fiscal_year_open = False
        if war_cost:
            self.treasury = max(0.0, self.treasury - war_cost)
            if opened:
                self.last_fiscal_expense = round(self._fiscal_raw_expense + war_cost, 1)
                self.last_fiscal_net = round(
                    self._fiscal_raw_income - self._fiscal_raw_expense - war_cost, 1,
                )
        if opened:
            # 原判定在赈济/矿税之前；只追加军费，不把其它表外现金流改入此口径。
            treasury = max(0.0, self._fiscal_verdict_treasury - war_cost)
            self._finance_deficit_chain(treasury)
            self._finance_mutiny_check(treasury)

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
        """岁出：官俸有定、军饷随边警、宗禄随宗室人口蕃衍而浩繁，
        勋臣爵禄随世爵承袭而岁增。

        宗禄含男系八等与女封（公主郡主县主）——宗口与帝女皆食国储；
        勋臣公侯伯虽闲住亦承禄（明制勋臣世代食俸，见 nobility.py）。
        """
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
            if not p.is_alive:
                continue
            if p.gender == "F":
                if p.female_rank:
                    stipend += FEMALE_STIPEND_BY_RANK.get(p.female_rank, 0.2)
                continue
            if p.title_rank <= 0:
                continue
            stipend += CLAN_STIPEND_BY_RANK.get(p.title_rank, 0.3)
        self._clan_stipend_total = stipend
        expense += stipend
        # 勋臣爵禄：在世公侯伯按等支禄（罪废者已夺爵，不列）
        for w in self.military_officials:
            if w.is_alive and getattr(w, "jue_rank", 0):
                expense += JUE_STIPEND_BY_RANK.get(w.jue_rank, 0.5)
        # 可加载旧档的待记军费照旧消费一次，不猜测其原始归期。
        expense += getattr(self, "_war_cost_this_year", 0.0)
        self._war_cost_this_year = 0.0
        # 帝性恭俭：服御省约，岁省浮费（性习轻挂钩）
        if "恭俭" in self.emperor_traits():
            expense *= 0.96
        return expense

    # —— 亏空连锁 ——

    def _finance_deficit_chain(self, treasury=None):
        """亏空连锁：连续亏空则加派（伤民力），库竭则欠饷（伤军备）。"""
        net = self.last_fiscal_net
        treasury = self.treasury if treasury is None else treasury
        if net < 0 and treasury < DEFICIT_LOW_TREASURY:
            self.deficit_years += 1
        else:
            self.deficit_years = 0
            self._extra_tax_active = False
            return
        if self.deficit_years >= DEFICIT_EXTRA_TAX_MIN_YEARS and not getattr(self, "_extra_tax_active", False):
            self._extra_tax_active = True
            self.bump_dim(DIM_MINLI, -2.0)
            self._append_finance_event(
            fl.extra_tax_text(),
            notable=True,
        )
        if treasury <= 1.0 and random.random() < 0.5:
            self.bump_dim(DIM_JUNBEI, -3.0)
            self._append_finance_event(
            fl.empty_treasury_text(),
        )

    def _finance_mutiny_check(self, treasury=None):
        """欠饷兵变：库竭而军备亦弛，戍卒鼓噪索饷，边镇骚然。

        与欠饷连锁相表里——欠饷伤军备，军备既弛而库犹竭，则兵变作。
        """
        treasury = self.treasury if treasury is None else treasury
        if (
            treasury <= 1.0
            and self.get_dim(DIM_JUNBEI) <= MUTINY_JUNBEI_LEVEL
            and random.random() < MUTINY_CHANCE
        ):
            self.bump_dim(DIM_JUNBEI, -2.0)
            self.bump_dim(DIM_MINLI, -1.0)
            self.dynasty_hp = max(1.0, self.dynasty_hp - 1.0)
            self._append_finance_event(
            fl.mutiny_text(),
            notable=True,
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
            fl.relief_text(),
        )

    # —— 矿监税使 ——

    def _finance_mine_tax(self):
        """矿监税使：库竭而权宦用事，中使四出开矿征税——国库稍纾，四海骚然。

        帝性好货者，中官之请易从（触发率上浮）。
        """
        zhangyin = self.get_eunuch_post_holder(POST_ZHANGYIN)
        quanhuang = (
            zhangyin is not None and zhangyin.is_alive and not zhangyin.retired
            and (zhangyin.ability >= 5 or self.emperor_ab <= 4)
        )
        if not self.mine_tax_active:
            chance = 0.35 + (0.15 if "好货" in self.emperor_traits() else 0.0)
            if (
                self.treasury < MINE_TAX_TREASURY_LEVEL
                and quanhuang
                and random.random() < chance
            ):
                self.mine_tax_active = True
                self.mine_tax_year = self.year
                self._append_finance_event(
            fl.mine_tax_start_text(),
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
            fl.mine_tax_stop_text(),
            notable=True,
        )

    def charge_war_cost(self, amount):
        """边警剿饷等临时军费（foreign/rebellion 调用，年度收尾时入账）。"""
        self._war_cost_this_year = getattr(self, "_war_cost_this_year", 0.0) + float(amount)

    # —— 纪事 ——

    def _append_finance_event(self, text, notable=False):
        time_str = self.era_time_now()
        entry = {
            "time": time_str,
            "emperor": self.emperor_zunhao or self.emperor or "",
            "emperor_id": self.emperor_id,
            "event": text,
        }
        if notable:
            self.event_happened.append(entry)
