"""Regression coverage for expanded Ming official prose variants."""
import random
import re

import pytest

from dynasty import flavor as fl


def force_each_choice(monkeypatch, function, args, kwargs, required):
    calls = []

    def choosing(*variants):
        calls.append(len(variants))
        return variants[(len(calls) - 1) % len(variants)]

    monkeypatch.setattr(fl, "pick", choosing)
    for _ in range(20):
        text = function(*args, **kwargs)
        assert isinstance(text, str) and text
        assert not re.search(r"\{[^{}]+\}", text), text
        assert all(identity in text for identity in required), text
    assert len(set(calls)) == 1
    assert calls[0] >= 4


@pytest.mark.parametrize("function,args,kwargs,required", [
    (fl.shoufu_appoint_text, ("阁臣·甲",), {}, ("阁臣·甲",)),
    (fl.shoufu_die_text, ("阁臣·乙", "，赐祭葬", "文肃"), {}, ("阁臣·乙", "文肃")),
    (fl.shoufu_sudden_text, ("阁臣·丙", "，赐祭葬", "文忠"), {}, ("阁臣·丙", "文忠")),
    (fl.local_official_die_text, ("浙江巡抚", "地方官·甲", "，赐祭葬"), {}, ("浙江巡抚", "地方官·甲")),
    (fl.local_official_retire_text, ("浙江巡抚", "地方官·甲"), {}, ("浙江巡抚", "地方官·甲")),
    (fl.local_minbian_text, ("浙江", "巡抚·乙"), {}, ("浙江", "巡抚·乙")),
    (fl.exam_session_text, ("万历三年", "礼部尚书·甲", 217, "状元·乙", "榜眼·丙", "探花·丁"),
     {}, ("万历三年", "礼部尚书·甲", "217", "状元·乙", "榜眼·丙", "探花·丁")),
    (fl.party_attack_win_text, ("东林党", "吏部尚书", "官员·甲", "齐楚党"), {},
     ("东林党", "吏部尚书", "官员·甲", "齐楚党")),
    (fl.party_attack_fail_text, ("东林党", "吏部尚书", "官员·甲"), {},
     ("东林党", "吏部尚书", "官员·甲")),
    (fl.party_jingcha_clear_text, ("都御史·甲、给事中·乙",), {},
     ("都御史·甲", "给事中·乙")),
    (fl.party_jingcha_strife_text, ("齐楚党", "都御史·甲、给事中·乙"), {},
     ("齐楚党", "都御史·甲", "给事中·乙")),
])
def test_expanded_official_prose_keeps_context_and_formats(
        monkeypatch, function, args, kwargs, required):
    force_each_choice(monkeypatch, function, args, kwargs, required)


KAO_BRANCHES = [
    (fl.KAO_MILITARY_TOP, (8,), {"military": True}),
    (fl.KAO_YINZHI, (6,), {"personality": ["阴鸷"]}),
    (fl.KAO_GENGZHI, (5,), {"personality": ["耿直"]}),
    (fl.KAO_ABILITY_TOP_BAD, (8, 5, 2), {}),
    (fl.KAO_ABILITY_TOP, (8,), {}),
    (fl.KAO_AMBITIOUS, (6, 8), {}),
    (fl.KAO_INTEGRITY_TOP, (5, 5, 8), {}),
    (fl.KAO_ABILITY_MID, (6,), {}),
    (fl.KAO_INTEGRITY_LOW, (3, 5, 2), {}),
    (fl.KAO_STEADY, (4,), {}),
    (fl.KAO_PLAIN, (2,), {}),
]


@pytest.mark.parametrize("pool,args,kwargs", KAO_BRANCHES)
def test_all_appraisal_variants_are_reachable_and_rng_isolated(
        monkeypatch, pool, args, kwargs):
    class ChosenVariant:
        def __init__(self, selected):
            self.selected = selected

        def choice(self, choices):
            assert choices is pool
            return choices[self.selected]

    for index, expected in enumerate(pool):
        monkeypatch.setattr(fl, "_display_random", ChosenVariant(index))
        random.seed(86201)
        before = random.getstate()
        text = fl.person_kao(*args, **kwargs)
        assert text == expected
        assert not re.search(r"\{[^{}]+\}", text), text
        assert random.getstate() == before


@pytest.mark.parametrize("name", ["民力", "吏治", "军备", "财赋"])
@pytest.mark.parametrize("value,band", [(80, "殷"), (60, "平"), (40, "耗"), (20, "敝")])
def test_dimension_variants_are_all_reachable_and_format_cleanly(
        monkeypatch, name, value, band):
    pool = fl.DIM_COMMENT_POOLS[name][band]
    assert pool and all(isinstance(x, str) and x.strip() for x in pool)
    assert all(not re.search(r"\{[^{}]+\}", x) for x in pool)
    class ChosenVariant:
        def __init__(self, index):
            self.index = index

        def choice(self, choices):
            assert choices is pool
            return choices[self.index]

    for index, expected in enumerate(pool):
        monkeypatch.setattr(fl, "_display_random", ChosenVariant(index))
        random.seed(86202)
        before = random.getstate()
        assert fl.dim_comment(name, value) == expected
        assert random.getstate() == before


@pytest.mark.parametrize("call", [
    lambda: fl.shoufu_die_text("", "", ""),
    lambda: fl.shoufu_sudden_text("阁臣", "", ""),
    lambda: fl.local_official_die_text("知府", "", ""),
    lambda: fl.local_official_retire_text("巡抚", ""),
    lambda: fl.local_minbian_text("", "巡抚"),
    lambda: fl.exam_session_text("", "", 0, "", "", ""),
    lambda: fl.party_attack_win_text("", "", "", ""),
    lambda: fl.party_attack_fail_text("", "", ""),
    lambda: fl.party_jingcha_clear_text(""),
    lambda: fl.party_jingcha_strife_text("", ""),
])
def test_empty_optional_values_leave_no_format_tokens(call):
    text = call()
    assert isinstance(text, str) and text
    assert not re.search(r"\{[^{}]+\}", text), text


def test_display_only_selection_does_not_consume_simulation_rng(monkeypatch):
    class FirstVariant:
        def choice(self, choices):
            return choices[0]

    monkeypatch.setattr(fl, "_display_random", FirstVariant())
    random.seed(2603)
    before = random.getstate()
    fl.person_kao(8)
    assert random.getstate() == before
