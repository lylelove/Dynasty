# -*- coding: utf-8 -*-
"""风味化文案与史笔词库（集中管理）。

本模块只放纯数据与纯函数：编年纪时（干支）、年号释义、事件槽位解析、
四维/天寿/九品雅化、帝崩·即位·册储·就藩诸文案池、史臣曰、人物考语、
灾异祥瑞与谶谣词池。各 mixin 取用；需要游戏状态处一律经参数传入，
不反向依赖 mixin（槽位解析器内才惰性导入 local_gov / court 等取实况）。
"""
import random

# 临时展示算即弃：独立取词，不推进年度事件/人物掷定的模拟随机流。
# 不随 random.seed 重置，不入存档；同一输入反复查看仍可得到不同文案。
_display_random = random.Random()


def _display_pick(*variants):
    return _display_random.choice(variants) if variants else ""


# —— 纪时（开局年定为甲子，与科份干支同法） ——

TIANGAN = "甲乙丙丁戊己庚辛壬癸"
DIZHI = "子丑寅卯辰巳午未申酉戌亥"
_CN_DIGITS = "零一二三四五六七八九"


def cn_num(n):
    """阿拉伯数字转汉字（一/十/二十三），上限九十九，越界退回原样。"""
    if n is None or n <= 0 or n >= 100:
        return str(n) if n is not None else ""
    if n < 10:
        return _CN_DIGITS[n]
    if n == 10:
        return "十"
    if n < 20:
        return "十" + _CN_DIGITS[n % 10]
    tens, ones = divmod(n, 10)
    return _CN_DIGITS[tens] + "十" + (_CN_DIGITS[ones] if ones else "")


def ganzhi_of(year):
    """绝对纪年（开局年=0）的干支：0 为甲子，与 exam 科份干支同法。"""
    y = max(0, int(year))
    return TIANGAN[y % 10] + DIZHI[y % 12]


def era_time(year, year_number, jinian):
    """纪时文案：「贞观三年·丙寅」——年号纪年与岁次干支并举。"""
    era = "元年" if jinian == 1 else f"{cn_num(jinian)}年"
    return f"{year_number}{era}·{ganzhi_of(year)}"


def pick(*variants):
    """文案变体抽取：随机择一（空池返回空串）。"""
    if not variants:
        return ""
    return random.choice(variants)


# —— 年号释义（面向玩家：改元/建元时说明取义） ——

NIANHAO_CHAR_GLOSS = {
    "永": "绵长", "昌": "炽盛", "洪": "洪大", "武": "武功", "建": "立极",
    "元": "肇始", "平": "治平", "太": "至大", "开": "开创", "天": "奉天",
    "宝": "珍符", "大": "光大", "中": "执中", "盛": "隆盛", "和": "协和",
    "治": "化理", "熙": "光明", "庆": "嘉庆", "兴": "中兴", "宁": "安宁",
    "隆": "兴隆", "顺": "顺天", "应": "响臻", "康": "安康", "安": "晏安",
    "泰": "通泰", "定": "底定", "嘉": "美善", "景": "景明", "光": "重光",
    "德": "明德", "授": "天授", "礼": "明礼", "法": "法度", "延": "绵延",
    "祚": "国祚", "正": "居正", "统": "一统", "化": "风化", "成": "大成",
    "弘": "恢弘", "万": "万世", "历": "历数", "淳": "淳厚", "崇": "崇隆",
    "贞": "贞正", "观": "观民", "乾": "乾元", "亨": "亨通", "瑞": "瑞应",
    "祥": "呈祥", "圣": "圣德", "神": "神武", "英": "英武", "睿": "睿智",
    "宣": "光宅", "懿": "徽懿", "文": "文明", "明": "重明", "绍": "绍继",
    "同": "会同", "咸": "咸宁", "丰": "丰亨", "豫": "豫大", "至": "至治",
    "道": "大道", "广": "广运", "运": "天运", "启": "启运", "嗣": "承嗣",
    "圣": "圣德", "显": "显融", "章": "章明", "仪": "威仪", "休": "休美",
    "承": "承天", "保": "保民", "初": "维新", "始": "更始", "真": "清静",
    "符": "符瑞", "会": "会通", "聚": "聚精", "寿": "永寿", "禧": "鸿禧",
    "载": "载育", "象": "法象", "贻": "贻厥", "足": "民足", "辅": "辅政",
    "清": "清晏", "晏": "海晏", "昭": "昭明", "懿": "徽懿", "淳": "淳化",
    "临": "君临", "御": "御宇", "皇": "皇极", "极": "建极", "勋": "铭勋",
}


def nianhao_meaning(name):
    """年号释义：「取『永』绵长、『昌』炽盛之义」；无字可释则空串。"""
    glosses = []
    for ch in str(name or ""):
        g = NIANHAO_CHAR_GLOSS.get(ch)
        if g and all(c != ch for c, _ in glosses):
            glosses.append((ch, g))
        if len(glosses) >= 2:
            break
    if not glosses:
        return ""
    return "取" + "、".join(f"「{c}」{g}" for c, g in glosses) + "之义"


# —— 谥法 · 庙号释义（正史谥法之略；皇帝列表实录/史评取用） ——

SHIFA_CHAR_GLOSS = {
    "文": "经纬天地", "武": "克定祸乱", "成": "安民立政", "康": "安乐抚民",
    "景": "布义行刚", "明": "照临四方", "睿": "可以作圣", "圣": "扬善赋简",
    "德": "绥柔士民", "桓": "辟土服远", "庄": "严敬临民", "宣": "圣善周闻",
    "敬": "夙夜警戒", "恭": "既过能改", "安": "好和不争", "定": "安民大虑",
    "简": "一德不懈", "贞": "清白守节", "靖": "恭己鲜言", "穆": "布德执义",
    "昭": "圣闻周达", "懿": "温柔贤善", "僖": "小心畏忌", "悼": "年中早夭",
    "哀": "恭仁短折", "愍": "在国遭忧", "殇": "短折不成", "冲": "幼少在位",
    "孝": "慈惠爱亲", "宪": "博闻多能", "元": "行义悦民", "章": "温克令仪",
    "怀": "慈仁短折", "思": "追悔前过", "毅": "致果杀敌", "端": "守礼执义",
    "厉": "杀戮无辜", "炀": "好内远礼", "灵": "乱而不损", "幽": "壅遏不通",
    "荒": "好乐怠政", "戾": "不悔前过", "丑": "怙威肆行", "出": "避国而去",
    "肃": "刚德克就", "惠": "柔质慈民", "和": "不刚不柔", "平": "治而无眚",
    "仁": "蓄义丰功", "哲": "知国有哲", "温": "好乐承善", "纯": "中正精粹",
    "顺": "慈和遍服", "钦": "威仪悉备", "襄": "辟地有德", "釐": "质渊受谏",
    "隐": "拂人之国", "静": "宽乐令终", "烈": "有功安民", "少": "幼冲在位",
    "暴": "疏远贤者", "昏": "迷乱不明", "悖": "违忤德义",
}

MIAOHAO_CHAR_GLOSS = {
    "太": "创业垂统", "高": "功业最隆", "世": "世运迭更", "仁": "施仁布德",
    "英": "出类拔萃", "神": "圣不可知", "德": "立德不朽", "光": "功格上下",
    "兴": "中兴复业", "武": "克定祸乱", "成": "安民立政", "宪": "博闻多能",
    "孝": "慈惠爱亲", "宣": "圣善周闻", "穆": "布德执义", "敬": "夙夜警戒",
    "僖": "小心畏忌", "哀": "恭仁短折", "怀": "慈仁短折", "思": "追悔前过",
    "毅": "致果杀敌", "元": "行义悦民", "端": "守礼执义", "真": "纯一守正",
    "祖": "肇基开统", "宗": "守文继体", "圣": "扬善赋简", "哲": "知国有哲",
    "威": "以威服远", "宁": "辑柔众邦", "庄": "严敬临民", "庆": "休有烈光",
    "度": "心能制义", "徽": "元德充美", "恭": "尊贤贵义", "懿": "温柔贤善",
    "文": "经纬天地", "昭": "圣闻周达", "显": "行见中外", "殇": "短折不成",
    "烈": "有功安民", "玄": "含和履仁", "理": "治而无眚", "睿": "可以作圣",
    "章": "出言有章", "肃": "刚德克就", "襄": "辟地有德", "钦": "威仪悉备",
    "顺": "慈和遍服", "中": "中天下而立", "代": "更行不穷", "携": "离德播迁",
}


def shihao_gloss(shihao):
    """谥号释义：「『文』经纬天地、『武』克定祸乱」；无字可释则空串。"""
    glosses = []
    for ch in str(shihao or "").replace("皇帝", ""):
        g = SHIFA_CHAR_GLOSS.get(ch)
        if g and all(c != ch for c, _ in glosses):
            glosses.append((ch, g))
        if len(glosses) >= 2:
            break
    if not glosses:
        return ""
    return "、".join(f"「{c}」{g}" for c, g in glosses)


def miaohao_gloss(miaohao):
    """庙号释义：取首字之义（「太宗」→「取『太』创业垂统之义」）。"""
    body = str(miaohao or "").replace("皇帝", "")
    if not body:
        return ""
    g = MIAOHAO_CHAR_GLOSS.get(body[0])
    if not g:
        return ""
    return f"取「{body[0]}」{g}之义"


# —— 帝陵（崩则营山陵赐陵名，一朝不重；亡国之君无所葬） ——

MAUSOLEUM_POOL = [
    "长陵", "献陵", "景陵", "裕陵", "茂陵", "泰陵", "康陵", "永陵",
    "昭陵", "定陵", "庆陵", "德陵", "思陵", "显陵", "恭陵", "端陵",
    "贞陵", "简陵", "靖陵", "庄陵", "熙陵", "宣陵",
]


def assign_mausoleum(used_names):
    """自陵名池择一未用者（一朝不重）；池罄（极久之局）则空串。"""
    pool = [x for x in MAUSOLEUM_POOL if x not in set(used_names)]
    return random.choice(pool) if pool else ""


def ling_burial_text(ling):
    """葬地史笔：具名则书陵名，池罄空串仍按制葬，None 专记亡国。"""
    if ling is None:
        return "国亡，无所葬"
    return f"葬于{ling}" if ling else "丧葬如制"


# —— 年度事件槽位解析（钩住真实人物/政区/朋党） ——

def _random_fu():
    from dynasty.mixins.local_gov import REGIONS, REGION_FU
    region = random.choice(REGIONS)
    fu_list = REGION_FU.get(region) or ["京府"]
    return random.choice(fu_list)


# 离宫别苑名：大兴土木/营行宫纪事取用
PALACE_POOL = [
    "玉华宫", "九成宫", "凝晖殿", "清馥殿", "熙春园", "万寿宫",
    "西苑", "南内", "琼华岛", "宜春苑",
]
# 耽于逸乐之主专属：豹房、南城之目（武宗豹房故事）
PALACE_LEISURE_POOL = ["豹房", "南城离宫", "秘殿"]


def _slot_palace(g):
    """营建之名：耽于逸乐之主多得「豹房」之目，余者自常池取。"""
    try:
        emp = g.get_person_by_id(g.current_emperor_pid) if g.current_emperor_pid else None
        traits = getattr(emp, "traits", None) or []
        if "耽于逸乐" in traits:
            return random.choice(PALACE_LEISURE_POOL)
    except Exception:
        pass
    return random.choice(PALACE_POOL)


def _random_province():
    from dynasty.mixins.local_gov import PROVINCES
    return random.choice(PROVINCES)


def _slot_prince(g):
    """在世皇子之名（帝系子嗣；无则「皇嗣」）。"""
    emp = g.get_person_by_id(g.current_emperor_pid) if g.current_emperor_pid else None
    sons = []
    if emp is not None:
        for cid in emp.children:
            c = g.get_person_by_id(cid)
            if c is not None and c.gender == "M" and c.is_alive:
                sons.append(c)
    return random.choice(sons).name if sons else "皇嗣"


def _slot_military_general(g):
    """总兵槽位只认真实武官实席，不将同 ID 宗室当成武官。"""
    from dynasty.mixins.military import POST_ZONGBING, military_seat_keys

    posts = getattr(g, "military_posts", None) or {}
    lookup = getattr(g, "get_military_by_id", None)
    if not posts or not callable(lookup):
        return "边将"
    seats = set(military_seat_keys())
    candidates = []
    for key, wid in posts.items():
        if key not in seats or key[1] != POST_ZONGBING or not wid:
            continue
        w = lookup(wid)
        if (w is not None and w.is_alive and not w.retired
                and w.post == POST_ZONGBING and w.station == key[0] and w.name):
            candidates.append(w)
    return random.choice(candidates).name if candidates else "边将"


