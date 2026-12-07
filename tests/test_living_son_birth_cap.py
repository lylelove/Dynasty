"""Birth caps count living sons, not sons who died earlier."""
from unittest.mock import patch

import pytest

from dynasty.mixins.emperor import EmperorMixin
from dynasty.mixins.events import EventsMixin
from dynasty.mixins.family import FamilyMixin
from dynasty.mixins.finance import FinanceMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.naming import NamingMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.mixins.succession import SuccessionMixin
from dynasty.mixins.titles import TitlesMixin
from dynasty.models import Person
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class BirthCapGame(
    FamilyMixin, SuccessionMixin, TitlesMixin, NamingMixin, FinanceMixin, EventsMixin,
    EmperorMixin, PersistenceMixin, GameStateMixin, ResourcesMixin, HaremMixin,
):
    def __init__(self):
        self.init_game_state()
        self.year = 100
        self.current_emperor_pid = None
        self.event_happened = []


def add_person(game, pid, *, rank=2, father=None, age=30, alive=True):
    person = Person(pid, f"宗{pid}", "M", game.year - age,
                    father.id if father else None, None,
                    father.generation + 1 if father else 1)
    person.age = age
    person.title_rank = rank
    person.has_title = True
    person.is_alive = alive
    person.death_year = -1 if alive else game.year - 1
    person.hp = 60
    game._register_person(person)
    if father:
        father.children.append(pid)
    game.next_pid = max(game.next_pid, pid + 1)
    return person


def run_birth(game):
    # First draw wins the father's birth roll, second chooses a boy. Person
    # construction may draw further random values, which are deliberately safe.
    draws = iter((0.0, 0.99))
    with patch("dynasty.mixins.family.random.random", side_effect=lambda: next(draws, 0.99)):
        game.gamemin_family_marriage_birth()


@pytest.mark.parametrize("rank,dead_sons,live_sons,expected", [
    (1, 4, 0, True),
    (2, 4, 0, True),
    (3, 3, 0, True),
    (2, 4, 2, True),
    (1, 0, 4, False),
    (2, 0, 4, False),
    (3, 0, 3, False),
])
def test_birth_cap_counts_only_living_sons(rank, dead_sons, live_sons, expected):
    game = BirthCapGame()
    father = add_person(game, 1, rank=rank)
    for i in range(dead_sons):
        add_person(game, 10 + i, rank=rank + 1, father=father, alive=False)
    for i in range(live_sons):
        # Keep fixture sons below the reproduction eligibility threshold.
        add_person(game, 20 + i, rank=0, father=father)

    run_birth(game)

    sons = [game.get_person_by_id(cid) for cid in father.children]
    sons = [son for son in sons if son.gender == "M"]
    living_sons = sum(son.is_alive for son in sons)
    assert (living_sons > live_sons) is expected


def test_born_substitute_son_can_inherit_fathers_fief():
    game = BirthCapGame()
    father = add_person(game, 1, rank=1)
    father.title_name = "晋"
    father.fief_region = "河南"
    for i in range(4):
        add_person(game, 10 + i, rank=2, father=father, alive=False)

    run_birth(game)
    born = next(game.get_person_by_id(cid) for cid in father.children
                if game.get_person_by_id(cid).is_alive)
    assert born.gender == "M"

    father.is_alive = False
    father.death_year = game.year
    game.gamemin_family_shihao_titles()

    assert born.has_title
    assert born.title_rank == father.title_rank
    assert born.title_name == father.title_name
    assert born.fief_region == father.fief_region
