"""幼帝实际摄政史影响二十岁亲政教育。

这些测试走 EmperorMixin/HaremMixin 的真实年度入口，并用真实
PersistenceMixin 的对象表 JSON 往返验证摄政账确实挂在 Person 上。没有
替换教育、摄政或能力调整函数；只把无关的 UI/官署接口约束为固定空值。
"""
import json
import os
import random
import sys
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog

from dynasty.app import DynastyApp
from dynasty.mixins.court import POST_HANLIN, POST_ZHANSHI
from dynasty.mixins.emperor import EmperorMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.models import Minister, Person


class RegencyHarness(EmperorMixin, HaremMixin, PersistenceMixin):
    """真实帝王/后宫/存档 mixin 的非 Qt 运行夹具。"""

    def __init__(self):
        self.init_game_state()

    def init_game_state(self):
        self.year = 0
        self.treasury = 100.0
        self.people = []
        self.people_by_id = {}
        self.current_emperor_pid = None
        self.emperor_age = 0
        self.emperor_hp = 100
        self.emperor_ab = 5
        self.emperor = "幼帝"
        self.emperor_zunhao = ""
        self.emperor_id = 1
        self.jinian = 1
        self.minor_accession = True
        self.education_done = False
        self.amuse = 50
        self.hardworking = 50
        self.reclusion_years = 0
        self.emperor_reclusive = False
        self.dynasty_hp = 80.0
        self.dynasty_die = False
        self.ongame = True
        self.event_happened = []
        self.dowager_name = "张太后"
        self.dowager_alive = True
        self.harem_last_emperor_id = 1
        self.empress_name = ""
        self.emperor_empress = {}
        self.consort_names = []
        self.consorts = []
        self.waiqi = []
        self.dims = {"吏治": 70.0}
        self._qiuyan_emperor_id = None
        # PersistenceMixin 的真实 fixup 入口所需的常规表。
        self.post_history = {}
        self.court_posts = {}
        self.military_post_history = {}
        self.military_posts = {}

    def get_person_by_id(self, pid):
        return self.people_by_id.get(pid)

    def rebuild_people_index(self):
        self.people_by_id = {person.id: person for person in self.people}

    def get_post_holder(self, post):
        return None

    def bump_dim(self, name, delta):
        self.dims[name] = self.dims.get(name, 0.0) + delta

    def era_time_now(self):
        return f"年{self.year}"

def make_game(*, age=9, with_history=False):
    game = RegencyHarness()
    emperor = Person(1, "李幼帝", "M", -age, None, None, 1)
    emperor.age = age
    emperor.hp = 100
    emperor.ability = 5
    emperor.title = "皇帝"
    if with_history:
        emperor.regency_history = [1, 2]
    game.people = [emperor]
    game.rebuild_people_index()
    game.current_emperor_pid = emperor.id
    game.emperor_age = age
    game.emperor_ab = emperor.ability
    return game


@pytest.fixture
def keep_dowager_alive(monkeypatch):
    # 只控制本夹具的年度死亡/偶发纪事掷骰，不替身任何被验收的业务函数。
    monkeypatch.setattr("dynasty.mixins.harem.random.random", lambda: 0.5)


def run_real_year(game):
    game.year += 1
    game.gamemin_emperor()
    game.gamemin_harem()