def _slot_court_minister(g, shangshu=False):
    """朝臣槽位只从实席取名；宗室与朝臣的数字 ID 可合法重叠。"""
    from dynasty.mixins.court import ALL_POSTS

    fallback = "大臣" if shangshu else "台臣"
    posts = getattr(g, "court_posts", None) or {}
    lookup = getattr(g, "get_minister_by_id", None)
    if not posts or not callable(lookup):
        return fallback
    # 尚书保留席位顺序；名臣仍先对全部席位（含虚位）抽一次完整排列。
    candidates = (posts.items() if shangshu else
                  ((None, mid) for mid in random.sample(list(posts.values()), len(posts))))
    for post, mid in candidates:
        if shangshu and (post not in ALL_POSTS or "尚书" not in post):
            continue
        m = lookup(mid) if mid else None
        if m is None or not m.is_alive or m.retired:
            continue
        actual_post = m.post
        if actual_post not in ALL_POSTS or posts.get(actual_post) != mid:
            continue
        if shangshu and actual_post != post:
            continue
        if m.name:
            return m.name
    return fallback


_SLOT_RESOLVERS = {
    "{省}": lambda g: _random_province(),
    "{府}": lambda g: _random_fu(),
    "{首辅}": lambda g: (
        (sh.name if (sh := g.get_shoufu()) is not None else "") or "辅臣"
        if hasattr(g, "get_shoufu") else "辅臣"
    ),
    "{尚书}": lambda g: _slot_court_minister(g, shangshu=True),
    "{名臣}": _slot_court_minister,
    "{巡抚}": lambda g: (
        next(
            (o.name for o in g.local_officials
             if o.is_alive and not o.retired and o.post == "巡抚"),
            "封疆之臣",
        ) if getattr(g, "local_officials", None) else "封疆之臣"
    ),
    "{知府}": lambda g: (
        next(
            (o.name for o in g.local_officials
             if o.is_alive and not o.retired and o.post == "知府"),
            "郡守",
        ) if getattr(g, "local_officials", None) else "郡守"
    ),
    "{党}": lambda g: (
        (lambda act: random.choice(act).name if act else "科道")(
            [p for p in g.parties
             if getattr(p, "disbanded_year", None) is None]
        ) if getattr(g, "parties", None) else "科道"
    ),
    "{妃}": lambda g: (
        g.empress_name
        or (random.choice(g.consort_names) if getattr(g, "consort_names", None) else "")
        or "中宫"
    ),
    "{宫}": _slot_palace,
    "{皇子}": _slot_prince,
    "{亲王}": lambda g: (
        (lambda kings: random.choice(kings).name if kings else "藩王")(
            [p for p in g.people
             if p.is_alive and p.has_title and p.title_rank == 1 and p.title_name]
        ) if getattr(g, "people", None) else "藩王"
    ),
    "{将}": _slot_military_general,
    "{渠帅}": lambda g: (
        (lambda act: random.choice(act).leader_name if act else "剧寇")(
            [r for r in g.rebels if getattr(r, "status", "") == "猖獗"]
        ) if getattr(g, "rebels", None) else "剧寇"
    ),
}


def resolve_slots(text, game):
    """把事件文案中的槽位换成当岁真实实体（人名/府名/党名/渠帅……）。

    解析失败的槽位整句退回原文，不致纪事开天窗。
    """
    if not text or "{" not in text:
        return text
    out = text
    for token, resolver in _SLOT_RESOLVERS.items():
        if token not in out:
            continue
        try:
            out = out.replace(token, resolver(game) or token)
        except Exception:
            pass
    return out


# —— 国势四维：史官评语与趋势 ——

DIM_COMMENT_POOLS = {
    "民力": {
        "殷": ["仓廪充实，闾里晏然", "户口滋殖，田野日辟", "力役有节，民皆乐业"],
        "平": ["小民各安其业", "赋役均平，民居可给", "比户可封，市廛如常"],
        "耗": ["赋敛稍急，民力渐屈", "水旱频仍，闾阎多困", "徭役烦兴，田畴就荒"],
        "敝": ["连岁凶荒，民不聊生", "加派不息，贫者流徙", "千里萧条，烟火稀疏"],
    },
    "吏治": {
        "殷": [
            "群吏奉法，政平讼理", "台察振肃，贪墨敛手", "铨选得人，官守其职",
            "有司申明条教，守令各循职掌", "巡按按部察吏，州县不敢慢公事",
            "案牍有程，狱讼听断多得其平",
        ],
        "平": [
            "守令循常，簿书无壅", "为吏者奉行之而已",
            "州县照例办事，未见显著阙失", "文移往来尚有常度，吏民各守其分",
            "考课循格而行，郡县政务大抵如常",
        ],
        "耗": [
            "请托渐开，案牍生弊", "州县多旷职，狱讼多淹",
            "吏胥因缘为市，守令催科之外少问民隐", "词讼积压未清，里甲相率告困",
            "铨察多失其平，贪墨之风渐不可禁",
        ],
        "敝": [
            "贿赂公行，贤否倒置", "蠹吏盈庭，纲纪荡然",
            "有司上下相蒙，讼者无由自达", "吏胥把持文案，民间有冤莫诉",
            "守令废弛，催科与科索并行，闾里不堪其扰",
        ],
    },
    "军备": {
        "殷": ["边储充实，士马腾骧", "墩堡修完，烽燧相望", "将帅得人，行伍肃然"],
        "平": ["营伍粗整，边备尚饬", "京营操阅以时"],
        "耗": ["班操渐弛，器械朽钝", "边报数至而应之不及"],
        "敝": ["边镇缺伍，守御徒具文", "烽燧不警，武备荡然"],
    },
    "财赋": {
        "殷": ["太仓之粟陈陈相因", "府库充牣，度支有余", "盐课关税岁衍"],
        "平": ["出入相抵，度支可支", "帑藏仅足经费"],
        "耗": ["岁入不敷，帑藏渐虚", "度支日蹙，催科四出"],
        "敝": ["太仓告匮，度支无所出", "库藏如洗，经费每每停搁"],
    },
}


def dim_comment(name, value):
    """四维小评语（界面值标旁/悬浮）：按殷平耗敝四档各备数语。"""
    pools = DIM_COMMENT_POOLS.get(name)
    if not pools:
        return ""
    v = value if isinstance(value, (int, float)) else 0
    band = "殷" if v >= 75 else "平" if v >= 50 else "耗" if v >= 30 else "敝"
    return _display_random.choice(pools[band])


def trend_arrow(delta):
    """四维年度趋势：升↑ 降↓ 平→（阈值 1 点，免噪动）。"""
    try:
        d = float(delta)
    except (TypeError, ValueError):
        return "→"
    if d > 1.0:
        return "↑"
    if d < -1.0:
        return "↓"
    return "→"


# —— 天寿 / 九品（裸数值的古风外衣） ——

def hp_state_phrase(hp):
    """天寿雅化：圣躬康豫 → 体气尚安 → 时有违和 → 圣体违和 → 圣体不豫。"""
    if hp >= 30:
        return "圣躬康豫"
    if hp >= 15:
        return "体气尚安"
    if hp >= 8:
        return "时有违和"
    if hp >= 4:
        return "圣体违和"
    return "圣体不豫"


PINJI_NINE = ["下下", "下中", "下上", "中下", "中中", "中上", "上下", "上中", "上上"]


def pinji_of(ab):
    """治国手腕 1–9 折九品（下下～上上）。"""
    try:
        ab = int(ab)
    except (TypeError, ValueError):
        return "中中"
    return PINJI_NINE[max(1, min(9, ab)) - 1]


# —— 帝崩 · 即位 · 册储 · 诞生 · 就藩（编年史骨架文案池） ——

DEATH_HEAD_YOUNG = ["帝以冲龄婴疾，崩于乾清宫", "帝疾大渐，崩于禁中"]
DEATH_HEAD_MID = ["帝崩于乾清宫", "帝不豫数日，崩于西宫", "帝崩"]
DEATH_HEAD_OLD = ["帝春秋已高，以天年终，崩于宫中", "帝寿考令终，崩"]


def emperor_death_text(age, miaohao, shihao, ling=""):
    """帝崩纪事：按享年分壮盛/冲龄/寿考三体，缀谥庙与葬陵。"""
    if age < 20:
        head = pick(*DEATH_HEAD_YOUNG)
    elif age >= 70:
        head = pick(*DEATH_HEAD_OLD)
    else:
        head = pick(*DEATH_HEAD_MID)
    text = f"{head}，春秋{cn_num(age)}。"
    if shihao or miaohao:
        parts = []
        if miaohao:
            parts.append(f"庙号{miaohao}")
        if shihao:
            parts.append(f"谥曰{shihao}")
        text += "群臣上" + "、".join(parts) + "。"
    # 空串仅为陵名池罄，不作亡国；None 方书「国亡，无所葬」。
    text += ling_burial_text(ling) + "。"
    return text


# 即位：rel_kind 由继统关系定（crown 储君 / son 皇子 / elder_brother 皇兄 /
# younger_brother 皇弟 / grandson 代位皇孙 / collateral 旁支入继）。
# 旧 brother 未知长幼，沿未知类别兜底为中性旁支，不猜作皇弟。
ACCESSION_TEXTS = {
    "crown": [
        "皇太子{name}即皇帝位，建元「{year}」{tail}，大赦天下。",
        "太子{name}柩前即位，群臣奉遗诏立之，建元「{year}」{tail}。",
    ],
    "son": [
        "皇子{name}奉大行皇帝遗诏入承大统，建元「{year}」{tail}，大赦天下。",
        "以皇子{name}嗣皇帝位，建元「{year}」{tail}。",
    ],
    "elder_brother": [
        "奉皇兄{name}即皇帝位，建元「{year}」{tail}。",
        "以皇兄{name}入继大统，建元「{year}」{tail}，礼官具登极仪以闻。",
    ],
    "younger_brother": [
        "兄终弟及，奉皇弟{name}即皇帝位，建元「{year}」{tail}。",
        "以皇弟{name}入继大统，建元「{year}」{tail}，礼官具登极仪以闻。",
    ],
    "grandson": [
        "皇孙{name}承嗣大统（代位承重），建元「{year}」{tail}。",
        "立故太子之子{name}为帝，以承本宗，建元「{year}」{tail}。",
    ],
    "collateral": [
        "宗室{name}以伦序当立，入承大统，建元「{year}」{tail}。",
        "群臣定策，迎宗室{name}即皇帝位，建元「{year}」{tail}。",
    ],
}


def accession_text(name, year, rel_kind, age, is_crown=False):
    """即位纪事：继统名分 + 建元（附年号释义）+ 冲龄之注。"""
    kind = rel_kind if rel_kind in ACCESSION_TEXTS else "collateral"
    # 关系身份优先于「曾立储」布尔值：代位皇孙虽曾被内部储位流程
    # 标作太子，登极仍须使用 grandson 文案；只有亲子储承才称皇太子。
    if is_crown and kind == "son" and "crown" in ACCESSION_TEXTS:
        kind = "crown"
    meaning = nianhao_meaning(year)
    tail = f"，{meaning}" if meaning else ""
    text = pick(*ACCESSION_TEXTS[kind]).format(
        name=name, year=year, tail=tail,
    )
    if age < 14:
        text += f"帝时年{cn_num(age)}，冲龄践祚。"
    return text


def crown_prince_text(name, kind, diborn, first):
    """册储纪事：初立/更立 × 嫡长/皇孙。"""
    if kind == "sun":
        if first:
            return f"立皇孙{name}为皇太孙，代位承重，告于太庙。"
        return f"更立皇孙{name}为皇太孙，中外耸动。"
    label = "嫡长" if diborn else "长子"
    if first:
        if diborn:
            return f"诏立皇子{name}为皇太子，正位东宫，告于太庙，大赦天下。"
        return f"诏立皇子{name}为皇太子（{label}），正位东宫。"
    if diborn:
        return f"东宫虚位，更立嫡子{name}为皇太子，中外妥帖。"
    return f"更立皇子{name}为皇太子，礼官议储仪如初立之制。"


def prince_birth_text(name, mother, diborn, first_son):
    """皇子诞生纪事：嫡庶与生母有据，首子尤庆。"""
    if first_son:
        head = f"皇子{name}生，帝得长子，中外相庆"
    else:
        head = f"皇子{name}生"
    if mother and diborn:
        return f"{head}，皇后{mother}所出，嫡也。遣官告于太庙。"
    if mother:
        return f"{head}，{mother}所出。"
    return f"{head}。"


