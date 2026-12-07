"""剿抚试点的 Qt 接线与年度续结边界；规则仍在 RebellionMixin。"""

from dynasty.rebel_decision_dialog import RebelDecisionDialog


class RebelDecisionUiMixin:
    def _refresh_rebel_decision_ui(self):
        pending = self.pending_rebel_decision is not None
        self.rebel_decision_btn.setVisible(pending)
        self.rebel_decision_btn.setEnabled(pending and self.ongame and not self.dynasty_die)
        self.rebel_decision_hint.setVisible(pending)
        if pending:
            self.rebel_decision_hint.setText(
                f"第 {self.year} 年待决：义军剿抚 · 本年未结，自动运行已暂停"
            )

    def _pause_for_rebel_decision(self):
        self.auto_run = False
        self.timer.stop()
        self.auto_run_btn.setText("自动运行（待决暂停）")
        self._refresh_rebel_decision_ui()
        self.statusBar().showMessage("义军剿抚待决：本年尚未结算，请处理题本；关闭不会代选。")
        self.show_rebel_decision_dialog()

    def _close_rebel_decision_dialog(self):
        dialog = getattr(self, "_rebel_decision_dialog", None)
        self._rebel_decision_dialog = None
        if dialog is not None:
            dialog.reject()
            dialog.deleteLater()

    def show_rebel_decision_dialog(self):
        pending = self.pending_rebel_decision
        if not pending or not self.ongame or self.dynasty_die:
            return
        current = getattr(self, "_rebel_decision_dialog", None)
        if current is not None:
            current.show()
            current.raise_()
            return
        rebel = next((r for r in self.active_rebels() if r.id == pending["rebel_id"]), None)
        if rebel is None:
            return
        dialog = RebelDecisionDialog(rebel, self.year, self)
        self._rebel_decision_dialog = dialog
        token = pending["id"]
        dialog.choiceMade.connect(
            lambda choice: self._apply_rebel_decision_from_ui(dialog, token, choice)
        )
        # 非模态 show：年度调用栈已经返回，不在同步年结中等待用户。
        dialog.show()

    def _apply_rebel_decision_from_ui(self, dialog, token, choice):
        if dialog is not getattr(self, "_rebel_decision_dialog", None):
            return False  # 读档/重开前的旧窗口不可批复新局题本。
        annual_history = self.dynasty_hp_history
        result = self.resolve_rebel_decision(token, choice)
        if result is None:
            self._close_rebel_decision_dialog()
            return False
        self._close_rebel_decision_dialog()
        self._refresh_rebel_decision_ui()
        resumed = self.resume_rebel_decision_year()
        if self.dynasty_hp_history is not annual_history or self.dynasty_die:
            return True  # 续结期间终局/重开，旧题本不能再刷新新局反馈。
        if not self.pending_rebel_decision:
            self.auto_run_btn.setText("自动运行")
            warning = self.statusBar().currentMessage()
            warning = " " + warning if warning.startswith("自动存档失败") else ""
            self.statusBar().showMessage(
                result["text"] + (" 本年已续结；自动运行保持暂停。" if resumed else " 已处理。")
                + warning,
                15000,
            )
        return True

    def resume_rebel_decision_year(self):
        """只恢复被挂起的本年一次；多支义军按原列表顺序继续。"""
        if (self.annual_rebellion_year != self.year or self.pending_rebel_decision
                or not self.ongame or self.dynasty_die):
            return False
        annual_history = self.dynasty_hp_history
        self.gamemin_rebellion()
        if self.dynasty_hp_history is not annual_history:
            return False
        if self.pending_rebel_decision:
            self._pause_for_rebel_decision()
            return False
        self.annual_rebellion_year = None
        if not self.ongame or self.dynasty_die:
            self.update_ui()
            return False
        self._complete_annual_after_rebellion(annual_history)
        return True

    def _on_rebel_decision_loaded(self):
        self._close_rebel_decision_dialog()
        self._refresh_rebel_decision_ui()
        if self.pending_rebel_decision:
            self._pause_for_rebel_decision()
