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
import errno
import json
import os
import stat
import sys
import tempfile
import time

from dynasty.models import (
    Person, Minister, LocalOfficial, MilitaryOfficial,
    EunuchOfficial, Scholar, Party, RebelArmy,
)

SAVE_VERSION = 2
SAVE_DIR_NAME = "saves"
AUTO_SAVE_DIR_NAME = "autosaves"
AUTO_SAVE_INTERVAL_YEARS = 10
AUTO_SAVE_MAX_SNAPSHOTS = 5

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
        "eunuch_patron_id": None,
        "leader_history": [],    # 历任党魁账（见 models.Party）
        "power_history": [],     # 势力轨迹（逐年一点）
    },
}


# 运行时件（非游戏状态）：显式跳过
_SKIPPED_ATTRS = {"timer", "auto_run", "auto_speed", "_rebel_decision_dialog"}

_SKIP = {"__skip__": True}


def _resolve_save_target(path):
    """Follow a final-file symlink chain without replacing a link in the chain.

    Missing final targets are allowed (as with ``open(path, "w")`` for a
    dangling symlink).  Track link inodes so loops are rejected rather than
    accidentally replacing the user's link with the atomic-save temporary.
    """
    current = path if os.path.isabs(path) else os.path.join(os.getcwd(), path)
    seen_links = set()
    while True:
        try:
            info = os.lstat(current)
        except OSError as error:
            if error.errno == errno.ENOENT:
                return current
            raise
        if not stat.S_ISLNK(info.st_mode):
            return current
        identity = (info.st_dev, info.st_ino)
        if identity in seen_links:
            raise OSError(errno.ELOOP, "Too many levels of symbolic links", path)
        seen_links.add(identity)
        link_target = os.readlink(current)
        current = (
            link_target if os.path.isabs(link_target)
            else os.path.join(os.path.dirname(current), link_target)
        )


