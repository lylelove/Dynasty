"""A13-F3: real court exits/recall, current-source title and Qt consumers.

Only event sinks are substituted in TitleCourt. RNG/models/ledgers/awards and
identity resolution stay real. Qt uses actual DynastyApp and modal dialogs,
closed by a timer after reading their real label/table widgets; no saves/PNG.
"""
from copy import deepcopy
import random

import pytest

from dynasty.mixins.career import CareerMixin
from dynasty.mixins.court import CourtMixin, POST_SHOUFU, SIX_MINISTRIES, empty_post_history
from dynasty.mixins.local_gov import LocalGovMixin
from dynasty.models import Minister, LocalOfficial, Scholar


class TitleCourt(CareerMixin, CourtMixin, LocalGovMixin):
    def __init__(self):
        self.year = 100
        self.dynasty = "测"
        self.ministers = []
        self.court_posts = {}
        self.post_history = empty_post_history()
        self.shoufu_history = self.post_history[POST_SHOUFU]
        self.used_minister_shihao = set()
        self.next_official_id = 1001
        self.local_officials = []
        self.local_posts = {}
        self.local_post_history = {}
        self.events = []

    def _append_court_event(self, text):
        self.events.append(text)


@pytest.fixture(autouse=True)
def restore_rng():
    before = random.getstate()
    random.seed(20261201)
    try:
        yield
    finally:
        random.setstate(before)


def seated(game=None, *, since=99, ability=6):
    game = TitleCourt() if game is None else game
    game.year = 100
    m = Minister(11, "朝臣甲", 45, 65, SIX_MINISTRIES[0])
    m.person_ids = {7, 11}
    m.ability = ability
    m.integrity = 6
    m.age, m.death_age = 55, 90
    m.post_since_year = since
    game.ministers.append(m)
    game.court_posts[m.post] = m.id
    game._open_post_term(m, m.post, start_year=since)
    return game, m


@pytest.mark.parametrize("reason", ["卒", "致仕", "罢", "劾罢", "病免", "赐死", "伏诛"])
def test_real_closed_one_year_terms_never_gain_service_at_observation_year(reason):
    game, m = seated()
    game._remove_from_post(m, m.post, reason)
    before = game.full_official_title(m)
    state = deepcopy((vars(m), game.post_history, game.court_posts))
    rng = random.getstate()
    assert before == "大测诰授资善大夫正治上卿吏部尚书"
    assert game.post_history[m.post][-1]["end_year"] == 100
    for year in (103, 120):
        game.year = year
        assert game.full_official_title(game.resolve_official_anywhere(7)) == before
    assert (vars(m), game.post_history, game.court_posts) == state
    assert random.getstate() == rng


def test_real_open_term_crosses_three_year_threshold():
    game, m = seated()
    game.year = 101
    assert "资善大夫" in game.full_official_title(m)
    game.year = 102
    assert "资政大夫" in game.full_official_title(m)
    assert game.post_history[m.post][-1]["end_year"] is None


def test_closed_three_year_service_keeps_earned_seniority():
    game, m = seated(since=97)
    game._remove_from_post(m, m.post, "致仕")
    before = game.full_official_title(m)
    assert "资政大夫" in before
    game.year = 120
    assert game.full_official_title(m) == before


def test_real_illness_recall_same_post_uses_new_open_term():
    game, m = seated()
    game._remove_from_post(m, m.post, "病免")
    game.year = 104
    assert not game._court_recall_mourner(m.post)
    assert "资善大夫" in game.full_official_title(m)
    game.year = 105
    assert game._court_recall_mourner(m.post)
    assert m.post_since_year == 105
    for year, rank in ((105, "资善大夫"), (107, "资善大夫"), (108, "资政大夫")):
        game.year = year
        assert rank in game.full_official_title(m)
    assert [(r["start_year"], r["end_year"]) for r in game.post_history[m.post]] == [
        (99, 100), (105, None)]


def test_real_retirement_then_later_death_does_not_extend_service():
    game, m = seated()
    game._remove_from_post(m, m.post, "致仕")
    title = game.full_official_title(m)
    m.death_age = 59
    game.year = 104
    game._court_offstage_deaths()
    assert not m.is_alive and m.death_year == 104
    assert game.post_history[m.post][-1]["end_year"] == 100
    assert not m.zengguan  # Ability six is below the real award threshold.
    game.year = 110
    assert game.full_official_title(game.resolve_official_anywhere(7)) == title


