"""武官罪死必须先入罪夺爵，不得先走身后荣典。"""

from copy import deepcopy

import pytest

from dynasty.mixins import military as military_module
from dynasty.mixins.finance import FinanceMixin
from dynasty.mixins.military import (
    MilitaryMixin,
    POST_ZUODUDU,
    empty_military_post_history,
    military_seat_keys,
)
from dynasty.mixins.nobility import JUE_BO, NobilityMixin
from dynasty.models import MilitaryOfficial


class CriminalDeathHost(MilitaryMixin, NobilityMixin, FinanceMixin):
    """使用真实武官、爵位、模型与账法，宿主只补足游戏状态接口。"""

    def __init__(self):
        self.year = 100
        self.military_officials = []
        self.ministers = []
        self.local_officials = []
        self.people = []
        self.military_posts = dict.fromkeys(military_seat_keys())
        self.military_post_history = empty_military_post_history()
        self.military_jue_history = []
        self.used_military_jue_hao = set()
        self.used_military_shihao = set()
        self.event_happened = []
        self.next_official_id = 2
        self.emperor_zunhao = "测试帝"
        self.emperor = ""
        self.emperor_id = 1
        self.dynasty_hp = 60.0
        self.tang_surnames = ["李"]

    def era_time_now(self):
        return f"测试{self.year}年"

    def infer_surname_from_name(self, name):
        return name[0]

    def generate_full_name(self, **kwargs):
        return f"李承爵{self.next_official_id}"

    def register_person_name(self, name):
        return None

    def _reign_has_trait(self, trait):
        return False

    def emperor_traits(self):
        return []

    def _military_jue_check(self):
        return NobilityMixin._military_jue_check(self)


def seated_official(host, *, hereditary=False):
    key = ("中军", POST_ZUODUDU, 0)
    official = MilitaryOfficial(1, "李武", 60, 94, POST_ZUODUDU, "中军")
    official.age = 40
    official.death_age = 90
    official.ability = 8
    official.merit = 10
    official.post_since_year = 94
    host.military_officials.append(official)
    host.military_posts[key] = official.id
    host._open_military_term(official, *key, start_year=94)
    if hereditary:
        host._grant_military_jue(official, JUE_BO, "开国", hereditary=True)
    return official, key


def random_method_guard(monkeypatch, calls):
    """记录 random.random；保留 random.choice 给已有账法的文案使用。"""
    def draw():
        calls.append("random")
        raise AssertionError("罪死分支不应调用 random.random")

    monkeypatch.setattr(military_module.random, "random", draw)


def assert_closed_as(host, official, key, reason, *, disgraced=True):
    assert host.military_posts[key] is None
    assert official.is_alive is False
    assert official.retired is True
    assert official.disgraced is disgraced
    assert official.death_year == host.year
    term = host.military_post_history[key][-1]
    assert term["mid"] == official.id
    assert term["end_year"] == host.year
    assert term["exit"] == reason


@pytest.mark.parametrize("reason", ["赐死", "伏诛"])
def test_unennobled_criminal_death_skips_all_posthumous_honors(
        monkeypatch, reason
):
    host = CriminalDeathHost()
    official, key = seated_official(host)
    calls = []
    random_method_guard(monkeypatch, calls)

    host._remove_military_official(official, key, reason)

    assert_closed_as(host, official, key, reason)
    assert calls == []
    assert official.jue_rank == 0
    assert official.tiequan == 0
    assert not official.zengguan
    assert not official.shihao
    assert host.military_jue_history == []
    assert host.event_happened == []


