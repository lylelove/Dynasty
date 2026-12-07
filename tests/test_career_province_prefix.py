"""Regression coverage for province/post separation in generated careers.

Recruitment, JSON save encoding/restoration, career ledgers and the original
offscreen Qt detail dialogs are production implementations; only modal event
loops are closed synchronously by a Qt timer.
"""

import json
import random

import pytest

from dynasty.mixins.career import canonical_junior_term
from dynasty.models import Scholar


@pytest.fixture(autouse=True)
def restore_rng():
    before = random.getstate()
    try:
        yield
    finally:
        random.setstate(before)


def _inspect_detail(qt, show, *, table_columns):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QDialog, QTableWidget

    observed = []
    failures = []

    def inspect_and_close():
        try:
            dialog = qt.activeModalWidget()
            assert isinstance(dialog, QDialog)
            table = dialog.findChild(QTableWidget)
            assert table is not None
            observed.extend(
                tuple(table.item(row, column).text() if table.item(row, column) else ""
                      for column in range(table_columns))
                for row in range(table.rowCount())
            )
        except BaseException as error:
            failures.append(error)
        finally:
            for widget in qt.topLevelWidgets():
                if isinstance(widget, QDialog):
                    widget.accept()

    QTimer.singleShot(0, inspect_and_close)
    show()
    if failures:
        raise failures[0]
    return observed


def _make_game():
    from PySide6.QtWidgets import QApplication
    from dynasty.app import DynastyApp

    qt = QApplication.instance() or QApplication([])
    game = DynastyApp()
    game.year = 70
    game.dynasty = "测"
    return qt, game


def _close_game(qt, *games):
    for game in games:
        game.close()
        game.deleteLater()
    qt.processEvents()


@pytest.mark.parametrize(
    ("record", "expected"),
    [
        ({"province": "湖广", "post": "湖广巡抚"},
         {"province": "湖广", "post": "巡抚"}),
        ({"province": "湖广", "post": "巡抚"},
         {"province": "湖广", "post": "巡抚"}),
        ({"province": "湖广", "post": "湖广巡抚兼总督"},
         {"province": "湖广", "post": "湖广巡抚兼总督"}),
        ({"province": "", "post": "湖广巡抚"},
         {"province": "", "post": "湖广巡抚"}),
        ({"province": "布政使", "post": "布政使巡抚"},
         {"province": "布政使", "post": "布政使巡抚"}),
        ({"province": "浙江", "post": "浙江按察司副使"},
         {"province": "浙江", "post": "按察司副使"}),
    ],
)
def test_legacy_prefix_normalization_is_narrow_and_nonmutating(record, expected):
    original = dict(record)
    normalized = canonical_junior_term(record)
    assert {key: normalized[key] for key in ("province", "post")} == expected
    assert record == original
    assert normalized is not record


def test_carrying_a_legacy_initial_term_preserves_separate_region_and_post():
    from types import SimpleNamespace
    from dynasty.mixins.career import CareerMixin

    game = CareerMixin()
    game.year = 70
    scholar = SimpleNamespace(
        junior_post="知县",
        junior_province="湖广",
        junior_since_year=55,
        junior_terms=[{
            "post": "湖广知县", "province": "湖广", "start_year": 55,
            "end_year": None, "exit": "", "ability": 6,
        }],
        ability=6,
    )
    official = SimpleNamespace()

    game.carry_junior_terms(scholar, official)

    assert official.junior_terms[0]["province"] == "湖广"
    assert official.junior_terms[0]["post"] == "知县"
    assert official.junior_terms[0]["end_year"] == 70
    assert scholar.junior_terms[0]["end_year"] == 70


