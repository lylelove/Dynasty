"""A28c F1/F2: execute only the changed smoke AST, never test_run's CLI.

The production mixins run against real Person objects and fixed family/account
data, without a Qt app, simulation loop, project save, or screenshot.
"""
import ast
import math
from pathlib import Path
import random

import pytest

from dynasty.mixins.family import FamilyMixin
from dynasty.mixins.finance import FinanceMixin
from dynasty.mixins.succession import SuccessionMixin
from dynasty.models import Person


SMOKE_PATH = Path(__file__).resolve().parents[1] / "test_run.py"


def smoke_check(window, assignment):
    """Compile just a named assignment and its following assertion/if node."""
    tree = ast.parse(SMOKE_PATH.read_text(encoding="utf-8"))
    index = next(
        i for i, node in enumerate(tree.body)
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == assignment for t in node.targets)
    )
    nodes = tree.body[index:index + 2]
    assert isinstance(nodes[1], (ast.If, ast.Assert))
    code = compile(ast.Module(body=nodes, type_ignores=[]), str(SMOKE_PATH), "exec")
    exec(code, {"window": window, "math": math})


def old_assertion(source, **namespace):
    # Verbatim assertions from baseline b620cfe test_run.py:1027 and :1051.
    exec(compile(ast.parse(source), "<baseline-smoke-assertion>", "exec"), namespace)


@pytest.fixture(autouse=True)
def preserve_rng():
    state = random.getstate()
    yield
    random.setstate(state)


class Lineage(FamilyMixin, SuccessionMixin):
    def __init__(self, eldest_alive):
        emperor = Person(1, "帝", "M", -50, None, None, 1)
        eldest = Person(2, "嫡长子", "M", -25, 1, None, 2)
        younger = Person(3, "嫡次子", "M", -23, 1, None, 2)
        grandson = Person(4, "长支皇孙", "M", -3, 2, None, 3)
        common = Person(5, "庶长子", "M", -27, 1, None, 2)
        common_grandson = Person(6, "庶支皇孙", "M", -4, 5, None, 3)
        daughter = Person(7, "帝女", "F", -26, 1, None, 2)
        outsider = Person(8, "旁系宗室", "M", -30, None, None, 1)
        # Deliberately unsorted: di before non-di, then birth year, then id.
        emperor.children = [5, 7, 3, 2]
        eldest.children, common.children = [4], [6]
        eldest.is_diborn = younger.is_diborn = True
        eldest.is_alive = eldest_alive
        self.people = [emperor, eldest, younger, grandson, common,
                       common_grandson, daughter, outsider]
        self.rebuild_people_index()
        self.current_emperor_pid = 1
        self.next_emperor_pid = None
        self.ongame = False  # Suppress announcement only, not candidate selection.
        self.emperor_die = False


@pytest.mark.parametrize("eldest_alive,expected_id", [(True, 2), (False, 4)])
def test_fixed_di_line_and_representation_have_independent_expected_ids(eldest_alive, expected_id):
    game = Lineage(eldest_alive)
    assert [p.id for p in game.get_sons_by_birth(game.people_by_id[1], False)] == [2, 3, 5]
    # The literal ID is the oracle, not another call to find_heir_of_line.
    game.update_crown_prince()
    assert game.next_emperor_pid == expected_id
    smoke_check(game, "emp_person")


def test_old_heir_assertion_rejects_real_non_di_grandson_but_new_accepts():
    game = Lineage(False)
    game.update_crown_prince()
    assert game.next_emperor_pid == 4
    heir = game.get_person_by_id(4)
    assert not heir.is_diborn
    assert [p.id for p in game.get_sons_by_birth(game.get_person_by_id(1))
            if p.is_diborn] == [3]
    with pytest.raises(AssertionError, match="有嫡子在"):
        old_assertion('assert heir.is_diborn, "有嫡子在，储君应为嫡出"', heir=heir)
    smoke_check(game, "emp_person")


@pytest.mark.parametrize("candidate_id", [5, 6, 7, 8, 999])
def test_smoke_rejects_common_branch_daughter_collateral_and_missing_heir(candidate_id):
    game = Lineage(False)
    game.next_emperor_pid = candidate_id
    with pytest.raises(AssertionError):
        smoke_check(game, "emp_person")


