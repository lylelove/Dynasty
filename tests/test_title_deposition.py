"""A07-F4: actual third punishment persists through public clan-title stages.

Production Person, politics, dimensions, chronicles, title/succession, stipend
consumer and JSON persistence; only the politics probability draw is directed.
No application/Qt event loop, dependency changes or project save files.
"""
import copy
import json
import random

import pytest

from dynasty.mixins.dimensions import DimensionsMixin
from dynasty.mixins.emperor import EmperorMixin
from dynasty.mixins.events import EventsMixin
from dynasty.mixins.family import FamilyMixin
from dynasty.mixins.finance import FinanceMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.mixins.succession import SuccessionMixin
from dynasty.mixins.titles import TitlesMixin
from dynasty.models import Person
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class DepositionGame(
    FamilyMixin, SuccessionMixin, TitlesMixin, FinanceMixin, DimensionsMixin,
    EventsMixin, EmperorMixin, PersistenceMixin, GameStateMixin, ResourcesMixin,
    HaremMixin,
):
    def __init__(self):
        self.init_game_state()
        self.year = 100
        self.current_emperor_pid = 9999
        self.emperor_ab = 4
        self.event_happened = []


@pytest.fixture(autouse=True)
def preserve_random_state():
    state = random.getstate()
    random.seed(20261201)
    yield
    random.setstate(state)


def add_person(game, pid, *, father=None, age=30, rank=0):
    person = Person(pid, f"宗{pid}", "M", game.year - age,
                    father.id if father else None, None,
                    father.generation + 1 if father else 1)
    person.age, person.hp, person.ability = age, 60, 5
    person.title_rank = rank
    game._register_person(person)
    if father:
        father.children.append(pid)
    game.next_pid = max(game.next_pid, pid + 1)
    return person


def annual_titles(game):
    game.update_heirs()
    game.gamemin_family_shihao_titles()


def family():
    game = DepositionGame()
    father = add_person(game, 1, age=65, rank=1)
    annual_titles(game)
    elder = add_person(game, 2, father=father, age=40, rank=2)
    offender = add_person(game, 3, father=father, age=30, rank=2)
    offender.ability = 2
    annual_titles(game)
    assert father.title_name == "秦" and elder.is_heir
    assert offender.has_title and not offender.is_heir
    return game, father, elder, offender


def punish_three_times(game, offender, monkeypatch):
    original_name = offender.title_name
    with monkeypatch.context() as patch:
        # There are no eligible regent candidates (all abilities < 7).
        patch.setattr("dynasty.mixins.family.random.random", lambda: 0.0)
        for count in range(1, 4):
            game.year += 1
            game._clan_politics()
            assert offender.reckless_count == count
            if count < 3:
                assert offender.has_title and not game._is_title_deposed(offender)
    assert offender.title_deposed is True
    assert (offender.title_rank, offender.title_name, offender.has_title) == (0, "", False)
    assert original_name in game.available_title_pools[2]
    assert not hasattr(offender, "pending_title_rank")
    events = [e for e in game.event_happened if e.get("subject") == offender.name]
    assert len([e for e in events if "骄纵不法" in e["event"]]) == 3
    assert events[-1]["subject_role"] == "废为庶人"
    assert "国除" in events[-1]["event"] and "高墙禁锢" in events[-1]["event"]


def die(game, *people):
    for person in people:
        person.is_alive, person.death_year = False, game.year


def assert_unrestored(game, person):
    assert game._is_title_deposed(person)
    assert (person.title_rank, person.has_title, person.title_name) == (0, False, "")
    assert not person.is_heir
    assert not any(e.get("subject") == person.name and e.get("subject_role") in ("秦王", "晋王")
                   and "袭" in e["event"] for e in game.event_happened)


