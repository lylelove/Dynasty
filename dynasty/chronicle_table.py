# -*- coding: utf-8 -*-
"""Width-aware row sizing for chronicles containing clickable rich-text labels."""

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QTableWidget


class ChronicleTable(QTableWidget):
    """Fit wrapped cell widgets after Qt has laid out the stretched columns.

    QTableWidget.resizeRowsToContents() uses QLabel.sizeHint(), not its
    heightForWidth(), so it cannot size these rich-text cells correctly on its
    own. Defer sizing until cell geometry (including theme padding) is current.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._row_size_timer = QTimer(self)
        self._row_size_timer.setSingleShot(True)
        self._row_size_timer.timeout.connect(self._resize_wrapped_rows)
        self.horizontalHeader().sectionResized.connect(self._schedule_row_resize)

    def showEvent(self, event):
        super().showEvent(event)
        self._schedule_row_resize()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._schedule_row_resize()

    def _schedule_row_resize(self, *_args):
        self._row_size_timer.start(0)

    def _resize_wrapped_rows(self):
        if not self.isVisible():
            return
        minimum = self.verticalHeader().defaultSectionSize()
        for row in range(self.rowCount()):
            label = self.cellWidget(row, 1)
            if label is None or label.width() <= 0:
                continue
            # Measure the actual space consumed by grid lines and QSS item
            # padding instead of hard-coding a particular theme's margins.
            inset = max(0, self.rowHeight(row) - label.height())
            height = max(minimum, label.heightForWidth(label.width()) + inset)
            if self.rowHeight(row) != height:
                self.setRowHeight(row, height)
