"""Year-end reign extrema, through real Qt annual orchestration and shilu UI.

Isolated numeric cases retain real events, emperor, accession, fortune, finance,
omens, dimensions and history. Ownership/terminal cases run all annual domains.
Only modal display is observed synchronously; no main event loop or save files.
"""
import copy
import json
import os
import random
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QLabel

from dynasty.app import DynastyApp
from dynasty import flavor as fl
from dynasty.mixins import events, omen
from dynasty.mixins.emperor import EmperorMixin
from dynasty.mixins.succession import SuccessionMixin
from dynasty.models import Person


@pytest.fixture
def game(monkeypatch):
    qt = QApplication.instance() or QApplication([])
    assert qt.platformName() == "offscreen"
    rng = random.getstate()
    random.seed(20261201)

    def no_loop(*args, **kwargs):
        pytest.fail("Unexpected modal/main event loop")

    monkeypatch.setattr(QApplication, "exec", no_loop)
    monkeypatch.setattr(QDialog, "exec", no_loop)
    window = DynastyApp()
    window.timer.stop()
    window.auto_run = False
    window.dynasty, window.emperor, window.yearNumber = "唐", "李先帝", "贞观"
    window.gamestart()
    try:
        yield window
    finally:
        for timer in window.findChildren(QTimer):
            timer.stop()
            assert not timer.isActive()
        window.close()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        random.setstate(rng)


def prepare_year(game, monkeypatch, *, isolate=False, dying=False, successor_ab=9):
    founder = game.get_person_by_id(game.current_emperor_pid)
    successor = next(p for p in game.people
                     if p.father_id == founder.id and p.gender == "M")
    game.year = game.dynasty_age = 10
    game.emperor_age = founder.age = 52
    founder.birth_year = -42
    game.emperor_hp = founder.hp = 1 if dying else 20
    game.emperor_ab = founder.ability = 5
    founder.traits = ["好学"]
    successor.age, successor.birth_year, successor.hp = 24, -14, 50
    successor.ability, successor.traits = successor_ab, ["好学"]
    game.next_emperor_pid = game.crown_prince_pid = successor.id
    game.jinian = 10
    game.current_emperor_nianhao_history = [{"nianhao": "贞观", "years": 10}]
    game.dynasty_hp, game.treasury = 50.0, 320.0
    game.dims = dict.fromkeys(("民力", "吏治", "军备", "财赋"), 60.0)
    game.amuse, game.hardworking = 60, 40
    game.reset_reign_fortune_tracking()
    game.dynasty_hp_history = []
    game.record_dynasty_hp_history()
    game.event_list = [copy.deepcopy(game.event_list[0])]
    monkeypatch.setattr(events.nh, "should_gaiyuan", lambda *a, **k: False)
    monkeypatch.setattr(game, "suggest_accession_nianhao", lambda: "承平")
    if isolate:
        for name in (
            "gamemin_family_aging_death", "gamemin_family_marriage_birth",
            "gamemin_family_shihao_titles", "_clan_politics", "gamemin_party",
            "gamemin_court", "gamemin_exam", "gamemin_local_gov",
            "gamemin_military", "gamemin_eunuch", "gamemin_harem",
            "gamemin_rebellion", "gamemin_foreign", "prune_unimportant_people",
        ):
            monkeypatch.setattr(game, name, lambda: None)
        game.ministers, game.local_officials, game.military_officials = [], [], []
        game.clan_regent_pid = None
    return founder, successor


def select_omen(game, monkeypatch, text):
    """Keep real eligibility, weighted sampler and effects; direct RNG input."""
    draws = 0

    def draw():
        nonlocal draws
        draws += 1
        if draws == 1:
            return 0.0
        if draws == 2:
            pool = [o for o in fl.OMEN_AUSPICIOUS + fl.OMEN_OMINOUS
                    if game._omen_eligible(o)]
            total = sum(o.get("weight", 1) for o in pool)
            before = 0.0
            for item in pool:
                if text in item["text"]:
                    return (before + item.get("weight", 1) / 2) / total
                before += item.get("weight", 1)
            pytest.fail(f"Real omen not eligible: {text}")
        return 0.99

    monkeypatch.setattr(omen, "random", SimpleNamespace(random=draw))


