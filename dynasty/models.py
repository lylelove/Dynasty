# -*- coding: utf-8 -*-
"""核心数据模型：人物 Person、朝臣 Minister 与能力掷骰。"""
import math
import random

from dynasty.flavor import roll_personality, roll_zi


def roll_ability():
    """Random ruler ability score in [1, 9] with a triangular distribution."""
    return max(1, 5 + math.floor(random.random() * 5) - math.floor(random.random() * 5))


def roll_death_age():
    """掷目标终年（史实分布）：多数 40–69，少数英年早逝或高寿逾八旬，均值约 50。"""
    r = random.random()
    if r < 0.10:
        return 16 + math.floor(random.random() * 14)   # 16–29 英年早逝
    if r < 0.25:
        return 30 + math.floor(random.random() * 10)   # 30–39 中道而殂
    if r < 0.60:
        return 40 + math.floor(random.random() * 15)   # 40–54 常见终年
    if r < 0.88:
        return 55 + math.floor(random.random() * 15)   # 55–69 得享中寿
    if r < 0.97:
        return 70 + math.floor(random.random() * 10)   # 70–79 长寿
    return 80 + math.floor(random.random() * 10)       # 80–89 高寿


def roll_lifespan_at_birth():
    """出生时掷天寿：含约 8% 早夭（不满 10 岁），余按史实终年分布。"""
    if random.random() < 0.08:
        return 2 + math.floor(random.random() * 8)     # 2–9 岁早夭
    return roll_death_age()


def roll_minister_death_age():
    """朝臣终年：入仕时已成年，无早夭段；50–84，均值约 67，大臣多享中高寿。"""
    return 50 + math.floor(random.random() * 35)


# 女系封号等第（Person.female_rank）：帝女公主、亲王女郡主、郡王女县主
FEMALE_RANK_LABEL = {1: "公主", 2: "郡主", 3: "县主"}


class Person:
    def __init__(self, pid, name, gender, birth_year, father_id, mother_id, generation):
        self.id = pid
        self.name = name
        self.gender = gender # "M" or "F"
        self.birth_year = birth_year
        self.death_year = -1
        self.father_id = father_id
        self.mother_id = mother_id
        self.children = []
        self.title = "" # Full display title
        self.title_name = "" # e.g. "晋", "齐", "楚"
        # 爵等（明制宗藩八等）：0=帝室/无爵
        # 1亲王 2郡王 3镇国将军 4辅国将军 5奉国将军 6镇国中尉 7辅国中尉 8奉国中尉
        self.title_rank = 0
        # 女系封号等第（仅女性用）：1公主（帝女）2郡主（亲王女）3县主（郡王女）；
        # 0=宗女无封。与男系 title_rank 互不混用（岁禄见 finance.py 女封表）
        self.female_rank = 0
        # 女系婚配：驸马姓名 / 和亲可汗名号（空=未字）；男系不用
        self.married = ""
        # 嫡出（皇后所生）：帝系承统以嫡长为先（见 succession.py）
        self.is_diborn = False
        # 生母之名（帝系子女记后妃之名；余为空——男系宗室王妃不模拟）
        self.mother_name = ""
        # 封国所在政区（亲王/郡王就国之省；与地方官系统互文，见 titles.py）
        self.fief_region = ""
        # 愚王不法累计（宗室政治，见 family.py _clan_politics）
        self.reckless_count = 0
        self.is_heir = False # Whether this person is the designated heir of their father's rank
        self.has_title = False # Whether they actively hold the rank (true if father is dead or they are independent)
        self.shihao = ""
        self.ability = roll_ability()
        # 天寿：按史实分布掷目标终年，多数 40–69，少数早夭或高寿逾八旬
        self.hp = roll_lifespan_at_birth()
        self.age = 0
        self.is_alive = True
        self.generation = generation # Generation distance from first emperor
        self.extinct = False # 绝嗣
        self.adopted_from = None # 过继来源（嗣父 ID）
        # 保底享年（0=无）：遗腹子承统等天不绝嗣之君，登基重掷终年时取此下限
        self.survival_floor = 0
        self.miaohao = "" # 庙号
        self.zunhao = "" # 尊号（风味化称谓）
        # 性习（登基掷定一至二条，终身不易；见 flavor.roll_emperor_traits）
        self.traits = []


