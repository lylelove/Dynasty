"""A07-F3: finite male fief names defer, rather than duplicate, an initial grant.

Real resources, Person, title/family/succession stages, chronicles, fiscal
consumer and JSON persistence are used. No Qt app or legacy CLI is started;
the province observer delegates to the real assignment method.
"""
import copy
import random
from unittest.mock import Mock

import pytest

from dynasty.mixins.emperor import EmperorMixin
from dynasty.mixins.events import EventsMixin
from dynasty.mixins.family import FamilyMixin
from dynasty.mixins.finance import CLAN_STIPEND_BY_RANK, FinanceMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.local_gov import PROVINCES
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.mixins.succession import SuccessionMixin
from dynasty.mixins.titles import TitlesMixin
from dynasty.models import Person
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class TitlePoolGame(
    FamilyMixin, SuccessionMixin, TitlesMixin, FinanceMixin, EventsMixin,
    EmperorMixin, PersistenceMixin, GameStateMixin, ResourcesMixin, HaremMixin,
):
    def __init__(self):
        self.init_game_state()
        self.year = 100
        self.current_emperor_pid = 9999
        self.event_happened = []


@pytest.fixture(autouse=True)
def preserve_random_state():
    state = random.getstate()
    random.seed(20261201)
    yield
    random.setstate(state)


def add_person(game, pid, *, rank=2, age=30, father=None):
    person = Person(pid, f"宗{pid}", "M", game.year - age,
                    father.id if father else None, None,
                    father.generation + 1 if father else 1)
    person.title_rank = rank
    person.age, person.hp = age, 60
    game._register_person(person)
    if father:
        father.children.append(pid)
    game.next_pid = max(game.next_pid, pid + 1)
    return person


def occupied_game(rank=2, *, leave_fresh=0):
    game = TitlePoolGame()
    names = game.rank_name_pools[rank]
    holders = [add_person(game, pid, rank=rank)
               for pid in range(1, len(names) - leave_fresh + 1)]
    game.gamemin_family_shihao_titles()
    assert [p.title_name for p in holders] == names[:len(holders)]
    assert all(p.has_title for p in holders)
    game.event_happened.clear()
    return game, holders


def annual_titles(game):
    game.update_heirs()
    game.gamemin_family_shihao_titles()


def assert_deferred(person, rank):
    assert person.has_title is False
    assert person.title_rank == 0  # The real fiscal consumer pays by rank alone.
    assert person.pending_title_rank == rank
    assert (person.title_name, person.title, person.fief_region) == ("", "", "")


def assert_active_rows(game):
    active = [p for p in game.people if p.is_alive and p.has_title
              and p.title_rank in game.FIEF_RANKS]
    assert len({p.title_name for p in active}) == len(active)
    rows = game.collect_fiefs()  # Same unmodified source used by the fief table.
    current = {f["current"].id for f in rows
               if f["current"] and f["current"].is_alive
               and f["current"].has_title}
    assert current == {p.id for p in active}
    return rows


def assert_regrant_history(game, released, candidate, original_id):
    rows = assert_active_rows(game)
    assert len(rows) == 112
    active = [f for f in rows if f["current"] is not None]
    ended = [f for f in rows if f["current"] is None]
    assert len(active) == 111 and len(ended) == 1
    old = ended[0]
    new = next(f for f in active if f["current"] is candidate)
    assert old["id"] == original_id and old["id"] != new["id"]
    assert old["name"] == new["name"] == released.title_name == candidate.title_name
    assert old["extinct"] and not new["extinct"]
    assert [p.id for p in old["holders"]] == [released.id]
    assert [p.id for p in new["holders"]] == [candidate.id]
    assert old["terms"][-1]["end_year"] is not None
    assert new["terms"][-1]["end_year"] is None
    assert len({f["id"] for f in rows}) == 112
    return old, new