def test_real_annual_regency_reaches_age_twenty_and_survives_json_roundtrip(
        tmp_path, keep_dowager_alive):
    game = make_game()

    # 9 岁合法幼帝逐年走真实年度入口；年龄 10–15 才有即时摄政。
    for _ in range(10):
        run_real_year(game)
    assert game.emperor_age == 19
    assert game.harem_regency_active() is False
    assert game.people[0].regency_history == [1, 2, 3, 4, 5, 6]
    assert game.people[0].ability == 5
    assert game.education_done is False

    # 真实 PersistenceMixin 对 Person 对象字段编码；加载后仍按该帝取账。
    save_path = tmp_path / "regency.json"
    game.save_game_to_path(save_path)
    loaded = RegencyHarness()
    loaded.load_game_from_path(save_path)
    assert loaded.people_by_id[1].regency_history == [1, 2, 3, 4, 5, 6]
    assert loaded.current_emperor_pid == 1

    # 20 岁教育才结算；即时 harem_regency_active 已退出，但历史负面分支可达。
    run_real_year(loaded)
    assert loaded.emperor_age == 20
    assert loaded.harem_regency_active() is False
    assert loaded.education_done is True
    assert loaded.emperor_ab == 4
    assert loaded.people_by_id[1].ability == 4
    education_events = [
        event for event in loaded.event_happened if "帝冠礼亲政" in event["event"]
    ]
    assert len(education_events) == 1
    assert education_events[0]["emperor_id"] == loaded.emperor_id == 1
    run_real_year(loaded)
    assert loaded.emperor_ab == loaded.people_by_id[1].ability == 4
    assert sum("帝冠礼亲政" in e["event"] for e in loaded.event_happened) == 1


def test_no_actual_regency_does_not_guess_from_age_or_living_dowager():
    game = make_game(age=20)
    # 太后仍在，但该帝没有经年度入口确认过摄政，旧/缺字段保持保守语义。
    game._emperor_growth_and_decadence()
    assert not hasattr(game.people[0], "regency_history")
    assert game.education_done is True
    assert game.emperor_ab == 5
    assert game.people[0].ability == 5


def test_tutor_priority_and_new_emperor_history_isolation():
    game = make_game(age=20, with_history=True)
    game.get_post_holder = lambda post: SimpleNamespace(
        is_alive=True, retired=False, ability=7, name="贤师"
    )
    game._emperor_growth_and_decadence()
    assert game.emperor_ab in (6, 7)
    assert game.people[0].ability == game.emperor_ab

    # 换帝后只读新帝 Person 的已证历史；旧帝摄政账不跨 current_emperor_pid。
    old_emperor = game.people[0]
    new_emperor = Person(2, "李新帝", "M", 0, None, None, 2)
    new_emperor.age = 20
    new_emperor.ability = 5
    game.people.append(new_emperor)
    game.rebuild_people_index()
    game.current_emperor_pid = new_emperor.id
    game.emperor_id = 2
    game.emperor = new_emperor.name
    game.emperor_age = 20
    game.emperor_ab = new_emperor.ability
    game.education_done = False
    game.minor_accession = True
    game.get_post_holder = lambda post: None
    game._emperor_growth_and_decadence()
    assert new_emperor.ability == 5
    assert old_emperor.regency_history == [1, 2]
    assert not hasattr(new_emperor, "regency_history")


@pytest.fixture
def qt_game(monkeypatch):
    """Real Qt app; only modal/main event loops are forbidden, not UI refreshes."""
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    rng_state = random.getstate()
    random.seed(20261201)

    def no_loop(*args, **kwargs):
        pytest.fail("No modal/main event loop is permitted")

    monkeypatch.setattr(QDialog, "exec", no_loop)
    monkeypatch.setattr(QApplication, "exec", no_loop)
    game = DynastyApp()
    game.timer.stop()
    game.auto_run = False
    game.dynasty, game.emperor, game.yearNumber = "唐", "李先帝", "贞观"
    game.gamestart()
    game.timer.stop()
    try:
        yield game
    finally:
        for timer in game.findChildren(QTimer):
            timer.stop()
            assert not timer.isActive()
        game.close()
        game.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        random.setstate(rng_state)


