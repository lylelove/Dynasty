"""A13-F4: pinned seat grades, real models/titles and real offscreen Qt fields.

The independent seat oracle preserves POST_PINJI's accepted project contract,
not an external historical ranking. No original-source fixture is needed.
"""
from copy import deepcopy
import random
from types import SimpleNamespace

import pytest

from dynasty.mixins.career import CareerMixin, PIN_DISPLAY, WEN_SANJIE, WEN_XUN
from dynasty.mixins.court import ALL_POSTS, POST_PINJI, CourtMixin, empty_post_history
from dynasty.models import LocalOfficial, MilitaryOfficial, Minister, Scholar


# Deliberately literal: deriving this oracle from either production table would
# let a shared wrong grade or an accidentally changed seat definition pass.
SEAT_GRADES = {
    "首辅": (10, "正五品（殿阁大学士）"),
    "次辅": (10, "正五品（殿阁大学士）"),
    "群辅一": (10, "正五品（殿阁大学士）"),
    "群辅二": (10, "正五品（殿阁大学士）"),
    "群辅三": (10, "正五品（殿阁大学士）"),
    "吏部尚书": (16, "正二品"), "户部尚书": (16, "正二品"),
    "礼部尚书": (16, "正二品"), "兵部尚书": (16, "正二品"),
    "刑部尚书": (16, "正二品"), "工部尚书": (16, "正二品"),
    "左都御史": (16, "正二品"), "右都御史": (16, "正二品"),
    "通政使": (14, "正三品"), "大理寺卿": (14, "正三品"),
    "右通政": (12, "正四品"), "左参议": (10, "正五品"),
    "右参议": (10, "正五品"), "大理寺少卿": (12, "正四品"),
    "太常寺卿": (14, "正三品"), "光禄寺卿": (13, "从三品"),
    "太常寺少卿": (12, "正四品"), "光禄寺少卿": (11, "从四品"),
    "鸿胪寺卿": (12, "正四品"), "鸿胪寺少卿": (9, "从五品"),
    "吏部侍郎": (14, "正三品"), "户部侍郎": (14, "正三品"),
    "礼部侍郎": (14, "正三品"), "兵部侍郎": (14, "正三品"),
    "刑部侍郎": (14, "正三品"), "工部侍郎": (14, "正三品"),
    "左副都御史": (14, "正三品"), "右副都御史": (14, "正三品"),
    "掌院学士": (10, "正五品"), "詹事": (14, "正三品"),
    "太仆寺卿": (13, "从三品"), "太仆寺少卿": (11, "从四品"),
    "国子监祭酒": (11, "从四品"),
    "钦天监正": (10, "正五品"), "尚宝司卿": (10, "正五品"),
    "少詹事": (12, "正四品"), "左庶子": (10, "正五品"),
    "都给事中": (6, "正七品"),
}

FIXED_TITLES = {
    "国子监祭酒": "大测诰授朝列大夫赞治少尹国子监祭酒",
    "都给事中": "大测敕授承事郎六科都给事中",
}


class GradeCourt(CareerMixin, CourtMixin):
    def __init__(self):
        self.year = 100
        self.dynasty = "测"
        self.ministers = []
        self.court_posts = {}
        self.post_history = empty_post_history()


@pytest.fixture(autouse=True)
def restore_rng():
    before = random.getstate()
    random.seed(20261201)
    try:
        yield
    finally:
        random.setstate(before)


def seat(game, post):
    m = Minister(11, "朝臣甲", 45, 65, post)
    m.ability = m.integrity = 6
    m.post_since_year = game.year
    game.ministers = [m]
    game.court_posts = {post: m.id}
    game._open_post_term(m, post, start_year=game.year)
    assert not m.jiaxian and not m.zengguan and not m.tejin
    return m


def test_seat_oracle_covers_exactly_the_production_seats():
    # The literal oracle is the maintained seat contract; counts intentionally
    # remain derived so adding a real seat does not require a second magic number.
    assert len(ALL_POSTS) == len(set(ALL_POSTS))
    assert set(SEAT_GRADES) == set(ALL_POSTS) == set(POST_PINJI)


@pytest.mark.parametrize("post", SEAT_GRADES)
def test_each_seat_keeps_pinned_chinese_and_numeric_grade_without_side_effects(post):
    game = GradeCourt()
    m = seat(game, post)
    grade, pinji = SEAT_GRADES[post]
    before = deepcopy((vars(m), game.court_posts, game.post_history))
    rng = random.getstate()
    assert POST_PINJI[post] == pinji
    assert game._post_grade_num(m) == grade
    assert PIN_DISPLAY[grade] == pinji.split("（", 1)[0]
    title = game.full_official_title(m)
    assert WEN_SANJIE[grade][0] in title
    assert WEN_XUN.get(grade, "") in title
    if post in FIXED_TITLES:
        assert title == FIXED_TITLES[post]
    assert (vars(m), game.court_posts, game.post_history) == before
    assert game.ministers == [m]
    assert random.getstate() == rng