@pytest.mark.parametrize("reason", ["赐死", "伏诛"])
def test_enfeoffed_criminal_death_strips_once_without_heir_or_positive_record(
        monkeypatch, reason
):
    host = CriminalDeathHost()
    official, key = seated_official(host, hereditary=True)
    original_ledger = host.military_jue_history[0]
    calls = []
    random_method_guard(monkeypatch, calls)

    host._remove_military_official(official, key, reason)

    assert_closed_as(host, official, key, reason)
    assert calls == []
    assert (official.jue_rank, official.jue_hao, official.jue_year) == (0, "", 0)
    assert official.jue_hereditary is False
    assert official.tiequan == 0
    assert official.zengguan == ""
    assert official.shihao == ""
    assert len(host.military_officials) == 1
    assert len(host.military_jue_history) == 1
    assert original_ledger["end_year"] == host.year
    assert original_ledger["end_reason"] == "削爵"
    assert sum(r["end_reason"] == "削爵" for r in host.military_jue_history) == 1
    events = [entry["event"] for entry in host.event_happened]
    assert len(events) == 1
    assert "坐罪夺爵" in events[0]
    assert all(word not in events[0] for word in ("追封", "赠", "谥"))


def test_criminal_death_preserves_honors_and_closed_old_archive():
    host = CriminalDeathHost()
    official, key = seated_official(host)
    official.zengguan = "少保"
    official.shihao = "武毅"
    old_ledger = {
        "mid": official.id,
        "name": official.name,
        "rank": 2,
        "rank_name": "侯",
        "hao": "永宁",
        "start_year": 80,
        "end_year": 90,
        "end_reason": "追封",
        "shihao": "",
    }
    host.military_jue_history.append(old_ledger)
    host.event_happened.append({"event": "旧档：追封永宁侯。"})
    before_ledger = deepcopy(host.military_jue_history)
    before_events = deepcopy(host.event_happened)

    host._remove_military_official(official, key, "伏诛")

    assert official.zengguan == "少保"
    assert official.shihao == "武毅"
    assert host.military_jue_history == before_ledger
    assert host.event_happened[0] == before_events[0]
    assert len(host.event_happened) == 1
    assert "坐罪夺爵" not in host.event_happened[0]["event"]


@pytest.mark.parametrize("reason", ["卒", "暴卒"])
def test_ordinary_death_retains_real_gift_and_posthumous_enfeoffment(
        monkeypatch, reason
):
    host = CriminalDeathHost()
    official, key = seated_official(host)
    draws = []

    def draw():
        draws.append("random")
        return 0.0

    monkeypatch.setattr(military_module.random, "random", draw)
    host._remove_military_official(official, key, reason)

    assert_closed_as(host, official, key, reason, disgraced=False)
    assert official.disgraced is False
    assert draws == ["random", "random"]
    assert official.shihao
    assert official.zengguan in ("太保", "少保")
    assert official.jue_rank != 0
    assert len(host.military_jue_history) == 1
    assert host.military_jue_history[0]["end_reason"] == "追封"
    assert any("追封" in entry["event"] for entry in host.event_happened)


def test_battle_death_keeps_legal_hereditary_inheritance(monkeypatch):
    host = CriminalDeathHost()
    official, key = seated_official(host, hereditary=True)
    draws = []

    def draw():
        draws.append("random")
        return 0.0

    monkeypatch.setattr(military_module.random, "random", draw)
    host._remove_military_official(official, key, "战殁", fallen_in_battle=True)

    assert_closed_as(host, official, key, "战殁", disgraced=False)
    assert official.disgraced is False
    # The legal control is allowed to consume the normal heir-model draws;
    # unlike crime death, it must actually construct the heir.
    assert draws
    assert len(host.military_officials) == 2
    heir = host.military_officials[-1]
    assert heir.is_alive and heir.retired
    assert heir.jue_rank == JUE_BO
    assert heir.jue_hereditary is True
    assert heir.tiequan == official.tiequan
    assert host.military_jue_history[0]["end_reason"] == "卒，子袭"
    assert host.military_jue_history[1]["end_year"] is None
    assert any("子" in entry["event"] and "袭爵" in entry["event"]
               for entry in host.event_happened)


def test_real_entry_does_not_use_annual_selector_for_criminal_reasons():
    """The regression entry is the real unified removal API, not an annual pick."""
    host = CriminalDeathHost()
    official, key = seated_official(host)

    host._remove_military_official(official, key, "赐死")

    assert official.death_year == 100
    assert host.military_post_history[key][-1]["exit"] == "赐死"
    assert official.disgraced
