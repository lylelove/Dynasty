# -*- coding: utf-8 -*-
"""皇帝年岁与驾崩、庙号谥号史评、年号纪年、新君登基。"""
import math
import random
from dynasty import flavor as fl
from dynasty.models import Person, roll_ability, roll_death_age


class EmperorMixin:
    """皇帝年岁与驾崩、庙号谥号史评、年号纪年、新君登基。"""

    # 危局求言诏之槛：国运低至此而未下诏者，诏求直言（一帝至多一诏）
    QIUYAN_HP_LEVEL = 35.0

    # 性习之笔：宫中岁时之事（纯风味，不动国运；每年至多一笺）
    TRAIT_EVENT_POOL = {
        "好神仙": (0.05, [
            "帝于禁中建醮，斋居累月，不御正殿。",
            "方士献丹方，帝试服之，觉燥热，太医谏止。",
        ]),
        "喜营造": (0.04, [
            "诏缮西苑亭馆，奇石珍禽列于苑中，糜费甚众。",
        ]),
        "精骑射": (0.04, [
            "帝亲御弓矢，校猎于近郊，赐从官帛有差。",
            "帝大阅京营于教场，甲仗鲜明，士马精整。",
        ]),
        "工诗善书": (0.03, [
            "帝御制诗文，颁赐馆阁诸臣，竞相传写。",
        ]),
        "恭俭": (0.03, [
            "帝减膳撤乐，罢岁例采办，宫中用度十减五六。",
        ]),
        "猜忌": (0.03, [
            "帝以小过谴左右，杖内侍于廷，宫中惴惴不敢言。",
        ]),
    }

    def start_new_emperor_nianhao_history(self):
        self.current_emperor_nianhao_history = [{
            "nianhao": self.yearNumber,
            "years": 0
        }]

    def record_current_year_for_nianhao(self):
        if not self.current_emperor_nianhao_history:
            self.start_new_emperor_nianhao_history()

        current = self.current_emperor_nianhao_history[-1]
        if current["nianhao"] != self.yearNumber:
            self.current_emperor_nianhao_history.append({
                "nianhao": self.yearNumber,
                "years": 0
            })
            current = self.current_emperor_nianhao_history[-1]

        current["years"] += 1

    def begin_next_nianhao_segment(self):
        if self.current_emperor_nianhao_history and self.current_emperor_nianhao_history[-1]["nianhao"] == self.yearNumber:
            return
        self.current_emperor_nianhao_history.append({
            "nianhao": self.yearNumber,
            "years": 0
        })

    def build_nianhao_summary(self, nianhao_history):
        if not nianhao_history:
            return ""
        parts = []
        for item in nianhao_history:
            years = item.get("years", 0)
            label = item.get("nianhao", "")
            if years <= 0:
                continue
            parts.append(f"{label}{years}年")
        return "、".join(parts)

    def emperor_traits(self):
        """今上性习标签列表（机制轻挂钩取用：矿税/怠政/营建名等）。"""
        pid = getattr(self, "current_emperor_pid", None)
        emp = self.get_person_by_id(pid) if pid else None
        return list(getattr(emp, "traits", None) or []) if emp else []

    def gamemin_emperor(self):
        if self.dynasty_hp > 0:
            # 危局求言诏：先于岁序之动（见 _qiuyan_check）
            self._qiuyan_check()
            if self.emperor_hp > 0:
                self.emperor_age += 1
                self.jinian += 1
                self.emperor_hp -= 1

                # Sync emperor's age with Person object
                emp_person = self.get_person_by_id(self.current_emperor_pid)
                if emp_person:
                    emp_person.age = self.emperor_age
                    emp_person.hp = self.emperor_hp

                # 帝德消长：幼帝教育（亲政结算）与怠政堕落
                self._emperor_growth_and_decadence()
                # 性习之笔：宫中岁时之事（纯风味）
                self._emperor_trait_events()

            if self.emperor_hp <= 0:
                # Mark person as dead
                emp_person = self.get_person_by_id(self.current_emperor_pid)
                if emp_person:
                    emp_person.hp = 0
                    emp_person.is_alive = False
                    emp_person.death_year = self.year

                if self.ongame:
                    # 先穷尽原有继承与遗腹子兜底，实际绝嗣的末帝不得营陵。
                    # 不能仅以此刻无现存男嗣判绝，否则会误伤遗腹子续统。
                    succ_id = self.find_successor()
                    if succ_id is None and self.emperor_age >= 14:
                        succ_id = self.spawn_posthumous_heir(emp_person)

                    self.gamemin_shihao(bury=succ_id is not None)
                    if emp_person:
                        emp_person.shihao = self.shihao
                        emp_person.miaohao = self.miaohao

                    # 有嗣续统方营陵；本次死亡即绝嗣者沿用亡国无所葬口径。
                    if succ_id is not None:
                        self.treasury = max(0.0, getattr(self, "treasury", 0.0) - 20.0)

                    # 帝崩纪事与「史臣曰」：编年骨架至此不再缺页
                    # （亡国破京另有终笔，不于此重复）
                    self.event_happened.append({
                        "time": self.era_time_now(),
                        "emperor": self.emperor_zunhao or self.emperor or "",
                        "emperor_id": self.emperor_id,
                        "event": fl.emperor_death_text(
                            self.emperor_age, self.miaohao, self.shihao,
                            ling=getattr(self, "_current_ling", ""),
                        ),
                    })
                    shichen = getattr(self, "_last_shichen", "")
                    if shichen:
                        self.event_happened.append({
                            "time": self.era_time_now(),
                            "emperor": self.emperor_zunhao or self.emperor or "",
                            "emperor_id": self.emperor_id,
                            "event": shichen,
                        })

                    self.emperor_die = True
                    self.gamemin_emperor_change()
                    self.emperor_hp = 0

                    if succ_id is None:
                        # No successor found, dynasty ends
                        # 上方 gamemin_emperor_change() 已记录末帝，此处不可再记，否则重复
                        self._dynasty_collapse("绝嗣")
                    else:
                        # If the successor had a title, reclaim it so it can be used again
                        succ = self.get_person_by_id(succ_id)
                        if succ and succ.has_title and succ.title_name:
                            self.available_title_pools.setdefault(succ.title_rank, []).append(succ.title_name)
                            succ.has_title = False

                        self.next_emperor_pid = succ_id
                else:
                    self.emperor_hp = 0
                    self.emperor_die = True

    def _emperor_growth_and_decadence(self):
        """帝德消长（年度，帝在位时）：

        - 幼帝教育：冲年践祚者，二十岁亲政时按帝师贤庸与摄政之局
          结算治国手腕（±1～2）， synced 回 Person；
        - 怠政堕落：声色滑块长期高位者渐生倦政，能力递堕、深居禁中
          （emperor_reclusive：权宦、外戚诸系统察之）。
        """
        if getattr(self, "minor_accession", False) and not getattr(self, "education_done", True):
            if self.emperor_age >= 20:
                self._settle_emperor_education()
        self._emperor_decadence_check()

    def _settle_emperor_education(self):
        """亲政结算：帝师（翰林出身的掌院学士/詹事）贤则圣学缉熙，
        师儒寂寥而宫闱用事则暗弱如故。性习「好学」者进益更笃。"""
        self.education_done = True
        tutor = self._pick_emperor_tutor()
        # 摄政是幼年在位期间已经发生过的事实，而不是冠礼时的即时宫闱状态。
        # 该账挂在今上 Person 上，因而不会随 current_emperor_pid 换代串给下一帝；
        # 旧档没有此字段时保守视为没有已证摄政，不以年龄或太后曾在推断。
        emp_person = self.get_person_by_id(self.current_emperor_pid)
        regency_history = getattr(emp_person, "regency_history", None) if emp_person else None
        regency = isinstance(regency_history, list) and bool(regency_history)
        delta = 0
        if tutor is not None and tutor.ability >= 7:
            delta = random.choice((1, 1, 2))
            note = f"帝之春宫旧学，得{tutor.name}辅导有法"
        elif tutor is not None and tutor.ability <= 3:
            delta = -1
            note = f"师傅{tutor.name}学殖荒陋，讲幄徒具文"
        elif regency:
            delta = -1
            note = "冲年践祚，政在宫闱，典学之日甚少"
        else:
            delta = 0
            note = "师儒之臣无所表见，圣学平平"
        if "好学" in self.emperor_traits() and delta >= 0:
            delta = min(delta + 1, 2)
        if delta:
            self._adjust_emperor_ability(delta)
        tutor_txt = f"，{note}" if delta or tutor is not None else ""
        self.event_happened.append({
            "time": self.era_time_now(),
            "emperor": self.emperor_zunhao or self.emperor or "",
            "emperor_id": self.emperor_id,
            "event": f"帝冠礼亲政，始揽万机{tutor_txt}。",
        })

    def _pick_emperor_tutor(self):
        """帝师之选：现任掌院学士或詹事（詹事府职辅导东宫，翰林储相之地）。"""
        from dynasty.mixins.court import POST_HANLIN, POST_ZHANSHI
        candidates = []
        for post in (POST_HANLIN, POST_ZHANSHI):
            m = self.get_post_holder(post) if hasattr(self, "get_post_holder") else None
            if m is not None and m.is_alive and not m.retired:
                candidates.append(m)
        if not candidates:
            return None
        return max(candidates, key=lambda m: m.ability)

    def _emperor_decadence_check(self):
        """怠政堕落：声色高位相寻，则倦于政、深居禁中；勤政复起则稍振。

        性习「耽于逸乐」者视同声色更进一等（阈值下移十格）。
        """
        eff_amuse = self.amuse + (10 if "耽于逸乐" in self.emperor_traits() else 0)
        if eff_amuse >= 70:
            self.reclusion_years = getattr(self, "reclusion_years", 0) + 1
        elif eff_amuse <= 50:
            self.reclusion_years = max(0, getattr(self, "reclusion_years", 0) - 1)
            self.emperor_reclusive = False
        if self.reclusion_years >= 5:
            self.emperor_reclusive = True
            if random.random() < 0.20:
                self._adjust_emperor_ability(-1)
                self.event_happened.append({
                    "time": self.era_time_now(),
                    "emperor": self.emperor_zunhao or self.emperor or "",
                    "emperor_id": self.emperor_id,
                    "event": "帝倦于政，深居禁中，章奏多留中不下，左右近习用事。",
                })

    def _emperor_trait_events(self):
        """性习之笔：性习所至，宫中岁时之事（纯风味，不动国运；
        每年至多一笺，免与编年正笔相乱）。"""
        traits = self.emperor_traits()
        for t in traits:
            entry = self.TRAIT_EVENT_POOL.get(t)
            if not entry:
                continue
            chance, texts = entry
            if random.random() < chance:
                self._append_emperor_event(random.choice(texts))
                return

    def _qiuyan_check(self):
        """求言诏：国运濒危（QIUYAN_HP_LEVEL 之下）而本帝未下诏者，
        下诏求直言（一帝至多一诏；言路既开，人情稍安）。"""
        if self.dynasty_die or self.dynasty_hp > self.QIUYAN_HP_LEVEL:
            return
        if getattr(self, "_qiuyan_emperor_id", None) == self.emperor_id:
            return
        self._qiuyan_emperor_id = self.emperor_id
        self.dynasty_hp = min(100.0, self.dynasty_hp + 1.0)
        self._append_emperor_event(fl.qiuyan_edict_text())

    def _append_emperor_event(self, text):
        """宫中纪事：结构与帝崩纪事一致，流入纪事表。"""
        self.event_happened.append({
            "time": self.era_time_now(),
            "emperor": self.emperor_zunhao or self.emperor or "",
            "emperor_id": self.emperor_id,
            "event": text,
        })

    def _assign_mausoleum(self):
        """营建山陵：择未用陵名赐之（一朝不重）；亡国之君无所葬。"""
        if self.dynasty_die:
            return ""
        used = {row.get("ling") for row in (self.listjson or []) if row.get("ling")}
        return fl.assign_mausoleum(used)

    def _adjust_emperor_ability(self, delta):
        """调整今上治国手腕（1–9），并同步回 Person 档案。"""
        new_ab = max(1, min(9, self.emperor_ab + delta))
        if new_ab == self.emperor_ab:
            return
        self.emperor_ab = new_ab
        emp_person = self.get_person_by_id(self.current_emperor_pid)
        if emp_person:
            emp_person.ability = new_ab

    def track_reign_dynasty_fortune(self):
        """逐年记录本帝在位期间国运峰值与谷值。"""
        hp = self.dynasty_hp
        if not hasattr(self, "reign_peak_dynasty_hp"):
            self.reign_peak_dynasty_hp = hp
            self.reign_trough_dynasty_hp = hp
            return
        if hp > self.reign_peak_dynasty_hp:
            self.reign_peak_dynasty_hp = hp
        if hp < self.reign_trough_dynasty_hp:
            self.reign_trough_dynasty_hp = hp

    def reset_reign_fortune_tracking(self, dynasty_hp=None):
        """新君登基时重置在位国运轨迹。"""
        hp = self.dynasty_hp if dynasty_hp is None else dynasty_hp
        self.initial_dynasty_hp = hp
        self.reign_peak_dynasty_hp = hp
        self.reign_trough_dynasty_hp = hp
        self._reign_mingjun_floor_used = False

    def _reign_years(self):
        history = self.current_emperor_nianhao_history or []
        return sum(item.get("years", 0) for item in history)

    def evaluate_reign_merit(self):
        """
        按整个在位期间的功绩评定：国运轨迹 + 在位年数 + 治国手腕。
        返回 merit 分（越高越贤明）与标签集合。
        """
        start = getattr(self, "initial_dynasty_hp", self.dynasty_hp)
        end = self.dynasty_hp
        peak = getattr(self, "reign_peak_dynasty_hp", max(start, end))
        trough = getattr(self, "reign_trough_dynasty_hp", min(start, end))
        net = end - start
        swing_up = peak - start
        swing_down = start - trough
        reign_years = self._reign_years()
        ab = self.emperor_ab
        dynasty_fallen = end <= 0 or self.dynasty_die

        # —— 国运净变（在位终局）——
        merit = net / 4.0

        # —— 轨迹：中兴（低开高走/曾大幅回升）与崩坏（高开低走/深谷）——
        if net >= 12 or (start <= 45 and end >= start + 15):
            merit += 4.0
        elif net >= 6:
            merit += 2.0
        if swing_up >= 20 and net > 0:
            merit += 2.5
        if swing_down >= 25 and net < 0:
            merit -= 3.0
        if swing_down >= 40:
            merit -= 2.0

        # 长期维持高国运（守成盛世）
        if peak >= 85 and trough >= 55 and net >= -5:
            merit += 3.0
        elif peak >= 75 and trough >= 40 and net >= -8:
            merit += 1.5

        # 末年崩坏或亡国
        if dynasty_fallen:
            merit -= 8.0
        elif end < 20 and net < -15:
            merit -= 4.0
        elif end < 30 and net < -10:
            merit -= 2.0

        # —— 在位年数：久理朝政方见功过，短祚权重略减、久任放大轨迹——
        if reign_years >= 40:
            merit += 3.0
        elif reign_years >= 25:
            merit += 2.0
        elif reign_years >= 15:
            merit += 1.0
        elif reign_years >= 8:
            merit += 0.3
        elif reign_years <= 2:
            merit -= 1.5
        elif reign_years <= 5:
            merit -= 0.5

        # 久任而国运大坏，罪更重；久任而中兴，功更著
        if reign_years >= 15:
            merit += net / 10.0

        # —— 治国手腕：能力是基础，但不压过全程国运功绩——
        merit += (ab - 5) * 0.85
        if ab >= 9 and net >= 0:
            merit += 1.5
        if ab <= 3 and net <= 0:
            merit -= 1.5

        # 标签（用于史评措辞）
        tags = set()
        if self.emperor_id == 1:
            tags.add("founder")
        if dynasty_fallen:
            tags.add("fallen")
        if net >= 15 or (start <= 40 and end >= start + 20):
            tags.add("zhongxing")
        if peak >= 90 and trough >= 60 and net >= -3 and reign_years >= 12:
            tags.add("shengshi")
        if net >= 6 and "zhongxing" not in tags and "shengshi" not in tags:
            tags.add("youwei")
        if abs(net) <= 8 and trough >= 35 and not dynasty_fallen and reign_years >= 8:
            tags.add("shoucheng")
        if net <= -12 or (swing_down >= 30 and net < 0):
            tags.add("shuai")
        if reign_years <= 3:
            tags.add("duanzuo")
        if reign_years >= 30:
            tags.add("jiuren")
        if ab >= 8:
            tags.add("nengchen")
        if ab <= 3:
            tags.add("nengruo")

        return {
            "merit": merit,
            "tags": tags,
            "net": net,
            "start": start,
            "end": end,
            "peak": peak,
            "trough": trough,
            "reign_years": reign_years,
            "ability": ab,
            "dynasty_fallen": dynasty_fallen,
        }

    def _posthumous_age_ok(self, token, age, reign_years=0):
        """谥法/庙号用字是否与享年、在位长短相称（仿正史谥法）。

        - 殇：短折不成，仅未成年早夭
        - 少：少帝之称，仅少年嗣位而早逝
        - 冲/沖：冲龄，仅幼冲
        - 悼：年中早夭，不宜高寿
        - 殇宗/端宗：短祚幼主或早逝之君
        """
        if not token:
            return True
        age = age or 0
        reign_years = reign_years or 0
        if "殇" in token:
            return age < 20
        if "少" in token:
            return age < 25
        if "沖" in token or "冲" in token:
            return age < 18
        if "悼" in token:
            return age < 45
        if token == "殇宗":
            return age < 20
        if token == "端宗":
            # 史多短祚幼主；长君久任不宜
            return age < 30 or reign_years <= 5
        if token == "恭宗":
            # 多短祚、逊位或幼主，不宜久任高寿
            return age < 40 or reign_years <= 8
        return True

    def _filter_posthumous_pool(self, pool, age, reign_years=0):
        """按享年/在位过滤庙号或谥字池；全被滤掉时去掉年龄敏感字再试，仍空则原池。"""
        filtered = [x for x in pool if self._posthumous_age_ok(x, age, reign_years)]
        if filtered:
            return filtered
        # 避免年龄敏感字回流：仅保留无殇/少/冲/悼等约束的项
        safe = [
            x for x in pool
            if not any(k in x for k in ("殇", "少", "沖", "冲", "悼"))
            and x not in ("端宗", "恭宗", "殇宗")
        ]
        return safe if safe else list(pool)

    def _pick_unique_miaohao(self, pool, fallback=None, age=0, reign_years=0):
        age_ok = self._filter_posthumous_pool(pool, age, reign_years)
        available = list(set(age_ok) - set(self.used_miaohao))
        if available:
            return random.choice(available)
        # 年龄不符时再试未用原池中仍合年龄者（已在 age_ok）；否则仅 fallback
        return fallback

    def _assign_miaohao_from_merit(self, eval_result):
        merit = eval_result["merit"]
        tags = eval_result["tags"]
        fallen = eval_result["dynasty_fallen"]
        age = self.emperor_age
        reign_years = eval_result.get("reign_years", 0)

        if self.emperor_id == 1:
            self.miaohao = self._pick_unique_miaohao(
                self.emperor_miaohao_founders, "高祖", age=age, reign_years=reign_years
            )
        else:
            # 庙号依全程功绩分档，亡国/大衰优先末代池
            if fallen or merit < -8:
                target_pool = self.emperor_miaohao_decline
            elif merit >= 8 or "shengshi" in tags or "zhongxing" in tags:
                target_pool = self.emperor_miaohao_prosperous
            elif merit >= -3:
                target_pool = self.emperor_miaohao_stable
            else:
                target_pool = self.emperor_miaohao_decline

            self.miaohao = self._pick_unique_miaohao(
                target_pool, age=age, reign_years=reign_years
            )
            if not self.miaohao:
                for fallback_pool in [
                    self.emperor_miaohao_prosperous,
                    self.emperor_miaohao_stable,
                    self.emperor_miaohao_decline,
                ]:
                    self.miaohao = self._pick_unique_miaohao(
                        fallback_pool, age=age, reign_years=reign_years
                    )
                    if self.miaohao:
                        break
            if not self.miaohao:
                self.miaohao = self._miaohao_exhaustion_fallback(age, reign_years, tags)

        self.used_miaohao.append(self.miaohao)

    def _miaohao_exhaustion_fallback(self, age, reign_years, tags):
        """原池耗尽后保留合资格旧兜底，再以明确的续号扩展显示名。

        仅据已登记或仍可见的史册/人物避重，不追改旧档重名、不推测缺失历史。
        续号也写入 used_miaohao，读档后无须额外计数器即可继续避重。
        """
        used = set(self.used_miaohao)
        used.update(row.get("miaohao", "") for row in getattr(self, "listjson", []))
        used.update(getattr(person, "miaohao", "") for person in getattr(self, "people", []))
        candidates = ["哀宗", "怀宗"] if age < 20 or "duanzuo" in tags else ["元宗"]
        for name in candidates:
            if name not in used and self._posthumous_age_ok(name, age, reign_years):
                return name
        # 此为资源耗尽后的显示续号，并非再授另一人的既有庙号或复用开国名。
        number = 1
        while f"续宗（{number}）" in used:
            number += 1
        return f"续宗（{number}）"

    def _assign_shihao_from_merit(self, eval_result):
        merit = eval_result["merit"]
        tags = eval_result["tags"]
        fallen = eval_result["dynasty_fallen"]
        age = self.emperor_age
        reign_years = eval_result.get("reign_years", 0)

        # 开国例用褒谥；其余依全程功绩；恶谥仅明显败坏或亡国
        if self.emperor_id == 1:
            core_pool = self.emperor_shifa_core_good
            assist_pool = self.emperor_shifa_assist_good
            grade = "good"
        elif fallen or merit < -6:
            core_pool = self.emperor_shifa_core_bad
            assist_pool = self.emperor_shifa_assist_bad
            grade = "bad"
        elif merit >= 10 or "shengshi" in tags or ("zhongxing" in tags and merit >= 6):
            core_pool = self.emperor_shifa_core_good
            assist_pool = self.emperor_shifa_assist_good
            grade = "good"
        elif merit >= -2:
            core_pool = self.emperor_shifa_core_mid
            assist_pool = self.emperor_shifa_assist_mid
            grade = "mid"
        else:
            # 偏衰但不至于恶谥：仍用中谥，避免轻用恶谥
            core_pool = self.emperor_shifa_core_mid
            assist_pool = self.emperor_shifa_assist_mid
            grade = "mid"
            if merit < -4:
                core_pool = self.emperor_shifa_core_bad
                assist_pool = self.emperor_shifa_assist_bad
                grade = "bad"

        core_pool = self._filter_posthumous_pool(core_pool, age, reign_years)
        assist_pool = self._filter_posthumous_pool(assist_pool, age, reign_years)

        candidate_pool = []
        for _ in range(80):
            core = random.choice(core_pool)
            if not self._posthumous_age_ok(core, age, reign_years):
                continue
            use_assist = random.random() < 0.45
            if use_assist:
                assist = random.choice(assist_pool)
                if assist != core and self._posthumous_age_ok(assist, age, reign_years):
                    candidate_pool.append(f"{core}{assist}皇帝")
            candidate_pool.append(f"{core}皇帝")

        # 极盛之治可上美谥长号（须在位日久，且非幼冲短祚）
        if (
            grade == "good"
            and merit >= 14
            and reign_years >= 15
            and age >= 30
        ):
            candidate_pool.extend([
                "文武圣德皇帝",
                "睿文广孝皇帝",
                "英武景成皇帝",
                "钦文睿武皇帝",
                "文明武德皇帝",
            ])

        unique_candidate = None
        for candidate in candidate_pool:
            body = candidate.replace("皇帝", "")
            if candidate not in self.used_shihao and self._posthumous_age_ok(
                body, age, reign_years
            ):
                unique_candidate = candidate
                break

        if not unique_candidate:
            if grade == "good":
                fallback_core = "文"
            elif grade == "bad":
                # 长君恶谥用哀/厉，不用殇少冲
                fallback_core = "哀" if age >= 25 else "殇" if age < 20 else "愍"
            else:
                fallback_core = "恭"
            unique_candidate = f"{fallback_core}皇帝"
            mid_assists = ["安", "简", "昭"]
            if age < 45:
                mid_assists.append("悼")
            while unique_candidate in self.used_shihao:
                unique_candidate = f"{fallback_core}{random.choice(mid_assists)}皇帝"

        self.used_shihao.append(unique_candidate)
        self.shihao = unique_candidate

    def _assign_verdict_from_merit(self, eval_result):
        merit = eval_result["merit"]
        tags = eval_result["tags"]
        years = eval_result["reign_years"]
        net = eval_result["net"]

        if "founder" in tags:
            self.verdict = "开国之君，肇基宏业"
            return

        if "fallen" in tags:
            if years <= 3:
                self.verdict = random.choice([
                    "短祚亡国，宗社倾覆",
                    "在位日浅，国祚遽绝",
                    "末帝仓皇，宗庙毁绝",
                ])
            elif merit < -12:
                self.verdict = random.choice([
                    "亡国之君，宗庙毁绝",
                    "暴虐无道，天下大乱",
                    "失德失政，社稷丘墟",
                ])
            else:
                self.verdict = random.choice([
                    "国运已尽，回天乏术",
                    "末世嗣君，难支大厦",
                    "时势倾颓，终致亡国",
                ])
            return

        if "shengshi" in tags or merit >= 14:
            self.verdict = random.choice([
                "千古一帝，开创盛世",
                "文治武功，威震海内",
                "一代明君，泽被苍生",
                "在位日久，海内乂安",
            ])
        elif "zhongxing" in tags or merit >= 8:
            picks = [
                "中兴之主，力挽狂澜",
                "知人善任，励精图治",
                "再造乾坤，国势复振",
            ]
            if years >= 20:
                picks.append("久理朝政，终成中兴")
            self.verdict = random.choice(picks)
        elif "youwei" in tags or merit >= 4:
            self.verdict = random.choice([
                "守成有余，天下太平",
                "勤政有为，国运渐隆",
                "治绩可观，朝野称颂",
            ])
        elif "shoucheng" in tags or merit >= 0:
            self.verdict = random.choice([
                "平庸无为，守成之君",
                "功过参半，治政平平",
                "因循守旧，乏善可陈",
            ])
            if "duanzuo" in tags:
                self.verdict = random.choice([
                    "在位日浅，未展宏图",
                    "短祚嗣君，史载寥寥",
                ])
        elif merit >= -6:
            picks = [
                "宠信奸佞，朝政日非",
                "好大喜功，劳民伤财",
                "昏庸无道，纲纪败坏",
            ]
            if net <= -15 and years >= 15:
                picks.append("在位虽久，国势日颓")
            self.verdict = random.choice(picks)
        else:
            self.verdict = random.choice([
                "失德败政，国势倾颓",
                "暴虐无道，天下离心",
                "沉迷酒色，丧权辱国",
            ])

    def gamemin_shihao(self, *, bury=True):
        """驾崩/亡国时，据整个在位期间的功绩认定庙号、谥号与史评。"""
        self.track_reign_dynasty_fortune()
        eval_result = self.evaluate_reign_merit()
        self._last_reign_merit = eval_result
        # 「史臣曰」在位总评：崩纪与实录存其原文（一次成文，不重掷异词）
        self._last_shichen = fl.shichen_yu_reign(eval_result)
        # 山陵：谥庙既定，营陵赐名（亡国之岁无所葬）
        self._current_ling = self._assign_mausoleum() if bury else None

        self._assign_miaohao_from_merit(eval_result)
        self._assign_shihao_from_merit(eval_result)
        self._assign_verdict_from_merit(eval_result)

    def _record_emperor(self):
        nianhao_history = [dict(item) for item in self.current_emperor_nianhao_history if item.get("years", 0) > 0]
        total_reign_years = sum(item["years"] for item in nianhao_history)
        merit_info = getattr(self, "_last_reign_merit", None) or {}
        emp_person = self.get_person_by_id(self.current_emperor_pid)
        ling = getattr(self, "_current_ling", "")
        self.listjson.append({
            "id": self.emperor_id,
            "pid": self.current_emperor_pid,
            "name": self.emperor,
            "zunhao": self.emperor_zunhao,
            "nianhao_history": nianhao_history,
            "nianhao": self.build_nianhao_summary(nianhao_history),
            "age": self.emperor_age,
            "jinian": total_reign_years,
            "miaohao": self.miaohao,
            "shihao": self.shihao,
            "ab": self.emperor_ab,
            "verdict": self.verdict,
            "merit": round(merit_info.get("merit", 0), 2),
            "dynasty_hp_start": merit_info.get("start"),
            "dynasty_hp_end": merit_info.get("end"),
            "dynasty_hp_peak": merit_info.get("peak"),
            "dynasty_hp_trough": merit_info.get("trough"),
            # 皇后（册后见 harem.py；帝系表取用）
            "empress": self.emperor_empress.get(self.emperor_id, ""),
            # 性习（登基掷定，见 Person.traits）、葬陵与「史臣曰」原文
            # （ling=None 专记亡国之君：崩后未及营陵）
            "traits": list(getattr(emp_person, "traits", None) or []) if emp_person else [],
            "ling": ling if ling is None else (ling or (None if self.dynasty_die else "")),
            "shichen": getattr(self, "_last_shichen", ""),
        })

    def gamemin_emperor_change(self):
        self._record_emperor()

    def gamemin_emperor_new(self):
        self.dynasty_hp -= 2
        if self.dynasty_hp <= 0:
            self.dynasty_hp = 1
        self.jinian = 1
        prev_emperor_pid = self.current_emperor_pid

        # Inherit from the chosen successor, or generate a new ruler if none exists
        if self.next_emperor_pid:
            succ = self.get_person_by_id(self.next_emperor_pid)
        else:
            succ = None
        was_crown = bool(succ is not None and succ.title == "太子")

        if succ:
            # 新君对话框可能已改名：以 self.emperor 为准并回写人物，避免被旧名覆盖
            if self.emperor and self.emperor != succ.name:
                succ.name = self.emperor
            else:
                self.emperor = succ.name
            self.emperor_age = succ.age
            self.emperor_ab = succ.ability
            # 登基时按年龄重算余寿，避免幼年低天寿继承导致壮年即崩
            self.emperor_new_hp(succ)
            succ.hp = self.emperor_hp
            succ.title = "皇帝"
            succ.is_heir = False
            succ.has_title = False
            succ.title_name = ""
            succ.title_rank = 0  # 即帝位，爵位品级归零，不再保留旧封号
            self.current_emperor_pid = succ.id
            self.next_emperor_pid = None
        else:
            # 兜底：继位人物对象缺失（如已被裁剪）时生成新君并入宗谱，
            # 避免 current_emperor_pid 仍指向已故皇帝导致其数据被逐年改写
            old_emp = self.get_person_by_id(self.current_emperor_pid)
            gen = (old_emp.generation + 1) if old_emp else 1
            self.emperor_new_age()
            self.emperor_ab = roll_ability()
            self.emperor_new_hp()
            self.emperor = self.get_random_name("M", generation=gen)
            self.used_emperor_names.append(self.emperor)
            new_emp = Person(
                self.next_pid, self.emperor, "M",
                self.year - self.emperor_age, None, None, gen,
            )
            new_emp.age = self.emperor_age
            new_emp.hp = self.emperor_hp
            new_emp.ability = self.emperor_ab
            new_emp.title = "皇帝"
            self._register_person(new_emp)
            self.current_emperor_pid = new_emp.id
            self.next_pid += 1
            succ = new_emp

        self.emperor_zunhao = self.generate_zunhao()
        if succ:
            succ.zunhao = self.emperor_zunhao

        # 即位纪事：继统名分与建元取义（柩前即位纪于崩年，明年改元）
        # dio 稍后才提交新帝序；此条已指向新君，显式绑定其序号，
        # 不提前改全局帝序，以免干扰先帝归档与后宫换代的交接顺序。
        self._record_accession(prev_emperor_pid, was_crown, self.emperor_id + 1)

        # 前朝储位已用于本次即位身份；成功换代后，本帝尚未册储。
        if self.current_emperor_pid != prev_emperor_pid:
            self.crown_prince_pid = None

        # 帝德开局：冲年践祚者待亲政教育，怠政计数清零
        self.minor_accession = self.emperor_age < 14
        self.education_done = not self.minor_accession
        self.reclusion_years = 0
        self.emperor_reclusive = False
        # 求言诏随帝而新（一帝一诏）
        self._qiuyan_emperor_id = None

        # 性习：登基掷定一至二条（旧档在位者缺者不补掷，见 persistence 默认表）
        if succ is not None and not getattr(succ, "traits", None):
            succ.traits = fl.roll_emperor_traits()

        self.reset_reign_fortune_tracking()

    def _record_accession(self, prev_pid, was_crown, accession_emperor_id):
        """即位纪事：按继统名分成文（储承/皇子/兄弟/代位/旁支）+ 建元取义。

        关系自人物档案推断：succ.father 即大行皇帝者为皇子（曾立储者
        称太子践祚）；同父者据出生年、同年据 ID 分长幼；父在大行皇帝诸子之列者为
        代位皇孙；余皆旁支入继。遗腹子承统另有纪事，不于此重复。
        """
        succ = self.get_person_by_id(self.current_emperor_pid)
        prev = self.get_person_by_id(prev_pid) if prev_pid else None
        if succ is None:
            return
        if prev is not None and succ.father_id == prev.id:
            rel = "crown" if was_crown else "son"
        elif (
            prev is not None and succ.father_id is not None
            and succ.father_id == prev.father_id
        ):
            rel = "brother"
            prev_birth = getattr(prev, "birth_year", None)
            succ_birth = getattr(succ, "birth_year", None)
            # 嫡庶影响继位次序，不代表长幼；缺出生年时不据年龄或嫡序猜测。
            if type(prev_birth) is int and type(succ_birth) is int:
                if (succ_birth, succ.id) < (prev_birth, prev.id):
                    rel = "elder_brother"
                elif (succ_birth, succ.id) > (prev_birth, prev.id):
                    rel = "younger_brother"
        elif (
            prev is not None and succ.father_id is not None
            and succ.father_id in prev.children
        ):
            rel = "grandson"
        else:
            rel = "collateral"
        text = fl.accession_text(
            succ.name, self.yearNumber, rel, self.emperor_age,
            # 「曾立储」只把大行帝的亲子提升为皇太子；代位皇孙等
            # 关系身份优先，不能被前置的储位标记覆盖。
            is_crown=was_crown and rel == "crown",
        )
        self.event_happened.append({
            "time": self.era_time_now(),
            "emperor": self.emperor_zunhao or self.emperor or "",
            "emperor_id": accession_emperor_id,
            "event": text,
        })

    def spawn_posthumous_heir(self, deceased):
        """帝崩无嗣、宗室无男丁时，遗腹子承统（天不绝嗣）。

        保底享年三十有五（survival_floor），使幼君至少成长至诞育之年，
        不至于国初数帝短祚而宗庙无主。纪事入编年，说明继统所自。
        """
        if not deceased:
            return None

        child_gen = deceased.generation + 1
        child = Person(
            self.next_pid,
            self.get_random_name("M", generation=child_gen),
            "M", self.year, deceased.id, None, child_gen,
        )
        child.title_rank = 1
        child.survival_floor = 35
        child.hp = max(child.hp, child.survival_floor)
        self._register_person(child)
        deceased.children.append(child.id)
        self.next_pid += 1

        self.event_happened.append({
            "time": self.d_time,
            "emperor": self.emperor_zunhao or self.emperor or "",
            "emperor_id": self.emperor_id,
            "event": "帝崩无嗣，宗室无承统者；大行皇帝遗腹子生于禁中，群臣定策拥立，大统得续。",
        })
        return child.id

    def emperor_new_hp(self, successor=None):
        # 登基重掷终年（史实分布）：多数 40–69，亦有二三十而崩或高寿逾八旬者
        target_lifespan = roll_death_age()
        # 遗腹子承统等天不绝嗣之君：终年取保底，免幼冲早崩复致嗣绝
        survival_floor = getattr(successor, "survival_floor", 0) if successor else 0
        if survival_floor and target_lifespan < survival_floor:
            target_lifespan = survival_floor
        # 幼帝（嗣位时不足 15 岁）亦可早崩：约 15% 概率仅得 2–9 年短祚
        # （如冲质二帝、汉殇帝之例）；长君嗣位不适用此分支
        if self.emperor_age < 15 and random.random() < 0.15 and not survival_floor:
            self.emperor_hp = 2 + math.floor(random.random() * 8)
            return
        self.emperor_hp = target_lifespan - self.emperor_age

        # 已逾掷得终年（高龄继位）：给 1–8 年余寿
        if self.emperor_hp <= 0:
            self.emperor_hp = 1 + math.floor(random.random() * 8)

    def emperor_new_age(self):
        # A realistic succession age: an adult heir is usually 15-40 years old
        self.emperor_age = 15 + math.floor(random.random() * 25)

    def auto_accession(self):
        """新君自动登基：沿用储君姓名，自动取新年号，不弹窗。"""
        if self.next_emperor_pid is not None:
            succ = self.get_person_by_id(self.next_emperor_pid)
            if succ:
                self.emperor = succ.name
        self.yearNumber = self.suggest_accession_nianhao()
        self.commit_nianhao(self.yearNumber)
        self.dio()

    def dio(self):
        self.emperor_die = False
        self.gamemin_emperor_new()
        self.start_new_emperor_nianhao_history()
        self.emperor_id += 1
        # 新君 id 已提交：首次展示及本年生育前换代，年度摄政/宠衰仍留在原阶段。
        self._harem_new_emperor_check()
        self.ongame = True
        self.update_ui()
