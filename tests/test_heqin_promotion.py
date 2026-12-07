"""A22-F3: real marriage, title, fiscal and persistence consumers, without Qt.

Only the foreign module's RNG is scripted. Person, annual family/title stages,
events, dimensions, finance and save/load all use their production code. The
fixture supplies a small legal family rather than running unrelated game years.
"""
import copy
import random
from types import SimpleNamespace

import pytest

from dynasty.mixins import foreign
from dynasty.mixins.dimensions import DimensionsMixin
from dynasty.mixins.emperor import EmperorMixin
from dynasty.mixins.eunuch import EunuchMixin
from dynasty.mixins.events import EventsMixin
from dynasty.mixins.family import FamilyMixin
from dynasty.mixins.finance import FinanceMixin, FEMALE_STIPEND_BY_RANK
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.naming import NamingMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.mixins.titles import TitlesMixin
from dynasty.models import Person
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class HeqinGame(
    foreign.ForeignMixin, FamilyMixin, TitlesMixin, FinanceMixin,
    DimensionsMixin, EventsMixin, EmperorMixin, EunuchMixin, PersistenceMixin,
    GameStateMixin, ResourcesMixin, NamingMixin, HaremMixin,
):
    def __init__(self):
        self.init_game_state()


@pytest.fixture(autouse=True)
def deterministic_rng(monkeypatch):
    state = random.getstate()
    random.seed(20261201)
    monkeypatch.setattr(foreign, "random", SimpleNamespace(
        random=lambda: 0.0, uniform=lambda low, high: 0.0,
        choice=random.Random(22).choice,
    ))
    yield
    random.setstate(state)


def make_game(rank=2, age=14):
    game = HeqinGame()
    game.year = 61
    game.ongame = True
    game.dynasty, game.emperor, game.yearNumber = "唐", "李先帝", "贞观"
    game.steppe_khan = "拓跋曷萨"
    game.steppe_strength = 70.0
    game.treasury = 500.0
    game.dims.update({"军备": 40.0, "民力": 60.0, "吏治": 60.0})
    emperor = Person(1, "李先帝", "M", game.year - 65, None, None, 0)
    emperor.age, emperor.hp = 65, 50
    game.current_emperor_pid = emperor.id
    father = Person(2, "李宗藩", "M", game.year - 45, emperor.id, None, 1)
    father.age, father.hp = 45, 50
    father.title_rank = 2 if rank == 3 else 1
    father.has_title, father.title_name = True, "永安"
    emperor.children = [father.id]
    woman = Person(3, "李宗女", "F", game.year - age,
                   emperor.id if rank == 1 else father.id, None, 1 if rank == 1 else 2)
    woman.age, woman.hp = age, 50
    woman.female_rank, woman.title_name = rank, "永宁"
    (emperor if rank == 1 else father).children.append(woman.id)
    game.people = [emperor, father, woman]
    game.rebuild_people_index()
    game.ministers, game.local_officials, game.military_officials = [], [], []
    game.military_posts = {}
    game.gamemin_family_shihao_titles()
    return game, woman


def assert_promoted(game, woman):
    assert woman.female_rank == 1
    assert woman.title_name == "永宁"
    assert woman.title == game.format_alive_title(woman) == "永宁公主"
    assert woman.married == game.steppe_khan == game.steppe_heqin_khan
    assert game.heqin_active()
    assert (game.steppe_heqin_year, game.heqin_last_year) == (61, 61)
    assert woman.title_rank == 0 and woman.has_title is False


@pytest.mark.parametrize("rank", [2, 3], ids=["junzhu", "xianzhu"])
@pytest.mark.parametrize("age", [12, 28])
def test_collateral_success_promotes_real_candidate_and_stipend(rank, age):
    game, woman = make_game(rank, age)
    assert game.find_marriageable_princess(12, 28) is woman
    before = game._fiscal_expense()
    game._heqin_check()

    assert_promoted(game, woman)
    assert game.steppe_strength == 58.0
    assert game._fiscal_expense() - before == pytest.approx(
        0.6 - FEMALE_STIPEND_BY_RANK[rank],
    )
    assert len(game.event_happened) == 2  # Includes the initial empty sentinel.
    event = game.event_happened[-1]
    assert "以宗女李宗女封公主妻可汗拓跋曷萨" in event["event"]
    assert (event["subject"], event["subject_role"]) == (woman.name, "和亲公主")
    state = copy.deepcopy(game.__dict__)
    game._heqin_check()  # Active treaty still prevents another marriage/event.
    assert game.steppe_strength == state["steppe_strength"]
    assert game.event_happened == state["event_happened"]


def test_existing_princess_keeps_rank_title_and_original_event():
    game, woman = make_game(1)
    before = (woman.title_name, woman.title, game._fiscal_expense())
    game._heqin_check()
    assert_promoted(game, woman)
    assert (woman.title_name, woman.title, game._fiscal_expense()) == before
    assert "以公主李宗女妻可汗" in game.event_happened[-1]["event"]
    assert "封公主" not in game.event_happened[-1]["event"]


def test_candidate_selection_keeps_imperial_daughter_priority():
    game, collateral = make_game(2, 12)
    imperial = Person(4, "李帝女", "F", 33, game.current_emperor_pid, None, 1)
    imperial.age, imperial.hp = 28, 50
    imperial.female_rank, imperial.title_name = 1, "长乐"
    game._register_person(imperial)
    game.get_person_by_id(game.current_emperor_pid).children.append(imperial.id)
    game.gamemin_family_shihao_titles()
    assert game.find_marriageable_princess(12, 28) is imperial
    game._heqin_check()
    assert imperial.married == game.steppe_khan
    assert (collateral.female_rank, collateral.title, collateral.married) == (2, "永宁郡主", "")


