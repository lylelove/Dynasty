"""最小剿抚题本；只展示数据、发出选择，不结算也不嵌套事件循环。"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QLabel, QPushButton

from dynasty.dialogs import setup_popup_shell


class RebelDecisionDialog(QDialog):
    choiceMade = Signal(str)

    def __init__(self, rebel, year, parent=None):
        super().__init__(parent)
        self.setWindowTitle("义军剿抚 · 待决题本")
        self.setWindowModality(Qt.WindowModal)
        layout, footer = setup_popup_shell(self, 560, 350, close_text=None)
        self.prompt = QLabel(
            f"第 {year} 年 · {rebel.region}{rebel.leader_name}部可议受抚\n"
            f"兵势 {rebel.strength:.1f}；民力已复，原有议抚判定已通过。"
        )
        self.prompt.setObjectName("section_label")
        self.prompt.setWordWrap(True)
        layout.addWidget(self.prompt)
        hint = QLabel(
            "年度已暂停在义军阶段，度支尚未关账。\n"
            "受抚：赦罪散众，民力 +1，不另收剿饷。\n"
            "继续会剿：不受抚，沿原规则消长；兵势达到 30 才交战，"
            "胜负、军功与剿饷均沿用原结算，低兵势仍可能自然星散。\n"
            "关闭、Esc 或稍后再议均保留待决；可关闭后手动存档。"
        )
        hint.setObjectName("hint_label")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.amnesty_btn = QPushButton("受抚")
        self.amnesty_btn.setObjectName("primary_btn")
        self.suppress_btn = QPushButton("继续会剿")
        self.defer_btn = QPushButton("稍后再议")
        for choice, button in (("amnesty", self.amnesty_btn),
                               ("suppress", self.suppress_btn)):
            button.setAutoDefault(False)
            button.clicked.connect(lambda _checked=False, value=choice: self._choose(value))
            footer.addWidget(button)
        self.defer_btn.setAutoDefault(False)
        self.defer_btn.clicked.connect(self.reject)
        footer.addWidget(self.defer_btn)

    def _choose(self, choice):
        if not self.amnesty_btn.isEnabled():
            return
        self.amnesty_btn.setEnabled(False)
        self.suppress_btn.setEnabled(False)
        self.choiceMade.emit(choice)
