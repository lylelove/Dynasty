"""A07-F1: a legally adopted nephew must not be taken from his new branch."""

import json
import random

import pytest

from dynasty.mixins.family import FamilyMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.mixins.succession import SuccessionMixin
from dynasty.mixins.titles import TitlesMixin
from dynasty.models import Person
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class AdoptionEligibilityGame(
    FamilyMixin, SuccessionMixin, TitlesMixin, PersistenceMixin,
    GameStateMixin, ResourcesMixin, HaremMixin,
):
    def __init__(self):
        self.init_game_state()
        self.year = 100
        self.events = []

    def record_person_event(self, text, **kwargs):
        # The only replaced boundary: retain chronicle output without Qt.
        self.events.append((text, kwargs))


@pytest.fixture(autouse=True)
def preserve_random_state():
    state = random.getstate()
    random.seed(20261201)
    yield
    random.setstate(state)


def add_person(game, pid, *, father_id=None, age=30, gender="M"):
    father = game.get_person_by_id(father_id)
    person = Person(pid, f"宗{pid}", gender, game.year - age,
                    father_id, None, father.generation + 1 if father else 1)
    person.age = age
    person.hp = 60
    game._register_person(person)
    if father:
        father.children.append(pid)
    game.next_pid = max(game.next_pid, pid + 1)
    return person


def three_brothers():
    game = AdoptionEligibilityGame()
    emperor = add_person(game, 1, age=70)
    game.current_emperor_pid = emperor.id
    first = add_person(game, 2, father_id=1, age=45)
    donor = add_person(game, 3, father_id=1, age=43)
    second = add_person(game, 4, father_id=1, age=41)
    for prince in (first, donor, second):
        prince.title_rank = 1
    # Real resources, pool consumption, enfeoffment and province assignment.
    game._grant_initial_titles()
    assert [p.title_name for p in (first, donor, second)] == ["秦", "晋", "齐"]
    child = add_person(game, 5, father_id=donor.id, age=9)
    child.title_rank = 2
    child.is_heir = True
    game.events.clear()
    return game, first, donor, second, child


def die_and_inherit(game, prince):
    prince.is_alive = False
    prince.death_year = game.year
    game._inherit_fief(prince)


def assert_first_branch_intact(game, first, donor, child):
    assert first.children == [child.id]
    assert child.id not in donor.children
    assert (child.father_id, child.adopted_from) == (first.id, donor.id)
    assert (child.title_name, child.title_rank, child.has_title) == ("秦", 1, True)
    assert child.fief_region == first.fief_region
    assert game.format_alive_title(child) == "秦王"
    assert not first.has_title and not child.is_heir
    assert first.extinct is game.check_extinct(first.id) is False
    assert "秦" not in game.available_title_pools[1]


def test_repeat_adoption_preserves_first_fief_and_extinguishes_only_second():
    game, first, donor, second, child = three_brothers()
    die_and_inherit(game, first)
    assert_first_branch_intact(game, first, donor, child)
    assert len(game.events) == 1
    assert game.events[0][1] == {"subject": child.name, "subject_role": "秦王"}
    assert game.find_adoptee(second) is None
    die_and_inherit(game, second)

    assert_first_branch_intact(game, first, donor, child)
    assert second.children == [] and not second.has_title
    assert second.extinct is game.check_extinct(second.id) is True
    assert game.available_title_pools[1].count("齐") == 1
    assert len(game.events) == 2
    assert game.events[-1][1] == {"subject": second.name, "subject_role": "齐王"}


def test_another_eligible_nephew_can_inherit_without_stealing_first():
    game, first, donor, second, child = three_brothers()
    die_and_inherit(game, first)
    other = add_person(game, 6, father_id=donor.id, age=7)
    other.title_rank = 2
    assert game.find_adoptee(second) is other
    die_and_inherit(game, second)
    assert_first_branch_intact(game, first, donor, child)
    assert second.children == [other.id] and not second.extinct
    assert not game.check_extinct(second.id)
    assert (other.father_id, other.adopted_from) == (second.id, donor.id)
    assert (other.title_name, other.title_rank, other.has_title) == ("齐", 1, True)
    assert other.fief_region == second.fief_region
    assert "齐" not in game.available_title_pools[1]