def shilu_texts(game, monkeypatch, record):
    observed = []

    def at_display(dialog):
        assert dialog.windowTitle().startswith("实录")
        observed.extend(label.text() for label in dialog.findChildren(QLabel))
        return 0

    monkeypatch.setattr(QDialog, "exec", at_display)
    game.show_emperor_shilu_dialog(record)
    assert observed
    return observed


def current_point(game):
    point = game.dynasty_hp_history[-1]
    assert point == {
        "year": game.year, "hp": round(max(0.0, game.dynasty_hp), 2),
        "emperor": game.emperor, "emperor_id": game.emperor_id,
        "nianhao": game.yearNumber, "jinian": game.jinian,
        "time": fl.era_time(game.year, game.yearNumber, game.jinian),
        "dims": {k: round(v, 1) for k, v in game.dims.items()},
    }
    assert sum(p["year"] == game.year for p in game.dynasty_hp_history) == 1
    return point


def test_late_peak_survives_reversal_and_changes_real_recorded_merit(game, monkeypatch):
    founder, successor = prepare_year(game, monkeypatch, isolate=True)
    game.emperor_id = game.harem_last_emperor_id = 2  # Avoid founder verdict special case.
    game.dynasty_hp = 84.5
    game.reset_reign_fortune_tracking()
    game.record_dynasty_hp_history()
    select_omen(game, monkeypatch, "凤凰见于")
    start_hp = game.dynasty_hp
    event_hp_delta = game.event_list[0].get("dynasty_hp_change", 0)
    omen_entry = next(item for item in fl.OMEN_AUSPICIOUS if "凤凰见于" in item["text"])
    omen_hp_delta = omen_entry.get("hp", 0)
    hp_stages = {}
    for name in ("event_happen", "gamemin_dynasty", "gamemin_omen"):
        real = getattr(game, name)

        def observed(*args, _name=name, _real=real, **kwargs):
            before = game.dynasty_hp
            result = _real(*args, **kwargs)
            hp_stages[_name] = (before, game.dynasty_hp)
            return result

        monkeypatch.setattr(game, name, observed)
    assert game.evaluate_reign_merit.__func__ is EmperorMixin.evaluate_reign_merit
    game.gamemin()
    peak = game.dynasty_hp
    first_point = copy.deepcopy(current_point(game))
    event_before, event_after = hp_stages["event_happen"]
    omen_before, omen_after = hp_stages["gamemin_omen"]
    assert event_after == pytest.approx(event_before + event_hp_delta)
    assert omen_after == pytest.approx(omen_before + omen_hp_delta)
    expected_peak = max(start_hp, event_after, hp_stages["gamemin_dynasty"][1], omen_after)
    assert peak == pytest.approx(expected_peak)
    assert any("凤凰见于" in e["event"] for e in game.event_happened)
    assert first_point["hp"] == round(peak, 2)
    assert first_point["hp"] != peak  # This fixture deliberately preserves the unrounded/cache distinction.
    # Deliberately defer the extrema assertion until the real second-year death,
    # so the counterproof demonstrates the persisted merit, not only live state.
    game.event_list = [{"event": "大兴土木，营建{宫}，采木于{省}，劳民伤财。",
                        "emperor_hp_change": -1, "dynasty_hp_change": -4}]
    game.emperor_hp = founder.hp = 2
    second_event_hp_delta = game.event_list[0].get("dynasty_hp_change", 0)
    recorded_hp = []
    real_record = game._record_emperor

    def capture_record(*args, **kwargs):
        result = real_record(*args, **kwargs)
        recorded_hp.append(game.dynasty_hp)
        return result

    monkeypatch.setattr(game, "_record_emperor", capture_record)
    monkeypatch.setattr(omen, "random", SimpleNamespace(random=lambda: 0.99))
    game.gamemin()
    record = game.listjson[0]
    labels = shilu_texts(game, monkeypatch, record)
    print(json.dumps({"case": "late-peak", "pid": founder.id, "year11": first_point,
                      "actual_peak": peak, "record": record, "shilu": labels}, ensure_ascii=False))
    assert not founder.is_alive and game.current_emperor_pid == successor.id
    assert game.dynasty_hp_history[-2] == first_point
    assert record["pid"] == founder.id and record["id"] == 2
    assert record["dynasty_hp_start"] == 84.5
    second_event_before, second_event_after = hp_stages["event_happen"]
    assert second_event_after == pytest.approx(second_event_before + second_event_hp_delta)
    assert recorded_hp == [record["dynasty_hp_end"]]
    assert record["dynasty_hp_peak"] == peak  # Unrounded, not the 85.22 history cache.
    assert game._last_reign_merit["peak"] == peak
    assert record["merit"] == round(game._last_reign_merit["merit"], 2)
    history_summary = (
        f"始{record['dynasty_hp_start']:.0f}　终{record['dynasty_hp_end']:.0f}"
        f"　峰{record['dynasty_hp_peak']:.0f}　谷{record['dynasty_hp_trough']:.0f}"
    )
    assert history_summary in labels
    assert f"<i>{record['shichen']}</i>" in labels
    assert current_point(game)["emperor_id"] == 3