def test_explicit_honors_and_real_posthumous_award_remain_visible():
    game, m = seated(ability=8)
    m.jiaxian = "少保兼太子太保"
    m.tejin = True
    game._remove_from_post(m, m.post, "卒")
    assert m.zengguan  # Actual production award, not a synthetic title.
    game.year = 103
    title = game.full_official_title(m)
    assert "特进光禄大夫" in title
    assert m.jiaxian in title and title.endswith(f"赠{m.zengguan}")
    assert game.full_official_title(m, "大唐").startswith("大唐特进")


@pytest.mark.parametrize("missing", ["post_since_year", "person_ids", "post_history"])
def test_legacy_missing_field_uses_only_available_evidence(missing):
    game, m = seated()
    game._remove_from_post(m, m.post, "致仕")
    delattr(game if missing == "post_history" else m, missing)
    game.year = 103
    assert "资善大夫" in game.full_official_title(m)


def test_legacy_missing_start_recovers_actual_three_year_closed_term():
    game, m = seated(since=97)
    game._remove_from_post(m, m.post, "致仕")
    del m.post_since_year
    game.year = 103
    assert "资政大夫" in game.full_official_title(m)


@pytest.mark.parametrize("mode", ["none_start", "no_end", "none_end", "no_history", "stale_previous_term"])
def test_incomplete_retired_legacy_record_does_not_accrue_after_retirement(mode):
    game, m = seated()
    game._remove_from_post(m, m.post, "致仕")
    if mode == "none_start":
        m.post_since_year = None
    elif mode == "no_end":
        del game.post_history[m.post][-1]["end_year"]
    elif mode == "none_end":
        game.post_history[m.post][-1]["end_year"] = None
    elif mode == "no_history":
        game.post_history = None
    else:
        game.post_history[m.post][-1]["start_year"] = 80
    m.is_alive, m.death_year = False, 108  # Later death is NOT the office end.
    game.year = 120
    before = deepcopy((vars(m), game.post_history))
    assert "资善大夫" in game.full_official_title(m)
    assert (vars(m), game.post_history) == before


def test_old_identity_alias_matches_ledger_not_another_person_or_office():
    game, m = seated(since=97)
    game._remove_from_post(m, m.post, "致仕")
    game.post_history[m.post][-1]["mid"] = 7
    game.post_history[m.post].append({"mid": 900, "start_year": 97, "end_year": 98})
    game.post_history[SIX_MINISTRIES[1]].append({"mid": 11, "start_year": 97, "end_year": 98})
    game.year = 103
    assert "资政大夫" in game.full_official_title(game.resolve_official_anywhere(7))


def test_legacy_open_without_ledger_keeps_real_elapsed_service():
    game, m = seated()
    del game.post_history
    game.year = 102
    assert "资政大夫" in game.full_official_title(m)


@pytest.mark.parametrize("reason", ["罢", "病免"])
def test_missing_retired_and_ledger_still_respects_known_offstage_status(reason):
    game, m = seated()
    game._remove_from_post(m, m.post, reason)
    del m.retired
    del game.post_history
    game.year = 103
    assert "资善大夫" in game.full_official_title(m)


def test_real_local_transfer_old_id_still_resolves_closed_title_after_later_death():
    game = TitleCourt()
    game.year = 99
    source = LocalOfficial(1000, "转任甲", 45, 65, "知府", "浙江", "杭州府")
    source.ability = source.integrity = 6
    source.death_age = 59
    game.local_officials.append(source)
    key = ("浙江", "知府", "杭州府")
    game.local_posts[key] = source.id
    game._open_local_term(source, *key, start_year=95)
    assert game._promote_local_to_court(SIX_MINISTRIES[0])
    m = game.resolve_official_anywhere(source.id)
    assert m.id == 1001 and m is not source
    game.year = 100
    game._remove_from_post(m, m.post, "致仕")
    title = game.full_official_title(m)
    game.year = 104
    game._court_offstage_deaths()
    assert not m.is_alive and m.death_year == 104
    game.year = 110
    assert game.full_official_title(game.resolve_official_anywhere(1000)) == title
    assert "资善大夫" in title
    assert [(r["start_year"], r["end_year"])
            for r in game.get_minister_career(1000)] == [(95, 99), (99, 100)]


