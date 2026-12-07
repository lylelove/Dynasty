"""党争副本与人物纪略的身份账回归（仅末项启动离屏 Qt、不读写存档）。"""
import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QDialog, QTableWidget

from dynasty.app import DynastyApp
from dynasty.mixins.party import PartyMixin
from dynasty.models import Minister, Person


class ChronicleGame:
    collect_person_chronicle = DynastyApp.collect_person_chronicle
    _chronicle_year_lookup = DynastyApp._chronicle_year_lookup
    _official_name_index = DynastyApp._official_name_index
    _linkify_names_html = DynastyApp._linkify_names_html
    _names_to_links_html = DynastyApp._names_to_links_html
    _person_anchor = staticmethod(DynastyApp._person_anchor)
    _pick_holder_id = DynastyApp._pick_holder_id


def official(oid, name, birth=0, death=-1, alive=True, person_ids=None):
    return SimpleNamespace(
        id=oid, name=name, birth_year=birth, death_year=death,
        is_alive=alive, person_ids=set(person_ids or {oid}),
    )


def game_with(*officials):
    game = ChronicleGame()
    game.year = 120
    game.dynasty_hp_history = []
    game.event_happened = [{"event": "国史起笔"}]
    game.party_events = []
    game.ministers = list(officials)
    game.local_officials = []
    game.military_officials = []
    game.eunuchs = []
    game._official_name_index_cache = None
    return game


def test_party_notable_copy_keeps_people_and_year():
    class PartyGame(PartyMixin):
        def era_time_now(self):
            return "测试元年·甲子"

    actor = official(12, "王安石")
    party = SimpleNamespace(id=3, name="新党")
    game = PartyGame()
    game.year = 120
    game.emperor = "测试君"
    game.emperor_zunhao = ""
    game.emperor_id = 1
    game.party_events = []
    game.event_happened = [{"event": "国史起笔"}]
    game._append_party_event(party, "王安石交章弹劾。", notable=True, actors=[actor])

    copied = game.event_happened[-1]
    assert copied["year"] == 120
    assert copied["people"] == [{"id": 12, "name": "王安石"}]
    assert copied["people"] is not game.party_events[-1]["people"]
    original = game.party_events[-1]
    assert copied["year"] == original["year"]
    assert copied["people"] == original["people"]
    # 真实双账复制的完整度相等，本身不会触发“后到副本更完整”分支。
    score = lambda ev: (ev.get("year") is not None,
                        sum(bool(p.get("name")) for p in ev["people"]))
    assert score(copied) == score(original) == (True, 1)


@pytest.mark.parametrize("richer_first", [False, True])
def test_same_identity_and_year_keeps_richer_copy_in_either_order(richer_first):
    # 合成旧载荷：12/13 属于同一转任身份账，名字均为落账时的标签。
    # 若 13 是另一明确参与者，则应保留不同事件（另有独立测试）。
    actor = official(13, "李纲", person_ids={12, 13})
    game = game_with(actor)
    plain = [{"id": 12, "name": "李纲"}]
    richer = plain + [{"id": 13, "name": "王政"}]
    payloads = [richer, plain] if richer_first else [plain, richer]
    game.party_events = [
        {"time": "同纪时", "year": 120, "event": "李纲与王政入奏。", "people": people}
        for people in payloads
    ]
    rows = game.collect_person_chronicle("李纲", {12, 13})
    assert len(rows) == 1
    assert rows[0]["people"] == richer
    assert rows[0]["year"] == 120

    single = game_with(actor)
    single.party_events = [{
        "time": "同纪时", "year": 120, "event": "李纲与王政入奏。", "people": plain,
    }]
    assert len(single.collect_person_chronicle("李纲", {12, 13})) == 1


def test_precise_copy_wins_over_anonymous_prefix_and_renders_exact_id():
    target = official(11, "王安")
    other = official(12, "王安石")
    game = game_with(target, other)
    text = "王安石交章弹劾，朝野震动。"
    game.event_happened.extend([
        # 旧天下副本可能只有可显示纪时；精确党争原账仍压过它。
        {"time": "甲子", "event": text},
        {"time": "甲子", "year": 120, "event": text,
         "people": [{"id": 12, "name": "王安石"}]},
    ])
    game.party_events.append({
        "time": "甲子", "year": 120, "event": text,
        "people": [{"id": 12, "name": "王安石"}],
    })

    assert game.collect_person_chronicle("王安", {11}) == []
    rows = game.collect_person_chronicle("王安石", {12})
    assert len(rows) == 1 and rows[0]["year"] == 120
    assert rows[0]["people"] == [{"id": 12, "name": "王安石"}]
    html = game._linkify_names_html(rows[0]["event"], rows[0]["people"], rows[0]["year"])
    assert 'href="person:12"' in html and 'href="person:11"' not in html