class Minister:
    """朝臣：内阁大学士、六部尚书侍郎与九卿卿贰。独立于宗室 Person，无父系与爵位。"""

    def __init__(self, mid, name, birth_year, entry_year, post):
        self.id = mid
        self.name = name
        self.birth_year = birth_year
        self.death_year = -1
        self.entry_year = entry_year        # 初仕之年（进士/释褐，早于尚书/入阁）
        self.post = post                    # 现任官职（首辅/次辅/群辅/尚书/侍郎/九卿）
        self.post_since_year = entry_year   # 现职就任之年（可与初仕年不同）
        self.ability = roll_ability()
        self.death_age = roll_minister_death_age()
        self.age = 0
        self.is_alive = True
        self.retired = False                # 致仕（含罢归）
        self.shihao = ""                    # 谥号（身后追谥，如「文正」；在世为空）
        self.quanchen = False               # 本任内已记过「权臣」纪事（防重复刷屏）
        self.merit = 0                      # 政绩（正=善政，负=劣政；影响升迁与谥号）
        self.ambition = roll_ability()      # 野心（1–9：权臣之资，见 court.py）
        self.integrity = roll_ability()     # 清望（1–9：名节之谓，见 local_gov.py 谥号）
        self.origin = ""                    # 籍贯（行省名；进士释褐随人带入）
        self.disgraced = False              # 曾以罪去职（罢/削职/赐死等；身后多不获谥）
        self.recall_ready_year = 0          # 丁忧/病免/终养者可起复之年（0=不可起复）
        # 加衔（虚衔）：公孤例兼宫衔，如「少师兼太子太师」（见 career.py 结衔）
        self.jiaxian = ""
        self.zengguan = ""                  # 卒后赠官（三公三孤）
        self.dianGe = ""                    # 殿阁名号（阁臣：中极殿/建极殿…大学士）
        self.tejin = False                  # 特进殊恩（散阶越至特进光禄大夫）
        self.benguan = ""                   # 阁臣本官（入阁前所任尚书；空则礼部尚书）
        # 初等官职履历（及第观政/郎署/州县诸任，见 career.py；空=凭空招募未回溯）
        self.junior_terms = []
        # 跨系统流动标记
        self.available_local = False        # 罢黜/外放后可补地方职（贬谪通道）
        self.from_local_official_id = None  # 由地方官升入朝堂的来源 ID
        # 朋党归属（党派 id；None=无党。跨系统转任时随人转移，见 party.py）
        self.party_id = None
        # 科举出身（如「某科状元」「某科二甲第五名」；非科第者为空）
        self.exam_origin = ""
        # 及第之年（同年网络之据；荐举辟召者为 None，见 party.py 党争深化）
        self.exam_year = None
        # 身份账：此人历次转任产生过的全部 id（跨系统反查用）
        self.person_ids = {self.id}
        # 性情（入仕掷定，终身不易；见 flavor.roll_personality）
        self.personality = roll_personality("civil")
        # 表字（入仕授字，终身不易；详情弹窗与列传取用）
        self.zi = roll_zi()
        # 绰号（声望极端者得之：权臣/庸相/救时/模棱/贪墨之讥；多为空）
        self.nickname = ""
        # 别号（致仕归田后自号，如「澹园居士」；在仕为空）
        self.hao = ""


