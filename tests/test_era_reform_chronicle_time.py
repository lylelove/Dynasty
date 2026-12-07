"""Real event/era-history/JSON paths; no Qt or full annual simulation here."""
import copy
import json
import random

import pytest

from dynasty import flavor as fl
from dynasty import nianhao as nh
from dynasty.mixins import events, naming, omen
from dynasty.mixins.dimensions import DimensionsMixin
from dynasty.mixins.emperor import EmperorMixin
from dynasty.mixins.events import EventsMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.naming import NamingMixin
from dynasty.mixins.omen import OmenMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class EraGame(EventsMixin, EmperorMixin, NamingMixin, OmenMixin,
              DimensionsMixin, PersistenceMixin, HaremMixin,
              GameStateMixin, ResourcesMixin):
    def __init__(self):
        self.init_game_state()
        self.year = self.jinian = 3
        self.yearNumber = "开元"
        self.commit_nianhao(self.yearNumber)
        self.start_new_emperor_nianhao_history()
        for _ in range(2):
            self.record_current_year_for_nianhao()
        self.emperor = "李伯安"
        self.emperor_zunhao = "应天至道皇帝"
        self.emperor_id = 0
        self.emperor_hp = 30
        self.dynasty_hp = 60.0
        self.event_happened = []
        self.reset_reign_fortune_tracking()
        # Real try_offer_zunhao guard: this test is not about honorific rites.
        self.emperor_zunhao_frags = []


def run_event(game, monkeypatch, seed):
    """One seeded standard RNG, preserving real selection/policy/text call order."""
    rng = random.Random(seed)
    for module in (events, naming, nh, fl):
        monkeypatch.setattr(module, "random", rng)
    game.event_happen()


def earlier_records(game):
    # Same-year, older, and legacy records must not be swept into a reform.
    game.event_happened = [
        {"time": "开元二年·丙寅", "year": 2, "emperor_id": 0,
         "emperor": game.emperor_zunhao, "event": "往岁旧事。"},
        {"time": "开元三年·丁卯", "year": 3, "emperor_id": 0,
         "emperor": game.emperor_zunhao, "event": "本年较早阶段纪事。"},
        {"time": "开元三年", "emperor": "旧档帝", "event": "未带绝对年的旧档。"},
    ]
    return copy.deepcopy(game.event_happened)


def assert_times(game, records, expected):
    assert game.d_time == game.era_time_now() == expected
    assert all(record["time"] == expected for record in records)
    assert all(record["year"] == game.year for record in records)
    assert all(record["emperor_id"] == 0 for record in records)
    assert all(record["emperor"] == "应天至道皇帝" for record in records)


def test_a09_seed_zero_reform_and_new_json_keep_one_complete_time(monkeypatch, tmp_path):
    game = EraGame()
    before = earlier_records(game)
    game.event_list = [{"event": "固定事件", "dynasty_hp_change": -6,
                        "emperor_hp_change": 0}]
    game.event_chain_flags["天变"] = True
    run_event(game, monkeypatch, seed=0)

    assert game.yearNumber == "至元"  # Original audit input and real name selection.
    assert game.year == 3 and game.jinian == 1
    assert game.used_nianhao == ["开元", "至元"]
    assert game.current_emperor_nianhao_history == [
        {"nianhao": "开元", "years": 2}, {"nianhao": "至元", "years": 1},
    ]
    records = game.event_happened[len(before):]
    assert len(records) == 3
    assert records[0]["event"] == "固定事件"
    assert records[1]["event"].startswith("帝下诏罪己：")
    assert "改元「至元」" in records[2]["event"]
    assert_times(game, records, "至元元年·丁卯")
    assert game.event_happened[:len(before)] == before
    assert "天变" not in game.event_chain_flags
    assert game.dynasty_hp == 55 and game.emperor_hp == 30
    assert game.reign_trough_dynasty_hp == 54  # Tracking still precedes edict relief.

    # Later standard entry must use the cache, including after jinian advances.
    game.jinian += 1
    later = game.record_person_event("后续纪事。", "李某", "史官")
    assert_times(game, [later], "至元元年·丁卯")
    expected_events = copy.deepcopy(game.event_happened)
    target = tmp_path / "reform.json"
    payload = game.save_game_to_path(target)
    raw = json.loads(target.read_text(encoding="utf-8"))
    assert raw == payload
    assert raw["attrs"]["event_happened"] == expected_events
    loaded = EraGame()
    loaded.load_game_from_path(target)
    assert loaded.event_happened == expected_events
    assert loaded.era_time_now() == "至元元年·丁卯"
    assert loaded.current_emperor_nianhao_history == game.current_emperor_nianhao_history
    assert loaded.used_nianhao == game.used_nianhao

    # Next real event records the next year, without rewriting last year's cache.
    game.year += 1
    game.event_list = [{"event": "今年无事发生。", "dynasty_hp_change": 0}]
    run_event(game, monkeypatch, seed=4)
    assert game.era_time_now() == "至元二年·戊辰"
    assert game.event_happened[:-1] == expected_events
    assert game.current_emperor_nianhao_history[-1]["years"] == 2


