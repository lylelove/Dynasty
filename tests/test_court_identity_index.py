"""短生命周期朝廷身份/席位索引的等价性契约。"""

import random

from dynasty.mixins.court import CourtMixin
from dynasty.models import Minister


class CourtIndexFixture(CourtMixin):
    def __init__(self):
        self.year = 20
        self.ministers = []
        self.court_posts = {}


def minister(mid, post, person_ids=None):
    value = Minister(mid, f"测试朝臣{mid}", -30, 0, post)
    value.person_ids = set(person_ids or {mid})
    return value


def test_index_preserves_duplicate_id_and_identity_cross_check():
    game = CourtIndexFixture()
    first = minister(10, "甲", {10, 99})
    duplicate = minister(10, "乙", {10, 88})
    other = minister(11, "丙")
    game.ministers = [first, duplicate, other]
    game.court_posts = {"甲": 10, "乙": 11}

    game._court_lookup_begin()
    try:
        assert game.get_minister_by_id(10) is first
        assert game._court_person_has_other_seat(duplicate)
        assert not game._court_person_has_other_seat(first, excluding_post="甲")
        assert game._court_person_has_other_seat(first, excluding_post="乙")
    finally:
        game._court_lookup_end()


def test_new_transfer_dismissal_and_list_replacement_keep_index_current():
    game = CourtIndexFixture()
    original = minister(1, "甲", {1, 7})
    other = minister(2, "乙")
    game.ministers = [original, other]
    game.court_posts = {"甲": 1, "乙": 2}

    game._court_lookup_begin()
    try:
        # New appointment: append/register without changing list order.
        newcomer = minister(3, "丙")
        game.ministers.append(newcomer)
        game._court_lookup_register_minister(newcomer)
        game.court_posts["丙"] = newcomer.id
        game._court_lookup_set_post("丙", newcomer.id)
        assert game.get_minister_by_id(3) is newcomer
        assert game._court_person_has_other_seat(newcomer)

        # Transfer: clear the old seat before occupying the new one.
        game.court_posts["甲"] = None
        game._court_lookup_set_post("甲", None)
        game.court_posts["丁"] = original.id
        game._court_lookup_set_post("丁", original.id)
        assert not game._court_person_has_other_seat(original, excluding_post="丁")

        # Dismissal releases every identity in the person's identity ledger.
        game.court_posts["丁"] = None
        game._court_lookup_set_post("丁", None)
        assert not game._court_person_has_other_seat(original)

        # A replaced minister list is detected and rebuilt, rather than using
        # an index pointing at the prior list/object graph.
        replacement = minister(4, "戊", {4, 7})
        game.ministers = [replacement]
        game.court_posts = {"戊": replacement.id}
        assert game.get_minister_by_id(4) is replacement
        assert game.get_minister_by_id(1) is None
        assert not game._court_person_has_other_seat(replacement, excluding_post="戊")
    finally:
        game._court_lookup_end()


def test_index_is_not_persisted_after_vacancy_lookup_lifecycle():
    game = CourtIndexFixture()
    game.ministers = [minister(1, "甲")]
    game.court_posts = {"甲": 1}
    game._court_lookup_begin()
    game._court_lookup_end()

    assert not any(name.startswith("_court_active_") for name in game.__dict__)
