"""年度地方官 ID 索引的等价性与生命周期约束。"""

import pytest

from dynasty.mixins.local_gov import LocalGovMixin


class Official:
    def __init__(self, oid):
        self.id = oid


class CountingList(list):
    def __init__(self, values=()):
        super().__init__(values)
        self.iterations = 0

    def __iter__(self):
        self.iterations += 1
        return super().__iter__()


class LocalGovFixture(LocalGovMixin):
    def __init__(self, officials):
        self.local_officials = officials
        self.local_posts = {("山东", "知府", "济南府"): 1}

    def _local_gov_aging_and_exit(self):
        pass

    def _local_gov_term_reassign(self):
        pass

    def _pending_court_pool_maintenance(self):
        pass

    def _local_gov_offstage_deaths(self):
        pass

    def _local_gov_fill_vacancies(self):
        pass

    def _local_gov_merit(self):
        pass

    def _local_gov_events(self):
        pass


def test_index_keeps_first_duplicate_and_none_or_missing_results():
    first, duplicate = Official(7), Official(7)
    game = LocalGovFixture(CountingList([first, duplicate]))

    assert game.get_official_by_id(7) is first
    game._local_official_lookup_begin()
    try:
        assert game.get_official_by_id(None) is None
        assert game.get_official_by_id(7) is first
        assert game.get_official_by_id(999) is None
        assert game.get_official_by_id([]) is None
    finally:
        game._local_official_lookup_end()


def test_repeated_lookup_avoids_scanning_and_append_rebuild_keeps_first_match():
    first, duplicate = Official(7), Official(7)
    officials = CountingList([first, duplicate])
    game = LocalGovFixture(officials)

    game._local_official_lookup_begin()
    try:
        assert officials.iterations == 1
        for _ in range(20):
            assert game.get_official_by_id(7) is first
        assert officials.iterations == 1

        newcomer = Official(8)
        officials.append(newcomer)
        assert game.get_official_by_id(8) is newcomer
        assert officials.iterations == 2

        # A newly appended duplicate must not replace the original first match.
        officials.append(Official(7))
        assert game.get_official_by_id(7) is first
        assert officials.iterations == 3
    finally:
        game._local_official_lookup_end()


def test_replaced_list_rebuilds_and_end_discards_the_temporary_index():
    old = Official(1)
    game = LocalGovFixture(CountingList([old]))
    game._local_official_lookup_begin()
    assert game.get_official_by_id(1) is old

    replacement = Official(2)
    game.local_officials = CountingList([replacement])
    assert game.get_official_by_id(2) is replacement
    assert game.get_official_by_id(1) is None
    game._local_official_lookup_end()
    assert "_local_official_lookup_state" not in game.__dict__

    later = Official(3)
    game.local_officials.append(later)
    assert game.get_official_by_id(3) is later


def test_annual_flow_cleans_index_on_success_and_exception():
    game = LocalGovFixture([Official(1)])
    game.gamemin_local_gov()
    assert "_local_official_lookup_state" not in game.__dict__

    def fail():
        raise RuntimeError("test failure")

    game._local_gov_aging_and_exit = fail
    with pytest.raises(RuntimeError, match="test failure"):
        game.gamemin_local_gov()
    assert "_local_official_lookup_state" not in game.__dict__


def test_empty_local_posts_do_not_create_temporary_index():
    game = LocalGovFixture([])
    game.local_posts = {}
    game.gamemin_local_gov()
    assert "_local_official_lookup_state" not in game.__dict__
