"""剿抚题本的存档状态校验；无 Qt、无随机数、无状态写入。"""

from dynasty.models import REBEL_STATUS_ACTIVE
from dynasty.mixins.rebellion import REBEL_AMNESTY_MINLI, REBEL_AMNESTY_STRENGTH


def validate_rebel_decision_state(game):
    # PersistenceMixin 亦供摄政等局部领域 harness 复用；不含义军能力的
    # 旧调用方没有这些字段时等价于无待决，而非强迫其接入整局状态表。
    pending = getattr(game, "pending_rebel_decision", None)
    cursor = getattr(game, "rebel_year_cursor", None)
    annual = getattr(game, "annual_rebellion_year", None)
    if annual is not None and (type(annual) is not int or annual != game.year):
        raise ValueError("剿抚年度续结标记无效")
    if cursor is not None:
        if (not isinstance(cursor, dict) or cursor.get("year") != game.year
                or not isinstance(cursor.get("remaining"), list)
                or any(type(rid) is not int for rid in cursor["remaining"])
                or len(set(cursor["remaining"])) != len(cursor["remaining"])):
            raise ValueError("义军年度游标无效")
        known = {r.id for r in game.rebels}
        if not set(cursor["remaining"]) <= known:
            raise ValueError("义军年度游标指向不存在的义军")
    if annual is not None and cursor is None:
        raise ValueError("剿抚年度缺少义军续结游标")
    if pending is None:
        return
    if (not isinstance(pending, dict) or pending.get("year") != game.year
            or type(pending.get("rebel_id")) is not int
            or pending.get("id") != f"{game.year}:{pending['rebel_id']}"):
        raise ValueError("剿抚待决题本无效")
    rebel = next((r for r in game.rebels if r.id == pending["rebel_id"]), None)
    if (rebel is None or rebel.status != REBEL_STATUS_ACTIVE
            or not 0 < rebel.strength <= REBEL_AMNESTY_STRENGTH
            or game.dims.get("民力", 0) < REBEL_AMNESTY_MINLI
            or game.dynasty_die or not game.ongame
            or (cursor is not None and rebel.id in cursor["remaining"])):
        raise ValueError("剿抚待决题本与义军状态不符")
