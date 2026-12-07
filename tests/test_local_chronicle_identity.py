"""地方退亡/致仕/民变纪事明确绑定当事人并保留绝对纪年。"""
import json

from PySide6.QtWidgets import QApplication, QDialog, QTableWidget

from dynasty.app import DynastyApp
from dynasty.mixins import local_gov
from dynasty.mixins.local_gov import LocalGovMixin, POST_XUNFU
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.models import LocalOfficial


class LocalEventGame(LocalGovMixin):
    def __init__(self, officials=(), year=100):
        self.year = year
        self.emperor = "测试君"
        self.emperor_zunhao = "测试皇帝"
        self.emperor_id = 7
        self.dynasty_hp = 20.0
        self.event_happened = [{"event": "国史起笔"}]
        self.local_officials = list(officials)
        self.local_posts = {}
        self.local_post_history = {}

    def era_time_now(self):
        # Intentionally identical for events at distinct absolute years.
        return "测试元年·甲子"


def local_official(oid, name="张明达", *, birth=10, post=POST_XUNFU):
    official = LocalOfficial(oid, name, birth, birth + 20, post, "山东")
    official.death_age = 90
    official.person_ids = {oid}
    return official


def seated_game(official, year=100):
    game = LocalEventGame([official], year)
    key = ("山东", official.post, 0)
    game.local_posts[key] = official.id
    game.local_post_history[key] = [{
        "mid": official.id, "start_year": year - 5, "end_year": None,
        "exit": "", "name": official.name,
    }]
    return game


def test_local_death_event_records_exact_person_and_absolute_year(monkeypatch):
    actor = local_official(501)
    actor.person_ids = {401, 501}
    actor.shihao = "文襄"
    game = seated_game(actor)
    monkeypatch.setattr(local_gov.random, "random", lambda: 0.5)
    monkeypatch.setattr(local_gov.random, "choice", lambda values: values[0])

    game._local_gov_aging_and_exit()

    event = game.event_happened[-1]
    assert event["event"] == "山东巡抚张明达卒于任，吏民巷哭，谥文襄。"
    assert event["time"] == "测试元年·甲子"
    assert event["year"] == 100
    assert event["people"] == [{"id": 501, "name": "张明达"}]
    assert actor.is_alive is False and actor.death_year == 100
    assert game.local_posts[("山东", POST_XUNFU, 0)] is None
    assert game.local_post_history[("山东", POST_XUNFU, 0)][0]["exit"] == "卒"


def test_local_retirement_event_records_exact_person_and_absolute_year(monkeypatch):
    actor = local_official(502, birth=35)
    game = seated_game(actor)
    monkeypatch.setattr(local_gov.random, "random", lambda: 0.0)
    monkeypatch.setattr(local_gov.random, "choice", lambda values: values[0])

    game._local_gov_aging_and_exit()

    event = game.event_happened[-1]
    assert event["event"] == "山东巡抚张明达上疏乞骸骨，帝优诏许之。"
    assert event["year"] == 100
    assert event["people"] == [{"id": 502, "name": "张明达"}]
    assert actor.is_alive and actor.retired
    assert game.local_posts[("山东", POST_XUNFU, 0)] is None
    assert game.local_post_history[("山东", POST_XUNFU, 0)][0]["exit"] == "致仕"


def test_pending_pool_retirement_event_records_its_official(monkeypatch):
    actor = local_official(503, birth=35)
    actor.awaiting_court = True
    actor.awaiting_since_year = 95
    game = LocalEventGame([actor])
    monkeypatch.setattr(local_gov.random, "random", lambda: 0.5)

    game._pending_court_pool_maintenance()

    event = game.event_happened[-1]
    assert event["event"] == "前山东巡抚候阙岁久，年齿浸衰，诏许致仕。"
    assert event["year"] == 100
    assert event["people"] == [{"id": 503, "name": "张明达"}]
    assert actor.retired and not actor.awaiting_court


def test_rebellion_event_records_exact_responsible_official(monkeypatch):
    actor = local_official(504)
    actor.ability = 4
    actor.integrity = 5
    game = seated_game(actor)
    monkeypatch.setattr(local_gov.random, "random", lambda: 0.0)
    monkeypatch.setattr(local_gov.random, "choice", lambda values: values[0])

    game._local_gov_events()

    event = game.event_happened[-1]
    assert event["event"] == "山东民变，乱民焚州破县，巡抚张明达调度无方。"
    assert event["year"] == 100
    assert event["people"] == [{"id": 504, "name": "张明达"}]
    assert game.dynasty_hp == 18.0 and actor.merit == -1


