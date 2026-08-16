# -*- coding: utf-8 -*-
"""宗室人物查询、衰老死亡、婚育、过继、封国汇总。"""
import random
from dynasty.models import Person


class FamilyMixin:
    """宗室人物查询、衰老死亡、婚育、过继、封国汇总。"""

    # 人物过多时裁剪；明制全体成年宗室可育，生育率按爵位递减；在世过多时收紧
    PRUNE_THRESHOLD = 160
    MAX_LIVING_SONS = 5
    SOFT_ALIVE_CAP = 80
    HARD_ALIVE_CAP = 140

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
        # 仅男系：明制八等 1 亲王 … 8 奉国中尉；奉国中尉之子仍为奉国中尉
        child_gen = father.generation + 1
        child_name = self.get_random_name("M", generation=child_gen)
        child = Person(self.next_pid, child_name, "M", self.year, father.id, None, child_gen)
        child.title_rank = max(0, min(int(child_rank), 8))

        self._register_person(child)
        father.children.append(child.id)
        self.next_pid += 1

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

    def gamemin_family_marriage_birth(self):
        """男系繁衍（明制）：全体成年宗室可育，生育率按爵位递减。"""
        alive_count = sum(1 for p in self.people if p.is_alive)
        # 在世过多：仅皇帝与王爵可育，避免指数膨胀
        royals_only = alive_count >= self.HARD_ALIVE_CAP
        dampen = alive_count >= self.SOFT_ALIVE_CAP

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