def test_seeded_recruitment_json_legacy_load_and_real_qt_details():
    qt, game = _make_game()
    loaded = None
    try:
        # Seed zero reproduces the audited real minister recruitment and its
        # 湖广巡抚 mid-career term. Seed one exercises a provincial local hire.
        random.seed(0)
        minister = game.recruit_minister("礼部尚书")
        random.seed(1)
        local = game.recruit_official("巡抚", "湖广")

        minister_term = next(
            term for term in minister.junior_terms
            if term["province"] == "湖广" and term["post"] == "巡抚"
        )
        local_term = next(
            term for term in local.junior_terms
            if term["province"] == "福建" and term["post"] == "布政使"
        )
        assert (minister_term["start_year"], minister_term["end_year"]) == (55, 70)
        assert minister_term["post"] == "巡抚"
        assert local_term["post"] == "布政使"

        # An ordinary modern initial appointment keeps its separate fields and
        # full title through the same real app/persistence path.
        scholar = Scholar(900, "现代进士", 30, 55, 2, 4, "浙江")
        game._open_scholar_junior(scholar, "知县", "湖广")
        game.scholars.append(scholar)
        modern_initial = dict(scholar.junior_terms[0])

        fresh_court = _inspect_detail(
            qt, lambda: game.show_minister_detail_dialog(minister.id), table_columns=5
        )
        fresh_local = _inspect_detail(
            qt, lambda: game.show_local_official_detail_dialog(local.id), table_columns=6
        )
        assert sum(row[0] == "湖广巡抚" for row in fresh_court) == 1
        assert not any("湖广湖广巡抚" in row[0] for row in fresh_court)
        assert any(row[0] == "福建" and row[1] == "布政使" for row in fresh_local)

        # Build an actual application JSON payload, round-trip it through JSON,
        # then restore the old duplicated representation in both official types.
        payload = json.loads(json.dumps(game.build_save_payload(), ensure_ascii=False))
        legacy_objects = {
            (entry["cls"], entry["f"].get("id")): entry["f"]
            for entry in payload["objs"]
        }
        for cls_name, official_id in (("Minister", minister.id), ("LocalOfficial", local.id)):
            fields = legacy_objects[(cls_name, official_id)]
            matching = [term for term in fields["junior_terms"] if term.get("province")]
            assert matching
            for term in matching:
                term["post"] = term["province"] + term["post"]
        assert any(
            term["post"] == "湖广巡抚"
            for term in legacy_objects[("Minister", minister.id)]["junior_terms"]
        )

        loaded = type(game)()
        loaded.apply_save_payload(payload)
        restored_minister = loaded.get_minister_by_id(minister.id)
        restored_local = loaded.get_official_by_id(local.id)
        assert next(term for term in restored_minister.junior_terms
                    if term["province"] == "湖广")["post"] == "巡抚"
        assert next(term for term in restored_local.junior_terms
                    if term["province"] == "福建")["post"] == "布政使"
        assert loaded.scholars[0].junior_terms[0] == modern_initial

        old_court = _inspect_detail(
            qt, lambda: loaded.show_minister_detail_dialog(minister.id), table_columns=5
        )
        old_local = _inspect_detail(
            qt, lambda: loaded.show_local_official_detail_dialog(local.id), table_columns=6
        )
        modern_scholar = _inspect_detail(
            qt, lambda: loaded.show_scholar_detail_dialog(scholar.id), table_columns=4
        )
        assert sum(row[0] == "湖广巡抚" for row in old_court) == 1
        assert not any("湖广湖广巡抚" in row[0] for row in old_court)
        assert any(row[0] == "福建" and row[1] == "布政使" for row in old_local)
        assert any(row[0] == "湖广知县" for row in modern_scholar)

        # Both transition tails remain continuous and the live current posts are
        # present after restoration; this change does not rewrite tenure ranges.
        assert minister.junior_terms[-1]["end_year"] == minister.post_since_year
        assert local.junior_terms[-1]["end_year"] == local.post_since_year
        assert loaded.get_minister_career(minister.id)[-1]["post"] == minister.post
        # Cross-system merged career intentionally uses the existing fully
        # qualified local-term convention; the junior term remains split.
        assert loaded.get_minister_career(local.id)[-1]["post"] == (
            f"{local.province}{local.post}"
        )
    finally:
        _close_game(qt, *(item for item in (game, loaded) if item is not None))