def prince_death_text(name, age):
    """皇子夭折纪事：殇/夭/卒随享年。"""
    if age < 2:
        return f"皇子{name}夭，未及名而殇。"
    if age < 8:
        return f"皇子{name}殇，年{cn_num(age)}。"
    return f"皇子{name}卒，年{cn_num(age)}，辍朝一日。"


def crown_prince_death_text(name, shihao):
    """太子薨纪事（谥随其后）。"""
    if shihao:
        return f"皇太子{name}薨，帝哀恸，辍朝三日，谥曰{shihao}。"
    return f"皇太子{name}薨，帝哀恸，辍朝三日。"


def enfeoff_text(title, region, age):
    """就藩纪事：之国于某省。"""
    return pick(
        f"诏{title}之国{region}，以{cn_num(age)}岁出宫，文武饯于郊。",
        f"{title}之国{region}，仪卫官属随往，舟车廪饩皆有常度。",
        f"{title}年长，之国{region}，就藩建署，遥领封内。",
    )


def inherit_fief_text(dead_title, heir_suffix, heir_name, new_title, adoption=False):
    """袭封纪事：世袭罔替（或过继承封）。"""
    if adoption:
        return f"{dead_title}薨无嗣，以{heir_name}嗣之，袭封{new_title}，奉其宗祀。"
    return pick(
        f"{dead_title}薨，{heir_suffix}{heir_name}袭封{new_title}。",
        f"{dead_title}薨，{heir_suffix}{heir_name}嗣立，仍其封号，世袭罔替。",
    )


def extinct_fief_text(title):
    """除国纪事：封国无嗣。"""
    return pick(
        f"{title}国无嗣，除其封，国除。",
        f"{title}国绝，诏以其封号归之有司，国除。",
    )


# —— 史臣曰（在位总评与亡国终论） ——

SHICHEN_CLAUSES = {
    "shengshi": ["四夷宾服，仓廪充实", "文治勃兴，海内殷富", "兵戈偃息，年谷屡丰"],
    "zhongxing": ["危而复安，衰而复振", "披荆剪棘，再造王室", "任贤勿贰，去邪勿疑"],
    "youwei": ["勤于政事，纲纪粗修", "选贤任能，庶政毕举", "损膳却贡，以纾民力"],
    "shoucheng": ["恪守成宪，垂拱无为", "循故事而不敢失", "天下无事，上下相安"],
    "shuai": ["纪纲日弛，用度日繁", "权幸竞进，贿赂公行", "忠谏不闻，阙失日积"],
    "duanzuo": ["天不假年，志业未竟", "践祚未几而龙驭上宾"],
    "fallen": ["大厦既倾，独木何支", "天步艰难，终莫能挽", "亦可以观世变矣"],
    "nengruo": ["闇于知人，政由幸门", "优柔寡断，坐失事机"],
}

SHICHEN_CLOSING_UP = [
    "身没而国势犹隆，可谓盛矣。",
    "其功烈赫赫，足以光映简册矣。",
]
SHICHEN_CLOSING_MID = [
    "功过相权，犹为守文之主。",
    "虽无赫赫之名，亦无忽忽之失。",
]
SHICHEN_CLOSING_DOWN = [
    "国脉由是而斲丧，君子于此观世变焉。",
    "史臣书之，以垂后戒。",
]


def shichen_yu_reign(eval_result):
    """在位皇帝的「史臣曰」：由功绩评定所得标签组合成论。"""
    tags = set((eval_result or {}).get("tags") or [])
    years = (eval_result or {}).get("reign_years", 0) or 0
    net = (eval_result or {}).get("net", 0) or 0
    merit = (eval_result or {}).get("merit", 0) or 0

    if "founder" in tags:
        return "史臣曰：帝以雄略定鼎，肇造区夏，百尔经营，功在开创。"
    if not tags:
        return ""

    opening = f"帝在位{cn_num(years)}年" if years >= 2 else "帝践祚未几"
    body = []
    if "shengshi" in tags or merit >= 14:
        body.append(random.choice(SHICHEN_CLAUSES["shengshi"]))
    if "zhongxing" in tags:
        body.append(random.choice(SHICHEN_CLAUSES["zhongxing"]))
    if "youwei" in tags and not body:
        body.append(random.choice(SHICHEN_CLAUSES["youwei"]))
    if "shoucheng" in tags and not body:
        body.append(random.choice(SHICHEN_CLAUSES["shoucheng"]))
    if "nengruo" in tags and not body:
        body.append(random.choice(SHICHEN_CLAUSES["nengruo"]))
    if "shuai" in tags:
        body.append(random.choice(SHICHEN_CLAUSES["shuai"]))
    if "duanzuo" in tags:
        body.append(random.choice(SHICHEN_CLAUSES["duanzuo"]))
    if "fallen" in tags:
        body.append(random.choice(SHICHEN_CLAUSES["fallen"]))
    if not body:
        body.append("为守成之主，无所表见")
    if len(body) > 3:
        body = body[:3]

    if net >= 10:
        closing = random.choice(SHICHEN_CLOSING_UP)
    elif net >= -8:
        closing = random.choice(SHICHEN_CLOSING_MID)
    else:
        closing = random.choice(SHICHEN_CLOSING_DOWN)
    return f"史臣曰：{opening}，{'；'.join(body)}。{closing}"


FALL_SHICHEN = {
    "天命": "气数既尽，非人力所能支",
    "绝嗣": "宗支既绝，大统无所托",
    "民变": "牧民失道，饥氓揭竿而宗社遂墟",
    "边衅": "武备不修，遂使胡骑饮马于阙下",
}


def shichen_yu_fall(dynasty, dynasty_age, emperor_count, reason):
    """亡国终论：一整朝的盖棺定论（结束界面纪事末笔）。"""
    years = max(0, int(dynasty_age or 0))
    count = max(1, int(emperor_count or 1))
    cause = FALL_SHICHEN.get(reason, "气数既尽，非人力所能支")
    return (
        f"史臣曰：{dynasty}氏享国{cn_num(years)}年，历帝{cn_num(count)}世，"
        f"而竟以{cause}。天命靡常，惟德是辅——后之视今，亦犹今之视昔，鉴之哉！"
    )


# —— 人物考语（详情弹窗一句史评） ——

KAO_MILITARY_TOP = [
    "骁果善战，威行边徼", "临阵身先，士乐为用", "沉毅有大将略",
    "临机审势，号令简明", "持重而知进退，部伍服其节制",
    "习于军旅，处变而不失其度",
]
KAO_YINZHI = [
    "性深阻有城府，人莫测其际", "外若坦夷，中实深刻", "多机数，喜怒不形于色",
    "言笑不形喜愠，临事每留余地", "处同列之间，常以静默观其向背",
    "外示宽和，胸中自有筹算",
]
KAO_GENGZHI = [
    "遇事敢言，无所回隐", "峭直不阿，以风节自将", "亢直好面折，同列多惮之",
    "论事据理，不肯随声附和", "闻有阙失，虽涉权贵亦直陈之",
    "持论峻切，未尝以私意改其所守",
]
KAO_ABILITY_TOP_BAD = [
    "才具雄伟而行己不羁", "器干开敏，然少检束",
    "才足任繁剧，持身却少顾忌", "临事多有断制，独行己未能谨饬",
]
KAO_ABILITY_TOP = [
    "材略雄伟", "器识宏深", "才兼文武",
    "识虑周详，临政能决其大端", "应务敏给，繁剧之事亦可办治",
    "通达时务，遇事能持其要",
]
KAO_AMBITIOUS = [
    "志大而锐于进", "热中功名，勇于任事", "夤缘希进，所至有声",
    "务求自见，遇有差遣辄先请行", "锐意进取，声名每先于资望",
    "好以事功自许，不甘居人后",
]
KAO_INTEGRITY_TOP = [
    "清操绝俗", "风裁峻整", "清介自守，不苟取与",
    "居官守约，馈遗一概不受", "持身有度，取予之间尤谨",
    "不以势利易其操，清议称之",
]
KAO_ABILITY_MID = [
    "才猷练达", "明习故事", "勤于其职",
    "熟于案牍，处置多循成法", "条理尚明，所司事务鲜有稽迟",
    "遇事能守常度，亦知通融其宜",
]
KAO_INTEGRITY_LOW = [
    "清誉有亏，物议薄之", "操行不饬，为清议所抑",
    "交游请托颇多，时论以为未清", "取予之间不甚自持，乡评少所称许",
    "居官未能远嫌，议者每以此短之",
]
KAO_STEADY = [
    "谨饬自将", "循资守职", "雅饬无大过",
    "奉职循常，举止不失绳墨", "持身谨厚，未闻显著过失",
    "安于职分，所行大抵平允",
]
KAO_PLAIN = [
    "才具平平", "守常而无所短长", "碌碌无所表见",
    "循例供职，未见卓异之举", "随众奉行，难称有独到之识",
    "居官仅守常程，声名不出闾里",
]


def person_kao(ability, ambition=None, integrity=None, military=False, personality=None):
    """一句考语：材具/志节/名节合观（详情弹窗用，算即弃不留档）。

    personality 为性情标签列表（见 roll_personality）：阴鸷/耿直者
    考语改从其性，不以材具一概而论。
    """
    try:
        ab = int(ability)
    except (TypeError, ValueError):
        ab = 5
    am = int(ambition) if isinstance(ambition, (int, float)) else None
    ig = int(integrity) if isinstance(integrity, (int, float)) else None
    pers = [p for p in (personality or []) if isinstance(p, str)]

    if military and ab >= 8:
        return _display_random.choice(KAO_MILITARY_TOP)
    if "阴鸷" in pers and ab >= 6:
        return _display_random.choice(KAO_YINZHI)
    if "耿直" in pers and ab >= 5 and not (ig is not None and ig <= 3):
        return _display_random.choice(KAO_GENGZHI)
    if ab >= 8 and ig is not None and ig <= 3:
        return _display_random.choice(KAO_ABILITY_TOP_BAD)
    if ab >= 8:
        return _display_random.choice(KAO_ABILITY_TOP)
    if am is not None and am >= 8 and ab >= 6:
        return _display_random.choice(KAO_AMBITIOUS)
    if ig is not None and ig >= 8:
        return _display_random.choice(KAO_INTEGRITY_TOP)
    if ab >= 6:
        return _display_random.choice(KAO_ABILITY_MID)
    if ig is not None and ig <= 2:
        return _display_random.choice(KAO_INTEGRITY_LOW)
    if ab >= 4:
        return _display_random.choice(KAO_STEADY)
    return _display_random.choice(KAO_PLAIN)


# —— 天人感应：灾异·祥瑞词池（见 mixins/omen.py 年度结算） ——

OMEN_AUSPICIOUS = [
    {"text": "凤凰见于{省}，羽仪五色，群臣表贺，上御楼受之。",
     "weight": 1, "hp": 2, "emperor_hp": 1, "dims": {"民力": 1, "吏治": 1}, "hp_min": 70},
    {"text": "{省}献嘉禾，一茎数穗，以为太平之瑞。",
     "weight": 2, "hp": 1, "hp_min": 60},
    {"text": "醴泉出于{府}，味甘如醴，汲者日至。",
     "weight": 1, "hp": 1, "hp_min": 65},
    {"text": "庆云见，郁郁纷纷，史馆绘图以进。",
     "weight": 1, "hp": 1, "hp_min": 70},
    {"text": "白鹿见于{省}山中，有司函献于朝。",
     "weight": 1, "hp": 1, "hp_min": 65},
    {"text": "黄河清三日，诏告天下，以为治定之符。",
     "weight": 0.5, "hp": 2, "dims": {"民力": 1}, "hp_min": 75},
    {"text": "太庙产芝九茎，群臣称贺，上亲荐于庙。",
     "weight": 1, "hp": 1, "hp_min": 65},
]

