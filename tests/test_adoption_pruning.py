"""Adoption-origin retention during the real population-pruning pass."""

from dynasty.mixins.family import FamilyMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.mixins.succession import SuccessionMixin
from dynasty.mixins.titles import TitlesMixin
from dynasty.models import Person
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class AdoptionPruningGame(
    FamilyMixin, SuccessionMixin, TitlesMixin, PersistenceMixin,
    GameStateMixin, ResourcesMixin, HaremMixin,
):
    def __init__(self):
        self.init_game_state()
        self.year = 100
        self.events = []

    def record_person_event(self, text, **kwargs):
        self.events.append((text, kwargs))


def add_person(game, pid, *, father_id=None, alive=False, age=30,
               generation=1):
    person = Person(pid, f"宗{pid}", "M", game.year - age,
                    father_id, None, generation)
    person.age = age
    person.hp = 50
    person.is_alive = alive
    person.death_year = -1 if alive else game.year - 1
    game._register_person(person)
    if father_id is not None:
        game.get_person_by_id(father_id).children.append(pid)
    game.next_pid = max(game.next_pid, pid + 1)
    return person


def adopted_fief_case():
    game = AdoptionPruningGame()
    add_person(game, 1, alive=True)
    game.current_emperor_pid = 1
    root = add_person(game, 2, alive=True, age=60)
    donor = add_person(game, 3, father_id=2, age=30, generation=2)
    donor.is_heir = True
    donor.title = "秦王世子"
    recipient = add_person(game, 4, father_id=2, age=28, generation=2)
    recipient.is_alive = False
    recipient.death_year = game.year - 1
    recipient.title_rank = 2
    recipient.has_title = True
    recipient.title_name = "齐"
    recipient.shihao = "齐恭王"
    child = add_person(game, 5, father_id=3, alive=True, age=5, generation=3)
    child.title_rank = 1

    # 真正执行无后承封分支：择侄、apply_adoption、封号移交。
    game._inherit_fief(recipient)
    assert child.adopted_from == donor.id
    assert child.father_id == recipient.id
    assert child.id not in donor.children
    assert child.id in recipient.children
    assert recipient.id in root.children and recipient.father_id == root.id

    donor.is_alive = False
    donor.death_year = game.year
    for pid in range(6, 161):
        add_person(game, pid, father_id=2, alive=False, age=1, generation=2)
    assert len(game.people) == 160
    return game, root, donor, recipient, child


def test_real_adoption_pruning_retains_origin_and_json_roundtrip(tmp_path):
    game, root, donor, recipient, child = adopted_fief_case()
    game.prune_unimportant_people()

    # 同一个 donor 实体被保留且仍由 ID 索引到；嗣父关系不被改写。
    assert len(game.people) == 5
    assert game.get_person_by_id(donor.id) is donor
    assert donor in game.people
    assert game.people_by_id[donor.id] is donor
    assert game.get_person_by_id(child.id) is child
    assert child.adopted_from == donor.id
    assert child.father_id == recipient.id
    assert child.id not in donor.children
    assert child.id in recipient.children
    assert recipient.father_id == root.id and recipient.id in root.children

    # 实际 JSON 编码 / 解码路径，包含人物索引重建。
    target = tmp_path / "adoption.json"
    game.save_game_to_path(target)
    restored = AdoptionPruningGame()
    restored.load_game_from_path(target)
    restored_child = restored.get_person_by_id(child.id)
    restored_donor = restored.get_person_by_id(donor.id)
    restored_recipient = restored.get_person_by_id(recipient.id)
    assert restored_child.adopted_from == restored_donor.id
    assert restored.people_by_id[restored_donor.id] is restored_donor
    assert restored_child.father_id == restored_recipient.id
    assert restored_child.id in restored_recipient.children
    assert restored_child.id not in restored_donor.children


def test_pruning_still_removes_unreferenced_dead_people():
    game, _, _, _, _ = adopted_fief_case()
    unrelated_dead = game.get_person_by_id(160)
    game.prune_unimportant_people()

    assert game.get_person_by_id(unrelated_dead.id) is None
    assert len(game.people) < 160


def test_no_adoption_unrelated_dead_person_is_still_pruned():
    game = AdoptionPruningGame()
    alive = add_person(game, 1, alive=True)
    game.current_emperor_pid = alive.id
    for pid in range(2, 161):
        add_person(game, pid, alive=False, age=1)

    game.prune_unimportant_people()

    assert game.get_person_by_id(160) is None
    assert game.people == [alive]


def test_legacy_missing_or_dangling_adoption_origin_is_safe():
    game = AdoptionPruningGame()
    alive = add_person(game, 1, alive=True)
    alive.adopted_from = 999  # Old / malformed reference has no source object.
    for pid in range(2, 161):
        add_person(game, pid, alive=False, age=1)

    game.prune_unimportant_people()
    assert game.get_person_by_id(alive.id) is alive
    assert alive.adopted_from == 999
    assert len(game.people) == 1
