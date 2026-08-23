# -*- coding: utf-8 -*-
"""外患：草原兴衰、入寇边衅、倭警与朝贡。

明制风味：北虏世为边患——诸部离散则互市相安，雄桀一统则饮马河墙；
武备修则却之塞外，边备弛则蹂躏畿辅。海上有倭，中衰之世剽掠商旅。
国势盛则诸蕃朝贡络绎，国势衰则羽书旁午。若边备尽弛、虏势方张而
国运又蹇，竟有「胡骑破关」之局——王朝不止一种死法（亡国缘由见
dynasty_logic._dynasty_collapse）。
"""
import random

from dynasty.mixins.dimensions import DIM_JUNBEI, DIM_MINLI
from dynasty.mixins.military import POST_ZONGBING

# 草原兵势（0–100）
STEPPE_UNIFY_CHANCE = 0.025          # 诸部离散时，逐年一统之机
STEPPE_UNIFY_STRENGTH = 60.0         # 一统后兵势起点
STEPPE_UNIFY_NOT_BEFORE = 40         # 开国仓卒，草原未暇远谋
STEPPE_RAID_BASE = 0.05              # 入寇基础概率（随虏势增、随武备减）
STEPPE_BREACH_STRENGTH = 85.0        # 虏势至此而有饮马中原之志
STEPPE_BREACH_JUNBEI = 25.0          # 且边备崩颓至此
STEPPE_BREACH_HP_MAX = 25            # 且国运蹇促至此，方有破关之危
STEPPE_BREACH_CHANCE = 0.08

# 倭警
WOKOU_FIRST_YEAR = 60                # 承平日久，海防浸弛，倭患渐起
WOKOU_JUNBEI_LEVEL = 45.0            # 武备耗敝至此，倭警易动
WOKOU_PACIFY_LEVEL = 60.0            # 武备复修至此，倭患可平

# 和亲（公主联虏）：虏势方张而边备不修，朝乃议和亲以纾边患
HEQIN_MIN_STRENGTH = 55.0            # 虏势至此，方有请婚之望
HEQIN_COOLDOWN = 15                  # 两次和亲最小间隔（年）
HEQIN_CHANCE = 0.25
HEQIN_RAID_RELIEF = 0.05             # 和亲在约：入寇概率之减
HEQIN_ANNUAL_TRIBUTE = 30.0          # 岁币（万两/年，入当年度支）
HEQIN_STRENGTH_RELIEF = 12.0         # 尚主之后，虏势稍戢

# 草原部姓（虚构架空，不系于一代）：可汗名号 = 部姓 + 名
STEPPE_CLANS = ["拓跋", "宇文", "慕容", "贺兰", "库莫", "柔然", "铁勒"]
STEPPE_GIVEN = [
    "曷萨", "骨力", "默啜", "婆闺", "磨延", "吐迷", "拔野", "同罗",
    "悉诺", "达曼", "啜罗", "颉利", "俟斤", "莫贺",
]


