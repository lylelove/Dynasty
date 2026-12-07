"""Cadet branches without living male-line descendants resist birth vetoes."""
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


class BirthGame(
    FamilyMixin, SuccessionMixin, TitlesMixin, NamingMixin, FinanceMixin, EventsMixin,
    EmperorMixin, PersistenceMixin, GameStateMixin, ResourcesMixin, HaremMixin,
):
    def __init__(self):
        self.init_game_state()
        self.year = 100
        self.current_emperor_pid = None
        self.next_emperor_pid = None
        self.event_happened = []


def add_person(game, pid, *, gender="M", rank=0, father=None, age=30, alive=True,
               titled=False):
    person = Person(pid, f"宗{pid}", gender, game.year - age,
                    father.id if father else None, None,
                    father.generation + 1 if father else 1)
    person.age = age
    person.title_rank = rank
    person.has_title = titled
    person.is_alive = alive
    person.death_year = -1 if alive else game.year - 1
    game._register_person(person)
    if father:
        father.children.append(pid)
    game.next_pid = max(game.next_pid, pid + 1)
    return person


def candidate_game(rank=3):
    game = BirthGame()
    candidate = add_person(game, 1, rank=rank, titled=True)
    return game, candidate


def run_with_draw(game, draw):
    # The same deterministic draw is used for the annual birth roll and any
    # generated Person attributes; the assertions concern whether birth runs.
    with patch("dynasty.mixins.family.random.random", return_value=draw):
        game.gamemin_family_marriage_birth()


def add_population(game, desired_alive_count):
    while sum(p.is_alive for p in game.people) < desired_alive_count:
        pid = game.next_pid
        add_person(game, pid, age=0)


def child_count(game, person):
    return len(person.children)


@pytest.mark.parametrize("rank,draw", [(3, 0.04), (8, 0.02)])
@pytest.mark.parametrize("population", [79, 80, 139, 140])
def test_extinct_rank_3_to_8_branch_keeps_ordinary_chance_at_population_edges(
        rank, draw, population):
    game, candidate = candidate_game(rank)
    add_population(game, population)
    assert sum(p.is_alive for p in game.people) == population
    candidate.extinct = True  # birth pressure queries must not mutate this flag

    run_with_draw(game, draw)

    assert child_count(game, candidate) == 1
    assert candidate.extinct is True
    born = game.get_person_by_id(candidate.children[0])
    assert born.gender == "F"  # the ordinary female-birth path remains possible


@pytest.mark.parametrize("population,expected_birth", [
    (79, True), (80, False), (139, False), (140, False),
])
def test_existing_male_lineage_keeps_population_pressure_edges(population, expected_birth):
    game, candidate = candidate_game(3)
    add_person(game, 2, father=candidate)
    add_population(game, population)

    run_with_draw(game, 0.04)

    assert child_count(game, candidate) == (2 if expected_birth else 1)


@pytest.mark.parametrize("rank,draw", [(3, 0.04), (8, 0.02)])
@pytest.mark.parametrize("ratio", [0.25, 0.40])
def test_extinct_rank_3_to_8_branch_bypasses_stipend_dampening_and_veto(rank, draw, ratio):
    game, candidate = candidate_game(rank)
    game._clan_stipend_ratio = ratio

    run_with_draw(game, draw)

    assert child_count(game, candidate) == 1


@pytest.mark.parametrize("relationship", ["living_son", "living_grandson"])
def test_living_male_lineage_still_gets_soft_dampening(relationship):
    game, candidate = candidate_game(3)
    son = add_person(game, 2, father=candidate, alive=(relationship == "living_son"))
    if relationship == "living_grandson":
        add_person(game, 3, father=son, alive=True)
    game._clan_stipend_ratio = game.STIPEND_RATIO_DAMPEN

    # .04 is above the dampened .025 chance but below the ordinary .05 chance.
    run_with_draw(game, 0.04)

    assert child_count(game, candidate) == 1  # the existing son only


def test_dead_son_without_living_male_descendant_can_reproduce():
    game, candidate = candidate_game(3)
    add_person(game, 2, father=candidate, alive=False)
    game._clan_stipend_ratio = game.STIPEND_RATIO_ROYALS_ONLY

    run_with_draw(game, 0.04)

    assert child_count(game, candidate) == 2


def test_living_maternal_grandson_does_not_block_exception():
    game, candidate = candidate_game(3)
    daughter = add_person(game, 2, gender="F", father=candidate)
    add_person(game, 3, father=daughter)
    game._clan_stipend_ratio = game.STIPEND_RATIO_ROYALS_ONLY

    run_with_draw(game, 0.04)

    assert child_count(game, candidate) == 2


@pytest.mark.parametrize("ratio,draw,expected_birth", [
    (0.0, 0.04, True),
    (0.25, 0.04, False),
    (0.40, 0.0, False),
])
def test_existing_male_lineage_keeps_ordinary_stipend_rules(ratio, draw, expected_birth):
    game, candidate = candidate_game(3)
    son = add_person(game, 2, father=candidate)
    add_person(game, 3, father=son)
    game._clan_stipend_ratio = ratio

    run_with_draw(game, draw)

    assert child_count(game, candidate) == (2 if expected_birth else 1)


def test_emperor_and_king_are_not_given_the_cadet_branch_exception():
    game = BirthGame()
    emperor = add_person(game, 1, rank=0, titled=True)
    game.current_emperor_pid = emperor.id
    king = add_person(game, 2, rank=1, titled=True)
    game._clan_stipend_ratio = game.STIPEND_RATIO_DAMPEN

    # Emperor's existing .5 chance is dampened to .25; the king's .08 to .04.
    # Neither receives the rank 3–8 lineage exception.
    with patch("dynasty.mixins.family.random.random", side_effect=[0.30, 0.99, 0.05]):
        game.gamemin_family_marriage_birth()

    assert child_count(game, emperor) == 0
    assert child_count(game, king) == 0


def test_random_failure_remains_possible_for_exception_branch():
    game, candidate = candidate_game(3)
    game._clan_stipend_ratio = game.STIPEND_RATIO_ROYALS_ONLY

    run_with_draw(game, 0.99)

    assert candidate.children == []
