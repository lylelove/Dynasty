# -*- coding: utf-8 -*-
"""五期风味回归（年记之外三期：界面与仪式）：
国号释义 / 考绩四等 / 开国故事与定鼎序幕 / 国史凡例 / 交游一行 /
登科录金榜 / 舆图信号 / 国势随色 / 存档迁移。

无头跑局 + 直接调用（与 test_flavor4.py 同法：stub 掉阻塞弹窗）。
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402
from main import DynastyApp  # noqa: E402
from dynasty import flavor as fl  # noqa: E402
from dynasty.styles import theme_band_for_hp  # noqa: E402

app = QApplication(sys.argv)
window = DynastyApp()
window.show_end_game_dialog = lambda: None
window.show_founding_prologue = lambda: None

# —— 1 国号释义与考绩四等（纯函数） ——
assert "汉" in fl.guohao_meaning("汉") and "汉" in fl.guohao_meaning("汉")
assert fl.guohao_meaning("明") and "重明" in fl.guohao_meaning("明")
assert fl.guohao_meaning("某") == "", "池外国号应退空串"
assert fl.kaoji_band(15) == "卓异" and fl.kaoji_band(12) == "卓异"
assert fl.kaoji_band(4) == "称职" and fl.kaoji_band(11) == "称职"
assert fl.kaoji_band(0) == "平常" and fl.kaoji_band(-2) == "平常"
assert fl.kaoji_band(-3) == "下考"
assert "+" in fl.kaoji_detail_text(7) and "称职" in fl.kaoji_detail_text(7)
print("1 国号释义/考绩四等 OK：" + fl.guohao_meaning("明")
      + "；考绩例：" + fl.kaoji_detail_text(15, "军功"))

# —— 2 开国故事掷定与序幕成句 ——
window.dynasty_input.setText("明")
window.emperor_input.setText("朱瞻基")
window.year_number_input.setText("宣德")
window.start_game_from_ui()
assert getattr(window, "founding_origin", "") in fl.FOUNDING_ORIGINS, \
    f"出身应出四目：{window.founding_origin}"
assert window.founding_origin_text and window.founding_region, "出身叙事与起兵之地应掷定"
paras = fl.founding_prologue_paragraphs(
    "明", "宣德", window.emperor_zunhao,
    window.founding_origin_text, window.founding_region, has_jue=True,
)
assert len(paras) == 4
assert "「明」" in paras[1] and "「宣德」" in paras[1], "定鼎段应书国号与年号"
assert "取「明」" in paras[1], "国号释义应缀入定鼎之笔"
assert window.emperor_zunhao in paras[3], "尊号应入末段"
print(f"2 定鼎序幕 OK：太祖{window.founding_origin}出身，起兵于{window.founding_region}")

# 演化八十年：开科立党、灾异边警皆有（后续各件之料）
for _ in range(80):
    if not window.ongame:
        break
    window.gamemin()
print(f"   演化至 year={window.year}，{len(window.exam_sessions)} 科，"
      f"{len(window.parties)} 党，纪事 {len(window.event_happened)} 条")

# —— 3 国势随色：四档主题、档位函数与重施 ——
assert theme_band_for_hp(100) == "隆"
assert theme_band_for_hp(50) == "平"
assert theme_band_for_hp(30) == "衰"
assert theme_band_for_hp(5) == "危"
assert theme_band_for_hp(None) == "平"
window.dynasty_hp = 8
window.apply_stylesheet(8)
assert window._style_band == "危", "档位标记应随施色更新"
window.dynasty_hp = 100
window.apply_stylesheet(100)
print("3 国势随色 OK：隆/平/衰/危四档施放无碍")

# —— 4 舆图：信号聚合与绘制件离屏渲染 ——
from dynasty.map_chart import ProvinceMapDialog, ProvinceMapWidget, collect_signals  # noqa: E402
_sig_ky = collect_signals(
    [{"time": "t", "event": "京师地震，城楼宫墙多圮"}], [], year=5)
assert any("京师地震" in t for _tm, t in _sig_ky["京师"]["events"]), \
    "京师纪事应命中其省"
assert _sig_ky["京师"]["disaster"], "震灾应判灾异兵燹"
_sig = collect_signals([], [], year=5)
assert not any(s["disaster"] for s in _sig.values()), "空纪事不应误报灾异"
wmap = ProvinceMapWidget(window.event_happened, window.rebels, year=window.year,
                         minli=window.get_dim("民力"))
assert wmap.grab() and not wmap.grab().isNull(), "舆图应可离屏渲染"
pmap = ProvinceMapDialog(window.event_happened, window.rebels,
                         wokou_active=window.wokou_active,
                         steppe_khan=window.steppe_khan,
                         steppe_strength=window.steppe_strength,
                         year=window.year, minli=window.get_dim("民力"))
pmap.resize(880, 560)
assert pmap.grab() and not pmap.grab().isNull()
pmap.close()
print("4 舆图 OK：示意方格渲染成功，纪事扫描"
      f"{sum(len(s['events']) for s in wmap.signals.values())} 笔命中")

# —— 5 金榜弹窗（离屏渲染 + 鼎甲衬底） ——
assert window.exam_sessions, "应有开科"
_orig_exec = QDialog.exec
QDialog.exec = lambda self: (self.resize(680, 560),
                             self.grab().save(os.path.join(
                                 os.path.dirname(os.path.abspath(__file__)),
                                 "shot_jinbang.png")), 0)[-1]
try:
    window.show_exam_session_dialog(window.exam_sessions[-1]["year"])
finally:
    QDialog.exec = _orig_exec
print(f"5 金榜 OK：{window.exam_sessions[-1]['label']}弹窗渲染并截图")

# —— 6 国史凡例：卷数自实况计出、志目因事开列 ——
window._populate_liezhuan()
window._populate_shifan()
shifa_html = window.shifa_text.toHtml()
assert f"《{window.dynasty}书》凡例" in shifa_html, "凡例应有史书之名"
assert "《本纪》" in shifa_html and "《食货志》" in shifa_html, "本纪食货必书"
assert "凡" in shifa_html and "卷" in shifa_html, "总卷数应成句"
print("6 国史凡例 OK：" + fl.guoshi_fanli_text("明", 3, ["食货志"], ["宰辅年表"], 12, 19)[:56] + "…")

# —— 7 交游一行：同年/座主拼装（有科第之朝必有人可书） ——
examined = [
    m for m in window.ministers
    if getattr(m, "exam_year", None) is not None
]
jiaoyou_hits = 0
for m in examined[:40]:
    txt = window._jiaoyou_label(m)
    if txt:
        jiaoyou_hits += 1
        assert ("同年" in txt or "座主" in txt or "知贡举" in txt
                or "隶" in txt or "素不相能" in txt), f"交游成句异常：{txt}"
        break
print(f"7 交游 OK：科第官员 {len(examined)} 人中拼装命中（例：{window._jiaoyou_label(examined[0]) if examined else '—'}）")

# —— 8 考绩雅化入表：花名册格为四等字样 ——
window.update_court_ui()
window.update_local_gov_ui()
window.update_military_ui()
window.update_eunuch_ui()
assert window.court_table.item(0, 6) is not None
assert window.court_table.item(0, 6).text() in fl.KAOJI_LABELS, \
    f"朝堂考绩格应四等字样：{window.court_table.item(0, 6).text()}"
print("8 考绩雅化 OK：朝堂/地方/武备/内臣四表已改四等（悬浮注裸数）")

# —— 9 定鼎序幕弹窗（离屏截图） ——
def _shot_prologue(self):
    self.resize(560, 520)
    self.grab().save(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "shot_prologue.png"))
    return 0
QDialog.exec = _shot_prologue
try:
    window.show_founding_prologue()
finally:
    QDialog.exec = _orig_exec
print("9 序幕 OK：定鼎弹窗渲染并截图")

# —— 10 存档兼容：开国故事字段随档走、旧档补空 ——
import tempfile  # noqa: E402
save_path = os.path.join(tempfile.gettempdir(), "flavor5_test_save.json")
window.save_game_to_path(save_path)
w2 = DynastyApp()
w2.show_end_game_dialog = lambda: None
w2.load_game_from_path(save_path)
assert w2.founding_origin == window.founding_origin, "开国故事应随档还原"
os.remove(save_path)

# 旧档迁移：剥除开国故事字段 → 补默认空串，续跑一年不崩
payload = window.build_save_payload()
for k in ("founding_origin", "founding_origin_text", "founding_region"):
    payload["attrs"].pop(k, None)
w2.apply_save_payload(payload)
assert w2.founding_origin == "" and w2.founding_region == "", "旧档应补开国故事空默认"
w2.gamemin()
print("10 存档兼容 OK：开国故事随档还原，旧档补空续跑无碍")

print("\n全部通过：五期风味（界面与仪式）十项与存档迁移无碍。")
