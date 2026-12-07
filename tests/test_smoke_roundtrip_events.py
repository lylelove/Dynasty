"""A28c F3/F4: narrow smoke AST, real in-memory loader, no Qt/CLI/simulation."""
import ast
import copy
import json
from pathlib import Path
import random
from types import SimpleNamespace

import pytest

from dynasty.mixins.family import FamilyMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.models import Person
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


SMOKE_PATH = Path(__file__).resolve().parents[1] / "test_run.py"
# Verbatim six post-load assertions from b620cfe test_run.py:958-965.
LEGACY_CHECKS = '''
assert _p1 == _p2, "save→load→save payloads should be identical (modulo timestamp)"
assert window.shoufu_history is window.post_history["首辅"], \\
    "load should re-alias shoufu_history"
assert window.year == saved_year and len(window.people) == saved_people
assert window.empress_name == saved_empress and window.treasury == saved_treasury
assert len(window.event_happened) == saved_events
assert window.get_person_by_id(window.current_emperor_pid) is not None, \\
    "load should rebuild people_by_id index"
'''


def run_nodes(nodes, namespace, filename=None):
    exec(compile(ast.Module(body=nodes, type_ignores=[]), filename or str(SMOKE_PATH), "exec"), namespace)


def roundtrip_nodes():
    """Stop before the three-year loop; never compile smoke startup or CLI."""
    body = ast.parse(SMOKE_PATH.read_text(encoding="utf-8")).body
    start = next(i for i, n in enumerate(body) if isinstance(n, ast.Assign)
                 and any(isinstance(t, ast.Name) and t.id == "saved_year" for t in n.targets))
    end = next(i for i in range(start, len(body)) if isinstance(body[i], ast.For))
    nodes = body[start:end]
    load = next(i for i, n in enumerate(nodes) if isinstance(n, ast.Expr)
                and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Attribute)
                and n.value.func.attr == "apply_save_payload")
    # JSON roundtrip is the final assignment to payload, before the perturbations.
    saved = max(i for i, n in enumerate(nodes[:load]) if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "payload" for t in n.targets))
    return nodes[:saved + 1], nodes[saved + 1:load], nodes[load:load + 1], nodes[load + 1:]


def subject_loop():
    body = ast.parse(SMOKE_PATH.read_text(encoding="utf-8")).body
    matches = [n for n in body if isinstance(n, ast.For) and any(
        isinstance(child, ast.Constant) and child.value == "subject 字段不应为空"
        for child in ast.walk(n))]
    assert len(matches) == 1
    return matches[0]


@pytest.fixture(autouse=True)
def preserve_rng():
    state = random.getstate()
    random.seed(28)
    yield
    random.setstate(state)


class RoundtripState(PersistenceMixin, GameStateMixin, ResourcesMixin, FamilyMixin, HaremMixin):
    def __init__(self):
        self.init_game_state()
        # Canonical empty seat maps before saving; real fixups must not add keys.
        self.court_posts = dict.fromkeys(self.post_history)
        self.military_posts = dict.fromkeys(self.military_post_history)
        self.year, self.treasury, self.empress_name = 40, 1234.5, "固定皇后"
        self.people = [Person(1, "周帝", "M", -20, None, None, 1),
                       Person(2, "周女", "F", 10, 1, None, 2)]
        self.rebuild_people_index()
        self.current_emperor_pid = 1
        self.post_history["首辅"].append({"mid": 3, "start_year": 0, "end_year": None})
        self.event_happened.append({"event": "周女受封", "subject": "周女"})


