"""Real transfers, seats, identity aliases and party consumers without Qt.

Only event sinks and (in the target-consumer test) a selection threshold are
substituted. Constructors, RNG, converters, recall and term ledgers stay real.
"""
from copy import deepcopy
import random

import pytest

from dynasty.mixins.court import CourtMixin, SIX_MINISTRIES
from dynasty.mixins.local_gov import LocalGovMixin, POST_XUNFU
from dynasty.mixins.party import PartyMixin, official_power
from dynasty.models import LocalOfficial, Minister, Party


class TransferGovernment(PartyMixin, CourtMixin, LocalGovMixin):
    def __init__(self):
        self.year = 40
        self.next_official_id = 1001
        self.ministers = []
        self.local_officials = []
        self.court_posts = {}
        self.local_posts = {}
        self.post_history = {}
        self.local_post_history = {}
        self.parties = [Party(7, "洛党", "测试", 12)]
        self.events = []

    def _append_court_event(self, text):
        self.events.append(text)

    def _append_local_event(self, text):
        self.events.append(text)


@pytest.fixture(autouse=True)
def restore_random_state():
    state = random.getstate()
    random.seed(20261201)
    try:
        yield
    finally:
        random.setstate(state)


def seeded_identity(obj):
    obj.personality = ["耿直", "简静"]
    obj.zi = "子厚"
    obj.nickname = "张青天"
    obj.hao = "澹园居士"
    obj.party_id = 7
    obj.person_ids = {obj.id, 900}
    obj.ability = 8
    obj.age = 40 - obj.birth_year
    obj.death_age = 82
    obj.merit = 12
    obj.ambition = 7
    obj.integrity = 8
    obj.origin = "浙江"
    obj.exam_year = 20
    obj.exam_origin = "甲子科二甲第五名"
    obj.junior_terms = [{"post": "知县", "start_year": 20, "end_year": 32}]
    return obj


def local_fixture():
    game = TransferGovernment()
    source = seeded_identity(
        LocalOfficial(1000, "张居正", -2, 20, POST_XUNFU, "浙江")
    )
    game.local_officials = [source]
    game.local_posts[("浙江", POST_XUNFU, 0)] = source.id
    game._open_local_term(source, "浙江", POST_XUNFU, 0, start_year=32)
    return game, source


def minister_fixture():
    game = TransferGovernment()
    source = seeded_identity(Minister(1000, "徐阶", -2, 20, SIX_MINISTRIES[0]))
    game.ministers = [source]
    game.court_posts[source.post] = source.id
    game._open_post_term(source, source.post, start_year=32)
    return game, source


def identity_values(obj):
    fields = ("name", "birth_year", "entry_year", "ability", "death_age", "age",
              "death_year", "ambition", "integrity", "origin", "exam_year",
              "exam_origin", "junior_terms", "party_id", "personality", "zi",
              "nickname", "hao")
    return deepcopy({field: getattr(obj, field) for field in fields})


def assert_current(game, obj, aliases, expected):
    assert identity_values(obj) == expected
    assert obj.person_ids == set(aliases)
    for alias in aliases:
        assert game.resolve_official_anywhere(alias) is obj
    assert len(game.ministers + game.local_officials) == 1
    assert game.party_members(7, active_only=True) == [obj]
    game._party_update_leaders_and_power()
    assert game._party_buckets[7]["active"] == [obj]
    assert game.parties[0].power == official_power(obj)
    terms = [rec for hist in (game.post_history, game.local_post_history)
             for records in hist.values() for rec in records]
    assert [rec["mid"] for rec in terms if rec["end_year"] is None] == [obj.id]


def test_real_two_way_multihop_transfer_preserves_identity_seats_and_party():
    game, original = local_fixture()
    expected = identity_values(original)
    assert game._promote_local_to_court(SIX_MINISTRIES[0])
    minister = game.get_post_holder(SIX_MINISTRIES[0])
    assert_current(game, minister, {900, 1000, 1001}, expected)
    assert minister.personality is not original.personality
    assert game.local_posts[("浙江", POST_XUNFU, 0)] is None
    assert game.local_post_history[("浙江", POST_XUNFU, 0)][-1]["exit"] == "升迁"
    assert game.get_minister_by_local_official_id(original.id) is minister
    assert minister.merit == original.merit == 12

    game.year = 42
    game._remove_from_post(minister, minister.post, "外放")
    assert game._fill_vacancy_with_minister(POST_XUNFU, "江西", 0)
    local = game.get_post_official("江西", POST_XUNFU, 0)
    assert_current(game, local, {900, 1000, 1001, 1002}, expected)
    assert local.personality is not minister.personality
    assert game.court_posts[SIX_MINISTRIES[0]] is None
    assert game.post_history[SIX_MINISTRIES[0]][-1]["exit"] == "外放"
    assert game.get_local_official_by_minister_id(minister.id) is local
    assert not local.retired and local.merit == 0
    assert not hasattr(local, "disgraced")  # Keep the existing destination model.
    assert minister.retired and not minister.available_local

    game.year = 45
    assert game._promote_local_to_court(SIX_MINISTRIES[1])
    final = game.get_post_holder(SIX_MINISTRIES[1])
    assert_current(game, final, {900, 1000, 1001, 1002, 1003}, expected)
    assert game.get_minister_by_local_official_id(original.id) is final
    assert final.from_local_official_id == local.id
    assert local.promoted_to_court_id == final.id
    final.personality.append("宽厚")
    assert all(obj.personality == expected["personality"]
               for obj in (original, minister, local))
    assert len({id(obj.personality) for obj in (original, minister, local, final)}) == 4


