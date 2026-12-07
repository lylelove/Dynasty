"""A02-01 (A11/A04): missing-field loads must not inherit an enke booking.

All save, schedule, admission and event functions are current production code.
Pure-domain cases set the year explicitly (not a whole-year simulation); only
the booking probability is forced, in a narrowly scoped monkeypatch context.
The Qt case separately exercises complete, unpatched gamemin years.
"""

import json
import random

import pytest

from dynasty.mixins.career import CareerMixin
from dynasty.mixins.court import CourtMixin
from dynasty.mixins.dynasty_logic import DynastyLogicMixin
from dynasty.mixins.events import EventsMixin
from dynasty.mixins.exam import ExamMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.naming import NamingMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin, STATE_FIELD_DEFAULTS


class EnkeGame(PersistenceMixin, GameStateMixin, ResourcesMixin, NamingMixin,
               CareerMixin, ExamMixin, CourtMixin, HaremMixin, EventsMixin,
               DynastyLogicMixin):
    def __init__(self):
        self.init_game_state()
        self.emperor, self.yearNumber = "朱测试帝", "测试"
        self.emperor_ab = 9  # No unrelated scandal branch.
        self.init_exam()


@pytest.fixture(autouse=True)
def stable_rng():
    state = random.getstate()
    random.seed(202612010201)
    try:
        yield
    finally:
        random.setstate(state)


def advance_exam(game, year):
    """Real complete exam-domain year; other annual domains are not invoked."""
    game.year = game.jinian = year
    game.gamemin_exam()


def book_real_enke(game, monkeypatch, year=2):
    game.year = game.jinian = year
    game.emperor_id += 1
    with monkeypatch.context() as patch:
        patch.setattr(random, "random", lambda: 0.0)
        game._exam_special_events()
    assert game._enke_pending is True
    assert game.next_exam_year == year + 1
    assert game.exam_last_emperor_id == game.emperor_id


def assert_admission(game, year, enke):
    session = game.exam_sessions[-1]
    assert session["year"] == year
    assert session["note"] == ("恩科" if enke else "")
    assert game.next_exam_year == year + 3
    assert game._enke_pending is False
    grads = [s for s in game.scholars if s.id in session["scholar_ids"]]
    assert len(grads) == len(session["scholar_ids"]) >= 3
    assert all(s.exam_year == year and s.junior_terms for s in grads)
    events = [e for e in game.event_happened if session["zhuangyuan"] in e["event"]]
    proclamations = [e for e in events if session["bangyan"] in e["event"]
                     and session["tanhua"] in e["event"]]
    assert len(proclamations) == 1
    assert ("新君嗣位，诏开恩科" in proclamations[0]["event"]) is enke
    assert proclamations[0]["time"] == session["time"]
    before = (len(game.exam_sessions), len(game.scholars), len(game.event_happened),
              game.next_official_id, game.dynasty_hp)
    game._exam_schedule_check()  # Same-year repeat cannot consume twice.
    assert before == (len(game.exam_sessions), len(game.scholars),
                      len(game.event_happened), game.next_official_id, game.dynasty_hp)
    assert game._enke_pending is False


@pytest.mark.parametrize("transport", ["memory", "file"])
@pytest.mark.parametrize("saved_pending", [None, False, True],
                         ids=["legacy-missing", "explicit-false", "explicit-true"])
def test_same_json_ignores_prior_session_and_repeated_load(
    tmp_path, monkeypatch, transport, saved_pending,
):
    source = EnkeGame()
    advance_exam(source, 1)
    source.year = source.jinian = 3
    if saved_pending is None:
        del source._enke_pending
    else:
        source._enke_pending = saved_pending
    path = tmp_path / "same-save.json"
    source.save_game_to_path(path)  # Production atomic writer, then real JSON.
    raw = path.read_text(encoding="utf-8")
    payload = json.loads(raw)
    assert ("_enke_pending" in payload["attrs"]) is (saved_pending is not None)
    expected = saved_pending is True
    observations = []
    for prior in (True, False, None):
        host = EnkeGame()
        advance_exam(host, 1)
        if prior is True:
            book_real_enke(host, monkeypatch)
        elif prior is None:
            del host._enke_pending
        for load_number in (1, 2):
            # Every branch/reload reads EXACTLY the same bytes. Second load is
            # deliberately into a host with a fresh genuine booking again.
            if load_number == 2:
                book_real_enke(host, monkeypatch, year=8)
            if transport == "file":
                host.load_game_from_path(path)
            else:
                host.apply_save_payload(json.loads(raw))
            actual = getattr(host, "_enke_pending", None)
            # Don't stop at the flag: run the real scheduler and production
            # admission before asserting the desired outcome (pre-fix evidence).
            advance_exam(host, 4)
            observations.append({"prior": prior, "load": load_number,
                                 "loaded_pending": actual,
                                 "note": host.exam_sessions[-1]["note"],
                                 "next": host.next_exam_year})
            print(json.dumps({"transport": transport, "saved": saved_pending,
                              **observations[-1]}, ensure_ascii=False))
            assert actual is expected
            assert len(host.exam_sessions) == 2
            assert_admission(host, 4, expected)
            advance_exam(host, 7)
            assert len(host.exam_sessions) == 3
            assert_admission(host, 7, False)
    assert path.read_text(encoding="utf-8") == raw


