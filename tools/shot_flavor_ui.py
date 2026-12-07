# -*- coding: utf-8 -*-
"""风味化 UI 截图自测（QT_QPA_PLATFORM=offscreen）：
今上椒房面板 / 朝堂武备形势行 / 朝臣弹窗（性情·绰号·生平纪略）/
国运图（灾异嘉祥标记）/ 终局名臣列传。输出至 tools/*.png。"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication, QDialog

from main import DynastyApp

app = QApplication(sys.argv)
window = DynastyApp()
window.show_end_game_dialog = lambda: None
window.show_founding_prologue = lambda: None
window.dynasty_input.setText("明")
window.emperor_input.setText("朱瞻基")
window.year_number_input.setText("宣德")
window.start_game_from_ui()

# 演化至中年（灾异嘉祥、党争、权臣绰号大概率已现）
for _ in range(140):
    if not window.ongame:
        break
    window.gamemin()
print("year:", window.year, "parties:", len(window.parties),
      "chronicle:", len(window.event_happened))

# 展示用：给首辅挂一个绰号（權臣绰号触发条件苛刻，截图须有料可看）
shoufu = window.get_shoufu()
if shoufu is not None and not getattr(shoufu, "nickname", ""):
    shoufu.nickname = "刘棉花"
window.update_ui()

# —— 今上 Tab（椒房面板）——
for i in range(window.tabs.count()):
    if window.tabs.tabText(i) == "今上":
        window.tabs.setCurrentIndex(i)
        break
window.update_ui()
window.tab2.resize(1280, 760)
window.tab2.grab().save("tools/shot_tab2_harem.png")

# —— 朝堂 Tab（形势行 + 九品能力列）——
for i in range(window.tabs.count()):
    if window.tabs.tabText(i) == "朝堂":
        window.tabs.setCurrentIndex(i)
        break
window.update_court_ui()
window.update_eunuch_ui()
window.tab6.resize(1280, 760)
window.tab6.grab().save("tools/shot_tab6_court.png")

# —— 武备 Tab（形势行）——
for i in range(window.tabs.count()):
    if window.tabs.tabText(i) == "武备":
        window.tabs.setCurrentIndex(i)
        break
window.update_military_ui()
window.tab8.resize(1280, 760)
window.tab8.grab().save("tools/shot_tab8_military.png")

# —— 朝臣详情弹窗（性情 / 绰号 / 生平纪略）——
def fake_exec(self):
    self.resize(620, 760)
    self.grab().save("tools/shot_minister_dialog.png")
    return 0

_orig_exec = QDialog.exec
QDialog.exec = fake_exec
try:
    window.show_minister_detail_dialog(shoufu.id)
finally:
    QDialog.exec = _orig_exec

# —— 国运图（灾异朱点 / 嘉祥金点）——
from dynasty.fortune_chart import FortuneChartDialog
fchart = FortuneChartDialog(
    window.dynasty_hp_history, window.dynasty,
    markers=window._fortune_chart_markers())
fchart.resize(900, 560)
fchart.grab().save("tools/shot_fortune_chart.png")
fchart.close()

# —— 终局名臣列传 ——
window._populate_liezhuan()
window.end_game_tabs.setCurrentIndex(2)
window.end_game_dialog.resize(900, 620)
window.end_game_dialog.grab().save("tools/shot_end_bio.png")
window.end_game_dialog.close()

print("SHOTS_SAVED")
