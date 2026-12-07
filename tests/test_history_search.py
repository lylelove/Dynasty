"""Current-game History Hall aggregation and offscreen UI regression tests."""
import copy
import os
import random
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QUrl
from PySide6.QtWidgets import QApplication

from dynasty.app import DynastyApp
from dynasty.history_search import (
    collect_history_events, search_history_events,
)


def test_search_reaches_events_older_than_the_main_page_fifty_row_window():
    ledger = [{"time": "", "event": ""}]
    ledger.extend({
        "year": year,
        "time": f"年号{year}年",
        "event": f"普通纪事第{year}年",
    } for year in range(1, 76))
    game = SimpleNamespace(event_happened=ledger, party_events=[])

    records = collect_history_events(game)
    result = search_history_events(records, keyword="普通纪事第17年")

    assert len(records) == 75
    assert len(result) == 1
    assert result[0]["year"] == 17


def test_combined_filters_sorting_and_duplicate_source_merge():
    event = "御史王安石上疏，黄河决于北岸。"
    game = SimpleNamespace(
        dynasty_hp_history=[],
        event_happened=[
            {"time": "三年·丙寅", "year": 3, "event": "普通事记"},
            {"time": "二年·乙丑", "year": 2, "event": event,
             "people": [{"id": 12, "name": "王安石"}]},
            {"time": "元年·甲子", "year": 1, "event": "更早一事"},
        ],
        party_events=[{
            "time": "二年·乙丑", "year": 2, "party": "新党",
            "event": event, "people": [{"id": 12, "name": "王安石"}],
        }],
    )

    records = collect_history_events(game)
    assert [entry["year"] for entry in records] == [1, 2, 3]
    assert records[1]["sources"] == ("天下纪事", "朋党纪事")
    result = search_history_events(
        records,
        keyword="黄河决",
        person_role="王安石",
        start_year=2,
        end_year=2,
        source="朋党纪事",
        category="灾",
    )
    assert len(result) == 1
    assert result[0]["party"] == "新党"


def test_same_source_repeated_entries_are_not_collapsed():
    game = SimpleNamespace(
        event_happened=[
            {"year": 8, "time": "八年·辛未", "event": "同文纪事"},
            {"year": 8, "time": "八年·辛未", "event": "同文纪事"},
        ],
        party_events=[],
    )
    assert len(collect_history_events(game)) == 2


def test_same_wording_for_different_explicit_people_is_not_mismerged():
    text = "同文同年纪事。"
    game = SimpleNamespace(
        event_happened=[
            {"year": 8, "time": "八年·辛未", "event": text,
             "people": [{"id": 41, "name": "同名者"}]},
            {"year": 8, "time": "八年·辛未", "event": text,
             "people": [{"id": 42, "name": "同名者"}]},
        ],
        party_events=[
            {"year": 8, "time": "八年·辛未", "event": text,
             "people": [{"id": 42, "name": "同名者"}]},
            {"year": 8, "time": "八年·辛未", "event": text,
             "people": [{"id": 41, "name": "同名者"}]},
        ],
    )
    records = collect_history_events(game)
    assert len(records) == 2
    assert all(record["sources"] == ("天下纪事", "朋党纪事") for record in records)
    assert {record["people"][0]["id"] for record in records} == {41, 42}


def test_legacy_and_heterogeneous_event_fields_are_tolerated():
    game = SimpleNamespace(
        dynasty_hp_history=[{"time": "旧纪年", "year": 9}],
        event_happened=[
            None,
            {"time": "旧纪年", "event": "旧档按纪时回填纪年"},
            {"time": None, "event": "无纪时旧记", "people": "not a list"},
            {"event": 15},
        ],
        party_events=[
            {"event": "朋党旧记", "year": "不明", "people": [None, "坏数据"]},
            "unexpected record",
        ],
    )

    records = collect_history_events(game)
    assert [entry["event"] for entry in records] == [
        "旧档按纪时回填纪年", "无纪时旧记", "朋党旧记",
    ]
    assert records[0]["year"] == 9
    assert records[1]["year"] is None
    assert records[2]["year"] is None
    assert search_history_events(records, keyword="朋党旧记")