class ForeignMixin:
    """外患年度演化：草原一统/离散、入寇攻防、倭警消长、朝贡 flavor。"""

    def gamemin_foreign(self):
        if not self.ongame and self.dynasty_die:
            return
        self._steppe_yearly()
        self._heqin_check()
        self._steppe_raid_check()
        self._steppe_breach_check()
        self._wokou_yearly()
        self._tributary_flavor()

    def heqin_active(self):
        """和亲之约是否在（约系于可汗其人：可汗亡则约绝）。"""
        return bool(
            self.steppe_khan
            and self.steppe_heqin_khan == self.steppe_khan
        )

    # —— 草原 ——

    def _steppe_yearly(self):
        """草原消长：衰世则诸部坐大，盛世则离散互攻。"""
        if self.steppe_khan:
            # 和亲岁币：约在则年年输币（入当年度支）
            if self.heqin_active():
                self.charge_war_cost(HEQIN_ANNUAL_TRIBUTE)
            self.steppe_strength += random.uniform(-2.0, 2.5)
            if self.dynasty_hp < 40.0:
                self.steppe_strength += 1.5      # 中国多故，虏得并力
            if self.steppe_strength < 20.0:
                # 可汗之政衰，诸部复离散
                heqin_broken = self.heqin_active()
                self._append_foreign_event(
                    f"草原诸部叛{self.steppe_khan}，可汗为部人所杀，"
                    f"塞外复分为诸部，互市如故。",
                )
                if heqin_broken:
                    self.record_person_event(
                        f"可汗{self.steppe_khan}为部人所杀，和亲之约遂绝，"
                        f"所尚公主不知所终，闻者哀之。",
                        subject=self.steppe_heqin_khan,
                        subject_role="可汗",
                    )
                self.steppe_khan = ""
                self.steppe_heqin_khan = ""
                self.steppe_strength = max(15.0, self.steppe_strength)
                self.steppe_unify_not_before = self.year + 20
                return
        else:
            self.steppe_strength += random.uniform(-1.0, 1.5)
            if (
                self.year >= self.steppe_unify_not_before
                and random.random() < STEPPE_UNIFY_CHANCE
            ):
                self.steppe_khan = self._roll_steppe_khan()
                # 新可汗不承前约
                self.steppe_heqin_khan = ""
                self.steppe_strength = max(STEPPE_UNIFY_STRENGTH, self.steppe_strength + 25.0)
                self._append_foreign_event(
                    f"草原雄桀{self.steppe_khan}并吞诸部，自立为可汗，"
                    f"控弦之士数十万，边郡告警。",
                    notable=True,
                )
        self.steppe_strength = max(10.0, min(100.0, self.steppe_strength))

    # —— 和亲 ——

    def _heqin_check(self):
        """和亲之议：虏势方张、边备不修或库竭，乃以公主联虏。

        和亲之后：虏势稍戢、入寇概率递减，而岁币年年输纳（见
        _steppe_yearly）；约系于可汗其人，可汗亡则约绝。
        帝女亲者先（不得已而用宗女——宗女亦封公主下嫁）。
        """
        if not self.steppe_khan or self.heqin_active():
            return
        if self.steppe_strength < HEQIN_MIN_STRENGTH:
            return
        # 边备修明、库藏充盈，则无和亲之理（二者皆裕方拒婚）
        if self.get_dim(DIM_JUNBEI) > 55.0 and self.treasury > 800.0:
            return
        if self.year - getattr(self, "heqin_last_year", 0) < HEQIN_COOLDOWN:
            return
        princess = self.find_marriageable_princess(12, 28)
        if princess is None:
            return
        if random.random() >= HEQIN_CHANCE:
            return

        is_imperial = princess.female_rank == 1
        princess.married = self.steppe_khan
        self.steppe_heqin_khan = self.steppe_khan
        self.steppe_heqin_year = self.year
        self.heqin_last_year = self.year
        self.steppe_strength = max(
            20.0, self.steppe_strength - HEQIN_STRENGTH_RELIEF,
        )
        self.record_person_event(
            (f"虏势方张，边备不修，朝议和亲：以公主{princess.name}" if is_imperial
             else f"虏势方张，边备不修，朝议和亲：以宗女{princess.name}封公主")
            + f"妻可汗{self.steppe_khan}，岁币银帛有数，边烽稍息。",
            subject=princess.name,
            subject_role="和亲公主",
        )

    def _roll_steppe_khan(self):
        return random.choice(STEPPE_CLANS) + random.choice(STEPPE_GIVEN)

    def _steppe_raid_check(self):
        """入寇：虏势愈张、边备愈弛则愈频；胜负系于武备与边将。"""
        chance = STEPPE_RAID_BASE + self.steppe_strength / 400.0 - self.get_dim(DIM_JUNBEI) / 500.0
        if self.steppe_khan:
            chance += 0.03
        if self.heqin_active():
            chance -= HEQIN_RAID_RELIEF     # 和亲在约，边烽稍息
        if random.random() >= max(0.02, chance):
            return
        junbei = self.get_dim(DIM_JUNBEI)
        general = self._best_zongbing()
        general_ab = general.ability if general is not None else 3
        if junbei >= 55.0 and random.random() < 0.45 + general_ab * 0.04:
            # 边备修明，御之于墙外
            self.bump_dim(DIM_JUNBEI, 1.5)
            self.charge_war_cost(20.0)
            if general is not None:
                general.merit += 2
            self.dynasty_hp = min(100.0, self.dynasty_hp + 1.0)
            self._append_foreign_event(
                (f"{self.steppe_khan}遣骑犯边，" if self.steppe_khan else "虏骑犯边，")
                + "守将坚壁清野，纵奇兵邀击，斩获甚众，虏遁去，边人安堵。",
            )
            return
        if junbei < 35.0 and self.steppe_strength > 60.0 and random.random() < 0.45:
            # 大举入犯
            self.charge_war_cost(80.0)
            self.bump_dim(DIM_JUNBEI, -4.0)
            self.bump_dim(DIM_MINLI, -3.0)
            self.dynasty_hp = max(1.0, self.dynasty_hp - 4.0)
            if general is not None:
                general.merit -= 2
            extra = ""
            if self.emperor_ab <= 4 and random.random() < 0.15:
                extra = "警闻于朝，京师戒严，议者争言南迁，人心汹汹。"
                self.dynasty_hp = max(1.0, self.dynasty_hp - 2.0)
            self._append_foreign_event(
                (f"{self.steppe_khan}悉众大举入犯，" if self.steppe_khan else "虏悉众大举入犯，")
                + "连陷边堡，烽火彻于畿甸，掳掠人畜百万计而去。" + extra,
                notable=True,
            )
            return
        # 寻常钞掠
        self.charge_war_cost(30.0)
        self.bump_dim(DIM_JUNBEI, -1.5)
        self.bump_dim(DIM_MINLI, -1.5)
        self.treasury = max(0.0, self.treasury - 20.0)
        self._append_foreign_event(
            "虏骑零骑入钞边堡，驱掠人畜，官军逐之，不及而还。",
        )

    def _steppe_breach_check(self):
        """胡骑破关：虏势滔天、边备尽弛而国运蹇促，社稷倾覆（多样终局之一）。

        由 _steppe_raid_check 的大举分支之后逐年核验（此处独立成法，
        供攻防结算后调用）。
        """
        if (
            self.steppe_khan
            and self.steppe_strength >= STEPPE_BREACH_STRENGTH
            and self.get_dim(DIM_JUNBEI) <= STEPPE_BREACH_JUNBEI
            and self.dynasty_hp <= STEPPE_BREACH_HP_MAX
            and random.random() < STEPPE_BREACH_CHANCE
        ):
            self._append_foreign_event(
                f"{self.steppe_khan}悉控弦之士破关而南，边将望风奔溃，"
                f"胡骑长驱，京师陷，国祚遂终——史所谓「以边衅亡国」者。",
                notable=True,
            )
            self.dynasty_hp = 0.0
            self._dynasty_collapse("边衅")

    # —— 倭警 ——

    def _wokou_yearly(self):
        """倭警：承平日久海防浸弛则起，武备复修则平。"""
        if not self.wokou_active:
            if (
                self.year >= WOKOU_FIRST_YEAR
                and self.get_dim(DIM_JUNBEI) <= WOKOU_JUNBEI_LEVEL
                and random.random() < 0.06
            ):
                self.wokou_active = True
                self._append_foreign_event(
                    "海寇连樯犯沿海诸郡，所过焚掠，海道梗塞，商旅不行。",
                    notable=True,
                )
            return
        self.bump_dim(DIM_MINLI, -0.8)
        self.treasury = max(0.0, self.treasury - 15.0)
        if self.get_dim(DIM_JUNBEI) >= WOKOU_PACIFY_LEVEL and random.random() < 0.3:
            self.wokou_active = False
            general = self._best_zongbing()
            if general is not None:
                general.merit += 2
            self.dynasty_hp = min(100.0, self.dynasty_hp + 1.5)
            self._append_foreign_event(
                "官军大破海寇于海上，焚其舟舰，余党遁去，海道复通。",
                notable=True,
            )

    # —— 朝贡 ——

    def _tributary_flavor(self):
        """朝贡：国势盛则诸蕃来庭（纯 flavor，牵动国运甚微）。"""
        if self.dynasty_hp >= 70.0 and random.random() < 0.08:
            state_name = random.choice(self.tributary_names)
            self.dynasty_hp = min(100.0, self.dynasty_hp + 0.5)
            self._append_foreign_event(
                f"{state_name}遣使入贡方物，朝廷宴劳甚厚，还赐袭衣彩币，"
                f"诸蕃以次朝于阙下。",
            )

    # —— 武备联动 ——

    def _best_zongbing(self):
        """现任总兵中武略最著者（御虏之选）。"""
        best = None
        for (station, post, idx), mid in (self.military_posts or {}).items():
            if post != POST_ZONGBING or mid is None:
                continue
            w = self.get_military_by_id(mid)
            if w is None or not w.is_alive or w.retired:
                continue
            if best is None or w.ability > best.ability:
                best = w
        return best

    # —— 纪事 ——

    def _append_foreign_event(self, text, notable=False):
        time_str = self.d_time or (
            self.yearNumber + ("元年" if self.jinian == 1 else f"{self.jinian}年")
        )
        if notable:
            self.event_happened.append({
                "time": time_str,
                "emperor": self.emperor_zunhao or self.emperor or "",
                "emperor_id": self.emperor_id,
                "event": text,
            })