def legal_minor_accession(game, monkeypatch):
    """60-year-old father dies; his 8-year-old son legally succeeds at 9.

    The first year runs the entire real DynastyApp.gamemin, including successor
    selection, death, auto_accession/dio, harem sync, and the annual regency.
    Only lifespan and caller-scoped random draws are directed for survival.
    """
    game.year = 10
    father = Person(1, "李先帝", "M", -50, None, None, 1)
    son = Person(2, "李幼帝", "M", 2, father.id, None, 2)
    father.age, father.hp, father.ability = 60, 1, 5
    father.title, father.children, father.traits = "皇帝", [son.id], ["恭俭"]
    son.age, son.hp, son.ability = 8, 60, 5
    son.title, son.is_heir, son.is_diborn = "太子", True, True
    son.mother_name, son.traits = "张先后", ["恭俭"]
    game.people = [father, son]
    game.rebuild_people_index()
    game.current_emperor_pid = father.id
    game.next_emperor_pid = game.crown_prince_pid = son.id
    game.next_pid = 3
    game.emperor_id = game.harem_last_emperor_id = 1
    game.emperor_age, game.emperor_hp, game.emperor_ab = 60, 1, 5
    game.minor_accession, game.education_done = False, True
    game.emperor_die = game.dynasty_die = False
    game.ongame = True
    game.empress_name = "张先后"
    game.emperor_empress = {1: "张先后"}
    game.dowager_alive, game.dowager_name = False, ""
    game.waiqi = []
    game.dynasty_hp, game.treasury = 80.0, 100.0
    game.amuse = game.hardworking = 50
    game.event_list = [game.event_list[0]]  # Neutral data, not an event method fake.
    original_random = random.random

    def directed_random():
        caller = sys._getframe(1).f_code
        if caller in (
            HaremMixin._harem_dowager_regency.__code__,
            EmperorMixin.emperor_new_hp.__code__,
        ):
            return 0.5  # No dowager death or minor short-reign draw.
        return original_random()

    monkeypatch.setattr(random, "random", directed_random)
    monkeypatch.setattr("dynasty.mixins.emperor.roll_death_age", lambda: 70)
    assert game.find_successor() == son.id
    assert game.auto_accession.__func__ is EmperorMixin.auto_accession
    assert game.dio.__func__ is EmperorMixin.dio
    assert game._settle_emperor_education.__func__ is EmperorMixin._settle_emperor_education
    assert game._harem_dowager_regency.__func__ is HaremMixin._harem_dowager_regency
    assert game.save_game_to_path.__func__ is PersistenceMixin.save_game_to_path
    game.gamemin()
    assert not father.is_alive
    assert game.current_emperor_pid == son.id
    assert (game.emperor_id, game.harem_last_emperor_id, game.emperor_age) == (2, 2, 9)
    assert game.minor_accession and not game.education_done
    assert game.dowager_name == "张先后" and game.dowager_alive
    assert son.regency_history == [11]
    assert game.harem_regency_active()
    # Data boundary for subsequent local annual emperor/harem steps: no tutor.
    game.court_posts[POST_HANLIN] = game.court_posts[POST_ZHANSHI] = None
    return father, son


def education_events(game):
    return [event for event in game.event_happened if "帝冠礼亲政" in event["event"]]


