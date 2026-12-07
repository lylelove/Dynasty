from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from dynasty import mixins
from dynasty.mixins.family import FamilyMixin


EXPECTED_CHANCE = {
    1: 0.12,
    2: 0.08,
    3: 0.08,
    4: 0.08,
    5: 0.08,
    6: 0.06,
    7: 0.06,
    8: 0.06,
}


class BirthGateGame(FamilyMixin):
    SOFT_ALIVE_CAP = 80
    HARD_ALIVE_CAP = 140
    STIPEND_RATIO_DAMPEN = 0.25
    STIPEND_RATIO_ROYALS_ONLY = 0.40

    def __init__(self, rank):
        self.current_emperor_pid = -1
        self.next_emperor_pid = None
        self._clan_stipend_ratio = 0.0
        self.people = [SimpleNamespace(
            id=1, gender="M", is_alive=True, age=30, title_rank=rank,
            has_title=True, is_heir=False, children=[], generation=1,
        )]
        self.try_spawn_child = Mock()

    def get_person_by_id(self, pid):
        return next((person for person in self.people if person.id == pid), None)


@pytest.mark.parametrize("rank, chance", EXPECTED_CHANCE.items())
def test_candidate_rank_chances_are_monotone_and_match_expected_table(rank, chance):
    assert chance == EXPECTED_CHANCE[rank]
    ordered = [EXPECTED_CHANCE[index] for index in range(1, 9)]
    assert all(higher >= lower for higher, lower in zip(ordered, ordered[1:]))

    for draw, should_spawn in ((chance - 1e-6, True), (chance, False)):
        game = BirthGateGame(rank)
        with patch.object(mixins.family.random, "random", return_value=draw):
            game.gamemin_family_marriage_birth()
        assert game.try_spawn_child.call_count == int(should_spawn)
