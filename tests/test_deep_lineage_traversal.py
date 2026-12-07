"""A24-F1: constructed legal deep paternal chains, not natural-game reachability.

Real Person, DynastyApp methods and offscreen Qt widgets; no QApplication.exec
or interactive Qt event loop. Temporary JSON files belong to pytest's tmp_path.
"""
import random

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer, Qt
from PySide6.QtWidgets import QApplication

from dynasty.app import DynastyApp
from dynasty.lineage_chart import LineageChartWidget
from dynasty.models import Person


@pytest.fixture(scope="module")
def qt():
    application = QApplication.instance() or QApplication([])
    assert application.platformName() == "offscreen"
    return application


@pytest.fixture
def game(qt):
    state = random.getstate()
    random.seed(20261201)
    window = DynastyApp()
    for timer in window.findChildren(QTimer):
        timer.stop()
    yield window
    for timer in window.findChildren(QTimer):
        timer.stop()
    window.close()
    window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    random.setstate(state)


def make_chain(game, n):
    """Father at 20; every old ancestor dies at 40; last male lives at 30."""
    game.people = []
    for index in range(n):
        person = Person(index + 1, f"李宗{index + 1}", "M", index * 20,
                        index or None, None, index)
        person.children = [index + 2] if index + 1 < n else []
        person.is_alive = index == n - 1
        person.age = 30 if person.is_alive else 40
        person.death_year = -1 if person.is_alive else person.birth_year + 40
        person.hp = 30 if person.is_alive else 0
        game.people.append(person)
    game.rebuild_people_index()
    game.current_emperor_pid = n
    game.next_emperor_pid = None
    game.next_pid = n + 1
    game.year = (n - 1) * 20 + 30
    game.people[-1].title = "皇帝"
    return game.people


def tree_rows(tree):
    """Flatten real Qt nodes iteratively, including labels, parents and expansion."""
    rows = []
    pending = [(tree.topLevelItem(i), None, 0)
               for i in reversed(range(tree.topLevelItemCount()))]
    while pending:
        item, parent_id, depth = pending.pop()
        pid = item.data(0, Qt.UserRole)
        rows.append({"id": pid, "parent": parent_id, "depth": depth,
                     "expanded": item.isExpanded(),
                     "labels": [item.text(c) for c in range(tree.columnCount())]})
        pending.extend((item.child(i), pid, depth + 1)
                       for i in reversed(range(item.childCount())))
    return rows