def test_real_disgraced_transfer_keeps_existing_post_state_reset():
    game, source = minister_fixture()
    expected = identity_values(source)
    game._remove_from_post(source, source.post, "罢")
    assert source.disgraced and source.retired and source.available_local
    assert game._fill_vacancy_with_minister("知府", "浙江", "杭州府")
    local = game.get_post_official("浙江", "知府", "杭州府")
    assert_current(game, local, {900, 1000, 1001}, expected)
    assert not local.retired and local.merit == 0
    assert not hasattr(local, "disgraced")
    game.year = 42
    assert game._promote_local_to_court(SIX_MINISTRIES[0])
    final = game.get_post_holder(SIX_MINISTRIES[0])
    assert_current(game, final, {900, 1000, 1001, 1002}, expected)
    assert not final.retired and not final.disgraced
    assert final.recall_ready_year == 0 and not final.available_local


def test_real_illness_grants_hao_then_recall_and_transfer_keep_it():
    game, minister = minister_fixture()
    minister.hao = ""
    random.seed(1)  # Actual probability branch and actual roll_hao, no substitute.
    game._remove_from_post(minister, minister.post, "病免")
    hao = minister.hao
    assert hao
    assert minister.recall_ready_year == 45
    assert game.court_posts[minister.post] is None
    game.year = 44
    minister.age = 46
    assert not game._court_recall_mourner(SIX_MINISTRIES[0])
    game.year = 45
    minister.age = 47
    assert game._court_recall_mourner(SIX_MINISTRIES[0])
    assert game.get_post_holder(SIX_MINISTRIES[0]) is minister
    assert minister.hao == hao and not minister.retired
    expected = identity_values(minister)
    game.year = 46
    game._remove_from_post(minister, minister.post, "外放")
    assert game._fill_vacancy_with_minister("知府", "浙江", "杭州府")
    local = game.get_post_official("浙江", "知府", "杭州府")
    assert_current(game, local, {900, 1000, 1001}, expected)
    assert local.hao == hao
    game.year = 48
    assert game._promote_local_to_court(SIX_MINISTRIES[1])
    final = game.get_post_holder(SIX_MINISTRIES[1])
    assert_current(game, final, {900, 1000, 1001, 1002}, expected)
    assert final.hao == hao


@pytest.mark.parametrize("direction", ["up", "down"])
@pytest.mark.parametrize("mode", ["populated", "empty", "missing", "none", "invalid"])
def test_field_restore_keeps_empty_values_and_legacy_constructor_rng(direction, mode):
    game, source = local_fixture() if direction == "up" else minister_fixture()
    fields = ("personality", "zi", "nickname", "hao")
    if mode == "empty":
        source.personality = []
        source.zi = source.nickname = source.hao = ""
    elif mode == "missing":
        for field in fields:
            delattr(source, field)
    elif mode in ("none", "invalid"):
        for field in fields:
            setattr(source, field, None if mode == "none" else 42)
    before = deepcopy(vars(source))
    state = random.getstate()
    if direction == "up":
        defaults = Minister(game.next_official_id, source.name,
                            source.birth_year, source.entry_year, SIX_MINISTRIES[0])
    else:
        defaults = LocalOfficial(game.next_official_id, source.name,
                                 source.birth_year, source.entry_year,
                                 "知府", "浙江", "杭州府")
    expected_rng = random.getstate()
    random.setstate(state)
    if direction == "up":
        target = game._local_to_minister(source, SIX_MINISTRIES[0])
        before["promoted_to_court_id"] = target.id  # Existing reverse identity link.
    else:
        target = game._minister_to_local(source, "知府", "浙江", "杭州府")
    assert random.getstate() == expected_rng
    assert game.next_official_id == 1002
    assert vars(source) == before
    for field in fields:
        expected = getattr(source if mode in ("populated", "empty") else defaults, field)
        assert getattr(target, field) == expected
    if mode in ("populated", "empty"):
        assert target.personality is not source.personality


def test_real_party_target_weight_is_unchanged_after_roundtrip(monkeypatch):
    game, source = local_fixture()
    rival = Minister(2000, "另一朝臣", -2, 20, SIX_MINISTRIES[1])
    rival.personality = []
    # 0.52 picks the upright first person (5/9), not the ordinary first (4/8).
    with monkeypatch.context() as directed:
        directed.setattr(random, "random", lambda: 0.52)
        assert game._pick_target([(4, source.post, source), (4, rival.post, rival)])[1] is source
    assert game._promote_local_to_court(SIX_MINISTRIES[0])
    minister = game.get_post_holder(SIX_MINISTRIES[0])
    game.year = 42
    game._remove_from_post(minister, minister.post, "外放")
    assert game._fill_vacancy_with_minister(POST_XUNFU, "江西", 0)
    game.year = 45
    assert game._promote_local_to_court(SIX_MINISTRIES[0])
    final = game.get_post_holder(SIX_MINISTRIES[0])
    monkeypatch.setattr(random, "random", lambda: 0.52)
    assert game._pick_target([(4, final.post, final), (4, rival.post, rival)])[1] is final
    assert game.resolve_official_anywhere(source.id) is final