@pytest.mark.parametrize("replacement", ["none", "younger", "grandson"])
def test_real_third_punishment_then_father_and_elder_die(replacement, monkeypatch):
    game, father, elder, offender = family()
    punish_three_times(game, offender, monkeypatch)
    candidate = None
    if replacement == "younger":
        candidate = add_person(game, 4, father=father, age=5)
    elif replacement == "grandson":
        candidate = add_person(game, 4, father=offender, age=5)
    die(game, elder)
    game.year += 1
    game.update_heirs()
    assert not offender.is_heir
    if candidate:
        assert candidate.is_heir and candidate.title_rank == 0
    assert game._fiscal_expense() == 8.0  # Only the living father, not offender.
    die(game, father)
    annual_titles(game)
    annual_titles(game)
    assert_unrestored(game, offender)
    assert not father.has_title
    if candidate:
        assert (candidate.has_title, candidate.title_rank, candidate.title_name) == (True, 1, "秦")
        assert game._fiscal_expense() == 8.0
        assert game.event_happened[-1]["subject"] == candidate.name
        assert game.event_happened[-1]["subject_role"] == "秦王"
    else:
        assert "秦" in game.available_title_pools[1]
        assert game._fiscal_expense() == 0.0
        assert game.event_happened[-1]["subject"] == father.name
        # Living deposed son still exists: genetic extinction is NOT asserted.
        assert not game.check_extinct(father.id)
        assert not father.extinct


@pytest.mark.parametrize("alternative", [False, True])
def test_deposed_nephew_is_not_adopted_but_innocent_nephew_can_be(alternative, monkeypatch):
    game, donor, _, offender = family()
    root = add_person(game, 10, age=90)
    donor.father_id = root.id
    root.children.append(donor.id)
    recipient = add_person(game, 11, father=root, age=60, rank=1)
    annual_titles(game)
    punish_three_times(game, offender, monkeypatch)
    candidate = add_person(game, 12, father=donor, age=5) if alternative else None
    # The donor's older son is not a candidate, isolating the deposed nephew.
    die(game, game.get_person_by_id(2))
    assert game.find_adoptee(recipient) is candidate
    die(game, recipient)
    annual_titles(game)
    assert_unrestored(game, offender)
    assert offender.father_id == donor.id and offender.adopted_from is None
    if candidate:
        assert (candidate.father_id, candidate.adopted_from) == (recipient.id, donor.id)
        assert candidate.has_title and candidate.title_name == "晋"
        assert game._fiscal_expense() == 16.0
    else:
        assert not recipient.has_title and recipient.extinct
        assert "晋" in game.available_title_pools[1]
        assert game._fiscal_expense() == 8.0


@pytest.mark.parametrize("rank", [1, 2, 3, 8])
def test_deposed_person_cannot_resume_a_stale_pending_grant(rank, monkeypatch):
    game, _, _, offender = family()
    offender.pending_title_rank = 2
    punish_three_times(game, offender, monkeypatch)
    # Defensive acceptance of a stale imported intent, not a policy of pardon.
    offender.pending_title_rank = rank
    before = copy.deepcopy(game.available_title_pools)
    events = copy.deepcopy(game.event_happened)
    annual_titles(game)
    annual_titles(game)
    assert_unrestored(game, offender)
    assert game.available_title_pools == before and game.event_happened == events
    assert game._fiscal_expense() == 12.0  # Father + unpunished elder.


@pytest.mark.parametrize("legacy", [False, True])
def test_actual_disposal_survives_new_and_legacy_json(legacy, monkeypatch, tmp_path):
    game, father, elder, offender = family()
    punish_three_times(game, offender, monkeypatch)
    payload = json.loads(json.dumps(game.build_save_payload(), ensure_ascii=False))
    if legacy:
        for obj in payload["objs"]:
            obj["f"].pop("title_deposed", None)
    path = tmp_path / "disposed.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    restored = DepositionGame()
    restored.load_game_from_path(path)
    offender = restored.get_person_by_id(offender.id)
    if not legacy:
        # Persisted eligibility must not depend on retaining the chronicle.
        restored.event_happened.clear()
    chronicle = copy.deepcopy(restored.event_happened)
    assert restored._is_title_deposed(offender)
    assert restored.event_happened == chronicle
    die(restored, restored.get_person_by_id(father.id), restored.get_person_by_id(elder.id))
    annual_titles(restored)
    assert_unrestored(restored, offender)
    restored._fiscal_expense()
    assert restored._clan_stipend_total == 0.0
    output = tmp_path / "disposed-resaved.json"
    payload = restored.save_game_to_path(output)
    fields = next(o["f"] for o in payload["objs"] if o["cls"] == "Person" and o["f"]["id"] == offender.id)
    assert fields["title_deposed"] is True
    reloaded = DepositionGame()
    reloaded.load_game_from_path(output)
    annual_titles(reloaded)
    assert_unrestored(reloaded, reloaded.get_person_by_id(offender.id))
    reloaded._fiscal_expense()
    assert reloaded._clan_stipend_total == 0.0