def test_default_is_registered_for_init_and_real_restart():
    factories = [factory for name, factory in STATE_FIELD_DEFAULTS
                 if name == "_enke_pending"]
    assert len(factories) == 1 and factories[0]() is False
    game = EnkeGame.__new__(EnkeGame)
    game.init_game_state()
    assert game._enke_pending is False
    game._enke_pending = True
    game.gamemin_dynasty_new()
    assert game._enke_pending is False and game.next_exam_year == 1
    game.init_exam()
    advance_exam(game, 1)
    assert_admission(game, 1, False)


def test_real_new_emperor_booking_is_consumed_once(monkeypatch):
    game = EnkeGame()
    advance_exam(game, 1)
    assert_admission(game, 1, False)
    book_real_enke(game, monkeypatch)
    advance_exam(game, 3)
    assert_admission(game, 3, True)
    advance_exam(game, 6)
    assert_admission(game, 6, False)
    assert [s["year"] for s in game.exam_sessions] == [1, 3, 6]
    assert [s["note"] for s in game.exam_sessions] == ["", "恩科", ""]


def test_next_year_regular_exam_does_not_become_enke(monkeypatch):
    game = EnkeGame()
    advance_exam(game, 1)
    game.year = game.jinian = 3
    game.emperor_id += 1
    with monkeypatch.context() as patch:
        patch.setattr(random, "random", lambda: 0.0)
        game._exam_special_events()
    assert game._enke_pending is False and game.next_exam_year == 4
    advance_exam(game, 4)
    assert_admission(game, 4, False)


@pytest.mark.parametrize("saved_pending", [None, False, True],
                         ids=["legacy-missing", "explicit-false", "explicit-true"])
def test_real_qt_start_restart_and_complete_regular_years(tmp_path, saved_pending):
    from PySide6.QtCore import QCoreApplication, QEvent, QTimer
    from PySide6.QtWidgets import QApplication
    from dynasty.app import DynastyApp

    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    game = DynastyApp()
    game.timer.stop()
    try:
        # Full production start / state restart / new start, no domain no-ops,
        # probability overrides, modal loops, timer ticks or screenshot writes.
        for start in (1, 2):
            if start == 2:
                game._enke_pending = True
                game.gamemin_dynasty_new()
                assert game._enke_pending is False
            game.dynasty, game.emperor, game.yearNumber = "明", "朱测试帝", "测试"
            game.gamestart()
            assert game._enke_pending is False and game.next_exam_year == 1
            for _ in range(7):
                game.gamemin()
            assert game.year == 7 and game.ongame
            assert [s["year"] for s in game.exam_sessions] == [1, 4, 7]
            assert [s["note"] for s in game.exam_sessions] == ["", "", ""]
            assert game.next_exam_year == 10 and game._enke_pending is False
        # File load followed by an entire unpatched annual transaction. Unlike
        # advance_exam above, every annual domain and UI update really executes.
        if saved_pending is None:
            del game._enke_pending
        else:
            game._enke_pending = saved_pending
        path = tmp_path / "qt-save.json"
        game.save_game_to_path(path)
        game._enke_pending = True
        game.load_game_from_path(path)
        assert game._enke_pending is (saved_pending is True)
        for _ in range(3):
            game.gamemin()
        assert game.year == 10 and game.ongame
        assert [s["year"] for s in game.exam_sessions] == [1, 4, 7, 10]
        assert_admission(game, 10, saved_pending is True)
    finally:
        for timer in game.findChildren(QTimer):
            timer.stop()
            assert not timer.isActive()
        game.close()
        game.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
