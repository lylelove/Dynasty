"""A28b: make the smoke-test contracts reject the audited false positives.

All helper functions are compiled from test_run.py without importing its
top-level Qt/long-simulation CLI. Domain fixtures use the real mixins/models;
negative controls are deliberately marked as synthetic corrupt snapshots.
"""
import ast
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from dynasty.mixins.court import CourtMixin, POST_SHOUFU, SIX_MINISTRIES
from dynasty.mixins.local_gov import LocalGovMixin, POST_ZHIFU
from dynasty.mixins.party import PartyMixin
from dynasty.models import LocalOfficial, Minister, Party


SMOKE_PATH = Path(__file__).resolve().parents[1] / "test_run.py"
HELPER_NAMES = {
    "assert_transfer_identity_contract", "assert_career_tail_contract",
    "assert_scholar_qualification_contract", "assert_jue_founder_distribution",
    "assert_jue_expense_delta", "assert_military_jue_fiscal_contract",
    "assert_military_jue_lineage", "assert_no_criminal_gifts",
    "build_party_chart_if_available",
}


def smoke_helpers():
    tree = ast.parse(SMOKE_PATH.read_text(encoding="utf-8"))
    nodes = [node for node in tree.body if (
        isinstance(node, ast.FunctionDef) and node.name in HELPER_NAMES
        or isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name)
                and target.id == "TRANSFER_IDENTITY_FIELDS" for target in node.targets)
    )]
    assert {node.name for node in nodes if isinstance(node, ast.FunctionDef)} == HELPER_NAMES
    namespace = {"math": __import__("math")}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SMOKE_PATH), "exec"),
         namespace)
    return SimpleNamespace(**{name: namespace[name] for name in HELPER_NAMES})


def legacy_scholar_guard(scholar, year):
    """The former smoke predicates: +1 year for waiting and note-only after appointment."""
    if scholar.status == "候铨":
        assert scholar.is_alive
        assert year - scholar.birth_year <= 56
    if scholar.status == "释褐":
        assert scholar.appoint_note


def qualification_host(scholar, year=100):
    holder = SimpleNamespace(id=2002, person_ids={scholar.id, 2002})
    return SimpleNamespace(
        year=year, resolve_official_anywhere=lambda _pid: holder,
        post_history={"翰林院": [{"mid": holder.id, "start_year": year}]},
        local_post_history={},
    )


def legacy_party_shape_guard(party, members, events):
    """The former structural-only cleanup checks, intentionally incomplete."""
    if party.disbanded:
        assert party.disbanded_year is not None
    assert party.power == 0
    assert all(member.party_id is None for member in members)
    assert party.leader_history[-1]["end_year"] is not None
    assert events


class PartyContractHost(PartyMixin, CourtMixin, LocalGovMixin):
    def era_time_now(self):
        return f"测试{self.year}年"


def party_fixture():
    game = PartyContractHost()
    game.year = 25
    game.emperor, game.emperor_zunhao, game.emperor_id = "测试君", "", 1
    game.party_events, game.event_happened = [], []
    game.ministers, game.local_officials = [], []
    party = Party(1, "洛党", "测试", 12)
    game.parties = [party]
    party.eunuch_allied, party.eunuch_allied_year, party.eunuch_patron_id = True, 24, 801
    minister = Minister(101, "朝臣甲", -30, -5, POST_SHOUFU)
    local = LocalOfficial(201, "地方乙", -25, 0, POST_ZHIFU, "浙江", "杭州府")
    minister.party_id = local.party_id = party.id
    game.ministers.append(minister)
    game.local_officials.append(local)
    game.court_posts = {POST_SHOUFU: minister.id}
    game.post_history = {POST_SHOUFU: []}
    game.local_posts = {("浙江", POST_ZHIFU, "杭州府"): local.id}
    game.local_post_history = {("浙江", POST_ZHIFU, "杭州府"): []}
    game._open_post_term(minister, POST_SHOUFU, start_year=20)
    game._open_local_term(local, "浙江", POST_ZHIFU, "杭州府", start_year=20)
    party.founder_name = minister.name
    party.leader_id = minister.id
    party.leader_history = [{
        "mid": minister.id, "name": minister.name, "post": POST_SHOUFU,
        "start_year": party.founded_year, "end_year": None, "end_reason": "",
    }]
    party.power = 2
    return game, party, minister, local


