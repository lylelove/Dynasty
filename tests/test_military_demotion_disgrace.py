"""实际武官降用也须执行与罪废卸任相同的夺爵处理。"""

from unittest.mock import patch

from dynasty.mixins.military import (
    BORDER_STATIONS,
    MilitaryMixin,
    POST_ZONGBING,
    POST_ZUODUDU,
    empty_military_post_history,
    military_seat_keys,
)
from dynasty.mixins.nobility import NobilityMixin, JUE_BO
from dynasty.mixins.finance import FinanceMixin
from dynasty.models import MilitaryOfficial


class DisgraceRegressionHost(MilitaryMixin, NobilityMixin, FinanceMixin):
    """运行真实武官及爵位逻辑，宿主仅补足游戏状态接口。"""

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
        return f"李继承{self.next_official_id}"

    def register_person_name(self, name):
        return None

    def _reign_has_trait(self, trait):
        return False

    def emperor_traits(self):
        return []

    def _military_jue_check(self):
        return NobilityMixin._military_jue_check(self)


def add_jue_holder(host, *, ennobled=True):
    source = ("中军", POST_ZUODUDU, 0)
    official = MilitaryOfficial(1, "李武", 60, 94, POST_ZUODUDU, "中军")
    official.age = 40
    official.death_age = 90
    official.ability = 8
    official.merit = 9
    official.post_since_year = 94
    host.military_officials.append(official)
    host.military_posts[source] = official.id
    host._open_military_term(official, *source, start_year=94)
    if ennobled:
        host._grant_military_jue(official, JUE_BO, "开国", hereditary=True)
    return official, source


def force_real_demotion(host):
    with patch.object(host, "_military_weighted_choice", return_value="降"), patch(
        "dynasty.mixins.military.random.random", return_value=0.0
    ):
        host._military_aging_and_exit()


def test_vacant_frontier_demotion_keeps_office_but_strips_title_once():
    host = DisgraceRegressionHost()
    official, source = add_jue_holder(host)
    target = (BORDER_STATIONS[0], POST_ZONGBING, 0)
    original_record = host.military_jue_history[0]
    assert host._fiscal_expense() == 36 * 4.0 + 0.4 + 0.8

    force_real_demotion(host)

    assert host.military_posts[source] is None
    assert host.military_posts[target] == official.id
    assert (official.station, official.post) == (target[0], POST_ZONGBING)
    assert official.is_alive and not official.retired and official.disgraced
    assert (official.jue_rank, official.jue_hao, official.jue_year) == (0, "", 0)
    assert not official.jue_hereditary and official.tiequan == 0
    assert original_record["end_year"] == host.year
    assert original_record["end_reason"] == "削爵"
    assert sum(r["end_reason"] == "削爵" for r in host.military_jue_history) == 1
    career = host.get_military_career(official.id)
    assert len(career) == 2
    assert career[0]["exit"] == "降" and career[0]["end_year"] == host.year
    assert career[1]["mid"] == official.id and career[1]["end_year"] is None

    assert host._fiscal_expense() == 36 * 4.0 + 0.4
    host._remove_military_official(
        official, target, "战殁", fallen_in_battle=True,
    )
    assert len(host.military_officials) == 1  # 罪废者不传世爵
    assert host._fiscal_expense() == 36 * 4.0


def test_no_vacancy_demotion_still_uses_real_disgrace_unassignment():
    host = DisgraceRegressionHost()
    official, source = add_jue_holder(host)
    for index, station in enumerate(BORDER_STATIONS, start=10):
        host.military_posts[(station, POST_ZONGBING, 0)] = index

    force_real_demotion(host)

    assert host.military_posts[source] is None
    assert official.retired and official.disgraced and official.is_alive
    assert official.jue_rank == 0 and official.tiequan == 0
    assert host.military_jue_history[0]["end_reason"] == "削爵"
    assert host.get_military_career(official.id)[0]["exit"] == "罢"


def test_disgraced_unennobled_demotion_is_not_eligible_for_later_award():
    host = DisgraceRegressionHost()
    official, _ = add_jue_holder(host, ennobled=False)
    target = (BORDER_STATIONS[0], POST_ZONGBING, 0)

    force_real_demotion(host)
    official.ability = 9
    official.merit = 30
    with patch("dynasty.mixins.nobility.random.random", return_value=0.0):
        # 同一实际降用后的对象满足边功军功条件，仍不能即时授爵。
        NobilityMixin._military_jue_war_grant(host, official)
        host._military_jue_check()

    assert host.military_posts[target] == official.id
    assert official.disgraced and official.jue_rank == 0
    assert host.military_jue_history == []

    # 同职同能力/军功的普通调任者作正向对照，不人工清除罪籍。
    control = DisgraceRegressionHost()
    ordinary, source = add_jue_holder(control, ennobled=False)
    control._move_military_official(ordinary, source, target, "调任")
    ordinary.ability = official.ability
    ordinary.merit = official.merit
    with patch("dynasty.mixins.nobility.random.random", return_value=0.0):
        NobilityMixin._military_jue_war_grant(control, ordinary)

    assert not ordinary.disgraced and ordinary.jue_rank == JUE_BO
    assert ordinary.tiequan == 1 and not ordinary.jue_hereditary
    assert control.military_posts[target] == ordinary.id
    assert len(control.military_jue_history) == 1
    assert control.military_jue_history[0]["end_year"] is None
    assert "以边功封" in control.event_happened[-1]["event"]


def test_ordinary_military_promotion_does_not_mark_or_strip():
    host = DisgraceRegressionHost()
    official, source = add_jue_holder(host)
    target = ("辽东", POST_ZONGBING, 0)

    host._move_military_official(official, source, target, "升迁")

    assert host.military_posts[source] is None
    assert host.military_posts[target] == official.id
    assert not official.disgraced
    assert official.jue_rank == JUE_BO and official.jue_hereditary
    assert official.tiequan > 0
    assert host.military_jue_history[0]["end_year"] is None
    assert host._fiscal_expense() == 36 * 4.0 + 0.4 + 0.8
