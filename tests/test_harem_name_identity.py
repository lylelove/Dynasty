"""后宫姓名登记与生母对象身份回归。"""
import copy
import json
import random
from types import SimpleNamespace

import pytest

from dynasty.mixins.family import FamilyMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.naming import NamingMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.models import Person
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class HaremHarness(HaremMixin, FamilyMixin, NamingMixin, ResourcesMixin,
                   GameStateMixin, PersistenceMixin):
    """只提供后宫／姓名真实 mixin 所需的局部状态与无关接口。"""

    def __init__(self):
        self.init_game_state()
        self.init_tang_resources()
        self.emperor_firstname = "李"
        self.used_person_names = set()
        self.used_emperor_names = set()
        self.zibei_poem = "元亨利贞祥"
        self.empress_name = ""
        self.consorts = []
        self.consort_names = []
        self.emperor_id = 1
        self.harem_last_emperor_id = None
        self.emperor_empress = {}
        self.dowager_name = ""
        self.dowager_alive = False
        self.waiqi = []
        self.event_happened = []
        self.dims = {}

    def bump_dim(self, *_args):
        pass

    def _append_harem_event(self, *_args, **_kwargs):
        pass

    def era_time_now(self):
        return ""


@pytest.fixture(autouse=True)
def restore_rng():
    state = random.getstate()
    yield
    random.setstate(state)


def test_seed483_real_female_pool_registers_each_confirmed_consort():
    game = HaremHarness()
    random.seed(483)

    consorts = game._roll_new_consorts()
    names = [c["name"] for c in consorts]

    assert len(names) == len(set(names))
    assert set(names).issubset(game.used_person_names)
    assert len(game.used_person_names) == len(names)


def test_investiture_registers_empress_and_consorts_without_renaming_history():
    game = HaremHarness()
    game.empress_name = "薛慧"
    game.consorts = [
        {"name": "夏仪", "surname": "夏", "title": "顺妃", "favor": 50.0},
    ]
    game.consort_names = ["夏仪"]
    game.used_person_names.clear()
    random.seed(483)

    game._harem_new_emperor_check()

    assert game.dowager_name == "薛慧"
    assert game.empress_name != "薛慧"
    names = [game.empress_name, *(c["name"] for c in game.consorts)]
    assert len(names) == len(set(names))
    assert set(names) <= game.used_person_names
    assert set(names).isdisjoint({"薛慧", "夏仪"})
    assert game.dowager_name == "薛慧"


def test_birth_boost_uses_selected_consort_object_when_names_repeat(monkeypatch):
    game = HaremHarness()
    first = {"name": "薛慧", "title": "顺妃", "favor": 30.0}
    second = {"name": "薛慧", "title": "庄妃", "favor": 30.0}
    game.consorts = [first, second]
    game.consort_names = ["薛慧", "薛慧"]
    game.harem_last_emperor_id = game.emperor_id

    monkeypatch.setattr(random, "choice", lambda seq: seq[1])
    random.seed(1)
    mother, diborn = game._pick_child_mother()

    assert (mother, diborn) == ("薛慧", False)
    assert first["favor"] == 30.0
    assert second["favor"] == 48.0


def test_ambiguous_legacy_name_boost_does_not_choose_first():
    game = HaremHarness()
    first = {"name": "薛慧", "title": "顺妃", "favor": 30.0}
    second = {"name": "薛慧", "title": "庄妃", "favor": 30.0}
    game.consorts = [first, second]

    game._harem_mother_boost("薛慧")

    assert first["favor"] == second["favor"] == 30.0


def test_visible_legacy_names_are_avoided_without_changing_history():
    game = HaremHarness()
    game.empress_name = "薛慧"
    game.consort_names = ["夏仪"]
    game.people = [SimpleNamespace(name="薛柔嘉", mother_name="刘婉柔")]
    game.dowager_name = "姚徽"
    game.ministers = [SimpleNamespace(name="陈芷兰")]
    random.seed(483)
    names = [c["name"] for c in game._roll_new_consorts()]
    visible = {"薛慧", "夏仪", "薛柔嘉", "刘婉柔", "姚徽", "陈芷兰"}
    assert visible <= game.used_person_names
    assert set(names).isdisjoint(visible)
    assert game.people[0].mother_name == "刘婉柔"
    assert game.consort_names == ["夏仪"]


