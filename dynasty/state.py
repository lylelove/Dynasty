# -*- coding: utf-8 -*-
"""一局游戏的运行时状态初始化（人物列表、国祚、事件、已用名号等）。

可变状态的唯一权威表为 STATE_FIELD_DEFAULTS（本文件底部）：
开局（init_game_state）、亡国重开（gamemin_dynasty_new）与存档缺省迁移
（persistence.apply_save_payload）三处共用同一张表，不再各自手工维护
字段清单——历史上「三处同步」漏一字即生僵尸王朝之 bug。
"""


class GameStateMixin:
    """一局游戏的运行时状态初始化（人物列表、国祚、事件、已用名号等）。"""

    def init_game_state(self):
        # —— 静态资源与词库（不随亡国重开变化）——
        self.dynasty_name = ["夏","商","周","秦","汉","晋","隋","唐","宋","元","明","清"]
        self.init_tang_resources()
        self.emperor_firstname = ""
        self.emperor_lastname = ""
        self.zibei_poem = ""
        from dynasty.nianhao_data import NIANHAO_NAMES
        self.yearNumber_list = list(NIANHAO_NAMES)

        # —— 玩家输入（滑块跨局保留，不入重置表）——
        self.amuse = 50
        self.hardworking = 50

        # —— 界面显示用当朝名号（重开不在此复位，由 gamestart 覆写）——
        self.dynasty = ""
        self.emperor = ""
        self.yearNumber = ""

        # —— 本局可变状态：全部来自权威表 ——
        self.apply_state_defaults()

        # —— 年度事件模板（静态内容 + 四维联动叠加，属规则而非状态）——
        self.event_list = [
            {"time": "", "event": "今年无事发生。", "emperor_hp_change": 0, "dynasty_hp_change": 0},
            {"time": "", "event": "今年无事发生。", "emperor_hp_change": 0, "dynasty_hp_change": 0},
            {"time": "", "event": "今年无事发生。", "emperor_hp_change": 0, "dynasty_hp_change": 0},
            {"time": "", "event": "今年无事发生。", "emperor_hp_change": 0, "dynasty_hp_change": 0},
            {"time": "", "event": "今年无事发生。", "emperor_hp_change": 0, "dynasty_hp_change": 0},
            {"time": "", "event": "风调雨顺，五谷丰登。", "emperor_hp_change": 1, "dynasty_hp_change": 3},
            {"time": "", "event": "天降祥瑞，国泰民安。", "emperor_hp_change": 1, "dynasty_hp_change": 4},
            {"time": "", "event": "边关大捷，扬威海外。", "emperor_hp_change": 1, "dynasty_hp_change": 5},
            {"time": "", "event": "大兴土木，营建{宫}，采木于{省}，劳民伤财。", "emperor_hp_change": -1, "dynasty_hp_change": -4},
            {"time": "", "event": "黄河决堤，{府}漂没田庐无算，流民遍野，民不聊生。", "emperor_hp_change": -1, "dynasty_hp_change": -6},
            {"time": "", "event": "地方叛乱起于{省}，戕官围城，朝野震动。", "emperor_hp_change": -1, "dynasty_hp_change": -5},
            {"time": "", "event": "后宫干政，朝政混乱。", "emperor_hp_change": -2, "dynasty_hp_change": -3},
            {"time": "", "event": "宦官专权，构陷{名臣}下狱，忠良切齿。", "emperor_hp_change": -1, "dynasty_hp_change": -4},
            {"time": "", "event": "外敌入侵，虏骑连犯{省}边堡，边患日棘。", "emperor_hp_change": -1, "dynasty_hp_change": -7},
            {"time": "", "event": "减免赋税，与民休息。", "emperor_hp_change": 0, "dynasty_hp_change": 4},
            {"time": "", "event": "瘟疫横行，{府}十室九空，道殣相望。", "emperor_hp_change": -2, "dynasty_hp_change": -6},
            {"time": "", "event": "藩镇割据，听调不听宣。", "emperor_hp_change": -1, "dynasty_hp_change": -5},
            {"time": "", "event": "皇帝沉迷声色，不理朝政。", "emperor_hp_change": -2, "dynasty_hp_change": -4},
            {"time": "", "event": "修建水利，造福百姓。", "emperor_hp_change": 0, "dynasty_hp_change": 3},
            {"time": "", "event": "开通商路，国库充盈。", "emperor_hp_change": 0, "dynasty_hp_change": 4},
            {"time": "", "event": "发现金矿，国库大增。", "emperor_hp_change": 0, "dynasty_hp_change": 3},
            {"time": "", "event": "编纂大典，文化繁荣。", "emperor_hp_change": 0, "dynasty_hp_change": 4},
            {"time": "", "event": "诸王争储，朝堂党争不断。", "emperor_hp_change": -2, "dynasty_hp_change": -4},
            {"time": "", "event": "连年干旱，颗粒无收。", "emperor_hp_change": -1, "dynasty_hp_change": -5},
            # 朝政与制度：以具体政务体现治国取舍
            {"time": "", "event": "宰相裁并冗员，三省奏议渐趋精简。", "emperor_hp_change": 0, "dynasty_hp_change": 3},
            {"time": "", "event": "御史台纠弹权贵，{名臣}严劾{尚书}，数名勋戚罢官归第。", "emperor_hp_change": -1, "dynasty_hp_change": 2},
            {"time": "", "event": "新法骤行，朝臣分为两党，诏令数度反复。", "emperor_hp_change": -2, "dynasty_hp_change": -4},
            {"time": "", "event": "内帑赈济京畿，百官称颂天子恤民。", "emperor_hp_change": 1, "dynasty_hp_change": 3},
            {"time": "", "event": "盐铁专卖弊案发于{省}，地方豪商与官吏相互遮掩。", "emperor_hp_change": -1, "dynasty_hp_change": -3},
            # 民生与经济：丰歉、漕运和市舶带来的连锁影响
            {"time": "", "event": "漕渠淤塞，粮船滞留{府}数月，京师米价腾贵。", "emperor_hp_change": -1, "dynasty_hp_change": -4},
            {"time": "", "event": "常平仓开仓平粜于{府}，灾区饥民得以度过春荒。", "emperor_hp_change": 0, "dynasty_hp_change": 4},
            {"time": "", "event": "市舶司迎来海舶，香药珠玉入市，关税大增。", "emperor_hp_change": 0, "dynasty_hp_change": 4},
            {"time": "", "event": "关中蝗灾蔽日，百姓驱蝗入河，仍损秋收。", "emperor_hp_change": -1, "dynasty_hp_change": -5},
            {"time": "", "event": "郡县丈量田亩，隐户隐田渐次登记入籍。", "emperor_hp_change": -1, "dynasty_hp_change": 3},
            {"time": "", "event": "京畿大雪压塌民舍，朝廷发粟并免除当年租调。", "emperor_hp_change": -1, "dynasty_hp_change": -3},
            # 边疆与外交：军镇、互市及使节往来
            {"time": "", "event": "朔方互市重开，边民以绢帛换取良马，烽烟稍息。", "emperor_hp_change": 1, "dynasty_hp_change": 3},
            {"time": "", "event": "节度使私募牙兵，拒绝交还兵符，朝廷遣使劝谕。", "emperor_hp_change": -1, "dynasty_hp_change": -5},
            {"time": "", "event": "西域诸国遣使入朝，献胡旋舞与汗血宝马。", "emperor_hp_change": 1, "dynasty_hp_change": 3},
            {"time": "", "event": "岭南瘴疠阻断驿路，征南军粮转运几近断绝。", "emperor_hp_change": -1, "dynasty_hp_change": -4},
            {"time": "", "event": "边将轻骑深入敌境，虽获首级甚众，亦折损精锐。", "emperor_hp_change": -1, "dynasty_hp_change": -2},
            # 宗室、礼制与文化：为纪事提供人物化钩子
            {"time": "", "event": "太子释奠国学，亲临讲席，士林以为储君知礼。", "emperor_hp_change": 1, "dynasty_hp_change": 3},
            {"time": "", "event": "宗室蕃衍，岁禄浩繁，有司请裁将军中尉禄米。", "emperor_hp_change": -1, "dynasty_hp_change": 2},
            {"time": "", "event": "礼官议定郊祀新仪，旧贵族与新进士人争论不休。", "emperor_hp_change": 0, "dynasty_hp_change": 1},
            {"time": "", "event": "翰林院编成实录，前朝旧闻与宫门秘档得以保存。", "emperor_hp_change": 0, "dynasty_hp_change": 3},
            {"time": "", "event": "佛寺广置庄田，御史上疏请核免税田亩，僧俗相持。", "emperor_hp_change": -1, "dynasty_hp_change": -2},
            {"time": "", "event": "宫中乐工新制霓裳曲，宴饮连旬，百官忧其奢靡。", "emperor_hp_change": -2, "dynasty_hp_change": -3},
            # 灾异与社会：保留可被改元机制捕捉的重大冲击
            {"time": "", "event": "京师地动，城垣多处倾圮，百姓夜宿空地。", "emperor_hp_change": -1, "dynasty_hp_change": -6},
            {"time": "", "event": "宫城失火，延烧左藏库，典籍与帑银俱有损失。", "emperor_hp_change": -2, "dynasty_hp_change": -5},
            {"time": "", "event": "民间结社聚众抗税于{省}，郡守开仓安抚，事态稍平。", "emperor_hp_change": -1, "dynasty_hp_change": -4},
            {"time": "", "event": "名医献治疫方，太医院编成《时气要略》颁行诸道。", "emperor_hp_change": 1, "dynasty_hp_change": 4},
            {"time": "", "event": "流寇余部转掠江淮，州县闭城自守，商旅断绝。", "emperor_hp_change": -1, "dynasty_hp_change": -6},
            # 风味化：钩真实人物/政区/朋党（槽位逐年解析，见 flavor.resolve_slots）
            {"time": "", "event": "御史{名臣}上疏直谏，忤旨，下诏狱，士林讼其冤。", "emperor_hp_change": -1, "dynasty_hp_change": -1,
             "dim_change": {"吏治": -1}},
            {"time": "", "event": "{知府}治河筑堤有成，诏嘉奖，进秩一等。", "emperor_hp_change": 0, "dynasty_hp_change": 2,
             "dim_change": {"吏治": 2}},
            {"time": "", "event": "{巡抚}开中盐法，商贾辐辏，边储稍充。", "emperor_hp_change": 0, "dynasty_hp_change": 2,
             "dim_change": {"财赋": 2}},
            {"time": "", "event": "{亲王}来朝，赐宴便殿，宠赉甚厚而还。", "emperor_hp_change": 0, "dynasty_hp_change": 1},
            {"time": "", "event": "{尚书}考满，诏加太子少保，恩礼有加。", "emperor_hp_change": 0, "dynasty_hp_change": 1},
            {"time": "", "event": "{党}之讼又起，言路各为其主，是非蜂起。", "emperor_hp_change": -1, "dynasty_hp_change": -2,
             "dim_change": {"吏治": -2}},
            {"time": "", "event": "{将}献俘阙下，帝御楼受之，赏赉有差。", "emperor_hp_change": 1, "dynasty_hp_change": 2,
             "dim_change": {"军备": 2}},
            {"time": "", "event": "{府}进瑞麦，一茎双穗，诏付史馆。", "emperor_hp_change": 0, "dynasty_hp_change": 1,
             "dim_change": {"民力": 1}},
            {"time": "", "event": "皇子出阁就学，儒臣进讲于文华殿，上临视焉。", "emperor_hp_change": 1, "dynasty_hp_change": 2},
            {"time": "", "event": "{尚书}知贡举，所得士一时称盛，朝野谓之得人。", "emperor_hp_change": 0, "dynasty_hp_change": 1,
             "dim_change": {"吏治": 1}},
            {"time": "", "event": "中宫{妃}亲蚕于北郊，命妇从祀，礼也。", "emperor_hp_change": 1, "dynasty_hp_change": 1},
            {"time": "", "event": "{将}大阅边兵于{省}，旌旗蔽野，虏不敢近塞。", "emperor_hp_change": 1, "dynasty_hp_change": 2,
             "dim_change": {"军备": 2}},
            {"time": "", "event": "{知府}建社学，延师儒以教民间子弟，风化渐兴。", "emperor_hp_change": 0, "dynasty_hp_change": 1,
             "dim_change": {"吏治": 1, "民力": 1}},
            {"time": "", "event": "{渠帅}伪降复叛，袭陷{府}，守臣死之，朝命发兵。", "emperor_hp_change": -1, "dynasty_hp_change": -3,
             "dim_change": {"民力": -2, "军备": -1}},
            {"time": "", "event": "{亲王}献所刻典籍于朝，帝嘉其好文之诚。", "emperor_hp_change": 0, "dynasty_hp_change": 1},
            # ===== 条件事件（国势四维门槛/连锁旗标，见 events.py 与 dimensions.py）=====
            # 键：weight 权重；hp_min/hp_max 国运门槛；dim_min/dim_max 四维门槛
            #（{维名: 阈值}，dim_min 须≥、dim_max 须≤）；set_flag/clear_flag/need_flag 连锁
            # 盛世之庆（四维皆高方见）
            {"time": "", "event": "府库充盈，太仓粟陈不可食，诏减天下租赋三之一。", "emperor_hp_change": 1, "dynasty_hp_change": 3,
             "dim_min": {"财赋": 75}, "dim_change": {"民力": 3}},
            {"time": "", "event": "四夷宾服，诸蕃请开互市，边尘不惊者数岁。", "emperor_hp_change": 1, "dynasty_hp_change": 3,
             "dim_min": {"军备": 65}},
            {"time": "", "event": "计典澄明，郡县晏然，吏治之肃为开国以来所未有。", "emperor_hp_change": 0, "dynasty_hp_change": 2,
             "dim_min": {"吏治": 70}, "dim_change": {"吏治": 2}},
            # 末世之象（民力凋敝方见，可引出流民连锁）
            {"time": "", "event": "关中大饥，人相食，监门者鬻男女于市。", "emperor_hp_change": -1, "dynasty_hp_change": -4,
             "dim_max": {"民力": 25}, "dim_change": {"民力": -5}, "set_flag": "流民"},
            {"time": "", "event": "流民聚啸山林，劫掠州县，官军不能制。", "emperor_hp_change": -1, "dynasty_hp_change": -4,
             "need_flag": "流民", "dim_change": {"民力": -3, "军备": -1}},
            {"time": "", "event": "赤地千里，井邑萧条，饥民相率去其乡。", "emperor_hp_change": -1, "dynasty_hp_change": -3,
             "dim_max": {"民力": 30}, "dim_change": {"民力": -4}},
            {"time": "", "event": "妖教惑众，夜聚晓散，愚民争附之，有司捕治不能绝。", "emperor_hp_change": -1, "dynasty_hp_change": -2,
             "dim_max": {"吏治": 35}, "set_flag": "邪教"},
            {"time": "", "event": "官军大举入山搜剿，妖巢一空，胁从尽散。", "emperor_hp_change": 0, "dynasty_hp_change": 2,
             "need_flag": "邪教", "clear_flag": "邪教", "dim_change": {"民力": 2}},
            # 军备弛坏（边备崩颓方见）
            {"time": "", "event": "九边缺饷经年，戍卒亡散过半，墩台虚无人守。", "emperor_hp_change": -1, "dynasty_hp_change": -3,
             "dim_max": {"军备": 30}, "dim_change": {"军备": -2, "财赋": -1}},
            # 财赋困竭与纾困
            {"time": "", "event": "国用匮乏，廷议加派，民间愁叹载道。", "emperor_hp_change": -1, "dynasty_hp_change": -2,
             "dim_max": {"财赋": 30}, "dim_change": {"民力": -3}},
            {"time": "", "event": "内帑发帑金赈济，全活甚众，远近感悦。", "emperor_hp_change": 1, "dynasty_hp_change": 2,
             "dim_min": {"财赋": 65}, "dim_change": {"民力": 3, "财赋": -2}},
        ]
        # 既有事件与国势四维联动：文案前缀 → 维度增减（事件条件化改造的一部分）。
        # 事件既照旧改国运，也按题材牵动对应维度，使四维有叙事来源。
        _event_dim_overlay = {
            "风调雨顺": {"民力": 4},
            "天降祥瑞": {"民力": 2},
            "黄河决堤": {"民力": -8, "财赋": -2},
            "瘟疫横行": {"民力": -7},
            "连年干旱": {"民力": -6, "财赋": -2},
            "关中蝗灾": {"民力": -6, "财赋": -2},
            "减免赋税": {"民力": 3, "财赋": -2},
            "修建水利": {"民力": 4},
            "常平仓开仓": {"民力": 4, "财赋": -2},
            "京畿大雪": {"民力": -3},
            "开通商路": {"财赋": 4},
            "市舶司迎来": {"财赋": 3},
            "发现金矿": {"财赋": 4},
            "边关大捷": {"军备": 5},
            "外敌入侵": {"军备": -6},
            "朔方互市": {"军备": 2},
            "边将轻骑": {"军备": 1},
            "节度使私募": {"军备": -3, "吏治": -2},
            "宦官专权": {"吏治": -4},
            "后宫干政": {"吏治": -3},
            "皇帝沉迷声色": {"吏治": -2},
            "藩镇割据": {"吏治": -4, "军备": -3},
            "盐铁专卖弊案": {"吏治": -3, "财赋": -2},
            "御史台纠弹": {"吏治": 3},
            "新法骤行": {"吏治": -3},
            "民间结社聚众抗税": {"民力": -3},
            "流寇余部转掠": {"民力": -5},
            "地方叛乱": {"民力": -4, "军备": -2},
            "名医献治疫方": {"民力": 3},
            "大兴土木": {"民力": -3, "财赋": -3},
            "宗室蕃衍": {"财赋": -3},
            "漕渠淤塞": {"民力": -2, "财赋": -3},
            "郡县丈量田亩": {"吏治": 2, "财赋": 2},
        }
        for _evt in self.event_list:
            for _prefix, _dims in _event_dim_overlay.items():
                if _evt["event"].startswith(_prefix):
                    _evt.setdefault("dim_change", {}).update(_dims)
                    break

    def apply_state_defaults(self):
        """按权威表复位全部本局可变状态（开局 / 亡国重开 / 读档缺省三处共用）。

        表内顺序沿用历史书写顺序（宗室 → 朝廷 → 地方 → 武备 → 内臣 →
        朋党 → 科举 → 四维财赋流寇外患后妃帝德），增删字段只改这一处。

        含四本历任账（post_history 等）与首辅别名的整体重建——
        shoufu_history 与 post_history["首辅"] 必须同批还原为同一列表。
        """
        for name, factory in STATE_FIELD_DEFAULTS:
            setattr(self, name, factory())
        (post_history, local_post_history, military_post_history,
         eunuch_post_history, POST_SHOUFU) = _default_post_histories()
        self.post_history = post_history
        self.local_post_history = local_post_history
        self.military_post_history = military_post_history
        self.eunuch_post_history = eunuch_post_history
        self.shoufu_history = self.post_history[POST_SHOUFU]


