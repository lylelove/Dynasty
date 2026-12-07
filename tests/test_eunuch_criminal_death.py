"""Criminal eunuch exits retain their cause and show it in the real Qt detail.

Only weighted-choice RNG and unrelated chronicle rendering are controlled.
The changeover consumer, identity lookup, term ledger, Qt detail builder, and Qt
widgets remain production implementations.
"""
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication, QLabel, QDialog, QTableWidget, QWidget

from dynasty.mixins import eunuch as eunuch_module
from dynasty.mixins.eunuch import EunuchMixin, POST_ZHANGYIN, empty_eunuch_post_history
from dynasty.models import EunuchOfficial


class EunuchState(EunuchMixin):
    def __init__(self):
        self.year = 100
        self.emperor_id = 2
        self.eunuch_last_emperor_id = 1
        self.emperor_ab = 5
        self.emperor = self.emperor_zunhao = "新君"
        self.eunuchs = []
        self.eunuch_posts = {post: None for post in eunuch_module.EUNUCH_POSTS}
        self.eunuch_post_history = empty_eunuch_post_history()
        self.event_happened = []

    def era_time_now(self):
        return "测试一百年"

    def _append_eunuch_event(self, text):
        self.event_happened.append({"event": text})


class EunuchDetail(EunuchState, QWidget):
    """Real Qt parent and real app detail method with harmless unrelated helpers."""
    def __init__(self):
        QWidget.__init__(self)
        EunuchState.__init__(self)
        from dynasty.app import DynastyApp
        self.show_eunuch_detail_dialog = DynastyApp.show_eunuch_detail_dialog.__get__(self)
        self._add_zi_hao_rows = DynastyApp._add_zi_hao_rows.__get__(self)

    def format_appoint_label(self, start_year, birth_year):
        return f"{start_year}·{start_year - birth_year}岁"

    def _ability_cell(self, ability):
        from PySide6.QtWidgets import QTableWidgetItem
        return QTableWidgetItem(str(ability))

    def _add_chronicle_section(self, layout, entries):
        pass

    def collect_person_chronicle(self, name, person_ids):
        return []


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


def set_draw(monkeypatch, value):
    monkeypatch.setattr(eunuch_module, "random", SimpleNamespace(random=lambda: value))


@pytest.mark.parametrize(("draw", "reason"), [(0.40, "赐死"), (0.60, "伏诛")])
def test_real_changeover_execution_sets_disgrace_and_qt_detail(
        monkeypatch, qt_app, draw, reason):
    game = EunuchDetail()
    person = EunuchOfficial(41, "内臣甲", 40, 60, POST_ZHANGYIN)
    person.quanhuan = True
    person.death_age = 90
    person.post_since_year = 90
    game.eunuchs.append(person)
    game.eunuch_posts[POST_ZHANGYIN] = person.id
    game._open_eunuch_term(person, POST_ZHANGYIN, start_year=90)
    set_draw(monkeypatch, draw)

    # Actual new-emperor disposition selects the specified execution outcome.
    game._eunuch_new_emperor_check()
    assert person.is_alive is False
    assert person.retired is True
    assert person.death_year == 100
    assert person.disgraced is True
    assert game.eunuch_posts[POST_ZHANGYIN] is None
    assert game.get_eunuch_by_id(41) is person
    assert game.eunuch_post_history[POST_ZHANGYIN] == [{
        "mid": 41, "name": "内臣甲", "ability": person.ability,
        "start_year": 90, "end_year": 100, "exit": reason,
    }]

    captured = {}

    def inspect_dialog(dialog):
        captured["labels"] = [label.text() for label in dialog.findChildren(QLabel)]
        captured["tables"] = dialog.findChildren(QTableWidget)
        return 0

    monkeypatch.setattr(QDialog, "exec", inspect_dialog)
    game.show_eunuch_detail_dialog(41)
    assert "已故" in captured["labels"]
    assert "曾以罪去职" in captured["labels"]
    assert len(captured["tables"]) == 1
    assert captured["tables"][0].item(0, 4).text() == eunuch_module.EUNUCH_EXIT_LABELS[reason]


@pytest.mark.parametrize(("reason", "dead", "disgraced"), [
    ("罢", False, True), ("卒", True, False), ("病免", False, False),
])
def test_existing_nonexecution_reason_semantics_and_term_close(reason, dead, disgraced):
    game = EunuchState()
    person = EunuchOfficial(52, "内臣乙", 40, 60, POST_ZHANGYIN)
    game.eunuchs.append(person)
    game.eunuch_posts[POST_ZHANGYIN] = person.id
    game._open_eunuch_term(person, POST_ZHANGYIN, start_year=90)
    game._remove_eunuch(person, POST_ZHANGYIN, reason)
    assert person.is_alive is not dead
    assert person.disgraced is disgraced
    assert game.eunuch_post_history[POST_ZHANGYIN][0]["end_year"] == 100
    assert game.eunuch_post_history[POST_ZHANGYIN][0]["exit"] == reason
    assert game.get_eunuch_by_id(52) is person


@pytest.mark.parametrize(("reason", "status", "disgrace_row"), [
    ("罢", "退闲", True), ("卒", "已故", False), ("病免", "退闲", False),
])
def test_real_qt_detail_keeps_dismissal_and_ordinary_death_contrasts(
        monkeypatch, qt_app, reason, status, disgrace_row):
    game = EunuchDetail()
    person = EunuchOfficial(63, "内臣丙", 40, 60, POST_ZHANGYIN)
    game.eunuchs.append(person)
    game.eunuch_posts[POST_ZHANGYIN] = person.id
    game._open_eunuch_term(person, POST_ZHANGYIN, start_year=90)
    game._remove_eunuch(person, POST_ZHANGYIN, reason)
    captured = {}

    def inspect_dialog(dialog):
        captured["labels"] = [label.text() for label in dialog.findChildren(QLabel)]
        return 0

    monkeypatch.setattr(QDialog, "exec", inspect_dialog)
    game.show_eunuch_detail_dialog(63)
    assert status in captured["labels"]
    assert ("曾以罪去职" in captured["labels"]) is disgrace_row