@pytest.mark.parametrize("legacy", [False, True])
def test_duplicate_json_roundtrip_keeps_history_and_boosts_selected_object(legacy, monkeypatch):
    game = HaremHarness()
    game.harem_last_emperor_id = game.emperor_id
    game.consorts = [
        {"name": "薛慧", "surname": "薛", "title": "顺妃", "favor": 30.0},
        {"name": "薛慧", "surname": "薛", "title": "庄妃", "favor": 30.0},
    ]
    game.consort_names = ["薛慧", "薛慧"]
    child = Person(1, "李旧儿", "M", -1, None, None, 1)
    child.mother_name = "薛慧"
    game.people = [child]
    payload = game.build_save_payload()
    if legacy:
        payload["save_version"] = 1
        del payload["attrs"]["consorts"]
    loaded = HaremHarness()
    loaded.apply_save_payload(json.loads(json.dumps(payload)))
    assert loaded.consort_names == ["薛慧", "薛慧"]
    assert [c["name"] for c in loaded.consorts] == ["薛慧", "薛慧"]
    before = copy.deepcopy(loaded.consorts)
    for _ in range(3):
        loaded._harem_mother_boost(mother_name="薛慧")
    assert loaded.consorts == before
    monkeypatch.setattr(random, "random", lambda: 0.7)
    monkeypatch.setattr(random, "choice", lambda seq: seq[1])
    assert loaded._pick_child_mother() == ("薛慧", False)
    assert loaded.consorts[0]["favor"] == before[0]["favor"]
    assert loaded.consorts[1]["favor"] == before[1]["favor"] + 18.0
    assert loaded.people[0].mother_name == "薛慧"
    again = HaremHarness()
    again.apply_save_payload(json.loads(json.dumps(loaded.build_save_payload())))
    assert again.consorts == loaded.consorts
    assert again.people[0].mother_name == "薛慧"


def test_unique_keyword_boost_and_unproven_equal_object(monkeypatch):
    game = HaremHarness()
    consort = {"name": "薛慧", "surname": "薛", "title": "顺妃", "favor": 77.0}
    game.consorts = [consort]
    game._harem_mother_boost("薛慧", consort=dict(consort))
    assert consort["favor"] == 77.0
    game._harem_mother_boost(mother_name="薛慧")
    assert consort["favor"] == 95.0
    assert consort["title"] == "贵妃"
    game._harem_mother_boost("未知")
    game._harem_mother_boost("")
    assert consort["favor"] == 95.0


@pytest.mark.parametrize("roll,expected", [(0.1, ("王皇后", True)), (0.9, ("", False))])
def test_empress_and_unknown_paths_keep_behavior(monkeypatch, roll, expected):
    game = HaremHarness()
    game.harem_last_emperor_id = game.emperor_id
    game.empress_name = "王皇后"
    game.consorts = [{"name": "薛慧", "title": "顺妃", "favor": 30.0}]
    game.consort_names = ["薛慧"]
    monkeypatch.setattr(random, "random", lambda: roll)
    assert game._pick_child_mother() == expected
    assert game.consorts[0]["favor"] == 30.0


def test_real_pool_exhaustion_uses_existing_numeric_fallback(monkeypatch):
    game = HaremHarness()
    # 保留真实全部女名词池，预占常规与双字回退的全部可达组合。
    used = {"薛" + given for given in
            game.tang_female_given_single + game.tang_female_given_double}
    used.update("薛" + a + b for a in game.zibei_name_chars_female
                for b in game.zibei_name_chars_female)
    game.used_person_names.update(used)
    monkeypatch.setattr(game, "_harem_surname", lambda: "薛")
    random.seed(483)
    names = [c["name"] for c in game._roll_new_consorts()]
    assert len(names) == len(set(names))
    assert set(names).isdisjoint(used)
    assert all(name[-1].isdigit() for name in names)
    assert set(names) <= game.used_person_names