def _default_post_histories():
    """朝廷 / 地方 / 武官 / 内臣四本历任账及其别名（延迟导入避免循环依赖）。"""
    from dynasty.mixins.court import POST_SHOUFU, empty_post_history
    from dynasty.mixins.local_gov import empty_local_post_history
    from dynasty.mixins.military import empty_military_post_history
    from dynasty.mixins.eunuch import empty_eunuch_post_history
    return empty_post_history(), empty_local_post_history(), \
        empty_military_post_history(), empty_eunuch_post_history(), POST_SHOUFU


# 本局可变状态权威表：(字段名, 默认值工厂)。
# 开局、亡国重开、读档缺省迁移皆以此为唯一来源——新增状态字段只须在此登记。
STATE_FIELD_DEFAULTS = [
    # —— 宗室与皇位 ——
    ("people", list),
    ("people_by_id", dict),
    ("next_pid", lambda: 1),
    ("current_emperor_pid", lambda: None),
    ("next_emperor_pid", lambda: None),
    ("ongame", lambda: True),
    ("emperor_die", lambda: False),
    ("dynasty_die", lambda: False),
    # 现任储君（册立储君纪事的变更检测，见 succession.update_crown_prince）
    ("crown_prince_pid", lambda: None),
    ("emperor_id", lambda: 1),
    ("emperor_age", lambda: 0),
    ("emperor_hp", lambda: 0),
    ("emperor_ab", lambda: 0),
    ("dynasty_age", lambda: 0),
    ("dynasty_st", lambda: ""),
    ("dynasty_hp", lambda: 0),
    ("jinian", lambda: 1),
    ("emperor_zunhao", lambda: ""),
    # 尊号碎片（在位加号时累加）与上次上号之年（绝对纪年）
    ("emperor_zunhao_frags", list),
    ("zunhao_last_add_year", lambda: 0),
    ("year", lambda: 0),
    ("listjson", list),
    ("current_emperor_nianhao_history", list),
    # 逐年国运轨迹：[{year, hp, emperor, emperor_id, nianhao, jinian}]，供王朝国运图
    ("dynasty_hp_history", list),
    ("shihao", lambda: ""),
    ("miaohao", lambda: ""),
    ("verdict", lambda: ""),
    ("used_shihao", list),
    ("used_miaohao", list),
    ("used_emperor_names", list),
    ("used_person_names", set),
    ("used_nianhao", list),
    ("used_ballads", list),        # 已传之谶谣（一朝不重谣，见 mixins/omen.py）
    ("used_zunhao", list),
    ("used_prince_shihao", set),       # 已授宗室谥（一朝尽量不重谥）
    ("initial_dynasty_hp", lambda: 100),
    # 本帝在位国运轨迹（登基快照 + 峰值/谷值），供谥庙功绩评定
    ("reign_peak_dynasty_hp", lambda: 100),
    ("reign_trough_dynasty_hp", lambda: 100),
    ("_reign_mingjun_floor_used", lambda: False),
    # —— 宗室政治（贤王辅政 / 愚王生事，见 mixins/family.py）——
    ("fief_records", dict),
    ("clan_regent_pid", lambda: None),
    ("clan_regent_emperor_id", lambda: None),

    # —— 朝廷（内阁 + 六部）——
    ("ministers", list),               # 所有朝臣（含已故/致仕），Minister 对象
    # 朝臣与地方官共用同一 ID 计数：跨系统升迁/贬谪时引用唯一可查
    ("next_official_id", lambda: 1),
    ("court_posts", dict),             # 官职名 -> minister id（None=虚位）
    ("used_minister_shihao", set),     # 已授朝臣谥号（一朝不重谥）
    ("court_last_emperor_id", lambda: None),

    # —— 地方官（两京一十三省）——
    ("local_officials", list),
    ("local_posts", dict),
    ("used_local_shihao", set),

    # —— 武官（五军都督府/九边总兵/锦衣卫）——
    ("military_officials", list),
    ("military_posts", dict),
    ("used_military_shihao", set),
    # 功臣封爵（公侯伯，见 mixins/nobility.py）
    ("used_military_jue_hao", set),    # 已用功臣爵号（一朝不重号）
    ("military_jue_history", list),    # 封爵账（授晋/承袭/追封/削夺）

    # —— 内臣（司礼监/东厂）——
    ("eunuchs", list),
    ("eunuch_posts", dict),
    ("eunuch_last_emperor_id", lambda: None),

    # —— 朋党（党争）——
    ("parties", list),
    ("next_party_id", lambda: 1),
    ("party_events", list),
    ("used_party_names", set),
    ("party_last_found_year", lambda: 0),
    ("party_last_emperor_id", lambda: None),
    ("last_jingcha_year", lambda: -6),
    # 成员桶（年内两次单遍扫描的缓存，见 party.py）
    ("_party_buckets", dict),
    ("_party_unaffiliated", list),

    # —— 科举（三年一科）——
    ("exam_sessions", list),
    ("scholars", list),
    ("next_exam_year", lambda: 1),
    ("exam_last_emperor_id", lambda: None),
    # 恩科预定是局内状态；旧档缺字段必须独立按常科迁移，不能沿用载入前实例。
    ("_enke_pending", lambda: False),

    # —— 国势四维 / 财赋 / 流寇 / 外患 / 后妃外戚 / 帝德 ——
    ("dims", lambda: {"民力": 60.0, "吏治": 60.0, "军备": 60.0, "财赋": 60.0}),
    # 最近结算终值（兼容旧存档/调用方；本年趋势另用 dims_year_start）
    ("dims_prev", lambda: {"民力": 60.0, "吏治": 60.0, "军备": 60.0, "财赋": 60.0}),
    # 本年变化前的实际四维：开局/旧档无可靠基准时留空，UI 不猜测历史升降。
    ("dims_year_start", dict),
    ("event_chain_flags", dict),
    ("treasury", lambda: 800.0),
    ("last_fiscal_net", lambda: 0.0),
    # 岁入岁出快照（国库史笔一行取用；读档旧缺补 0）
    ("last_fiscal_income", lambda: 0.0),
    ("last_fiscal_expense", lambda: 0.0),
    ("deficit_years", lambda: 0),
    ("mine_tax_active", lambda: False),
    ("mine_tax_year", lambda: 0),
    ("_extra_tax_active", lambda: False),
    ("_war_cost_this_year", lambda: 0.0),
    ("_clan_stipend_ratio", lambda: 0.0),   # 宗禄占岁入之比（finance 逐年结算）
    ("rebels", list),
    # 剿抚试点：仅保存数据游标；Qt 弹窗与计时器均不入档。
    ("pending_rebel_decision", lambda: None),
    ("rebel_year_cursor", lambda: None),
    ("annual_rebellion_year", lambda: None),
    ("next_rebel_id", lambda: 1),
    ("rebel_last_rise_year", lambda: 0),
    ("steppe_khan", lambda: ""),
    ("steppe_strength", lambda: 30.0),
    ("steppe_unify_not_before", lambda: 40),
    ("wokou_active", lambda: False),
    ("tributary_names", lambda: [
        "高丽", "安南", "琉球", "占城", "暹罗", "爪哇", "真腊", "苏禄", "渤泥",
    ]),
    # 和亲（公主联虏，见 foreign.py / family.py）
    ("steppe_heqin_khan", lambda: ""),   # 与之和亲的可汗（空=无和亲之约）
    ("steppe_heqin_year", lambda: 0),
    ("heqin_last_year", lambda: 0),
    # 后妃外戚
    ("empress_name", lambda: ""),
    ("consort_names", list),
    # 妃嫔位号账：[{name, surname, title, favor}]（位号/宠衰，见 harem.py；
    # consort_names 为其姓名视图，供槽位与生母之选，两表同源同步）
    ("consorts", list),
    ("dowager_name", lambda: ""),
    ("dowager_alive", lambda: False),
    ("waiqi", list),
    ("harem_last_emperor_id", lambda: None),
    ("emperor_empress", dict),
    # 帝德（幼帝教育 / 怠政堕落）
    ("minor_accession", lambda: False),
    ("education_done", lambda: True),
    ("reclusion_years", lambda: 0),
    ("emperor_reclusive", lambda: False),

    # —— 亡国缘由（""=未亡；天命/绝嗣/民变/边衅）——
    ("dynasty_fall_reason", lambda: ""),

    # —— 开国故事（定鼎序幕取用；gamestart 掷定，见 dynasty_logic）——
    ("founding_origin", lambda: ""),      # 出身之目（布衣/将门/世吏/豪强）
    ("founding_origin_text", lambda: ""), # 出身叙事一句（掷定时成文）
    ("founding_region", lambda: ""),      # 起兵之地（省名）

    # —— 风味暂存（史笔编排的跨函数传递；见 emperor.py / harem.py）——
    # 当岁营建之陵名（gamemin_shihao 掷定，崩纪与 _record_emperor 取用）
    ("_current_ling", lambda: ""),
    # 当岁「史臣曰」在位总评（崩纪已书，实录存其原文以免重掷异词）
    ("_last_shichen", lambda: ""),
    # 求言诏已下之帝（一帝至多一诏，见 emperor._qiuyan_check）
    ("_qiuyan_emperor_id", lambda: None),

    # —— 年度事件快照 ——
    ("event_id", lambda: 0),
    ("event_happened", lambda: [{"time": "", "event": ""}]),
    ("data_emperor_hp_change", lambda: 0),
    ("data_dynasty_hp_change", lambda: 0),
    ("d_time", lambda: ""),
    ("d_event", lambda: ""),
    ("d_emperor", lambda: ""),
    ("d_event_id", lambda: 0),
]
