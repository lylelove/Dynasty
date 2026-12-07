# -*- coding: utf-8 -*-
"""年度随机事件抽取、国祚/天寿影响与改元。"""
import random

from dynasty import flavor as fl
from dynasty import nianhao as nh


class EventsMixin:
    """年度随机事件抽取、国祚/天寿影响与改元。"""

    def era_time_now(self):
        """当岁纪时（「贞观三年·丙寅」）：d_time 优先，缺则按现值拼装。"""
        if self.d_time:
            return self.d_time
        return fl.era_time(self.year, self.yearNumber, self.jinian)

    def record_person_event(self, text, subject, subject_role="", notable=True, dims=None):
        """绑定具体人物的纪事入口（各系统共用）。

        与匿名国家事件相区别：subject 为当事人物姓名（ Princess/首辅/渠帅/
        藩王……），subject_role 为其身份（如「兖州府知府」「秦王」）。
        天下纪事表只显示 time/emperor/event 三列，subject 字段供
        史馆检索（翻阅「谁在台上」有据可查）。
        """
        entry = {
            "time": self.era_time_now(),
            "year": self.year,
            "emperor": self.emperor_zunhao or self.emperor or "",
            "emperor_id": self.emperor_id,
            "event": text,
            "subject": subject,
            "subject_role": subject_role,
        }
        for dim, delta in (dims or {}).items():
            self.bump_dim(dim, delta)
        if notable:
            self.event_happened.append(entry)
        return entry

    def event_happen(self):
        self.event_id_chose()

        # 纪时：年号纪年与岁次干支并举（「贞观三年·丙寅」）
        self.d_time = fl.era_time(self.year, self.yearNumber, self.jinian)

        # 事件文案解析槽位：钩住真实人物/政区/朋党（flavor.resolve_slots）
        self.d_event = fl.resolve_slots(self.event_list[self.event_id]["event"], self)
        self.d_event_id = self.event_id
        self.d_emperor = self.emperor_zunhao or self.emperor or ""

        event_dict = {
            "time": self.d_time,
            "year": self.year,
            "emperor": self.d_emperor,
            "emperor_id": self.emperor_id,
            "event": self.d_event,
        }
        self.event_happened.append(event_dict)

        self.event_change()
        self.emperor_hp += self.data_emperor_hp_change
        self.dynasty_hp += self.data_dynasty_hp_change
        # 先夹紧再记录峰值，避免瞬时 >100 抬高在位功绩评定
        if self.dynasty_hp > 100:
            self.dynasty_hp = 100
        self.track_reign_dynasty_fortune()

        # 混合制改元：极端国运冲击 + 本段已满数年 + 概率；同帝新年号走主题链
        # 改元当年即为新年号元年（不重复记入旧号），次年应为二年——故先改号再记年
        segment_years = 0
        segment_count = len(self.current_emperor_nianhao_history or [])
        if self.current_emperor_nianhao_history:
            segment_years = self.current_emperor_nianhao_history[-1].get("years", 0)

        # 大凶灾异之明年（「天变」旗标，见 omen.py），改元祈福概率上浮
        omen_hint = self.event_chain_flags.pop("天变", False)
        zuiji_event = None
        if omen_hint:
            # 罪己诏：灾异既臻，帝下诏自责（引其一语入纪事），天意稍回
            self.dynasty_hp = min(100.0, self.dynasty_hp + 1.0)
            zuiji_event = {
                "time": self.d_time,
                "year": self.year,
                "emperor": self.d_emperor,
                "emperor_id": self.emperor_id,
                "event": fl.zuiji_edict_text(),
            }
            self.event_happened.append(zuiji_event)
        if nh.should_gaiyuan(
            self.data_dynasty_hp_change, segment_years, segment_count,
            chance_bonus=0.15 if omen_hint else 0.0,
        ):
            old_name = self.yearNumber
            reason = nh.gaiyuan_reason_from_impact(self.data_dynasty_hp_change)
            self.yearNumber = self.get_unique_nianhao(
                reason=reason,
                previous_name=old_name,
                linked=True,
            )
            self.commit_nianhao(self.yearNumber)
            self.begin_next_nianhao_segment()
            # 当年即新年号元年；随后 gamemin_emperor 会 jinian+=1 → 次年=二年
            self.jinian = 1
            self.d_time = fl.era_time(self.year, self.yearNumber, self.jinian)
            # 仅统一本次事件及其罪己诏；此前各阶段写出的旧事不回标。
            event_dict["time"] = self.d_time
            if zuiji_event is not None:
                zuiji_event["time"] = self.d_time
            change_event = {
                "time": self.d_time,
                "year": self.year,
                "emperor": self.d_emperor,
                "emperor_id": self.emperor_id,
                "event": nh.gaiyuan_event_text(old_name, self.yearNumber, self.data_dynasty_hp_change),
            }
            self.event_happened.append(change_event)

        self.record_current_year_for_nianhao()

        # 事件连锁与四维联动：set/clear 旗标（流民/河患/邪教诸链条的开关）
        evt = self.event_list[self.event_id]
        if evt.get("set_flag"):
            self.event_chain_flags[evt["set_flag"]] = True
        if evt.get("clear_flag"):
            self.event_chain_flags.pop(evt.get("clear_flag"), None)
        for dim, delta in (evt.get("dim_change") or {}).items():
            self.bump_dim(dim, delta)

        # 上尊号礼：治世或大功之年，群臣或请加尊号（受则号增一段，辞则称颂）
        zunhao_text = self.try_offer_zunhao()
        if zunhao_text:
            self.event_happened.append({
                "time": self.d_time,
                "emperor": self.emperor_zunhao or self.emperor or "",
                "emperor_id": self.emperor_id,
                "event": zunhao_text,
            })

    def event_id_chose(self):
        """条件化加权抽取：事件可带 weight/hp_min/hp_max/dim_min/dim_max/need_flag。

        - weight：抽取权重（默认 1，均匀；稀释用的「无事」条目即 1）
        - hp_min / hp_max：国运门槛（盛衰阶段解锁事件池）
        - dim_min / dim_max：国势四维门槛（{维名: 阈值}；min 须≥、max 须≤）
        - need_flag：须先经 set_flag 事件点燃连锁（如「流民」）方 eligible
        无一 eligible 时退回均匀抽取（无事条目永 eligible，实不至此）。
        """
        eligible = []
        weights = []
        for idx, evt in enumerate(self.event_list):
            if not self._event_eligible(evt):
                continue
            eligible.append(idx)
            weights.append(float(evt.get("weight", 1)))
        if not eligible:
            self.event_id = random.randrange(len(self.event_list))
            return
        total = sum(weights)
        r = random.random() * total
        acc = 0.0
        for idx, w in zip(eligible, weights):
            acc += w
            if r <= acc:
                self.event_id = idx
                return
        self.event_id = eligible[-1]

    def _event_eligible(self, evt):
        hp = self.dynasty_hp
        if "hp_min" in evt and hp < evt["hp_min"]:
            return False
        if "hp_max" in evt and hp > evt["hp_max"]:
            return False
        for dim, threshold in (evt.get("dim_min") or {}).items():
            if self.get_dim(dim) < threshold:
                return False
        for dim, threshold in (evt.get("dim_max") or {}).items():
            if self.get_dim(dim) > threshold:
                return False
        if evt.get("need_flag") and not self.event_chain_flags.get(evt["need_flag"]):
            return False
        return True

    def event_change(self):
        evt = self.event_list[self.d_event_id]
        if "emperor_hp_change" in evt and evt["emperor_hp_change"] is not None:
            self.data_emperor_hp_change = evt["emperor_hp_change"]
        else:
            self.data_emperor_hp_change = 0

        if "dynasty_hp_change" in evt and evt["dynasty_hp_change"] is not None:
            self.data_dynasty_hp_change = evt["dynasty_hp_change"]
        else:
            self.data_dynasty_hp_change = 0