OMEN_OMINOUS = [
    {"text": "日食，昼晦星见，上避殿减膳，诏求直言。",
     "weight": 2, "hp": -2, "dims": {"吏治": -1}},
    {"text": "彗星见于东南，光扫文昌，诏中外修省。",
     "weight": 1, "hp": -2, "dims": {"吏治": -1}, "dim_max": {"吏治": 50}},
    {"text": "京师地震，城楼宫墙多圮，民庐倾颓。",
     "weight": 1.5, "hp": -2, "dims": {"民力": -1}},
    {"text": "星陨如雨，占者以为大变之兆，上下惴惴。",
     "weight": 1, "hp": -2, "dim_max": {"民力": 40}},
    {"text": "六月降霜，陨霜杀菽，言者以为刑罚失中之应。",
     "weight": 1, "hp": -1, "dims": {"吏治": -1}, "dim_max": {"吏治": 45}},
    {"text": "太白经天，兵象也，边报日至。",
     "weight": 1, "hp": -1, "dims": {"军备": -1}, "dim_max": {"军备": 45}},
    {"text": "宫中夜火，焚谨身殿，帑藏多毁。",
     "weight": 1, "hp": -2, "dims": {"财赋": -1}},
    {"text": "太仓告匮，京师斗米千钱，民有菜色。",
     "weight": 1, "hp": -1, "dims": {"民力": -1, "财赋": -1}, "dim_max": {"财赋": 35}},
    {"text": "河决{府}，漂庐舍无算，诏发邻郡丁夫塞之。",
     "weight": 1.5, "hp": -2, "dims": {"民力": -2}, "dim_max": {"民力": 45}},
    {"text": "大旱，赤地千里，遣官祷雨于岳渎。",
     "weight": 1.5, "hp": -1, "dims": {"民力": -1}, "dim_max": {"民力": 50}},
    {"text": "蝗蔽天日，食稼殆尽，诏民捕蝗给粟。",
     "weight": 1, "hp": -2, "dims": {"民力": -2}, "dim_max": {"民力": 40}},
    {"text": "妖星出，声如雷，占曰「凶」，中外惊疑。",
     "weight": 0.5, "hp": -2, "dim_max": {"民力": 30}},
]

# —— 谶谣民风（祸至之前，谣先为之） ——

BALLAD_POOLS = {
    "rebel": {
        "prefixes": ["中原传谣曰", "饥民歌曰", "闾巷谣曰", "盗中传唱曰"],
        "verses": [
            "贼来如梳，兵来如篦，官来如剃。",
            "官仓有粟不得食，儿啼腹中母啮指。",
            "宁作断头鬼，不作催科户。",
            "一朝烽火起，富家无稚子。",
        ],
    },
    "doom": {
        "prefixes": ["京师小儿谣曰", "都市传谣曰", "掖庭皆歌曰"],
        "verses": [
            "日头又落西山岗，城头野草夜夜长。",
            "月晕而风，础润而雨，街市相顾无语。",
            "城门开，城门闭，文书夜里走马递。",
            "白雁集殿前，岁晏不复言。",
        ],
    },
    "wokou": {
        "prefixes": ["沿海谣曰", "闽浙民谣曰"],
        "verses": ["倭刀如霜雪，海水赤如血，海边人家夜不敢烛。"],
    },
    "steppe": {
        "prefixes": ["边郡谣曰", "戍卒歌曰"],
        "verses": ["风从北来，吹折辕门旗，胡马夜渡冰壕来。"],
    },
}


def ballad_text(kind):
    """谶谣文案：「京师小儿谣曰：「……」」；词库按触发源分类。"""
    pool = BALLAD_POOLS.get(kind)
    if not pool:
        return ""
    return f"{random.choice(pool['prefixes'])}：「{random.choice(pool['verses'])}」"


# —— 界面雅化（app.py 取用的成句助手） ——

KAO_LABEL = "考语"


def reign_banner_text(dynasty, year_number, era_label, year):
    """主横幅：国号 · 年号纪年 · 岁次干支。"""
    return f"　{dynasty}　·　{year_number}{era_label}年　·　岁次{ganzhi_of(year)}　"


def hp_display(hp):
    try:
        hp = int(round(float(hp)))
    except (TypeError, ValueError):
        hp = 0
    return f"{hp}　{hp_state_phrase(hp)}"


def age_display(age):
    try:
        age = int(age)
    except (TypeError, ValueError):
        return str(age)
    return f"春秋{cn_num(age)}"


def ab_display(ab):
    return f"{ab}（{pinji_of(ab)}）"


def ab_table_text(ab):
    return f"{ab}·{pinji_of(ab)}"


def dim_bar_text(name, value, prev_value=None):
    grade = "殷" if value >= 75 else "平" if value >= 50 else "耗" if value >= 30 else "敝"
    base = (value - prev_value) if prev_value is not None else 0.0
    arrow = trend_arrow(base)
    return f"{value:.0f} · {grade} {arrow}　{dim_comment(name, value)}"


def steppe_strength_text(khan, strength):
    if khan:
        grade = "诸部渐附" if strength < 45 else ("控弦数十万" if strength < 75 else "势凌中原")
        return f"北虏：{khan}一统诸部，{grade}（兵势 {strength:.0f}）"
    return f"北虏：诸部离散，互市相安（兵势 {strength:.0f}）"


def rebel_strength_text(strength, status):
    return f"兵势 {strength:.0f} · {status}"


# —— 朝堂：拜相 · 卒 · 权臣 ——

def shoufu_appoint_text(name):
    return pick(
        f"拜{name}为内阁首辅，总揽机务。",
        f"进{name}为首辅，票拟皆出其手，百官聿从。",
        f"诏{name}居首揆，入预机务，朝野属望。",
        f"命{name}居内阁首辅之任，章奏票拟皆令参详。",
        f"以{name}为首辅，列阁臣之长，参决中外机务。",
        f"诏拜{name}入阁秉政，居揆席而综理章奏。",
        f"首辅之任以{name}当之，诏下，百司知所禀承。",
        f"进{name}为内阁首辅，机务所关，悉令共裁。",
    )


def quanchen_text(name):
    return pick(
        f"首辅{name}秉政日久，中外奏章皆决于私第，帝拱手而已。",
        f"政事一决于首辅{name}私邸，六曹惟画诺而已，帝深居而不问。",
    )


def shoufu_die_text(name, zeng, shi):
    return pick(
        f"内阁首辅{name}卒于任上，帝辍朝三日{zeng}{shi}。",
        f"首辅{name}薨于位，上震悼，赐祭葬如制{zeng}{shi}。",
        f"内阁首辅{name}卒，恤典有加{zeng}{shi}，廷臣临吊焉。",
        f"揆席{name}卒于任，讣闻入朝，朝廷举哀{zeng}{shi}。",
        f"首辅{name}薨，内阁失其长，诏所司议恤{zeng}{shi}。",
        f"内阁首辅{name}卒，廷臣奉讣以闻，恤典从优{zeng}{shi}。",
    )


def shoufu_sudden_text(name, zeng, shi):
    return pick(
        f"内阁首辅{name}暴卒于任上，朝野骇愕{zeng}{shi}。",
        f"首辅{name}晨起视草，疾作而卒，中外骇愕{zeng}{shi}。",
        f"首辅{name}猝然卒于任所，讣至，朝野相顾惊愕{zeng}{shi}。",
        f"内阁首辅{name}遽尔长逝，机务一时失其主持{zeng}{shi}。",
    )


# —— 后妃：册后 ——

def harem_invest_text(surname, consorts, father_jue):
    names = "、".join(list(consorts or [])[:2])
    return pick(
        f"册{surname}氏为皇后，纳{names}等为妃嫔，推恩后族，封其父为{father_jue}。",
        f"诏册{surname}氏为皇后，布告天下，妃嫔同纳，后父封{father_jue}，恩礼有加。",
    )


# —— 内臣：权宦 · 倾轧 · 贤珰 · 东厂 ——

def quan_huan_text(name):
    return pick(
        f"帝冲暗，批红之权尽归司礼监{name}，「相权转归之寺人」，外廷仰其鼻息。",
        f"司礼监{name}掌批红，章奏多决于禁中，外廷莫敢撄之。",
    )


def eunuch_strife_text(shoufu_name, name):
    return pick(
        f"首辅{shoufu_name}与司礼监{name}相倾轧，章奏数留中，朝政日非。",
        f"外廷{shoufu_name}与内廷{name}交恶，文书壅滞，政令数出而数改。",
    )


def xian_dang_text(name):
    return pick(
        f"司礼监{name}谨恪辅政，批红平允，政令无所壅蔽。",
        f"掌印{name}小心慎密，补牍无遗误，上下安之。",
    )


def dongchang_good_text(name):
    return pick(
        f"东厂太监{name}缉获妖言谋逆于萌芽，宥不及无辜，中外安之。",
        f"厂督{name}廉干缉事，得奸宄于未发，狱辞明审，人不冤滥。",
    )


def dongchang_bad_text(name):
    return pick(
        f"东厂太监{name}遣逻卒四出，侦及闺门，官民惴惴莫敢言。",
        f"缇骑四出，诇事者罗织成风，皆{name}主之，朝野侧目。",
    )


# —— 武备：边镇 · 锦衣卫 ——

def border_vacant_text(station):
    return pick(
        f"{station}寇骑入犯，守将虚位，烽燧不警，边民苦之。",
        f"{station}戍务久悬，虏骑数入，边吏以闻，廷议屡虚悬。",
    )


def border_martyr_text(station, name, shi):
    return pick(
        f"寇大入{station}，总兵{name}身先士卒，力战殉国{shi}，边人立祠祀之。",
        f"虏众奄至{station}，总兵{name}督战城下，矢石交加而殁{shi}，朝廷恤典有加。",
    )


def border_lose_text(station, name):
    return pick(
        f"寇犯{station}，总兵{name}御之失利，丧师辱国，京师震动。",
        f"{station}之战不利，总兵{name}拥兵不进，弃堡而遁，言官交章论劾。",
    )


def border_sortie_text(station, name):
    return pick(
        f"{station}总兵{name}督兵出塞，邀击于境上，斩获甚众，捷书闻于朝。",
        f"总兵{name}自{station}出塞捣巢，焚其庐帐，虏遁漠北，露布以闻。",
    )


def jinyiwei_good_text(name):
    return pick(
        f"锦衣卫指挥使{name}缉获奸细于京师，鞫得逆谋，捕斩无遗，中外肃然。",
        f"缇帅{name}廉干缉事，得谋逆者于未发，狱辞明审，人不冤滥。",
    )


def jinyiwei_bad_text(name):
    return pick(
        f"锦衣卫指挥使{name}罗织成狱，株连无辜，朝野惴惴。",
        f"缇帅{name}遣校尉四出侦事，告讦纷起，人人自危。",
    )


# —— 流寇：蜂起 · 抚剿 · 破京 ——

def rebel_rise_text(region, leader, banner, origin_note):
    return pick(
        f"{region}饥民推{leader}为首，揭竿而起，旗号「{banner}」，{origin_note}，旬月间众至数万。",
        f"{region}大饥，饥民啸聚，奉{leader}为渠帅，倡言「{banner}」，{origin_note}，州县莫能制。",
        f"{leader}起于{region}，饥民蚁附，树旗曰「{banner}」，{origin_note}，烽火彻于郡邑。",
    )


def rebel_amnesty_text(region, leader):
    return pick(
        f"{region}贼{leader}势穷请降，诏赦其罪，散其众归农，一方遂安。",
        f"渠帅{leader}诣军门乞抚，诏许之，给牛种令归农，{region}稍宁。",
    )


def rebel_capture_text(region, leader):
    return pick(
        f"官军穷追合击，{region}贼渠{leader}就擒伏诛，余众溃散，捷闻，中外相庆。",
        f"{region}捷：官军设伏擒渠帅{leader}，槛送京师，磔于市，余党星散。",
    )


def rebel_push_text(region):
    return pick(
        f"官军进剿{region}，斩获甚众，贼势稍沮，而流劫如故。",
        f"官军逐贼于{region}，互有杀伤，贼转入山谷，官兵不能穷追。",
    )


def rebel_lose_text(region):
    return pick(
        f"官军会剿{region}贼失利，丧师费饷，贼焰转炽，州县望风婴城自守。",
        f"剿贼之师溃于{region}，辎重尽弃，贼势大张，畿辅为之戒严。",
    )


def rebel_scatter_text(region, leader):
    return f"{region}余贼食尽，党与星散，渠帅{leader}为乡人所缚献阙下。"


def rebel_breach_text(leader):
    return pick(
        f"贼渠{leader}长驱犯阙，京师陷，帝殉社稷，国祚遂终——史所谓「以流贼亡国」者。",
        f"{leader}率众直薄京师，城破，帝崩于社稷，海内震悼——史所谓「以流贼亡国」者。",
    )


# —— 外患：草原 · 倭警 · 朝贡 ——

def khan_dead_text(khan):
    return pick(
        f"草原诸部叛{khan}，可汗为部人所杀，塞外复分为诸部，互市如故。",
        f"{khan}政令不行，诸部离散，可汗为其下所弑，边警稍纾。",
    )


def steppe_unify_text(khan):
    return pick(
        f"草原雄桀{khan}并吞诸部，自立为可汗，控弦之士数十万，边郡告警。",
        f"{khan}帐落日盛，胁诸部奉为主，号令漠北，烽燧屡警。",
    )