def test_year_ranges_do_not_silently_match_undated_records():
    records = collect_history_events(SimpleNamespace(
        event_happened=[
            {"year": 5, "event": "有纪年"},
            {"event": "纪年未详"},
        ],
        party_events=[],
    ))
    assert [event["event"] for event in search_history_events(records)] == [
        "有纪年", "纪年未详",
    ]
    assert [event["event"] for event in search_history_events(
        records, start_year=1, end_year=10,
    )] == ["有纪年"]


@pytest.fixture
def qt_app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def game(qt_app):
    assert qt_app.platformName() == "offscreen"
    window = DynastyApp()
    window.timer.stop()
    yield window
    for timer in window.findChildren(type(window.timer)):
        timer.stop()
    window.close()
    window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def test_history_hall_button_search_empty_state_and_verified_person_click(
    game, monkeypatch,
):
    # No implicit name-to-identity inference: only an ID resolving to the same
    # currently known official name receives a link.
    game.event_happened.extend([
        {"year": 12, "time": "贞观十二年·甲子", "emperor": "太宗",
         "event": "旧时王安石上疏。",
         "people": [{"id": 51, "name": "王安石"}]},
        {"year": 12, "time": "贞观十二年·甲子", "event": "同名者并非该官。",
         "people": [{"id": 52, "name": "同名者"}]},
    ])
    holder = SimpleNamespace(id=51, name="王安石")
    monkeypatch.setattr(game, "resolve_official_anywhere", lambda oid: holder if oid == 51 else None)
    activated = []
    monkeypatch.setattr(game, "_on_person_link_activated", activated.append)
    opened = []

    def inspect_dialog(dialog):
        opened.append(dialog)
        assert dialog.windowTitle() == "史馆 · 本局全局检索"
        dialog.keyword_input.setText("王安石")
        dialog.person_role_input.setText("王安石")
        dialog.source_combo.setCurrentText("天下纪事")
        dialog.search_button.click()
        assert dialog.results_table.rowCount() == 1
        assert 'href="person:51"' in dialog.detail_browser.toHtml()

        # An unrelated id whose display name does not verify is never linked.
        dialog._results.append({
            "event": "同名文字", "people": [{"id": 52, "name": "王安石"}],
            "sources": (), "category": "其他", "year": 12, "time": "",
            "emperor": "", "subject": "", "subject_role": "", "party": "",
        })
        assert dialog._verified_people_links(dialog._results[-1]) == {}
        dialog.detail_browser.anchorClicked.emit(QUrl("person:51"))
        assert activated == ["person:51"]

        dialog.keyword_input.setText("绝无此条")
        dialog.person_role_input.clear()
        dialog.search_button.click()
        assert dialog.results_table.rowCount() == 0
        assert dialog.empty_label.isVisible()
        return 0

    from dynasty.history_search import HistorySearchDialog
    monkeypatch.setattr(HistorySearchDialog, "exec", inspect_dialog)
    before_events = copy.deepcopy(game.event_happened)
    before_party = copy.deepcopy(game.party_events)
    before_year = game.year
    before_rng = random.getstate()

    assert game.history_search_btn.text() == "史馆检索"
    game.history_search_btn.click()

    assert len(opened) == 1
    assert game.event_happened == before_events
    assert game.party_events == before_party
    assert game.year == before_year
    assert random.getstate() == before_rng


def test_saved_event_markup_is_escaped_in_the_detail_pane(game, monkeypatch):
    game.event_happened.append({
        "year": 16,
        "time": "十六年·甲子",
        "event": "恶意载荷 <img src=x onerror=1> & 仍按纯文本显示",
    })

    from dynasty.history_search import HistorySearchDialog

    def inspect_dialog(dialog):
        dialog.keyword_input.setText("恶意载荷")
        dialog.search_button.click()
        rendered = dialog.detail_browser.toHtml()
        assert "&lt;img src=x onerror=1&gt;" in rendered
        assert "<img src=x onerror=1>" not in rendered
        return 0

    monkeypatch.setattr(HistorySearchDialog, "exec", inspect_dialog)
    game.history_search_btn.click()
