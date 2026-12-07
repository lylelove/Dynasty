"""A17-F4: real awards/deaths/regrants and modal offscreen Qt history rows.

Only title-choice RNG is constrained. No award, death, inheritance, ledger,
dialog exec, table or widget is replaced; archived grouping stays outside repo.
"""
from copy import deepcopy
import random

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer, Qt
from PySide6.QtWidgets import QApplication, QDialog, QTableWidget

from dynasty.app import DynastyApp
from dynasty.mixins.nobility import JUE_BO, JUE_HAO_BO
from dynasty.models import MilitaryOfficial


@pytest.fixture
def window(monkeypatch):
    previous = random.getstate()
    random.seed(20261201)
    qt = QApplication.instance() or QApplication([])
    assert qt.platformName() == "offscreen"
    app = DynastyApp()
    app.year = 40
    original_choice = random.choice

    def choose(values):
        # Select the first *legal* earl name: all 20 must be awarded before
        # 新建 can really be reused. Other names/models keep their real RNG.
        if values and all(value in JUE_HAO_BO for value in values):
            return values[0]
        return original_choice(values)

    monkeypatch.setattr(random, "choice", choose)
    yield app
    for timer in app.findChildren(QTimer):
        timer.stop()
        assert not timer.isActive()
    app.close()
    app.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    random.setstate(previous)


def grant(game, *, hereditary=False):
    mid = game.next_official_id
    game.next_official_id += 1
    w = MilitaryOfficial(mid, f"王武{mid}", game.year - 50,
                         game.year - 30, "", "")
    w.retired, w.ability, w.merit = True, 8, 8
    game.military_officials.append(w)
    game.register_person_name(w.name)
    game._grant_military_jue(w, JUE_BO, "开国" if hereditary else "岁考",
                             hereditary=hereditary)
    return w


def die(game, w):
    game.year += 1
    w.death_age = game.year - w.birth_year
    game._military_offstage_deaths()
    assert not w.is_alive and w.death_year == game.year


def recycled(game, *, hereditary=False):
    old = []
    for hao in JUE_HAO_BO:
        w = grant(game)
        assert w.jue_hao == hao
        assert len(game.alive_jue_holders()) == 1
        die(game, w)
        assert not game.alive_jue_holders()
        old.append(w)
    new = grant(game, hereditary=hereditary)
    assert new.id == 21 and new.jue_hao == old[0].jue_hao == "新建"
    assert len(game.alive_jue_holders()) == 1
    assert new.person_ids.isdisjoint(old[0].person_ids)
    return old[0], new


def capture_dialog(window):
    """Run the real modal exec, read its real table, then accept via event loop."""
    result, errors = {}, []

    def capture():
        dialog = QApplication.activeModalWidget()
        try:
            assert isinstance(dialog, QDialog)
            assert dialog.windowTitle() == "勋臣世爵录"
            table = dialog.findChild(QTableWidget)
            assert table is not None
            result["columns"] = [table.horizontalHeaderItem(c).text()
                                 for c in range(table.columnCount())]
            groups = []
            for row in range(table.rowCount()):
                if table.columnSpan(row, 0) == 5:
                    groups.append({"header": table.item(row, 0).text(), "rows": []})
                else:
                    groups[-1]["rows"].append({
                        "id": table.item(row, 0).data(Qt.UserRole),
                        "texts": [table.item(row, c).text()
                                  for c in range(table.columnCount())],
                    })
            result["groups"] = groups
        except BaseException as error:
            errors.append(error)
        finally:
            if isinstance(dialog, QDialog):
                dialog.accept()

    QTimer.singleShot(0, capture)
    window.show_jue_history_dialog()
    if errors:
        raise errors[0]
    assert result["columns"] == ["姓名", "授爵", "去任", "缘由", "谥号"]
    return result["groups"]


def title_groups(groups, title="新建伯"):
    return [g for g in groups if g["header"].startswith(title + "　")]


def assert_founder(group, game, founder):
    assert f"始封{game.format_year_era(founder.jue_year)}" in group["header"]
    assert f"始封者{founder.name}（ID {founder.id}）" in group["header"]