class PersistenceMixin:
    """JSON 快照存档/读档。"""

    # —— 编码 ——

    def build_save_payload(self, *, sync_derived=True):
        """把当前局编码为可 json 化的 dict（对象引用保序）。"""
        if sync_derived and hasattr(self, "_sync_fief_records"):
            self._sync_fief_records()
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
        """按快照还原整局状态，并在成功后一次性提交。

        版本兼容：只拒绝晚于本程序之档；旧版存档读入时，本程序新增的
        状态字段与对象字段不在档内，由 init_game_state 的权威默认表与
        _OBJ_FIELD_DEFAULTS 自动补缺省（不重掷骰值）。

        解码和 fixup 在独立的状态对象上完成。这样坏档即使在引用闭合、
        类型检查或迁移阶段失败，也不会先把调用者当前局复位。
        """
        if not isinstance(payload, dict):
            raise ValueError("存档内容必须为对象")
        version = payload.get("save_version")
        if not isinstance(version, int) or version > SAVE_VERSION:
            raise ValueError(f"存档版本不兼容：{version}")
        if not isinstance(payload["attrs"], dict) or not isinstance(payload["objs"], list):
            raise ValueError("存档属性或对象表格式错误")
        objs = {}
        for od in payload["objs"]:
            if not isinstance(od, dict) or not isinstance(od.get("f"), dict):
                raise ValueError("存档对象字段格式错误")
            if type(od.get("oid")) is not int or od["oid"] in objs:
                raise ValueError("存档对象编号无效或重复")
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
                    value = default.copy() if isinstance(default, (list, dict, set)) else default
                    setattr(inst, fname, value)

        # 不在活跃游戏对象上复位：加载是事务性的，只有完整成功后才提交。
        staged = type(self).__new__(type(self))
        staged.init_game_state()
        for name, encoded in payload["attrs"].items():
            if isinstance(encoded, dict) and "__skip__" in encoded:
                continue
            setattr(staged, name, dec(encoded))
        if type(staged.year) is not int or type(staged.treasury) not in (int, float):
            raise ValueError("存档纪年或国库类型错误")
        staged._after_load_fixups()
        self.__dict__.update(staged.__dict__)
        if hasattr(self, "_on_rebel_decision_loaded"):
            self._on_rebel_decision_loaded()

    def _after_load_fixups(self):
        """还原后的引用别名与索引重建。"""
        # 初等履历旧档曾把 province 再写入 post；只迁移明确同构的地方
        # 官职项，已分离字段和未知/复合官名由规范化函数原样保留。
        from dynasty.mixins.career import canonical_junior_term
        for collection_name in ("ministers", "local_officials", "scholars"):
            for official in getattr(self, collection_name, None) or ():
                terms = getattr(official, "junior_terms", None)
                if isinstance(terms, list):
                    official.junior_terms = [
                        canonical_junior_term(term) if isinstance(term, dict) else term
                        for term in terms
                    ]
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
        if not isinstance(self.people, list) or any(
            not isinstance(p, Person) or type(getattr(p, "id", None)) is not int
            for p in self.people
        ):
            raise ValueError("存档人物或人物编号类型错误")
        self.people_by_id = {p.id: p for p in self.people}
        # 有宗藩能力的完整游戏在清爵等后续动作前迁移旧档封次账。
        if hasattr(self, "_sync_fief_records"):
            self._sync_fief_records()
        # 旧档无妃嫔位号账而名单在：按名单补立（宠遇中平，见 harem.py）
        self.rebuild_consorts_from_names()
        from dynasty.rebel_decision import validate_rebel_decision_state
        validate_rebel_decision_state(self)

    # —— 文件 ——

    def default_save_dir(self):
        d = os.path.join(os.getcwd(), SAVE_DIR_NAME)
        os.makedirs(d, exist_ok=True)
        return d

    def default_auto_save_dir(self):
        """Stable per-user location, separate from manual saves and the checkout."""
        if os.name == "nt":
            root = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
            root = root or os.path.expanduser("~\\AppData\\Local")
        elif sys.platform == "darwin":
            root = os.path.expanduser("~/Library/Application Support")
        else:
            root = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
        directory = os.path.join(root, "Dynasty", AUTO_SAVE_DIR_NAME)
        os.makedirs(directory, exist_ok=True)
        return directory

    def list_auto_saves(self):
        """List autosave snapshots newest-first, retaining corrupt files for recovery UI."""
        directory = self.default_auto_save_dir()
        snapshots = []
        for filename in os.listdir(directory):
            if not filename.startswith("dynasty-autosave-") or not filename.endswith(".json"):
                continue
            path = os.path.join(directory, filename)
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    payload = json.load(fh)
                if not isinstance(payload, dict) or not isinstance(payload.get("attrs"), dict):
                    raise ValueError("存档结构无效")
                year = payload["attrs"].get("year")
                if type(year) is not int:
                    raise ValueError("存档缺少有效纪年")
                snapshots.append({
                    "path": path, "year": year,
                    "saved_at": str(payload.get("saved_at") or "未知时间"),
                    "valid": True, "error": "",
                    "mtime": os.path.getmtime(path),
                })
            except (OSError, ValueError, KeyError, TypeError) as exc:
                snapshots.append({
                    "path": path, "year": None, "saved_at": "时间未知",
                    "valid": False, "error": str(exc),
                    "mtime": os.path.getmtime(path),
                })
        snapshots.sort(key=lambda item: (
            item["year"] is None,
            item["year"] if item["year"] is not None else item["mtime"],
        ), reverse=True)
        return snapshots

    def auto_save_after_year(self):
        """Checkpoint only at a completed interval; never let I/O undo a settled year."""
        if (getattr(self, "pending_rebel_decision", None)
                or getattr(self, "annual_rebellion_year", None) is not None):
            return False  # 未完成的题本仅可手动存档，不能冒充完整年末。
        if self.year <= 0 or self.year % AUTO_SAVE_INTERVAL_YEARS:
            return False
        directory = self.default_auto_save_dir()
        path = os.path.join(directory, f"dynasty-autosave-{self.year:06d}.json")
        candidate = os.path.join(
            directory,
            f".dynasty-autosave-{self.year:06d}-{os.getpid()}-{time.time_ns()}.candidate",
        )
        try:
            self.save_game_to_path(candidate, sync_derived=False)
            # Do not prune the prior recovery points until the new JSON has
            # round-tripped structurally and its saved year matches the live state.
            with open(candidate, "r", encoding="utf-8") as fh:
                written = json.load(fh)
            if (not isinstance(written, dict)
                    or written.get("save_version") != SAVE_VERSION
                    or not isinstance(written.get("attrs"), dict)
                    or written["attrs"].get("year") != self.year
                    or not isinstance(written.get("objs"), list)):
                raise ValueError("自动存档校验失败")
            # Replacing an existing snapshot for this year is also atomic; an
            # invalid candidate never overwrites that previous recovery point.
            os.replace(candidate, path)
            # One fresh, fully parsed inventory per synchronous rotation. Reuse
            # its corrupt entries below instead of decoding all survivors again;
            # never cache this inventory across saves or recovery-UI requests.
            snapshots = self.list_auto_saves()
            valid = [entry for entry in snapshots if entry["valid"]]
            valid.sort(key=lambda item: item["year"], reverse=True)
            for old in valid[AUTO_SAVE_MAX_SNAPSHOTS:]:
                if old["path"] != path:
                    try:
                        os.unlink(old["path"])
                    except OSError:
                        pass
            # Corrupt leftovers consume slots but are no longer useful once a
            # freshly validated recovery point has been committed.
            for old in snapshots:
                if not old["valid"]:
                    try:
                        os.unlink(old["path"])
                    except OSError:
                        pass
            return True
        except Exception as exc:
            # Autosave failure is deliberately non-fatal and non-modal: this
            # path runs during both manual and accelerated annual simulation.
            try:
                self.statusBar().showMessage(f"自动存档失败（第 {self.year} 年）：{exc}", 8000)
            except (AttributeError, RuntimeError):
                pass
            return False
        finally:
            try:
                if os.path.exists(candidate):
                    os.unlink(candidate)
            except OSError:
                pass

    def save_game_to_path(self, path, *, sync_derived=True):
        payload = self.build_save_payload(sync_derived=sync_derived)
        path = os.fsdecode(path)
        path = _resolve_save_target(path)
        directory = os.path.dirname(path) or "."
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", prefix=".dynasty-save-",
                suffix=".tmp", dir=directory, delete=False,
            ) as fh:
                temporary_path = fh.name
                json.dump(payload, fh, ensure_ascii=False)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(temporary_path, path)
            temporary_path = None
        except Exception as error:
            # Preserve the original write/flush/replace exception.  In
            # particular, a cleanup failure must not mask the useful error.
            if temporary_path is not None:
                try:
                    os.unlink(temporary_path)
                except Exception as cleanup_error:
                    if hasattr(error, "add_note"):
                        error.add_note(f"临时存档清理失败：{cleanup_error}")
            raise
        return payload

    def load_game_from_path(self, path):
        with open(path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
        self.apply_save_payload(payload)
        # 人名索引按年缓存，读档后名录对象已换（app 党争页人名链接用），即时作废
        self._official_name_index_cache = None
        return payload
