# -*- coding: utf-8 -*-
"""党争页 UI 截图自测（QT_QPA_PLATFORM=offscreen）：党争页 + 党派详情弹窗。"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QDialog
from PySide6.QtCore import QTimer

from main import DynastyApp

app = QApplication(sys.argv)
window = DynastyApp()
window.show_end_game_dialog = lambda: None
window.dynasty_input.setText("明")
window.emperor_input.setText("朱瞻基")
window.year_number_input.setText("宣德")
window.start_game_from_ui()

# 演化至党争有料（立党 + 若干纪事）
for _ in range(600):
    if not window.ongame:
        break
    window.gamemin()
    if len(window.party_events) >= 8 and len(window.parties) >= 1:
        break

print("year:", window.year, "parties:", len(window.parties),
      "events:", len(window.party_events),
      "people-bearing:", sum(1 for e in window.party_events if e.get("people")))
assert window.party_events and window.parties, "need parties & events to shoot"

# 页面：切到党争 Tab 并渲染
window.update_party_ui()
for i in range(window.tabs.count()):
    if window.tabs.tabText(i) in ("朋党", "党争"):
        window.tabs.setCurrentIndex(i)
        break
window.tab_party.resize(1280, 760)
window.tab_party.grab().save("tools/party_tab.png")

# 弹窗：exec 打桩 → 渲染完成后抓图关闭
pid = window.parties[0].id
def fake_exec(self):
    self.resize(820, 700)
    self.grab().save("tools/party_dialog.png")
    return 0
QDialog.exec = fake_exec
window.show_party_detail_dialog(pid)
print("SHOTS_SAVED")