def test_late_trough_survives_recovery_then_real_death(game, monkeypatch):
    founder, successor = prepare_year(game, monkeypatch, isolate=True)
    select_omen(game, monkeypatch, "京师地震")
    game.gamemin()
    trough = game.dynasty_hp
    first_point = copy.deepcopy(current_point(game))
    assert trough == pytest.approx(47.72222222222222)
    assert any("京师地震" in e["event"] for e in game.event_happened)
    game.event_list = [{"event": "减免赋税，与民休息。",
                        "emperor_hp_change": 0, "dynasty_hp_change": 4}]
    game.emperor_hp = founder.hp = 1
    monkeypatch.setattr(omen, "random", SimpleNamespace(random=lambda: 0.99))
    game.gamemin()
    record = game.listjson[0]
    labels = shilu_texts(game, monkeypatch, record)
    print(json.dumps({"case": "late-trough", "pid": founder.id, "year11": first_point,
                      "actual_trough": trough, "record": record, "shilu": labels}, ensure_ascii=False))
    assert not founder.is_alive and game.current_emperor_pid == successor.id
    assert game.dynasty_hp_history[-2] == first_point
    assert record["dynasty_hp_end"] == pytest.approx(52.72222222222222)
    assert record["dynasty_hp_trough"] == trough
    assert game._last_reign_merit["trough"] == trough
    assert "始50　终53　峰53　谷48" in labels
    current_point(game)


@pytest.mark.parametrize("successor_ab", [1, 9])
def test_year_end_samples_successor_without_rewriting_death_snapshot(game, monkeypatch, successor_ab):
    founder, successor = prepare_year(game, monkeypatch, dying=True, successor_ab=successor_ab)
    select_omen(game, monkeypatch, "京师地震")
    assert game.find_successor.__func__ is SuccessionMixin.find_successor
    assert game.find_successor() == successor.id
    records_at_death, samples, order = [], [], []
    real_record, real_track = game._record_emperor, game.track_reign_dynasty_fortune

    def record_death():
        real_record()
        records_at_death.append(copy.deepcopy(game.listjson[-1]))

    def track():
        order.append("track")
        samples.append((game.current_emperor_pid, game.dynasty_hp))
        return real_track()

    monkeypatch.setattr(game, "_record_emperor", record_death)
    monkeypatch.setattr(game, "track_reign_dynasty_fortune", track)
    for name in ("finish_fiscal_year", "gamemin_omen", "gamemin_dimensions", "record_dynasty_hp_history"):
        real = getattr(game, name)

        def observed(*args, _real=real, _name=name, **kwargs):
            order.append(_name)
            return _real(*args, **kwargs)

        monkeypatch.setattr(game, name, observed)
    game.gamemin()
    assert len(records_at_death) == 1
    assert game.listjson == records_at_death
    old = game.listjson[0]
    assert old["pid"] == founder.id and old["dynasty_hp_end"] == 50
    assert old["dynasty_hp_peak"] == old["dynasty_hp_trough"] == 50
    assert old["merit"] == 0.30
    assert not founder.is_alive and game.current_emperor_pid == successor.id
    assert (game.emperor_id, game.yearNumber, game.jinian) == (2, "承平", 1)
    assert samples[-1] == (successor.id, game.dynasty_hp)
    assert order[-5:] == ["finish_fiscal_year", "gamemin_omen", "gamemin_dimensions",
                          "track", "record_dynasty_hp_history"]
    assert game.reign_trough_dynasty_hp <= game.dynasty_hp <= game.reign_peak_dynasty_hp
    assert game.initial_dynasty_hp != 50
    assert not game._fiscal_year_open and game._war_cost_this_year == 0
    point = copy.deepcopy(current_point(game))
    print(json.dumps({"case": "ownership", "successor_ab": successor_ab,
                      "old_pid": founder.id, "new_pid": successor.id,
                      "death_record": old, "last_sample": samples[-1], "point": point,
                      "tail": order[-5:]}, ensure_ascii=False))