def test_numeric_query_uses_the_display_authority_even_after_an_update(monkeypatch):
    game = GradeCourt()
    m = seat(game, "国子监祭酒")
    monkeypatch.setitem(POST_PINJI, m.post, "从五品（测试注记）")
    assert game._post_grade_num(m) == 9
    assert game.full_official_title(m) == "大测诰授奉训大夫协正庶尹国子监祭酒"


@pytest.mark.parametrize("post", ["", "旧制祭酒", "六科都给事中", "翰林院掌院学士"])
def test_unknown_or_old_display_names_do_not_gain_inferred_grades(post):
    game = GradeCourt()
    m = seat(game, post)
    assert game._post_grade_num(m) == 0
    assert game.full_official_title(m) == "大测" + post
    # Missing legacy fields keep their previous grade-zero fallback.
    assert game._post_grade_num(SimpleNamespace()) == 0


@pytest.mark.parametrize("post", FIXED_TITLES)
def test_explicit_honors_special_promotion_and_posthumous_office_keep_semantics(post):
    game = GradeCourt()
    m = seat(game, post)
    m.jiaxian = "少保兼太子太保"
    assert game._post_grade_num(m) == SEAT_GRADES[post][0]
    title = game.full_official_title(m)
    assert title.startswith("大测诰授荣禄大夫柱国少保兼太子太保")
    m.tejin = True
    assert game.full_official_title(m).startswith("大测特进光禄大夫柱国")
    m.zengguan = "太师"
    assert "赠太师" not in game.full_official_title(m)
    m.is_alive, m.death_year = False, 100
    assert game.full_official_title(m).endswith("赠太师")


@pytest.mark.parametrize("post,grade", [
    ("总督", 14), ("巡抚", 12), ("布政使", 15), ("按察使", 14),
    ("府尹", 14), ("知府", 12), ("国子监祭酒", 0),
])
def test_local_conventions_are_not_reinterpreted_as_court_grades(post, grade):
    game = GradeCourt()
    person = LocalOfficial(22, "地方甲", 45, 65, post, "浙江")
    assert game._post_grade_num(person) == grade


@pytest.mark.parametrize("post,grade", [
    ("左都督", 17), ("都督同知", 17), ("都督佥事", 16), ("总兵官", 14),
    ("都指挥使", 16), ("指挥使", 14), ("镇抚使", 10), ("提督", 17),
    ("守备", 16), ("都给事中", 0),
])
def test_military_conventions_are_unchanged(post, grade):
    game = GradeCourt()
    person = MilitaryOfficial(33, "武臣甲", 45, 65, post, "京营")
    assert game._post_grade_num(person) == grade


@pytest.mark.parametrize("post,grade", [
    ("翰林院修撰", 7), ("编修", 6), ("检讨", 5), ("侍读", 8),
    ("侍讲", 8), ("侍读学士", 9), ("侍讲学士", 9), ("庶吉士", 0),
    ("吏部主事", 8), ("员外郎", 9), ("郎中", 10), ("给事中", 5),
    ("监察御史", 6), ("中书舍人", 5), ("大理寺评事", 6), ("行人", 5),
    ("经历", 5), ("知县", 6), ("推官", 7), ("知州", 9),
    ("按察司佥事", 10), ("按察司副使", 12), ("助教", 3), ("学正", 2),
    ("都给事中", 0),
])
def test_scholar_and_junior_conventions_are_unchanged(post, grade):
    game = GradeCourt()
    person = Scholar(44, "进士甲", 75, 99, 2, 5, "浙江")
    person.junior_post, person.junior_since_year = post, 100
    assert game._post_grade_num(person) == grade
    if grade:
        assert WEN_SANJIE[grade][0] in game.full_official_title(person)


@pytest.mark.parametrize("post", FIXED_TITLES)
def test_real_offscreen_qt_new_minister_detail_has_consistent_two_fields(post):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QDialog, QFormLayout, QLabel
    from dynasty.app import DynastyApp

    qt = QApplication.instance() or QApplication([])
    window = DynastyApp()
    window.year, window.dynasty = 100, "测"
    m = seat(window, post)
    observed, failures = {}, []

    def inspect_and_close():
        try:
            dialog = qt.activeModalWidget()
            assert isinstance(dialog, QDialog)
            for form in dialog.findChildren(QFormLayout):
                for row in range(form.rowCount()):
                    label = form.itemAt(row, QFormLayout.LabelRole)
                    if label and isinstance(label.widget(), QLabel):
                        key = label.widget().text()
                        if key in ("品级:", "全衔:"):
                            observed[key] = form.itemAt(row, QFormLayout.FieldRole).widget().text()
        except BaseException as exc:
            failures.append(exc)
        finally:
            for widget in qt.topLevelWidgets():
                if isinstance(widget, QDialog):
                    widget.accept()

    try:
        QTimer.singleShot(0, inspect_and_close)
        window.show_minister_detail_dialog(m.id)
        if failures:
            raise failures[0]
        assert observed == {"品级:": SEAT_GRADES[post][1], "全衔:": FIXED_TITLES[post]}
        print(f"real Qt {post}: {observed!r}")
    finally:
        window.close()
        window.deleteLater()
        qt.processEvents()
