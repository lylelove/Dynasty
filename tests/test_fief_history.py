"""A07-F2/F5 = A24-C2: one fief-instance/history defect, two real triggers.

No archived functions in regressions. Real pools, title stages, Qt table signals,
JSON files and population pruning; no dialog/event-loop substitution required.
"""
import copy
import json
import random

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer, Qt
from PySide6.QtWidgets import QApplication

from dynasty.app import DynastyApp
from dynasty.mixins.emperor import EmperorMixin
from dynasty.mixins.events import EventsMixin
from dynasty.mixins.family import FamilyMixin
from dynasty.mixins.finance import FinanceMixin
from dynasty.mixins.harem import HaremMixin
from dynasty.mixins.persistence import PersistenceMixin
from dynasty.mixins.succession import SuccessionMixin
from dynasty.mixins.titles import TitlesMixin
from dynasty.models import Person
from dynasty.resources import ResourcesMixin
from dynasty.state import GameStateMixin


class FiefGame(FamilyMixin, SuccessionMixin, TitlesMixin, FinanceMixin,
               EventsMixin, EmperorMixin, PersistenceMixin, GameStateMixin,
               ResourcesMixin, HaremMixin):
    def __init__(self):
        self.init_game_state()
        self.year = 100
        self.current_emperor_pid = 9999


@pytest.fixture(autouse=True)
def stable_rng():
    state = random.getstate()
    random.seed(20261201)
    yield
    random.setstate(state)


def add(game, pid, *, rank=1, age=30, father=None):
    p = Person(pid, f"宗{pid}", "M", game.year - age,
               father.id if father else None, None,
               father.generation + 1 if father else 1)
    p.age, p.hp, p.title_rank = age, 60, rank
    game._register_person(p)
    if father:
        father.children.append(pid)
    game.next_pid = max(game.next_pid, pid + 1)
    return p


def annual(game):
    game.update_heirs()
    game.gamemin_family_shihao_titles()


def die(game, person):
    person.is_alive, person.hp, person.death_year = False, 0, game.year


def row_for(game, pid):
    return next(f for f in game.collect_fiefs()
                if any(h.id == pid for h in f["holders"]))


def recycled(game):
    old = add(game, 1)
    annual(game)
    key, name = row_for(game, 1)["id"], old.title_name
    die(game, old)
    annual(game)
    assert name in game.available_title_pools[1]
    # Consume the complete real pool normally, not simultaneous same-name kings.
    holders = [add(game, pid) for pid in range(2, len(game.rank_name_pools[1]) + 2)]
    game.year += 1
    annual(game)
    new = holders[-1]
    assert new.title_name == name and new.has_title
    assert len({p.title_name for p in holders}) == len(holders)
    assert len(holders) < game.HARD_ALIVE_CAP
    return old, new, key


def transfer_case(game):
    father = add(game, 1, age=60)
    annual(game)
    elder = add(game, 2, age=35, father=father, rank=2)
    younger = add(game, 3, age=30, father=father, rank=2)
    # 清河 is a real resource; consume earlier names through normal grants.
    for pid in range(4, 4 + game.rank_name_pools[2].index("清河")):
        add(game, pid, rank=2)
    # Ensure younger gets 清河 without injecting an illegal pool/name.
    game.people.remove(younger)
    game.people.append(younger)
    annual(game)
    assert elder.is_heir and not elder.has_title
    assert younger.title_name == "清河"
    old_key = row_for(game, younger.id)["id"]
    main_key = row_for(game, father.id)["id"]
    die(game, elder)
    die(game, father)
    annual(game)
    return father, younger, old_key, main_key


def assert_case(game, old_id, new_id, key):
    rows = [f for f in game.collect_fiefs() if f["name"] == game.fief_records[key]["name"]]
    assert len(rows) == 2
    old = next(f for f in rows if f["id"] == key)
    new = next(f for f in rows if f["current"])
    assert old["extinct"] and old["current"] is None
    assert [h.id for h in old["holders"]] == [old_id]
    assert new["current"].id == new_id and new["id"] != key
    assert game.find_fief_lineage_root(new["id"]).id == new_id
    assert game.find_fief_lineage_root(key).id == old_id
    assert game.find_fief_lineage_root(new["name"]) is None


def test_real_extinction_regrant_and_new_json(tmp_path):
    game = FiefGame()
    old, new, key = recycled(game)
    assert_case(game, old.id, new.id, key)
    target = tmp_path / "fiefs.json"
    game.save_game_to_path(target)
    restored = FiefGame()
    restored.load_game_from_path(target)
    assert restored.fief_records == game.fief_records
    assert_case(restored, old.id, new.id, key)


