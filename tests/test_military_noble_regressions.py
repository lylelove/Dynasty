"""Regression coverage for noble military succession, careers, and strip rate."""

from dynasty.mixins.military import (
    DUDU_COURTS,
    MilitaryMixin,
    POST_ZUODUDU,
    empty_military_post_history,
    military_seat_keys,
)
from dynasty.mixins.nobility import JUE_BO, JUE_HOU, NobilityMixin
from dynasty.models import MilitaryOfficial
from PySide6.QtWidgets import QApplication, QDialog
from dynasty.app import DynastyApp


class NobleMilitaryGame(MilitaryMixin, NobilityMixin):
    def __init__(self):
        self.year = 100
        self.military_officials = []
        self.military_posts = {key: -1 for key in military_seat_keys()}
        self.military_post_history = empty_military_post_history()
        self.military_jue_history = []
        self.used_military_jue_hao = set()
        self.used_military_shihao = set()
        self.event_happened = []
        self.next_official_id = 1
        self.tang_surnames = ["李"]
        self.emperor_zunhao = "测试帝"
        self.emperor = ""
        self.emperor_id = 1

    def infer_surname_from_name(self, name):
        return name[0]

    def generate_full_name(self, **kwargs):
        return f"李继承{self.next_official_id}"

    def register_person_name(self, name):
        return None

    def era_time_now(self):
        return f"测试{self.year}年"

    def _append_military_event(self, text):
        self.event_happened.append({"event": text})


def make_official(game, mid, name):
    official = MilitaryOfficial(mid, name, 50, 70, "", "")
    official.age = 50
    official.death_age = 90
    official.ability = 8
    official.merit = 8
    game.military_officials.append(official)
    return official


def test_title_stripping_never_exceeds_twenty_percent():
    game = NobleMilitaryGame()
    holders = [make_official(game, mid, f"李武{mid}") for mid in range(1, 13)]
    for holder in holders:
        game._grant_military_jue(holder, JUE_BO, "开国", hereditary=True)
    # Promotion adds another account row but not another distinct title holder.
    game._grant_military_jue(holders[0], JUE_HOU, "岁考", hereditary=True)

    stripped = [game._military_jue_strip(holder) for holder in holders[:3]]

    assert stripped == [True, True, False]
    assert sum(rec["end_reason"] == "削爵" for rec in game.military_jue_history) == 2
    assert holders[2].jue_rank == JUE_BO


def test_inheriting_general_can_take_a_post_and_keeps_career_individual():
    game = NobleMilitaryGame()
    target = (DUDU_COURTS[0], POST_ZUODUDU, 0)
    father = make_official(game, 1, "李父")
    father.post, father.station = POST_ZUODUDU, DUDU_COURTS[0]
    game.military_posts[target] = father.id
    game._open_military_term(father, *target, start_year=80)
    game._grant_military_jue(father, JUE_BO, "开国", hereditary=True)

    game.next_official_id = 2
    game.year = 100
    father.is_alive = False
    father.death_year = game.year
    father.shihao = "武毅"
    game.military_posts[target] = None
    game._military_jue_inherit(father)
    heir = game.military_officials[-1]

    assert 34 <= heir.age <= 42
    assert game.year - heir.entry_year >= 18
    assert heir.retired and not heir.post

    game._military_fill_vacancies()

    assert game.military_posts[target] == heir.id
    assert not heir.retired and heir.post == POST_ZUODUDU
    assert [rec["mid"] for rec in game.get_military_career(heir.id)] == [heir.id]
    assert [rec["mid"] for rec in game.get_military_career(father.id)] == [father.id]


def test_military_detail_chronicle_queries_only_the_current_person(monkeypatch):
    qt = QApplication.instance() or QApplication([])
    window = DynastyApp()
    monkeypatch.setattr(QDialog, "exec", lambda self: 0)
    try:
        official = MilitaryOfficial(1234, "李武将", 60, 80, "", "")
        official.age = 40
        official.person_ids = {official.id, 4321}
        window.military_officials.append(official)
        calls = []
        window.collect_person_chronicle = (
            lambda name, ids, limit=0: calls.append((name, ids)) or []
        )

        window.show_military_detail_dialog(official.id)
        window._compose_liezhuan(official)

        assert calls == [
            (official.name, {official.id}),
            (official.name, {official.id}),
        ]
    finally:
        window.close()
        window.deleteLater()
        qt.processEvents()