def test_legacy_death_in_office_without_ledger_caps_at_known_death():
    game, m = seated()
    del game.post_history
    m.is_alive, m.death_year = False, 100
    # Explicitly not retired: the death year is the only known office endpoint.
    game.year = 103
    assert "资善大夫" in game.full_official_title(m)


def test_other_regular_title_consumers_keep_their_existing_tenure():
    game = TitleCourt()
    local = LocalOfficial(22, "地方甲", 45, 65, "知府", "浙江", "杭州府")
    local.post_since_year = 99
    scholar = Scholar(33, "进士甲", 75, 99, 2, 5, "浙江")
    scholar.junior_post, scholar.junior_since_year = "主事", 99
    for person in (local, scholar):
        game.year = 100
        before = game.full_official_title(person)
        game.year = 102
        assert game.full_official_title(person) != before
    assert game.full_official_title(None) == ""


@pytest.mark.parametrize("reason", ["卒", "致仕", "罢"])
def test_real_offscreen_qt_detail_consumer_is_stable(reason):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QDialog, QFormLayout, QLabel, QTableWidget
    from dynasty.app import DynastyApp

    qt = QApplication.instance() or QApplication([])
    window = DynastyApp()  # Real original UI initialization, no state/save files.
    game, m = seated(window)
    game.dynasty = "测"
    game._remove_from_post(m, m.post, reason)
    assert game.post_history[m.post][-1]["end_year"] == 100
    labels = []
    failures = []

    def inspect_and_close():
        try:
            dialog = qt.activeModalWidget()
            assert isinstance(dialog, QDialog)
            title = None
            for form in dialog.findChildren(QFormLayout):
                for row in range(form.rowCount()):
                    item = form.itemAt(row, QFormLayout.LabelRole)
                    if item and isinstance(item.widget(), QLabel) and item.widget().text() == "全衔:":
                        title = form.itemAt(row, QFormLayout.FieldRole).widget().text()
            assert title is not None
            table = dialog.findChild(QTableWidget)
            assert table and table.rowCount() == 1
            assert table.item(0, 3).text() == "任 1 年"
            labels.append(title)
        except BaseException as exc:
            failures.append(exc)
        finally:
            for dialog in qt.topLevelWidgets():
                if isinstance(dialog, QDialog):
                    dialog.accept()

    try:
        for year in (100, 103):
            game.year = year
            QTimer.singleShot(0, inspect_and_close)
            game.show_minister_detail_dialog(7)  # Actual identity resolver + original modal consumer.
        if failures:
            raise failures[0]
        assert labels == ["大测诰授资善大夫正治上卿吏部尚书"] * 2
        print(f"real Qt {reason}: {labels!r}")
    finally:
        window.close()
        window.deleteLater()
        qt.processEvents()


@pytest.mark.parametrize("kind", ["local", "scholar"])
def test_other_original_qt_consumers_still_render_live_titles(kind):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QDialog, QLabel
    from dynasty.app import DynastyApp

    qt = QApplication.instance() or QApplication([])
    window = DynastyApp()
    window.year, window.dynasty = 102, "测"
    if kind == "local":
        person = LocalOfficial(22, "地方甲", 45, 65, "知府", "浙江", "杭州府")
        person.post_since_year = 99
        window.local_officials.append(person)
        show = window.show_local_official_detail_dialog
    else:
        person = Scholar(33, "进士甲", 75, 99, 2, 5, "浙江")
        person.junior_post, person.junior_since_year = "主事", 99
        window.scholars.append(person)
        show = window.show_scholar_detail_dialog
    expected = window.full_official_title(person)
    observed = []

    def inspect_and_close():
        dialog = qt.activeModalWidget()
        if isinstance(dialog, QDialog):
            observed.extend(label.text() for label in dialog.findChildren(QLabel)
                            if label.text() == expected)
            dialog.accept()

    try:
        QTimer.singleShot(0, inspect_and_close)
        show(person.id)
        assert observed == [expected]
        print(f"real Qt {kind}: {expected}")
    finally:
        window.close()
        window.deleteLater()
        qt.processEvents()
