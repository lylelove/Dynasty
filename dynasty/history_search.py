# -*- coding: utf-8 -*-
"""Current-game history aggregation, filtering and the History Hall dialog."""

import html

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QGridLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QTextBrowser, QWidget,
)

from dynasty import flavor as fl
from dynasty.dialogs import setup_popup_shell


ALL_FILTER = "全部"
SOURCES = ("天下纪事", "朋党纪事")
CATEGORIES = ("灾", "丧", "军", "贺", "其他")


def _as_year(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return None


def collect_history_events(game):
    """Return a read-only-style normalized snapshot of this game's event ledgers.

    Old records are intentionally treated as dictionaries with optional fields;
    nothing is written back to the save or to the live game state.
    """
    time_years = {}
    for entry in getattr(game, "dynasty_hp_history", None) or ():
        if not isinstance(entry, dict):
            continue
        time_value = entry.get("time")
        year_value = _as_year(entry.get("year"))
        if time_value and year_value is not None:
            time_years.setdefault(str(time_value), year_value)

    raw_records = []
    sequence = 0
    ledger = getattr(game, "event_happened", None) or ()
    for record in ledger:
        if not isinstance(record, dict):
            continue
        text = record.get("event")
        if not isinstance(text, str) or not text.strip():
            continue
        raw_records.append((sequence, "天下纪事", record))
        sequence += 1

    for record in getattr(game, "party_events", None) or ():
        if not isinstance(record, dict):
            continue
        text = record.get("event")
        if not isinstance(text, str) or not text.strip():
            continue
        raw_records.append((sequence, "朋党纪事", record))
        sequence += 1

    # A notable party event is copied to both ledgers. Merge exact duplicates,
    # but keep same-text events from different known years distinct.
    grouped = {}
    for order, source, record in raw_records:
        time_value = record.get("time")
        time_text = str(time_value) if time_value not in (None, "") else ""
        year = _as_year(record.get("year"))
        if year is None:
            year = time_years.get(time_text)
        people = record.get("people")
        identity = tuple(sorted({
            str(person.get("id")) for person in people
            if isinstance(person, dict) and person.get("id") is not None
        })) if isinstance(people, list) else ()
        # Keep explicitly different participants separate even when their
        # display-time and wording coincide; anonymous legacy copies still
        # deduplicate with other anonymous copies.
        key = (time_text, record["event"], identity or None)
        grouped.setdefault(key, []).append((order, source, record, year))

    normalized = []
    for (time_text, text, _identity), entries in grouped.items():
        known_years = {entry[3] for entry in entries if entry[3] is not None}
        partitions = {}
        unknown = []
        for entry in entries:
            if entry[3] is None:
                unknown.append(entry)
            else:
                partitions.setdefault(entry[3], []).append(entry)
        if len(known_years) <= 1:
            combined = next(iter(partitions.values()), []) + unknown
            year_groups = [(next(iter(known_years), None), combined)]
        else:
            # No safe way to assign an undated copy when same display-time text
            # occurs in multiple years: keep it as its own anonymous record.
            year_groups = list(partitions.items())
            if unknown:
                year_groups.append((None, unknown))

        for year, bucket in year_groups:
            # Pair copies by occurrence within each source. This merges a
            # repeated copy across ledgers without erasing legitimate repeated
            # same-source events that happen to share time and wording.
            by_source = {}
            for entry in sorted(bucket, key=lambda value: value[0]):
                by_source.setdefault(entry[1], []).append(entry)
            occurrences = max((len(values) for values in by_source.values()), default=0)
            for occurrence in range(occurrences):
                copies = [values[occurrence] for values in by_source.values()
                          if occurrence < len(values)]

                # Prefer the richer copy while retaining all source labels.
                def richness(entry):
                    record = entry[2]
                    people = record.get("people")
                    people_count = len(people) if isinstance(people, list) else 0
                    return (
                        people_count,
                        bool(record.get("subject")) + bool(record.get("subject_role")),
                        bool(record.get("emperor")),
                        len(record),
                    )

                chosen = max(copies, key=richness)[2]
                sources = tuple(dict.fromkeys(entry[1] for entry in copies))
                category = fl.event_category(text) or "其他"
                normalized.append({
                    "year": year,
                    "time": time_text,
                    "event": text,
                    "emperor": str(chosen.get("emperor") or ""),
                    "subject": str(chosen.get("subject") or ""),
                    "subject_role": str(chosen.get("subject_role") or ""),
                    "party": str(chosen.get("party") or ""),
                    "people": [dict(person) for person in chosen.get("people", [])
                               if isinstance(person, dict)]
                              if isinstance(chosen.get("people"), list) else [],
                    "sources": sources,
                    "category": category,
                    "_order": min(entry[0] for entry in copies),
                })

    # Missing/legacy year fields sort after known years, in original ledger order.
    normalized.sort(key=lambda event: (
        event["year"] is None,
        event["year"] if event["year"] is not None else 0,
        event["_order"],
    ))
    for event in normalized:
        event.pop("_order", None)
    return normalized


def search_history_events(
    records, *, keyword="", person_role="", start_year=None, end_year=None,
    source=ALL_FILTER, category=ALL_FILTER,
):
    """Filter normalized events; all text fields use literal substring matching."""
    keyword = (keyword or "").strip().casefold()
    person_role = (person_role or "").strip().casefold()
    start_year = _as_year(start_year)
    end_year = _as_year(end_year)
    results = []
    for event in records:
        year = event.get("year")
        if start_year is not None and (year is None or year < start_year):
            continue
        if end_year is not None and (year is None or year > end_year):
            continue
        if source != ALL_FILTER and source not in event.get("sources", ()):
            continue
        if category != ALL_FILTER and event.get("category") != category:
            continue

        people = event.get("people") or []
        searchable = "\n".join((
            event.get("event", ""), event.get("time", ""),
            event.get("emperor", ""), event.get("subject", ""),
            event.get("subject_role", ""), event.get("party", ""),
            " ".join(str(person.get("name", "")) for person in people
                     if isinstance(person, dict)),
        )).casefold()
        if keyword and keyword not in searchable:
            continue
        if person_role and person_role not in searchable:
            continue
        results.append(event)
    return results


class HistorySearchDialog(QDialog):
    """Explicit-search dialog for all event ledgers in the active game."""

    personActivated = Signal(str)

    def __init__(self, game, parent=None):
        super().__init__(parent)
        self.game = game
        self.records = collect_history_events(game)
        self.setWindowTitle("史馆 · 本局全局检索")
        body, _footer = setup_popup_shell(self, 980, 700, scrollable=False)
        self._build_ui(body)

    def _build_ui(self, body):
        controls = QWidget()
        grid = QGridLayout(controls)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(7)

        self.keyword_input = QLineEdit()
        self.keyword_input.setPlaceholderText("纪事文字、人物名、官职或年号")
        self.keyword_input.setClearButtonEnabled(True)
        self.person_role_input = QLineEdit()
        self.person_role_input.setPlaceholderText("按人物/官职文字匹配；同名不作身份判断")
        self.person_role_input.setClearButtonEnabled(True)
        self.start_year_input = QLineEdit()
        self.start_year_input.setPlaceholderText("不限")
        self.start_year_input.setMaximumWidth(100)
        self.end_year_input = QLineEdit()
        self.end_year_input.setPlaceholderText("不限")
        self.end_year_input.setMaximumWidth(100)
        self.source_combo = QComboBox()
        self.source_combo.addItems([ALL_FILTER, *SOURCES])
        self.category_combo = QComboBox()
        self.category_combo.addItems([ALL_FILTER, *CATEGORIES])
        self.search_button = QPushButton("检索")
        self.search_button.setObjectName("primary_btn")

        grid.addWidget(QLabel("关键词"), 0, 0)
        grid.addWidget(self.keyword_input, 0, 1, 1, 3)
        grid.addWidget(QLabel("人物/官职"), 0, 4)
        grid.addWidget(self.person_role_input, 0, 5, 1, 3)
        grid.addWidget(QLabel("起年"), 1, 0)
        grid.addWidget(self.start_year_input, 1, 1)
        grid.addWidget(QLabel("止年"), 1, 2)
        grid.addWidget(self.end_year_input, 1, 3)
        grid.addWidget(QLabel("来源"), 1, 4)
        grid.addWidget(self.source_combo, 1, 5)
        grid.addWidget(QLabel("类别"), 1, 6)
        grid.addWidget(self.category_combo, 1, 7)
        grid.addWidget(self.search_button, 0, 8, 2, 1)
        body.addWidget(controls)

        self.hint_label = QLabel(
            "人物/官职条件按纪事文本及旧档人物、身份字段作字面匹配；"
            "不据同名推断人物身份。仅明确且可核验的人物 ID 可点开详情。"
        )
        self.hint_label.setObjectName("hint_label")
        self.hint_label.setWordWrap(True)
        body.addWidget(self.hint_label)

        self.count_label = QLabel("输入条件后检索；范围为当前一局的天下与朋党纪事")
        self.count_label.setObjectName("hint_label")
        body.addWidget(self.count_label)
        self.empty_label = QLabel("暂无匹配纪事")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.hide()
        body.addWidget(self.empty_label)

        self.results_table = QTableWidget()
        self.results_table.setColumnCount(4)
        self.results_table.setHorizontalHeaderLabels(["纪年", "来源", "类别", "纪事"])
        self.results_table.verticalHeader().setVisible(False)
        self.results_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.results_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.results_table.setSelectionMode(QTableWidget.SingleSelection)
        self.results_table.setWordWrap(False)
        self.results_table.horizontalHeader().setStretchLastSection(True)
        self.results_table.setColumnWidth(0, 200)
        self.results_table.setColumnWidth(1, 145)
        self.results_table.setColumnWidth(2, 65)
        body.addWidget(self.results_table, 3)

        self.detail_browser = QTextBrowser()
        self.detail_browser.setOpenExternalLinks(False)
        self.detail_browser.setMinimumHeight(125)
        body.addWidget(self.detail_browser, 2)

        self.search_button.clicked.connect(self.search)
        self.keyword_input.returnPressed.connect(self.search)
        self.person_role_input.returnPressed.connect(self.search)
        self.results_table.currentCellChanged.connect(self._show_selected_detail)
        self.detail_browser.anchorClicked.connect(
            lambda url: self.personActivated.emit(url.toString())
        )

    @staticmethod
    def _optional_year(field):
        value = field.text().strip()
        if not value:
            field.setToolTip("")
            return None, True
        try:
            year = int(value)
        except ValueError:
            field.setToolTip("请输入整数纪年，留空表示不限")
            return None, False
        field.setToolTip("")
        return year, True

    def search(self):
        start, start_ok = self._optional_year(self.start_year_input)
        end, end_ok = self._optional_year(self.end_year_input)
        if not start_ok or not end_ok:
            self.count_label.setText("纪年范围须为整数；留空表示不限")
            return
        if start is not None and end is not None and start > end:
            self.count_label.setText("起年不可晚于止年")
            return

        results = search_history_events(
            self.records,
            keyword=self.keyword_input.text(),
            person_role=self.person_role_input.text(),
            start_year=start,
            end_year=end,
            source=self.source_combo.currentText(),
            category=self.category_combo.currentText(),
        )
        self._results = results
        self.results_table.setRowCount(len(results))
        for row, event in enumerate(results):
            year = event.get("year")
            time_text = event.get("time") or "纪年未详"
            year_text = f"立国{year}年 · {time_text}" if year is not None else time_text
            values = (
                year_text,
                "、".join(event.get("sources") or ()) or "未知来源",
                event.get("category") or "其他",
                event.get("event") or "",
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 3:
                    item.setToolTip(str(value))
                self.results_table.setItem(row, column, item)

        count = len(results)
        self.count_label.setText(f"检得 {count} 条纪事")
        self.empty_label.setVisible(count == 0)
        self.results_table.setVisible(count > 0)
        self.detail_browser.clear()
        if count:
            self.results_table.selectRow(0)
            self._show_selected_detail(0, 0, -1, -1)

    def _verified_people_links(self, event):
        people = event.get("people") or []
        by_name = {}
        ambiguous = set()
        for person in people:
            if not isinstance(person, dict):
                continue
            oid = person.get("id")
            name = person.get("name")
            if oid is None or not isinstance(name, str) or not name:
                continue
            try:
                person_id = int(oid)
            except (TypeError, ValueError, OverflowError):
                continue
            resolver = getattr(self.game, "resolve_official_anywhere", None)
            holder = resolver(person_id) if callable(resolver) else None
            if holder is None or getattr(holder, "name", None) != name:
                continue
            if name in by_name and by_name[name] != person_id:
                ambiguous.add(name)
            else:
                by_name[name] = person_id
        return {name: oid for name, oid in by_name.items() if name not in ambiguous}

    def _show_selected_detail(self, row, _column, _previous_row, _previous_column):
        if row < 0 or row >= len(getattr(self, "_results", [])):
            self.detail_browser.clear()
            return
        event = self._results[row]
        links = self._verified_people_links(event)
        event_html = (self.game._names_to_links_html(event["event"], links)
                      if links and callable(getattr(self.game, "_names_to_links_html", None))
                      else html.escape(event["event"]))
        metadata = []
        if event.get("emperor"):
            metadata.append(f"皇帝：{event['emperor']}")
        if event.get("subject"):
            label = event["subject"]
            if event.get("subject_role"):
                label += f"（{event['subject_role']}）"
            metadata.append(f"当事：{label}")
        if event.get("party"):
            metadata.append(f"朋党：{event['party']}")
        if event.get("people"):
            names = "、".join(
                str(person.get("name")) for person in event["people"]
                if isinstance(person, dict) and person.get("name")
            )
            if names:
                metadata.append(f"人物账：{names}")
        info = "　·　".join(html.escape(value) for value in metadata)
        self.detail_browser.setHtml(
            f"<p><b>纪事：</b>{event_html}</p>"
            + (f"<p>{info}</p>" if info else "")
        )