def test_same_display_time_and_text_keep_distinct_absolute_years():
    class RealPartyLedger(PartyMixin):
        def era_time_now(self):
            return "同一纪时·甲子"

    actor = official(18, "跨年官")
    ledger = RealPartyLedger()
    ledger.year = 120
    ledger.emperor = "测试君"
    ledger.emperor_zunhao = ""
    ledger.emperor_id = 1
    ledger.party_events = []
    ledger.event_happened = [{"event": "国史起笔"}]
    party = SimpleNamespace(id=4, name="测试党")
    for year in (120, 121):
        ledger.year = year
        ledger._append_party_event(
            party, "跨年官反复入奏。", notable=True, actors=[actor]
        )

    game = game_with(actor)
    game.event_happened = ledger.event_happened
    game.party_events = ledger.party_events
    rows = game.collect_person_chronicle("跨年官", {18})
    assert [row["year"] for row in rows] == [120, 121]
    assert all(row["people"] == [{"id": 18, "name": "跨年官"}] for row in rows)


def test_different_explicit_participants_same_text_are_not_merged():
    first = official(21, "李纲")
    second = official(22, "李纲")
    game = game_with(first, second)
    for oid in (21, 22):
        game.party_events.append({
            "time": "甲子", "year": 120, "event": "李纲相争。",
            "people": [{"id": oid, "name": "李纲"}],
        })

    assert len(game.collect_person_chronicle("李纲", {21})) == 1
    assert len(game.collect_person_chronicle("李纲", {22})) == 1
    assert game.collect_person_chronicle("李纲", {21})[0]["people"][0]["id"] == 21
    assert game.collect_person_chronicle("李纲", {22})[0]["people"][0]["id"] == 22


def test_transfer_ids_are_one_identity_but_people_payload_stays_clickable():
    current = official(42, "转任官", person_ids={41, 42})
    game = game_with(current)
    for oid in (41, 42):
        game.party_events.append({
            "time": "甲子", "year": 120, "event": "转任官入朝。",
            "people": [{"id": oid, "name": "转任官"}],
        })

    rows = game.collect_person_chronicle("转任官", {41, 42})
    assert len(rows) == 1
    assert rows[0]["people"] == [{"id": 41, "name": "转任官"}]
    assert 'href="person:41"' in game._linkify_names_html(
        rows[0]["event"], rows[0]["people"], rows[0]["year"]
    )


def test_old_anonymous_same_name_uses_unique_year_holder():
    old = official(31, "同名官", birth=0, death=80, alive=False)
    current = official(32, "同名官", birth=80, alive=True)
    game = game_with(old, current)
    game.event_happened.append({
        "time": "旧年", "year": 90, "event": "同名官入朝。",
    })

    assert game.collect_person_chronicle("同名官", {31}) == []
    rows = game.collect_person_chronicle("同名官", {32})
    assert len(rows) == 1 and rows[0]["people"] == [{"id": 32, "name": "同名官"}]
    html = game._linkify_names_html(rows[0]["event"], rows[0]["people"], 90)
    assert 'href="person:32"' in html


def test_official_actor_does_not_enter_royal_biography_on_same_numeric_id():
    officer = official(55, "地方官")
    royal = Person(55, "宗室", "M", 80, None, None, 1)
    game = game_with(officer)
    game.people = [royal]
    game.party_events.append({
        "time": "甲子", "year": 120, "event": "地方官入奏。",
        "people": [{"id": 55, "name": "地方官"}],
    })

    assert game.collect_person_chronicle("宗室", {55}) == []
    rows = game.collect_person_chronicle("地方官", {55})
    assert len(rows) == 1
    assert 'href="person:55"' in game._linkify_names_html(
        rows[0]["event"], rows[0]["people"], rows[0]["year"]
    )


def test_real_officer_chronicle_and_liezhuan_consumers_keep_callback_id(monkeypatch):
    qt = QApplication.instance() or QApplication([])
    window = DynastyApp()
    window.timer.stop()
    window.year = 120
    window.d_time = "测试元年·甲子"
    actor = Minister(42, "王安石", 80, 100, "尚书")
    actor.person_ids = {41, 42}
    old_actor = SimpleNamespace(id=41, name="王安石")
    window.ministers = [actor]
    window.local_officials = []
    window.military_officials = []
    window.eunuchs = []
    window.event_happened = [{"event": "国史起笔"}]
    window.party_events = []
    party = SimpleNamespace(id=9, name="新党")
    window._append_party_event(
        party, "王安石交章弹劾，朝野震动。", notable=True, actors=[old_actor]
    )

    opened = []
    monkeypatch.setattr(QDialog, "exec", lambda dialog: opened.append(dialog) or 0)
    try:
        window.show_minister_detail_dialog(actor.id)
        assert opened
        chronicle_tables = [
            table for table in opened[0].findChildren(QTableWidget)
            if table.columnCount() == 2 and table.rowCount() == 1
        ]
        assert chronicle_tables
        assert 'href="person:41"' in chronicle_tables[0].cellWidget(0, 1).text()
        _, liezhuan = window._compose_liezhuan(actor)
        assert 'href="person:41"' in liezhuan
        resolved = []
        monkeypatch.setattr(window, "show_minister_detail_dialog", resolved.append)
        window._on_person_link_activated("person:41")
        assert resolved == [42]
    finally:
        for dialog in opened:
            dialog.close()
        window.close()
        window.deleteLater()
        qt.processEvents()