class LocalOfficial:
    """地方官：总督、巡抚、布政使、按察使、府尹、知府等外任官。
    独立于宗室 Person 与朝臣 Minister。"""

    def __init__(self, oid, name, birth_year, entry_year, post, province, prefecture=""):
        self.id = oid
        self.name = name
        self.birth_year = birth_year
        self.death_year = -1
        self.entry_year = entry_year        # 初仕之年（进士/释褐，早于任外职）
        self.post = post                    # 现任官职（巡抚 / 布政使 / 按察使 / 府尹 / 知府）
        self.province = province            # 政区（两京一十三省）
        self.prefecture = prefecture or ""  # 所守之府（知府/府尹系具体府名；藩臬巡抚为空）
        self.post_since_year = entry_year   # 现职就任之年（可与初仕年不同）
        self.ability = roll_ability()
        self.death_age = roll_minister_death_age()
        self.age = 0
        self.is_alive = True
        self.retired = False                # 去职（致仕/罢/调离等）
        self.shihao = ""                    # 谥号（身后追谥，如「文正」；在世为空）
        self.merit = 0                      # 政绩（正=善政，负=劣政；影响升迁/罢黜）
        self.ambition = roll_ability()      # 野心（1–9：党争趋附之资，见 party.py）
        self.integrity = roll_ability()     # 清望（1–9：贪墨之防，见 local_gov.py）
        self.origin = ""                    # 籍贯（行省名；进士释褐随人带入）
        # 候擢京朝：考绩卓异而征诣阙下者离任候缺，待朝堂虚位擢用
        self.awaiting_court = False
        self.awaiting_since_year = 0        # 入候擢池之年
        # 初等官职履历（及第观政/郎署/州县诸任，见 career.py；空=凭空招募未回溯）
        self.junior_terms = []
        # 跨系统流动标记
        self.from_minister_id = None        # 由朝臣贬谪出守的来源 ID
        self.promoted_to_court_id = None    # 升入朝堂后对应的 Minister ID
        # 朋党归属（党派 id；None=无党。跨系统转任时随人转移，见 party.py）
        self.party_id = None
        # 科举出身（如「某科状元」「某科二甲第五名」；非科第者为空）
        self.exam_origin = ""
        # 及第之年（同年网络之据；荐举辟召者为 None，见 party.py 党争深化）
        self.exam_year = None
        # 身份账：此人历次转任产生过的全部 id（跨系统反查用）
        self.person_ids = {self.id}
        # 性情（入仕掷定，终身不易）
        self.personality = roll_personality("civil")
        # 表字（入仕授字）/ 绰号（清官青天之目、贪墨之讥）/ 别号（致仕自号）
        self.zi = roll_zi()
        self.nickname = ""
        self.hao = ""


class MilitaryOfficial:
    """武官：五军都督府左都督、九边总兵与锦衣卫指挥使。与文官系统互不转任。

    ability 为「武略」（将略韬钤），merit 为「军功」（正=战功，负=丧师失地）。
    """

    def __init__(self, mid, name, birth_year, entry_year, post, station):
        self.id = mid
        self.name = name
        self.birth_year = birth_year
        self.death_year = -1
        self.entry_year = entry_year        # 初隶行伍/武举出身之年
        self.post = post                    # 现任官职（左都督 / 总兵官 / 指挥使）
        self.station = station              # 驻地（都督府名 / 边镇名）
        self.post_since_year = entry_year   # 现职就任之年（可与初仕年不同）
        self.ability = roll_ability()
        self.death_age = roll_minister_death_age()
        self.age = 0
        self.is_alive = True
        self.retired = False                # 去职（老病/罢黜/降用等）
        self.shihao = ""                    # 谥号（武臣以「武」「忠」字为首）
        self.merit = 0                      # 军功
        self.disgraced = False              # 曾以罪去职
        self.is_military = True             # 类型标记（弹窗分派用）
        self.jiaxian = ""                   # 三公三孤加衔（太保/少保等；勋戚武臣例得）
        self.zengguan = ""                  # 卒后赠官（三公三孤）
        # 功臣封爵（明制公侯伯，见 mixins/nobility.py）：jue_rank 小者爵崇
        self.jue_rank = 0                   # 爵等（0=无爵；1=国公 2=侯 3=伯）
        self.jue_hao = ""                   # 爵号（如「魏国公」之「魏」）
        self.jue_year = 0                   # 授爵之年（袭爵者自承袭之年起算）
        self.jue_hereditary = False         # 世袭罔替（开国功臣之爵）；False=流爵（止其身）
        # 身份账：武官不跨系统转任，但保持同构以便统一反查
        self.person_ids = {self.id}
        # 性情（将种之性：骁果/沉毅/暴戾之类）
        self.personality = roll_personality("military")
        # 表字（行伍亦有知书者）/ 绰号（名将之目、败军之讥）
        self.zi = roll_zi()
        self.nickname = ""
        # 丹书铁券：免死之数（0=无券；世券二至三死，流券一死，见 nobility.py）
        self.tiequan = 0