def assert_party_purge_effects(game, party, before):
    for post, mid in before["court"].items():
        assert game.court_posts[post] is None
        term = game.post_history[post][-1]
        assert (term["mid"], term["end_year"], term["exit"]) == (mid, game.year, "劾罢")
    for key, oid in before["local"].items():
        assert game.local_posts[key] is None
        term = game.local_post_history[key][-1]
        assert (term["mid"], term["end_year"], term["exit"]) == (oid, game.year, "劾罢")
    assert party.disbanded and party.disbanded_year == game.year and party.power == 0
    assert all(member.retired and member.party_id is None
               for member in game.ministers + game.local_officials)


def test_t1_punitive_action_is_snapshotted_and_checked_without_post_action_cleanup():
    game, party, minister, local = party_fixture()
    before = {
        "court": dict(game.court_posts), "local": dict(game.local_posts),
        "court_terms": deepcopy(game.post_history),
        "local_terms": deepcopy(game.local_post_history),
        "leader": deepcopy(party.leader_history),
        "patron_id": party.eunuch_patron_id,
    }
    assert before["court"][POST_SHOUFU] == minister.id
    assert before["local"][("浙江", POST_ZHIFU, "杭州府")] == local.id

    # One real action; no follow-up power recomputation or disband maintenance.
    game._party_punitive_dissolve(party, "新君清算洛党，尽逐其党。")

    assert_party_purge_effects(game, party, before)
    assert game.post_history[POST_SHOUFU][:-1] == before["court_terms"][POST_SHOUFU][:-1]
    key = ("浙江", POST_ZHIFU, "杭州府")
    assert game.local_post_history[key][:-1] == before["local_terms"][key][:-1]
    assert party.leader_history[:-1] == before["leader"][:-1]
    assert party.eunuch_patron_id == before["patron_id"]
    assert game.party_events[-1]["people"] == []  # Dissolution text is not a person ledger.


def test_t1_legacy_party_shape_accepts_open_office_terms_but_specific_contract_rejects():
    game, party, minister, local = party_fixture()
    before = {"court": dict(game.court_posts), "local": dict(game.local_posts)}
    # Synthetic corrupt cleanup: mimic the old structural result but leave both
    # real seats and their open terms untouched.
    minister.party_id = local.party_id = None
    party.disbanded, party.disbanded_year, party.power = True, game.year, 0
    party.leader_history[-1]["end_year"] = game.year
    legacy_party_shape_guard(party, [minister, local], [{"event": "洛党散"}])
    with pytest.raises(AssertionError):
        assert_party_purge_effects(game, party, before)


def test_t2_transfer_snapshot_rejects_lost_lifetime_fields():
    helpers = smoke_helpers()
    expected = {"personality": ["耿直"], "zi": "子厚",
                "nickname": "张青天", "hao": "澹园居士"}
    target = SimpleNamespace(**deepcopy(expected))
    helpers.assert_transfer_identity_contract(expected, target)
    target.id, target.entry_year, target.exam_origin = 1002, 45, "甲子科二甲第五名"
    target.origin, target.junior_terms = "浙江", [{"post": "主事", "start_year": 45,
                                                     "end_year": 60}]
    old_scholar = SimpleNamespace(id=1001, exam_year=45, origin="浙江")
    # These prior transfer guards do not inspect any of the four lifetime fields.
    assert target is not None and target.id != old_scholar.id
    assert target.entry_year == old_scholar.exam_year and target.exam_origin
    assert target.junior_terms and target.origin == old_scholar.origin
    target.zi = "新字"
    with pytest.raises(AssertionError, match="zi"):
        helpers.assert_transfer_identity_contract(expected, target)


