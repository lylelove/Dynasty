# -*- coding: utf-8 -*-
"""国祚结算、天下大势文案、开局与王朝覆灭重置。"""
import random

from dynasty.models import Person, roll_death_age

# 亡国缘由 → 天下大势终笔（结束界面与国史提示词亦取此口径）
_FALL_REASON_TEXT = {
    "天命": "国势倾颓，天命讫尽",
    "绝嗣": "宗庙无主，大统遂绝",
    "民变": "流贼破京，社稷倾覆",
    "边衅": "胡骑破关，神州陆沉",
}


class DynastyLogicMixin:
    """国祚结算、天下大势文案、开局与王朝覆灭重置。"""

    def gamestart(self):
        if not self.emperor:
            return
        self.emperor_firstname = self.infer_surname_from_name(self.emperor)
        self.emperor_age = 26
        # 开国帝 26 岁登基，终年按史实分布掷取（有周世宗之短祚，亦有明太祖之高寿）；
        # 保底在位 8 年，创业未半即崩殂则戏不成戏
        self.emperor_hp = max(8, roll_death_age() - self.emperor_age)
        # 能力量表为 1–9；开国帝取满值 9（旧值 10 会导致提示词/界面出现 10/9）
        self.emperor_ab = 9
        # 开局快照：供国史提示词「开国皇帝/年号」使用（self.emperor 会随换代变化）
        self.founder_name = self.emperor
        self.founder_nianhao = self.yearNumber

        # Create first Emperor Person
        emp_person = Person(self.next_pid, self.emperor, "M", self.year - self.emperor_age, None, None, 1)
        emp_person.age = self.emperor_age
        emp_person.hp = self.emperor_hp
        emp_person.ability = self.emperor_ab
        emp_person.title = "皇帝"
        self.emperor_zunhao = self.generate_zunhao()
        emp_person.zunhao = self.emperor_zunhao
        self._register_person(emp_person)
        self.current_emperor_pid = emp_person.id
        self.next_pid += 1

        self.dynasty_hp = 100
        self.initial_dynasty_hp = 100
        self.reign_peak_dynasty_hp = 100
        self.reign_trough_dynasty_hp = 100
        # 无论自全新一局抑或亡国重开（dio2 之外直达 gamestart 的路径）：
        # 开局即国祚延续
        self.ongame = True
        self.used_emperor_names.append(self.emperor)
        self.register_person_name(self.emperor)
        # 开局播种宗室：开国之君并非孤身一人，免得前几代嗣绝而宗庙无主，
        # 一局游戏未及展开便因「皇族无人」直接终局
        self._seed_founder_family(emp_person)
        self.commit_nianhao(self.yearNumber)
        self.start_new_emperor_nianhao_history()
        self.init_court()
        self.init_local_gov()
        self.init_military()
        self.init_eunuch()
        self.init_exam()
        self.dynasty_function_st()
        self.record_dynasty_hp_history()
        self.update_ui()
        self.stacked_widget.setCurrentIndex(1)

    def _seed_founder_family(self, founder):
        """开局播种宗室：追尊先考 + 皇弟 + 皇子。

        先考早逝于开国之年，仅为世系之根——帝与皇弟由此同出一父，
        兄终弟及、过继、亲属称谓与世系树方有据可依；皇弟一至二人
        为旁支储备；皇子一至三人为储贰之选。此后皆走既有生育/授爵
        流程自然演化，不另开特权。
        """
        # 先考：享年约四十二至六十，卒于开国之年（纪年自 0 起）
        father_age = 42 + random.randrange(19)
        father_name = self.generate_full_name(
            "M", surname=self.emperor_firstname, use_zibei=False
        )
        self.register_person_name(father_name)
        father = Person(
            self.next_pid, father_name, "M", self.year - father_age, None, None, 0
        )
        father.age = father_age
        father.is_alive = False
        father.death_year = self.year
        self._register_person(father)
        founder.father_id = father.id
        self.next_pid += 1

        # 皇弟：一至二人，年十六至二十四，例定亲王（待岁满授封）
        for _ in range(1 + random.randrange(2)):
            age = 16 + random.randrange(9)
            bro = Person(
                self.next_pid,
                self.get_random_name("M", generation=founder.generation),
                "M", self.year - age, father.id, None, founder.generation,
            )
            bro.age = age
            bro.title_rank = 1
            # 生于前朝，天寿按已活年数折算
            bro.hp = max(6, roll_death_age() - age)
            self._register_person(bro)
            father.children.append(bro.id)
            self.next_pid += 1

        # 皇子：一至三人，长子三至九岁，余以次递减
        son_count = 1 + random.randrange(3)
        age = 3 + random.randrange(7)
        for _ in range(son_count):
            son = Person(
                self.next_pid,
                self.get_random_name("M", generation=founder.generation + 1),
                "M", self.year - age, founder.id, None, founder.generation + 1,
            )
            son.age = age
            son.title_rank = 1  # 皇子皆亲王
            self._register_person(son)
            founder.children.append(son.id)
            self.next_pid += 1
            age = max(0, age - 1 - random.randrange(3))

        # 兄弟序按出生年排定（帝为长，弟次之），供兄终弟及定位用
        father.children = sorted(
            father.children + [founder.id],
            key=lambda pid: (
                self.get_person_by_id(pid).birth_year, pid
            ),
        )

    def record_dynasty_hp_history(self):
        """记录当年国运点位（含在位皇帝与年号），供王朝国运图与纪年还原。"""
        self.dynasty_hp_history.append({
            "year": self.year,
            "hp": round(max(0.0, self.dynasty_hp), 2),
            "emperor": self.emperor,
            "emperor_id": self.emperor_id,
            "nianhao": self.yearNumber,
            "jinian": self.jinian,
            "time": self.d_time or (self.yearNumber + ("元年" if self.jinian == 1 else f"{self.jinian}年")),
            # 国势四维快照（结算时点之值，供后世图表与史笔取用）
            "dims": {k: round(v, 1) for k, v in (getattr(self, "dims", None) or {}).items()},
        })

    def gamemin_dynasty(self):
        if self.dynasty_hp > 0:
            # Balance: Slow down dynasty decay to last ~150-300 years
            self.dynasty_hp = self.dynasty_hp - (self.amuse / 60 * 2.5 / max(1, self.emperor_ab)) + (self.hardworking / 60 * self.emperor_ab / 15)
            # 相辅之力：贤相匡扶、庸臣蠹政（在职朝臣均能力 5 为中平，约 ±0.24/年）
            self.dynasty_hp += (self._court_avg_ability() - 5.0) * 0.06
            # 地方治理：良牧安民、酷吏扰民（在职地方官均能力 5 为中平，约 ±0.16/年）
            self.dynasty_hp += (self._local_gov_avg_ability() - 5.0) * 0.04
            # 武备弛张：良将镇边御虏、庸帅丧师失地（约 ±0.12/年）
            self.dynasty_hp += (self._military_avg_ability() - 5.0) * 0.03
            # 国势四维之牵动：民力吏治军备财赋之盈耗（见 dimensions.py，极值合计约 ±0.8/年）
            self.dynasty_hp += self.dims_fortune_delta()
            self.dynasty_age += 1

        if self.dynasty_hp >= 100:
            self.dynasty_hp = 100

        # A brilliant ruler (ability >= 8) can slow the dynasty's collapse,
        # but cannot prevent it indefinitely — only buffers the first dip
        # below 15 once per reign (after that, the decline runs its course).
        if 0 < self.dynasty_hp <= 15 and self.emperor_ab >= 8:
            if not getattr(self, "_reign_mingjun_floor_used", False):
                self.dynasty_hp = 15
                self._reign_mingjun_floor_used = True

        self.track_reign_dynasty_fortune()
        self.record_dynasty_hp_history()

        if self.dynasty_hp <= 0:
            self._dynasty_collapse()

    def _dynasty_collapse(self, reason="天命"):
        """社稷倾覆的统一收束：盖棺末帝、亡国标志与结束弹窗。

        王朝不止一种死法——国运衰竭（天命）、宗室绝嗣（绝嗣）、
        流贼破京（民变）、胡骑破关（边衅），亡国缘由记入
        dynasty_fall_reason，供天下大势、结束界面与国史提示词取用。
        由 gamemin_dynasty（国运归零）与 rebellion/foreign（破京破关）调用。
        """
        if self.dynasty_die:
            return
        self.dynasty_die = True
        self.dynasty_hp = 0
        self.dynasty_fall_reason = reason
        self.dynasty_st = _FALL_REASON_TEXT.get(reason, "国势倾颓，天命讫尽")
        if self.ongame:
            if not self.emperor_die:
                self.gamemin_shihao()
                # 亡国之君：人物档案同步身故与谥庙
                emp_person = self.get_person_by_id(self.current_emperor_pid)
                if emp_person and emp_person.is_alive:
                    emp_person.is_alive = False
                    emp_person.death_year = self.year
                    emp_person.hp = 0
                    emp_person.shihao = self.shihao
                    emp_person.miaohao = self.miaohao
                self.gamemin_dynasty_change()
            self.ongame = False
            self.show_end_game_dialog()

    def gamemin_dynasty_change(self):
        self._record_emperor()

    def gamemin_dynasty_new(self):
        self.people = []
        self.people_by_id = {}
        self.next_pid = 1
        self.current_emperor_pid = None
        self.next_emperor_pid = None
        self.reset_tang_pools()
        self.dynasty_age = 0
        self.jinian = 1
        self.listjson = []
        self.current_emperor_nianhao_history = []
        self.dynasty_hp_history = []
        self.year = 0
        self.emperor_id = 1
        self.event_happened = [{"time": "", "event": ""}]
        self.used_shihao = []
        self.used_miaohao = []
        self.used_emperor_names = []
        self.used_person_names = set()
        self.used_nianhao = []
        self.used_zunhao = []
        self.used_prince_shihao = set()
        self._reign_mingjun_floor_used = False
        self.emperor_zunhao = ""
        self.emperor_zunhao_frags = []
        self.zunhao_last_add_year = 0
        self.shihao = ""
        self.miaohao = ""
        self.verdict = ""
        # 亡国标志必须在此复位：直接调用本函数重开（不经 dio2）时，
        # 残留的 dynasty_die=True 会使 _dynasty_collapse 的防重复守卫
        # 静默返回，国运归零而终局永不落地（僵尸王朝）
        self.dynasty_die = False
        self.dynasty_fall_reason = ""
        self.emperor_die = False
        self.zibei_poem = ""
        self.initial_dynasty_hp = 100
        self.reign_peak_dynasty_hp = 100
        self.reign_trough_dynasty_hp = 100
        self.founder_name = ""
        self.founder_nianhao = ""
        # 上局残留的年度事件快照必须清空：gamestart() 在首次 event_happen() 之前
        # 就会经 init_court()/record_dynasty_hp_history() 走 `self.d_time or ...`
        # 分支，不清空则新朝开国纪事会带上前朝年号
        self.d_time = ""
        self.d_event = ""
        self.d_emperor = ""
        # 朝廷：与 init_game_state() 中的声明保持一致
        from dynasty.mixins.court import POST_SHOUFU, empty_post_history
        self.ministers = []
        self.next_official_id = 1
        self.court_posts = {}
        self.post_history = empty_post_history()
        self.shoufu_history = self.post_history[POST_SHOUFU]
        self.used_minister_shihao = set()
        self.court_last_emperor_id = None

        # 地方官：与 init_game_state() 中的声明保持一致
        from dynasty.mixins.local_gov import empty_local_post_history
        self.local_officials = []
        self.local_posts = {}
        self.local_post_history = empty_local_post_history()
        self.used_local_shihao = set()

        # 武官：与 init_game_state() 中的声明保持一致
        from dynasty.mixins.military import empty_military_post_history
        self.military_officials = []
        self.military_posts = {}
        self.military_post_history = empty_military_post_history()
        self.used_military_shihao = set()

        # 内臣：与 init_game_state() 中的声明保持一致
        from dynasty.mixins.eunuch import empty_eunuch_post_history
        self.eunuchs = []
        self.eunuch_posts = {}
        self.eunuch_post_history = empty_eunuch_post_history()
        self.eunuch_last_emperor_id = None

        # 朋党：与 init_game_state() 中的声明保持一致
        self.parties = []
        self.next_party_id = 1
        self.party_events = []
        self.used_party_names = set()
        self.party_last_found_year = 0
        self.party_last_emperor_id = None
        self._party_buckets = {}
        self._party_unaffiliated = []

        # 科举：与 init_game_state() 中的声明保持一致
        self.exam_sessions = []
        self.scholars = []
        self.next_exam_year = 1
        self.exam_last_emperor_id = None

        # 国势四维 / 财赋 / 流寇 / 外患 / 后妃外戚 / 帝德：与 init_game_state() 保持一致
        self.dims = {"民力": 60.0, "吏治": 60.0, "军备": 60.0, "财赋": 60.0}
        self.event_chain_flags = {}
        self.treasury = 800.0
        self.last_fiscal_net = 0.0
        self.deficit_years = 0
        self.mine_tax_active = False
        self.mine_tax_year = 0
        self._extra_tax_active = False
        self._war_cost_this_year = 0.0
        self.rebels = []
        self.next_rebel_id = 1
        self.rebel_last_rise_year = 0
        self.steppe_khan = ""
        self.steppe_strength = 30.0
        self.steppe_unify_not_before = 40
        self.wokou_active = False
        self.empress_name = ""
        self.consort_names = []
        self.dowager_name = ""
        self.dowager_alive = False
        self.waiqi = []
        self.harem_last_emperor_id = None
        self.emperor_empress = {}
        self.minor_accession = False
        self.education_done = True
        self.reclusion_years = 0
        self.emperor_reclusive = False
        self.last_jingcha_year = -6
        self.dynasty_fall_reason = ""

    def dynasty_function_st(self):
        if self.dynasty_die:
            return  # 亡国终笔（_dynasty_collapse 所记）不再覆写
        if self.dynasty_hp >= 90:
            if self.emperor_ab >= 8:
                self.dynasty_st = "开元盛世，万国来朝"
            else:
                self.dynasty_st = "国泰民安，海晏河清"
        elif self.dynasty_hp >= 80:
            if self.emperor_ab >= 6:
                self.dynasty_st = "风调雨顺，百业兴旺"
            else:
                self.dynasty_st = "天下承平，守成之局"
        elif self.dynasty_hp >= 60:
            if self.emperor_ab >= 7:
                self.dynasty_st = "中兴在望，奋发图强"
            elif self.emperor_ab <= 4:
                self.dynasty_st = "外强中干，隐患暗生"
            else:
                self.dynasty_st = "差强人意，平平无奇"
        elif self.dynasty_hp >= 40:
            if self.emperor_ab >= 8:
                self.dynasty_st = "励精图治，力挽狂澜"
            else:
                self.dynasty_st = "山雨欲来，动荡不安"
        elif self.dynasty_hp >= 20:
            if self.emperor_ab >= 9:
                self.dynasty_st = "独木难支，夕阳无限"
            else:
                self.dynasty_st = "风雨飘摇，国势倾颓"
        elif self.dynasty_hp >= 10:
            self.dynasty_st = "不绝如缕，大厦将倾"
        else:
            self.dynasty_st = "亡国之兆，日暮途穷"

    def dio2(self):
        self.dynasty_die = False
        # 可能从结束弹窗进入，也可能从翻阅国史模式的「重新开始」进入；
        # 弹窗未开时 accept 无副作用（accept 只发 accepted，不会触发 rejected）
        self.end_game_dialog.accept()
        self.exit_history_browse_mode()
        self.gamemin_dynasty_new()
        self.ongame = True

        # When restarting, they go to the start screen.
        # But we need to clear inputs just in case, or let them input again.
        self.dynasty_input.setText("")
        self.emperor_input.setText("")
        self.year_number_input.setText("")
        if self.zibei_options:
            self.zibei_combo.setCurrentIndex(0)

        self.stacked_widget.setCurrentIndex(0)
