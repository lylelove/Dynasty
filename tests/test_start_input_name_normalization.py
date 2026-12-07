"""A02-02: defensive normalization at the programmatic start-input boundary.

The three actual start-page QLineEdits are read-only: this is NOT a currently
reachable manual-entry user path. Tests inject text with setText without making
the controls editable. Real start/name/founder-family logic runs; only the modal
founding prologue is suppressed. No saves, screenshots or annual CLI are used.
"""
import json
import os
import random

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication

from dynasty.app import DynastyApp


FIELDS = (
    ("dynasty_input", "dynasty", "dynasty_change_name"),
    ("emperor_input", "emperor", "emperor_change_name"),
    ("year_number_input", "yearNumber", "yearNumber_change_name"),
)
NORMAL_INPUTS = ("唐", "李承乾", "贞观")


@pytest.fixture
def make_game(monkeypatch):
    application = QApplication.instance() or QApplication([])
    assert application.platformName() == "offscreen"
    rng_state = random.getstate()
    windows = []

    def make():
        window = DynastyApp()
        windows.append(window)
        window.timer.stop()
        window.auto_run = False
        monkeypatch.setattr(window, "show_founding_prologue", lambda: None)
        assert all(getattr(window, field).isReadOnly() for field, _, _ in FIELDS)
        return window

    yield make
    for window in windows:
        for timer in window.findChildren(QTimer):
            timer.stop()
        window.close()
        window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    random.setstate(rng_state)


def start_with_inputs(game, inputs, monkeypatch):
    generated = {}
    for (field, attr, callback), raw in zip(FIELDS, inputs):
        control = getattr(game, field)
        control.setText(raw)  # Programmatic injection into the REAL read-only Qt field.
        assert control.text() == raw
        original = getattr(game, callback)

        def record_default(original=original, field=field, attr=attr):
            original()  # Observe, do not replace, the existing fallback generator.
            generated[attr] = getattr(game, field).text()

        monkeypatch.setattr(game, callback, record_default)
    random.seed(818)
    game.start_game_from_ui()
    assert all(getattr(game, field).isReadOnly() for field, _, _ in FIELDS)
    return generated


def assert_adopted(game, expected):
    assert {attr: getattr(game, attr) for _, attr, _ in FIELDS} == expected
    surname = game.infer_surname_from_name(expected["emperor"])
    assert game.emperor_firstname == surname
    assert surname and not any(char.isspace() for char in surname)
    founder = game.get_person_by_id(game.current_emperor_pid)
    assert founder.name == expected["emperor"]
    assert founder.name in game.used_emperor_names
    assert founder.name in game.used_person_names
    father = game.get_person_by_id(founder.father_id)
    family_ids = {father.id, *father.children, *founder.children}
    assert all(game.get_person_by_id(pid).name.startswith(surname) for pid in family_ids)
    assert expected["yearNumber"] in game.used_nianhao
    assert game.current_emperor_nianhao_history[0]["nianhao"] == expected["yearNumber"]
    assert game.stacked_widget.currentIndex() == 1
    print(json.dumps({"adopted": expected, "surname": surname,
                      "family": [game.get_person_by_id(pid).name
                                 for pid in sorted(family_ids)]}, ensure_ascii=False))


@pytest.mark.parametrize("field_index", range(3), ids=["dynasty", "emperor", "era"])
@pytest.mark.parametrize("raw", ["  李  ", "\t唐\n", " \t\n ", "李承乾", " 宇文邕 "],
                         ids=["spaces", "tab-newline", "whitespace-only", "normal", "compound"])
def test_programmatic_readonly_input_is_normalized(make_game, monkeypatch, field_index, raw):
    game = make_game()
    inputs = list(NORMAL_INPUTS)
    inputs[field_index] = raw
    generated = start_with_inputs(game, inputs, monkeypatch)
    target_attr = FIELDS[field_index][1]
    assert set(generated) == ({target_attr} if not raw.strip() else set())
    expected = {attr: value.strip() if value.strip() else generated[attr].strip()
                for (_, attr, _), value in zip(FIELDS, inputs)}
    assert_adopted(game, expected)
    if raw.strip():
        # Adoption is normalized without rewriting the read-only preview widget.
        assert getattr(game, FIELDS[field_index][0]).text() == raw


@pytest.mark.parametrize("inputs", [
    ("  唐  ", "\t李承乾\n", " 贞观 "),
    (" \t\n ", " \t\n ", " \t\n "),
], ids=["padded-versus-clean", "whitespace-versus-empty-defaults"])
def test_normalization_keeps_default_branches_family_and_rng(make_game, monkeypatch, inputs):
    snapshots = []
    for values in (inputs, tuple(value.strip() for value in inputs)):
        game = make_game()
        generated = start_with_inputs(game, values, monkeypatch)
        expected = {attr: value.strip() if value.strip() else generated[attr].strip()
                    for (_, attr, _), value in zip(FIELDS, values)}
        assert_adopted(game, expected)
        snapshots.append((expected, generated, game.emperor_firstname,
                          [(p.id, p.name, p.father_id, p.mother_id, p.children[:])
                           for p in game.people], random.getstate()))
    assert snapshots[0] == snapshots[1]