def test_t2_real_court_local_converters_preserve_all_four_identity_fields():
    helpers = smoke_helpers()

    class TransferHost(CourtMixin, LocalGovMixin):
        pass

    game = TransferHost()
    game.year, game.next_official_id = 40, 1002
    source = LocalOfficial(1001, "转任官", 0, 20, POST_ZHIFU, "浙江", "杭州府")
    source.personality = ["耿直", "简静"]
    source.zi, source.nickname, source.hao = "子厚", "张青天", "澹园居士"
    expected = {field: deepcopy(getattr(source, field)) for field in (
        "personality", "zi", "nickname", "hao")}

    minister = game._local_to_minister(source, POST_SHOUFU)
    helpers.assert_transfer_identity_contract(expected, minister)
    local = game._minister_to_local(minister, POST_ZHIFU, "江西", "南昌府")
    helpers.assert_transfer_identity_contract(expected, local)


@pytest.mark.parametrize("terms,allowed_gaps", [
    ([{"start_year": 45, "end_year": 48, "exit": "升迁"},
      {"start_year": 48, "end_year": 54, "exit": "升迁"},
      {"start_year": 54, "end_year": 60, "exit": "升迁"}], ()),
    ([{"start_year": 45, "end_year": 48, "exit": "升迁"},
      {"start_year": 48, "end_year": 54, "exit": "升迁"},
      {"start_year": 59, "end_year": 60, "exit": "升迁"}], ()),
])
def test_t2_career_tail_allows_complete_chain_and_rejects_final_year_hole(
        terms, allowed_gaps):
    helpers = smoke_helpers()
    if terms[-1]["start_year"] == 59:
        # Former predicates all passed: nonempty, end>=start, no open initial term.
        assert terms and all(r["end_year"] >= r["start_year"] for r in terms)
        assert terms[0]["start_year"] >= 45
        assert all(r["end_year"] is not None for r in terms)
        with pytest.raises(AssertionError, match="空洞|尾段"):
            helpers.assert_career_tail_contract(terms, 45, 60, allowed_gaps)
    else:
        helpers.assert_career_tail_contract(terms, 45, 60, allowed_gaps)


def test_t2_explicit_illness_gap_is_allowed_but_not_a_generic_hole():
    helpers = smoke_helpers()
    terms = [
        {"start_year": 45, "end_year": 48, "exit": "升迁"},
        {"start_year": 48, "end_year": 62, "exit": "病免"},
        {"start_year": 67, "end_year": 70, "exit": "升迁"},
    ]
    helpers.assert_career_tail_contract(terms, 45, 70, [(62, 67, "病免")])
    with pytest.raises(AssertionError, match="空洞"):
        helpers.assert_career_tail_contract(terms, 45, 70, ())


@pytest.mark.parametrize("status,age,death_age,appoint_note", [
    ("候铨", 56, 80, ""), ("候铨", 50, 50, ""),
    ("释褐", 56, 80, "擢翰林"), ("释褐", 50, 50, "擢翰林"),
])
def test_t3_legacy_age_or_note_guard_accepts_unqualified_scholar(
        status, age, death_age, appoint_note):
    helpers = smoke_helpers()
    scholar = SimpleNamespace(
        id=1001, status=status, is_alive=True, name="测试进士",
        birth_year=100 - age, age=age,
        death_age=death_age, appoint_note=appoint_note,
    )
    legacy_scholar_guard(scholar, 100)
    if status == "候铨":
        assert scholar.age == 56 or scholar.age == scholar.death_age
    with pytest.raises(AssertionError):
        helpers.assert_scholar_qualification_contract(
            qualification_host(scholar), [scholar], "候铨", "释褐",
            "老于候选", "卒", 55,
        )


def test_t3_legal_age_and_death_boundary_snapshots_remain_accepted():
    helpers = smoke_helpers()
    waiting = SimpleNamespace(id=1000, status="候铨", is_alive=True,
                              name="候铨甲", birth_year=45,
                              age=55, death_age=80)
    appointed = SimpleNamespace(id=1001, status="释褐", is_alive=True,
                                 birth_year=45, name="释褐乙",
                                 age=50, death_age=80)
    helpers.assert_scholar_qualification_contract(
        qualification_host(appointed), [waiting, appointed], "候铨", "释褐",
        "老于候选", "卒", 55,
    )


