"""Patron identity, real consumers/dismissal and JSON compatibility, without Qt.

RNG and the application-owned name allocator are directed. Models, party attack,
civil/local/eunuch departure, refill, ledgers, and file persistence stay real.
The scheduler test extracts the unmodified application method, no Qt import;
unrelated annual phases are no-ops, not a full application/year simulation.
"""
import ast
from copy import deepcopy
import os
from pathlib import Path
import random
import subprocess

import pytest

from dynasty import flavor as fl
from dynasty.mixins.court import CourtMixin, POST_SHOUFU, SIX_DEPUTIES
from dynasty.mixins.dimensions import DimensionsMixin
from dynasty.mixins.eunuch import (
    BINGBI_POSTS, EUNUCH_POSTS, EunuchMixin, POST_ZHANGYIN,
)
from dynasty.mixins.events import EventsMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.local_gov import LocalGovMixin, POST_ZHIFU
from dynasty.mixins.naming import NamingMixin
from dynasty.mixins.party import PartyMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.models import EunuchOfficial, LocalOfficial, Minister, Party
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class PatronGovernment(
    PartyMixin, CourtMixin, LocalGovMixin, EunuchMixin, EventsMixin,
    DimensionsMixin, PersistenceMixin, GameStateMixin, ResourcesMixin,
    NamingMixin, HaremMixin,
):
    def __init__(self):
        self.init_game_state()

    def generate_minister_name(self):
        return f"新内臣{self.next_official_id}"


def original_method(source, name):
    tree = ast.parse(source)
    node = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
                and n.name == name)
    from dynasty.mixins import party
    namespace = dict(vars(party))
    exec(compile(ast.Module(body=[node], type_ignores=[]), "<original-method>", "exec"),
         namespace)
    return namespace[name]


@pytest.fixture(autouse=True)
def random_state_and_optional_original(monkeypatch):
    state = random.getstate()
    random.seed(20261201)
    # Explicit counterproof mode changes only these two production functions,
    # not the independent fixture, assertions, helper methods, or lifecycle.
    if os.environ.get("DYNASTY_PATRON_BASELINE") == "1":
        source = subprocess.check_output([
            "git", "show", "b620cfe96731e6748fb6ed1c0d3255bd8452af8c:dynasty/mixins/party.py",
        ], text=True)
        for name in ("_party_eunuch_alliance_check", "_party_attack"):
            monkeypatch.setattr(PatronGovernment, name, original_method(source, name))
    yield
    random.setstate(state)


def make_game(monkeypatch, bind=True):
    game = PatronGovernment()
    game.year = 24
    game.d_time = "测试二十四年"
    game.emperor_id = game.party_last_emperor_id = game.eunuch_last_emperor_id = 1
    game.emperor_ab = 5
    game.emperor = "测试君"
    game.dynasty_hp = 80.0
    game.dims["吏治"] = 50.0
    game.party_last_found_year = game.last_jingcha_year = 24
    game.next_official_id = 10000
    party = Party(1, "洛党", "依附权要", 12)
    rival = Party(2, "齐党", "清议", 12)
    game.parties = [party, rival]
    for mid, post, owner in ((101, POST_SHOUFU, party),
                             (102, SIX_DEPUTIES[0], party),
                             (103, SIX_DEPUTIES[1], rival),
                             (104, SIX_DEPUTIES[2], rival)):
        m = Minister(mid, f"朝臣{mid}", -25, 5, post)
        m.party_id = owner.id
        m.ability = 2
        m.personality = []
        game.ministers.append(m)
        game.court_posts[post] = mid
        game._open_post_term(m, post, start_year=20)
    key = ("浙江", POST_ZHIFU, "杭州府")
    local = LocalOfficial(201, "地方党人", -20, 5, POST_ZHIFU, key[0], key[2])
    local.party_id = party.id
    game.local_officials.append(local)
    game.local_posts[key] = local.id
    game._open_local_term(local, *key, start_year=20)
    for index, post in enumerate(EUNUCH_POSTS):
        e = EunuchOfficial(801 + index, f"内臣{801 + index}", -30, -20, post)
        e.ability = 8 if post == POST_ZHANGYIN else 5
        e.death_age = 120
        e.post_since_year = 20
        game.eunuchs.append(e)
        game.eunuch_posts[post] = e.id
        game._open_eunuch_term(e, post, start_year=20)
    game._party_update_leaders_and_power()
    if bind:
        monkeypatch.setattr(random, "random", lambda: 0.0)
        game._party_eunuch_alliance_check()
    return game, party, rival