def test_real_local_chronicle_detail_and_save_keep_identity(monkeypatch, tmp_path):
    qt = QApplication.instance() or QApplication([])
    actor = local_official(501, birth=10)
    actor.person_ids = {401, 501}  # A predecessor ID from a court/local transfer.
    actor.shihao = "文襄"
    game = seated_game(actor)
    monkeypatch.setattr(local_gov.random, "random", lambda: 0.5)
    monkeypatch.setattr(local_gov.random, "choice", lambda values: values[0])
    game._local_gov_aging_and_exit()
    record = game.event_happened[-1]

    # Separate legal historical/current objects share the same full name; a
    # shorter-prefix name is also present. The display time maps elsewhere.
    same_name_later = local_official(502, birth=110)
    prefix_official = local_official(503, "张明", birth=80)
    window = DynastyApp()
    window.timer.stop()
    window.year = 120
    window.dynasty_hp_history = [{"time": record["time"], "year": 120}]
    window.event_happened = game.event_happened
    window.party_events = []
    window.ministers = []
    window.local_officials = [actor, same_name_later, prefix_official]
    window.military_officials = []
    window.eunuchs = []
    window.local_posts = {}
    window.local_post_history = {}
    window.post_history = {}
    window._official_name_index_cache = None

    opened = []
    monkeypatch.setattr(QDialog, "exec", lambda dialog: opened.append(dialog) or 0)
    try:
        assert window.resolve_official_anywhere(401) is actor
        rows = window.collect_person_chronicle(actor.name, actor.person_ids)
        assert len(rows) == 1
        assert rows[0]["year"] == 100
        assert rows[0]["people"] == [{"id": actor.id, "name": actor.name}]
        assert window.collect_person_chronicle(
            same_name_later.name, {same_name_later.id}
        ) == []
        assert window.collect_person_chronicle(
            prefix_official.name, {prefix_official.id}
        ) == []

        # Counterfactual shape from the former local-event writer: same text,
        # but only time/emperor/emperor_id/event. Since this display time also
        # maps to year 120, the existing legacy fallback picks the later legal
        # same-name holder. The explicit producer payload below disambiguates
        # year 100 and ID 501 instead. The shorter-prefix check remains covered
        # by the current consumer's longest-name fallback, not claimed as a
        # present-day failure.
        precise_record = record.copy()
        record.pop("year")
        record.pop("people")
        legacy_rows = window.collect_person_chronicle(
            same_name_later.name, {same_name_later.id}
        )
        assert len(legacy_rows) == 1
        assert legacy_rows[0]["people"] == [
            {"id": same_name_later.id, "name": same_name_later.name}
        ]
        assert window.collect_person_chronicle(
            prefix_official.name, {prefix_official.id}
        ) == []
        record.update(precise_record)

        linked = window._linkify_names_html(
            rows[0]["event"], rows[0]["people"], rows[0]["year"]
        )
        assert 'href="person:501"' in linked
        assert 'href="person:502"' not in linked

        window.show_local_official_detail_dialog(actor.id)
        chronicle_tables = [
            table for table in opened[0].findChildren(QTableWidget)
            if table.columnCount() == 2 and table.rowCount() == 1
        ]
        assert chronicle_tables
        assert 'href="person:501"' in chronicle_tables[0].cellWidget(0, 1).text()

        captured = []
        monkeypatch.setattr(window, "show_local_official_detail_dialog", captured.append)
        window._on_person_link_activated("person:401")
        assert captured == [501]

        class SaveProbe(PersistenceMixin):
            pass

        save_probe = SaveProbe()
        save_probe.event_happened = game.event_happened
        path = tmp_path / "local-identity.json"
        save_probe.save_game_to_path(path)
        saved = json.loads(path.read_text(encoding="utf-8"))
        assert saved["attrs"]["event_happened"] == game.event_happened
    finally:
        for dialog in opened:
            dialog.close()
        window.close()
        window.deleteLater()
        qt.processEvents()


def test_anonymous_local_records_remain_legacy_and_resolve_by_year():
    class ChronicleProbe:
        collect_person_chronicle = DynastyApp.collect_person_chronicle
        _chronicle_year_lookup = DynastyApp._chronicle_year_lookup
        _official_name_index = DynastyApp._official_name_index

    official = local_official(601, "旧档官", birth=0)
    game = LocalEventGame([official], year=100)
    game.era_time_now = lambda: "旧纪时"
    game.dynasty_hp_history = [{"time": "旧纪时", "year": 50}]
    game._official_name_index_cache = None
    probe = ChronicleProbe()
    probe.year = game.year
    probe.dynasty_hp_history = game.dynasty_hp_history
    probe.event_happened = game.event_happened
    probe.party_events = []
    probe.ministers = []
    probe.local_officials = [official]
    probe.military_officials = []
    probe.eunuchs = []
    probe._official_name_index_cache = None

    # Purely anonymous local entries keep the historic fallback, not a made-up
    # person payload or a new absolute year.
    game._append_local_event("旧档官奉诏巡边。")
    assert "people" not in game.event_happened[-1]
    assert "year" not in game.event_happened[-1]
    rows = probe.collect_person_chronicle("旧档官", {601})
    assert len(rows) == 1
    assert rows[0]["year"] == 50
    assert rows[0]["people"] == [{"id": 601, "name": "旧档官"}]