def test_real_20_extinct_earldoms_then_unrelated_21st_regrant(window):
    old, new = recycled(window)
    before = deepcopy(window.military_jue_history)
    officials = deepcopy([vars(w) for w in window.military_officials])
    groups = capture_dialog(window)
    same_name = title_groups(groups)

    assert len(groups) == 21 and len(same_name) == 2
    assert [[r["id"] for r in g["rows"]] for g in same_name] == [[old.id], [new.id]]
    assert all("历2世" not in g["header"] for g in groups)
    for group, founder in zip(same_name, (old, new)):
        assert_founder(group, window, founder)
        assert group["rows"][0]["texts"][0] == founder.name
    assert same_name[0]["rows"][0]["texts"][3] == "卒"
    assert same_name[1]["rows"][0]["texts"][2:4] == ["—", "现承其爵"]
    assert [r["mid"] for r in window.get_military_jue_history(new.id)] == [new.id]
    assert window.military_jue_history == before
    assert [vars(w) for w in window.military_officials] == officials


def test_real_father_son_grandson_stay_one_lineage(window):
    father = grant(window, hereditary=True)
    die(window, father)
    son = window.alive_jue_holders()[0]
    die(window, son)
    grandson = window.alive_jue_holders()[0]
    assert grandson.person_ids == {father.id, son.id, grandson.id}
    before = deepcopy(window.military_jue_history)

    groups = capture_dialog(window)

    assert len(groups) == 1 and "历3世" in groups[0]["header"]
    assert_founder(groups[0], window, father)
    assert [r["id"] for r in groups[0]["rows"]] == [father.id, son.id, grandson.id]
    assert [r["texts"][3] for r in groups[0]["rows"]] == [
        "卒，子袭", "卒，子袭", "现承其爵",
    ]
    assert window.military_jue_history == before


def test_same_title_distinct_batches_keep_each_true_succession(window):
    father = grant(window, hereditary=True)
    die(window, father)
    first_son = window.alive_jue_holders()[0]
    # Real criminal death terminates this hereditary batch without another heir.
    window.year += 1
    window._remove_military_official(first_son, ("辽东", "总兵官", 0), "赐死")
    assert not window.alive_jue_holders()
    for hao in JUE_HAO_BO[1:]:
        holder = grant(window)
        assert holder.jue_hao == hao
        die(window, holder)
    second_father = grant(window, hereditary=True)
    assert second_father.jue_hao == father.jue_hao == "新建"
    die(window, second_father)
    second_son = window.alive_jue_holders()[0]
    assert first_son.person_ids.isdisjoint(second_son.person_ids)

    groups = title_groups(capture_dialog(window))

    assert len(groups) == 2
    assert all("历2世" in g["header"] and "历4世" not in g["header"] for g in groups)
    assert [[r["id"] for r in g["rows"]] for g in groups] == [
        [father.id, first_son.id], [second_father.id, second_son.id],
    ]
    assert_founder(groups[0], window, father)
    assert_founder(groups[1], window, second_father)


def test_legacy_missing_identity_does_not_infer_lineage_or_rewrite_history(window):
    father = grant(window, hereditary=True)
    die(window, father)
    son = window.alive_jue_holders()[0]
    # An old save can lack identity evidence. Keep every record, do not guess.
    del son.person_ids
    before = deepcopy(window.military_jue_history)

    groups = capture_dialog(window)

    assert len(groups) == 2 and all("世" not in g["header"] for g in groups)
    assert [[r["id"] for r in g["rows"]] for g in groups] == [[father.id], [son.id]]
    assert window.military_jue_history == before


def test_same_year_unrelated_regrant_not_proved_by_dates_alone(window):
    old, new = recycled(window)
    # Old archives with misleading end wording still cannot establish identity.
    window.military_jue_history[0]["end_reason"] = "卒，子袭"
    window.military_jue_history[0]["end_year"] = new.jue_year
    before = deepcopy(window.military_jue_history)

    groups = title_groups(capture_dialog(window))

    assert len(groups) == 2
    assert [[r["id"] for r in g["rows"]] for g in groups] == [[old.id], [new.id]]
    assert window.military_jue_history == before