def roll_eunuch_death_age():
    """内臣终年：深宫保养得宜，少颠沛，50–84 而多高寿。"""
    return 52 + math.floor(random.random() * 33)


# 进士身份（候铨池内的风味称谓，随等第而异）
SCHOLAR_STATUS_WAITING = "候铨"
SCHOLAR_STATUS_APPOINTED = "释褐"
SCHOLAR_STATUS_AGED_OUT = "老于候选"
SCHOLAR_STATUS_DEAD = "卒"


class Scholar:
    """进士：三年一科殿试登科者。候铨待官，释褐后转任朝臣或地方官。

    id 与文武官员共用 next_official_id 计数器；
    person_ids 身份账与 Minister/LocalOfficial 跨系统反查同构。
    一甲及第即授翰林（状元修撰、榜眼探花编修）；二甲才优者选庶吉士，
    余授主事/中书/知县等，三甲多授知县推官——逐年考满循资升转
    （junior_post / junior_terms，见 career.py），至资地后释褐擢用。
    """

    def __init__(self, sid, name, birth_year, exam_year, tier, rank, origin):
        self.id = sid
        self.name = name
        self.zi = roll_zi()                   # 表字（及第题名，字以行世）
        self.birth_year = birth_year
        self.death_year = -1
        self.exam_year = exam_year            # 及第之年（= 初仕之年起算）
        self.tier = tier                      # 1/2/3 = 一甲/二甲/三甲
        self.rank = rank                      # 总名次（1 状元 2 榜眼 3 探花）
        self.origin = origin                  # 籍贯（行省名）
        self.ability = roll_ability()
        self.death_age = roll_minister_death_age()
        self.age = exam_year - birth_year
        self.is_alive = True
        self.status = SCHOLAR_STATUS_WAITING
        self.appoint_note = ""                # 释褐去向（如「由知县擢浙江知府」）
        # 现任初等官职（及第即授；如「翰林院修撰」「吏部主事」「知县」）
        self.junior_post = ""
        self.junior_province = ""             # 外任初等官职所在政区（知县/佥事等）
        self.junior_since_year = 0            # 现任初等官职起任之年
        self.junior_terms = []                # 初等官职历任账（履历展示用）
        # 身份账：释褐转任后新对象继承此账并追加新 id
        self.person_ids = {self.id}