def replace_patron(game, ability=9, reason="罢"):
    old = game.get_eunuch_post_holder(POST_ZHANGYIN)
    replacement = game.get_eunuch_post_holder(BINGBI_POSTS[0])
    replacement.ability = ability
    game.get_eunuch_post_holder(BINGBI_POSTS[1]).ability = 3
    game._remove_eunuch(old, POST_ZHANGYIN, reason)
    if ability >= 5:
        game._eunuch_fill_vacancies()
    else:
        # Explicit boundary-state weak successor: production promotion forbids
        # ability<5; exercising that status does not claim it promotes naturally.
        game._move_eunuch(replacement, replacement.post, POST_ZHANGYIN)
    assert game.get_eunuch_post_holder(POST_ZHANGYIN) is replacement
    return old, replacement


def assert_cleansed(game, party):
    assert party.disbanded and party.disbanded_year == game.year
    assert party.leader_id is None and party.power == 0
    assert party.leader_history[-1]["end_reason"] == "党散"
    assert party.leader_history[-1]["end_year"] == game.year
    assert party.power_history[-1] == {"year": game.year, "power": 0, "members": 0}
    for mid in (101, 102):
        person = game.get_minister_by_id(mid)
        assert person.retired and person.is_alive and person.party_id is None
        assert game.court_posts[person.post] is None
        term = game.post_history[person.post][-1]
        assert (term["mid"], term["end_year"], term["exit"]) == (mid, game.year, "劾罢")
    local = game.local_officials[0]
    assert local.retired and local.is_alive and local.party_id is None
    assert list(game.local_posts.values()) == [None]
    term = game.local_post_history[next(iter(game.local_posts))][-1]
    assert (term["mid"], term["end_year"], term["exit"]) == (201, game.year, "劾罢")
    assert game.get_minister_by_id(103).party_id == 2
    assert not game.get_minister_by_id(103).retired


def test_real_alliance_binds_actual_holder_and_records_actor(monkeypatch):
    game, party, _ = make_game(monkeypatch)
    assert party.eunuch_allied and party.eunuch_allied_year == 24
    assert party.eunuch_patron_id == 801
    assert game.party_events[-1]["people"] == [{"id": 801, "name": "内臣801"}]


def test_original_holder_keeps_support_even_after_thresholds_change(monkeypatch):
    game, party, _ = make_game(monkeypatch)
    game.year += 1
    game.emperor_ab = 6
    game.get_eunuch_by_id(801).ability = 2
    before = deepcopy((game.court_posts, game.post_history, game.party_events))
    game._party_eunuch_alliance_check()
    assert game._party_eunuch_patron_status(party) is True
    assert not party.disbanded
    assert (game.court_posts, game.post_history, game.party_events) == before


@pytest.mark.parametrize("reason", ["卒", "退闲", "罢", "贬", "赐死", "伏诛"])
@pytest.mark.parametrize("ability", [2, 5, 9])
def test_replacement_never_inherits_and_real_purge_closes_terms(monkeypatch, reason, ability):
    game, party, _ = make_game(monkeypatch)
    game.year = 25
    old, new = replace_patron(game, ability, reason)
    before_events = len(game.party_events)
    game._party_eunuch_alliance_check()
    assert_cleansed(game, party)
    assert party.eunuch_patron_id == old.id != new.id
    assert game.eunuch_post_history[POST_ZHANGYIN][-2]["exit"] == reason
    assert game.eunuch_post_history[POST_ZHANGYIN][-2]["end_year"] == 25
    assert game.eunuch_post_history[POST_ZHANGYIN][-1]["mid"] == new.id
    assert len(game.party_events) == before_events + 1
    assert game.dims["吏治"] == 51.0
    before = deepcopy((game.post_history, game.local_post_history, game.party_events))
    # Repeat loss settlement only. A later full alliance check may legitimately
    # form a NEW recorded alliance with the other party and the strong successor.
    game._party_eunuch_patron_loss_check()
    assert (game.post_history, game.local_post_history, game.party_events) == before


def test_vacancy_preserves_existing_loss_contract(monkeypatch):
    game, party, _ = make_game(monkeypatch)
    game._remove_eunuch(game.get_eunuch_by_id(801), POST_ZHANGYIN, "卒")
    game._party_eunuch_alliance_check()
    assert_cleansed(game, party)


