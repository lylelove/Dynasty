"""A04-03: legacy list defaults belong to one object and one load only.

Use real JSON files, persistence, and Scholar/Party consumers without Qt.
Historical counterproofs live outside the repository; this suite needs only
the current source, not Git history or an optional legacy implementation.
"""

from copy import deepcopy
import json
import random

import pytest

from dynasty.mixins.career import CareerMixin
from dynasty.mixins.exam import ExamMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.naming import NamingMixin
from dynasty.mixins.party import PartyMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.models import (
    Minister, Party, Person, Scholar, SCHOLAR_STATUS_DEAD, SCHOLAR_STATUS_WAITING,
)
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class LegacyGame(
    PersistenceMixin, ExamMixin, CareerMixin, PartyMixin, HaremMixin,
    GameStateMixin, ResourcesMixin, NamingMixin,
):
    def __init__(self):
        self.init_game_state()


@pytest.fixture(autouse=True)
def restore_random_state():
    state = random.getstate()
    random.seed(403)
    try:
        yield
    finally:
        random.setstate(state)


def _write_legacy_save(game, path, missing_fields):
    """Strip only named optional fields from a real saved object table."""
    game.save_game_to_path(path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["save_version"] = 1
    found = set()
    for record in payload["objs"]:
        key = (record["cls"], record["f"]["id"])
        if key in missing_fields:
            found.add(key)
            for field in missing_fields[key]:
                del record["f"][field]
    assert found == set(missing_fields)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path.read_text(encoding="utf-8")


def _assert_scholar_identity(game):
    first, second = game.scholars
    assert (first.id, first.name, first.birth_year, first.exam_year,
            first.tier, first.rank, first.ability) == (
                501, "甲进士", 2, 25, 1, 1, 4,
            )
    assert (second.id, second.name, second.birth_year, second.exam_year,
            second.tier, second.rank, second.ability) == (
                502, "乙进士", 7, 28, 1, 2, 8,
            )
    assert (first.zi, first.origin) == ("甲字", "浙江")
    assert (second.zi, second.origin) == ("乙字", "江苏")
    assert first.person_ids == {501}
    assert second.person_ids == {502}
    assert game.people_by_id[700] is game.people[0]


def test_legacy_scholar_terms_isolate_appointments_death_and_reloads(tmp_path):
    source = LegacyGame()
    source.year = 42
    person = Person(700, "宗室", "M", 0, None, None, 0)
    source.people = [person]
    source.people_by_id = {person.id: person}
    first = Scholar(501, "甲进士", 2, 25, 1, 1, "浙江")
    second = Scholar(502, "乙进士", 7, 28, 1, 2, "江苏")
    first.zi, first.ability, first.death_age = "甲字", 4, 40
    second.zi, second.ability, second.death_age = "乙字", 8, 100
    source.scholars = [first, second]
    path = tmp_path / "legacy-scholars.json"
    original_text = _write_legacy_save(source, path, {
        ("Scholar", 501): ("junior_terms",),
        ("Scholar", 502): ("junior_terms",),
    })

    game = LegacyGame()
    game.load_game_from_path(path)
    _assert_scholar_identity(game)
    first, second = game.scholars
    assert first.junior_terms == second.junior_terms == []
    assert first.junior_terms is not second.junior_terms

    assert game.assign_graduation_post(first) == "翰林院修撰"
    first_term = {
        "post": "翰林院修撰", "province": "", "start_year": 42,
        "end_year": None, "exit": "", "ability": 4,
    }
    assert first.junior_terms == [first_term]
    assert second.junior_terms == []
    assert game.assign_graduation_post(second) == "翰林院编修"
    second_term = dict(first_term, post="翰林院编修", ability=8)
    assert first.junior_terms == [first_term]
    assert second.junior_terms == [second_term]

    game._scholar_pool_maintenance()
    assert not first.is_alive
    assert first.status == SCHOLAR_STATUS_DEAD
    assert first.death_year == 42
    assert first.junior_terms == [dict(first_term, end_year=42, exit="卒")]
    assert second.is_alive
    assert second.status == SCHOLAR_STATUS_WAITING
    assert second.death_year == -1
    assert second.junior_terms == [second_term]
    original_lists = [first.junior_terms, second.junior_terms]

    # Re-read the exact same untouched JSON, first in this host, then another.
    game.load_game_from_path(path)
    other = LegacyGame()
    other.load_game_from_path(path)
    loaded_lists = []
    for loaded in (game, other):
        _assert_scholar_identity(loaded)
        for scholar in loaded.scholars:
            assert scholar.junior_terms == []
            loaded_lists.append(scholar.junior_terms)
    all_lists = original_lists + loaded_lists
    assert len({id(terms) for terms in all_lists}) == len(all_lists)
    assert first.junior_terms == [dict(first_term, end_year=42, exit="卒")]
    assert second.junior_terms == [second_term]
    assert game.scholars[0] is not first
    assert game.people_by_id[700] is not other.people_by_id[700]
    assert path.read_text(encoding="utf-8") == original_text
    assert list(tmp_path.glob(".dynasty-save-*.tmp")) == []


def test_legacy_party_histories_do_not_touch_missing_or_explicit_neighbors(tmp_path):
    source = LegacyGame()
    source.year = 13
    first = Party(601, "甲党", "清议", 5)
    explicit = Party(602, "乙党", "实务", 6)
    missing = Party(603, "丙党", "乡谊", 7)
    explicit.leader_id = 902
    explicit.leader_history = [{
        "mid": 902, "name": "乙魁", "post": "首辅", "start_year": 7,
        "end_year": None, "end_reason": "",
    }]
    explicit.power_history = [{"year": 11, "power": 77, "members": 3}]
    explicit_histories = deepcopy((explicit.leader_history, explicit.power_history))
    leader = Minister(901, "甲魁", -20, 5, "首辅")
    leader.party_id = first.id
    source.ministers = [leader]
    source.parties = [first, explicit, missing]
    path = tmp_path / "legacy-parties.json"
    original_text = _write_legacy_save(source, path, {
        ("Party", 601): ("leader_history", "power_history"),
        ("Party", 603): ("leader_history", "power_history"),
    })

    game = LegacyGame()
    game.load_game_from_path(path)
    first, explicit, missing = game.parties
    assert first.leader_history == missing.leader_history == []
    assert first.power_history == missing.power_history == []
    for field in ("leader_history", "power_history"):
        assert len({id(getattr(p, field)) for p in game.parties}) == 3
    assert (explicit.leader_history, explicit.power_history) == explicit_histories

    first.power = 88
    game._record_party_power(first, 1)
    game._set_party_leader(first, game.ministers[0].id, game.ministers[0])
    assert first.leader_id == 901
    assert first.leader_history == [{
        "mid": 901, "name": "甲魁", "post": "首辅", "start_year": 13,
        "end_year": None, "end_reason": "",
    }]
    assert first.power_history == [{"year": 13, "power": 88, "members": 1}]
    assert missing.leader_history == missing.power_history == []
    assert (explicit.leader_history, explicit.power_history) == explicit_histories

    old_lists = [first.leader_history, first.power_history]
    game.load_game_from_path(path)
    first, explicit, missing = game.parties
    assert first.leader_history == missing.leader_history == []
    assert first.power_history == missing.power_history == []
    assert all(new is not old for old in old_lists for new in (
        first.leader_history, first.power_history,
        missing.leader_history, missing.power_history,
    ))
    assert (explicit.leader_history, explicit.power_history) == explicit_histories
    assert path.read_text(encoding="utf-8") == original_text


@pytest.mark.parametrize("model,collection,field", [
    (Person, "people", "traits"),
    (Minister, "ministers", "personality"),
], ids=["person-traits", "minister-personality"])
def test_other_legacy_lists_isolate_objects_and_loads(tmp_path, model, collection, field):
    source = LegacyGame()
    if model is Person:
        objects = [Person(pid, f"宗室{pid}", "M", 0, None, None, 0)
                   for pid in (701, 702)]
    else:
        objects = [Minister(mid, f"朝臣{mid}", -20, 5, "首辅")
                   for mid in (701, 702)]
    setattr(source, collection, objects)
    path = tmp_path / "legacy-other-lists.json"
    original_text = _write_legacy_save(source, path, {
        (model.__name__, obj.id): (field,) for obj in objects
    })
    game = LegacyGame()
    game.load_game_from_path(path)
    first, second = getattr(game, collection)
    first_list, second_list = getattr(first, field), getattr(second, field)
    assert first_list == second_list == []
    assert first_list is not second_list
    # This narrow list control needs no business simulation; Scholar and Party
    # above exercise the real consumers. It also avoids junior-term fixups
    # masking a regression in generic mutable-default copying.
    first_list.append("谨慎")
    assert second_list == []
    second_list.append("刚直")
    assert first_list == ["谨慎"]
    assert second_list == ["刚直"]

    game.load_game_from_path(path)
    other = LegacyGame()
    other.load_game_from_path(path)
    lists = [first_list, second_list]
    for loaded in (game, other):
        for obj in getattr(loaded, collection):
            values = getattr(obj, field)
            assert values == []
            lists.append(values)
        if model is Person:
            assert all(loaded.people_by_id[obj.id] is obj for obj in loaded.people)
    assert len({id(values) for values in lists}) == len(lists)
    assert first_list == ["谨慎"]
    assert second_list == ["刚直"]
    assert path.read_text(encoding="utf-8") == original_text
