"""Person chronicles use their tab and keep long entries readable after resizing."""
import os
import random

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QTableWidget, QTabWidget

from dynasty.app import DynastyApp
from dynasty.dialogs import create_detail_dialog
from dynasty.mixins.eunuch import BINGBI_POSTS
from dynasty.mixins.local_gov import POST_XUNFU
from dynasty.mixins.military import POST_ZONGBING
from dynasty.models import (
    EunuchOfficial, LocalOfficial, MilitaryOfficial, Minister, Person,
)


@pytest.fixture
def chronicle_window():
    app = QApplication.instance() or QApplication([])
    rng = random.getstate()
    window = DynastyApp()
    window.timer.stop()
    dialogs = []

    def open_page(rows):
        dialog, pages = create_detail_dialog(
            window, "人物 · 王安石", 560, 680, ("生平纪略",),
        )
        dialogs.append(dialog)
        window._add_chronicle_section(pages["生平纪略"], rows)
        dialog.show()
        settle()
        return dialog, pages["生平纪略"]

    def settle():
        # Column stretching, scrollbar changes and deferred row sizing each
        # receive an event-loop turn, without entering a modal loop.
        for _ in range(5):
            app.processEvents()

    try:
        yield window, open_page, settle
    finally:
        for dialog in dialogs:
            dialog.close()
        window.close()
        window.deleteLater()
        app.processEvents()
        random.setstate(rng)


def entries(count=1):
    return [
        {
            "time": f"永安{year}年·甲子", "year": year,
            "event": "王安石奉诏巡抚山东，赈济灾民，疏浚河渠，整饬吏治。" * 5,
            "people": [{"id": 42, "name": "王安石"}],
        }
        for year in range(1, count + 1)
    ]


def test_chronicle_uses_tab_height_and_retains_all_entries(chronicle_window):
    _window, open_page, _settle = chronicle_window
    _dialog, layout = open_page(entries(135))
    page = layout.parentWidget()
    table = page.findChild(QTableWidget)
    heading = page.findChild(QLabel, "section_label")

    assert table.rowCount() == 135
    assert table.item(0, 0).text() == "永安1年·甲子"
    assert table.item(134, 0).text() == "永安135年·甲子"
    assert heading.height() < 60
    assert table.y() < 80
    assert table.height() > page.height() * 0.75
    assert "135" in page.findChild(QLabel, "hint_label").text()


def test_long_entries_wrap_and_reflow_without_losing_links(chronicle_window):
    window, open_page, settle = chronicle_window
    dialog, layout = open_page(entries())
    table = layout.parentWidget().findChild(QTableWidget)
    label = table.cellWidget(0, 1)

    def assert_text_fits():
        assert label.wordWrap()
        assert label.height() >= label.heightForWidth(label.width())
        assert 'href="person:42"' in label.text()
        assert label.textInteractionFlags() & Qt.TextSelectableByMouse

    assert_text_fits()
    narrow_height = table.rowHeight(0)
    dialog.resize(900, 680)
    settle()
    assert_text_fits()
    assert table.rowHeight(0) < narrow_height
    dialog.resize(560, 680)
    settle()
    assert_text_fits()
    assert table.rowHeight(0) == narrow_height

    opened = []
    window.open_official_detail = opened.append
    label.linkActivated.emit("person:42")
    assert opened == [42]


def test_empty_chronicle_keeps_heading_and_message_at_top(chronicle_window):
    _window, open_page, _settle = chronicle_window
    _dialog, layout = open_page([])
    page = layout.parentWidget()
    heading = page.findChild(QLabel, "section_label")
    message = next(
        label for label in page.findChildren(QLabel)
        if label.text() == "暂无相关纪事"
    )

    assert heading is not None
    assert heading.height() < 60
    assert message.y() < 100
    assert message.height() < 60
    assert page.findChild(QTableWidget) is None


def test_collector_returns_complete_life_unless_limit_is_requested(chronicle_window):
    window, _open_page, _settle = chronicle_window
    window.year = 140
    window.ministers = [Minister(42, "王安石", 0, 20, "尚书")]
    window.local_officials = []
    window.military_officials = []
    window.eunuchs = []
    window.event_happened = [{"event": "国史起笔"}] + entries(135)
    window.party_events = []

    assert len(window.collect_person_chronicle("王安石", {42})) == 135
    recent = window.collect_person_chronicle("王安石", {42}, limit=20)
    assert [row["year"] for row in recent] == list(range(116, 136))


@pytest.mark.parametrize("kind", [
    "minister", "local", "military", "eunuch", "royal", "emperor",
])
def test_real_detail_tabs_share_readable_chronicle(
        chronicle_window, monkeypatch, kind):
    window, _open_page, settle = chronicle_window
    window.year = 140
    minister = Minister(42, "王安石", 0, 20, "尚书")
    local = LocalOfficial(42, "王安石", 0, 20, POST_XUNFU, "山东")
    military = MilitaryOfficial(42, "王安石", 0, 20, POST_ZONGBING, "蓟辽")
    eunuch = EunuchOfficial(42, "王安石", 0, 20, BINGBI_POSTS[0])
    royal = Person(42, "王安石", "M", 0, None, None, 1)
    window.ministers = [minister] if kind == "minister" else []
    window.local_officials = [local] if kind == "local" else []
    window.military_officials = [military] if kind == "military" else []
    window.eunuchs = [eunuch] if kind == "eunuch" else []
    window.people = [royal] if kind in ("royal", "emperor") else []
    window.rebuild_people_index()
    window.event_happened = [{"event": "国史起笔"}] + entries(45)
    window.party_events = []

    opened = []
    monkeypatch.setattr(QDialog, "exec", lambda dialog: opened.append(dialog) or 0)
    show = {
        "minister": window.show_minister_detail_dialog,
        "local": window.show_local_official_detail_dialog,
        "military": window.show_military_detail_dialog,
        "eunuch": window.show_eunuch_detail_dialog,
        "royal": window.show_person_detail_dialog,
        "emperor": lambda _pid: window.show_emperor_shilu_dialog({
            "pid": royal.id, "name": royal.name, "age": 70, "jinian": 20,
        }),
    }[kind]
    try:
        show(42)
        assert len(opened) == 1
        dialog = opened[0]
        tabs = dialog.findChild(QTabWidget, "person_detail_tabs")
        tabs.setCurrentIndex(next(
            i for i in range(tabs.count())
            if tabs.tabText(i) in ("生平纪略", "在位纪略")
        ))
        dialog.show()
        settle()
        table = tabs.currentWidget().findChild(QTableWidget)
        assert table.rowCount() == 45
        assert table.y() < 80
        assert table.height() > tabs.currentWidget().height() * 0.75
        table.scrollToBottom()
        settle()
        for row in range(table.rowCount()):
            label = table.cellWidget(row, 1)
            assert label.height() >= label.heightForWidth(label.width())
        assert table.item(44, 0).text() == "永安45年·甲子"
    finally:
        for dialog in opened:
            dialog.close()