@pytest.mark.parametrize("invalid", ["is_alive", "retired", "disgraced", "different_id"])
def test_occupied_seat_is_not_proof_of_original_support(monkeypatch, invalid):
    game, party, _ = make_game(monkeypatch)
    old = game.get_eunuch_by_id(801)
    if invalid == "different_id":
        game._move_eunuch(game.get_eunuch_by_id(802), BINGBI_POSTS[0], POST_ZHANGYIN)
        assert old.is_alive and not old.retired  # Displacement alone suffices.
    else:
        setattr(old, invalid, invalid != "is_alive")
    game._party_eunuch_alliance_check()
    assert_cleansed(game, party)


@pytest.mark.parametrize("side", ["attack", "defence"])
def test_consumer_immediately_cleanses_after_same_year_refill(monkeypatch, side):
    game, party, rival = make_game(monkeypatch)
    replace_patron(game)
    # No intervening alliance check: consumer must reject the stale relation.
    attacker, defender = (party, rival) if side == "attack" else (rival, party)
    game._party_attack(attacker, defender)
    assert_cleansed(game, party)
    assert attacker.strife_wins == 0
    assert game.dynasty_hp == 80.0
    assert not game.get_minister_by_id(103).retired


@pytest.mark.parametrize("side", ["attack", "defence"])
@pytest.mark.parametrize("allied", [False, True])
def test_real_attack_and_defence_bonus_changes_actual_judgment(monkeypatch, side, allied):
    game, party, rival = make_game(monkeypatch)
    party.eunuch_allied = allied
    party.power = rival.power = 20
    attacker, defender = (party, rival) if side == "attack" else (rival, party)
    # Base attack fails narrowly; +12 wins. For defence, base attack succeeds
    # narrowly; +8 saves the real target. One target draw, then atk/dfn draws.
    draws = iter([0.0, 0.0 if side == "attack" else 0.3, 0.0])
    monkeypatch.setattr(random, "random", lambda: next(draws))
    game._party_attack(attacker, defender)
    win = allied if side == "attack" else not allied
    assert attacker.strife_wins == int(win)
    assert game.dynasty_hp == pytest.approx(79.7 if win else 80.0)
    target = game.get_minister_by_id(103 if side == "attack" else 101)
    assert target.retired == win
    assert game.post_history[target.post][-1]["end_year"] == (24 if win else None)


@pytest.mark.parametrize("roll,purged", [(0.0, True), (0.99, False)])
def test_new_emperor_probability_contract_unchanged(monkeypatch, roll, purged):
    game, party, _ = make_game(monkeypatch)
    game.emperor_id = 2
    monkeypatch.setattr(random, "random", lambda: roll)
    game._party_new_emperor_check()
    assert party.disbanded == purged
    if purged:
        assert_cleansed(game, party)
    else:
        assert game._party_eunuch_patron_status(party) is True


def test_unmodified_scheduler_party_before_real_eunuch_death_and_refill(monkeypatch):
    game, party, rival = make_game(monkeypatch)
    source = (Path(__file__).resolve().parents[1] / "dynasty/app.py").read_text()
    annual = original_method(source, "gamemin")
    game.ongame = True
    game.emperor_die = False
    # Leave the target annual phases real, replace only unrelated subsystems.
    node = ast.parse(source)
    method = next(n for n in ast.walk(node) if isinstance(n, ast.FunctionDef)
                  and n.name == "gamemin")
    calls = {n.func.attr for n in ast.walk(method) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)
             and n.func.value.id == "self"}
    for name in calls - {"gamemin_party", "gamemin_eunuch"}:
        monkeypatch.setattr(game, name, lambda *a, **kw: None, raising=False)
    game.get_eunuch_by_id(801).death_age = 55  # year 25 reaches natural death.
    game.emperor_ab = 6  # No legitimate new alliance with the incoming holder.
    monkeypatch.setattr(random, "random", lambda: 0.99)
    annual(game)
    assert game.year == 25 and not game.get_eunuch_by_id(801).is_alive
    assert game.get_eunuch_post_holder(POST_ZHANGYIN).id != 801
    # Before next year's party phase, same-year consumption is already safe.
    game._party_attack(party, rival)
    assert_cleansed(game, party)