class EunuchOfficial:
    """内臣：司礼监掌印/秉笔太监与提督东厂太监。与文武官皆不互转。

    ability 为「干办之才」，merit 为「贤否」（正=谨恪有劳，负=贪纵扰政）。
    内臣身后不获文谥，故无 shihao；无子嗣宗族，不参与世系。
    """

    def __init__(self, eid, name, birth_year, entry_year, post):
        self.id = eid
        self.name = name
        self.birth_year = birth_year
        self.death_year = -1
        self.entry_year = entry_year        # 入宫之年（净身入内廷，约 8–14 岁）
        self.post = post                    # 现任职（掌印太监/秉笔太监一…/东厂太监）
        self.post_since_year = entry_year   # 现职就任之年
        self.ability = roll_ability()
        self.death_age = roll_eunuch_death_age()
        self.age = 0
        self.is_alive = True
        self.retired = False                # 退闲（告老/调南京/发凤阳守陵等）
        self.merit = 0                      # 贤否
        self.disgraced = False              # 曾以罪去职
        self.quanhuan = False               # 本任内已记「权宦」纪事（防重复）
        self.is_eunuch = True               # 类型标记（弹窗分派用）
        # 性情（内廷之性：谨密/慧黠/横暴之类）
        self.personality = roll_personality("eunuch")
        # 绰号（权宦之目：「九千岁」「立皇帝」；多为空）
        self.nickname = ""
        # 身份账：内臣不跨系统转任，保持同构以便统一反查
        self.person_ids = {self.id}


class Party:
    """朋党：文官依科第年谊、地缘乡党与政见声气结成的派系。

    成员归属记在官员身上（Minister/LocalOfficial.party_id），
    跨系统转任时随人转移；本类只存党派沿革与统计，不持成员引用。
    """

    def __init__(self, pid, name, style, founded_year):
        self.id = pid
        self.name = name                    # 党名（如「浙党」「东林党」）
        self.style = style                  # 党风（如「清议激切，以直声自任」）
        self.founded_year = founded_year    # 立党之年（绝对纪年）
        self.founder_name = ""              # 立党者姓名（存名不存引用）
        self.leader_id = None               # 党魁（现任官员 id；None=虚悬）
        self.power = 0                      # 势力（成员官权×材具之和，逐年重算）
        self.strife_wins = 0                # 党争胜绩（倾轧得手累计）
        self.last_strife_year = 0           # 上次倾轧之年（冷却防刷屏）
        self.last_purge_year = 0            # 上次兴狱之年（大狱冷却）
        self.disbanded = False              # 是否已解散
        self.disbanded_year = None          # 解散之年
        # 附阉（阉党）：权宦在位时或拥某党为奥援；权宦败则其党俱散
        self.eunuch_allied = False
        self.eunuch_allied_year = None      # 附阉之年（存殁考据）
        self.eunuch_patron_id = None        # 原奥援掌印 id；旧档未能确证时不享攻防加成
        # 历任党魁账：[{mid, name, post, start_year, end_year, end_reason}]
        # （end_year None=在任；post 为开账时所居官职，存名不存引用）
        self.leader_history = []
        # 势力轨迹：[{year, power, members}]，每年一点（年内二次重算，
        # 后者覆写前者），解散之年落 0 点——供党派势力折线图
        self.power_history = []


# 义军状态
REBEL_STATUS_ACTIVE = "猖獗"
REBEL_STATUS_EXTERMINATED = "剿灭"
REBEL_STATUS_AMNESTY = "受抚"
REBEL_STATUS_COLLAPSED = "星散"


class RebelArmy:
    """流寇义军：民力凋敝时蜂起的动态叛乱势力（黄巢、李自成式）。

    非官员系统：不入 next_official_id 计数，无仕途谥号；首领或取自
    落第老儒（老于候选的进士），以见「科举失意之人」与乱世之关联。
    strength 为兵势（0–120），与围剿武官逐年对抗，可剿灭、受抚、坐大破京。
    """

    def __init__(self, rid, leader_name, leader_ability, region, banner, rise_year):
        self.id = rid
        self.leader_name = leader_name      # 首领姓名（渠帅）
        self.leader_ability = leader_ability
        self.region = region                # 蜂起之地（行省名）
        self.banner = banner                # 旗号（聚众之辞）
        self.rise_year = rise_year          # 蜂起之年（绝对纪年）
        self.strength = 20.0                # 兵势
        self.status = REBEL_STATUS_ACTIVE
        self.end_year = None                # 了结之年
        self.origin_note = ""               # 来历（如「落第举子」「饥民推立」）
