# -*- coding: utf-8 -*-
"""Shared shell for application pop-up dialogs."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QTabWidget,
    QVBoxLayout, QWidget,
)


def create_popup_dialog(
    parent, title, width, height, *, scrollable=True, close_text="关闭",
):
    """Create a consistently padded dialog with a separate, fixed footer.

    Long popup content belongs in the scrollable body, while actions stay in the
    footer. Dialogs whose content already owns its scrolling (charts and detail
    tabs) can opt out of the outer scroll area without changing the shell.
    Returns ``(dialog, body_layout, footer_layout)``.
    """
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    body_layout, footer_layout = setup_popup_shell(
        dialog, width, height, scrollable=scrollable, close_text=close_text,
    )
    return dialog, body_layout, footer_layout


def setup_popup_shell(dialog, width, height, *, scrollable=True, close_text="关闭"):
    """Apply the shared popup shell to an existing QDialog or subclass."""
    dialog.resize(width, height)

    outer = QVBoxLayout(dialog)
    outer.setContentsMargins(10, 10, 10, 10)
    outer.setSpacing(8)

    content = QWidget()
    content.setObjectName("popup_content")
    body_layout = QVBoxLayout(content)
    body_layout.setContentsMargins(2, 2, 2, 2)
    body_layout.setSpacing(10)

    if scrollable:
        scroll = QScrollArea()
        scroll.setObjectName("popup_scroll")
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)
    else:
        outer.addWidget(content, 1)

    footer_layout = QHBoxLayout()
    outer.addLayout(footer_layout)
    if close_text:
        close_button = QPushButton(close_text)
        close_button.clicked.connect(dialog.accept)
        footer_layout.addStretch(1)
        footer_layout.addWidget(close_button, 0, Qt.AlignRight)

    return body_layout, footer_layout


def create_detail_dialog(parent, title, width, height, tab_titles):
    """Create the shared tabbed person-detail dialog.

    Each detail caller supplies only its own fields, career table and chronicle
    entries. The shell owns the window frame, tabs, spacing and close button so
    every person type looks and behaves the same. Returns ``(dialog, pages)``
    where ``pages`` maps each tab title to that page's layout.
    """
    dialog, body, _footer = create_popup_dialog(
        parent, title, width, height, scrollable=False,
    )
    tabs = QTabWidget()
    tabs.setObjectName("person_detail_tabs")
    body.addWidget(tabs, 1)

    pages = {}
    for title_text in tab_titles:
        page = QWidget()
        page.setObjectName("person_detail_page")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)
        tabs.addTab(page, title_text)
        pages[title_text] = layout
    return dialog, pages


def add_detail_heading(layout, title):
    """Add a section heading inside a detail page."""
    heading = QLabel(title)
    heading.setObjectName("section_label")
    heading.setMaximumHeight(48)
    layout.addWidget(heading)
    return heading


def keep_detail_table_visible(table, minimum=160):
    """Keep career tables visible; long histories scroll inside the table."""
    table.setMinimumHeight(minimum)
    table.setMaximumHeight(480)
