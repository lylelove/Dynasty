"""Contracts for the schematic two-capitals/thirteen-provinces map."""

from dynasty.map_chart import PROVINCE_GRID, collect_signals
from dynasty.mixins.local_gov import REGIONS, REGION_FU


EXPECTED_REGION_FU = {
    "京师": ("顺天府", "保定府", "河间府", "真定府", "顺德府", "广平府", "大名府", "永平府"),
    "南京": ("应天府", "苏州府", "松江府", "常州府", "镇江府", "淮安府", "扬州府",
            "庐州府", "凤阳府", "安庆府", "徽州府", "宁国府", "池州府", "太平府"),
    "山东": ("济南府", "兖州府", "东昌府", "青州府", "登州府", "莱州府"),
    "山西": ("太原府", "平阳府", "潞安府", "大同府"),
    "河南": ("开封府", "河南府", "归德府", "彰德府", "卫辉府", "怀庆府", "南阳府", "汝宁府"),
    "陕西": ("西安府", "凤翔府", "汉中府", "延安府", "庆阳府", "平凉府", "巩昌府", "临洮府"),
    "四川": ("成都府", "保宁府", "顺庆府", "夔州府", "重庆府", "叙州府", "马湖府"),
    "湖广": ("武昌府", "汉阳府", "黄州府", "承天府", "德安府", "岳州府", "荆州府",
             "襄阳府", "郧阳府", "长沙府", "常德府", "衡州府", "永州府", "宝庆府", "辰州府"),
    "浙江": ("杭州府", "嘉兴府", "湖州府", "严州府", "绍兴府", "宁波府", "台州府",
             "金华府", "衢州府", "处州府", "温州府"),
    "江西": ("南昌府", "瑞州府", "九江府", "南康府", "饶州府", "广信府", "建昌府",
             "抚州府", "吉安府", "临江府", "袁州府", "赣州府", "南安府"),
    "福建": ("福州府", "兴化府", "泉州府", "漳州府", "延平府", "建宁府", "汀州府", "邵武府"),
    "广东": ("广州府", "肇庆府", "韶州府", "惠州府", "潮州府", "高州府", "雷州府",
             "廉州府", "琼州府"),
    "广西": ("桂林府", "平乐府", "梧州府", "浔州府", "柳州府", "庆远府", "南宁府",
             "太平府", "思恩府"),
    "云南": ("云南府", "大理府", "临安府", "楚雄府", "澄江府", "曲靖府", "蒙化府", "永昌府"),
    "贵州": ("程番府", "思南府", "思州府", "镇远府", "铜仁府", "黎平府", "都匀府", "石阡府"),
}


def test_map_regions_and_grid_coordinates_are_unique_and_complete():
    assert set(PROVINCE_GRID) == set(REGIONS)
    assert len(PROVINCE_GRID) == 15
    assert len(set(PROVINCE_GRID.values())) == len(PROVINCE_GRID)


def test_prefecture_membership_matches_every_region_without_duplicates():
    assert set(REGION_FU) == set(REGIONS)
    assert {region: tuple(prefectures)
            for region, prefectures in REGION_FU.items()} == EXPECTED_REGION_FU
    all_prefectures = []
    for region in REGIONS:
        prefectures = REGION_FU[region]
        assert prefectures
        assert all(name.endswith("府") for name in prefectures)
        assert len(prefectures) == len(set(prefectures))
        all_prefectures.extend(prefectures)
    # 太平府分别见于南直隶和广西；府名不是跨区唯一键。
    assert {name for name in set(all_prefectures)
            if all_prefectures.count(name) > 1} == {"太平府"}
    assert {region for region, prefectures in REGION_FU.items()
            if "太平府" in prefectures} == {"南京", "广西"}


def test_collect_signals_handles_empty_and_empty_chronicle_records():
    empty = collect_signals(None, None)
    assert set(empty) == set(REGIONS)
    assert all(not signal["events"] and not signal["rebel"]
               and not signal["disaster"] for signal in empty.values())

    with_empty_rows = collect_signals([None, {}, {"event": ""}], [])
    assert all(not signal["events"] and not signal["disaster"]
               for signal in with_empty_rows.values())


def test_collect_signals_marks_disaster_rebellion_and_keeps_recent_events():
    events = [
        {"time": "前岁", "event": "山东岁稔，仓廪充实。"},
        {"time": "本岁", "event": "山东大旱，民多流离。"},
        {"time": "本岁", "event": "浙江府县无事。"},
    ]
    rebels = [
        {"region": "山东", "status": "猖獗", "leader_name": "王某"},
        {"region": "浙江", "status": "受抚", "leader_name": "李某"},
    ]
    signals = collect_signals(events, rebels)

    assert signals["山东"]["disaster"] is True
    assert signals["山东"]["rebel"] is True
    assert signals["山东"]["events"] == [
        ("本岁", "山东大旱，民多流离。"),
        ("前岁", "山东岁稔，仓廪充实。"),
    ]
    assert signals["浙江"]["disaster"] is False
    assert signals["浙江"]["rebel"] is False
