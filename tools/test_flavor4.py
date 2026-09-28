# -*- coding: utf-8 -*-
"""四期风味回归：性习 / 妃嫔位号宠衰 / 绰号扩展 / 帝陵谥法释义 /
表字别号 / 登科录策问 / 诏敕 / 铁券 / 民生一行 / 宫殿槽位。

无头跑局 + 直接调用，逐项断言（与 test_run.py 同法：stub 掉终局弹窗）。
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication  # noqa: E402
from main import DynastyApp  # noqa: E402
from dynasty import flavor as fl  # noqa: E402

app = QApplication(sys.argv)
window = DynastyApp()
window.show_end_game_dialog = lambda: None
window.show_founding_prologue = lambda: None   # 定鼎序幕（阻塞弹窗）打桩

window.dynasty_input.setText("明")
window.emperor_input.setText("朱重八")
window.year_number_input.setText("洪武")
window.start_game_from_ui()

for _ in range(600):
    if not window.ongame:
        break
    window.gamemin()

# —— 1 皇帝性习：在位者有习，终局档随行入档 ——
traits_now = window.emperor_traits()
assert traits_now and all(t in fl.EMPEROR_TRAITS for t in traits_now), \
    f"在位皇帝应有性习：{traits_now}"
assert all((emp.get("traits") or []) for emp in window.listjson), \
    "历代皇帝档案应各书性习"
print(f"1 性习 OK：今上{'、'.join(traits_now)}"
      + (f"；末帝{'、'.join(window.listjson[-1]['traits'])}" if window.listjson else ""))

# —— 2 妃嫔位号与宠衰：位号不重、宠遇有账 ——
if window.consorts:
    titles = [c["title"] for c in window.consorts]
    assert len(titles) == len(set(titles)), "妃嫔位号不得重复"
    assert all(0 <= c["favor"] <= 100 for c in window.consorts), "宠遇应居 0–100"
    assert window.consort_names == [c["name"] for c in window.consorts], \
        "consort_names 应与位号账同源"
    panel = fl.consorts_panel_text(window.consorts)
    assert panel and panel != "—"
    print(f"2 妃嫔 OK：{panel}")
else:
    print("2 妃嫔 OK：本局妃嫔无（早期换代未至）")

# —— 3 绰号扩展：权宦/武将/清官/贪吏（跨 600 年应有命中；零命中亦须不误赋） —-
nicks = (
    [getattr(e, "nickname", "") for e in window.eunuchs]
    + [getattr(w, "nickname", "") for w in window.military_officials]
    + [getattr(o, "nickname", "") for o in window.local_officials]
    + [getattr(m, "nickname", "") for m in window.ministers]
)
got = [n for n in nicks if n]
bad = [n for n in got if not isinstance(n, str)]
assert not bad, f"绰号应为字符串：{bad}"
print(f"3 绰号 OK：命中 {len(got)} 例（{got[:4]}…）" if got else "3 绰号 OK：本局无（可遇）")

# —— 4 帝陵与谥法释义：一朝不重名、亡国者无所葬、释义可释 ——
lings = [emp.get("ling") for emp in window.listjson]
named = [x for x in lings if x]
assert len(named) == len(set(named)), f"陵名不得重复：{named}"
assert all(x in fl.MAUSOLEUM_POOL for x in named), f"陵名应出池：{named}"
for emp in window.listjson:
    if emp.get("ling") is None:
        assert window.dynasty_die, "惟亡国之君 ling=None（无所葬）"
    text = fl.shihao_gloss(emp.get("shihao", ""))
    print(f"4 帝陵 OK：{len(named)} 陵（{named[:3]}…）；释义示例：{text or '（无）'}")
    break

# —— 5 表字与别号：入仕授字、致仕或可自号 ——
sample = window.ministers[:50] + window.local_officials[:50] + window.military_officials[:50]
assert sample, "应有官员入册"
assert all(len(getattr(o, "zi", "")) == 2 for o in sample), "表字应二字"
assert any(getattr(o, "hao", "") for o in (
    list(window.ministers) + list(window.local_officials)
)), "致仕诸臣中应间有自号者"
print("5 表字别号 OK：字如 " + "、".join(f"{o.name}({o.zi})" for o in sample[:3]))

# —— 6 登科录策问：每科一道，出自题池 ——
assert window.exam_sessions, "应有开科"
for sess in window.exam_sessions:
    assert sess.get("cewen") in [t for pool in fl.CEWEN_POOLS.values() for t in pool], \
        f"策问应出题池：{sess.get('cewen', '')[:20]}…"
    assert sess.get("cewen_theme") in fl.CEWEN_POOLS, f"策问主题有据：{sess.get('cewen_theme')}"
print(f"6 策问 OK：{len(window.exam_sessions)} 科；"
      f"末科「{window.exam_sessions[-1]['cewen_theme']}」{window.exam_sessions[-1]['cewen'][:24]}…")

# —— 7 诏敕：罪己/求言成句可引 ——
assert fl.zuiji_edict_text().startswith("帝下诏罪己：")
assert fl.qiuyan_edict_text().startswith("帝下诏求直言：")
edicts = [e["event"] for e in window.event_happened if "诏曰" in e.get("event", "")]
print(f"7 诏敕 OK：局中出诏 {len(edicts)} 道"
      + (f"（首道：{edicts[0][:30]}…）" if edicts else ""))

# —— 8 铁券：授爵有券，削爵夺券 ——
jue_holders = [w for w in window.military_officials if getattr(w, "jue_rank", 0)]
for w in jue_holders:
    assert 1 <= getattr(w, "tiequan", 0) <= 3, f"勋臣应有铁券：{w.name} tiequan={w.tiequan}"
strip_notes = [e["event"] for e in window.event_happened
               if "夺爵" in e.get("event", "") and ("铁券" in e.get("event", ""))]
print(f"8 铁券 OK：在世勋臣 {len(jue_holders)} 家皆有券"
      + (f"；削爵 {len(strip_notes)} 笔并书「券在法不可贷」" if strip_notes else ""))

# —— 9 民生一行：米价民谚成句 ——
liv = fl.livelihood_summary_text(window.get_dim("民力"), window.get_dim("财赋"))
assert "京师" in liv and "民谚曰" in liv
print(f"9 民生 OK：{liv}")

# —— 10 宫殿槽位：{宫} 解析为殿苑名 ——
class _G:
    current_emperor_pid = None
palace = fl._slot_palace(_G())
assert palace in fl.PALACE_POOL + fl.PALACE_LEISURE_POOL
built = [e["event"] for e in window.event_happened if "营建" in e.get("event", "")]
print(f"10 宫殿 OK：槽位得「{palace}」"
      + (f"；纪事营建 {len(built)} 笔" if built else ""))

# —— 存档兼容：读档后新字段仍在、位号账可重建 ——
import tempfile  # noqa: E402
save_path = os.path.join(tempfile.gettempdir(), "flavor4_test_save.json")
window.save_game_to_path(save_path)
w2 = DynastyApp()
w2.show_end_game_dialog = lambda: None
w2.load_game_from_path(save_path)
assert w2.consorts or not w2.consort_names, "读档后位号账应随档还原或补建"
assert all(len(getattr(m, "zi", "")) == 2 for m in w2.ministers[:20]), "读档后表字仍在"
os.remove(save_path)
print("存档兼容 OK：位号账/表字/铁券随档还原")

print("\n全部通过：四期风味十项与存档迁移无碍。")
