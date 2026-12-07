"""左都督补缺与升迁必须按目标职的行伍年资校验。"""

import random
from unittest.mock import patch

from dynasty.mixins.military import (
    DUDU_COURTS,
    DUZHUI_PROVINCES,
    MilitaryMixin,
    POST_DUDUQIANSHI,
    POST_DUDUTONGZHI,
    POST_DUZHIHUISHI,
    POST_ZONGBING,
    POST_ZUODUDU,
    empty_military_post_history,
    military_seat_keys,
)
from dynasty.models import MilitaryOfficial


class MilitaryRegressionHost(MilitaryMixin):
    """保留 MilitaryMixin 的真实入口，仅提供应用宿主的外部接口。"""

    def __init__(self):
        self.year = 100
        self.military_officials = []
        self.military_posts = dict.fromkeys(military_seat_keys())
        self.military_post_history = empty_military_post_history()
        self.used_military_shihao = set()
        self.next_official_id = 1
        self.event_happened = []
        self.dynasty_hp = 60.0
        self.emperor_zunhao = "测试帝"
        self.emperor = ""
        self.emperor_id = 1
        self._name_seq = 0

    def generate_minister_name(self):
        self._name_seq += 1
        return f"武测试{self._name_seq}"

    def era_time_now(self):
        return f"测试{self.year}年"

    def _military_jue_check(self):
        return None

    def _jue_recall_for_dudu(self, court):
        return None

    def _jue_recall_for_zongbing(self, station):
        return None

    def _military_jue_strip(self, official):
        return None

    def _military_jue_posthumous(self, official, fallen_in_battle=False):
        return None

    def _military_jue_on_death(self, official, reason):
        return None

    def _military_jue_war_grant(self, official):
        return None

    def _grant_military_shihao(self, official, fallen_in_battle=False):
        return None


def add_official(host, key, *, service, ability=6, merit=0, tenure=4):
    official = MilitaryOfficial(
        host.next_official_id,
        f"武样本{host.next_official_id}",
        host.year - 40,
        host.year - service,
        key[1],
        key[0],
    )
    host.next_official_id += 1
    official.age = 40
    official.death_age = 90
    official.ability = ability
    official.merit = merit
    official.post_since_year = host.year - tenure
    host.military_officials.append(official)
    host.military_posts[key] = official.id
    host._open_military_term(official, *key, start_year=official.post_since_year)
    return official


def test_term_promotion_rejects_16_and_17_but_accepts_18_year_service():
    for service in (16, 17):
        host = MilitaryRegressionHost()
        source = ("辽东", POST_ZONGBING, 0)
        target = ("中军", POST_ZUODUDU, 0)
        official = add_official(
            host, source, service=service, ability=7, merit=2,
        )

        assert host._best_zongbing_for_dudu() is None
        with patch("dynasty.mixins.military.random.random", return_value=0.0):
            host._military_term_reassign()

        assert host.military_posts[source] == official.id
        assert host.military_posts[target] is None
        assert official.post == POST_ZONGBING

    host = MilitaryRegressionHost()
    source = ("辽东", POST_ZONGBING, 0)
    target = ("中军", POST_ZUODUDU, 0)
    official = add_official(host, source, service=18, ability=7, merit=2)

    with patch("dynasty.mixins.military.random.random", return_value=0.0):
        host._military_term_reassign()

    assert host.military_posts[source] is None
    assert host.military_posts[target] == official.id
    assert host.year - official.entry_year == 18
    assert host.get_military_career(official.id)[-1]["post"] == POST_ZUODUDU


def test_fill_uses_next_qualified_duzhui_and_keeps_priority_order():
    host = MilitaryRegressionHost()
    target = ("中军", POST_ZUODUDU, 0)
    too_early = add_official(
        host, (DUZHUI_PROVINCES[0], POST_DUZHIHUISHI, 0),
        service=16, ability=4,
    )
    also_too_early = add_official(
        host, (DUZHUI_PROVINCES[1], POST_DUZHIHUISHI, 0),
        service=17, ability=4,
    )
    qualified = add_official(
        host, (DUZHUI_PROVINCES[2], POST_DUZHIHUISHI, 0),
        service=18, ability=4,
    )

    assert host._best_duzhui_for_tongzhi(target_post=POST_ZUODUDU) is qualified
    host._military_fill_vacancies()

    assert host.military_posts[target] == qualified.id
    assert qualified.post == POST_ZUODUDU
    assert host.military_posts[(DUZHUI_PROVINCES[0], POST_DUZHIHUISHI, 0)] != too_early.id
    assert host.military_posts[(DUZHUI_PROVINCES[1], POST_DUZHIHUISHI, 0)] != also_too_early.id
    assert too_early.post == POST_DUDUTONGZHI
    assert also_too_early.post == POST_DUDUTONGZHI
    assert host.year - qualified.entry_year == 18


def test_same_court_next_path_is_checked_against_left_dudu_floor():
    host = MilitaryRegressionHost()
    target = (DUDU_COURTS[0], POST_ZUODUDU, 0)
    tongzhi = add_official(
        host, (DUDU_COURTS[0], POST_DUDUTONGZHI, 0),
        service=17, ability=5,
    )
    qianshi = add_official(
        host, (DUDU_COURTS[0], POST_DUDUQIANSHI, 0),
        service=18, ability=6, merit=2,
    )

    # Isolate the left-dudu path from the later, independent Jingying selection:
    # the real vacancy filler still runs unchanged.
    with patch.object(host, "_best_for_jingying_tidu", return_value=None):
        host._military_fill_vacancies()

    assert host.military_posts[target] == qianshi.id
    assert host.military_posts[(DUDU_COURTS[0], POST_DUDUTONGZHI, 0)] == tongzhi.id
    assert host.year - qianshi.entry_year == 18


def test_duzhui_default_tongzhi_path_keeps_16_year_floor():
    host = MilitaryRegressionHost()
    official = add_official(
        host, (DUZHUI_PROVINCES[0], POST_DUZHIHUISHI, 0),
        service=16, ability=4,
    )

    assert host._best_duzhui_for_tongzhi() is official


def test_fixed_seed_real_military_year_end_keeps_left_dudu_floor():
    host = MilitaryRegressionHost()
    random.seed(17)
    host.init_military()
    host.gamemin_military()

    assert all(host.military_posts[key] is not None for key in military_seat_keys())
    for key in military_seat_keys():
        official = host.get_military_post_official(*key)
        assert host.year - official.entry_year >= host._min_career_before_military_post(
            official.post
        )
