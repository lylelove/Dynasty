"""A19-F4: birth-promotion chronicles use the actual child's gender."""
import copy
import json
import random

import pytest

from dynasty.mixins.events import EventsMixin
from dynasty.mixins.family import FamilyMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.naming import NamingMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.models import Person
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class BirthGame(
    FamilyMixin, HaremMixin, NamingMixin, ResourcesMixin, EventsMixin,
    PersistenceMixin, GameStateMixin,
):
    """Real child, harem, chronicle and JSON persistence mixins; no Qt app."""

    def __init__(self):
        self.init_game_state()
        self.dynasty, self.emperor, self.yearNumber = "唐", "李先帝", "永安"
        self.emperor_firstname, self.zibei_poem = "李", "元亨利贞祥"
        self.used_person_names = {"李先帝", "赵宫妃"}
        self.year, self.jinian, self.d_time = 40, 10, "永安十年"
        self.emperor_zunhao = ""
        self.emperor_id = self.current_emperor_pid = 1
        self.emperor_empress = {1: ""}
        self.empress_name = ""
        self.harem_last_emperor_id = 1
        self.consorts = [{
            "name": "赵宫妃", "surname": "赵", "title": "淑妃", "favor": 70.0,
        }]
        self.consort_names = ["赵宫妃"]
        self.event_happened = [{"time": "", "event": ""}]
        self.dims = {}
        father = Person(1, "李先帝", "M", -20, None, None, 1)
        father.age, father.title = 30, "皇帝"
        self.people = [father]
        self.rebuild_people_index()
        self.next_pid = 2

    def bump_dim(self, name, delta):
        self.dims[name] = self.dims.get(name, 0.0) + delta


@pytest.fixture(autouse=True)
def preserve_random_state():
    state = random.getstate()
    yield
    random.setstate(state)


@pytest.mark.parametrize(
    "seed, expected_gender, expected_child_title",
    [(2, "M", "皇子"), (1, "F", "皇女")],
)
def test_real_birth_promotion_matches_child_gender_and_roundtrips(
        tmp_path, seed, expected_gender, expected_child_title):
    game = BirthGame()
    assert game.try_spawn_child.__func__ is FamilyMixin.try_spawn_child
    assert game._pick_child_mother.__func__ is FamilyMixin._pick_child_mother
    assert game._harem_mother_boost.__func__ is HaremMixin._harem_mother_boost
    assert game._promote_consort.__func__ is HaremMixin._promote_consort

    random.seed(seed)
    game.try_spawn_child(game.people[0], child_rank=1)

    child = game.people[-1]
    consort = game.consorts[0]
    assert child.gender == expected_gender
    assert child.mother_name == "赵宫妃"
    assert consort["favor"] == 88.0
    assert consort["title"] == "贵妃"

    promotion_events = [
        event for event in game.event_happened
        if "进赵宫妃为贵妃" in event["event"]
    ]
    assert len(promotion_events) == 1
    expected_text = (
        f"以{expected_child_title}之贵，进赵宫妃为贵妃，母以子贵，宠冠六宫。"
    )
    assert promotion_events[0]["event"] == expected_text
    assert len([e for e in game.event_happened if e["event"] == expected_text]) == 1
    expected_event_count = 2 if expected_gender == "F" else 3
    assert len(game.event_happened) == expected_event_count

    expected_events = copy.deepcopy(game.event_happened)
    target = tmp_path / f"birth-{expected_gender}.json"
    game.save_game_to_path(target)
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["attrs"]["event_happened"] == expected_events
    restored = BirthGame()
    restored.load_game_from_path(target)
    assert restored.event_happened == expected_events
    assert restored.consorts[0]["favor"] == 88.0
    assert restored.consorts[0]["title"] == "贵妃"
    assert restored.people[-1].gender == expected_gender
    assert restored.people[-1].mother_name == "赵宫妃"


def test_nonbirth_promotion_keeps_its_existing_text_and_behavior():
    game = BirthGame()
    consort = game.consorts[0]
    assert game._promote_consort(consort)
    assert consort["title"] == "贵妃"
    assert consort["favor"] == 70.0
    assert len(game.event_happened) == 2
    text = game.event_happened[-1]["event"]
    assert "赵宫妃" in text and "贵妃" in text
    assert "以皇子之贵" not in text and "以皇女之贵" not in text
