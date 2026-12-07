# -*- coding: utf-8 -*-
"""党争页人名链接逻辑自测（无界面）：linkify / 反查兜底 / 同名择一。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dynasty.app import DynastyApp


class FakeOfficial:
    def __init__(self, oid, name, birth, death=-1, alive=True):
        self.id = oid
        self.name = name
        self.birth_year = birth
        self.death_year = death
        self.is_alive = alive


def make_game():
    class Harness:      # 仅承载纯逻辑方法，绕开 Qt 窗口初始化
        pass

    for m in ("_linkify_names_html", "_names_to_links_html",
              "_official_name_index", "_pick_holder_id", "_person_anchor"):
        attr = getattr(DynastyApp, m)
        setattr(Harness, m, staticmethod(attr) if m == "_person_anchor" else attr)
    g = Harness()
    g.year = 120
    g.ministers = [
        FakeOfficial(1, "王安石", 90),
        FakeOfficial(2, "王安", 95),
        FakeOfficial(3, "李纲", 100),
    ]
    g.local_officials = [FakeOfficial(4, "赵秉忠", 80, death=110, alive=False)]
    g.military_officials = [FakeOfficial(5, "李成梁", 70)]
    g.eunuchs = [FakeOfficial(6, "魏朝", 88)]
    g._official_name_index_cache = None
    return g


def show(label, html_text):
    print(f"{label}: {html_text}")


def test_person_links():
    g = make_game()

    # 1) 新档：事件落账 people，精确链接（含重名分布核验）
    ev_html = g._linkify_names_html(
        "王安石以声气相求，与李纲等相结，遂成「东林党」。",
        people=[{"id": 1, "name": "王安石"}, {"id": 3, "name": "李纲"}],
        year=120,
    )
    show("people账", ev_html)
    assert 'href="person:1"' in ev_html and "王安石" in ev_html
    assert 'href="person:3"' in ev_html
    assert "「东林党」" in ev_html

    # 2) 旧档兜底：无 people，滑窗反查；长名优先（王安石 不被 王安 吃掉）
    fb_html = g._linkify_names_html("王安石攻李成梁不克，反遭切责。", None, 120)
    show("兜底长名", fb_html)
    assert 'href="person:1"' in fb_html, "长名应优先于短名 王安"
    assert 'href="person:5"' in fb_html

    # 3) 兜底短名：只有 王安 在场时命中 王安
    fb2 = g._linkify_names_html("王安自附于东林党门下。", None, 120)
    show("兜底短名", fb2)
    assert 'href="person:2"' in fb2

    # 4) 同名择一：赵秉忠卒于 110，120 年的纪事不应链到亡者（无同名者时仍链）
    fb3 = g._linkify_names_html("赵秉忠坐以「不谨」论黜。", None, 120)
    show("卒者命中", fb3)
    assert 'href="person:4"' in fb3

    # 5) 同名多人：构造两个 王安，事件当年在世者优先
    g.ministers.append(FakeOfficial(7, "王安", 30))
    fb4 = g._linkify_names_html("王安坐以「浮躁」论黜。", None, 120)
    show("同名择优", fb4)
    assert 'person:2' in fb4 and 'person:7' not in fb4
    fb5 = g._linkify_names_html("王安坐以「浮躁」论黜。", None, 35)  # 旧档事件当年 only 7 已生
    g2 = make_game()
    g2.ministers.append(FakeOfficial(7, "王安", 30, death=40, alive=False))
    fb5 = g2._linkify_names_html("王安坐以「浮躁」论黜。", None, 35)
    show("同名按年", fb5)
    assert 'person:7' in fb5, "当年仅在世者应中选"

    # 6) 重复出现与多处命中
    rep = g._linkify_names_html(
        "李纲攻李纲不克。", people=[{"id": 3, "name": "李纲"}], year=120)
    show("重复人名", rep)
    assert rep.count('href="person:3"') == 2

    # 7) 查无人名 → 原文转义，不出错
    plain = g._linkify_names_html("京察之典奉行，计典澄明。", [], 120)
    show("无人名", plain)
    assert "<a" not in plain and plain == "京察之典奉行，计典澄明。"

    # 8) 特殊字符转义
    esc = g._linkify_names_html("a<b & c>", None, 120)
    show("转义", esc)
    assert esc == "a&lt;b &amp; c&gt;"

    # 9) 索引按年缓存与作废
    idx1 = g._official_name_index()
    g.year = 121
    idx2 = g._official_name_index()
    assert idx2["李纲"][0].id == 3 and idx1 is not idx2
    g._official_name_index_cache = None


if __name__ == "__main__":
    test_person_links()
    print("ALL_LINKIFY_TESTS_PASSED")
