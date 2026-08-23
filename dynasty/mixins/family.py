# -*- coding: utf-8 -*-
"""宗室人物查询、衰老死亡、婚育、过继、封国汇总与宗室政治。"""
import random
from dynasty.models import Person, FEMALE_RANK_LABEL


class FamilyMixin:
    """宗室人物查询、衰老死亡、婚育、过继、封国汇总与宗室政治。"""

    # 人物过多时裁剪；明制全体成年宗室可育，生育率按爵位递减；在世过多时收紧
    PRUNE_THRESHOLD = 160
    MAX_LIVING_SONS = 5
    MAX_LIVING_DAUGHTERS = 3
    SOFT_ALIVE_CAP = 80
    HARD_ALIVE_CAP = 140
    # 宗禄软约束（与 finance.py 互为表里）：宗禄占岁入之比过高则收紧生育——
    # 明中叶「宗禄困境」由是内生，不再全凭硬性人口上限
    STIPEND_RATIO_DAMPEN = 0.25    # 占比至此：生育率减半
    STIPEND_RATIO_ROYALS_ONLY = 0.40  # 占比至此：仅帝与亲郡王可育
    # 女性出生比与公主下嫁
    DAUGHTER_BIRTH_RATIO = 0.45
    PRINCESS_MARRIAGE_MIN_AGE = 18
    PRINCESS_MARRIAGE_MAX_AGE = 30

    def get_person_by_id(self, pid):
        if pid is None:
            return None
        by_id = getattr(self, "people_by_id", None)
        if by_id is not None:
            return by_id.get(pid)
        for p in self.people:
            if p.id == pid:
                return p
        return None

    def _register_person(self, person):
        self.people.append(person)
        if not hasattr(self, "people_by_id") or self.people_by_id is None:
            self.people_by_id = {}
        self.people_by_id[person.id] = person

    def rebuild_people_index(self):
        self.people_by_id = {p.id: p for p in self.people}

    def gamemin_family_aging_death(self):
        for p in self.people:
            if p.is_alive and p.id != self.current_emperor_pid:
                p.age += 1
                p.hp -= 1
                if p.hp <= 0:
                    p.is_alive = False
                    p.death_year = self.year

    def get_descendants(self, pid):
        descendants = []
        p = self.get_person_by_id(pid)
        if p:
            for child_id in p.children:
                descendants.append(child_id)
                descendants.extend(self.get_descendants(child_id))
        return descendants

    def check_extinct(self, pid):
        p = self.get_person_by_id(pid)
        if not p or p.gender != "M":
            return False

        # Check if any male descendants are alive
        descendant_ids = self.get_descendants(pid)
        has_alive_male_heir = False
        for d_id in descendant_ids:
            d = self.get_person_by_id(d_id)
            if d and d.gender == "M" and d.is_alive:
                has_alive_male_heir = True
                break

        return not has_alive_male_heir

    def find_adoptee(self, person):
        """过继：择兄弟之子（侄）中尚存者承嗣，优先未受封、年长者，以减少绝嗣。"""
        father_id = person.father_id
        if father_id is None:
            return None

        candidates = []
        for sib in self.people:
            if sib.id == person.id or sib.father_id != father_id or sib.gender != "M":
                continue
            for child_id in sib.children:
                child = self.get_person_by_id(child_id)
                if child and child.gender == "M" and child.is_alive:
                    # 已过继给他人者不可再过继
                    if child.father_id != sib.id:
                        continue
                    # 现任皇帝与储君不可出继旁支
                    if child.id in (self.current_emperor_pid, self.next_emperor_pid):
                        continue
                    candidates.append(child)

        if not candidates:
            return None

        # 优先未受封者（可继承本支封国），其次年长者
        candidates.sort(key=lambda c: (0 if not c.has_title else 1, -c.age))
        return candidates[0]

    def apply_adoption(self, adoptive_father, adoptee):
        """
        过继入嗣（宗法）：
        - adopted_from 记本生父；
        - father_id 改嗣父，并迁入嗣父 children；
        - 代数随嗣父，并下推其已有后裔，便于世系与字辈一致。
        """
        if not adoptive_father or not adoptee:
            return
        if adoptee.id == adoptive_father.id:
            return

        bio_father_id = adoptee.father_id
        if adoptee.adopted_from is None:
            adoptee.adopted_from = bio_father_id

        bio_father = self.get_person_by_id(bio_father_id) if bio_father_id is not None else None
        if bio_father and adoptee.id in bio_father.children:
            bio_father.children = [c for c in bio_father.children if c != adoptee.id]

        adoptee.father_id = adoptive_father.id
        if adoptee.id not in adoptive_father.children:
            adoptive_father.children.append(adoptee.id)

        new_gen = adoptive_father.generation + 1
        delta = new_gen - adoptee.generation
        adoptee.generation = new_gen
        if delta:
            for d_id in self.get_descendants(adoptee.id):
                d = self.get_person_by_id(d_id)
                if d:
                    d.generation += delta

    def format_person_year(self, person):
        if person.death_year >= 0:
            return f"{person.birth_year}—{person.death_year}"
        return f"{person.birth_year}—"

    def get_father_name(self, person):
        if person.father_id is None:
            return "—"
        father = self.get_person_by_id(person.father_id)
        return father.name if father else "—"

    def get_children_summary(self, person):
        names = []
        for cid in person.children:
            child = self.get_person_by_id(cid)
            if child and child.gender == "M":
                names.append(child.name)
        return "、".join(names) if names else "无"

    def _ancestor_chain(self, person):
        """自本人上溯至始祖的父系 id 链：[本人, 父, 祖, …]。"""
        chain = []
        cur = person
        seen = set()
        while cur is not None and cur.id not in seen:
            chain.append(cur.id)
            seen.add(cur.id)
            if cur.father_id is None:
                break
            cur = self.get_person_by_id(cur.father_id)
        return chain

    def describe_kinship(self, subject, reference):
        """描述 subject 相对 reference 的父系亲属称谓（如“子”“弟”“侄”）。

        用于国史行文中说明新君与上一代皇帝的关系；无法上溯时归为旁支入继。
        """
        if subject is None or reference is None:
            return "关系不详"
        if subject.id == reference.id:
            return "本人"

        # 过继：以嗣父关系优先表述
        if getattr(subject, "adopted_from", None) == reference.id:
            return "嗣子（过继）"

        sub_chain = self._ancestor_chain(subject)
        ref_chain = self._ancestor_chain(reference)
        ref_index = {pid: i for i, pid in enumerate(ref_chain)}

        # 寻找最近共同祖先，记录两侧到共祖的代距
        lca = None
        d_sub = d_ref = None
        for i, pid in enumerate(sub_chain):
            if pid in ref_index:
                lca = pid
                d_sub = i
                d_ref = ref_index[pid]
                break

        if lca is None:
            # 无共同父系祖先：旁支 / 外藩入继
            return "旁支入继"

        elder_younger = ""
        if subject.birth_year != reference.birth_year:
            elder_younger = "兄" if subject.birth_year < reference.birth_year else "弟"

        if d_ref == 0:
            # reference 是 subject 的直系尊长
            return {1: "子", 2: "孙", 3: "曾孙", 4: "玄孙"}.get(d_sub, f"{d_sub}世孙")
        if d_sub == 0:
            # subject 是 reference 的直系尊长
            return {1: "父", 2: "祖父", 3: "曾祖父"}.get(d_ref, f"{d_ref}世祖")
        if d_sub == 1 and d_ref == 1:
            return f"{elder_younger or '兄弟'}"
        if d_sub == 2 and d_ref == 1:
            return "侄"
        if d_sub == 1 and d_ref == 2:
            return "叔伯"
        if d_sub == 2 and d_ref == 2:
            return f"堂{elder_younger or '兄弟'}"
        return "同宗"

    def is_important_person(self, person):
        """展示/保留：在世者、现任帝储、曾为帝（庙号）、现任有爵者。
        已故无后支系不靠此标记保留，由 prune 时从在世者向上补祖先。"""
        if person.is_alive:
            return True
        if person.id in (self.current_emperor_pid, self.next_emperor_pid):
            return True
        if person.miaohao:
            return True
        if person.title in ("皇帝", "太子"):
            return True
        return False

    def prune_unimportant_people(self):
        """裁剪无在世后裔的已故旁支；保留全部在世者及其父系祖先、历任皇帝。"""
        if len(self.people) < self.PRUNE_THRESHOLD:
            return

        keep = set()
        for p in self.people:
            if (
                p.is_alive
                or p.miaohao
                or p.title_name
                or p.id in (self.current_emperor_pid, self.next_emperor_pid)
            ):
                keep.add(p.id)
            elif p.title in ("皇帝", "太子"):
                keep.add(p.id)

        # 现任封国主（在世 has_title）已在 is_alive 中；补在世有爵者的封号链祖先即可

        for pid in list(keep):
            p = self.get_person_by_id(pid)
            while p and p.father_id is not None:
                if p.father_id in keep:
                    break
                keep.add(p.father_id)
                p = self.get_person_by_id(p.father_id)

        if len(keep) >= len(self.people):
            return

        self.people = [p for p in self.people if p.id in keep]
        for p in self.people:
            p.children = [c for c in p.children if c in keep]
        self.rebuild_people_index()

    def collect_fiefs(self):
        """汇总现存/历史封国：有 title_name 的男系宗室按封国名聚合。"""
        fiefs = {}
        for p in self.people:
            if p.gender != "M" or not p.title_name:
                continue
            key = p.title_name
            entry = fiefs.setdefault(key, {
                "name": key,
                "rank": p.title_rank,
                "holders": [],
                "current": None,
            })
            entry["holders"].append(p)
            if p.title_rank and (entry["rank"] == 0 or p.title_rank < entry["rank"]):
                entry["rank"] = p.title_rank
            if p.is_alive and p.has_title:
                if entry["current"] is None or p.age > entry["current"].age:
                    entry["current"] = p
        # 当前持有者优先用 has_title 者；否则取该国在世最长者
        for entry in fiefs.values():
            if entry["current"] is None:
                living = [h for h in entry["holders"] if h.is_alive]
                if living:
                    living.sort(key=lambda x: (-x.has_title, x.birth_year, x.id))
                    entry["current"] = living[0]
            entry["holders"].sort(key=lambda x: (x.birth_year, x.id))
            entry["alive_count"] = sum(1 for h in entry["holders"] if h.is_alive)
            entry["total_count"] = len(entry["holders"])
            entry["extinct"] = entry["alive_count"] == 0
        result = list(fiefs.values())
        result.sort(key=lambda e: (
            0 if not e["extinct"] else 1,
            e["rank"] or 9,
            e["name"],
        ))
        return result

    def find_fief_lineage_root(self, fief_name):
        """封国世系根：该封号最早受封者（出生最早且曾持有该封号）。"""
        holders = [p for p in self.people if p.gender == "M" and p.title_name == fief_name]
        if not holders:
            return None
        holders.sort(key=lambda p: (p.birth_year, p.id))
        return holders[0]

    def try_spawn_child(self, father, child_rank):
        """诞育子嗣：男女皆生（女不入男系爵序，另立女封）。

        帝系子女记生母之名（皇后所出为嫡——承统以嫡长为先，见
        succession.py）；帝无后则母不详（册后在元年方行）。
        """
        # 女儿满额则求嗣（只生男）；否则男女约各半
        living_daughters = sum(
            1 for cid in father.children
            if (c := self.get_person_by_id(cid)) and c.gender == "F" and c.is_alive
        )
        if living_daughters >= self.MAX_LIVING_DAUGHTERS:
            gender = "M"
        else:
            gender = "F" if random.random() < self.DAUGHTER_BIRTH_RATIO else "M"

        child_gen = father.generation + 1
        child_name = self.get_random_name(gender, generation=child_gen)
        child = Person(self.next_pid, child_name, gender, self.year, father.id, None, child_gen)
        if gender == "M":
            child.title_rank = max(0, min(int(child_rank), 8))
        else:
            # 女封等第于十岁授封时按父爵定（帝女公主/亲王女郡主/郡王女县主）
            child.title_rank = 0
            if father.id == self.current_emperor_pid:
                child.female_rank = 1

        # 帝系子女：生母归属（嫡庶之据）
        if father.id == self.current_emperor_pid:
            mother, diborn = self._pick_child_mother()
            child.mother_name = mother
            child.is_diborn = diborn

        self._register_person(child)
        father.children.append(child.id)
        self.next_pid += 1

    def _pick_child_mother(self):
        """帝系子女生母：皇后所出为嫡（约半），诸妃次之，媵妾无名。

        返回 (生母名, 是否嫡出)。
        """
        empress = getattr(self, "empress_name", "") or ""
        consorts = getattr(self, "consort_names", None) or []
        r = random.random()
        if empress and r < 0.50:
            return empress, True
        if consorts and r < 0.85:
            return random.choice(consorts), False
        return "", False

    def child_rank_for(self, father, existing_son_count):
        """明制子嗣爵位：
        - 皇子皆亲王
        - 亲王/郡王：长子袭本爵（预定世子/长子），余子降一等
        - 将军中尉：诸子皆降一等，至奉国中尉不再降
        """
        if father.id == self.current_emperor_pid:
            return 1
        rank = father.title_rank
        if rank in (1, 2):
            if existing_son_count == 0:
                return rank
            return rank + 1
        return min(rank + 1, 8)

    def get_clan_branch(self, person):
        """沿父系上溯至最近的亲王/郡王封号（将军中尉所属王府支系）。"""
        cur = self.get_person_by_id(person.father_id) if person else None
        seen = set()
        while cur is not None and cur.id not in seen:
            seen.add(cur.id)
            if cur.title_name and cur.title_rank in (1, 2):
                return cur.title_name
            cur = self.get_person_by_id(cur.father_id)
        return ""

    # —— 宗室政治：贤王辅政与愚王生事 ——

    CLAN_REGENT_AB_MIN = 7      # 辅政王之贤（能力门槛）
    CLAN_REGENT_BONUS = 0.2     # 辅政之效：国运年加成（见 dynasty_logic）

    def _clan_politics(self):
        """宗室政治：宗室不再是平行世界——贤王可辅政，愚王会生事。

        - 贤王辅政：主暗（能力≤4）而亲王贤著（能力≥7），召入朝辅政，
          国运微增、吏治岁修；帝既长且明（能力≥6）则还国。
        - 愚王生事：庸王（能力≤2）遇主暗则骄纵不法，累三罚而废为庶人。
        """
        regent = self.get_person_by_id(self.clan_regent_pid) if self.clan_regent_pid else None
        if regent is not None:
            if (
                not regent.is_alive
                or self.clan_regent_emperor_id != self.emperor_id
            ):
                self.clan_regent_pid = None
                regent = None
            elif self.emperor_ab >= 6:
                self.record_person_event(
                    f"帝既亲政，{regent.title or '亲王'}{regent.name}还国，"
                    f"辅政之局遂罢。",
                    subject=regent.name,
                    subject_role=regent.title or "亲王",
                )
                self.clan_regent_pid = None
                regent = None
            else:
                self.bump_dim("吏治", 0.3)

        if regent is None and self.emperor_ab <= 4:
            candidates = [
                p for p in self.people
                if p.is_alive and p.gender == "M" and p.has_title
                and p.title_rank == 1 and p.ability >= self.CLAN_REGENT_AB_MIN
                and 20 <= p.age <= 62
            ]
            if candidates and random.random() < 0.20:
                candidates.sort(key=lambda p: (-p.ability, p.age))
                king = candidates[0]
                self.clan_regent_pid = king.id
                self.clan_regent_emperor_id = self.emperor_id
                reason = "帝冲年践祚" if self.emperor_age < 16 else "主上暗弱"
                self.record_person_event(
                    f"{reason}，召{king.title or '亲王'}{king.name}入朝辅政，"
                    f"宗室有贤，中外翕然。",
                    subject=king.name,
                    subject_role=king.title or "亲王",
                )

        # 愚王生事：庸王遇暗主，骄纵不法
        if self.emperor_ab <= 5:
            for p in self.people:
                if not (
                    p.is_alive and p.gender == "M" and p.has_title
                    and p.title_rank in (1, 2) and p.ability <= 2
                    and p.age >= 14 and not p.is_heir
                    and p.id not in (self.current_emperor_pid, self.next_emperor_pid)
                ):
                    continue
                if random.random() >= 0.08:
                    continue
                p.reckless_count = getattr(p, "reckless_count", 0) + 1
                self.dynasty_hp = max(1.0, self.dynasty_hp - 0.5)
                self.bump_dim("吏治", -0.3)
                region = getattr(p, "fief_region", "") or "封国"
                self.record_person_event(
                    f"{p.title or '藩王'}{p.name}于{region}骄纵不法，"
                    f"侵夺民田，箠杀长吏，有司莫能制。",
                    subject=p.name,
                    subject_role=p.title or "藩王",
                )
                if p.reckless_count >= 3 and self.emperor_ab >= 3:
                    # 累三罚而废：爵除国除，发高墙
                    if p.title_name:
                        self.available_title_pools.setdefault(
                            p.title_rank, []
                        ).append(p.title_name)
                    p.title_name = ""
                    p.has_title = False
                    p.title_rank = 0
                    self.record_person_event(
                        f"诏废{p.title or '藩王'}{p.name}为庶人，发高墙禁锢，"
                        f"国除，朝野称快。",
                        subject=p.name,
                        subject_role="废为庶人",
                    )

    def clan_regent_bonus(self):
        """辅政王对国运的年度加成（dynasty_logic.gamemin_dynasty 取用）。"""
        regent = self.get_person_by_id(self.clan_regent_pid) if self.clan_regent_pid else None
        if regent is not None and regent.is_alive and self.clan_regent_emperor_id == self.emperor_id:
            return self.CLAN_REGENT_BONUS
        return 0.0

    def gamemin_family_marriage_birth(self):
        """男系繁衍（明制）：全体成年宗室可育，生育率按爵位递减。

        人口闸门三重：在世宗室软/硬上限之外，另以**宗禄占岁入之比**
        收紧（finance.py 逐年结算 `_clan_stipend_ratio`，上一年之数）——
        宗禄困境内生为经济约束，明中叶「宗禄几近度支之半」之局由此涌现。
        末尾行公主下嫁之礼。
        """
        alive_count = sum(1 for p in self.people if p.is_alive)
        # 在世过多：仅皇帝与王爵可育，避免指数膨胀
        stipend_ratio = getattr(self, "_clan_stipend_ratio", 0.0)
        royals_only = (
            alive_count >= self.HARD_ALIVE_CAP
            or stipend_ratio >= self.STIPEND_RATIO_ROYALS_ONLY
        )
        dampen = (
            alive_count >= self.SOFT_ALIVE_CAP
            or stipend_ratio >= self.STIPEND_RATIO_DAMPEN
        )

        # 生育基础概率：皇帝 > 亲王 > 郡王 > 将军 > 中尉
        rank_chance = {
            1: 0.12, 2: 0.08,
            3: 0.05, 4: 0.05, 5: 0.05,
            6: 0.03, 7: 0.03, 8: 0.03,
        }

        for p in list(self.people):
            if not p.is_alive or p.gender != "M":
                continue

            is_emperor = (p.id == self.current_emperor_pid)
            if not is_emperor:
                # 宗室须已受封（或为待袭之世子/长子）方开府生育
                if p.title_rank <= 0 or p.title_rank > 8:
                    continue
                if not p.has_title and not p.is_heir:
                    continue
                if royals_only and p.title_rank > 2:
                    continue

            max_age = 50 if is_emperor else 45
            if p.age < 16 or p.age > max_age:
                continue

            existing_sons = [self.get_person_by_id(cid) for cid in p.children]
            existing_sons = [s for s in existing_sons if s and s.gender == "M"]
            living_sons = [s for s in existing_sons if s.is_alive]
            if is_emperor:
                son_cap = self.MAX_LIVING_SONS
            elif p.title_rank in (1, 2):
                son_cap = 4
            else:
                son_cap = 3
            if len(living_sons) >= son_cap:
                continue
            if not is_emperor and len(existing_sons) >= son_cap:
                continue

            if is_emperor:
                # 无子在朝，求嗣愈切：广选妃嫔以广皇嗣，免中道嗣绝
                chance = 0.5 if not living_sons else 0.3
            else:
                chance = rank_chance.get(p.title_rank, 0.03)
            if dampen:
                chance *= 0.5

            if random.random() < chance:
                child_rank = self.child_rank_for(p, len(existing_sons))
                self.try_spawn_child(p, child_rank)

                if is_emperor and len(existing_sons) == 0 and random.random() < 0.12:
                    self.try_spawn_child(p, 1)

        self._princess_marriage_yearly()

    def _princess_marriage_yearly(self):
        """公主下嫁：及笄未字之公主，择俊彦尚主（驸马都尉）。"""
        for p in self.people:
            if (
                p.is_alive and p.gender == "F"
                and p.female_rank >= 1 and not p.married
                and self.PRINCESS_MARRIAGE_MIN_AGE <= p.age <= self.PRINCESS_MARRIAGE_MAX_AGE
                and random.random() < 0.3
            ):
                fuma = self.generate_minister_name()
                p.married = fuma
                label = FEMALE_RANK_LABEL.get(p.female_rank, "宗女")
                if p.female_rank == 1:
                    self.record_person_event(
                        f"以{fuma}为驸马都尉，尚{p.name}（公主），赐第完婚。",
                        subject=p.name,
                        subject_role="公主",
                    )
                else:
                    self.record_person_event(
                        f"以{fuma}为仪宾，尚{p.name}（{label}），赐婚如仪。",
                        subject=p.name,
                        subject_role=label,
                    )

    def find_marriageable_princess(self, min_age, max_age):
        """择可字之公主（和亲之选）：帝女或宗女之已封公主者。"""
        candidates = [
            p for p in self.people
            if p.is_alive and p.gender == "F" and p.female_rank >= 1
            and not p.married and min_age <= p.age <= max_age
        ]
        if not candidates:
            return None
        # 帝女亲者和亲最切（不得已而用宗女），先取帝女
        emperor_daughters = [
            p for p in candidates
            if (father := self.get_person_by_id(p.father_id))
            and father.id == self.current_emperor_pid
        ]
        pool = emperor_daughters or candidates
        pool.sort(key=lambda p: (p.age, p.id))
        return pool[0]
