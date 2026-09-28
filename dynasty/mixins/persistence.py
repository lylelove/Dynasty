# -*- coding: utf-8 -*-
"""存档/读档：一局完整状态的 JSON 快照与还原。

设计要点：
- 引用保序：Person/Minister/…/RebelArmy 对象存入对象表（oid），多处引用
  （如朋党成员桶与官员名录同一人、世系 children 之 id）还原后仍是同一实例；
  对象以 `object.__new__` 重建、逐字段 setattr，**不调用 __init__**——
  能力、天寿等骰值不得重掷。
- 集合/元组/非字符串键字典以标记编码（__set__/__tup__/__map__）。
- 首辅历任账与 post_history["首辅"] 为同一列表引用，people_by_id 为
  索引缓存——还原后须重建别名（_after_load_fixups）。
- UI 控件（QObject）与 timer 等运行时件不入档：编码不支持的值整体跳过。
"""
import json
import os
import time

from dynasty.models import (
    Person, Minister, LocalOfficial, MilitaryOfficial,
    EunuchOfficial, Scholar, Party, RebelArmy,
)

SAVE_VERSION = 2
SAVE_DIR_NAME = "saves"

# 入档对象类型表（按类名重建）
_CLS_REGISTRY = {
    cls.__name__: cls for cls in (
        Person, Minister, LocalOfficial, MilitaryOfficial,
        EunuchOfficial, Scholar, Party, RebelArmy,
    )
}

# 旧档对象缺字段时的默认值（版本迁移：不重掷骰值，只补新字段之缺省）。
# 新增模型字段时在此登记默认值，旧档读入即自动补齐。
_OBJ_FIELD_DEFAULTS = {
    Person: {
        "is_diborn": False,      # 嫡出（皇后所生）
        "mother_name": "",       # 生母（帝系后妃之名）
        "female_rank": 0,        # 女封：1 公主 / 2 郡主 / 3 县主（0=非女封）
        "married": "",           # 女系婚配（驸马 / 和亲可汗之名；男系不用）
        "fief_region": "",       # 封国所在政区（亲王/郡王就国之省）
        "reckless_count": 0,     # 愚王不法累计（宗室政治，见 family.py）
        "traits": [],            # 皇帝性习（V1.90 四期；旧档在位者不补掷）
    },
    Minister: {
        "ambition": 5,           # 野心（1–9：权臣之资）
        "integrity": 5,          # 清望（1–9：名节之谓）
        "junior_terms": [],      # 初等官职履历（见 career.py）
        "tejin": False,          # 特进殊恩（散阶越至特进光禄大夫）
        "benguan": "",           # 阁臣本官（入阁前所任尚书）
        "origin": "",            # 籍贯（行省名）
        "personality": [],       # 性情标签（V1.90；旧档无之则不书）
        "nickname": "",          # 绰号（声望极端者得之）
        "zi": "",                # 表字（V1.90 四期；旧档不补授）
        "hao": "",               # 别号（致仕自号）
    },
    LocalOfficial: {
        "ambition": 5,
        "integrity": 5,
        "junior_terms": [],      # 初等官职履历（见 career.py）
        "origin": "",            # 籍贯（行省名）
        "personality": [],       # 性情标签（V1.90）
        "nickname": "",          # 绰号（清官/贪吏之目）
        "zi": "",                # 表字
        "hao": "",               # 别号（致仕自号）
    },
    MilitaryOfficial: {
        "jue_rank": 0,           # 功臣爵等（0=无爵，见 mixins/nobility.py）
        "jue_hao": "",           # 爵号（如「魏国公」之「魏」）
        "jue_year": 0,           # 授爵之年
        "jue_hereditary": False, # 世袭罔替（开国功臣之爵）
        "personality": [],       # 性情标签（V1.90）
        "nickname": "",          # 绰号（名将之目/败军之讥）
        "zi": "",                # 表字
        "tiequan": 0,            # 丹书铁券免死之数（0=无券）
    },
    EunuchOfficial: {
        "personality": [],       # 性情标签（V1.90）
        "nickname": "",          # 绰号（权宦之目）
    },
    Scholar: {
        "junior_post": "",       # 现任初等官职（及第即授）
        "junior_province": "",   # 外任初职所在政区
        "junior_since_year": 0,  # 现任初职起任之年
        "junior_terms": [],      # 初等官职历任账
        "zi": "",                # 表字
    },
    Party: {
        "eunuch_allied": False,  # 附阉（阉党奥援）
        "eunuch_allied_year": None,
        "leader_history": [],    # 历任党魁账（见 models.Party）
        "power_history": [],     # 势力轨迹（逐年一点）
    },
}


# 运行时件（非游戏状态）：显式跳过
_SKIPPED_ATTRS = {"timer", "auto_run", "auto_speed"}

_SKIP = {"__skip__": True}