def test_same_json_payload_old_noop_passes_new_noop_fails_real_loader_restores(monkeypatch):
    game = RoundtripState()
    before, perturb, load, checks = roundtrip_nodes()
    namespace = {"window": game, "_json": json}
    run_nodes(before, namespace)
    payload = namespace["payload"]
    frozen = copy.deepcopy(payload)
    old_people = list(game.people)
    old_history = game.shoufu_history
    # Explicit no-op mutant, not a claim that production loading is a no-op.
    calls = []

    def noop(self, data):
        calls.append(data)

    with monkeypatch.context() as patch:
        patch.setattr(RoundtripState, "apply_save_payload", noop)
        run_nodes(load, namespace)
        # All six exact old assertions execute on the undisturbed saved window.
        run_nodes(checks[:4], namespace)  # payload2, _p1/_p2, two timestamp pops
        old_checks = ast.parse(LEGACY_CHECKS).body
        assert len(old_checks) == 6 and all(isinstance(n, ast.Assert) for n in old_checks)
        run_nodes(old_checks, namespace, "<baseline-smoke-checks>")
        run_nodes(perturb, namespace)
        assert game.treasury != namespace["saved_treasury"]
        assert game.shoufu_history is not game.post_history["首辅"]
        assert game.people_by_id == {}
        assert payload == frozen
        run_nodes(load, namespace)
        # The unchanged full-payload equality is now sensitive to the no-op.
        with pytest.raises(AssertionError, match="payloads should be identical"):
            run_nodes(checks, namespace)
    assert len(calls) == 2 and all(data is payload for data in calls)

    rng = random.getstate()
    run_nodes(load, namespace)  # Same payload, real apply_save_payload and fixups.
    run_nodes(checks, namespace)
    assert random.getstate() == rng
    assert payload == frozen
    assert game.treasury == 1234.5 and game.year == 40
    assert all(new is not old for new, old in zip(game.people, old_people))
    assert game.shoufu_history is game.post_history["首辅"]
    assert game.shoufu_history is not old_history
    assert all(game.people_by_id[p.id] is p for p in game.people)
    assert game.get_person_by_id(1) is game.people[0]


def test_full_edited_roundtrip_ast_runs_without_external_repairs():
    game = RoundtripState()
    before, perturb, load, checks = roundtrip_nodes()
    run_nodes(before + perturb + load + checks, {"window": game, "_json": json})


@pytest.mark.parametrize("bad_index", ["stale_objects", "missing_person", "extra_person"])
def test_loaded_index_assertion_checks_exact_roster_identity(bad_index):
    game = RoundtripState()
    old_index = dict(game.people_by_id)
    game.apply_save_payload(json.loads(json.dumps(game.build_save_payload())))
    if bad_index == "stale_objects":
        game.people_by_id = old_index  # Same IDs/values, wrong instances.
    elif bad_index == "missing_person":
        game.people_by_id.pop(2)  # Emperor still resolves.
    else:
        game.people_by_id[999] = game.people[0]
    checks = roundtrip_nodes()[3]
    index_check = [n for n in checks if isinstance(n, ast.Assert) and isinstance(n.msg, ast.Constant)
                   and n.msg.value == "load index should reference the loaded people"]
    assert len(index_check) == 1
    with pytest.raises(AssertionError, match="loaded people"):
        run_nodes(index_check, {"window": game})


@pytest.mark.parametrize("stale_subject,current_subject", [("唐臣", ""), ("", "周女")])
def test_subject_smoke_uses_current_run_not_stale_first_run(stale_subject, current_subject):
    events = [{"event": "唐局纪事", "subject": stale_subject}]
    game = SimpleNamespace(event_happened=[{"time": "", "event": ""},
        {"event": "普通国家纪事"}, {"event": "周局人物纪事", "subject": current_subject}])
    namespace = {"window": game, "events": events}
    current = subject_loop()
    old = copy.deepcopy(current)
    old.iter = ast.copy_location(ast.Name(id="events", ctx=ast.Load()), current.iter)
    if not current_subject:
        run_nodes([old], namespace)
        with pytest.raises(AssertionError, match="subject 字段不应为空"):
            run_nodes([current], namespace)
    else:
        with pytest.raises(AssertionError, match="subject 字段不应为空"):
            run_nodes([old], namespace)
        run_nodes([current], namespace)


def test_subject_smoke_does_not_require_people_for_ordinary_events():
    game = SimpleNamespace(event_happened=[{"time": "", "event": ""}, {"event": "风调雨顺"}])
    run_nodes([subject_loop()], {"window": game, "events": [{"subject": ""}]})