def raid_repel_text(khan):
    lead = f"{khan}遣骑犯边，" if khan else "虏骑犯边，"
    return pick(
        lead + "守将坚壁清野，纵奇兵邀击，斩获甚众，虏遁去，边人安堵。",
        lead + "边将出塞邀之，虏不利而退，斩获以闻，九边稍安。",
    )


def steppe_grand_raid_text(khan, south_move):
    lead = f"{khan}悉众大举入犯，" if khan else "虏悉众大举入犯，"
    text = pick(
        lead + "连陷边堡，烽火彻于畿甸，掳掠人畜百万计而去。",
        lead + "长驱而南，诸镇望风，深入千里，饱掠而归。",
    )
    if south_move:
        text += "警闻于朝，京师戒严，议者争言南迁，人心汹汹。"
    return text


def raid_small_text():
    return pick(
        "虏骑零骑入钞边堡，驱掠人畜，官军逐之，不及而还。",
        "虏小队犯边，杀掠边民数十，守臣以闻，边备复饬。",
    )


def steppe_breach_text(khan):
    return pick(
        f"{khan}悉控弦之士破关而南，边将望风奔溃，胡骑长驱，京师陷，国祚遂终——史所谓「以边衅亡国」者。",
        f"{khan}并力叩关，关门失守，铁骑蹂躏畿辅，社稷倾覆——史所谓「以边衅亡国」者。",
    )


def wokou_rise_text():
    return pick(
        "海寇连樯犯沿海诸郡，所过焚掠，海道梗塞，商旅不行。",
        "倭舶数百突入浙闽，焚官廨，掠民赀，滨海骚然。",
    )


def wokou_pacify_text():
    return pick(
        "官军大破海寇于海上，焚其舟舰，余党遁去，海道复通。",
        "水师剿倭于外洋，沉其巨舰，俘斩以千计，海警遂息。",
    )


def tribute_text(state):
    return pick(
        f"{state}遣使入贡方物，朝廷宴劳甚厚，还赐袭衣彩币，诸蕃以次朝于阙下。",
        f"{state}贡使至阙，献方物，礼成而归，赐赉有加。",
    )


def shoufu_home_text(name, zeng, shihao):
    """前首辅薨于里第（致仕后终老）。"""
    return pick(
        f"前首辅{name}薨于里第{zeng}，谥{shihao}。",
        f"故首辅{name}卒于家{zeng}，恩赐谥{shihao}，有司治丧如仪。",
    )


def shoufu_jiaxian_text(name, jiaxian):
    """首辅加官衔（公孤兼宫衔）。"""
    return pick(
        f"首辅{name}辅政有年，勋德茂著，加{jiaxian}衔。",
        f"诏加首辅{name}{jiaxian}，恩数优异，廷臣荣之。",
    )


def shoufu_tejin_text(name):
    """首辅特进殊恩（散阶越至特进光禄大夫）。"""
    return pick(
        f"首辅{name}勋望冠世，诏加特进，位在群臣之上。",
        f"进首辅{name}特进，班列绝席，宠遇冠于百僚。",
    )


# —— 天下大势词池（dynasty_function_st 取用，V1.70 二期） ——

def dynasty_state_text(hp, ab, reclusive=False):
    """天下大势一句：按国运档 × 帝王能力分支取词，怠政者另缀一笔。"""
    if hp >= 90:
        pool = (["开元盛世，万国来朝", "海内殷富，四夷宾服"]
                if ab >= 8 else ["国泰民安，海晏河清", "仓廪充实，礼乐大兴"])
    elif hp >= 80:
        pool = (["风调雨顺，百业兴旺", "政通人和，物阜民丰"]
                if ab >= 6 else ["天下承平，守成之局", "四方无事，岁月晏然"])
    elif hp >= 60:
        if ab >= 7:
            pool = ["中兴在望，奋发图强", "励精图治，气象一新"]
        elif ab <= 4:
            pool = ["外强中干，隐患暗生", "君弱臣嬉，纲纪渐弛"]
        else:
            pool = ["差强人意，平平无奇", "不好不坏，将就之局"]
    elif hp >= 40:
        pool = (["励精图治，力挽狂澜", "大厦将扶，危而复安"]
                if ab >= 8 else ["山雨欲来，动荡不安", "内忧外患，此起彼伏"])
    elif hp >= 20:
        pool = (["独木难支，夕阳无限", "擎天一柱，独撑危局"]
                if ab >= 9 else ["风雨飘摇，国势倾颓", "纪纲大坏，祸乱相寻"])
    elif hp >= 10:
        pool = ["不绝如缕，大厦将倾", "气若游丝，命悬一线"]
    else:
        pool = ["亡国之兆，日暮途穷", "山穷水尽，社稷将墟"]
    text = random.choice(pool)
    if reclusive and hp >= 60:
        text += "；帝深居禁中，不视朝者有年矣"
    return text


# —— 纪事分类（事件表着色用）：灾 → 丧 → 军 → 贺 优先判定 ——

# 分类着色（事件表前景色；灾=朱 丧=灰 军=金 贺=青）
EVENT_CATEGORY_COLORS = {
    "灾": "#b03a2e",
    "丧": "#808a94",
    "军": "#b8860b",
    "贺": "#3d7c5f",
}

EVENT_CATEGORY_KEYWORDS = {
    "灾": ("日食", "彗星", "地震", "星陨", "降霜", "大旱", "蝗", "河决", "地动",
           "失火", "瘟疫", "大饥", "人相食", "妖星", "妖教", "太白经天", "天变"),
    "丧": ("崩", "薨", "殉国", "殉社稷", "力战殉", "暴卒", "卒于任", "卒，",
           "殇", "夭，"),
    "军": ("入犯", "犯边", "大捷", "出塞", "会剿", "寇", "虏", "倭", "献俘",
           "哗变", "破京", "破关", "兵变", "边警", "烽"),
    "贺": ("凤凰", "嘉禾", "醴泉", "庆云", "白鹿", "黄河清", "灵芝", "瑞麦",
           "甘露", "入贡", "朝贡", "大魁天下", "皇太子", "皇太孙", "即皇帝位",
           "建元", "改元", "之国", "袭封", "亲政", "万寿"),
}


def event_category(text):
    """纪事分类键（灾/丧/军/贺），无属则空串。"""
    for key in ("灾", "丧", "军", "贺"):
        for kw in EVENT_CATEGORY_KEYWORDS[key]:
            if kw in text:
                return key
    return ""


# —— 财赋 · 科举 · 地方 · 后妃变体池（二期） ——

def extra_tax_text():
    return pick(
        "国用不给，廷议额赋外增派，州县奉行，民间愁叹。",
        "度支告匮，加派之令下，田亩加征，闾阎嗟怨。",
    )


def empty_treasury_text():
    return pick(
        "太仓库竭，京营边镇饷银积欠经年，士卒有菜色。",
        "帑藏如洗，饷司告罄，边镇请饷之疏日数十上。",
    )


def mutiny_text():
    return pick(
        "边镇戍卒以积欠饷银鼓噪哗变，杀官据城，旋经抚谕而定，然军心之坏自此始。",
        "戍卒索饷鼓噪，缚辱将吏，焚毁公廨，抚定之后，骄悍难制如故。",
    )


def relief_text():
    return pick(
        "发帑金赈济被灾诸郡，蠲免逋赋，民情感悦。",
        "诏发内帑赈恤灾地，缓征减免有差，流民渐复业。",
    )


def mine_tax_start_text():
    return pick(
        "国用大匮，用中官言，遣矿监税使分行天下郡县，中官衔命四出，商民汹汹。",
        "库藏屡空，中官请开矿税，诏从之，使节络绎于道，所在骚然。",
    )


def mine_tax_stop_text():
    return pick(
        "诏罢各处矿监税使，撤中官还京，商民称庆。",
        "矿税之使尽撤，恩诏颁行，商旅欢呼于道。",
    )


def exam_session_text(enke_txt, chief_txt, total, zy, bangyan, tanhua):
    return pick(
        f"{enke_txt}三月，会试天下贡士，{chief_txt}知贡举，取士{total}人；"
        f"殿试赐{zy}进士及第（状元），{bangyan}为榜眼，{tanhua}为探花。"
        f"状元授翰林院修撰，榜眼、探花俱授编修。",
        f"{enke_txt}礼部春闱既毕，{chief_txt}主其事，天下贡士集于京师，"
        f"中式{total}人。廷试传胪，{zy}大魁为一甲第一名，{bangyan}、{tanhua}"
        f"亚之，授职如故事。",
        f"{enke_txt}开科取士，{chief_txt}知贡举，闱中衡文，得士{total}人。"
        f"金榜传胪：状元{zy}、榜眼{bangyan}、探花{tanhua}，一甲俱入翰林，"
        f"士林荣之。",
        f"{enke_txt}会试既竣，{chief_txt}等校文定次，取中{total}人。"
        f"廷试传胪，{zy}居一甲第一，{bangyan}、{tanhua}依次列一甲二、三名，"
        f"依制授职于翰林。",
        f"{enke_txt}春闱录取贡士{total}，{chief_txt}主持校阅。"
        f"殿廷唱名，{zy}为状元，{bangyan}为榜眼，{tanhua}为探花，榜示礼部。",
        f"{enke_txt}{chief_txt}典试，校定中式者{total}人；廷试后，"
        f"{zy}、{bangyan}、{tanhua}分膺一甲三名，传胪之礼毕。",
    )


# —— 殿试策问（每科一道，按当朝局势选题；登科录卷首展示） ——

CEWEN_POOLS = {
    "边饷": [
        "问：九边岁费浩繁，而虏警岁闻，饷道屡梗。夫足食足兵，古有明训，"
        "今何以清屯田之旧、通盐法之利，使边储自实而不扰闾阎？诸生其敷陈之。",
        "问：养兵百万，费居国用之半，而将惰卒骄，缓急何恃？"
        "其何以汰冗兵、核虚籍，兵可为用而饷不告匮？",
    ],
    "河工": [
        "问：河水善溃，漂没田庐，漕道因之浅涩。夫治河所以保漕，"
        "疏与筑孰先？束水攻沙之说可行于今否？诸生详对毋隐。",
        "问：陂塘圩堰，所以备旱潦也。比岁水旱频仍，水利不修，"
        "其何以劝农官、浚川防，使泽被于民？",
    ],
    "理财": [
        "问：国用日繁，帑藏屡空，加派则伤民，凿空则扰商。"
        "夫理财有道，开源节流孰急？其何以裕国课而纾民力？",
        "问：盐铁榷酤，利之所在，弊亦随之。私贩横而课额亏，"
        "其何以清其源、正其法，使国用不匮而民不告病？",
    ],
    "吏治": [
        "问：守令亲民之官，政之治忽系焉。今考课之典虽行，而贪墨未息，"
        "其何以饬吏治、恤民瘼，使良法不归于具文？",
        "问：讼狱不平，则民无所措手足。淹系积岁，瘐死相望，"
        "其何以清刑狱、慎恤辜，俾狱讼以平？",
    ],
    "朋党": [
        "问：比年以来，朝士各分门户，交相攻讦，政多牵掣。"
        "夫君子和而不同，其何以破党同伐异之私，使公论复行？",
        "问：同榜为同年，同乡为乡谊，声气既通，门户遂立。"
        "其何以使人臣秉公去私，不以朋比害朝政？",
    ],
    "礼乐": [
        "问：礼乐百年而后兴。今承平日久，雅乐浸微，庠序之教亦有名寡实，"
        "其何以正人心、厚风俗，成一代之文治？",
        "问：郊祀宗庙之礼，所以报本也。仪注沿革，议者不一，"
        "其何以折中至当，垂为一代之典？",
    ],
}


def exam_cewen(dims, n_parties=0):
    """策问选题：四维最耗处先问，党盛问朋党，承平问礼乐。

    返回 (主题, 策问题文)。
    """
    dims = dims or {}
    n_parties = n_parties or 0
    if n_parties >= 3:
        theme = "朋党"
    elif not dims:
        theme = "礼乐"
    else:
        worst = min(dims.items(), key=lambda kv: kv[1])
        theme = {
            "军备": "边饷", "民力": "河工", "财赋": "理财", "吏治": "吏治",
        }.get(worst[0], "礼乐")
        if worst[1] >= 75:
            theme = "礼乐"
    pool = CEWEN_POOLS.get(theme) or CEWEN_POOLS["礼乐"]
    return theme, random.choice(pool)