def test_legal_accession_real_annual_regency_save_and_next_reign(
        qt_game, monkeypatch, tmp_path):
    game = qt_game
    father, son = legal_minor_accession(game, monkeypatch)
    rows = []
    for age in range(10, 20):
        run_real_year(game)
        assert game.emperor_age == son.age == age
        assert not game.education_done and game.emperor_ab == son.ability == 5
        rows.append((age, game.harem_regency_active(), list(son.regency_history)))
    assert rows[5][0:2] == (15, True)
    assert rows[6][0:2] == (16, False)
    assert son.regency_history == list(range(11, 18))
    assert rows[6][2] == rows[-1][2]

    target = tmp_path / "legal-regency.json"
    game.save_game_to_path(target)
    payload = json.loads(target.read_text())
    saved_person = next(o for o in payload["objs"]
                        if o["cls"] == "Person" and o["f"]["id"] == son.id)
    assert saved_person["f"]["regency_history"] == list(range(11, 18))
    game.load_game_from_path(target)
    son = game.get_person_by_id(2)
    assert type(son) is Person and son.regency_history == list(range(11, 18))
    assert not hasattr(game.get_person_by_id(father.id), "regency_history")
    run_real_year(game)
    assert game.emperor_age == son.age == 20 and not game.harem_regency_active()
    assert game.education_done and game.emperor_ab == son.ability == 4
    events = education_events(game)
    assert events == [{
        "time": game.era_time_now(), "emperor": game.emperor_zunhao,
        "emperor_id": 2,
        "event": "帝冠礼亲政，始揽万机，冲年践祚，政在宫闱，典学之日甚少。",
    }]
    run_real_year(game)
    assert game.emperor_ab == son.ability == 4 and education_events(game) == events

    # Legal younger brother (same father, not an impossible child of a minor).
    brother = Person(3, "李幼弟", "M", 10, father.id, None, 2)
    brother.age = game.year - brother.birth_year
    assert brother.age == 13
    brother.hp, brother.ability, brother.traits = 60, 5, ["恭俭"]
    game.people.append(brother)
    game.get_person_by_id(father.id).children.append(brother.id)
    game.rebuild_people_index()
    game.next_pid = 4
    game.next_emperor_pid = brother.id
    game.auto_accession()  # Real new-reign initialization, no PID-only fake.
    assert game.current_emperor_pid == brother.id
    assert game.emperor_id == game.harem_last_emperor_id == 3
    assert game.minor_accession and not game.education_done
    assert not hasattr(brother, "regency_history")
    game.dowager_alive = False  # No actual regency in this next reign.
    for _ in range(7):
        run_real_year(game)
    assert game.emperor_age == brother.age == 20
    assert game.emperor_ab == brother.ability == 5
    assert son.regency_history == list(range(11, 18))
    assert not hasattr(brother, "regency_history")
    print(json.dumps({"age_trace": rows, "education": events,
                      "next_emperor_ability": brother.ability}, ensure_ascii=False))


@pytest.mark.parametrize("mode", ["never", "good_tutor", "old_after", "old_before", "done"])
def test_real_legacy_and_tutor_controls(qt_game, monkeypatch, tmp_path, mode):
    game = qt_game
    _, son = legal_minor_accession(game, monkeypatch)
    if mode == "never":
        # New reign had only age eligibility and a living dowager, no annual
        # execution: simulate missing observed history, then keep her absent.
        del son.regency_history
        game.dowager_alive = False
    elif mode in ("old_after", "old_before", "done"):
        # Actual v1 JSON + Person with absent field, not a SimpleNamespace or
        # hand-deserialized imitation. Existing education_done governs replay.
        target = tmp_path / f"legacy-{mode}.json"
        game.save_game_to_path(target)
        payload = json.loads(target.read_text())
        payload["save_version"] = 1
        for obj in payload["objs"]:
            obj["f"].pop("regency_history", None)
            if obj["cls"] == "Person" and obj["f"]["id"] == son.id:
                obj["f"]["age"] = 16 if mode != "old_before" else 9
        payload["attrs"]["emperor_age"] = 16 if mode != "old_before" else 9
        payload["attrs"]["education_done"] = mode == "done"
        target.write_text(json.dumps(payload), encoding="utf-8")
        game.load_game_from_path(target)
        son = game.get_person_by_id(2)
        assert type(son) is Person and not hasattr(son, "regency_history")
    if mode == "good_tutor":
        tutor = Minister(999, "李贤师", -30, 0, POST_HANLIN)
        tutor.ability, tutor.is_alive, tutor.retired = 7, True, False
        game.ministers.append(tutor)
        game.court_posts[POST_HANLIN] = tutor.id
        assert game._pick_emperor_tutor() is tutor
    while game.emperor_age < 20:
        run_real_year(game)
    assert game.education_done
    if mode == "good_tutor":
        assert game.emperor_ab == son.ability in (6, 7)
        assert "李贤师辅导有法" in education_events(game)[0]["event"]
    elif mode == "old_before":
        assert son.regency_history  # Only later actually observed years count.
        assert game.emperor_ab == son.ability == 4
    else:
        assert not hasattr(son, "regency_history")
        assert game.emperor_ab == son.ability == 5
    assert len(education_events(game)) == (0 if mode == "done" else 1)
