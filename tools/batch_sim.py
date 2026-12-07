# -*- coding: utf-8 -*-
"""批量模拟回归工具：无头跑 N 局，输出国祚分布与系统健康度统计。

用法：
    python tools/batch_sim.py                 # 默认 20 局
    python tools/batch_sim.py --games 50 --seed 42
    python tools/batch_sim.py --games 30 --csv results.csv

用途：调整任何数值系数（生育率/宗禄/四维/党争……）后批量跑局，
对比国祚分布、四种死法占比、宗禄占比峰值等，替代开 UI 挂机目测。
"""
import argparse
import csv
import os
import random
import statistics
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication  # noqa: E402
from main import DynastyApp  # noqa: E402


def run_one_game(window, max_years):
    """跑完一局，返回该局统计字典。"""
    window.gamemin_dynasty_new()
    # 随机开一局（国号/帝名/年号走随机，字辈取默认）
    window.dynasty_change_name()
    window.emperor_change_name()
    window.yearNumber_change_name()
    window.start_game_from_ui()

    min_treasury = window.treasury
    max_stipend_ratio = 0.0
    max_rebels = 0
    max_steppe = window.steppe_strength
    while window.ongame and window.year < max_years:
        window.gamemin()
        min_treasury = min(min_treasury, window.treasury)
        max_stipend_ratio = max(max_stipend_ratio, getattr(window, "_clan_stipend_ratio", 0.0))
        max_rebels = max(max_rebels, len(window.active_rebels()))
        max_steppe = max(max_steppe, window.steppe_strength)

    return {
        "duration": window.year,
        "ended": window.dynasty_die,
        "fall_reason": window.dynasty_fall_reason or "未亡",
        "emperors": len(window.listjson),
        "people_total": len(window.people),
        "females": sum(1 for p in window.people if p.gender == "F"),
        "princesses": sum(
            1 for p in window.people if p.gender == "F" and p.female_rank >= 1),
        "heqin": 1 if window.steppe_heqin_year else 0,
        "clan_regent_ever": 1 if window.clan_regent_pid or any(
            e.get("subject_role") in ("亲王", "藩王") for e in window.event_happened
        ) else 0,
        "min_treasury": round(min_treasury, 1),
        "max_stipend_ratio": round(max_stipend_ratio, 3),
        "max_rebels": max_rebels,
        "max_steppe": round(max_steppe, 1),
        "final_minli": round(window.get_dim("民力"), 1),
        "final_lizhi": round(window.get_dim("吏治"), 1),
        "final_junbei": round(window.get_dim("军备"), 1),
        "final_caifu": round(window.get_dim("财赋"), 1),
        "ministers": len(window.ministers),
        "parties": len(window.parties),
        "sessions": len(window.exam_sessions),
    }


def main():
    parser = argparse.ArgumentParser(description="批量模拟回归工具")
    parser.add_argument("--games", type=int, default=20, help="跑局数（默认 20）")
    parser.add_argument("--seed", type=int, default=None, help="随机种子（复现用）")
    parser.add_argument("--max-years", type=int, default=600, help="单局年数上限")
    parser.add_argument("--csv", type=str, default=None, help="逐局明细输出 CSV 路径")
    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)

    app = QApplication(sys.argv)
    window = DynastyApp()
    window.show_end_game_dialog = lambda: None
    window.show_founding_prologue = lambda: None

    rows = [run_one_game(window, args.max_years) for _ in range(args.games)]

    durations = [r["duration"] for r in rows]
    ended = sum(1 for r in rows if r["ended"])
    reasons = {}
    for r in rows:
        reasons[r["fall_reason"]] = reasons.get(r["fall_reason"], 0) + 1

    def q(vals, p):
        s = sorted(vals)
        idx = min(len(s) - 1, max(0, int(round(p * (len(s) - 1)))))
        return s[idx]

    print(f"== 批量模拟：{args.games} 局（seed={args.seed}）==")
    print(f"国祚：min {min(durations)} / 中位 {statistics.median(durations):.0f} / "
          f"均值 {statistics.mean(durations):.0f} / max {max(durations)}")
    print(f"p10 {q(durations, 0.10)} · p90 {q(durations, 0.90)}")
    print(f"终局：{ended}/{args.games} 局亡国 —— " + "、".join(
        f"{k}×{v}" for k, v in sorted(reasons.items(), key=lambda kv: -kv[1])))
    print(f"平均帝数 {statistics.mean([r['emperors'] for r in rows]):.1f} · "
          f"平均宗室 {statistics.mean([r['people_total'] for r in rows]):.0f} 人"
          f"（女 {statistics.mean([r['females'] for r in rows]):.0f}，"
          f"受封公主郡主县主 {statistics.mean([r['princesses'] for r in rows]):.0f}）")
    print(f"宗禄占比峰值：max {max(r['max_stipend_ratio'] for r in rows):.2f} · "
          f"均值 {statistics.mean([r['max_stipend_ratio'] for r in rows]):.2f}")
    print(f"国库最低值中位 {statistics.median([r['min_treasury'] for r in rows]):.0f} 万两 · "
          f"流寇峰值中位 {statistics.median([r['max_rebels'] for r in rows]):.0f} 股 · "
          f"虏势峰值中位 {statistics.median([r['max_steppe'] for r in rows]):.0f}")
    print(f"机制触发：和亲 {sum(r['heqin'] for r in rows)} 局 · "
          f"宗室辅政/藩王事 {sum(r['clan_regent_ever'] for r in rows)} 局")

    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8-sig") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        print(f"逐局明细已写入 {args.csv}")


if __name__ == "__main__":
    main()