@pytest.mark.parametrize("restart", [False, True], ids=["terminal", "restart-same-year"])
def test_extinction_or_restart_never_runs_ordinary_year_end_sample(game, monkeypatch, restart):
    founder, _ = prepare_year(game, monkeypatch, dying=True)
    father = Person(1001, "李先考", "M", -40, None, None, 1)
    father.is_alive, father.hp, father.death_year = False, 0, 0
    founder.father_id, founder.children = father.id, []
    father.children = [founder.id]
    game.people = [father, founder]
    game.rebuild_people_index()
    game.next_emperor_pid = game.crown_prince_pid = None
    game.emperor_age = founder.age = 12
    founder.birth_year = -2
    assert game.find_successor() is None
    old_history = game.dynasty_hp_history
    samples, displayed = [], []
    real_track = game.track_reign_dynasty_fortune

    def tracking_state():
        return copy.deepcopy((game.year, game.current_emperor_pid, game.dynasty_hp,
                              game.initial_dynasty_hp, game.reign_peak_dynasty_hp,
                              game.reign_trough_dynasty_hp, game.listjson, game.dynasty_hp_history))

    def track():
        samples.append((game.current_emperor_pid, game.dynasty_hp))
        return real_track()

    def at_display(dialog):
        assert dialog is game.end_game_dialog
        assert game.dynasty_hp == 0 and old_history[-1]["hp"] == 0
        assert game.listjson[0]["dynasty_hp_end"] == 50
        if restart:
            game.dio2()
            game.dynasty, game.emperor, game.yearNumber = "宋", "赵新帝", "建隆"
            game.gamestart()
            game.year = 11  # Same number, distinct annual history identity.
        displayed.append((tracking_state(), len(samples)))
        return 0

    monkeypatch.setattr(game, "track_reign_dynasty_fortune", track)
    monkeypatch.setattr(QDialog, "exec", at_display)
    game.gamemin()
    assert len(displayed) == 1
    assert tracking_state() == displayed[0][0]
    assert len(samples) == displayed[0][1]
    assert old_history[-1]["year"] == 11 and old_history[-1]["hp"] == 0
    if restart:
        assert game.dynasty_hp_history is not old_history
        assert len(game.dynasty_hp_history) == 1 and game.dynasty_hp_history[0]["year"] == 0
        assert game.reign_peak_dynasty_hp == game.reign_trough_dynasty_hp == 100
    else:
        assert game.dynasty_hp == 0
        assert game.reign_peak_dynasty_hp == game.reign_trough_dynasty_hp == 50
        before = tracking_state()
        game.gamemin()
        assert tracking_state() == before
    print(json.dumps({"case": "terminal-guard", "restart": restart,
                      "samples_after_display": samples[displayed[0][1]:],
                      "old_terminal_point": old_history[-1]}, ensure_ascii=False))
