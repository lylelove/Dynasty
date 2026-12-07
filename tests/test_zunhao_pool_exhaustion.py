"""A09-03: bounded尊号候选耗尽仍须避开旧号。

The large fixture uses the production resource pools and a deliberately filled
ledger.  It is an exhaustion boundary, not a claim about a natural reign
length.  Persistence is exercised with the real JSON encoder/decoder; no save
file is written outside pytest's temporary directory.
"""
import json
import random

import pytest

from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.naming import NamingMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class ZunhaoGame(PersistenceMixin, GameStateMixin, ResourcesMixin,
                 NamingMixin, HaremMixin):
    """Non-Qt shell retaining the real state, resource, naming, and save code."""

    def __init__(self):
        self.init_game_state()


def merit_fragments(game):
    return list(dict.fromkeys(
        fragment
        for theme in game.zunhao_merit_themes
        for fragment in game.zunhao_theme_pools[theme]
    ))


def full_name(fragments):
    return "".join(fragments) + "皇帝"


def exhausted_two_and_three_segment_ledger(game):
    """Fill exactly every legal initial two/three-segment combination."""
    merit = merit_fragments(game)
    used = []
    for first in game.zunhao_theme_pools["tianming"]:
        for second in merit:
            used.append(full_name([first, second]))
            for third in merit:
                if third != first and third != second:
                    used.append(full_name([first, second, third]))
    return used


def assert_legal_initial_zunhao(game, name):
    fragments = game.emperor_zunhao_frags
    merit = set(merit_fragments(game))
    assert 2 <= len(fragments) <= game.ZUNHAO_MAX_SEGMENTS
    assert fragments[0] in game.zunhao_theme_pools["tianming"]
    assert all(fragment in merit for fragment in fragments[1:])
    assert len(fragments) == len(set(fragments))
    assert name == full_name(fragments)
    assert name.endswith("皇帝")


def test_exhaustion_finds_two_consecutive_unused_four_segment_names():
    game = ZunhaoGame()
    game.used_zunhao = exhausted_two_and_three_segment_ledger(game)
    # Retain a legacy duplicate exactly as an old save might contain it.
    game.used_zunhao.extend(["应天光宅皇帝", "应天光宅皇帝"])
    before = list(game.used_zunhao)

    random.seed(20261201)
    first = game.generate_zunhao()
    second = game.generate_zunhao()

    assert first == "应天至道体道弘道皇帝"
    assert second == "应天至道体道显道皇帝"
    assert first not in before and second not in before
    assert first != second
    assert game.used_zunhao[:len(before)] == before
    assert game.used_zunhao.count("应天光宅皇帝") == 2
    assert game.used_zunhao[-2:] == [first, second]
    assert_legal_initial_zunhao(game, second)


def test_exhaustion_continues_after_real_json_roundtrip(tmp_path):
    source = ZunhaoGame()
    source.used_zunhao = exhausted_two_and_three_segment_ledger(source)
    random.seed(20261201)
    first = source.generate_zunhao()

    payload = json.loads(json.dumps(source.build_save_payload(), ensure_ascii=False))
    path = tmp_path / "zunhao-exhaustion.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    restored = ZunhaoGame()
    restored.load_game_from_path(path)
    second = restored.generate_zunhao()

    assert first == "应天至道体道弘道皇帝"
    assert second == "应天至道体道显道皇帝"
    assert restored.used_zunhao[-2:] == [first, second]
    assert restored.used_zunhao.count(first) == 1
    assert_legal_initial_zunhao(restored, second)


def test_true_finite_exhaustion_fails_before_registering_an_invalid_value():
    game = ZunhaoGame()
    game.zunhao_theme_pools = {"tianming": ["天"], "daoyun": ["道"]}
    game.zunhao_merit_themes = ("daoyun",)
    game.used_zunhao = ["天道皇帝"]
    before = list(game.used_zunhao)

    with pytest.raises(RuntimeError, match="all legal emperor honorifics"):
        game.generate_zunhao()

    assert game.used_zunhao == before
    assert game.emperor_zunhao_frags == []


def legacy_generate_zunhao(game):
    """The pre-fix random path, used only to define a small-file oracle."""
    fragments = None
    for _ in range(80):
        first = game._zunhao_pick_fragment(("tianming",))
        merit_theme = random.choice(game.zunhao_merit_themes)
        second = game._zunhao_pick_fragment((merit_theme,), exclude=(first,))
        if not first or not second:
            break
        fragments = [first, second]
        if full_name(fragments) not in game.used_zunhao:
            break
    else:
        fragments = None

    if fragments is None or full_name(fragments) in game.used_zunhao:
        for _ in range(80):
            first = game._zunhao_pick_fragment(("tianming",))
            second = game._zunhao_pick_fragment(
                game.zunhao_merit_themes, exclude=(first,)
            )
            third = game._zunhao_pick_fragment(
                game.zunhao_merit_themes, exclude=(first, second)
            )
            if not (first and second and third):
                break
            fragments = [first, second, third]
            if full_name(fragments) not in game.used_zunhao:
                break
        else:
            fragments = None

    if fragments is None or full_name(fragments) in game.used_zunhao:
        pytest.fail("small-file oracle unexpectedly reached the old fallback")
    game.emperor_zunhao_frags = fragments
    game.zunhao_last_add_year = getattr(game, "year", 0)
    name = full_name(fragments)
    game.used_zunhao.append(name)
    return name


def test_normal_small_file_preserves_legacy_result_and_rng():
    expected_game = ZunhaoGame()
    actual_game = ZunhaoGame()
    expected_game.used_zunhao = ["应天神武皇帝"]
    actual_game.used_zunhao = ["应天神武皇帝"]

    random.seed(20261201)
    expected = legacy_generate_zunhao(expected_game)
    expected_state = random.getstate()
    random.seed(20261201)
    actual = actual_game.generate_zunhao()

    assert actual == expected
    assert actual_game.emperor_zunhao_frags == expected_game.emperor_zunhao_frags
    assert actual_game.used_zunhao == expected_game.used_zunhao
    assert random.getstate() == expected_state
    assert_legal_initial_zunhao(actual_game, actual)


def test_normal_three_segment_fallback_preserves_legacy_rng():
    expected_game = ZunhaoGame()
    actual_game = ZunhaoGame()
    random.seed(20261201)
    used = []
    for _ in range(80):
        first = expected_game._zunhao_pick_fragment(("tianming",))
        merit_theme = random.choice(expected_game.zunhao_merit_themes)
        second = expected_game._zunhao_pick_fragment(
            (merit_theme,), exclude=(first,)
        )
        used.append(full_name([first, second]))
    expected_game.used_zunhao = list(used)
    actual_game.used_zunhao = list(used)

    random.seed(20261201)
    expected = legacy_generate_zunhao(expected_game)
    expected_state = random.getstate()
    random.seed(20261201)
    actual = actual_game.generate_zunhao()

    assert len(expected_game.emperor_zunhao_frags) == 3
    assert actual == expected
    assert actual_game.emperor_zunhao_frags == expected_game.emperor_zunhao_frags
    assert actual_game.used_zunhao == expected_game.used_zunhao
    assert random.getstate() == expected_state
    assert_legal_initial_zunhao(actual_game, actual)