def old_payload(game):
    payload = game.build_save_payload()
    for record in payload["objs"]:
        if record["cls"] == "Party":
            record["f"].pop("eunuch_patron_id", None)
    return payload


def test_json_file_round_trip_binds_original_not_successor(tmp_path, monkeypatch):
    game, party, _ = make_game(monkeypatch)
    replace_patron(game)
    path = tmp_path / "party.json"
    game.save_game_to_path(path)
    loaded = PatronGovernment()
    loaded.load_game_from_path(path)
    restored = loaded.get_party_by_id(party.id)
    assert restored.eunuch_patron_id == 801
    assert loaded.get_eunuch_post_holder(POST_ZHANGYIN).id == 802
    loaded._party_eunuch_alliance_check()
    assert_cleansed(loaded, restored)


@pytest.mark.parametrize("replacement", [False, True])
@pytest.mark.parametrize("wording", ["奥援", "外应"])
def test_old_save_recovers_only_explicit_original_event(monkeypatch, replacement, wording):
    game, party, _ = make_game(monkeypatch)
    event = game.party_events[-1]
    with monkeypatch.context() as patch:
        patch.setattr(fl, "pick", lambda *choices: choices[0 if wording == "奥援" else 1])
        event["event"] = fl.party_eunuch_ally_text(party.name, "内臣801")
    if replacement:
        replace_patron(game)
    loaded = PatronGovernment()
    loaded.apply_save_payload(old_payload(game))
    restored = loaded.get_party_by_id(1)
    assert restored.eunuch_patron_id is None  # Decoder uses default, no reroll/invention.
    loaded._party_eunuch_alliance_check()
    assert restored.eunuch_patron_id == 801
    if replacement:
        assert_cleansed(loaded, restored)
    else:
        assert not restored.disbanded and loaded._party_eunuch_patron_status(restored) is True


@pytest.mark.parametrize("damage", [
    "no_people", "wrong_party", "wrong_year", "wrong_name", "unrelated", "conflict",
])
@pytest.mark.parametrize("side", ["attack", "defence"])
def test_unprovable_old_save_suspends_bonus_without_inventing_purge(monkeypatch, damage, side):
    game, party, _ = make_game(monkeypatch)
    event = game.party_events[-1]
    if damage == "no_people":
        event.pop("people")
    elif damage in ("wrong_party", "wrong_year"):
        event["party_id" if damage == "wrong_party" else "year"] = -1
    elif damage == "wrong_name":
        event["people"][0]["name"] = "同名不据"
    elif damage == "unrelated":
        event["event"] = f"{party.name}清议内臣801。"
    else:
        other = deepcopy(event)
        other["people"] = [{"id": 802, "name": "内臣802"}]
        other["event"] = f"{party.name}附司礼监内臣802为奥援，冲突旧证。"
        game.party_events.append(other)
    replace_patron(game)
    loaded = PatronGovernment()
    loaded.apply_save_payload(old_payload(game))
    restored = loaded.get_party_by_id(1)
    before = deepcopy((loaded.court_posts, loaded.post_history, loaded.party_events))
    loaded._party_eunuch_alliance_check()
    assert restored.eunuch_patron_id is None and restored.eunuch_allied
    assert loaded._party_eunuch_patron_status(restored) is None
    assert not restored.disbanded
    assert (loaded.court_posts, loaded.post_history, loaded.party_events) == before
    # Unknown legacy support grants neither +12 attack nor +8 defence.
    rival = loaded.get_party_by_id(2)
    restored.power = rival.power = 20
    attacker, defender = (restored, rival) if side == "attack" else (rival, restored)
    draws = iter([0.0, 0.0 if side == "attack" else 0.3, 0.0])
    monkeypatch.setattr(random, "random", lambda: next(draws))
    loaded._party_attack(attacker, defender)
    assert attacker.strife_wins == (0 if side == "attack" else 1)
    if side == "defence":
        # The normal attack already removed one party member, at the same year;
        # final cleanup must still close the others without rewriting that term.
        assert loaded.get_minister_by_id(101).retired
    else:
        assert not loaded.get_minister_by_id(103).retired
    # A later actual vacancy is definite loss regardless of the unknown identity.
    loaded._remove_eunuch(loaded.get_eunuch_post_holder(POST_ZHANGYIN), POST_ZHANGYIN, "罢")
    loaded._party_eunuch_alliance_check()
    assert_cleansed(loaded, restored)
