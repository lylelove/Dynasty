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
from dynasty import flavor as fl

# 册后与妃嫔
CONSORT_COUNT_RANGE = (2, 4)
# 宠衰：每年妃嫔之宠随机消长（±6 之内）；皇子之母另有加宠（见 family.py）
CONSORT_FAVOR_DRIFT = 6.0
# 晋位之宠槛：宠冠六宫而位号犹卑者，礼官或请进位（岁抽）
CONSORT_PROMOTE_FAVOR = 78.0
CONSORT_PROMOTE_CHANCE = 0.12
# 宫闱妒争 / 失宠之笔（岁抽，纯风味）
CONSORT_RIVALRY_CHANCE = 0.03
CONSORT_COOL_CHANCE = 0.03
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
        self._harem_consort_yearly()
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
        # 旧档可能漏登后妃或其他可见人名；只在正式采用新后妃前补入
        # 现有登记，不改写、合并旧记录，也不在取名查询时自动登记。
        self._register_harem_name_context()
        # 前朝皇后为太后（寿命不模拟：以低概率逐年崩逝）
        if self.empress_name:
            self.dowager_name = self.empress_name
            self.dowager_alive = True

        # 册后纳妃
        surname = self._harem_surname()
        self.empress_name = self.generate_full_name("F", surname=surname, use_zibei=False)
        self.register_person_name(self.empress_name)
        self.emperor_empress[self.emperor_id] = self.empress_name
        self.consorts = self._roll_new_consorts()
        self.consort_names = [c["name"] for c in self.consorts]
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
            fl.harem_invest_text(
                surname,
                [fl.consort_title_display(c) for c in self.consorts],
                father["jue"],
            ),
        )

    def _harem_surname(self):
        """后妃姓氏：取自百家姓而与国姓相避。"""
        pool = [s for s in self.tang_surnames if s != self.emperor_firstname]
        return random.choice(pool) if pool else "张"

    # —— 妃嫔位号与宠衰 ——

    def _register_harem_name_context(self):
        """为即将确认的后妃避让现存姓名，复用既有登记而不建立另一份身份账。"""
        for attr in ("emperor", "empress_name", "dowager_name"):
            self.register_person_name(getattr(self, attr, ""))
        for name in (getattr(self, "consort_names", None) or []):
            self.register_person_name(name)
        for name in (getattr(self, "emperor_empress", None) or {}).values():
            self.register_person_name(name)
        for attr in ("people", "ministers", "local_officials", "military_officials",
                     "eunuchs", "scholars", "consorts", "waiqi"):
            for person in (getattr(self, attr, None) or []):
                name = person.get("name", "") if isinstance(person, dict) else person.name
                self.register_person_name(name)
                if attr == "people":
                    self.register_person_name(getattr(person, "mother_name", ""))

    def _roll_new_consorts(self):
        """新君纳妃：位号自池中取不相重者，宠遇各掷（30–70 之中平）。"""
        self._register_harem_name_context()
        titles = random.sample(
            fl.CONSORT_TITLE_POOL,
            min(random.randint(*CONSORT_COUNT_RANGE), len(fl.CONSORT_TITLE_POOL)),
        )
        consorts = []
        for title in titles:
            surname = self._harem_surname()
            name = self.generate_full_name("F", surname=surname, use_zibei=False)
            # generate_full_name 只查询姓名登记；确认纳妃后立即登记，令本
            # 批后妃彼此及皇后、已有可见人物避让。
            self.register_person_name(name)
            consorts.append({
                "name": name,
                "surname": surname,
                "title": title,
                "favor": 30.0 + random.random() * 40.0,
            })
        return consorts

    @staticmethod
    def _consort_rank_index(consort):
        """位号之序：池中位次（小者尊）；失据者居末。"""
        title = consort.get("title", "")
        return fl.CONSORT_TITLE_POOL.index(title) if title in fl.CONSORT_TITLE_POOL \
            else len(fl.CONSORT_TITLE_POOL)

    def _promote_consort(self, c, birth=False, *, child_gender="M"):
        """晋位：取在位妃嫔未占而更尊者授之；无位可进则不动。"""
        taken = {x["title"] for x in self.consorts if x is not c}
        better = [
            t for t in fl.CONSORT_TITLE_POOL
            if t not in taken
            and fl.CONSORT_TITLE_POOL.index(t) < self._consort_rank_index(c)
        ]
        if not better:
            return False
        new_title = better[0]
        old_title = c["title"]
        c["title"] = new_title
        self._append_harem_event(
            fl.consort_birth_promote_text(
                c["name"], new_title, child_gender=child_gender,
            )
            if birth else
            fl.consort_promote_text(c["name"], old_title, new_title),
            notable=birth,
        )
        return True

    def _harem_mother_boost(self, mother_name, *, consort=None, child_gender="M"):
        """皇嗣既生，其母加宠；性别只供晋位文案，不改变加宠与晋位条件。"""
        if not mother_name:
            return
        consorts = getattr(self, "consorts", None) or []
        if consort is not None:
            # 生育入口传递本次实际抽中的字典对象；必须按对象身份确认，
            # 避免同名后妃被错误归给列表首项。
            matches = [c for c in consorts if c is consort and c.get("name") == mother_name]
        else:
            # 兼容旧调用方的姓名接口。姓名唯一时仍按旧行为处理；旧档
            # 同名且没有对象证据时不猜测、不偏奖第一人。
            matches = [c for c in consorts if c.get("name") == mother_name]
        if len(matches) != 1:
            return
        c = matches[0]
        c["favor"] = min(100.0, c["favor"] + 18.0)
        if c["favor"] >= CONSORT_PROMOTE_FAVOR:
            self._promote_consort(c, birth=True, child_gender=child_gender)

    def _harem_consort_yearly(self):
        """宫闱年度：宠衰消长、晋位、妒争与失宠之笔（皆风味，轻牵吏治之评）。"""
        if not self.consorts:
            return
        for c in self.consorts:
            c["favor"] = max(0.0, min(
                100.0, c["favor"] + random.uniform(-CONSORT_FAVOR_DRIFT, CONSORT_FAVOR_DRIFT)
            ))
        # 晋位：宠冠六宫而位号犹卑者，岁抽进位
        top = max(self.consorts, key=lambda c: c["favor"])
        if (
            top["favor"] >= CONSORT_PROMOTE_FAVOR
            and self._consort_rank_index(top) > 0
            and random.random() < CONSORT_PROMOTE_CHANCE
        ):
            self._promote_consort(top)
        # 妒争：宠势相近者偶相倾轧（纯风味）
        if len(self.consorts) >= 2 and random.random() < CONSORT_RIVALRY_CHANCE:
            a, b = random.sample(self.consorts, 2)
            self._append_harem_event(fl.consort_rivalry_text(
                a["title"], a["name"], b["title"], b["name"],
            ))
        # 失宠：宠衰者屏居别宫，偶书一笔
        if random.random() < CONSORT_COOL_CHANCE:
            low = min(self.consorts, key=lambda c: c["favor"])
            if low["favor"] < 30.0:
                self._append_harem_event(fl.consort_cool_text(low["name"], low["title"]))

    def rebuild_consorts_from_names(self):
        """旧档补建：无名号账而妃嫔名单在者，按名单补立（宠遇中平）。"""
        if self.consorts or not getattr(self, "consort_names", None):
            return
        titles = random.sample(
            fl.CONSORT_TITLE_POOL, min(len(self.consort_names), len(fl.CONSORT_TITLE_POOL))
        )
        self.consorts = [
            {
                "name": name,
                "surname": self.infer_surname_from_name(name),
                "title": titles[i],
                "favor": 50.0,
            }
            for i, name in enumerate(self.consort_names)
        ]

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
            fl.dowager_death_text(self.dowager_name),
        )
            self.dowager_name = ""
            return
        if not self.harem_regency_active():
            return
        self._record_current_emperor_regency()
        self.bump_dim(DIM_LIZHI, -0.5)
        if random.random() < 0.06:
            self._append_harem_event(
            fl.regency_text(self.dowager_name),
            notable=True,
        )

    def _record_current_emperor_regency(self):
        """把本年度实际生效的太后摄政记在当前皇帝的人物档案上。

        教育在二十岁才结算，届时即时年龄已不再满足摄政门槛；因此这里只在
        年度后宫流程确认 ``harem_regency_active()`` 后记账。人物对象会随正常
        存档保存，换代时 ``current_emperor_pid`` 改变也不会把旧帝经历带给新帝。
        缺少或类型异常的旧字段不猜测补史，教育端会按无已证摄政处理。
        """
        pid = getattr(self, "current_emperor_pid", None)
        emp = self.get_person_by_id(pid) if pid is not None else None
        if emp is None:
            return
        history = getattr(emp, "regency_history", None)
        if history is None:
            history = []
        if not isinstance(history, list):
            return
        year = getattr(self, "year", None)
        if type(year) is not int:
            return
        if year not in history:
            history.append(year)
        emp.regency_history = history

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
            fl.waiqi_tyrant_text(tyrant['name'], tyrant['relation']),
            notable=True,
        )
        else:
            # 主明则恩礼有加而无权
            for w in alive:
                w["power"] = max(0.0, w["power"] - 3.0)

    # —— 展示辅助 ——

    def harem_panel_texts(self):
        """椒房小面板五格文案：中宫 / 妃嫔 / 太后 / 皇嗣 / 外戚。"""
        sons = daughters = 0
        emp = (
            self.get_person_by_id(self.current_emperor_pid)
            if getattr(self, "current_emperor_pid", None) else None
        )
        if emp is not None:
            for cid in emp.children:
                c = self.get_person_by_id(cid)
                if c is None or not c.is_alive:
                    continue
                if c.gender == "M":
                    sons += 1
                else:
                    daughters += 1
        if self.dowager_alive and self.dowager_name:
            dowager = f"{self.dowager_name}（{fl.dowager_status_text(self.harem_regency_active())}）"
        else:
            dowager = "—"
        alive = [w for w in self.waiqi if w.get("alive")]
        if alive:
            top = max(alive, key=lambda w: w["power"])
            waiqi = f"{top['name']}（势{fl.waiqi_power_grade(top['power'])}）"
        else:
            waiqi = "—"
        heirs = f"皇子{sons} · 皇女{daughters}" if (sons or daughters) else "—"
        return (
            self.empress_name or "—",
            fl.consorts_panel_text(getattr(self, "consorts", None)),
            dowager,
            heirs,
            waiqi,
        )

    def _append_harem_event(self, text, notable=False):
        """已生成的宫闱生命周期均入编年；保留 notable 以兼容显著事件调用。

        宫闱没有独立的重要性消费者，不以此参数丢弃普通纪事，也不改变
        其他系统的要事过滤或事件表既有的文案分类。
        """
        time_str = self.era_time_now()
        self.event_happened.append({
            "time": time_str,
            "year": self.year,
            "emperor": self.emperor_zunhao or self.emperor or "",
            "emperor_id": self.emperor_id,
            "event": text,
        })