def test_t4_twelve_founder_entries_do_not_prove_rank_distribution():
    helpers = smoke_helpers()
    wrong = ([{"rank": 1}] * 4) + ([{"rank": 2}] * 4) + ([{"rank": 3}] * 4)
    assert len(wrong) == 12  # Former opening-count-only assertion passes.
    with pytest.raises(AssertionError, match="分布"):
        helpers.assert_jue_founder_distribution(wrong, {1: 3, 2: 5, 3: 4})


def test_t4_minimal_fiscal_difference_rejects_omitted_jue_stipend():
    helpers = smoke_helpers()
    expected_stipend = 21.2
    correct_total, no_jue_total = 184.0, 162.8
    assert correct_total >= expected_stipend
    assert no_jue_total >= expected_stipend  # Former lower-bound assertion also passes.
    helpers.assert_jue_expense_delta(correct_total, no_jue_total, expected_stipend)
    with pytest.raises(AssertionError, match="差额"):
        helpers.assert_jue_expense_delta(no_jue_total, no_jue_total, expected_stipend)


def test_t4_fiscal_oracle_uses_real_accounting_with_only_jue_rank_removed():
    from dynasty.mixins.finance import FinanceMixin
    from dynasty.mixins.military import MilitaryMixin, military_seat_keys
    from dynasty.mixins.nobility import JUE_BO, JUE_STIPEND_BY_RANK, NobilityMixin
    from dynasty.models import MilitaryOfficial

    class FiscalHost(MilitaryMixin, NobilityMixin, FinanceMixin):
        def emperor_traits(self):
            return []

    game = FiscalHost()
    game.year, game.people = 100, []
    game.ministers, game.local_officials = [], []
    game.military_posts = dict.fromkeys(military_seat_keys())
    game.military_officials = []
    game._war_cost_this_year = 0.0
    for index, rank in enumerate((JUE_BO, JUE_BO, 2, 1), start=1):
        official = MilitaryOfficial(index, f"武臣{index}", 0, 0, "", "")
        official.jue_rank = rank
        game.military_officials.append(official)
    stipend = sum(JUE_STIPEND_BY_RANK[official.jue_rank]
                  for official in game.military_officials)
    helpers = smoke_helpers()
    helpers.assert_military_jue_fiscal_contract(game, stipend)
    assert sum(official.jue_rank != 0 for official in game.military_officials) == 4


def test_t4_synthetic_crime_gift_passes_suffix_check_but_new_guard_rejects():
    helpers = smoke_helpers()
    official = SimpleNamespace(id=1, zengguan="少保")
    host = SimpleNamespace(
        ministers=[], local_officials=[], military_officials=[official],
        post_history={}, local_post_history={},
        military_post_history={("锦衣卫", "指挥使", 0): [
            {"mid": 1, "name": "罪臣", "exit": "伏诛"},
        ]},
    )
    assert "全衔赠少保".endswith(f"赠{official.zengguan}")
    with pytest.raises(AssertionError, match="不得赠官"):
        helpers.assert_no_criminal_gifts(host)


def test_t5_empty_party_chart_has_a_guard_and_legacy_index_would_fail():
    helpers = smoke_helpers()
    window = SimpleNamespace(parties=[], party_events=[])
    with pytest.raises(IndexError):
        _ = window.parties[0]
    assert helpers.build_party_chart_if_available(
        window, lambda *args, **kwargs: pytest.fail("no-party chart must not be built")
    ) is None


def test_t1_real_punitive_party_cleanup_closes_every_captured_office_once():
    game, party, minister, local = party_fixture()
    before = {
        "court": dict(game.court_posts), "local": dict(game.local_posts),
        "court_history": deepcopy(game.post_history),
        "local_history": deepcopy(game.local_post_history),
    }
    game._party_punitive_dissolve(party, "新君清算洛党，尽逐其党。")
    assert_party_purge_effects(game, party, before)
    for post in before["court"]:
        assert len(game.post_history[post]) == len(before["court_history"][post])
    for key in before["local"]:
        assert len(game.local_post_history[key]) == len(before["local_history"][key])
    assert game.post_history[POST_SHOUFU][-1]["mid"] == minister.id
    assert game.local_post_history[("浙江", POST_ZHIFU, "杭州府")][-1]["mid"] == local.id
