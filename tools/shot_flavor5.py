# -*- coding: utf-8 -*-
"""五期风味 UI 截图自测（窗口从不 show，grab 离屏渲染；中文字体走系统）：
开始页取义行 / 定鼎序幕（开局即拍）/ 舆图 / 登科录金榜 / 国史凡例 /
国势随色（危·隆两档）。输出至 tools/shot5_*.png。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication, QDialog

from main import DynastyApp
from dynasty.models import RebelArmy
from dynasty.map_chart import ProvinceMapDialog

HERE = os.path.dirname(os.path.abspath(__file__))
app = QApplication(sys.argv)
window = DynastyApp()
window.show_end_game_dialog = lambda: None

# —— 0 开始页取义行（另换后即释义） ——
window.dynasty_input.setText("明")
window.emperor_input.setText("朱瞻基")
window.yearNumber_change_name()
window.update_start_meaning_hint()
window.start_screen.resize(720, 640)
window.start_screen.grab().save(os.path.join(HERE, "shot5_start.png"))

# —— 1 定鼎序幕：开局即弹，随开随拍（真实流程） ——
def shot_prologue(self):
    self.resize(560, 540)
    self.grab().save(os.path.join(HERE, "shot5_prologue.png"))
    return 0
_orig_exec = QDialog.exec
QDialog.exec = shot_prologue
try:
    window.start_game_from_ui()
finally:
    QDialog.exec = _orig_exec

for _ in range(120):
    if not window.ongame:
        break
    window.gamemin()
window.update_ui()
print("year:", window.year, "hp:", round(window.dynasty_hp, 1),
      "exams:", len(window.exam_sessions), "rebels:", len(window.rebels))

# —— 2 舆图（无流寇之局则造两股演示旗，仅入截图不入真局） ——
shot_rebels = [
    r for r in window.rebels if r.status == "猖獗"
]
if not shot_rebels:
    shot_rebels = [
        RebelArmy(1, "李自成式", 7, "陕西", "均田免赋", window.year - 3),
        RebelArmy(2, "张连峰", 5, "河南", "摧富益贫", window.year - 1),
    ]
pmap = ProvinceMapDialog(
    window.event_happened, shot_rebels,
    wokou_active=True,
    steppe_khan=window.steppe_khan or "阿鲁台式",
    steppe_strength=max(window.steppe_strength, 70.0),
    year=window.year, minli=window.get_dim("民力"),
)
pmap.resize(880, 560)
pmap.grab().save(os.path.join(HERE, "shot5_map.png"))
pmap.close()

# —— 3 金榜（末科登科录） ——
def shot_jinbang(self):
    self.resize(680, 560)
    self.grab().save(os.path.join(HERE, "shot5_jinbang.png"))
    return 0
QDialog.exec = shot_jinbang
try:
    window.show_exam_session_dialog(window.exam_sessions[-1]["year"])
finally:
    QDialog.exec = _orig_exec

# —— 4 国史凡例（终局第四签） ——
window._populate_liezhuan()
window._populate_shifan()
window.end_game_tabs.setCurrentIndex(3)
window.end_game_dialog.resize(860, 620)
window.end_game_dialog.grab().save(os.path.join(HERE, "shot5_shifan.png"))

# —— 5 国势随色：危档 vs 隆档主界面 ——
window.dynasty_hp = 8
window.apply_stylesheet(8)
window.main_game_screen.resize(1180, 760)
window.main_game_screen.grab().save(os.path.join(HERE, "shot5_theme_danger.png"))
window.dynasty_hp = 95
window.apply_stylesheet(95)
window.main_game_screen.grab().save(os.path.join(HERE, "shot5_theme_gold.png"))
# 还原当岁档位
window.apply_stylesheet(window.dynasty_hp)

print("SHOTS_SAVED")