def test_real_second_son_transfer_preserves_former_fief(tmp_path):
    game = FiefGame()
    father, younger, old_key, main_key = transfer_case(game)
    rows = {r["id"]: r for r in game.collect_fiefs()}
    assert rows[main_key]["current"] is younger
    assert [h.id for h in rows[main_key]["holders"]] == [father.id, younger.id]
    assert rows[old_key]["name"] == "清河"
    assert rows[old_key]["current"] is None and rows[old_key]["extinct"]
    assert rows[old_key]["reason"] == "改袭离封"
    assert [h.id for h in rows[old_key]["holders"]] == [younger.id]
    assert "清河" in game.available_title_pools[2]
    assert game.fief_records[old_key]["terms"][0]["end_year"] == game.year
    target = tmp_path / "transfer.json"
    game.save_game_to_path(target)
    loaded = FiefGame()
    loaded.load_game_from_path(target)
    assert loaded.fief_records == game.fief_records


def test_ordinary_father_son_succession_stays_one_instance():
    game = FiefGame()
    father = add(game, 1, age=60)
    annual(game)
    son = add(game, 2, age=30, father=father)
    annual(game)
    key = row_for(game, father.id)["id"]
    assert son.is_heir and not son.has_title
    before = game._fiscal_expense()
    die(game, father)
    annual(game)
    rows = game.collect_fiefs()
    assert len(rows) == 1 and rows[0]["id"] == key
    assert rows[0]["current"] is son
    assert [h.id for h in rows[0]["holders"]] == [father.id, son.id]
    assert game._fiscal_expense() == before / 2  # ranks/stipends remain unchanged
    assert game.fief_records[key]["terms"][0]["reason"] == "承袭"


def test_pruned_history_keeps_minimum_no_person_or_dangling_link(tmp_path):
    game = FiefGame()
    old, new, key = recycled(game)
    for pid in range(500, 540):
        die(game, add(game, pid, rank=0))
    assert len(game.people) >= game.PRUNE_THRESHOLD
    game.prune_unimportant_people()
    assert game.get_person_by_id(old.id) is None
    assert game.get_person_by_id(539) is None
    assert len(game.people) < game.PRUNE_THRESHOLD
    assert_case(game, old.id, new.id, key)
    assert all(isinstance(r["people"][str(r["root_id"])], dict)
               for r in game.fief_records.values())
    path = tmp_path / "pruned.json"
    game.save_game_to_path(path)
    restored = FiefGame()
    restored.load_game_from_path(path)
    assert_case(restored, old.id, new.id, key)


def test_legacy_json_migrates_evidence_only_without_changing_juelu(tmp_path):
    game = FiefGame()
    father = add(game, 1, age=60)
    annual(game)
    son = add(game, 2, father=father)
    annual(game)
    die(game, father)
    annual(game)
    outsider = add(game, 3)
    # Previous extinct instance of same name, with no father-chain evidence.
    outsider.title_name, outsider.has_title = father.title_name, False
    die(game, outsider)
    source = tmp_path / "legacy.json"
    game.save_game_to_path(source)
    payload = json.loads(source.read_text())
    del payload["attrs"]["fief_records"]
    source.write_text(json.dumps(payload))
    originals = copy.deepcopy([p.__dict__ for p in game.people])
    loaded = FiefGame()
    loaded.load_game_from_path(source)
    assert [p.__dict__ for p in loaded.people] == originals
    rows = loaded.collect_fiefs()
    assert len(rows) == 2
    main = next(r for r in rows if r["current"])
    assert [h.id for h in main["holders"]] == [father.id, son.id]
    assert all(t["start_year"] is None for r in rows for t in r["terms"])
    assert all(r["closed_year"] is None for r in loaded.fief_records.values())
    target = tmp_path / "migrated.json"
    loaded.save_game_to_path(target)
    again = FiefGame()
    again.load_game_from_path(target)
    assert again.fief_records == loaded.fief_records
    assert [p.__dict__ for p in again.people] == originals


def test_real_crown_prince_loss_closes_existing_term():
    game = FiefGame()
    emperor = add(game, 100, rank=0, age=60)
    game.current_emperor_pid = emperor.id
    prince = add(game, 1, rank=1, father=emperor)
    game._grant_initial_titles()  # not yet formally marked crown prince
    key = row_for(game, prince.id)["id"]
    game.update_crown_prince()  # real path clears title_name / has_title
    row = next(r for r in game.collect_fiefs() if r["id"] == key)
    assert prince.title == "太子" and not prince.has_title
    assert row["current"] is None and row["reason"] == "离封"
    assert row["holders"][0].id == prince.id


def test_legacy_cannot_invent_overwritten_former_fief(tmp_path):
    game = FiefGame()
    _, _, _, _ = transfer_case(game)
    target = tmp_path / "lost-old-history.json"
    game.save_game_to_path(target)
    payload = json.loads(target.read_text())
    del payload["attrs"]["fief_records"]
    target.write_text(json.dumps(payload))
    restored = FiefGame()
    restored.load_game_from_path(target)
    assert "清河" not in {r["name"] for r in restored.collect_fiefs()}