@pytest.mark.parametrize("prefix,hint,seed,reform", [
    ("京师地动", True, 0, True),
    ("京师地动", False, 4, True),   # Disaster, reform, but no self-reproach edict.
    ("京师地动", False, 0, False),  # Eligible shock, actual probability declines.
    ("京师地动", True, 4, False),   # Edict but actual probability declines reform.
    ("风调雨顺", False, 0, False),
    ("边关大捷", False, 4, True),   # Auspicious reform also keeps the sexagenary year.
    ("今年无事", True, 0, False),   # Hint does not bypass the impact threshold.
])
def test_real_stock_event_branches(monkeypatch, prefix, hint, seed, reform):
    game = EraGame()
    before = earlier_records(game)
    stock = next(event for event in game.event_list if event["event"].startswith(prefix))
    game.event_list = [stock]
    game.event_chain_flags = {"天变": True, "保留旗标": True} if hint else {"保留旗标": True}
    old_dims = game.dims.copy()
    run_event(game, monkeypatch, seed)

    assert (game.yearNumber != "开元") is reform
    records = game.event_happened[len(before):]
    assert len(records) == 1 + int(hint) + int(reform)
    assert records[0]["event"] == stock["event"]
    if hint:
        assert records[1]["event"].startswith("帝下诏罪己：")
    if reform:
        assert "改元" in records[-1]["event"]
    assert_times(game, records, fl.era_time(3, game.yearNumber, 1 if reform else 3))
    assert game.event_happened[:len(before)] == before
    assert game.dynasty_hp == 60 + stock["dynasty_hp_change"] + int(hint)
    assert game.emperor_hp == 30 + stock.get("emperor_hp_change", 0)
    assert game.event_chain_flags == {"保留旗标": True}
    assert game.used_nianhao == (["开元", game.yearNumber] if reform else ["开元"])
    assert game.current_emperor_nianhao_history == (
        [{"nianhao": "开元", "years": 2}, {"nianhao": game.yearNumber, "years": 1}]
        if reform else [{"nianhao": "开元", "years": 3}]
    )
    assert game.dims == {key: value + stock.get("dim_change", {}).get(key, 0)
                         for key, value in old_dims.items()}


def test_real_omen_sets_hint_then_next_event_reforms_without_rewriting_omen(monkeypatch):
    game = EraGame()
    game.year = game.jinian = 2
    game.d_time = fl.era_time(2, "开元", 2)
    pool = [item for item in fl.OMEN_AUSPICIOUS + fl.OMEN_OMINOUS
            if game._omen_eligible(item)]
    earthquake = next(item for item in pool if "京师地震" in item["text"])
    preceding_weight = sum(item.get("weight", 1) for item in pool[:pool.index(earthquake)])
    draws = iter([0.0, (preceding_weight + earthquake.get("weight", 1) / 2)
                  / sum(item.get("weight", 1) for item in pool)])
    rng = random.Random(23)
    monkeypatch.setattr(omen, "random", rng)
    monkeypatch.setattr(rng, "random", lambda: next(draws))
    game._omen_yearly()  # Real eligibility, weighted choice, effects and flag creation.
    assert game.event_chain_flags["天变"] is True
    prior_omen = copy.deepcopy(game.event_happened)
    assert prior_omen[0]["time"] == "开元二年·丙寅"
    game.year = game.jinian = 3
    game.event_list = [next(e for e in game.event_list if e["event"].startswith("京师地动"))]
    run_event(game, monkeypatch, seed=0)
    assert game.yearNumber == "至元"
    assert_times(game, game.event_happened[1:], "至元元年·丁卯")
    assert game.event_happened[:1] == prior_omen