@pytest.mark.parametrize("evidence", ["none", "counter", "prose", "same_name", "missing_year", "before_birth"])
def test_legacy_never_infers_deposition_from_rank_counter_or_ambiguous_text(evidence, tmp_path):
    game = DepositionGame()
    father = add_person(game, 1, age=65, rank=1)
    candidate = add_person(game, 2, father=father, age=5)
    candidate.reckless_count = 3 if evidence != "none" else 0
    if evidence not in ("none", "counter"):
        game.record_person_event("诏废为庶人，国除。", subject=candidate.name,
                                 subject_role="废为庶人" if evidence != "prose" else "藩王")
        if evidence == "same_name":
            add_person(game, 3).name = candidate.name
        elif evidence == "missing_year":
            del game.event_happened[-1]["year"]
        elif evidence == "before_birth":
            game.event_happened[-1]["year"] = candidate.birth_year - 1
    path = tmp_path / "no-certain-deposition.json"
    game.save_game_to_path(path)
    restored = DepositionGame()
    restored.load_game_from_path(path)
    candidate = restored.get_person_by_id(candidate.id)
    assert not restored._is_title_deposed(candidate)
    annual_titles(restored)
    die(restored, restored.get_person_by_id(father.id))
    annual_titles(restored)
    assert (candidate.has_title, candidate.title_rank, candidate.title_name) == (True, 1, "秦")


def test_three_actual_offenses_under_very_weak_emperor_do_not_imply_disposal(monkeypatch):
    game, _, _, offender = family()
    game.emperor_ab = 2
    with monkeypatch.context() as patch:
        patch.setattr("dynasty.mixins.family.random.random", lambda: 0.0)
        for _ in range(3):
            game.year += 1
            game._clan_politics()
    assert offender.reckless_count == 3 and offender.has_title
    assert not game._is_title_deposed(offender)
    assert not any(e.get("subject_role") == "废为庶人" for e in game.event_happened)


def test_deposition_does_not_change_imperial_succession_or_crown_prince(monkeypatch):
    game, father, elder, offender = family()
    punish_three_times(game, offender, monkeypatch)
    die(game, elder)
    game.current_emperor_pid = father.id
    game.update_crown_prince()
    assert game.find_heir_of_line(father) is offender
    assert game.next_emperor_pid == offender.id
    assert offender.is_heir and offender.title == "太子"
    assert game.find_successor() == offender.id
    assert game.find_collateral_successor(father) == offender.id


def test_title_selection_retains_emperor_and_crown_branch_exclusions():
    game, father, elder, offender = family()
    child = add_person(game, 4, father=elder, age=5)
    game.next_emperor_pid = elder.id
    assert game.find_title_heir_of_line(father, {elder.id}) is offender
    game.update_heirs()
    assert offender.is_heir and not child.is_heir
    die(game, father)
    annual_titles(game)
    assert offender.has_title and offender.title_rank == 1 and offender.title_name == "秦"


def test_adopted_son_does_not_return_to_biological_father_after_deposition(monkeypatch):
    game, donor, elder, offender = family()
    punish_three_times(game, offender, monkeypatch)
    root = add_person(game, 10, age=90)
    donor.father_id = root.id
    root.children.append(donor.id)
    recipient = add_person(game, 11, father=root, age=60, rank=1)
    candidate = add_person(game, 12, father=donor, age=5)
    annual_titles(game)
    die(game, elder, recipient)
    annual_titles(game)
    assert candidate.has_title and candidate.title_name == "晋"
    assert (candidate.father_id, candidate.adopted_from) == (recipient.id, donor.id)
    assert candidate.id not in donor.children and candidate.id in recipient.children
    game.year += 1
    die(game, donor)
    annual_titles(game)
    assert_unrestored(game, offender)
    assert candidate.title_name == "晋" and candidate.title_rank == 1
    assert candidate.father_id == recipient.id and candidate.adopted_from == donor.id
    assert not donor.has_title and "秦" in game.available_title_pools[1]
    assert not game.check_extinct(donor.id)  # Offender is alive, merely ineligible.
    assert game._fiscal_expense() == 8.0
