# -*- coding: utf-8 -*-
"""后妃与外戚：册后、太后摄政、椒房之宠与外戚之祸。

明制风味：帝即位则册皇后、纳诸妃；皇后父兄例得推恩（承恩公之类，
虚衔不预朝政）。然主少国疑则太后临朝；主上暗弱则外戚浸盛——始则
请托宦寺，继则交通朝臣，终则威福自专。新君临朝，例簿录前朝外戚
第宅奴婢以裁抑之。后妃不单列实体入 people（男系世系之设），只存
名与势；外戚为虚衔人物，不入朝堂席位（不扰 26 职常满之不变量）。
"""
import random

from dynasty.mixins.dimensions import DIM_LIZHI

# 册后与妃嫔
CONSORT_COUNT_RANGE = (2, 4)
# 外戚推恩
WAIQI_TITLES = ["承恩公", "太安侯", "恩平伯"]
WAIQI_RELATIONS = ["皇后之父", "皇后之兄", "皇后之弟", "太后之侄"]
# 摄政与外戚之祸
DOWAGER_REGENCY_AGE = 16          # 帝未至此龄则太后临朝
WAIQI_POWER_UP = 6.0              # 主暗之岁外戚势涨
WAIQI_POWER_TYRANNY = 50.0        # 势至此而专政
WAIQI_YEARLY_DEATH = 0.03
# 帝德：幼帝教育与怠政堕落（数值见 emperor.py 调用）
TUTOR_AB_GOOD = 7


class HaremMixin:
    """后妃外戚年度演化：册后、摄政、外戚消长与新君清算。"""

    def gamemin_harem(self):
        if not self.ongame and self.dynasty_die:
            return
        self._harem_new_emperor_check()
        self._harem_dowager_regency()
        self._harem_waiqi_yearly()

    # —— 换代：册后与清算 ——

    def _harem_new_emperor_check(self):
        """新君临朝：册立皇后、纳诸妃、推恩外戚；或清算前朝外戚。

        首代（开国）亦经此册后：state 初始 harem_last_emperor_id=None，
        与 emperor_id 不相等即入此流程。
        """
        if self.harem_last_emperor_id == self.emperor_id:
            return
        self.harem_last_emperor_id = self.emperor_id

        # 清算前朝外戚：椒房之戚，换代则抑
        if self.waiqi and random.random() < 0.5:
            purged = [w for w in self.waiqi if w.get("alive")]
            for w in purged:
                w["alive"] = False
            if purged:
                self.bump_dim(DIM_LIZHI, 1.0)
                names = "、".join(w["name"] for w in purged[:2])
                self._append_harem_event(
                    f"新君临朝，簿录前朝外戚第宅奴婢，{names}等放归田里，"
                    f"中外称善。",
                )
        # 前朝皇后为太后（寿命不模拟：以低概率逐年崩逝）
        if self.empress_name:
            self.dowager_name = self.empress_name
            self.dowager_alive = True

        # 册后纳妃
        surname = self._harem_surname()
        self.empress_name = self.generate_full_name("F", surname=surname, use_zibei=False)
        self.emperor_empress[self.emperor_id] = self.empress_name
        self.consort_names = []
        for _ in range(random.randint(*CONSORT_COUNT_RANGE)):
            self.consort_names.append(
                self.generate_full_name("F", surname=self._harem_surname(), use_zibei=False)
            )
        # 推恩外戚：皇后父或兄一人，间或再及一人
        self.waiqi = []
        father_name = self.generate_minister_name_with_surname(surname)
        father = {
            "name": father_name,
            "relation": "皇后之父",
            "power": 10.0,
            "alive": True,
            "jue": WAIQI_TITLES[0],
        }
        self.waiqi.append(father)
        if random.random() < 0.4:
            brother_name = self.generate_minister_name_with_surname(surname)
            self.waiqi.append({
                "name": brother_name,
                "relation": random.choice(["皇后之兄", "皇后之弟"]),
                "power": 5.0,
                "alive": True,
                "jue": random.choice(WAIQI_TITLES[1:]),
            })
        self._append_harem_event(
            f"册{surname}氏为皇后，纳{'、'.join(self.consort_names[:2])}等为妃嫔，"
            f"推恩后族，封其父为{father['jue']}。",
        )

    def _harem_surname(self):
        """后妃姓氏：取自百家姓而与国姓相避。"""
        pool = [s for s in self.tang_surnames if s != self.emperor_firstname]
        return random.choice(pool) if pool else "张"

    def generate_minister_name_with_surname(self, surname):
        """外戚姓名：以后妃之姓冠之（父子同姓，见「外戚」之实）。"""
        name = self.generate_full_name("M", surname=surname, use_zibei=False)
        self.register_person_name(name)
        return name

    # —— 太后摄政 ——

    def harem_regency_active(self):
        """太后临朝之谓：帝幼而太后在。"""
        return self.dowager_alive and self.emperor_age < DOWAGER_REGENCY_AGE

    def _harem_dowager_regency(self):
        """太后摄政：主少国疑，政事决于宫闱。"""
        if self.dowager_alive and random.random() < 0.04:
            self.dowager_alive = False
            if self.dowager_name:
                self._append_harem_event(
                    f"皇太后{self.dowager_name}崩，上尊谥，罢朝如仪。",
                )
            self.dowager_name = ""
            return
        if not self.harem_regency_active():
            return
        self.bump_dim(DIM_LIZHI, -0.5)
        if random.random() < 0.06:
            self._append_harem_event(
                f"帝冲年践祚，太后{self.dowager_name}垂帘听政，"
                f"诏令皆出宫闱，外廷凛然。",
                notable=True,
            )

    # —— 外戚消长 ——

    def _harem_waiqi_yearly(self):
        """外戚之祸：主明则恩泽有节，主暗则势倾朝野。"""
        alive = [w for w in self.waiqi if w.get("alive")]
        for w in list(alive):
            if random.random() < WAIQI_YEARLY_DEATH:
                w["alive"] = False
        alive = [w for w in self.waiqi if w.get("alive")]
        if not alive:
            return
        if self.emperor_ab <= 4:
            for w in alive:
                w["power"] = min(100.0, w["power"] + WAIQI_POWER_UP + random.uniform(0, 3))
            tyrant = max(alive, key=lambda w: w["power"])
            if tyrant["power"] >= WAIQI_POWER_TYRANNY and random.random() < 0.35:
                self.bump_dim(DIM_LIZHI, -2.0)
                self.dynasty_hp = max(1.0, self.dynasty_hp - 1.0)
                self._append_harem_event(
                    f"外戚{tyrant['name']}（{tyrant['relation']}）交通中官，"
                    f"请托公行，威福自专，朝士侧目。",
                    notable=True,
                )
        else:
            # 主明则恩礼有加而无权
            for w in alive:
                w["power"] = max(0.0, w["power"] - 3.0)

    # —— 展示辅助 ——

    def harem_summary_text(self):
        """今上后妃一行字（界面小字）：皇后 · 太后（若摄政）· 外戚之势。"""
        parts = []
        if self.empress_name:
            parts.append(f"皇后{self.empress_name}")
        if self.harem_regency_active() and self.dowager_name:
            parts.append(f"太后{self.dowager_name}垂帘")
        alive = [w for w in self.waiqi if w.get("alive")]
        if alive:
            top = max(alive, key=lambda w: w["power"])
            grade = "谨厚" if top["power"] < 30 else ("渐盛" if top["power"] < 60 else "骄横")
            parts.append(f"外戚{top['name']}势{grade}")
        return "　·　".join(parts)

    def _append_harem_event(self, text, notable=False):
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