@pytest.mark.parametrize("age", [10, 18, 49])
def test_actual_111_names_defer_112th_and_retry_after_real_extinction(age):
    game, holders = occupied_game()
    assert len(holders) == len(game.rank_name_pools[2]) == 111
    candidate = add_person(game, 500, age=age)
    before_holders = copy.deepcopy([p.__dict__ for p in holders])
    pools = copy.deepcopy(game.available_title_pools)
    assign = Mock(wraps=game._assign_fief_region)
    game._assign_fief_region = assign

    annual_titles(game)
    annual_titles(game)
    assert_deferred(candidate, 2)
    assert [p.__dict__ for p in holders] == before_holders
    assert game.available_title_pools == pools
    assert game.event_happened == []
    assign.assert_not_called()
    assert len(assert_active_rows(game)) == 111
    assert game._fiscal_expense() == 111 * CLAN_STIPEND_BY_RANK[2] == 444.0
    assert game._clan_stipend_total == 444.0

    # The real public annual title pass returns an extinct holder's name only
    # AFTER initial grants. Thus this year's candidate still waits; the next
    # annual call must retry even at age 11, 19 or 50 (no narrow age window).
    released = holders[0]
    original_id = next(f["id"] for f in game.collect_fiefs() if f["current"] is released)
    released.is_alive, released.death_year = False, game.year
    annual_titles(game)
    assert_deferred(candidate, 2)
    assert released.extinct and not released.has_title
    assert game.available_title_pools[2] == [released.title_name]
    assert len(game.event_happened) == 1
    assert game._fiscal_expense() == 440.0
    assign.assert_not_called()

    game.year += 1
    game.gamemin_family_aging_death()
    annual_titles(game)
    assert candidate.age == age + 1
    assert (candidate.title_rank, candidate.has_title, candidate.title_name) == (
        2, True, released.title_name,
    )
    assert not hasattr(candidate, "pending_title_rank")
    assert candidate.title == game.format_alive_title(candidate) == f"{released.title_name}王"
    assign.assert_called_once_with(released.title_name)
    assert candidate.fief_region in PROVINCES
    assert game.available_title_pools[2] == []
    assert_regrant_history(game, released, candidate, original_id)
    assert game._fiscal_expense() == game._clan_stipend_total == 444.0
    assert len(game.event_happened) == 2
    grant = game.event_happened[-1]
    assert (grant["subject"], grant["subject_role"]) == (candidate.name, candidate.title)
    assert candidate.fief_region in grant["event"]
    annual_titles(game)
    assert len(game.event_happened) == 2
    assign.assert_called_once()


@pytest.mark.parametrize("rank", [1, 2])
def test_normal_available_name_grants_once_with_real_stipend(rank):
    game = TitlePoolGame()
    candidate = add_person(game, 500, rank=rank, age=10)
    original = list(game.available_title_pools[rank])
    annual_titles(game)
    assert (candidate.title_name, candidate.title_rank, candidate.has_title) == (
        original[0], rank, True,
    )
    assert game.available_title_pools[rank] == original[1:]
    assert game._fiscal_expense() == CLAN_STIPEND_BY_RANK[rank]
    assert len(assert_active_rows(game)) == 1
    assert len(game.event_happened) == 1
    annual_titles(game)
    assert game.available_title_pools[rank] == original[1:]
    assert len(game.event_happened) == 1


@pytest.mark.parametrize("rank", [1, 2])
def test_empty_available_pool_fallback_uses_only_remaining_fresh_name(rank):
    game, holders = occupied_game(rank, leave_fresh=1)
    fresh = game.rank_name_pools[rank][-1]
    game.available_title_pools[rank] = []
    candidate = add_person(game, 500, rank=rank, age=18)
    annual_titles(game)
    assert candidate.has_title and candidate.title_name == fresh
    assert game.available_title_pools[rank] == []
    assert len(assert_active_rows(game)) == len(holders) + 1
    assert len(game.event_happened) == 1