@pytest.mark.parametrize("marker", ["existing", "dangling", "zero", "default", "missing"])
def test_legacy_json_adoption_markers_keep_their_meaning(marker, tmp_path):
    game, first, donor, _, child = three_brothers()
    payload = json.loads(json.dumps(game.build_save_payload(), ensure_ascii=False))
    fields = next(obj["f"] for obj in payload["objs"]
                  if obj["cls"] == "Person" and obj["f"].get("id") == child.id)
    expected = {"existing": donor.id, "dangling": 999, "zero": 0, "default": None}
    if marker == "missing":
        fields.pop("adopted_from")
    else:
        fields["adopted_from"] = expected[marker]
    legacy_path = tmp_path / "legacy-adoption.json"
    legacy_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    restored = AdoptionEligibilityGame()
    restored.load_game_from_path(legacy_path)
    loaded = restored.get_person_by_id(child.id)
    recipient = restored.get_person_by_id(first.id)
    if marker in ("existing", "dangling", "zero"):
        assert loaded.adopted_from == expected[marker]
        assert restored.find_adoptee(recipient) is None
        die_and_inherit(restored, recipient)
        assert loaded.father_id == donor.id
        assert recipient.extinct and recipient.children == []
        assert not recipient.has_title and "秦" in restored.available_title_pools[1]
    else:
        assert getattr(loaded, "adopted_from", None) is None
        assert restored.find_adoptee(recipient) is loaded
        die_and_inherit(restored, recipient)
        assert_first_branch_intact(restored, recipient,
                                   restored.get_person_by_id(donor.id), loaded)

    saved_path = tmp_path / "after-inheritance.json"
    saved = restored.save_game_to_path(saved_path)
    saved_fields = next(obj["f"] for obj in saved["objs"]
                        if obj["cls"] == "Person" and obj["f"].get("id") == child.id)
    expected_origin = donor.id if marker in ("default", "missing") else expected[marker]
    assert saved_fields["adopted_from"] == expected_origin
    reloaded = AdoptionEligibilityGame()
    reloaded.load_game_from_path(saved_path)
    reloaded_child = reloaded.get_person_by_id(child.id)
    assert reloaded_child.adopted_from == expected_origin
    if marker in ("default", "missing"):
        assert_first_branch_intact(reloaded, reloaded.get_person_by_id(first.id),
                                   reloaded.get_person_by_id(donor.id), reloaded_child)
        assert reloaded.find_adoptee(reloaded.get_person_by_id(4)) is None
    else:
        assert reloaded_child.father_id == donor.id
        assert child.id in reloaded.get_person_by_id(donor.id).children
        assert reloaded.get_person_by_id(first.id).children == []


@pytest.mark.parametrize("origin", [3, 999, 0])
def test_apply_adoption_does_not_overwrite_an_existing_origin(origin):
    game, first, donor, _, child = three_brothers()
    child.adopted_from = origin
    game.apply_adoption(first, child)
    assert child.adopted_from == origin
    assert child.father_id == first.id
    assert first.children == [child.id]
    assert child.id not in donor.children


def test_missing_runtime_attribute_is_treated_as_not_previously_adopted():
    game, first, _, _, child = three_brothers()
    del child.adopted_from
    assert game.find_adoptee(first) is child


@pytest.mark.parametrize("office", ["current_emperor_pid", "next_emperor_pid"])
def test_emperor_and_crown_prince_remain_ineligible(office):
    game, first, _, _, child = three_brothers()
    setattr(game, office, child.id)
    assert game.find_adoptee(first) is None


@pytest.mark.parametrize("reason", ["female", "dead", "stale_parent", "female_sibling",
                                    "unrelated_sibling", "missing_child", "no_parent"])
def test_other_existing_candidate_constraints_remain_in_force(reason):
    game, first, donor, _, child = three_brothers()
    if reason == "female":
        child.gender = "F"
    elif reason == "dead":
        child.is_alive = False
    elif reason == "stale_parent":
        child.father_id = first.id
    elif reason == "female_sibling":
        donor.gender = "F"
    elif reason == "unrelated_sibling":
        donor.father_id = None
    elif reason == "missing_child":
        donor.children = [999]
    else:
        first.father_id = None
    assert game.find_adoptee(first) is None


def test_candidate_sorting_still_prefers_untitled_then_older_and_is_stable():
    game, first, donor, _, young = three_brothers()
    titled = add_person(game, 6, father_id=donor.id, age=35)
    titled.has_title = True
    older = add_person(game, 7, father_id=donor.id, age=25)
    tied = add_person(game, 8, father_id=donor.id, age=25)
    assert game.find_adoptee(first) is older
    older.is_alive = False
    assert game.find_adoptee(first) is tied
    tied.is_alive = False
    assert game.find_adoptee(first) is young
    young.is_alive = False
    assert game.find_adoptee(first) is titled