@pytest.mark.parametrize("gate", [
    "no-khan", "active-treaty", "weak-steppe", "strong-and-rich",
    "cooldown", "probability-miss",
])
@pytest.mark.parametrize("rank", [2, 3])
def test_unsuccessful_attempt_never_promotes(monkeypatch, gate, rank):
    game, woman = make_game(rank)
    if gate == "no-khan":
        game.steppe_khan = ""
    elif gate == "active-treaty":
        game.steppe_heqin_khan = game.steppe_khan
    elif gate == "weak-steppe":
        game.steppe_strength = 54.999
    elif gate == "strong-and-rich":
        game.dims["军备"], game.treasury = 56.0, 801.0
    elif gate == "cooldown":
        game.heqin_last_year = game.year - 14
    else:
        monkeypatch.setattr(foreign.random, "random", lambda: foreign.HEQIN_CHANCE)
    before = copy.deepcopy(game.build_save_payload())
    game._heqin_check()
    after = game.build_save_payload()
    before.pop("saved_at")
    after.pop("saved_at")
    assert after == before
    assert woman.female_rank == rank


@pytest.mark.parametrize("damage", ["unranked", "male", "dead", "married", "too-young", "too-old"])
def test_ineligible_person_is_not_selected_or_promoted(damage):
    game, woman = make_game()
    if damage == "unranked":
        woman.female_rank = 0
    elif damage == "male":
        woman.gender = "M"
    elif damage == "dead":
        woman.is_alive = False
    elif damage == "married":
        woman.married = "既有仪宾"
    else:
        woman.age = 11 if damage == "too-young" else 29
    before = copy.deepcopy(woman.__dict__)
    events_before = copy.deepcopy(game.event_happened)
    assert game.find_marriageable_princess(12, 28) is None
    game._heqin_check()
    assert woman.__dict__ == before
    assert not game.heqin_active()
    assert game.event_happened == events_before


@pytest.mark.parametrize("rank", [2, 3])
def test_promotion_after_finance_bills_next_year_and_survives_title_years(monkeypatch, rank):
    game, woman = make_game(rank)
    # app.gamemin orders titles -> finance -> foreign -> fiscal close.
    old_expense = game._fiscal_expense()
    game.gamemin_finance(defer_war=True)
    charged_treasury = game.treasury
    draws = iter([0.0])  # Hit marriage, avoid unrelated raids/wokou/tribute.
    monkeypatch.setattr(foreign.random, "random", lambda: next(draws, 0.99))
    game.gamemin_foreign()
    game.finish_fiscal_year()
    assert_promoted(game, woman)
    assert game.last_fiscal_expense == round(old_expense, 1)
    assert game.treasury == charged_treasury  # No retroactive stipend top-up.
    new_expense = old_expense + 0.6 - FEMALE_STIPEND_BY_RANK[rank]
    monkeypatch.setattr(foreign.random, "random", lambda: 0.99)
    for year in (62, 63, 64):
        game.year = year
        game.gamemin_family_aging_death()
        game.gamemin_family_marriage_birth()
        game.gamemin_family_shihao_titles()
        assert_promoted(game, woman)
        treasury = game.treasury
        game.gamemin_finance(defer_war=True)
        assert game._clan_stipend_total == pytest.approx(new_expense)
        game.gamemin_foreign()
        game.finish_fiscal_year()
        assert game.last_fiscal_expense == round(new_expense + 30.0, 1)
        assert game.treasury == pytest.approx(treasury + 400.0 - new_expense - 30.0)
        assert woman.married == "拓跋曷萨"


@pytest.mark.parametrize("rank", [2, 3])
def test_promoted_rank_title_marriage_and_treaty_round_trip(tmp_path, rank):
    game, woman = make_game(rank)
    game._heqin_check()
    assert_promoted(game, woman)
    path = tmp_path / "heqin.json"
    game.save_game_to_path(path)
    loaded = HeqinGame()
    loaded.load_game_from_path(path)
    restored = loaded.get_person_by_id(woman.id)
    assert restored is loaded.people[-1] and restored is not woman
    assert_promoted(loaded, restored)
    assert loaded.event_happened == game.event_happened
    loaded.year += 1
    loaded.gamemin_family_aging_death()
    loaded.gamemin_family_marriage_birth()
    loaded.gamemin_family_shihao_titles()
    assert_promoted(loaded, restored)
    loaded._fiscal_expense()
    game._fiscal_expense()
    # Load fixups restore empty military seats: compare royal/female stipend
    # subtotal, not the fixture's intentionally seat-free total expenditure.
    assert loaded._clan_stipend_total == game._clan_stipend_total


@pytest.mark.parametrize("rank", [2, 3])
def test_load_does_not_infer_historical_promotion_from_event_text(tmp_path, rank):
    game, woman = make_game(rank)
    woman.married = game.steppe_heqin_khan = game.steppe_khan
    game.steppe_heqin_year = game.heqin_last_year = game.year
    game.record_person_event("以宗女李宗女封公主妻可汗拓跋曷萨", subject=woman.name)
    path = tmp_path / "historical.json"
    game.save_game_to_path(path)
    loaded = HeqinGame()
    loaded.load_game_from_path(path)
    restored = loaded.get_person_by_id(woman.id)
    assert restored.female_rank == rank
    assert restored.title_name == woman.title_name
    assert restored.title == woman.title