def local_official_die_text(post_disp, name, shi):
    return pick(
        f"{post_disp}{name}卒于任，吏民巷哭{shi}。",
        f"{post_disp}{name}以疾卒于官{shi}，属吏百姓哭送于道。",
        f"{post_disp}{name}卒于官舍，讣告所至，吏民为之悼惜{shi}。",
        f"{post_disp}{name}在任而卒，治丧之际，乡民相率致哀{shi}。",
        f"{post_disp}{name}以疾终于官次，僚属具状闻于上{shi}。",
        f"{post_disp}{name}卒于任所，属吏奉柩归里，士民送之{shi}。",
    )


def local_official_retire_text(post_disp, name):
    return pick(
        f"{post_disp}{name}上疏乞骸骨，帝优诏许之。",
        f"{post_disp}{name}以老病求去，温旨慰留不得，赐驰驿归。",
        f"{post_disp}{name}年老上章乞休，诏许致仕，仍给驿以归。",
        f"{post_disp}{name}再疏求退，朝廷念其年劳，准其解任。",
        f"{post_disp}{name}以疾陈情乞归，温诏允其所请。",
        f"{post_disp}{name}自陈衰病，不堪职事，奉旨致仕还乡。",
    )


def local_minbian_text(region, name):
    return pick(
        f"{region}民变，乱民焚州破县，巡抚{name}调度无方。",
        f"{region}奸民啸聚起事，燔官署、戕吏胥，巡抚{name}弹压失宜。",
        f"{region}盗众聚而为乱，州县告急，巡抚{name}未能遏其锋。",
        f"{region}郡邑警闻，乱众乘隙滋蔓，巡抚{name}抚剿失宜。",
        f"{region}民乱相仍，官府驰报，巡抚{name}调兵应接不及。",
        f"{region}盗起郡县，闾里骚然，巡抚{name}处置乖方。",
    )


def dowager_death_text(name):
    return pick(
        f"皇太后{name}崩，上尊谥，罢朝如仪。",
        f"皇太后{name}崩，帝哀毁尽礼，丧葬如制。",
    )


def regency_text(name):
    return pick(
        f"帝冲年践祚，太后{name}垂帘听政，诏令皆出宫闱，外廷凛然。",
        f"主少国疑，太后{name}临朝称制，中外奏事皆白太后而后行。",
    )


def waiqi_tyrant_text(name, relation):
    return pick(
        f"外戚{name}（{relation}）交通中官，请托公行，威福自专，朝士侧目。",
        f"后族{name}骄纵横恣，夺人田宅，有司莫敢问，公论愤之。",
    )


# —— 性情（掷于入仕/入宫之初，终身不易；见 models.roll 调用） ——

# 性情标签 → 一句形似之状（详情弹窗/列传取用）
PERSONALITY_DESC = {
    # 文臣
    "严刻": "驭下严急，少所宽假",
    "宽厚": "襟度宽洪，务存大体",
    "躁进": "锐于进取，耻居人后",
    "持重": "深沈有器局，不妄言动",
    "阴鸷": "深阻有城府，喜怒不形于色",
    "耿直": "遇事敢言，不避权贵",
    "圆滑": "和而不流，与时俯仰",
    "简静": "性俭素，寡营欲",
    # 武臣
    "骁果": "骁勇果决，敢深入",
    "沉毅": "沉毅寡言，临危不乱",
    "豪迈": "倜傥好义，重然诺",
    "谨慎": "用兵持重，不为侥幸",
    "暴戾": "性卞急，驭军严酷",
    "狡狯": "多权数，善因事制变",
    # 内臣
    "谨密": "小心慎密，口不言宫禁事",
    "慧黠": "敏慧善承意旨",
    "横暴": "恃宠而骄，作威作福",
    "恭慎": "恭谨自持，未尝有过",
}

PERSONALITY_POOLS = {
    "civil": ["严刻", "宽厚", "躁进", "持重", "阴鸷", "耿直", "圆滑", "简静"],
    "military": ["骁果", "沉毅", "豪迈", "谨慎", "暴戾", "狡狯"],
    "eunuch": ["谨密", "慧黠", "横暴", "恭慎"],
}

# 互斥之性：一人不得兼有（严刻与宽厚、躁进与持重之类）
PERSONALITY_CONFLICTS = {
    frozenset({"严刻", "宽厚"}),
    frozenset({"躁进", "持重"}),
    frozenset({"阴鸷", "耿直"}),
    frozenset({"耿直", "圆滑"}),
    frozenset({"骁果", "谨慎"}),
    frozenset({"暴戾", "恭慎"}),
    frozenset({"横暴", "恭慎"}),
}


def roll_personality(kind="civil", second_chance=0.3):
    """掷性情：主性必有，次性以 second_chance 之数附掷（互斥者不同取）。

    kind 取 civil/military/eunuch 三池。返回标签列表（一至二枚）。
    """
    pool = PERSONALITY_POOLS.get(kind) or PERSONALITY_POOLS["civil"]
    first = random.choice(pool)
    traits = [first]
    if random.random() >= second_chance:
        return traits
    candidates = [
        t for t in pool
        if t != first and frozenset({t, first}) not in PERSONALITY_CONFLICTS
    ]
    if candidates:
        traits.append(random.choice(candidates))
    return traits


def personality_text(traits):
    """性情成句：「性严刻」「性阴鸷而躁进」；无性可书则空串。"""
    traits = [t for t in (traits or []) if t in PERSONALITY_DESC]
    if not traits:
        return ""
    if len(traits) == 1:
        return f"性{traits[0]}"
    return f"性{traits[0]}而{traits[1]}"


def personality_desc(traits):
    """性情形似之状（一行，顿号相连）；无则空串。"""
    descs = [PERSONALITY_DESC[t] for t in (traits or []) if t in PERSONALITY_DESC]
    return "；".join(descs)


# —— 皇帝性习（登基掷定一至二条，终身不易；轻挂钩各系统） ——

# 性习 → 形似之状（今上面板悬浮与实录取用）；键兼作机制挂钩之据
# （finance 好货矿税、emperor 耽于逸乐怠政、flavor._slot_palace 豹房）
EMPEROR_TRAITS = {
    "工诗善书": "天纵之才，御制诗文流传禁中",
    "精骑射": "便弓马，好驰骋校猎",
    "好神仙": "喜斋醮符箓之事，方士时召入宫",
    "喜营造": "好兴作，宫殿苑囿岁屡营缮",
    "耽于逸乐": "宴游无度，或多宿掖庭",
    "恭俭": "服御俭素，不事奢靡",
    "好货": "颇好货利，喜聚敛",
    "猜忌": "性多疑，左右小过亦加威福",
    "仁柔": "天性仁厚，不忍诛罚",
    "好学": "锐情经史，经筵日讲不辍",
}

# 互斥之习：一人不得兼有
EMPEROR_TRAIT_CONFLICTS = {
    frozenset({"恭俭", "好货"}),
    frozenset({"好学", "耽于逸乐"}),
    frozenset({"仁柔", "猜忌"}),
}


def roll_emperor_traits(second_chance=0.35):
    """掷性习：主习必有，次习以 second_chance 之数附掷（互斥者不同取）。"""
    pool = list(EMPEROR_TRAITS)
    first = random.choice(pool)
    traits = [first]
    if random.random() >= second_chance:
        return traits
    candidates = [
        t for t in pool
        if t != first and frozenset({t, first}) not in EMPEROR_TRAIT_CONFLICTS
    ]
    if candidates:
        traits.append(random.choice(candidates))
    return traits


def emperor_traits_text(traits):
    """性习成句（面板展示用，顿号相连）；无则「—」。"""
    traits = [t for t in (traits or []) if t in EMPEROR_TRAITS]
    return "、".join(traits) if traits else "—"


# —— 绰号（声望极端者得之；一朝而定，不轻更） ——

NICKNAME_QUANCHEN = ["刘棉花", "笑面夜叉", "铁壁阁老"]
NICKNAME_DULL_SHOUFU = ["三旨相公", "伴食宰相", "万岁阁老", "纸糊阁老"]
NICKNAME_JIUSHI = ["救时宰相", "有脚阳春"]
NICKNAME_MODEN = ["苏模棱", "模棱手"]
# 权宦之目（魏忠贤「九千岁」、刘瑾「立皇帝」故事）
NICKNAME_QUANHUAN = ["九千岁", "立皇帝", "内相"]
# 名将之目（骁果大捷者）
NICKNAME_HERO = ["铁面都督", "大刀将军", "赛尉迟", "活张飞"]
# 败军之讥（丧师失律者）
NICKNAME_LOSER = ["长腿将军", "常败将军", "弃师都督"]


def roll_nickname(ability, integrity=5, merit=0, quanchen=False, is_shoufu=False):
    """据材具/名节/权柄掷一绰号（不堪称者返回空串）。

    权臣「愈劾愈固」故得棉花之号；庸相尸位素餐，三旨伴食之讥
    （首辅材具保底六，庸目落在六品以下之揆席）；才具绝伦而清望
    素著者，或负救时之目；模棱两端者以苏得名。
    """
    ab = ability if isinstance(ability, (int, float)) else 5
    ig = integrity if isinstance(integrity, (int, float)) else 5
    if quanchen:
        return random.choice(NICKNAME_QUANCHEN)
    if is_shoufu and ab <= 6 and ig <= 5:
        return random.choice(NICKNAME_DULL_SHOUFU)
    if ab >= 8 and ig >= 7 and merit >= 5:
        return random.choice(NICKNAME_JIUSHI)
    if ab <= 6 and ig <= 4:
        return random.choice(NICKNAME_MODEN)
    return ""


def roll_nickname_eunuch(quanhuan=False):
    """内臣绰号：权宦得「九千岁」之目，余不堪称（贤珰自有清议，不假绰号）。"""
    if quanhuan:
        return random.choice(NICKNAME_QUANHUAN)
    return ""


def roll_nickname_military_hero(ability=0, merit=0):
    """名将之目：武略出众而军功茂者，大捷之后或得军中之号。"""
    if ability >= 8 and merit >= 6:
        return random.choice(NICKNAME_HERO)
    return ""


def roll_nickname_military_loser():
    """败军之讥：丧师失律者，军中自有公论。"""
    return random.choice(NICKNAME_LOSER)


def qingguan_nickname(surname):
    """清官之目：「况青天」「海铁面」式，以姓冠之。"""
    return random.choice([f"{surname}青天", f"{surname}铁面", f"{surname}独清"])


def tanguan_nickname(surname):
    """贪吏之讥：「钱痨」「某剥皮」式，以姓冠之。"""
    return random.choice(["钱痨", f"{surname}剥皮", f"{surname}破门"])


# —— 表字与别号（入仕授字，致仕自号；详情弹窗与列传取用） ——

ZI_FIRST = [
    "子", "伯", "仲", "叔", "季", "元", "彦", "廷", "公", "汝",
    "世", "应", "德", "文", "宗", "克", "用", "时", "希", "嘉",
]
ZI_SECOND = [
    "文", "武", "忠", "信", "敬", "卿", "贞", "远", "达", "谦",
    "恒", "裕", "泰", "让", "廉", "正", "直", "方", "雅", "博",
    "和", "中", "明", "允", "温", "良", "恭", "俭", "英", "杰",
]
HAO_PREFIX = [
    "石", "竹", "雪", "松", "云", "溪", "梅", "月", "愚", "拙",
    "钝", "默", "澹", "闲", "逸", "菊", "樗", "顽", "聋", "聩",
]
HAO_SUFFIX = [
    "居士", "山人", "翁", "叟", "子", "道人", "主人", "渔者", "樵者", "散人",
]


def roll_zi():
    """掷表字（二字）：伯仲元彦之序 + 美德之字。"""
    return random.choice(ZI_FIRST) + random.choice(ZI_SECOND)


def roll_hao():
    """掷自号：林泉之趣（某居士/某山人/某翁）。"""
    return random.choice(HAO_PREFIX) + random.choice(HAO_SUFFIX)


# —— 三表形势行（朝堂/地方/武备 tab 顶部一句总述） ——

def court_summary_text(shoufu_name, shoufu_tenure, n_gechen, n_vacant, n_parties):
    """朝堂形势：首辅秉政几年、阁臣几员、部院虚实与党势。"""
    if shoufu_name:
        if shoufu_tenure >= 2:
            head = _display_pick(
                f"首辅{shoufu_name}秉政{cn_num(shoufu_tenure)}年",
                f"揆席以{shoufu_name}为长，已{cn_num(shoufu_tenure)}年",
            )
        else:
            head = _display_pick(
                f"首辅{shoufu_name}新秉国政",
                f"{shoufu_name}初为首辅，朝野属望",
            )
    else:
        head = "内阁虚悬，机务旷职"
    body = f"，阁臣{cn_num(n_gechen)}员"
    if n_vacant:
        body += f"，部院虚位{cn_num(n_vacant)}处"
    else:
        body += "，部院堂上官悉在任"
    if n_parties:
        body += f"；朝士分属{cn_num(n_parties)}党，门户之见渐深"
    return head + body + "。"