def test_smoke_rejects_dead_heir_and_representation_over_living_father():
    game = Lineage(False)
    game.next_emperor_pid = 2
    with pytest.raises(AssertionError, match="在世男系"):
        smoke_check(game, "emp_person")
    game.get_person_by_id(2).is_alive = True
    game.next_emperor_pid = 4
    with pytest.raises(AssertionError, match="在世父祖"):
        smoke_check(game, "emp_person")


def test_literal_id_oracle_rejects_younger_di_candidate_even_if_branch_is_di():
    game = Lineage(False)
    game.next_emperor_pid = 3
    # The broad smoke invariant is not a full ordering oracle; fixed ID is.
    smoke_check(game, "emp_person")
    with pytest.raises(AssertionError):
        assert game.next_emperor_pid == 4


def test_smoke_rejects_cyclic_ancestry():
    game = Lineage(False)
    game.get_person_by_id(4).is_alive = False
    game.get_person_by_id(8).father_id = 4
    game.get_person_by_id(2).father_id = 4
    game.get_person_by_id(4).children = [8, 2]
    game.next_emperor_pid = 8
    with pytest.raises(AssertionError, match="成环"):
        smoke_check(game, "emp_person")


class FiscalStage(FinanceMixin):
    def __init__(self, prince_count):
        self.ongame, self.dynasty_die = True, False
        self.treasury = 100.0
        self.dims = {"民力": 0.0, "吏治": 0.0}
        self.ministers, self.local_officials, self.military_officials = [], [], []
        self.military_posts = {}
        self.people = [Person(i, f"亲王{i}", "M", -20, None, None, 2)
                       for i in range(1, prince_count + 1)]
        for person in self.people:
            person.title_rank = 1

    def get_dim(self, key):
        return self.dims[key]

    def set_dim(self, key, value):
        self.dims[key] = value

    def emperor_traits(self):
        return []

    # Isolate non-accounting hooks; income/expense/ratio and projection are real.
    def _finance_deficit_chain(self):
        pass

    def _finance_mutiny_check(self):
        pass

    def _finance_relief(self):
        pass

    def _finance_mine_tax(self):
        pass


@pytest.mark.parametrize("prince_count,stipend,ratio", [(1, 8.0, 0.057), (18, 144.0, 1.029)])
def test_real_fiscal_stage_accepts_both_sides_of_one(prince_count, stipend, ratio):
    game = FiscalStage(prince_count)
    game.gamemin_finance()
    assert game.last_fiscal_income == 140.0
    assert game.last_fiscal_expense == stipend
    assert game._clan_stipend_total == stipend
    assert game._clan_stipend_ratio == ratio
    # Same-stage inputs, not a later roster or rounded income snapshot.
    assert ratio == round(stipend / max(1.0, 140.0), 3)
    if ratio > 1:
        with pytest.raises(AssertionError):
            old_assertion('assert 0.0 <= getattr(window, "_clan_stipend_ratio", 0.0) <= 1.0',
                          window=game)
    smoke_check(game, "_clan_stipend_ratio")
    # A later roster and even a diagnostic expense query cannot relabel that ratio.
    game.people.clear()
    game.dims.update({"民力": 60.0, "吏治": 60.0})
    assert game._fiscal_expense() == 0.0
    assert game._clan_stipend_total == 0.0
    assert game._fiscal_income() == 400.0
    smoke_check(game, "_clan_stipend_ratio")
    assert game._clan_stipend_ratio == ratio


@pytest.mark.parametrize("bad", [-0.001, float("nan"), float("inf"), -float("inf"),
                                 None, "1.029", True, False])
def test_smoke_rejects_invalid_stipend_ratio(bad):
    game = FiscalStage(18)
    game.gamemin_finance()
    game._clan_stipend_ratio = bad
    with pytest.raises(AssertionError):
        smoke_check(game, "_clan_stipend_ratio")


def test_smoke_rejects_missing_ratio_instead_of_defaulting_to_zero():
    game = FiscalStage(18)
    game.gamemin_finance()
    del game._clan_stipend_ratio
    with pytest.raises(AssertionError):
        smoke_check(game, "_clan_stipend_ratio")