def make_branches(game):
    """Sparse IDs, side root, absent father, female, non-birth children order."""
    specifications = [
        (71, None, "M", 0, False),
        (331, 71, "M", 25, True),
        (149, 71, "M", 20, False),
        (219, 149, "M", 40, False),
        (211, 149, "M", 45, True),
        (223, 219, "M", 60, True),
        (800, 71, "F", 22, True),
        (997, 404, "M", 40, True),
        (1530, None, "M", 0, True),
    ]
    game.people = []
    for pid, father, gender, birth, alive in specifications:
        person = Person(pid, f"李宗{pid}", gender, birth, father, None, birth // 20)
        person.is_alive = alive
        person.age = 80 - birth if alive else 40
        person.death_year = -1 if alive else birth + 40
        game.people.append(person)
    game.rebuild_people_index()
    for person in game.people:
        father = game.get_person_by_id(person.father_id)
        if father:
            father.children.append(person.id)
    game.get_person_by_id(71).children = [331, 800, 149]
    game.get_person_by_id(149).children = [219, 211]
    game.get_person_by_id(71).title_name = "晋"
    game.get_person_by_id(71).title_rank = 1
    game.get_person_by_id(149).title_name = "齐"
    game.get_person_by_id(149).title_rank = 2
    game.get_person_by_id(219).title_name = "镇国将军"
    game.get_person_by_id(219).title_rank = 3
    game.get_person_by_id(149).miaohao = "世宗"
    game.get_person_by_id(331).zunhao = "太上皇"
    game.get_person_by_id(997).shihao = "恭"
    game.current_emperor_pid = 223
    game.next_emperor_pid = None
    game.year = 80
    return game.people


@pytest.mark.parametrize("n", [120, 240, 480, 1200])
def test_legal_chain_real_four_interfaces_and_center(game, n):
    people = make_chain(game, n)
    assert game.get_descendants(1) == list(range(2, n + 1))
    assert game.find_heir_of_line(people[0]) is people[-1]
    assert game.find_title_heir_of_line(people[0]) is people[-1]
    assert game.find_heir_of_line(people[0], {n // 2}) is None
    game.update_family_tree()
    assert game.family_tree_widget.updatesEnabled()
    complete = tree_rows(game.family_tree_widget)
    lineage = game.build_lineage_tree_widget(people[0])
    rows = tree_rows(lineage)
    for values, expansion_limit in ((complete, 2), (rows, 6)):
        assert [row["id"] for row in values] == list(range(1, n + 1))
        assert [row["parent"] for row in values] == [None, *range(1, n)]
        assert [row["depth"] for row in values] == list(range(n))
        assert [row["expanded"] for row in values] == [i < expansion_limit for i in range(n)]
        assert [row["labels"][-1] for row in values] == [str(i) for i in range(n)]
    assert [row["labels"][1] for row in complete] == ["未封"] * (n - 1) + ["皇室"]
    center = people[n // 2]
    chart = LineageChartWidget(game.get_person_by_id, center, focus_id=center.id,
                               current_emperor_pid=n)
    assert {node.person.id for node in chart._nodes} == set(range(center.id - 2, center.id + 3))
    assert len(chart._nodes) == 5
    assert chart._center_id == center.id and chart._focus_id == center.id
    chart.set_center(people[n // 2 + 1])
    assert chart._center_id == center.id + 1 and chart._focus_id == center.id
    assert len(chart._nodes) == 5
    game.prune_unimportant_people()
    assert [p.id for p in game.people] == list(range(1, n + 1))
    chart.close()
    lineage.close()
    chart.deleteLater()
    lineage.deleteLater()


def test_branch_order_labels_missing_father_and_heir_policy(game):
    make_branches(game)
    root = game.get_person_by_id(71)
    assert game.get_descendants(71) == [331, 800, 149, 219, 223, 211]
    assert game.find_heir_of_line(root).id == 223
    assert game.find_heir_of_line(root, {219}).id == 211
    assert game.find_heir_of_line(root, {149}).id == 331
    game.get_person_by_id(331).is_diborn = True
    assert game.find_heir_of_line(root).id == 331
    game.get_person_by_id(331).title_deposed = True
    assert game.find_title_heir_of_line(root).id == 223
    assert game.find_heir_of_line(root).id == 331
    game.update_family_tree()
    full = tree_rows(game.family_tree_widget)
    assert [row["id"] for row in full] == [71, 149, 219, 223, 211, 331, None, 1530, 997]
    for row in full:
        if row["id"] is not None:
            assert row["labels"][1] == game.get_guobie(game.get_person_by_id(row["id"]))
    lineage = game.build_lineage_tree_widget(root, fief_name="晋")
    assert [row["id"] for row in tree_rows(lineage)] == [71, 149, 219, 223, 211, 331]
    lineage.close()
    lineage.deleteLater()
    assert game.get_descendants(99999) == []


@pytest.mark.parametrize("enabled", [True, False])
def test_update_flag_restored_on_injected_exception(game, monkeypatch, enabled):
    make_chain(game, 120)
    tree = game.family_tree_widget
    tree.setUpdatesEnabled(enabled)
    from dynasty import app
    create_item = app.QTreeWidgetItem
    calls = 0

    def fail_at_third(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 3:
            raise RuntimeError("controlled item creation failure")
        return create_item(*args, **kwargs)

    monkeypatch.setattr(app, "QTreeWidgetItem", fail_at_third)
    with pytest.raises(RuntimeError, match="controlled item creation failure"):
        game.update_family_tree()
    assert tree.updatesEnabled() is enabled
    assert len(tree_rows(tree)) == 2


@pytest.mark.parametrize("enabled", [True, False])
def test_empty_tree_preserves_update_state(game, enabled):
    game.people = []
    game.family_tree_widget.setUpdatesEnabled(enabled)
    game.update_family_tree()
    assert game.family_tree_widget.updatesEnabled() is enabled
    assert tree_rows(game.family_tree_widget) == []


def test_corrupt_repeated_visits_are_bounded_not_a_depth_budget(game):
    people = make_chain(game, 1200)
    people[-1].is_alive = False
    people[-1].children = [1]
    people[0].children.append(2)
    assert game.get_descendants(1) == list(range(2, 1201))
    assert game.find_heir_of_line(people[0]) is None
    assert game.find_title_heir_of_line(people[0]) is None
    lineage = game.build_lineage_tree_widget(people[0])
    assert [row["id"] for row in tree_rows(lineage)] == list(range(1, 1201))
    lineage.close()
    lineage.deleteLater()


def test_1200_people_v2_json_roundtrip_and_legacy_defaults(game, tmp_path):
    import json

    make_chain(game, 1200)
    target = tmp_path / "deep-v2.json"
    game.save_game_to_path(target)
    payload = json.loads(target.read_text())
    assert payload["save_version"] == 2
    # Exercise a v2-compatible old-field shape, not an organically played save.
    payload["attrs"].pop("fief_records", None)
    for obj in payload["objs"]:
        if obj["cls"] == "Person":
            obj["f"].pop("traits", None)
    target.write_text(json.dumps(payload, ensure_ascii=False))
    game.people = []
    game.rebuild_people_index()
    game.load_game_from_path(target)
    assert len(game.people) == 1200
    assert game.people_by_id[1200] is game.people[-1]
    assert all(isinstance(p, Person) for p in game.people)
    assert game.get_descendants(1) == list(range(2, 1201))
    game.update_family_tree()
    assert len(tree_rows(game.family_tree_widget)) == 1200
    chart = LineageChartWidget(game.get_person_by_id, game.people[600])
    assert [node.person.id for node in chart._nodes] == list(range(599, 604))
    chart.set_center(game.people[601])
    assert [node.person.id for node in chart._nodes] == list(range(600, 605))
    chart.close()
    chart.deleteLater()


def make_wide(game, n=6001):
    game.people = []
    for pid in range(1, n + 1):
        father = (pid - 2) // 8 + 1 if pid > 1 else None
        generation = game.people[father - 1].generation + 1 if father else 0
        person = Person(pid, f"李宗{pid}", "M", generation * 20, father, None, generation)
        game.people.append(person)
        if father:
            game.people[father - 1].children.append(pid)
    game.rebuild_people_index()
    game.current_emperor_pid = 1
    game.next_emperor_pid = None
    return game.people


def test_wide_tree_same_sets_and_preorder_without_extra_lookups(game, monkeypatch):
    n = 6001
    make_wide(game, n)
    calls = 0
    lookup = game.get_person_by_id

    def counted(pid):
        nonlocal calls
        calls += 1
        return lookup(pid)

    monkeypatch.setattr(game, "get_person_by_id", counted)
    expected = []
    pending = [1]
    while pending:
        pid = pending.pop()
        expected.append(pid)
        pending.extend(reversed(game.people_by_id[pid].children))
    assert game.get_descendants(1) == expected[1:]
    assert calls == n
    calls = 0
    game.update_family_tree()
    assert [row["id"] for row in tree_rows(game.family_tree_widget)] == expected
    assert calls <= n
    lineage = game.build_lineage_tree_widget(game.people[0])
    assert [row["id"] for row in tree_rows(lineage)] == expected
    lineage.close()
    lineage.deleteLater()
