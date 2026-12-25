# -*- coding: utf-8 -*-
"""嫡长继承、代位、储君、兄终弟及与皇位继承人查找。"""
from dynasty import flavor as fl


class SuccessionMixin:
    """嫡长继承、代位、储君、兄终弟及与皇位继承人查找。"""

    def get_sons_by_birth(self, person, alive_only=True):
        """嫡长序：嫡出（皇后所生，is_diborn）先于庶出，再按出生年、id。

        帝系子女生母由 family._pick_child_mother 落库；无嫡出时即为
        原长幼序（非帝宗室不记嫡庶，概从长幼）。同年出生先生成者为长。
        """
        sons = []
        for child_id in person.children:
            child = self.get_person_by_id(child_id)
            if child and child.gender == "M":
                if alive_only and not child.is_alive:
                    continue
                sons.append(child)
        sons.sort(key=lambda c: (
            0 if getattr(c, "is_diborn", False) else 1,
            c.birth_year,
            c.id,
        ))
        return sons

    def get_eldest_living_son(self, person):
        sons = self.get_sons_by_birth(person, alive_only=True)
        return sons[0] if sons else None

    def find_heir_of_line(self, person, exclude_ids=None):
        """
        嫡长子继承（含代位继承）：
        诸子按出生序；长子在则长子继；长子已故则长子之长子（孙）代位，以此类推。
        exclude_ids：不可入选者（如现任皇帝/储君），被排除者整支跳过。
        """
        exclude_ids = exclude_ids or ()
        seen = {person.id}
        pending = list(reversed(self.get_sons_by_birth(person, alive_only=False)))
        while pending:
            son = pending.pop()
            if son.id in exclude_ids or son.id in seen:
                continue
            seen.add(son.id)
            if son.is_alive:
                return son
            pending.extend(reversed(self.get_sons_by_birth(son, alive_only=False)))
        return None

    def find_title_heir_of_line(
        self, person, exclude_ids=None, legacy_deposed_ids=None,
    ):
        """宗爵专用：帝储整支避让，罪废仅跳过本人，未受罚后裔仍可代位。

        只沿现有 children 父链；过继者属于嗣父，不借 adopted_from
        回本生支。皇位/储位仍用不含罪废政策的 find_heir_of_line。
        """
        exclude_ids = exclude_ids or ()
        if legacy_deposed_ids is None:
            legacy_deposed_ids = self._legacy_title_deposition_index()
        seen = {person.id}
        pending = list(reversed(self.get_sons_by_birth(person, alive_only=False)))
        while pending:
            son = pending.pop()
            if son.id in exclude_ids or son.id in seen:
                continue
            seen.add(son.id)
            if son.is_alive and not self._is_title_deposed(son, legacy_deposed_ids):
                return son
            pending.extend(reversed(self.get_sons_by_birth(son, alive_only=False)))
        return None

    def update_heirs(self):
        # 明制：仅皇帝与亲王/郡王有储贰（皇太子、王世子、王长子）；
        # 将军中尉无封国无承袭，不标世子
        # 先清空在世者旧标记（已故者保留，供当年身后谥号用），再重标正统
        legacy_deposed_ids = self._legacy_title_deposition_index()
        for p in self.people:
            if p.is_alive:
                p.is_heir = False
        for p in self.people:
            is_current_emperor = (p.id == self.current_emperor_pid)
            has_fief = p.is_alive and p.has_title and p.title_rank in (1, 2)
            if p.gender == "M" and (has_fief or is_current_emperor):
                if is_current_emperor:
                    rightful = self.find_heir_of_line(p)
                else:
                    exclude = {pid for pid in (self.current_emperor_pid, self.next_emperor_pid)
                               if pid is not None}
                    rightful = self.find_title_heir_of_line(
                        p, exclude_ids=exclude,
                        legacy_deposed_ids=legacy_deposed_ids,
                    )
                if rightful and rightful.is_alive:
                    rightful.is_heir = True

    def update_crown_prince(self):
        self.update_heirs()
        self.next_emperor_pid = None

        emp = self.get_person_by_id(self.current_emperor_pid) if self.current_emperor_pid else None
        if not emp:
            return

        # 旧档可确定的前朝残值：已即位者本人不可能仍是本帝的储君。
        # 其余缓存不猜归属；无嗣或暂缺候选本身不代表换代。
        if getattr(self, "crown_prince_pid", None) == emp.id:
            self.crown_prince_pid = None

        # 储君 = 皇帝嫡长子（在世诸子中出生最早者）；若长子已故则由长子一系代位
        rightful = self.find_heir_of_line(emp)

        # 撤去非正统的「太子」头衔
        for p in self.people:
            if p.is_alive and p.title == "太子":
                if not rightful or p.id != rightful.id:
                    p.title = ""
                    p.title = self.format_alive_title(p)

        if not rightful or not rightful.is_alive:
            return

        # 太子收回私封，专任储君
        if rightful.title_name and rightful.has_title:
            self.available_title_pools.setdefault(rightful.title_rank, []).append(rightful.title_name)
            rightful.has_title = False
            rightful.title_name = ""

        rightful.is_heir = True
        rightful.title = "太子"
        self.next_emperor_pid = rightful.id

        # 册储纪事：储位易人（初立/更立/皇太孙）方纪，帝崩之年不书
        prev_pid = getattr(self, "crown_prince_pid", None)
        if rightful.id != prev_pid and self._crown_announce_ok():
            is_sun = rightful.father_id != emp.id
            self.record_person_event(
                fl.crown_prince_text(
                    rightful.name,
                    "sun" if is_sun else "son",
                    bool(getattr(rightful, "is_diborn", False)),
                    first=(prev_pid is None),
                ),
                subject=rightful.name,
                subject_role="皇太孙" if is_sun else "皇太子",
            )
        self.crown_prince_pid = rightful.id

    def _crown_announce_ok(self):
        """册储纪事门槛：国祚延续、君在位（崩年不书，免与新君纪事相犯）。"""
        emp = self.get_person_by_id(self.current_emperor_pid) if self.current_emperor_pid else None
        return bool(self.ongame and not self.emperor_die and emp and emp.is_alive)

    def find_collateral_successor(self, deceased):
        """
        无直系男嗣时：兄终弟及，再及侄；再向上寻叔伯一系。
        严格按父系、出生顺序，不按年龄乱序挑人。
        """
        if not deceased:
            return None

        # 1) 已故皇帝的男系后裔（含代位）——调用方通常已查过，此处再兜底
        heir = self.find_heir_of_line(deceased)
        if heir and heir.id != deceased.id:
            return heir.id

        # 2) 自本人向上：先尽诸弟及其后裔，再及更旁的兄弟支
        current = deceased
        visited_fathers = set()
        while current and current.father_id is not None:
            father = self.get_person_by_id(current.father_id)
            if not father or father.id in visited_fathers:
                break
            visited_fathers.add(father.id)

            brothers = self.get_sons_by_birth(father, alive_only=False)
            # 定位 current 在兄弟中的位置，优先「弟」及其后裔（兄终弟及）
            idx = next((i for i, b in enumerate(brothers) if b.id == current.id), None)
            if idx is not None:
                for bro in brothers[idx + 1:]:
                    if bro.is_alive and bro.id != deceased.id:
                        return bro.id
                    line_heir = self.find_heir_of_line(bro)
                    if line_heir and line_heir.id != deceased.id:
                        return line_heir.id

                # 诸弟绝：再看兄长一系（兄已故时其孙可继）
                for bro in brothers[:idx]:
                    if bro.id == deceased.id:
                        continue
                    if bro.is_alive:
                        return bro.id
                    line_heir = self.find_heir_of_line(bro)
                    if line_heir and line_heir.id != deceased.id:
                        return line_heir.id

            current = father

        # 3) 仍无：宗室在世男丁，按代数升序、同代按出生序
        candidates = [
            p for p in self.people
            if p.is_alive and p.gender == "M" and p.id != deceased.id
        ]
        if not candidates:
            return None
        candidates.sort(key=lambda x: (x.generation, x.birth_year, x.id))
        return candidates[0].id

    def find_successor(self):
        self.update_crown_prince()
        if self.next_emperor_pid:
            p = self.get_person_by_id(self.next_emperor_pid)
            if p and p.is_alive:
                return self.next_emperor_pid

        emp = self.get_person_by_id(self.current_emperor_pid) if self.current_emperor_pid else None
        if emp:
            # 直系嫡长（含代位）
            heir = self.find_heir_of_line(emp)
            if heir:
                return heir.id
            return self.find_collateral_successor(emp)
        return self.find_collateral_successor(emp)