def local_summary_text(lizhi_value):
    """地方形势：封疆守令之设与吏治评语。"""
    head = _display_pick(
        f"两京一十三省，督抚郡守咸有其人",
        f"封疆守令列郡皆置，章奏以时上",
        f"疆圉晏然，郡县奉法如故",
        f"巡抚总理一省，藩臬分司钱谷刑名，府县承流宣化",
        f"布政使司掌钱谷，按察使司理刑名，府州县各有攸司",
        f"省中章奏由督抚综核，府县词讼与赋役各循成规",
        f"封疆诸司以巡抚为统摄，布按二司分治民政与刑名",
        f"知府总理一府，同知通判佐之，州县文移各循旧章",
    )
    return f"{head}；{dim_comment('吏治', lizhi_value)}。"


def military_summary_text(n_jue, n_vacant_zongbing, junbei_value):
    """武备形势：勋臣世爵、九边虚实与军备评语。"""
    parts = []
    if n_jue:
        parts.append(f"勋臣世爵{cn_num(n_jue)}家")
    if n_vacant_zongbing:
        parts.append(f"九边总兵虚位{cn_num(n_vacant_zongbing)}处，烽燧不警")
    else:
        parts.append(_display_pick("九边总兵悉在镇", "边镇帅臣各守其地"))
    return "；".join(parts) + f"。{dim_comment('军备', junbei_value)}。"


# —— 度支史笔（国祚 tab 国库一行） ——

# 国库档位：阈值（万两）→（品目，评语池）
TREASURY_GRADES = [
    (800, "帑藏充羡", ["太仓之蓄可支数岁", "内府外库，储积殷盈"]),
    (500, "度支饶裕", ["岁入之外，尚有赢余", "仓庾充实，度支从容"]),
    (200, "出入相抵", ["量入为出，仅足经费", "帑藏平平，可支目前"]),
    (60, "度支支绌", ["所入不偿所出，挪借日繁", "帑藏日削，度支仰屋"]),
    (0, "太仓告匮", ["库藏如洗，请饷之疏日数十上", "国用大匮，边饷屡停"]),
]


def fiscal_summary_text(income, expense, treasury, mine_tax=False, extra_tax=False):
    """国库一行史笔：岁入岁出帑藏并举，缀太仓虚实之评。"""
    grade_word, comments = TREASURY_GRADES[0][1], TREASURY_GRADES[0][2]
    for threshold, word, pool in TREASURY_GRADES:
        if treasury >= threshold:
            grade_word, comments = word, pool
            break
    text = (
        f"岁入 {income:.0f} 万两　·　岁出 {expense:.0f} 万两　·　"
        f"帑藏 {treasury:.0f} 万两，{grade_word}——{_display_random.choice(comments)}"
    )
    if mine_tax:
        text += "　·　矿监税使在征"
    if extra_tax:
        text += "　·　加派方殷"
    return text


# —— 丹书铁券（功臣爵之券注；nobility 授爵取用） ——

def roll_tiequan(hereditary):
    """铁券免死之数：世券二至三死（开国元从从厚），流券一死止其身。"""
    return random.choice((2, 2, 3)) if hereditary else 1


def tiequan_note(count, hereditary):
    """券注：「赐铁券，免二死，子孙世承其券」；无券则空串。"""
    if not count:
        return ""
    body = f"免{cn_num(count)}死" if count > 1 else "免一死"
    body += "，子孙世承其券" if hereditary else "，券止其身"
    return "赐铁券，" + body


def jue_strip_note():
    """削爵之笔：券虽在而法不可赦。"""
    return pick("虽赐铁券，国法不可贷。", "铁券在而国法在，爵禄削夺如律。")


# —— 椒房（今上 tab 小面板取用） ——

# 妃嫔位号池（明制诸妃之号；位号在先者为尊，同一帝嫔妃不得重号）
CONSORT_TITLE_POOL = [
    "贵妃", "淑妃", "贤妃", "德妃", "宸妃", "庄妃", "惠妃",
    "丽妃", "安妃", "僖妃", "顺妃", "充妃",
]


def consort_title_display(c):
    """妃嫔称谓：「贵妃王氏」（位号+姓）；无据者退回姓名。"""
    if not c:
        return ""
    title = c.get("title") or ""
    surname = c.get("surname") or ""
    if title and surname:
        return f"{title}{surname}氏"
    return c.get("name") or ""


def consorts_panel_text(consorts):
    """椒房「妃嫔」格：以宠为序举其前二，缀总人数；无则「—」。"""
    consorts = [c for c in (consorts or []) if c]
    if not consorts:
        return "—"
    ordered = sorted(consorts, key=lambda c: -c.get("favor", 0))
    shown = "、".join(consort_title_display(c) for c in ordered[:2])
    if len(ordered) > 2:
        shown += f" 等{cn_num(len(ordered))}人"
    return shown


def dowager_status_text(regency):
    """太后境况：垂帘听政 / 宫中受尊养。"""
    return "垂帘听政" if regency else "宫中受尊养"


def waiqi_power_grade(power):
    """外戚之势三档：谨厚 / 渐盛 / 骄横。"""
    return "谨厚" if power < 30 else ("渐盛" if power < 60 else "骄横")


# —— 宫闱（宠衰 · 晋位 · 妒争；harem.py 年度结算取用） ——

def consort_promote_text(name, old_title, new_title):
    """晋位纪事：「以淑妃某氏勤谨，进位贵妃」。"""
    return pick(
        f"进{name}为{new_title}，宠遇日隆，六宫侧目。",
        f"{old_title}{name}以慎敏称旨，晋位{new_title}，赏赉有加。",
    )


def consort_birth_promote_text(name, new_title, child_gender="M"):
    """出生晋位之笔：按本次皇嗣性别称皇子或皇女。"""
    child_title = "皇女" if child_gender == "F" else "皇子"
    return f"以{child_title}之贵，进{name}为{new_title}，母以子贵，宠冠六宫。"


def consort_cool_text(name, title):
    """失宠纪事：「某氏宠衰，屏居别宫」。"""
    return pick(
        f"{title}{name}宠衰，屏居别宫，宫闱之事秘不可闻。",
        f"{title}{name}以事失旨，恩遇顿疏，宫人皆为之惧。",
    )


def consort_rivalry_text(a_title, a_name, b_title, b_name):
    """妒争纪事：两妃相倾，掖庭不宁。"""
    return pick(
        f"{a_title}{a_name}与{b_title}{b_name}交相倾轧，各树党援于内廷，掖庭不宁。",
        f"宫闱妒争：{a_title}{a_name}谮{b_title}{b_name}于帝，事颇逮治，六宫惴惴。",
    )


# —— 诏敕（引文体：罪己 / 求言；大事方下，不轻出） ——

ZUIJI_EDICTS = [
    "奉天承运皇帝，诏曰：朕以眇躬，嗣守鸿业，而灾眚荐臻，民多困穷。"
    "此皆朕之不德，不能上答天心、下安黎庶也。自今洗心修省，与天下更始。",
    "诏曰：比者天象示儆，水旱频仍，朕夙夜祗惧，若涉渊冰。"
    "推原其咎，实在于朕。其减膳撤乐，修省阙失，布告天下，咸使闻知。",
]

QIUYAN_EDICTS = [
    "诏曰：朕承祖宗之绪，抚驭万方，恐德薄不能及远。"
    "自今中外臣工，其各举所知、极言时政阙失，直言者赏，毋有所讳。",
    "诏曰：国步方艰，图治惟殷。凡朝政阙失、闾阎疾苦，"
    "许诸人直言无隐，言而当者，朕自览焉。",
]


def zuiji_edict_text():
    """罪己诏：大凶灾异之岁，帝下诏自责（引其一语入纪事）。"""
    return "帝下诏罪己：" + "「" + random.choice(ZUIJI_EDICTS) + "」"


def qiuyan_edict_text():
    """求言诏：国势危殆，诏求直言。"""
    return "帝下诏求直言：" + "「" + random.choice(QIUYAN_EDICTS) + "」"


# —— 民生（国祚 tab 度支史笔旁一行：米价 + 民谚） ——

def rice_price_text(minli):
    """京师米价四档：随民力丰歉而腾贱。"""
    if minli >= 75:
        return _display_pick("米价平减，仓廪有备", "斗米三十钱，民间殷足")
    if minli >= 50:
        return "米价中平，市肆如常"
    if minli >= 30:
        return _display_pick("米价渐腾，贫民艰食", "斗米百钱，闾阎多叹")
    return _display_pick("米价腾贵，斗米千钱", "粮道梗塞，米珠薪桂")


MINYAO_BY_BAND = {
    "丰": [
        "（丰年谚）「儿郎懒，大丰年；谷满仓，酒满船。」",
        "（里谚）「官仓满，民仓盈，卖丝买牛好过春。」",
    ],
    "平": [
        "（里谚）「守本分，完钱粮，便是太平良百姓。」",
        "（市井谚）「买卖不好做，勉强过得活。」",
    ],
    "苦": [
        "（苦歌）「三月吃柳絮，四月吃榆皮，官粮哪得完？」",
        "（民谣）「种田人，没饭吃；养蚕人，没衣穿。」",
    ],
    "乱": [
        "（亡音）「宁为太平犬，莫作乱离人。」",
        "（流民歌）「朝保命，夕保命，不知明日谁人问。」",
    ],
}


def minyao_text(minli):
    """民谚：采一时之谣以观民瘼（民力四档各备数语）。"""
    band = "丰" if minli >= 75 else "平" if minli >= 50 else "苦" if minli >= 30 else "乱"
    return _display_random.choice(MINYAO_BY_BAND[band])


def livelihood_summary_text(minli, caifu):
    """民生一行：京师米价 + 民谚并举（米价以民力为主、财赋参酌）。"""
    blended = minli * 0.75 + caifu * 0.25
    return f"京师{rice_price_text(blended)}　·　民谚曰：{minyao_text(minli)}"


# —— 列传按语（终局名臣列传一句史评） ——

def liezhuan_comment(merit=0, shihao="", disgraced=False, military=False):
    """人物列传收束一句：勋劳/饰终/罪废分途。"""
    merit = merit if isinstance(merit, (int, float)) else 0
    if disgraced:
        return _display_pick(
            "晚节不终，士林惜之。",
            "虽有才具，卒以罪去，君子病之。",
        )
    if merit >= 8:
        return _display_pick(
            "勋勤懋著，为一代之冠。",
            "匡济之功，简在帝心。",
        )
    if merit >= 4:
        return _display_pick(
            "仕宦有声，克举其职。",
            "练达政务，朝野倚重。",
        )
    if shihao:
        return _display_pick(
            "身没而名不泯，饰终之典甚备。",
            "生荣死哀，谥以华衮。",
        )
    verb = "行阵" if military else "仕途"
    return _display_pick(
        f"{verb}碌碌，无所表见。",
        "循资而进，以序迁至大官而已。",
    )


# —— 朋党词库（party.py 取用，词池归一） ——

# 党风（立党时随机一定，供界面与史笔取用）
PARTY_STYLES = [
    "清议激切，以直声自任",
    "老成谋国，因循持重",
    "以经义相高，门户森严",
    "务实干练，专言事功",
    "广通声气，座主门生相援",
    "依附权要，趋炎承风",
]


def party_founded_text(founder, others_txt, name, style):
    """立党纪事：声气相求而门户成（「遂成」为党争图立党短签之据）。"""
    with_txt = f"，与{others_txt}等相结" if others_txt else ""
    return pick(
        f"{founder}以声气相求{with_txt}，遂成「{name}」，"
        f"其党{style}，朋党之渐自此始。",
        f"{founder}好引同类{with_txt}，声气既广，遂成「{name}」，其党{style}。",
        f"科第声气辗转援引，推{founder}为魁{with_txt}，遂成「{name}」，{style}。",
    )


def party_join_text(post_name, member, party_name, leader_name=None):
    """士人入党纪事：有魁攀魁，无魁附门。"""
    if leader_name:
        return pick(
            f"{post_name}{member}自附于{party_name}{leader_name}门下，士论以为趋附。",
            f"{post_name}{member}执贽于{party_name}，倚{leader_name}为奥援，清议薄之。",
        )
    return pick(
        f"{post_name}{member}自附于{party_name}，士论以为趋附。",
        f"{post_name}{member}入{party_name}之门，声气遂通。",
    )


