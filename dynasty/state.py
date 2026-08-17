# -*- coding: utf-8 -*-
"""一局游戏的运行时状态初始化（人物列表、国祚、事件、已用名号等）。"""


class GameStateMixin:
    """一局游戏的运行时状态初始化（人物列表、国祚、事件、已用名号等）。"""

    def init_game_state(self):
        self.people = []
        self.people_by_id = {}
        self.next_pid = 1
        self.current_emperor_pid = None
        self.next_emperor_pid = None

        self.ongame = True
        self.emperor_die = False
        self.dynasty_die = False
        self.emperor_id = 1
        self.emperor_age = 0
        self.emperor_hp = 0
        self.emperor_ab = 0
        self.dynasty_age = 0
        self.dynasty_st = ""
        self.dynasty_hp = 0
        self.jinian = 1
        self.dynasty = ""
        self.emperor = ""
        self.yearNumber = ""
        self.emperor_zunhao = ""
        # 尊号碎片（在位加号时累加）与上次上号之年（绝对纪年）
        self.emperor_zunhao_frags = []
        self.zunhao_last_add_year = 0
        # 开局快照（换代后 self.emperor 会变，国史提示词仍用开国信息）
        self.founder_name = ""
        self.founder_nianhao = ""
        self.amuse = 50
        self.hardworking = 50
        self.year = 0
        self.listjson = []
        self.current_emperor_nianhao_history = []
        # 逐年国运轨迹：[{year, hp, emperor, emperor_id, nianhao, jinian}]，供王朝国运图
        self.dynasty_hp_history = []

        # Name and title lists
        self.dynasty_name = ["夏","商","周","秦","汉","晋","隋","唐","宋","元","明","清"]
        self.init_tang_resources()
        self.emperor_firstname = ""
        self.emperor_lastname = ""
        self.zibei_poem = ""
        from dynasty.nianhao_data import NIANHAO_NAMES
        self.yearNumber_list = list(NIANHAO_NAMES)
        self.shihao = ""
        self.miaohao = ""
        self.verdict = ""
        self.used_shihao = []
        self.used_miaohao = []
        self.used_emperor_names = []
        self.used_person_names = set()
        self.used_nianhao = []
        self.used_zunhao = []
        self.used_prince_shihao = set()  # 已授宗室谥（一朝尽量不重谥）
        self.initial_dynasty_hp = 100
        # 本帝在位国运轨迹（登基快照 + 峰值/谷值），供谥庙功绩评定
        self.reign_peak_dynasty_hp = 100
        self.reign_trough_dynasty_hp = 100

        # 朝廷（内阁 + 六部）——重开时须在 gamemin_dynasty_new() 同步重置
        self.ministers = []          # 所有朝臣（含已故/致仕），Minister 对象
        # 朝臣与地方官共用同一 ID 计数：跨系统升迁/贬谪时引用唯一可查
        self.next_official_id = 1
        self.court_posts = {}        # 官职名 -> minister id（None=虚位）
        # 各职历任：{post: [{mid, name, ability, start_year, end_year, exit}]}
        # shoufu_history 与 post_history["首辅"] 为同一列表引用
        from dynasty.mixins.court import POST_SHOUFU, empty_post_history
        self.post_history = empty_post_history()
        self.shoufu_history = self.post_history[POST_SHOUFU]
        self.used_minister_shihao = set()  # 已授朝臣谥号（一朝不重谥）
        self.court_last_emperor_id = None  # 察觉换代用（新君或罢前朝首辅）

        # 地方官（两京一十三省，下至知府）——重开时须在 gamemin_dynasty_new() 同步重置
        self.local_officials = []          # 所有地方官（含已故/致仕/候擢），LocalOfficial 对象
        self.local_posts = {}              # (region, post, seat) -> official id（None=虚位；府级席位 seat=府名）
        # 各职历任：{(region, post, seat): [{mid, name, ability, province, post, seat, start_year, end_year, exit}]}
        from dynasty.mixins.local_gov import empty_local_post_history
        self.local_post_history = empty_local_post_history()
        self.used_local_shihao = set()     # 已授地方官谥号

        # 武官（五军都督府/九边总兵/锦衣卫）——重开时须在 gamemin_dynasty_new() 同步重置
        self.military_officials = []       # 所有武官（含已故/去职），MilitaryOfficial 对象
        self.military_posts = {}           # (station, post, index) -> official id（None=虚位）
        # 各席历任：{(station, post, index): [{mid, name, ability, station, post, start_year, end_year, exit}]}
        from dynasty.mixins.military import empty_military_post_history
        self.military_post_history = empty_military_post_history()
        self.used_military_shihao = set()  # 已授武臣谥号

        # 内臣（司礼监/东厂）——重开时须在 gamemin_dynasty_new() 同步重置
        self.eunuchs = []                  # 所有内臣（含已故/退闲），EunuchOfficial 对象
        self.eunuch_posts = {}             # post -> eunuch id（None=虚位）
        # 各席历任：{post: [{mid, name, ability, start_year, end_year, exit}]}
        from dynasty.mixins.eunuch import empty_eunuch_post_history
        self.eunuch_post_history = empty_eunuch_post_history()
        self.eunuch_last_emperor_id = None  # 察觉换代用（新君处置前朝近侍）

        # 朋党（党争）——重开时须在 gamemin_dynasty_new() 同步重置
        # 成员归属记在官员 party_id 上（跨系统转任随人转移），此处存党派沿革
        self.parties = []                  # 所有党派（含已散），Party 对象
        self.next_party_id = 1
        self.party_events = []             # 党争纪事：{time, year, party_id, party, event}
        self.used_party_names = set()      # 已用党名（一朝不重名）
        self.party_last_found_year = 0     # 上次立党之年（间隔控制）
        self.party_last_emperor_id = None  # 察觉换代用（新君清算/抑党）
        # 成员桶（年内两次单遍扫描的缓存，见 party.py；避免逐年反复全量扫描）
        self._party_buckets = {}
        self._party_unaffiliated = []

        # 科举（三年一科）——重开时须在 gamemin_dynasty_new() 同步重置
        self.exam_sessions = []            # 历科记录：{year, time, chief, 三鼎甲, total, note, scholar_ids}
        self.scholars = []                 # 登科录：全部进士（含已释褐/卒），Scholar 对象
        self.next_exam_year = 1            # 下一科之年（三年一科，恩科可提前）
        self.exam_last_emperor_id = None   # 察觉换代用（新君即位次年或开恩科）

        # ===== 国势四维 / 财赋 / 流寇 / 外患 / 后妃外戚 / 帝德（重开时须同步重置）=====
        # 国势四维：民力/吏治/军备/财赋，各 0–100，60 为中平；国运受其牵动
        # （见 mixins/dimensions.py；「财赋」一维由国库存银折算，见 mixins/finance.py）
        self.dims = {"民力": 60.0, "吏治": 60.0, "军备": 60.0, "财赋": 60.0}
        # 事件连锁旗标：{旗标名: True}（如「河患」「流民」，条件事件的开关）
        self.event_chain_flags = {}

        # 财赋系统（mixins/finance.py）：国库存银（万两）与亏空连锁
        self.treasury = 800.0            # 国库存银
        self.last_fiscal_net = 0.0       # 上年度净入（万两，展示用）
        self.deficit_years = 0           # 连续亏空之年
        self.mine_tax_active = False     # 矿监税使在征
        self.mine_tax_year = 0           # 开征之年
        self._extra_tax_active = False   # 加派在征（亏空连锁，见 finance.py）
        self._war_cost_this_year = 0.0   # 本年临时军费（边警剿饷，foreign/rebellion 累入）

        # 流寇义军（mixins/rebellion.py）
        self.rebels = []                 # 所有义军（含已了结），RebelArmy 对象
        self.next_rebel_id = 1
        self.rebel_last_rise_year = 0    # 上次蜂起之年（间隔控制）

        # 外患（mixins/foreign.py）：草原兵势与倭警
        self.steppe_khan = ""            # 草原可汗名号（空=诸部离散）
        self.steppe_strength = 30.0      # 草原兵势 0–100
        self.steppe_unify_not_before = 40  # 下次「草原一统」最早之年
        self.wokou_active = False        # 倭警
        self.tributary_names = ["高丽", "安南", "琉球", "占城", "暹罗", "爪哇", "真腊", "苏禄", "渤泥"]

        # 后妃外戚（mixins/harem.py）
        self.empress_name = ""           # 今皇后
        self.consort_names = []          # 诸妃（姓名）
        self.dowager_name = ""           # 太后（先帝后在世则记名）
        self.dowager_alive = False
        self.waiqi = []                  # 外戚 [{name, relation, power, alive, jue}]
        self.harem_last_emperor_id = None  # 察觉换代用（册后/清算外戚）
        self.emperor_empress = {}        # {emperor_id: 皇后名}（史册用）

        # 帝德（幼帝教育 / 怠政堕落，见 emperor.py 与 harem.py）
        self.minor_accession = False     # 本帝以幼冲登基（<14 岁）
        self.education_done = True       # 亲政教育已结算
        self.reclusion_years = 0         # 声色高位连续之年（堕落计数）
        self.emperor_reclusive = False   # 深居禁中（怠政状态，权宦易炽）

        # 京察（mixins/party.py 党争深化）：六年一察，上次京察之年
        self.last_jingcha_year = -6

        # 亡国缘由（""=未亡；天命/绝嗣/民变/边衅，供结束界面与国史提示词）
        self.dynasty_fall_reason = ""

        # Event System
        self.event_id = 0
        self.event_happened = [{"time": "", "event": ""}]
        self.event_list = [
            {"time": "", "event": "今年无事发生。", "emperor_hp_change": 0, "dynasty_hp_change": 0},
            {"time": "", "event": "今年无事发生。", "emperor_hp_change": 0, "dynasty_hp_change": 0},
            {"time": "", "event": "今年无事发生。", "emperor_hp_change": 0, "dynasty_hp_change": 0},
            {"time": "", "event": "今年无事发生。", "emperor_hp_change": 0, "dynasty_hp_change": 0},
            {"time": "", "event": "今年无事发生。", "emperor_hp_change": 0, "dynasty_hp_change": 0},
            {"time": "", "event": "风调雨顺，五谷丰登。", "emperor_hp_change": 1, "dynasty_hp_change": 3},
            {"time": "", "event": "天降祥瑞，国泰民安。", "emperor_hp_change": 1, "dynasty_hp_change": 4},
            {"time": "", "event": "边关大捷，扬威海外。", "emperor_hp_change": 1, "dynasty_hp_change": 5},
            {"time": "", "event": "大兴土木，修建宫殿，劳民伤财。", "emperor_hp_change": -1, "dynasty_hp_change": -4},
            {"time": "", "event": "黄河决堤，流民遍野，民不聊生。", "emperor_hp_change": -1, "dynasty_hp_change": -6},
            {"time": "", "event": "地方叛乱，朝野震动。", "emperor_hp_change": -1, "dynasty_hp_change": -5},
            {"time": "", "event": "后宫干政，朝政混乱。", "emperor_hp_change": -2, "dynasty_hp_change": -3},
            {"time": "", "event": "宦官专权，陷害忠良。", "emperor_hp_change": -1, "dynasty_hp_change": -4},
            {"time": "", "event": "外敌入侵，边患严重。", "emperor_hp_change": -1, "dynasty_hp_change": -7},
            {"time": "", "event": "减免赋税，与民休息。", "emperor_hp_change": 0, "dynasty_hp_change": 4},
            {"time": "", "event": "瘟疫横行，十室九空。", "emperor_hp_change": -2, "dynasty_hp_change": -6},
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
            {"time": "", "event": "御史台纠弹权贵，数名勋戚罢官归第。", "emperor_hp_change": -1, "dynasty_hp_change": 2},
            {"time": "", "event": "新法骤行，朝臣分为两党，诏令数度反复。", "emperor_hp_change": -2, "dynasty_hp_change": -4},
            {"time": "", "event": "内帑赈济京畿，百官称颂天子恤民。", "emperor_hp_change": 1, "dynasty_hp_change": 3},
            {"time": "", "event": "盐铁专卖弊案发，地方豪商与官吏相互遮掩。", "emperor_hp_change": -1, "dynasty_hp_change": -3},
            # 民生与经济：丰歉、漕运和市舶带来的连锁影响
            {"time": "", "event": "漕渠淤塞，江南粮船滞留数月，京师米价腾贵。", "emperor_hp_change": -1, "dynasty_hp_change": -4},
            {"time": "", "event": "常平仓开仓平粜，灾区饥民得以度过春荒。", "emperor_hp_change": 0, "dynasty_hp_change": 4},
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
            # 宗室、礼制与文化：为纪事和国史提示词提供人物化钩子
            {"time": "", "event": "太子释奠国学，亲临讲席，士林以为储君知礼。", "emperor_hp_change": 1, "dynasty_hp_change": 3},
            {"time": "", "event": "宗室蕃衍，岁禄浩繁，有司请裁将军中尉禄米。", "emperor_hp_change": -1, "dynasty_hp_change": 2},
            {"time": "", "event": "礼官议定郊祀新仪，旧贵族与新进士人争论不休。", "emperor_hp_change": 0, "dynasty_hp_change": 1},
            {"time": "", "event": "翰林院编成实录，前朝旧闻与宫门秘档得以保存。", "emperor_hp_change": 0, "dynasty_hp_change": 3},
            {"time": "", "event": "佛寺广置庄田，御史上疏请核免税田亩，僧俗相持。", "emperor_hp_change": -1, "dynasty_hp_change": -2},
            {"time": "", "event": "宫中乐工新制霓裳曲，宴饮连旬，百官忧其奢靡。", "emperor_hp_change": -2, "dynasty_hp_change": -3},
            # 灾异与社会：保留可被改元机制捕捉的重大冲击
            {"time": "", "event": "京师地动，城垣多处倾圮，百姓夜宿空地。", "emperor_hp_change": -1, "dynasty_hp_change": -6},
            {"time": "", "event": "宫城失火，延烧左藏库，典籍与帑银俱有损失。", "emperor_hp_change": -2, "dynasty_hp_change": -5},
            {"time": "", "event": "民间结社聚众抗税，郡守开仓安抚后事态稍平。", "emperor_hp_change": -1, "dynasty_hp_change": -4},
            {"time": "", "event": "名医献治疫方，太医院编成《时气要略》颁行诸道。", "emperor_hp_change": 1, "dynasty_hp_change": 4},
            {"time": "", "event": "流寇余部转掠江淮，州县闭城自守，商旅断绝。", "emperor_hp_change": -1, "dynasty_hp_change": -6},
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

        self.data_emperor_hp_change = 0
        self.data_dynasty_hp_change = 0
        self.d_time = ""
        self.d_event = ""
        self.d_emperor = ""
        self.d_event_id = 0