@pytest.mark.parametrize("rank", [1, 2])
@pytest.mark.parametrize("fresh_in_available", [False, True])
def test_legacy_pool_in_use_entries_are_not_consumed_or_regranted(
    rank, fresh_in_available, tmp_path,
):
    game, holders = occupied_game(rank, leave_fresh=1)
    busy = holders[0].title_name
    fresh = game.rank_name_pools[rank][-1]
    dirty = [busy, fresh, busy] if fresh_in_available else [busy, busy]
    game.available_title_pools[rank] = dirty
    path = tmp_path / "legacy-title-pool.json"
    game.save_game_to_path(path)
    restored = TitlePoolGame()
    restored.load_game_from_path(path)
    candidate = add_person(restored, 500, rank=rank)
    annual_titles(restored)
    assert (candidate.has_title, candidate.title_name) == (True, fresh)
    assert restored.available_title_pools[rank] == [busy, busy]
    assert len(assert_active_rows(restored)) == len(holders) + 1
    assert len(restored.event_happened) == 1

    waiting = add_person(restored, 501, rank=rank)
    annual_titles(restored)
    annual_titles(restored)
    assert_deferred(waiting, rank)
    assert restored.available_title_pools[rank] == [busy, busy]
    assert len(restored.event_happened) == 1
    restored._fiscal_expense()
    assert restored._clan_stipend_total == (len(holders) + 1) * CLAN_STIPEND_BY_RANK[rank]


def test_deferred_intent_survives_real_save_load_and_later_annual_retry(tmp_path):
    game, holders = occupied_game()
    candidate = add_person(game, 500, age=10)
    annual_titles(game)
    assert_deferred(candidate, 2)
    original_id = next(f["id"] for f in game.collect_fiefs()
                       if f["current"] is holders[0])
    path = tmp_path / "waiting-title.json"
    game.save_game_to_path(path)
    restored = TitlePoolGame()
    restored.load_game_from_path(path)
    candidate = restored.get_person_by_id(500)
    assert_deferred(candidate, 2)
    restored._fiscal_expense()
    assert restored._clan_stipend_total == 444.0
    released = restored.get_person_by_id(holders[0].id)
    released.is_alive, released.death_year = False, restored.year
    annual_titles(restored)
    assert_deferred(candidate, 2)
    restored.year += 1
    restored.gamemin_family_aging_death()
    annual_titles(restored)
    assert (candidate.age, candidate.has_title, candidate.title_rank) == (11, True, 2)
    assert candidate.title_name == released.title_name
    assert not hasattr(candidate, "pending_title_rank")
    assert_regrant_history(restored, released, candidate, original_id)
    restored._fiscal_expense()
    assert restored._clan_stipend_total == 444.0


def test_dead_holder_pending_inheritance_keeps_its_name_reserved():
    game, holders = occupied_game()
    heir = add_person(game, 600, age=9, father=holders[0])
    candidate = add_person(game, 500, age=18)
    holders[0].is_alive, holders[0].death_year = False, game.year
    # A stale pool entry cannot preempt the real transfer later in this pass.
    game.available_title_pools[2] = [holders[0].title_name]
    annual_titles(game)
    assert_deferred(candidate, 2)
    assert heir.has_title and heir.title_name == holders[0].title_name
    assert game.available_title_pools[2] == [holders[0].title_name]
    assert len(assert_active_rows(game)) == 111
    assert len(game.event_happened) == 1


def test_deferred_candidate_can_inherit_by_real_adoption_without_stale_intent():
    game, holders = occupied_game()
    root = add_person(game, 2000, rank=0, age=70)
    recipient = holders[0]
    recipient.father_id = root.id
    root.children.append(recipient.id)
    donor = add_person(game, 2001, rank=3, age=40, father=root)
    candidate = add_person(game, 500, age=10, father=donor)
    annual_titles(game)
    assert_deferred(candidate, 2)
    recipient.is_alive, recipient.death_year = False, game.year
    annual_titles(game)
    assert (candidate.father_id, candidate.adopted_from) == (recipient.id, donor.id)
    assert candidate.id in recipient.children and candidate.id not in donor.children
    assert candidate.has_title and candidate.title_name == recipient.title_name
    assert candidate.title_rank == 2 and not candidate.is_heir
    assert candidate.fief_region == recipient.fief_region
    assert not hasattr(candidate, "pending_title_rank")
    assert game.available_title_pools[2] == []
    assert len(game.event_happened) == 1
    assert_active_rows(game)


