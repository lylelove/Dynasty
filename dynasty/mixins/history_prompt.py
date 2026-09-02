# -*- coding: utf-8 -*-
"""根据整局模拟结果，一键生成「让 AI 撰写完整国史」的提示词。"""


class HistoryPromptMixin:
    """汇总本局朝代、历代帝王、纪事与国运轨迹，拼装成可复制的国史写作提示词。"""

    # 每位皇帝编年保留的「关键节点」上限（改元与硬事件优先）
    _PROMPT_EVENTS_PER_REIGN = 8
    # 帝数超过此值时，中间诸帝纪事再压缩
    _PROMPT_FULL_DETAIL_EMP_MAX = 15
    # 宗藩世家小节最多列出的封国数
    _PROMPT_FIEFS_MAX = 10
    # 单个封国最多列出的历代国主数（超出则首尾节略）
    _PROMPT_FIEF_HOLDERS_MAX = 8
    # 宰辅小节最多列出的历任首辅数（超出则中段节略）
    _PROMPT_SHOUFU_MAX = 12

    def _describe_emperor_kinship(self, prev_emp, cur_emp):
        """描述当代皇帝与上一代皇帝的父系亲属关系，供国史行文交代世系承继。"""
        if prev_emp is None:
            return "开国之君，肇基立业"
        prev_p = self.get_person_by_id(prev_emp.get("pid")) if prev_emp.get("pid") else None
        cur_p = self.get_person_by_id(cur_emp.get("pid")) if cur_emp.get("pid") else None
        if prev_p is None or cur_p is None:
            return "承继前代（世系不详）"
        relation = self.describe_kinship(cur_p, prev_p)
        return f"为前代（{self._emp_display_name(prev_emp)}）之{relation}"

    def _ability_label(self, ab):
        """治国手腕改为定性措辞；数值钳制在 1–9。"""
        try:
            n = int(ab)
        except (TypeError, ValueError):
            n = 5
        n = max(1, min(9, n))
        if n >= 8:
            return "明察"
        if n >= 6:
            return "干练"
        if n >= 4:
            return "中人"
        return "昏庸"

    def _format_child_title(self, child):
        """子嗣封号：嗣位者标「嗣位，是为某宗」，其余用谥号/封号。

        返回值会被外层再包一层括号（见 _format_emperor_children），故此处内部
        不再自带括号，避免出现「（嗣位（是为某宗））」式嵌套。
        """
        if child.miaohao:
            return f"嗣位，是为{child.miaohao}"
        if child.shihao:
            return child.shihao
        if child.title and child.title not in ("", "皇帝"):
            return child.title
        if child.has_title and child.title_name:
            return self.format_enfeoffed_title(child.title_name, child.title_rank)
        if child.title_name:
            return self.format_enfeoffed_title(child.title_name, child.title_rank)
        if child.title == "太子" or child.is_heir:
            return child.title or "太子"
        return "无封"

    def _format_emperor_children(self, emp):
        """汇总某帝男系子嗣及各自封号，供国史本纪交代皇子分封。"""
        person = self.get_person_by_id(emp.get("pid")) if emp.get("pid") else None
        if person is None or not person.children:
            return "无"
        parts = []
        for cid in person.children:
            child = self.get_person_by_id(cid)
            if child is None or child.gender != "M":
                continue
            title = self._format_child_title(child)
            parts.append(f"{child.name}（{title}）")
        return "、".join(parts) if parts else "无"

    def _founder_name(self):
        """开局姓名：优先开局快照，其次 listjson 首帝，避免用末帝当前名。"""
        name = getattr(self, "founder_name", None) or ""
        if name:
            return name
        if self.listjson:
            return self.listjson[0].get("name") or "（未知）"
        return self.emperor or "（未知）"

    def _founder_nianhao(self):
        nh = getattr(self, "founder_nianhao", None) or ""
        if nh:
            return nh
        if self.listjson:
            hist = self.listjson[0].get("nianhao_history") or []
            if hist:
                return hist[0].get("nianhao") or "（未知）"
            summary = self.listjson[0].get("nianhao") or ""
            if summary:
                # 「贞观3年、延平23年」→ 取首段年号名
                first = summary.split("、")[0]
                for i, ch in enumerate(first):
                    if ch.isdigit():
                        return first[:i] or first
                return first.replace("年", "") or "（未知）"
        return self.yearNumber or "（未知）"

    def _emp_display_name(self, emp):
        """本纪与国运统一用「庙号·姓名」或姓名。"""
        name = emp.get("name") or ""
        miaohao = emp.get("miaohao") or ""
        if miaohao and miaohao not in ("（无庙号）",):
            return f"{miaohao}·{name}" if name else miaohao
        return name or "（佚名）"

    def _reign_fortune_line(self, emp):
        """国运起峰谷终，一律整数（用途说明统一放在写作约束里，不逐行重复）。"""
        def _i(key, alt=None):
            v = emp.get(key)
            if v is None and alt is not None:
                v = alt
            try:
                return int(round(float(v)))
            except (TypeError, ValueError):
                return None

        start = _i("dynasty_hp_start")
        end = _i("dynasty_hp_end")
        peak = _i("dynasty_hp_peak", start)
        trough = _i("dynasty_hp_trough", end)
        if start is None and end is None:
            return None
        start = start if start is not None else 0
        end = end if end is not None else 0
        peak = peak if peak is not None else max(start, end)
        trough = trough if trough is not None else min(start, end)
        return f"国运 {start}→峰{peak}/谷{trough}→终{end}"

    def _is_gaiyuan_event(self, text):
        return bool(text) and ("改元" in text)

    def _compress_reign_events(self, events, limit=None):
        """
        同一帝在位期间的事件压缩：
        - 改元全文保留；
        - 同文案合并为「……（凡 N 见）」；
        - 总数截断至 limit，优先改元与首次出现的异类事件。
        """
        limit = limit if limit is not None else self._PROMPT_EVENTS_PER_REIGN
        if not events:
            return []

        # 保持时间顺序，合并相同 event 文案
        ordered = []  # [{time, event, count, is_gaiyuan}]
        index_by_text = {}
        for ev in events:
            text = (ev.get("event") or "").strip()
            if not text or text == "今年无事发生。":
                continue
            time_str = ev.get("time") or ""
            if self._is_gaiyuan_event(text):
                ordered.append({
                    "time": time_str,
                    "event": text,
                    "count": 1,
                    "is_gaiyuan": True,
                })
                continue
            if text in index_by_text:
                ordered[index_by_text[text]]["count"] += 1
            else:
                index_by_text[text] = len(ordered)
                ordered.append({
                    "time": time_str,
                    "event": text,
                    "count": 1,
                    "is_gaiyuan": False,
                })

        if len(ordered) <= limit:
            selected = ordered
        else:
            # 先取全部改元，再按出现顺序补满
            gaiyuan = [x for x in ordered if x["is_gaiyuan"]]
            others = [x for x in ordered if not x["is_gaiyuan"]]
            remain = max(0, limit - len(gaiyuan))
            selected = gaiyuan + others[:remain]
            # 按原序重排
            sel_ids = {id(x) for x in selected}
            selected = [x for x in ordered if id(x) in sel_ids]

        lines = []
        dropped = max(0, len(ordered) - len(selected))
        for item in selected:
            text = item["event"]
            if item["count"] > 1 and not item["is_gaiyuan"]:
                text = f"{text.rstrip('。')}（凡 {item['count']} 见）。"
            prefix = item["time"] or ""
            lines.append(f"{prefix}：{text}" if prefix else text)

        if dropped > 0:
            lines.append(f"（其余同类事约 {dropped} 类从略，宜概括叙述。）")
        return lines

    def _events_for_emperor(self, emp):
        """按帝取编年：优先按事件记录的 emperor_id 匹配，旧档案退回尊号/姓名匹配。"""
        events = self.event_happened[1:] if len(self.event_happened) > 1 else []
        emp_id = emp.get("id")
        zunhao = (emp.get("zunhao") or "").strip()
        name = (emp.get("name") or "").strip()
        out = []
        for ev in events:
            text = ev.get("event") or ""
            if not text or text == "今年无事发生。":
                continue
            ev_emp_id = ev.get("emperor_id")
            if ev_emp_id is not None and emp_id is not None:
                if ev_emp_id == emp_id:
                    out.append(ev)
                continue
            label = (ev.get("emperor") or "").strip()
            if zunhao and label == zunhao:
                out.append(ev)
            elif not zunhao and name and label == name:
                out.append(ev)
        return out

    # —— 当今在位皇帝（局中导出时 listjson 尚无此帝）——

    def _has_reigning_emperor(self):
        """局中导出：王朝未亡且今上仍在位（未入 listjson）。"""
        return (
            not self.dynasty_die
            and bool(getattr(self, "ongame", False))
            and bool(self.emperor or self.current_emperor_pid)
        )

    def _current_emperor_as_emp(self):
        """把当今皇帝拼成与 listjson 条目同构的 dict，复用各格式化函数。"""
        return {
            "id": self.emperor_id,
            "pid": self.current_emperor_pid,
            "name": self.emperor,
            "zunhao": self.emperor_zunhao,
            "miaohao": "",
            "shihao": "",
        }

    def _current_reign_fortune_line(self):
        def _i(v):
            try:
                return int(round(float(v)))
            except (TypeError, ValueError):
                return None

        start = _i(getattr(self, "initial_dynasty_hp", None))
        now = _i(self.dynasty_hp)
        if start is None or now is None:
            return None
        peak = _i(getattr(self, "reign_peak_dynasty_hp", None))
        trough = _i(getattr(self, "reign_trough_dynasty_hp", None))
        peak = peak if peak is not None else max(start, now)
        trough = trough if trough is not None else min(start, now)
        return f"国运 {start}→峰{peak}/谷{trough}→今{now}"

    def _append_reigning_emperor_entry(self, lines):
        """帝系表末补「当今在位」一段。"""
        cur = self._current_emperor_as_emp()
        reign_years = self._reign_years()
        nianhao_summary = self.build_nianhao_summary(
            self.current_emperor_nianhao_history or []
        ) or (self.yearNumber or "（未知）")
        lines.append(f"当今在位　（尚未盖棺，无庙谥）　{self.emperor or '（未知）'}")
        prev_emp = self.listjson[-1] if self.listjson else None
        lines.append(f"　　与前代：{self._describe_emperor_kinship(prev_emp, cur)}")
        reign_desc = f"已在位约 {reign_years} 年" if reign_years >= 1 else "今岁甫即位"
        lines.append(
            f"　　年号：{nianhao_summary}　{reign_desc}　春秋 {self.emperor_age}　"
            f"材具：{self._ability_label(self.emperor_ab)}"
        )
        fortune = self._current_reign_fortune_line()
        if fortune:
            lines.append(f"　　{fortune}")
        lines.append(f"　　子嗣及封号：{self._format_emperor_children(cur)}")
        if self.emperor_zunhao:
            lines.append(f"　　（在位尊号：{self.emperor_zunhao}）")

    def _build_chronicle_section(self, lines):
        """编年要事：按 listjson 逐帝分段，压缩重复，并插入即位/驾崩/亡国；
        局中导出时末尾附当今皇帝已发生的纪事。"""
        lines.append("=" * 40)
        lines.append("【三、编年要事（已压缩，宜概括勿逐年照抄）】")

        emperors = list(self.listjson or [])
        n_emp = len(emperors)
        has_reigning = self._has_reigning_emperor()
        if not emperors and not has_reigning:
            lines.append("（本局尚无重大事件记录。）")
            return

        for gi, emp in enumerate(emperors):
            limit = self._PROMPT_EVENTS_PER_REIGN
            if n_emp > self._PROMPT_FULL_DETAIL_EMP_MAX:
                is_edge = gi < 2 or gi >= n_emp - 3
                if not is_edge:
                    limit = 3

            lines.append(f"—— {self._emp_display_name(emp)} ——")

            if gi == 0:
                lines.append("开国/即位：肇基立极，建元称制。")
            else:
                prev = emperors[gi - 1]
                kin = self._describe_emperor_kinship(prev, emp)
                lines.append(
                    f"即位：先帝崩，{emp.get('name', '')} 继统（{kin}）。"
                )

            reign_events = self._events_for_emperor(emp)
            compressed = self._compress_reign_events(reign_events, limit=limit)
            if compressed:
                for line in compressed:
                    lines.append(line)
            else:
                lines.append(
                    f"（在位约 {emp.get('jinian', 0)} 年，无重大随机纪事，宜据史评与国运虚写。）"
                )

            if gi == n_emp - 1 and self.dynasty_die:
                lines.append("亡国：国祚告终，帝运与俱尽。")
            elif gi < n_emp - 1 or has_reigning:
                lines.append(
                    f"崩：在位约 {emp.get('jinian', 0)} 年，"
                    f"庙号 {emp.get('miaohao') or '—'}，"
                    f"谥 {emp.get('shihao') or '—'}。"
                )

        if has_reigning:
            cur = self._current_emperor_as_emp()
            lines.append(f"—— 当今皇帝（{self.emperor or '（未知）'}）——")
            if emperors:
                kin = self._describe_emperor_kinship(emperors[-1], cur)
                lines.append(f"即位：先帝崩，{self.emperor or ''} 继统（{kin}）。")
            else:
                lines.append("开国/即位：肇基立极，建元称制。")
            reign_events = self._events_for_emperor(cur)
            compressed = self._compress_reign_events(reign_events)
            if compressed:
                for line in compressed:
                    lines.append(line)
            else:
                lines.append("（登基未久，尚无重大纪事。）")
            lines.append("（在位至今：此帝本纪写至当下即止，勿写其结局。）")

    def _build_fief_section(self, lines):
        """宗藩世家：王/郡王/国公级封国的承袭脉络，供「诸王世家」选用。"""
        collect = getattr(self, "collect_fiefs", None)
        if collect is None:
            return
        fiefs = [f for f in collect() if f.get("rank") in (1, 2)]
        if not fiefs:
            return

        lines.append("")
        lines.append("=" * 40)
        lines.append(
            "【四、宗藩世家（选用素材：可附「诸王世家」一节，亦可仅在各帝本纪中带出）】"
        )
        shown = fiefs[: self._PROMPT_FIEFS_MAX]
        for fief in shown:
            full_title = self.format_enfeoffed_title(fief["name"], fief["rank"])
            holders = fief.get("holders") or []
            labels = []
            for h in holders:
                label = h.name
                if h.shihao:
                    label += f"（谥 {h.shihao}）"
                labels.append(label)
            if len(labels) > self._PROMPT_FIEF_HOLDERS_MAX:
                head = labels[: self._PROMPT_FIEF_HOLDERS_MAX - 1]
                labels = head + ["……"] + [labels[-1]]
            chain = "、".join(labels) if labels else "（无考）"
            status = "已绝封" if fief.get("extinct") else "存续"
            lines.append(
                f"{full_title}（凡 {fief.get('total_count', len(holders))} 世，{status}）：{chain}"
            )
        if len(fiefs) > len(shown):
            lines.append(f"（其余 {len(fiefs) - len(shown)} 国从略。）")

    def _build_court_section(self, lines):
        """宰辅：历任首辅名录，供「宰辅列传」选用。"""
        history = getattr(self, "shoufu_history", None) or []
        if not history:
            return

        lines.append("")
        lines.append("=" * 40)
        lines.append(
            "【五、宰辅（选用素材：可附「宰辅列传」，亦可在各帝本纪中带出）】"
        )
        shown = list(history)
        if len(shown) > self._PROMPT_SHOUFU_MAX:
            head = shown[: self._PROMPT_SHOUFU_MAX - 3]
            dropped = len(shown) - self._PROMPT_SHOUFU_MAX
            shown = head + [None] + shown[-3:]
        else:
            dropped = 0
        for rec in shown:
            if rec is None:
                lines.append(f"（中间 {dropped} 任从略。）")
                continue
            m = self.get_minister_by_id(rec.get("mid"))
            if m is None:
                m = self.get_local_official_by_minister_id(rec.get("mid"))
            extras = []
            if m is not None and getattr(m, "quanchen", False):
                extras.append("主少国疑之际威权震主")
            if m is not None and getattr(m, "shihao", ""):
                extras.append(f"谥{m.shihao}")
            extra_txt = "，" + "，".join(extras) if extras else ""
            if rec.get("end_year") is None:
                years = max(0, self.year - rec.get("start_year", self.year))
                if self.dynasty_die:
                    lines.append(
                        f"首辅{rec['name']}（材具：{self._ability_label(rec.get('ability'))}，"
                        f"在任 {years} 年，国亡时犹在任{extra_txt}）"
                    )
                else:
                    lines.append(
                        f"当朝首辅{rec['name']}（材具：{self._ability_label(rec.get('ability'))}，"
                        f"在任 {years} 年——尚未盖棺，勿写其结局）"
                    )
            else:
                years = max(0, rec["end_year"] - rec.get("start_year", rec["end_year"]))
                exit_txt = rec.get("exit") or "去位"
                from dynasty.mixins.court import EXIT_LABELS
                exit_txt = EXIT_LABELS.get(exit_txt, exit_txt)
                if exit_txt == "罢黜":
                    exit_txt = "为新君所罢"
                lines.append(
                    f"首辅{rec['name']}（材具：{self._ability_label(rec.get('ability'))}，"
                    f"在任 {years} 年，{exit_txt}{extra_txt}）"
                )

        # 当朝六部九卿一句带出（供各帝本纪写朝政时随手取用）
        from dynasty.mixins.court import (
            JIUQING_EXTRA_POSTS, SIX_MINISTRIES, post_display,
        )
        bench = []
        for post in SIX_MINISTRIES + JIUQING_EXTRA_POSTS:
            m = self.get_post_holder(post)
            if m is not None:
                bench.append(f"{post_display(post)}{m.name}")
        if bench:
            lines.append("")
            lines.append("当朝六部九卿（本纪中可随文带出）：" + "、".join(bench))

        # 内廷：司礼监批红之权（中叶后寺人用事，可作权宦素材）
        from dynasty.mixins.eunuch import (
            EUNUCH_POSTS, POST_ZHANGYIN, POST_DONGCHANG, eunuch_post_display,
        )
        inner = []
        for post in EUNUCH_POSTS:
            e = self.get_eunuch_post_holder(post)
            if e is not None:
                conduct = (
                    "贪纵" if e.merit <= -2 else ("谨恪" if e.merit >= 2 else "平常")
                )
                inner.append(f"{eunuch_post_display(post)}{e.name}（{conduct}）")
        if inner:
            lines.append("内廷司礼监（掌批红，寺人勿使预政为佳）：" + "、".join(inner))
        # 已故权宦（供「佞幸列传」取材）
        fallen_quanhuan = [
            e for e in getattr(self, "eunuchs", [])
            if not e.is_alive and getattr(e, "quanhuan", False)
        ]
        if fallen_quanhuan:
            names = "、".join(e.name for e in fallen_quanhuan[-5:])
            lines.append(f"历朝权宦（可作佞幸传素材）：{names}。")

    def _build_local_gov_section(self, lines):
        """地方治理：总督与两京一十三省现任巡抚藩臬省会守臣的治绩简表，
        及列郡循吏、历届巡抚政声著者，供「循吏列传」选用。"""
        from dynasty.mixins.local_gov import (
            PROVINCES, REGIONS, ZONGDU_AREAS, POST_ZONGDU, POST_XUNFU,
            POST_BUZHENGSHI, POST_ANCHASHI, REGION_FU, REGION_SEAT,
            fu_post, post_with_seat,
        )
        history = getattr(self, "local_post_history", None) or {}
        if not history:
            return

        lines.append("")
        lines.append("=" * 40)
        lines.append(
            "【六、地方治理（选用素材：可附「循吏列传」，亦可散入各帝本纪）】"
        )

        # 各总督辖区（跨省军务，例兼都宪衔）
        for area in ZONGDU_AREAS:
            zd = self.get_post_official(area, POST_ZONGDU, 0)
            if zd is None:
                lines.append(f"　总督{area}军务：（虚位，边备无统）")
                continue
            tenure = max(0, self.year - zd.post_since_year)
            merit_txt = (
                "边备修举" if zd.merit >= 3
                else ("师老无功" if zd.merit <= -2 else "中平")
            )
            lines.append(
                f"　总督{area}军务{zd.name}（兼右副都御史，材具："
                f"{self._ability_label(zd.ability)}，任 {tenure} 年，{merit_txt}）"
            )

        # 两京一十三省现任巡抚 / 藩臬（两京直隶不设藩臬）/ 省会守臣；
        # 列郡知府百三十余员不逐员开列，政声著者另辑于后
        for region in REGIONS:
            xunfu = self.get_post_official(region, POST_XUNFU, 0)
            parts = []
            if xunfu is not None:
                tenure = max(0, self.year - xunfu.post_since_year)
                merit_txt = (
                    "治绩优著" if xunfu.merit >= 3
                    else ("治绩平平" if xunfu.merit > -2 else "为政贪苛")
                )
                parts.append(
                    f"巡抚{xunfu.name}（材具：{self._ability_label(xunfu.ability)}，"
                    f"在任 {tenure} 年，{merit_txt}）"
                )
            else:
                parts.append("巡抚（虚位）")
            if region in PROVINCES:
                for post in (POST_BUZHENGSHI, POST_ANCHASHI):
                    o = self.get_post_official(region, post, 0)
                    if o is not None:
                        tenure = max(0, self.year - o.post_since_year)
                        parts.append(
                            f"{post}{o.name}（{self._ability_label(o.ability)}，任 {tenure} 年）"
                        )
            seat_fu = REGION_SEAT[region]
            z = self.get_post_official(region, fu_post(seat_fu), seat_fu)
            if z is not None:
                tenure = max(0, self.year - z.post_since_year)
                parts.append(
                    f"{post_with_seat(fu_post(seat_fu), seat_fu)}{z.name}"
                    f"（{self._ability_label(z.ability)}，任 {tenure} 年）"
                )
            lines.append(
                f"　{region}（领{len(REGION_FU[region])}府）：{'，'.join(parts)}"
            )

        # 列郡循吏：材具上乘、任满三年且政绩著闻的现任守臣，择尤者八人
        virtuous = []
        for region in REGIONS:
            for fu in REGION_FU[region]:
                o = self.get_post_official(region, fu_post(fu), fu)
                if o is None or o.ability < 7 or o.merit < 3:
                    continue
                if self.year - o.post_since_year < 3:
                    continue
                virtuous.append((o.merit, region, fu, o))
        virtuous.sort(key=lambda x: -x[0])
        if virtuous:
            lines.append("")
            lines.append("列郡循吏著声者（可作循吏列传素材）：")
            for merit, region, fu, o in virtuous[:8]:
                tenure = max(0, self.year - o.post_since_year)
                lines.append(
                    f"　{region}{post_with_seat(o.post, fu)}{o.name}"
                    f"（材具：{self._ability_label(o.ability)}，任 {tenure} 年，"
                    f"政绩累至 +{merit}）"
                )

        # 历届巡抚中治绩显著者（供「循吏列传」取材）
        notable = []
        for (prov, post, _idx), recs in history.items():
            if post != POST_XUNFU:
                continue
            for rec in recs:
                if not rec.get("exit"):
                    continue
                years = max(0, (rec.get("end_year") or self.year) - rec.get("start_year", 0))
                if years >= 5 and rec.get("ability", 5) >= 6:
                    notable.append((rec.get("start_year") or 0, prov, rec))
        notable.sort(key=lambda x: -x[0])
        if notable:
            lines.append("")
            lines.append("历届巡抚政声较著者（可作循吏列传素材）：")
            shown = notable[:8]
            for _, prov, rec in shown:
                years = max(0, (rec.get("end_year") or self.year) - rec.get("start_year", 0))
                exit_txt = rec.get("exit") or "在任"
                from dynasty.mixins.local_gov import LOCAL_EXIT_LABELS
                exit_txt = LOCAL_EXIT_LABELS.get(exit_txt, exit_txt)
                lines.append(
                    f"　{prov}巡抚{rec['name']}（在任 {years} 年，{exit_txt}，"
                    f"材具：{self._ability_label(rec.get('ability'))}）"
                )

    def _build_military_section(self, lines):
        """武臣：五军都督（左都督/同知/佥事）、九边总兵、各省都司、
        京营提督、南京守备与锦衣卫缇帅/镇抚使的将略军功，
        供「武臣列传」选用。"""
        from dynasty.mixins.military import (
            BORDER_STATIONS, DUDU_COURTS, DUZHUI_PROVINCES, JINYIWEI_STATION,
            JINGYING_STATION, NANJING_STATION,
            POST_ZONGBING, POST_ZUODUDU, POST_DUDUTONGZHI, POST_DUDUQIANSHI,
            POST_DUZHIHUISHI, POST_JINYIWEI, POST_ZHENFUSHI,
            POST_TIDU_JINGYING, POST_SHOUBEI,
            MILITARY_EXIT_LABELS, military_post_display,
        )
        if not getattr(self, "military_posts", None):
            return

        lines.append("")
        lines.append("=" * 40)
        lines.append(
            "【七、武臣（选用素材：可附「武臣列传」，亦可散入各帝本纪边事之中）】"
        )

        # 现任都督与同知、佥事
        for court in DUDU_COURTS:
            for post in (POST_ZUODUDU, POST_DUDUTONGZHI, POST_DUDUQIANSHI):
                w = self.get_military_post_official(court, post, 0)
                if w is None:
                    lines.append(f"　{military_post_display(court, post)}：（虚位）")
                    continue
                tenure = max(0, self.year - w.post_since_year)
                lines.append(
                    f"　{military_post_display(court, post)}{w.name}"
                    f"（将略：{self._ability_label(w.ability)}，任 {tenure} 年，"
                    f"军功{'累著' if w.merit >= 3 else ('平平' if w.merit > -2 else '不振')}）"
                )
        # 京营提督与南京守备（京畿与留都）
        for station, post in (
            (JINGYING_STATION, POST_TIDU_JINGYING),
            (NANJING_STATION, POST_SHOUBEI),
        ):
            w = self.get_military_post_official(station, post, 0)
            if w is None:
                lines.append(f"　{military_post_display(station, post)}：（虚位）")
            else:
                tenure = max(0, self.year - w.post_since_year)
                lines.append(
                    f"　{military_post_display(station, post)}{w.name}"
                    f"（将略：{self._ability_label(w.ability)}，任 {tenure} 年，"
                    f"军功{'累著' if w.merit >= 3 else ('平平' if w.merit > -2 else '不振')}）"
                )
        # 各边总兵
        for station in BORDER_STATIONS:
            w = self.get_military_post_official(station, POST_ZONGBING, 0)
            if w is None:
                lines.append(f"　{station}总兵：（虚位，虏骑窥边）")
                continue
            tenure = max(0, self.year - w.post_since_year)
            lines.append(
                f"　{station}总兵{w.name}（将略：{self._ability_label(w.ability)}，"
                f"镇守 {tenure} 年，军功{'累著' if w.merit >= 3 else ('平平' if w.merit > -2 else '不振')}）"
            )
        # 各省都指挥使（一省军政，概括一行）
        duzhui = []
        for prov in DUZHUI_PROVINCES:
            w = self.get_military_post_official(prov, POST_DUZHIHUISHI, 0)
            duzhui.append(
                f"{prov}{w.name}" if w is not None else f"{prov}（虚位）"
            )
        if duzhui:
            lines.append("　各省都指挥使（掌卫所军政）：" + "、".join(duzhui))
        # 锦衣卫缇帅与镇抚使（诏狱亲军）
        for post in (POST_JINYIWEI, POST_ZHENFUSHI):
            jw = self.get_military_post_official(JINYIWEI_STATION, post, 0)
            if jw is None:
                lines.append(f"　{military_post_display(JINYIWEI_STATION, post)}：（虚位，缉事无人）")
            else:
                tenure = max(0, self.year - jw.post_since_year)
                conduct = (
                    "缉奸有功" if jw.merit >= 2
                    else ("办事平平" if jw.merit > -2 else "罗织苛察")
                )
                lines.append(
                    f"　{military_post_display(JINYIWEI_STATION, post)}{jw.name}（将略：{self._ability_label(jw.ability)}，"
                    f"任 {tenure} 年，{conduct}）"
                )

        # 殉国与名将（供「武臣列传」取材）
        notable = []
        history = getattr(self, "military_post_history", None) or {}
        for key, recs in history.items():
            for rec in recs or []:
                exit_code = rec.get("exit") or ""
                if exit_code not in ("战殁",) and not (
                    rec.get("ability", 5) >= 7 and exit_code
                ):
                    continue
                notable.append((rec.get("start_year") or 0, key, rec))
        notable.sort(key=lambda x: -x[0])
        if notable:
            lines.append("")
            lines.append("武臣之尤著者（可作武臣列传素材）：")
            for _, key, rec in notable[:8]:
                station, post, _ = key
                exit_txt = MILITARY_EXIT_LABELS.get(rec.get("exit") or "", "") or "在任"
                person = self.resolve_official_anywhere(rec.get("mid"))
                shi_txt = f"，谥{person.shihao}" if (
                    person is not None and not person.is_alive and person.shihao
                ) else ""
                lines.append(
                    f"　{military_post_display(station, post)}{rec['name']}"
                    f"（{exit_txt}{shi_txt}，将略：{self._ability_label(rec.get('ability'))}）"
                )

    def _build_exam_section(self, lines):
        """科举：历科科份、主考、状元与取士之数，
        供各帝本纪叙「开科取士」「科场案」之事取用。"""
        sessions = getattr(self, "exam_sessions", None) or []
        if not sessions:
            return

        lines.append("")
        lines.append("=" * 40)
        lines.append(
            "【八、科举（选用素材：开科取士可随文带出，状元名士可立小传）】"
        )
        shown = list(sessions)
        dropped = 0
        max_shown = 60
        if len(shown) > max_shown:
            head = shown[: max_shown - 4]
            dropped = len(shown) - max_shown
            shown = head + [None] + shown[-4:]
        for sess in shown:
            if sess is None:
                lines.append(f"（中间 {dropped} 科从略。）")
                continue
            note = sess.get("note") or ""
            note_txt = f"，{note}" if note else ""
            lines.append(
                f"　{sess['label']}（{sess['time']}）：{sess['chief_txt']}知贡举，"
                f"状元{sess['zhuangyuan']}，取士{sess['total']}人{note_txt}。"
            )
        # 登科进士之尤著者：科名才学俱高而入仕者（可作士林小传素材）
        from dynasty.models import SCHOLAR_STATUS_APPOINTED
        notable = []
        for s in getattr(self, "scholars", []):
            if s.status != SCHOLAR_STATUS_APPOINTED:
                continue
            if s.rank <= 3 or s.ability >= 9:
                person = self.resolve_official_anywhere(s.id)
                if person is not None and person.id != s.id:
                    notable.append((s, person))
        notable.sort(key=lambda sp: sp[0].exam_year)
        if notable:
            lines.append("")
            lines.append("科第名臣之尤著者（可随文带出）：")
            for s, person in notable[-8:]:
                post_txt = getattr(person, "post", "")
                prov = getattr(person, "province", "")
                from dynasty.mixins.exam import scholar_rank_display
                seat = f"{prov}{post_txt}" if prov else post_txt
                lines.append(
                    f"　{s.name}（{scholar_rank_display(s)}，才学："
                    f"{self._ability_label(s.ability)}，今{seat}）"
                )

    def _build_party_section(self, lines):
        """朋党：各党兴起、党魁势力与党争始末，供「党锢/朋党列传」选用。"""
        parties = list(getattr(self, "parties", None) or [])
        if not parties:
            return

        lines.append("")
        lines.append("=" * 40)
        lines.append(
            "【九、朋党（选用素材：党争可作列传，亦可散入各帝本纪朝政之中）】"
        )
        # 现存党概览（已散者后列、择要言之）
        active = [p for p in parties if not p.disbanded]
        fallen = [p for p in parties if p.disbanded]
        for p in active:
            members = self.party_members(p.id, active_only=True) if hasattr(self, "party_members") else []
            leader = self.resolve_official_anywhere(p.leader_id)
            post_txt = ""
            if leader is not None and hasattr(leader, "province"):
                from dynasty.mixins.local_gov import local_official_title
                post_txt = local_official_title(leader)
            elif leader is not None:
                from dynasty.mixins.court import post_display
                post_txt = post_display(getattr(leader, "post", ""))
            head = f"{post_txt}{leader.name}" if leader is not None else "（党魁虚悬）"
            lines.append(
                f"「{p.name}」{self.format_year_era(p.founded_year)}起于"
                f"{p.founder_name}（{p.style}）：党魁{head}，"
                f"在职党羽 {len(members)} 人，声势{'方张' if p.power >= 120 else ('尚可' if p.power >= 50 else '已衰')}。"
            )
        if fallen:
            notes = []
            for p in fallen[-6:]:
                fate = (
                    f"{self.format_year_era(p.disbanded_year)}散"
                    if p.disbanded_year is not None else "已散"
                )
                notes.append(f"「{p.name}」{fate}")
            lines.append("（前朝旧党：" + "、".join(notes) + "。）")

        # 党争始末之大者（立党/党狱/清算等要纪事，取末 12 条）
        notable = [
            ev for ev in (getattr(self, "party_events", None) or [])
            if ev.get("event") and (
                "立" in ev["event"] or "狱" in ev["event"]
                or "尽逐" in ev["event"] or "削籍" in ev["event"]
                or "朋比" in ev["event"] or "朋党之渐" in ev["event"]
            )
        ]
        if notable:
            lines.append("党争要事（可随文带出）：")
            for ev in notable[-12:]:
                lines.append(f"　{ev.get('time', '')}：{ev['event']}")

    def _phase_summary(self):
        """根据历代终局国运粗描全朝阶段。"""
        if not self.listjson:
            return ""
        ends = []
        for emp in self.listjson:
            try:
                ends.append(int(round(float(emp.get("dynasty_hp_end", 0)))))
            except (TypeError, ValueError):
                ends.append(0)
        if not ends:
            return ""
        parts = []
        if ends[0] >= 70:
            parts.append("开国强盛")
        elif ends[0] >= 40:
            parts.append("开国粗定")
        else:
            parts.append("开国艰难")
        mid = ends[len(ends) // 2] if len(ends) > 2 else ends[-1]
        if len(ends) > 2:
            peak = max(ends)
            if peak >= 80 and mid < peak - 20:
                parts.append("中叶转衰")
            elif peak >= 75:
                parts.append("中叶尚可")
            else:
                parts.append("中叶不振")
        if self.dynasty_die or ends[-1] <= 0:
            parts.append("末世倾覆")
        elif ends[-1] < 30:
            parts.append("末造危急")
        else:
            parts.append("国祚未绝")
        return " → ".join(parts)

    def _fall_reason_text(self):
        """亡国缘由文案（dynasty_logic._dynasty_collapse 所记之口径）。"""
        return {
            "天命": "国势倾颓，纲纪日坏，卒至天命讫尽",
            "绝嗣": "宗庙无主，大统遂绝",
            "民变": "流贼破京，社稷倾覆",
            "边衅": "胡骑破关，神州陆沉",
        }.get(self.dynasty_fall_reason or "", "国势倾颓，天命讫尽")

    def _build_crisis_section(self, lines):
        """【十、流寇与边患】：义军始末与草原兴衰，供「流贼/北虏列传」取材。"""
        rebels = getattr(self, "rebels", None) or []
        steppe_khan = getattr(self, "steppe_khan", "")
        steppe_strength = getattr(self, "steppe_strength", 0.0)
        wokou = getattr(self, "wokou_active", False)
        if not rebels and not steppe_khan and not wokou:
            return
        lines.append("")
        lines.append("=" * 40)
        lines.append(
            "【十、流寇与边患（选用素材：可附「流贼传」「北虏始末」，亦可散入诸帝本纪）】"
        )
        if rebels:
            for r in rebels[:12]:
                rise = self.format_year_era(r.rise_year)
                if r.status == "猖獗":
                    end_txt = "至今未平"
                else:
                    end = self.format_year_era(r.end_year) if r.end_year is not None else "（不详）"
                    end_txt = f"{end}{r.status}"
                lines.append(
                    f"{rise}，{r.region}乱起：渠帅{r.leader_name}"
                    f"（{r.origin_note}），号「{r.banner}」——{end_txt}。"
                )
            if len(rebels) > 12:
                lines.append(f"（余 {len(rebels) - 12} 股从略）")
        if steppe_khan:
            lines.append(
                f"塞外：{steppe_khan}并吞诸部、自立为可汗，控弦之士数十万，"
                f"终岁入犯（兵势约 {steppe_strength:.0f}）。"
            )
        elif steppe_strength >= 40:
            lines.append("塞外：诸部离散，然边警时闻，互市时开时绝。")
        if wokou:
            lines.append("海上：倭寇连樯犯沿海诸郡，海道梗塞。")

    def _build_constraints(self, lines, n_emp, has_reigning):
        lines.append("【写作约束】")
        lines.append(
            "1. 硬事实不可改：帝系顺序、姓名、与前代关系、庙号谥号、年号、"
            "在位长短、享年、子嗣（含嗣位者）、终局存亡。"
        )
        lines.append(
            "2. 软演绎允许：性格、诏令细节、战场与宫廷情节——"
            "朝臣以【五、宰辅】所列首辅为准，可另虚构中下层官吏；"
            "科举状元名士可以【八、科举】所列为据；"
            "党争恩怨可以【九、朋党】所列为据；"
            "须与各帝「史评」及国运盛衰方向一致。"
        )
        lines.append(
            "3. 编年已压缩：同类事勿逐年照抄，宜概括；改元、即位、崩殂、亡国须写清；"
            "改元事件所附缘由（灾异、祥瑞、武功等）须在正文中呼应。"
        )
        lines.append(
            "4. 称谓与文风：已故帝可用庙号（如「太宗」），叙其在位时事用姓名或「帝」；"
            "文言或浅近文言，庄重典雅。"
        )
        lines.append(
            "5. 语言与纪年：只用年号纪年，不得出现公元、世纪等现代纪年；"
            "正文不得出现「国运」「数据」「模拟」「史评」等系统词，"
            "亦不得夹杂现代口语或解释性括号。"
            "帝系表所附国运数字（满值100）仅供把握兴衰节奏，正文勿写任何数值。"
        )
        if n_emp <= 8:
            lines.append("6. 篇幅：可写完整本纪，每帝约四百至八百字。")
        elif n_emp <= 15:
            lines.append(
                "6. 篇幅：开国与末数帝从详，中间可略；全篇宜控制在可诵读长度。"
            )
        else:
            lines.append(
                "6. 篇幅：详开国、极盛/中兴与末三帝，中间诸帝「略曰」数语带过即可；"
                "若单次输出将尽，可在段落完结处以「（未完，俟续）」收束，待续写之令。"
            )
        if has_reigning:
            lines.append(
                "7. 当今皇帝尚未盖棺：其本纪写至当下即止，"
                "不得虚构其结局、庙号、谥号或身后事。"
            )

    def build_history_prompt(self):
        """将当前模拟状态整理成一段结构化的中文提示词。"""
        lines = []
        n_emp = len(self.listjson or [])
        has_reigning = self._has_reigning_emperor()

        lines.append("你是一位精通中国古代正史（如《二十四史》）笔法的史学家。")
        lines.append(
            "下面是一段【架空】王朝模拟数据。即使朝代名与真史重合，"
            "亦须严格按下列世系与结局书写，不得并入真实历史人物事迹。"
        )
        lines.append("")
        self._build_constraints(lines, n_emp, has_reigning)
        lines.append("")

        # —— 一、概况 ——
        lines.append("=" * 40)
        lines.append("【一、王朝概况】")
        lines.append(f"朝代：{self.dynasty or '（未命名）'}")
        lines.append(f"开国皇帝：{self._founder_name()}")
        lines.append(f"开国年号：{self._founder_nianhao()}")
        if self.zibei_poem:
            lines.append(
                f"字辈排行：{self.zibei_poem}"
                "（同辈宗室名讳共用其中一字，行文述及诸皇子时可据此体现辈分）"
            )
        else:
            lines.append("字辈排行：（无）")
        if has_reigning:
            lines.append(f"传世帝王：已盖棺 {n_emp} 位，另有当今皇帝在位")
        else:
            lines.append(f"传世帝王：{n_emp} 位")
        lines.append(f"国祚：约 {self.dynasty_age} 年")
        phase = self._phase_summary()
        if phase:
            lines.append(f"盛衰阶段：{phase}")
        if self.dynasty_die:
            lines.append(f"天下大势（终局）：{self.dynasty_st or '（未知）'}")
            fall = self._fall_reason_text()
            lines.append(f"亡国缘由：{fall}")
            lines.append("结局：王朝已亡，国祚终结。")
        else:
            lines.append(f"天下大势（当下）：{self.dynasty_st or '（未知）'}")
            lines.append("结局：王朝尚存，国史写至当下即可，勿写此后之事。")

        # —— 二、帝系本纪表（含国运）——
        lines.append("")
        lines.append("=" * 40)
        lines.append("【二、帝系本纪表】")
        if not self.listjson and not has_reigning:
            lines.append("（尚无已盖棺定论的帝王，请以开国皇帝的视角起笔。）")
        else:
            prev_emp = None
            for emp in self.listjson or []:
                miaohao = emp.get("miaohao") or "（无庙号）"
                shihao = emp.get("shihao") or "（无谥号）"
                nianhao = emp.get("nianhao") or "（无年号）"
                lines.append(
                    f"第 {emp.get('id')} 帝　{miaohao}　{shihao}　"
                    f"{emp.get('name', '')}"
                )
                lines.append(
                    f"　　与前代：{self._describe_emperor_kinship(prev_emp, emp)}"
                )
                empress = emp.get("empress")
                if empress:
                    lines.append(f"　　皇后：{empress}")
                lines.append(
                    f"　　年号：{nianhao}　在位约 {emp.get('jinian', 0)} 年　"
                    f"享年 {emp.get('age', 0)}　材具：{self._ability_label(emp.get('ab'))}"
                )
                fortune = self._reign_fortune_line(emp)
                if fortune:
                    lines.append(f"　　{fortune}")
                lines.append(f"　　子嗣及封号：{self._format_emperor_children(emp)}")
                verdict = emp.get("verdict")
                if verdict:
                    lines.append(f"　　史评：{verdict}")
                # 尊号降权：仅作附录，避免与谥号混淆
                zunhao = emp.get("zunhao")
                if zunhao:
                    lines.append(f"　　（在位尊号：{zunhao}）")
                prev_emp = emp
            if has_reigning:
                self._append_reigning_emperor_entry(lines)

        # —— 三、编年 ——
        lines.append("")
        self._build_chronicle_section(lines)

        # —— 四、宗藩（选用素材）——
        self._build_fief_section(lines)

        # —— 五、宰辅（选用素材）——
        self._build_court_section(lines)

        # —— 六、地方治理（选用素材）——
        self._build_local_gov_section(lines)

        # —— 七、武臣（选用素材）——
        self._build_military_section(lines)

        # —— 八、科举（选用素材）——
        self._build_exam_section(lines)

        # —— 九、朋党（选用素材）——
        self._build_party_section(lines)

        # —— 十、流寇与边患（选用素材）——
        self._build_crisis_section(lines)

        # —— 收束：输出要求 ——
        lines.append("")
        lines.append("=" * 40)
        lines.append("【输出要求】")
        lines.append(
            "请直接开始写作，勿复述本提示词、勿提问、勿加任何说明性开场白。全书结构："
        )
        lines.append("1. 自拟书名（如《周书》《大燕史略》），先作一段「序」，概述得国之由与一代兴亡大势；")
        lines.append("2. 依帝系表顺序，每帝一节「××本纪」，按编年要事叙述兴替；")
        if has_reigning:
            lines.append("3. 末节为当今皇帝，写至当下收笔，不作总评盖棺之论。")
        else:
            lines.append("3. 末附「史臣曰」，总评一代得失。")

        return "\n".join(lines)