class PersistenceMixin:
    """JSON 快照存档/读档。"""

    # —— 编码 ——

    def build_save_payload(self):
        """把当前局编码为可 json 化的 dict（对象引用保序）。"""
        objs = []          # [{oid, cls, f}]
        index = {}         # id(obj) -> oid

        def enc(v):
            if v is None or isinstance(v, (bool, int, float, str)):
                return v
            if isinstance(v, tuple):
                parts = [enc(x) for x in v]
                return _SKIP if any(p is _SKIP for p in parts) else {"__tup__": parts}
            if isinstance(v, list):
                parts = [enc(x) for x in v]
                return _SKIP if any(p is _SKIP for p in parts) else parts
            if isinstance(v, set):
                parts = sorted_enc(list(v))
                return _SKIP if any(p is _SKIP for p in parts) else {"__set__": parts}
            if isinstance(v, dict):
                # 容器内含不可编码成员（如装着 QProgressBar 的 UI 字典）：
                # 整容器视同不可编码而跳过，免得读档时以纯 dict 覆写 UI 属性
                if all(isinstance(k, str) for k in v):
                    parts = {k: enc(x) for k, x in v.items()}
                    if any(x is _SKIP for x in parts.values()):
                        return _SKIP
                    return parts
                pairs = [[enc(k), enc(x)] for k, x in v.items()]
                if any(p is _SKIP for pair in pairs for p in pair):
                    return _SKIP
                return {"__map__": pairs}
            cls = type(v)
            if cls.__name__ in _CLS_REGISTRY and cls is _CLS_REGISTRY[cls.__name__]:
                key = id(v)
                if key not in index:
                    index[key] = len(objs) + 1
                    objs.append({"oid": index[key], "cls": cls.__name__, "f": {}})
                    # 字段被污染（理论不应发生于纯数据模型）时以 None 落档
                    objs[-1]["f"] = {
                        fn: (None if e is _SKIP else e)
                        for fn, e in ((n, enc(fv)) for n, fv in v.__dict__.items())
                    }
                return {"__oid__": index[key]}
            return _SKIP  # QObject / 函数等：不入档

        def sorted_enc(items):
            try:
                items = sorted(items)
            except TypeError:
                pass
            return [enc(x) for x in items]

        attrs = {}
        for name, value in self.__dict__.items():
            if name in _SKIPPED_ATTRS:
                continue
            encoded = enc(value)
            if encoded is _SKIP:
                continue
            attrs[name] = encoded
        return {
            "save_version": SAVE_VERSION,
            "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "attrs": attrs,
            "objs": objs,
        }

    # —— 解码 ——

    def apply_save_payload(self, payload):
        """按快照还原整局状态（先 init_game_state 复位，再覆写）。

        版本兼容：只拒绝晚于本程序之档；旧版存档读入时，本程序新增的
        状态字段与对象字段不在档内，由 init_game_state 的权威默认表与
        _OBJ_FIELD_DEFAULTS 自动补缺省（不重掷骰值）。
        """
        version = payload.get("save_version")
        if not isinstance(version, int) or version > SAVE_VERSION:
            raise ValueError(f"存档版本不兼容：{version}")
        objs = {}
        for od in payload["objs"]:
            cls = _CLS_REGISTRY.get(od["cls"])
            if cls is None:
                raise ValueError(f"存档含未知类型：{od['cls']}")
            objs[od["oid"]] = object.__new__(cls)

        def dec(v):
            if isinstance(v, dict):
                if "__oid__" in v:
                    return objs[v["__oid__"]]
                if "__tup__" in v:
                    return tuple(dec(x) for x in v["__tup__"])
                if "__set__" in v:
                    return set(dec(x) for x in v["__set__"])
                if "__map__" in v:
                    return {dec(k): dec(x) for k, x in v["__map__"]}
                return {k: dec(x) for k, x in v.items()}
            if isinstance(v, list):
                return [dec(x) for x in v]
            return v

        for od in payload["objs"]:
            inst = objs[od["oid"]]
            for fname, fval in od["f"].items():
                setattr(inst, fname, dec(fval))
            # 旧档缺字段：按默认表补齐（新字段向后迁移）
            for fname, default in _OBJ_FIELD_DEFAULTS.get(type(inst), {}).items():
                if fname not in od["f"]:
                    setattr(inst, fname, default)

        self.init_game_state()
        for name, encoded in payload["attrs"].items():
            if isinstance(encoded, dict) and "__skip__" in encoded:
                continue
            setattr(self, name, dec(encoded))
        self._after_load_fixups()

    def _after_load_fixups(self):
        """还原后的引用别名与索引重建。"""
        from dynasty.mixins.court import POST_SHOUFU, ALL_POSTS
        from dynasty.mixins.military import military_seat_keys
        # 首辅历任账与 post_history["首辅"] 必须同为一表（编码按值展开会裂为两份）
        # 兼容旧档：缺新官职历任账时补空表
        for post in ALL_POSTS:
            self.post_history.setdefault(post, [])
            if post not in self.court_posts:
                self.court_posts[post] = None
        # 旧档读入时新武职席位缺键即为虚位，补空表供递补
        for key in military_seat_keys():
            self.military_post_history.setdefault(key, [])
            if key not in self.military_posts:
                self.military_posts[key] = None
        self.shoufu_history = self.post_history[POST_SHOUFU]
        # 人物索引缓存
        self.people_by_id = {p.id: p for p in self.people}
        # 旧档无妃嫔位号账而名单在：按名单补立（宠遇中平，见 harem.py）
        self.rebuild_consorts_from_names()

    # —— 文件 ——

    def default_save_dir(self):
        d = os.path.join(os.getcwd(), SAVE_DIR_NAME)
        os.makedirs(d, exist_ok=True)
        return d

    def save_game_to_path(self, path):
        payload = self.build_save_payload()
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False)
        return payload

    def load_game_from_path(self, path):
        with open(path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
        self.apply_save_payload(payload)
        # 人名索引按年缓存，读档后名录对象已换（app 党争页人名链接用），即时作废
        self._official_name_index_cache = None
        return payload