def party_attack_win_text(party_name, title, target, rival_name):
    return pick(
        f"{party_name}交章弹劾{title}{target}，诏罢其职，{rival_name}之势稍沮。",
        f"{party_name}交章弹劾{title}{target}，章疏日上，帝为罢之，{rival_name}夺气。",
        f"{party_name}连疏论{title}{target}，诏令解职，{rival_name}一时失其声援。",
        f"{party_name}劾{title}{target}，廷议既定，罢其现职，{rival_name}势为之衰。",
        f"{party_name}以章疏攻{title}{target}得直，奉旨罢任，{rival_name}无以自解。",
    )


def party_attack_fail_text(party_name, title, target):
    return pick(
        f"{party_name}攻{title}{target}不克，反遭切责，其党稍沮。",
        f"{party_name}疏劾{title}{target}不中，反坐诬罔，士气为沮。",
        f"{party_name}交章攻{title}{target}，帝不纳其言，反加诘责。",
        f"{party_name}论劾{title}{target}未见施行，言者因而受切责。",
        f"{party_name}以章疏劾{title}{target}，廷议不从，其党声势稍挫。",
    )


def party_curb_text(party_name, title, leader):
    return pick(
        f"帝察{party_name}势倾朝野，虑尾大不掉，罢其党魁{title}{leader}以裁抑之。",
        f"{party_name}之势太盛，帝阴戒之，出其魁{title}{leader}于外以裁抑之，党焰稍戢。",
    )


def party_purge_text(party_name, victims_txt, rival_name):
    return pick(
        f"{party_name}势倾朝野，兴大狱，{victims_txt}先后削籍去位，"
        f"{rival_name}为之夺气，海内侧目。",
        f"{party_name}兴大狱以陷异己，{victims_txt}拷掠备至，皆削籍，"
        f"{rival_name}噤不敢言。",
    )


def party_jingcha_clear_text(names):
    return pick(
        f"京察之典奉行，计典澄明，{names}以「疲软不任事」坐黜，吏治为之一肃。",
        f"计典当途，不问党籍，{names}皆自陈去，都人谓之澄汰。",
        f"京察按例核诸曹勤惰，{names}以不称职黜退，朝议谓去留得当。",
        f"察典既行，百官考语具上，{names}以任事无状罢归，未涉党争。",
        f"吏部会同都察院察核京官，{names}考语居下，奉旨黜退。",
    )


def party_jingcha_strife_text(party_name, names):
    return pick(
        f"京察之典，{party_name}把持之，{names}坐以「不谨」论黜，"
        f"察典为党争之具，清议哗然。",
        f"{party_name}把持察典以逐异己，{names}坐「浮躁」黜，物论冤之。",
        f"京察方举，{party_name}挟私定考，{names}以微过坐黜，士论不平。",
        f"{party_name}借察典排斥异己，{names}列在黜退之中，朝议多有异词。",
        f"计典未能持平，{party_name}主其议，{names}被坐以考语不谨而罢。",
    )


def party_eunuch_ally_text(party_name, zhangyin_name):
    return pick(
        f"{party_name}附司礼监{zhangyin_name}为奥援，内外相结，"
        f"士论目为阉党，正人侧目。",
        f"{party_name}附司礼监{zhangyin_name}为外应，缇骑为之用，"
        f"士大夫耻与同列。",
    )


def party_eunuch_ruin_text(party_name):
    return pick(
        f"司礼监失势，{party_name}顿失内廷奥援，朝旨穷治阉党，其党尽逐。",
        f"内廷既败，{party_name}无所倚，诏穷其党，党人尽逐。",
    )


def party_new_emperor_eunuch_purge_text(party_name):
    return pick(
        f"新君临朝，痛治阉党，「{party_name}」首尾者尽逐，朝野称快。",
        f"新君以{party_name}附阉之罪，穷治其党，尽逐无遗，海内称快。",
    )


def party_new_emperor_quan_purge_text(party_name, leader_alive=True):
    if leader_alive:
        return pick(
            f"新君临朝，忌{party_name}权重，尽逐其党，朝纲为之一振。",
            f"新君恶{party_name}之比周，罢逐其党人，中外肃然。",
        )
    return pick(
        f"新君临朝，痛惩朋比，尽逐「{party_name}」，朝纲为之一振。",
        f"新君既立，穷治{party_name}余党，窜逐略尽，物论称快。",
    )


def party_new_emperor_warn_text():
    return pick(
        "新君察朋党交攻之弊，申诫百官各修职守，党势稍戢。",
        "新君御极，谕廷臣毋植党相攻，各党敛迹者数年。",
    )


def party_natural_disband_text(party_name):
    return pick(
        f"「{party_name}」凋零殆尽，渐不复振，党人星散。",
        f"{party_name}后继无人，声势日微，党人星散而不复成党。",
    )


# —— 四维大势补注（dimensions.py 取用，词随维走） ——

DIM_HINT_TEXT = {
    "民力": "民力凋敝",
    "吏治": "吏治败坏",
    "军备": "武备废弛",
    "财赋": "国用匮乏",
}


# —— 五期增补（年记之外的风味三期：界面与仪式） ——

# 国号取义（开始页取义行与定鼎序幕取用）
GUOHAO_GLOSS = {
    "夏": "大也，有文章光华之美",
    "商": "章也，文明昭著之谓",
    "周": "周备忠信，泽被四方",
    "秦": "得诸关中谷名，有虎踞之势",
    "汉": "取「天汉」（银河）之义，大水之祥",
    "晋": "进也，日之光进于邑",
    "隋": "承周之随，去辵为隋",
    "唐": "荡荡也，大而有德",
    "宋": "居也，火德所绍",
    "元": "大哉乾元，万物资始",
    "明": "重明照世，日月丽天",
    "清": "澄澈清晏，海内归心",
}


def guohao_meaning(name):
    """国号释义：「取『汉』天汉（银河）之义」；无释可取则空串。"""
    body = str(name or "").replace("大", "").replace("皇", "")
    g = GUOHAO_GLOSS.get(body[:1]) if body else None
    if not g:
        return ""
    return f"取「{body[:1]}」{g}之义"


# 考绩四等（政绩/军功/贤否裸数值之雅化）：卓异 / 称职 / 平常 / 下考
KAOJI_LABELS = ("卓异", "称职", "平常", "下考")


def kaoji_band(merit):
    """政绩四等：卓异（≥12）/ 称职（≥4）/ 平常（≥−2）/ 下考（余）。"""
    try:
        m = int(merit)
    except (TypeError, ValueError):
        m = 0
    if m >= 12:
        return "卓异"
    if m >= 4:
        return "称职"
    if m >= -2:
        return "平常"
    return "下考"


def kaoji_detail_text(merit, label="政绩"):
    """考绩成句（表格悬浮与详情弹窗取用）：「称职（政绩 +7）」。"""
    try:
        m = int(merit)
    except (TypeError, ValueError):
        m = 0
    sign = "+" if m > 0 else ""
    return f"{kaoji_band(m)}（{label} {sign}{m}）"


# —— 开国故事（定鼎序幕：出身掷定，一局一定） ——

FOUNDING_ORIGINS = ["布衣", "将门", "世吏", "豪强"]

FOUNDING_ORIGIN_TEXT = {
    "布衣": [
        "帝起于陇亩之间，尝为佣耕，遭时丧乱，提三尺剑而众推为主。",
        "帝起自布衣，仗剑行里中，所至豪杰景从，遂为倡首。",
    ],
    "将门": [
        "帝世为将家，娴于韬钤，累叶拥旄，众以兵柄归之。",
        "帝起于将门，少长军中，以威略服众，遂总六师。",
    ],
    "世吏": [
        "帝起于刀笔文法之吏，明习国家故事，群吏推戴而立。",
        "帝世仕州郡，以文法致位通显，因人心所附而举大事。",
    ],
    "豪强": [
        "帝家累千金，散财养士，乘时起事，乡党响应。",
        "帝以豪侠闻于乡曲，倾赀结客，举义兵而州郡望风景附。",
    ],
}


def roll_founding_origin():
    """掷开国故事：返回 (出身目, 出身叙事一句)。"""
    origin = random.choice(FOUNDING_ORIGINS)
    return origin, random.choice(FOUNDING_ORIGIN_TEXT[origin])


def founding_prologue_paragraphs(dynasty, nianhao, zunhao,
                                 origin_text, region, has_jue=True):
    """定鼎序幕四段：出身起兵 → 定鼎建元 → 宗庙纲纪 → 尊号大封。

    国号/年号各缀取义（与改元纪事同源）；has_jue 视当局有无功臣
    封爵之制（nobility 开国大封）而定末笔。
    """
    paras = []
    first = f"{origin_text}"
    if region:
        first += f"后举义于{region}，四方响应。"
    paras.append(first)
    meaning_bits = []
    gm = guohao_meaning(dynasty)
    nm = nianhao_meaning(nianhao)
    if gm:
        meaning_bits.append(gm)
    if nm:
        meaning_bits.append(nm)
    tail = f"（{'；'.join(meaning_bits)}）" if meaning_bits else ""
    paras.append(
        pick(
            f"群臣劝进，帝即皇帝位，定鼎京师，国号曰「{dynasty}」，"
            f"建元「{nianhao}」{tail}，大赦天下，改律令，正朝仪。",
            f"乃即皇帝位，定鼎京师，建号曰「{dynasty}」，改元「{nianhao}」{tail}，"
            f"颁正朔于天下，大赦殊死以下。",
        )
    )
    paras.append(
        pick(
            "追尊皇考，立宗庙社稷于京师，车服宫室皆有等威，天下始有纲纪。",
            "追尊先世，设官分职，立宗庙、建社稷，礼乐征伐自天子出。",
        )
    )
    last = pick(
        f"群臣上尊号曰{zunhao}。",
        f"百官三上尊号，曰{zunhao}，帝受之而减仪卫之半。",
    )
    if has_jue:
        last += pick(
            "大封功臣，公侯伯各有差，赐丹书铁券，世袭罔替。",
            "论定策元从之功，封公侯伯，铁券世券，与国同休。",
        )
    paras.append(last)
    return paras


# —— 国史凡例（终局第四签：一朝既亡，新朝修史） ——

SHIFAN_ZHI_NOTES = {
    "食货志": "量岁入岁出，记帑藏之盈缩",
    "河渠志": "书河患漕政与治水之绩",
    "五行志": "灾异祥瑞，天人之应",
    "选举志": "科第人物，一榜一录",
    "兵志": "九边攻防，将帅战守",
    "宗藩志": "分封建替，世系之谱",
}

SHIFAN_BIAO_NOTES = {
    "宰辅年表": "历相年月，秉政之久近",
    "宗室世表": "王封世系，枝庶之繁衍",
    "功臣世表": "公侯伯封，承袭之始终",
}


def guoshi_fanli_text(dynasty, benji, zhi, biao, liezhuan, total):
    """修史凡例主段：本纪/志/表/列传卷数并举，凡若干卷收束。"""
    zhi_txt = "、".join(f"《{z}》" for z in zhi) or "无"
    biao_txt = "、".join(f"《{b}》" for b in biao) or "无"
    n_total = total if isinstance(total, int) and total > 0 else (
        benji + len(zhi) + len(biao) + liezhuan
    )
    juan = cn_num(n_total) if 0 < n_total < 100 else str(n_total)
    return (
        f"史臣曰：{dynasty}氏既亡，新朝诏史馆修《{dynasty}书》。"
        f"为《本纪》{cn_num(benji) if 0 < benji < 100 else benji}卷，帝系终始在焉；"
        f"为《志》——{zhi_txt}——一代典制在焉；"
        f"为《表》——{biao_txt}——世系官阀在焉；"
        f"为《列传》{cn_num(liezhuan) if 0 < liezhuan < 100 else liezhuan}卷，"
        f"名臣、循吏、党锢、外戚、宦者、流贼，因事命篇，不以类拘。"
        f"凡{juan}卷，藏之名山，垂示后昆。"
    )


# —— 交游（详情弹窗一行：同年/座主/党籍/姻亲之外，附政敌之讥） ——

JIAOYOU_JIBES = [
    "与{rival}素不相能，朝士各有所附。",
    "尝为{rival}所劾，形迹遂疏。",
    "与{rival}论事数相左，清议为之两分。",
    "{rival}深疾之，每于御前相攻。",
]


def jiaoyou_jibe(rival):
    """政敌一句（交游行末笔）；rival 为对方姓名。"""
    if not rival:
        return ""
    return _display_random.choice(JIAOYOU_JIBES).format(rival=rival)