def test_grandson_succession_keeps_connecting_ancestor_and_current():
    game = FiefGame()
    father = add(game, 1, age=70)
    annual(game)
    son = add(game, 2, father=father, age=45)
    grandson = add(game, 3, father=son, age=20)
    grandson.is_heir = True
    # No extra independent grant needed for the non-holder connector.
    son.title_rank, grandson.title_rank = 0, 0
    die(game, son)
    key = row_for(game, father.id)["id"]
    die(game, father)
    annual(game)
    row = next(r for r in game.collect_fiefs() if r["id"] == key)
    assert row["current"] is grandson
    assert [h.id for h in row["holders"]] == [father.id, grandson.id]
    nodes = game.fief_lineage_people(key)
    assert nodes[father.id].children == [son.id]
    assert nodes[son.id].children == [grandson.id]


@pytest.fixture
def window():
    qt = QApplication.instance() or QApplication([])
    assert qt.platformName() == "offscreen"
    app = DynastyApp()
    app.year, app.current_emperor_pid = 100, 9999
    yield app
    for timer in app.findChildren(QTimer):
        timer.stop()
        assert not timer.isActive()
    app.close()
    app.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def select(window, key):
    window.update_fief_list()
    row = next(i for i in range(window.fief_table.rowCount())
               if window.fief_table.item(i, 0).data(Qt.UserRole) == key)
    window.fief_table.selectRow(row)
    window.fief_table.cellClicked.emit(row, 0)
    assert window._selected_fief_name == key


def tree_items(tree):
    found, pending = [], [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]
    while pending:
        item = pending.pop()
        found.append(item)
        pending.extend(item.child(i) for i in range(item.childCount()))
    return found


def test_real_qt_regrant_selection_switch_refresh_and_pruned_no_link(window):
    old, new, key = recycled(window)
    new_key = next(r["id"] for r in window.collect_fiefs() if r["current"] is new)
    select(window, new_key)
    assert [i.data(0, Qt.UserRole) for i in tree_items(window.fief_lineage_tree)] == [new.id]
    assert f"国主 {new.name}" in window.fief_detail_label.text()
    select(window, key)
    assert f"历任 {old.name}" in window.fief_detail_label.text()
    assert "国主 —" in window.fief_detail_label.text()
    for pid in range(500, 540):
        die(window, add(window, pid, rank=0))
    window.prune_unimportant_people()
    window.update_fief_list()
    assert window._selected_fief_name == key
    item = tree_items(window.fief_lineage_tree)[0]
    assert old.name in item.text(0) and item.data(0, Qt.UserRole) is None
    select(window, new_key)
    window.update_fief_list()
    assert window._selected_fief_name == new_key
    assert new.id in [i.data(0, Qt.UserRole) for i in tree_items(window.fief_lineage_tree)]


def test_real_qt_transfer_selection_keeps_old_instance(window):
    # Select 清河 BEFORE the genuine inheritance changes the person's title.
    father = add(window, 1, age=60)
    annual(window)
    elder = add(window, 2, father=father, age=35, rank=2)
    younger = add(window, 3, father=father, rank=2)
    annual(window)
    old_key = row_for(window, younger.id)["id"]
    main_key = row_for(window, father.id)["id"]
    select(window, old_key)
    former_name = younger.title_name
    die(window, elder)
    die(window, father)
    annual(window)
    window.update_fief_list()
    assert window._selected_fief_name == old_key
    assert former_name in window.fief_detail_label.text()
    assert "国主 —" in window.fief_detail_label.text()
    assert younger.name in window.fief_detail_label.text()
    select(window, main_key)
    assert f"国主 {younger.name}" in window.fief_detail_label.text()
    assert younger.id in [i.data(0, Qt.UserRole) for i in tree_items(window.fief_lineage_tree)]


def test_real_qt_lineage_keeps_existing_unenfeoffed_male_branch(window):
    root = add(window, 1, age=60)
    annual(window)
    key = row_for(window, root.id)["id"]
    heir = add(window, 2, father=root, age=8, rank=1)
    grandson = add(window, 3, father=heir, age=1, rank=1)
    annual(window)

    assert heir.is_alive and heir.is_heir and not heir.has_title
    assert grandson.is_alive and not grandson.has_title
    assert sorted(window.fief_lineage_people(key)) == [root.id, heir.id, grandson.id]

    window.show_fief_lineage(key)
    ids = [item.data(0, Qt.UserRole) for item in tree_items(window.fief_lineage_tree)]
    assert ids == [root.id, heir.id, grandson.id]


def test_real_accession_loss_and_immediate_save(window, tmp_path):
    prince = add(window, 1, age=30)
    annual(window)
    key = row_for(window, prince.id)["id"]
    window.next_emperor_pid, window.emperor = prince.id, prince.name
    window.gamemin_emperor_new()
    assert prince.title_rank == 0 and not prince.has_title
    assert prince.title == "皇帝" and prince.title_name == ""
    target = tmp_path / "accession.json"
    window.save_game_to_path(target)
    saved = window.fief_records[key]
    assert saved["closed"] and saved["reason"] == "离封"
    assert saved["closed_year"] == window.year
    loaded = FiefGame()
    loaded.load_game_from_path(target)
    row = next(r for r in loaded.collect_fiefs() if r["id"] == key)
    assert row["current"] is None and [h.id for h in row["holders"]] == [prince.id]
