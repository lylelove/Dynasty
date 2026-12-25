# -*- coding: utf-8 -*-
"""宗室人物查询、衰老死亡、婚育、过继、封国汇总与宗室政治。"""
import random
from types import SimpleNamespace
from dynasty import flavor as fl
from dynasty.models import Person, FEMALE_RANK_LABEL


class FamilyMixin:
    """宗室人物查询、衰老死亡、婚育、过继、封国汇总与宗室政治。"""

    # 人物过多时裁剪；明制全体成年宗室可育，生育率按爵位递减；在世过多时收紧
    PRUNE_THRESHOLD = 160
    MAX_LIVING_SONS = 5  # 名额只计在世儿子，已故者不再占生育名额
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
        dead_princes = []
        for p in self.people:
            if p.is_alive and p.id != self.current_emperor_pid:
                p.age += 1
                p.hp -= 1
                if p.hp <= 0:
                    p.is_alive = False
                    p.death_year = self.year
                    # 皇子夭折纪事：未之国之幼子（太子薨另有纪，之国后为宗室不书）
                    if (
                        p.gender == "M"
                        and p.father_id == self.current_emperor_pid
                        and p.age < 12
                        and not p.has_title
                        and p.title != "太子"
                    ):
                        dead_princes.append(p)
        for p in dead_princes:
            self.record_person_event(
                fl.prince_death_text(p.name, p.age),
                subject=p.name,
                subject_role="皇子",
            )

    def get_descendants(self, pid):
        descendants = []
        p = self.get_person_by_id(pid)
        pending = list(reversed(p.children)) if p else []
        seen = {pid}
        while pending:
            child_id = pending.pop()
            if child_id in seen:
                continue
            seen.add(child_id)
            descendants.append(child_id)
            child = self.get_person_by_id(child_id)
            if child:
                # 后进先出，仍按 children 原顺序深度优先展开。
                pending.extend(reversed(child.children))
        return descendants

    def check_extinct(self, pid):
        p = self.get_person_by_id(pid)
        if not p or p.gender != "M":
            return False

        # 绝嗣只需确认是否存在一名在世男性后裔；找到后即可停止遍历。
        pending = list(reversed(p.children))
        seen = {pid}
        while pending:
            descendant_id = pending.pop()
            if descendant_id in seen:
                continue
            seen.add(descendant_id)
            descendant = self.get_person_by_id(descendant_id)
            if not descendant:
                continue
            if descendant.gender == "M" and descendant.is_alive:
                return False
            # 保持与 get_descendants 相同的深度优先顺序，并防止谱系环路。
            pending.extend(reversed(descendant.children))

        return True

    def _legacy_title_deposition_index(self):
        """Index legacy structured deposition events for one title operation.

        The fallback marker is valid only for a unique person name and an
        event inside that person's lifetime. Build those facts in two passes
        so callers checking many heirs do not rescan the full roster and
        chronicle for every candidate.
        """
        people_by_name = {}
        duplicate_names = set()
        for person in self.people:
            name = person.name
            try:
                hash(name)
            except TypeError:
                continue  # Unhashable legacy names cannot be indexed; skip them.
            if name in people_by_name:
                duplicate_names.add(name)
            else:
                people_by_name[name] = person

        deposed_ids = set()
        for event in getattr(self, "event_happened", ()):
            if event.get("subject_role") != "废为庶人":
                continue
            name = event.get("subject")
            try:
                hash(name)
            except TypeError:
                continue  # Unhashable subjects are outside this index's policy.
            if name in duplicate_names:
                continue
            person = people_by_name.get(name)
            event_year = event.get("year")
            if (person is not None and type(event_year) is int
                    and person.birth_year <= event_year <= self.year
                    and (person.death_year < 0 or event_year <= person.death_year)):
                deposed_ids.add(person.id)
        return deposed_ids

    def _is_title_deposed(self, person, legacy_deposed_ids=None):
        """罪废只及本人，不由无爵、累计不法次数或父系身份推断。

        新局在实际废爵时置标记，动态字段随 Person 原样入档。旧档仅以
        明确的结构化「废为庶人」纪事补认，且姓名须唯一、年份在本人
        生存期内；重名、缺年、散文提及均不猜测，更不改写旧纪事。
        """
        if getattr(person, "title_deposed", False):
            return True
        if legacy_deposed_ids is not None:
            if person.id in legacy_deposed_ids:
                person.title_deposed = True
                return True
            return False
        if sum(p.name == person.name for p in self.people) != 1:
            return False
        for event in getattr(self, "event_happened", ()):
            if (event.get("subject_role") == "废为庶人"
                    and event.get("subject") == person.name
                    and type(event.get("year")) is int
                    and person.birth_year <= event["year"] <= self.year
                    and (person.death_year < 0 or event["year"] <= person.death_year)):
                person.title_deposed = True
                return True
        return False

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
                    # 已过继者不可再出继；旧档来源 ID 即使悬空也仍是有效标记。
                    if (child.father_id != sib.id
                            or getattr(child, "adopted_from", None) is not None):
                        continue
                    # 现任皇帝与储君不可出继旁支
                    if child.id in (self.current_emperor_pid, self.next_emperor_pid):
                        continue
                    if self._is_title_deposed(child):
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
        if getattr(adoptee, "adopted_from", None) is None:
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
        """裁剪无在世后裔的已故旁支；保留在世者、父系祖先及有效过继来源。"""
        if len(self.people) < self.PRUNE_THRESHOLD:
            return

        self._sync_fief_records()

        keep = set()
        for p in self.people:
            if (
                p.is_alive
                or p.miaohao
                or (p.gender == "F" and p.title_name)
                or p.id in (self.current_emperor_pid, self.next_emperor_pid)
            ):
                keep.add(p.id)
            elif p.title in ("皇帝", "太子"):
                keep.add(p.id)

        # 现任封国主（在世 has_title）已在 is_alive 中；补在世有爵者的封号链祖先即可

        # 祖先 / 过继来源都是人物详情所需的历史引用。只扩展到当前仍存在的
        # 人物，并对已访问 ID 去重，避免旧档悬空引用或异常环导致无界遍历。
        pending = list(keep)
        visited = set()
        while pending:
            pid = pending.pop()
            if pid in visited:
                continue
            visited.add(pid)
            p = self.get_person_by_id(pid)
            if not p:
                continue
            for parent_id in (p.father_id, getattr(p, "adopted_from", None)):
                if parent_id is None or parent_id in keep:
                    continue
                if self.get_person_by_id(parent_id) is not None:
                    keep.add(parent_id)
                    pending.append(parent_id)

        if len(keep) >= len(self.people):
            return

        self.people = [p for p in self.people if p.id in keep]
        for p in self.people:
            p.children = [c for c in p.children if c in keep]
        self.rebuild_people_index()

    def collect_fiefs(self):
        """按稳定封次汇总；国除、改袭和同名再授不覆写历任。"""
        self._sync_fief_records()
        result = []
        for record in self.fief_records.values():
            nodes = self.fief_lineage_people(record["id"])
            holders = [nodes[t["pid"]] for t in record["terms"]]
            current = None
            if not record["closed"]:
                last = record["terms"][-1]
                person = self.get_person_by_id(last["pid"])
                if last["end_year"] is None and person and person.is_alive:
                    current = person
            result.append({
                "id": record["id"], "name": record["name"],
                "rank": record["rank"], "region": record["region"],
                "holders": holders, "current": current,
                "terms": record["terms"], "reason": record["reason"],
                "alive_count": sum(h.is_alive for h in holders),
                "total_count": len(holders), "extinct": current is None,
            })
        result.sort(key=lambda e: (
            0 if not e["extinct"] else 1,
            e["rank"] or 9,
            e["name"], e["id"],
        ))
        return result

    def _fief_record_for_holder(self, pid):
        for record in self.fief_records.values():
            if (not record["closed"] and record["terms"]
                    and record["terms"][-1]["pid"] == pid
                    and record["terms"][-1]["end_year"] is None):
                return record
        return None

    def _fief_person_snapshot(self, person):
        # 不保留 Person 引用或完整后裔，历史账不能阻止正常裁剪。
        return {key: getattr(person, key) for key in (
            "id", "name", "father_id", "birth_year", "death_year", "gender",
            "generation", "age", "is_alive", "shihao", "miaohao",
        )}

    def _append_fief_term(self, record, person, *, inferred=False):
        record["terms"].append({
            "pid": person.id, "start_year": None if inferred else self.year,
            "end_year": None, "reason": "", "inferred": inferred,
        })
        pending, seen = person, set()
        while pending and pending.id not in seen:
            seen.add(pending.id)
            record["people"][str(pending.id)] = self._fief_person_snapshot(pending)
            if pending.id == record["root_id"]:
                break
            pending = self.get_person_by_id(pending.father_id)

    def _open_fief(self, person, *, inferred=False):
        # 人物编号不复用；同一人日后再受同号也必须是另一封次。
        prefix = f"fief:{person.id}:"
        number = 1
        while f"{prefix}{number}" in self.fief_records:
            number += 1
        key = f"{prefix}{number}"
        record = {
            "id": key, "name": person.title_name, "rank": person.title_rank,
            "region": getattr(person, "fief_region", ""), "root_id": person.id,
            "terms": [], "people": {}, "closed": False,
            "closed_year": None, "reason": "",
        }
        self.fief_records[key] = record
        self._append_fief_term(record, person, inferred=inferred)
        return record

    def _end_fief_term(self, record, pid, reason):
        term = record["terms"][-1]
        if term["pid"] == pid and term["end_year"] is None:
            person = self.get_person_by_id(pid)
            if person:
                record["people"][str(pid)] = self._fief_person_snapshot(person)
            term.update(end_year=self.year, reason=reason)

    def _close_fief(self, person, reason):
        record = self._fief_record_for_holder(person.id)
        if record:
            self._end_fief_term(record, person.id, reason)
            record.update(closed=True, closed_year=self.year, reason=reason)

    def _sync_fief_records(self):
        """兼容旧档，仅按现存明确封号与法定父链重建，不推测丢失经历。

        账上任次与人物爵禄独立；帝位/储位等外部路径清爵后，只关闭
        已记录任次，不改人物、岁禄或爵名池。无记录旧人不猜授封年。
        """
        if not hasattr(self, "fief_records"):
            self.fief_records = {}
        known = {term["pid"] for r in self.fief_records.values() for term in r["terms"]}
        candidates = [p for p in self.people if p.gender == "M"
                      and p.title_name and p.title_rank in (1, 2) and p.id not in known]
        candidates.sort(key=lambda p: (p.generation, p.birth_year, p.id))
        for person in candidates:
            # 只沿仍存在的父链连接同号历任；无证据的同名旁支另立封次。
            ancestor, seen, record = self.get_person_by_id(person.father_id), set(), None
            while ancestor and ancestor.id not in seen:
                seen.add(ancestor.id)
                for candidate in self.fief_records.values():
                    if (candidate["name"] == person.title_name
                            and candidate["rank"] == person.title_rank
                            and any(t["pid"] == ancestor.id for t in candidate["terms"])):
                        record = candidate
                        break
                if record:
                    break
                ancestor = self.get_person_by_id(ancestor.father_id)
            if record and not record["closed"]:
                # 父链只能证明先后，不能证明具体受封/结束年份。
                previous = record["terms"][-1]
                previous.update(end_year=None, reason="旧档承袭")
                self._append_fief_term(record, person, inferred=True)
            else:
                self._open_fief(person, inferred=True)
        for record in self.fief_records.values():
            for pid in list(record["people"]):
                person = self.get_person_by_id(int(pid))
                if person:
                    record["people"][pid] = self._fief_person_snapshot(person)
            if record["closed"] or not record["terms"]:
                continue
            last = record["terms"][-1]
            person = self.get_person_by_id(last["pid"])
            if not person or not (person.has_title and person.title_name == record["name"]
                                     and person.title_rank == record["rank"]):
                reason = "离封" if person and person.is_alive else "绝封"
                if person:
                    self._end_fief_term(record, person.id, reason)
                inferred = last["pid"] not in known
                if inferred:
                    last["end_year"] = None
                record.update(closed=True, closed_year=None if inferred else self.year,
                              reason=reason)

    def _resolve_fief_record(self, key):
        record = self.fief_records.get(key)
        if record is not None:
            return record
        # 旧调用允许唯一封名；同名多封次绝不静默跳往另一支。
        matches = [r for r in self.fief_records.values() if r["name"] == key]
        return matches[0] if len(matches) == 1 else None

    def fief_lineage_people(self, key):
        record = self._resolve_fief_record(key)
        if not record:
            return {}
        nodes = {}
        for snapshot in record["people"].values():
            values = dict(snapshot)
            values.update(children=[], title="", extinct=False, is_heir=False)
            nodes[values["id"]] = SimpleNamespace(**values)
        for node in nodes.values():
            parent = nodes.get(node.father_id)
            if parent:
                parent.children.append(node.id)

        # 账只保存封次任次及其必要祖先，不能把后来出生的合法男系支裔
        # 写进历史账；但只要封次始封根仍在当前人口中，宗藩树应保持旧界面
        # 的可见性，展示其仍存在的男系儿孙（含尚未袭爵的世子）。
        live_root = self.get_person_by_id(record["root_id"])
        visited = set()

        def merge_live_branch(person):
            if not person or person.id in visited or person.gender != "M":
                return
            visited.add(person.id)
            snapshot = self._fief_person_snapshot(person)
            node = nodes.get(person.id)
            if node is None:
                snapshot.update(children=[], title="", extinct=False, is_heir=False)
                node = nodes[person.id] = SimpleNamespace(**snapshot)
            else:
                for field, value in snapshot.items():
                    setattr(node, field, value)
                node.children = []
            for child_id in person.children:
                child = self.get_person_by_id(child_id)
                if child and child.gender == "M":
                    merge_live_branch(child)
                    if child.id in nodes:
                        node.children.append(child.id)

        merge_live_branch(live_root)
        return nodes

    def find_fief_lineage_root(self, key):
        """返回指定封次的始封者；已裁剪者仅给无可点击人物链接的快照。"""
        self._sync_fief_records()
        record = self._resolve_fief_record(key)
        return self.fief_lineage_people(key).get(record["root_id"]) if record else None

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
            mother, diborn = self._pick_child_mother(child_gender=gender)
            child.mother_name = mother
            child.is_diborn = diborn
            if gender == "M":
                # 皇子诞生纪事：嫡庶与生母有据，首子尤书
                living_sons_before = sum(
                    1 for cid in father.children
                    if (s := self.get_person_by_id(cid)) and s.gender == "M"
                )
                self.record_person_event(
                    fl.prince_birth_text(child.name, mother, diborn, living_sons_before == 0),
                    subject=child.name,
                    subject_role="皇子",
                )

        self._register_person(child)
        father.children.append(child.id)
        self.next_pid += 1

    def _pick_child_mother(self, child_gender="M"):
        """帝系子女生母：皇后所出为嫡（约半），诸妃次之，媵妾无名。

        返回 (生母名, 是否嫡出)。妃所出者加宠其母，宠极则进位
        （见 harem._harem_mother_boost）；实际性别仅供出生晋位文案使用。
        """
        # 后宫尚未册立或旧档处于待换代状态时，不沿用上一代后妃。
        if self.harem_last_emperor_id != self.emperor_id:
            return "", False
        empress = getattr(self, "empress_name", "") or ""
        consorts = [
            c for c in (getattr(self, "consorts", None) or [])
            if isinstance(c, dict) and c.get("name")
        ]
        r = random.random()
        if empress and r < 0.50:
            return empress, True
        if consorts and r < 0.85:
            mother = random.choice(consorts)
            self._harem_mother_boost(
                mother["name"], consort=mother, child_gender=child_gender,
            )
            return mother["name"], False
        # 旧档／旧接口可能只有姓名视图；同名时 harem 的兼容按名入口
        # 会拒绝猜测加宠，但仍保留原有生母姓名记录行为。
        consort_names = getattr(self, "consort_names", None) or []
        if consort_names and r < 0.85:
            mother_name = random.choice(consort_names)
            self._harem_mother_boost(mother_name, child_gender=child_gender)
            return mother_name, False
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

    def _living_male_lineage_ancestors(self):
        """Return men with at least one living male descendant in their male line.

        Build this once for the annual birth pass by walking each living man's
        father chain, stopping at women, missing records, cycles, or an ancestor
        chain already accounted for. A daughter and her sons therefore never
        continue their mother's paternal line.
        """
        ancestors = set()
        for person in self.people:
            if not person.is_alive or person.gender != "M":
                continue
            parent_id = person.father_id
            visited = set()
            while parent_id is not None and parent_id not in visited:
                if parent_id in ancestors:
                    break
                visited.add(parent_id)
                parent = self.get_person_by_id(parent_id)
                if not parent or parent.gender != "M":
                    break
                ancestors.add(parent.id)
                parent_id = parent.father_id
        return ancestors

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
                    self._sync_fief_records()
                    self._close_fief(p, "罪废国除")
                    p.title_deposed = True
                    p.__dict__.pop("pending_title_rank", None)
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
        但 rank 3–8 中尚无存活男系后裔者，在这些压力下仍保留原概率，
        不保证生育，也不改变其余资格或存活儿子上限。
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
        living_male_lineage_ancestors = (
            self._living_male_lineage_ancestors() if dampen or royals_only else set()
        )

        # 生育基础概率：皇帝 > 亲王 > 郡王 > 将军 > 中尉
        rank_chance = {
            1: 0.12, 2: 0.08,
            3: 0.08, 4: 0.08, 5: 0.08,
            6: 0.06, 7: 0.06, 8: 0.06,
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

            # Population/stipend pressure may close cadet branches entirely;
            # let an otherwise eligible rank 3–8 man without a living male-line
            # descendant retain his ordinary chance to reproduce. This is not
            # a guarantee, and does not change eligibility or son caps.
            lineage_exception = (
                (dampen or royals_only) and not is_emperor and 3 <= p.title_rank <= 8
                and p.id not in living_male_lineage_ancestors
            )
            if not is_emperor and royals_only and p.title_rank > 2 and not lineage_exception:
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
            if is_emperor:
                # 无子在朝，求嗣愈切：广选妃嫔以广皇嗣，免中道嗣绝
                chance = 0.5 if not living_sons else 0.3
            else:
                chance = rank_chance.get(p.title_rank, 0.03)
            if dampen and not lineage_exception:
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