@pytest.mark.parametrize("rank", [1, 2])
def test_missing_name_pools_defer_without_a_nameless_paid_title(rank):
    game = TitlePoolGame()
    game.available_title_pools.pop(rank)
    game.rank_name_pools.pop(rank)
    candidate = add_person(game, 500, rank=rank, age=18)
    annual_titles(game)
    assert_deferred(candidate, rank)
    assert game._fiscal_expense() == 0.0
    assert game.event_happened == []


def test_real_qt_fief_table_keeps_every_new_active_holder_visible():
    from PySide6.QtCore import QCoreApplication, QEvent, Qt
    from PySide6.QtWidgets import QApplication, QLabel, QTableWidget
    from dynasty.app import DynastyApp

    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    game, holders = occupied_game()
    candidate = add_person(game, 500, age=18)
    game.fief_table = QTableWidget(0, 4)
    game.fief_count_label = QLabel()
    try:
        annual_titles(game)
        DynastyApp.update_fief_list(game)
        assert game.fief_table.rowCount() == 111
        assert {game.fief_table.item(row, 2).text() for row in range(111)} == {
            p.name for p in holders
        }
        initial_fiefs = assert_active_rows(game)
        assert {game.fief_table.item(row, 0).data(Qt.UserRole) for row in range(111)} == {
            f["id"] for f in initial_fiefs
        }
        original_id = next(f["id"] for f in initial_fiefs if f["current"] is holders[0])
        holders[0].is_alive, holders[0].death_year = False, game.year
        annual_titles(game)
        game.year += 1
        game.gamemin_family_aging_death()
        annual_titles(game)
        DynastyApp.update_fief_list(game)
        old, new = assert_regrant_history(game, holders[0], candidate, original_id)
        assert game.fief_table.rowCount() == 112
        active_rows = [row for row in range(112)
                       if game.fief_table.item(row, 3).text() == "存"]
        ended_rows = [row for row in range(112)
                      if game.fief_table.item(row, 3).text() == "绝"]
        assert len(active_rows) == 111 and len(ended_rows) == 1
        assert {game.fief_table.item(row, 2).text() for row in active_rows} == {
            p.name for p in holders[1:]
        } | {candidate.name}
        assert {game.fief_table.item(row, 0).data(Qt.UserRole) for row in range(112)} == {
            f["id"] for f in game.collect_fiefs()
        }
        row = next(row for row in active_rows
                   if game.fief_table.item(row, 0).data(Qt.UserRole) == new["id"])
        assert game.fief_table.item(row, 2).text() == candidate.name
        assert game.fief_table.item(row, 3).text() == "存"
        assert game.fief_table.item(row, 0).data(Qt.UserRole) != candidate.title_name
        old_row = ended_rows[0]
        assert game.fief_table.item(old_row, 0).data(Qt.UserRole) == old["id"]
        assert game.fief_table.item(old_row, 2).text() == "—"
    finally:
        game.fief_table.close()
        game.fief_table.deleteLater()
        game.fief_count_label.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


@pytest.mark.parametrize("rank", range(3, 9))
def test_general_and_lieutenant_ranks_still_need_no_fief_name(rank):
    game = TitlePoolGame()
    candidate = add_person(game, 500, rank=rank, age=10)
    annual_titles(game)
    assert candidate.has_title and candidate.title_rank == rank
    assert candidate.title_name == candidate.fief_region == ""
    assert candidate.title == game.get_rank_label(rank)
    assert game.event_happened == []
    assert game._fiscal_expense() == CLAN_STIPEND_BY_RANK[rank]
