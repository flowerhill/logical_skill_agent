#!/usr/bin/env python3
"""feedback-log の集計・グラフ化・形式チェック。

標準ライブラリだけで動く。出力は GitHub（Discussion・Issue・README）で
そのまま表示できる Markdown（表・テキストバー・Mermaid xychart）。

使い方:
  python3 fblog.py chart FILE                  1回分の点数グラフ（FBに貼る用）
  python3 fblog.py trend [--from D] [--to D] [--last N] [--dir DIR]
                                               期間の集計（傾向分析の材料）
  python3 fblog.py check FILE...               記録の形式・総合点の計算を検査
"""
from __future__ import annotations

import argparse
import datetime as dt
import math
import re
import sys
from pathlib import Path

AXES = ["構造", "MECE", "推論", "検証", "分解"]
SKILL_DIR = Path(__file__).resolve().parent.parent
LOG_FORMAT = SKILL_DIR / "references" / "log-format.md"


# ---------------------------------------------------------------- 読み込み

def parse_scalar(raw: str):
    s = raw.strip()
    if s in ("", "null", "~"):
        return None
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        return [parse_scalar(x) for x in inner.split(",")] if inner else []
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"-?\d+\.\d+", s):
        return float(s)
    return s


def parse_frontmatter(text: str) -> dict:
    """記録で使う範囲の YAML（key: value、[a, b]、1段のネスト）だけを読む。"""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("先頭にフロントマター（---）がない")
    data: dict = {}
    parent = None
    for line in lines[1:]:
        if line.strip() == "---":
            return data
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        line = re.sub(r"\s+#.*$", "", line)
        indented = line.startswith((" ", "\t"))
        key, sep, val = line.strip().partition(":")
        if not sep:
            continue
        if indented and parent is not None:
            data[parent][key.strip()] = parse_scalar(val)
        elif val.strip() == "":
            parent = key.strip()
            data[parent] = {}
        else:
            parent = None
            data[key.strip()] = parse_scalar(val)
    raise ValueError("フロントマターの終わり（---）がない")


class Log:
    def __init__(self, path: Path):
        self.path = path
        self.fm = parse_frontmatter(path.read_text(encoding="utf-8"))
        self.date = to_datetime(self.fm.get("date"), path)
        self.scores = {a: self.fm.get("scores", {}).get(a) for a in AXES}
        self.total = self.fm.get("total")
        self.tags = [t for t in (self.fm.get("tags") or []) if t]
        self.targets = [t for t in (self.fm.get("next_targets") or []) if t]
        self.principle = self.fm.get("next_principle")
        self.title = self.fm.get("title") or path.stem


def to_datetime(value, path: Path) -> dt.datetime:
    for s in (str(value) if value else "", path.stem[:15]):
        for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d-%H%M", "%Y-%m-%d"):
            try:
                return dt.datetime.strptime(s, fmt)
            except ValueError:
                pass
    raise ValueError(f"{path.name}: 日付が読めない")


def load_logs(log_dir: Path) -> tuple[list[Log], list[str]]:
    logs, errors = [], []
    for p in sorted(log_dir.glob("*.md")):  # trends/ などのサブディレクトリは読まない
        try:
            logs.append(Log(p))
        except ValueError as e:
            errors.append(f"{p.name}: {e}")
    logs.sort(key=lambda l: l.date)
    return logs, errors


def known_tags() -> list[str]:
    if not LOG_FORMAT.exists():
        return []
    text = LOG_FORMAT.read_text(encoding="utf-8")
    sec = text.split("### 指摘タグの一覧", 1)[-1].split("\n## ", 1)[0]
    tags = re.findall(r"^\|\s*([^|\s][^|]*?)\s*\|", sec, re.M)
    return [t for t in tags if t not in ("タグ",) and not set(t) <= set("-: ")]


# ---------------------------------------------------------------- 計算

def round_half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def expected_total(scores: dict) -> int | None:
    vals = [v for v in scores.values() if isinstance(v, int)]
    return round_half_up(sum(vals) / len(vals) * 20) if vals else None


def mean(xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return sum(xs) / len(xs) if xs else None


def fmt(x, digits=1):
    return "—" if x is None else f"{x:.{digits}f}"


def bar(value, full=5, width=10):
    """0〜full を width マスのテキストバーにする。"""
    if value is None:
        return ""
    n = round_half_up(value / full * width)
    return "█" * n + "░" * (width - n)


def delta(a, b):
    if a is None or b is None:
        return "—"
    d = b - a
    arrow = "↑" if d >= 0.5 else "↓" if d <= -0.5 else "→"
    return f"{arrow} {d:+.1f}"


def label(log: Log, logs: list[Log]) -> str:
    same_day = [l for l in logs if l.date.date() == log.date.date()]
    base = log.date.strftime("%m/%d")
    return base if len(same_day) == 1 else f"{base} {log.date.strftime('%H:%M')}"


def mermaid_line(title, labels, values, ymax=100):
    xs = ", ".join(f'"{x}"' for x in labels)
    ys = ", ".join(str(v) for v in values)
    return "\n".join([
        "```mermaid", "xychart-beta", f'    title "{title}"',
        f"    x-axis [{xs}]", f'    y-axis "点" 0 --> {ymax}',
        f"    bar [{ys}]", f"    line [{ys}]", "```",
    ])


def mermaid_bar(title, labels, values, ylabel="回"):
    xs = ", ".join(f'"{x}"' for x in labels)
    ys = ", ".join(str(v) for v in values)
    top = max(values + [1])
    return "\n".join([
        "```mermaid", "xychart-beta", f'    title "{title}"',
        f"    x-axis [{xs}]", f'    y-axis "{ylabel}" 0 --> {top}',
        f"    bar [{ys}]", "```",
    ])


# ---------------------------------------------------------------- chart

def cmd_chart(args) -> int:
    log = Log(Path(args.file))
    prev = None
    if log.fm.get("revision_of"):
        p = log.path.parent / str(log.fm["revision_of"])
        if p.exists():
            prev = Log(p)
    out = [f"総合 {log.total} / 100　`{bar(log.total, 100, 20)}`", ""]
    head = "| 軸 | 点 | グラフ |" + (" 前回 | 変化 |" if prev else "")
    out += [head, "|---|---|---|" + ("---|---|" if prev else "")]
    for a in AXES:
        v = log.scores[a]
        if v is None:
            continue
        row = f"| {a} | {v} | `{bar(v)}` |"
        if prev:
            pv = prev.scores.get(a)
            row += f" {pv if pv is not None else '—'} | {delta(pv, v) if pv is not None else '—'} |"
        out.append(row)
    print("\n".join(out))
    return 0


# ---------------------------------------------------------------- trend

def cmd_trend(args) -> int:
    logs, errors = load_logs(Path(args.dir))
    if args.date_from:
        f = dt.datetime.strptime(args.date_from, "%Y-%m-%d")
        logs = [l for l in logs if l.date >= f]
    if args.date_to:
        t = dt.datetime.strptime(args.date_to, "%Y-%m-%d") + dt.timedelta(days=1)
        logs = [l for l in logs if l.date < t]
    if args.last:
        logs = logs[-args.last:]
    for e in errors:
        print(f"<!-- 読めなかった記録: {e} -->")
    if not logs:
        print("該当する記録がない。")
        return 1

    n = len(logs)
    first, second = logs[: n // 2], logs[n // 2:]
    span = f"{logs[0].date:%Y-%m-%d} 〜 {logs[-1].date:%Y-%m-%d}"
    out = [f"## 集計: {span}（{n}件）", ""]
    if n < 4:
        out += ["> 件数が4件未満のため、前半・後半の比較は参考値。", ""]
    out += [f"前半 = 古い方の {len(first)} 件、後半 = 新しい方の {len(second)} 件。", ""]

    # 総合点
    totals = [l.total if isinstance(l.total, int) else 0 for l in logs]
    labels = [label(l, logs) for l in logs]
    out += ["### 総合点の推移", "", mermaid_line("総合点", labels, totals), ""]
    out += ["| 日付 | 題材 | 総合 | グラフ |", "|---|---|---|---|"]
    for l, lab in zip(logs, labels):
        out.append(f"| {lab} | {l.title} | {l.total} | `{bar(l.total, 100, 20)}` |")
    out += ["", f"平均: 前半 {fmt(mean(l.total for l in first))} → 後半 {fmt(mean(l.total for l in second))}"
            f"（{delta(mean(l.total for l in first), mean(l.total for l in second))}）", ""]

    # 軸ごと
    out += ["### 軸ごとの点数", "",
            "| 軸 | 採点回数 | 推移 | 前半平均 | 後半平均 | 変化 | 期間平均 |",
            "|---|---|---|---|---|---|---|"]
    axis_stats = {}
    for a in AXES:
        vals = [l.scores[a] for l in logs if l.scores[a] is not None]
        if not vals:
            continue
        m1 = mean(l.scores[a] for l in first)
        m2 = mean(l.scores[a] for l in second)
        axis_stats[a] = (m1, m2, mean(vals), len(vals))
        seq = "→".join(str(v) for v in vals[-8:])
        if len(vals) > 8:
            seq = "…→" + seq
        out.append(f"| {a} | {len(vals)} | {seq} | {fmt(m1)} | {fmt(m2)} | {delta(m1, m2)} | "
                   f"`{bar(mean(vals))}` {fmt(mean(vals))} |")
    out.append("")

    # タグ
    counts: dict[str, list[int]] = {}
    for l in logs:
        for t in set(l.tags):
            c = counts.setdefault(t, [0, 0])
            c[0 if l in first else 1] += 1
    ranked = sorted(counts.items(), key=lambda kv: (-sum(kv[1]), kv[0]))
    if ranked:
        top = ranked[:8]
        out += ["### 指摘タグ", "",
                mermaid_bar("指摘タグの回数（上位）", [t for t, _ in top], [sum(c) for _, c in top]), "",
                "| タグ | 前半 | 後半 | 計 | 出現率 |", "|---|---|---|---|---|"]
        for t, (c1, c2) in ranked:
            out.append(f"| {t} | {c1}/{len(first)} | {c2}/{len(second)} | {c1 + c2} | {round_half_up((c1 + c2) / n * 100)}% |")
        out.append("")

    # 次のアクションの実践
    rows = []
    for i, l in enumerate(logs):
        if not l.targets:
            continue
        later = logs[i + 1:]
        if not later:
            rows.append(f"| {labels[i]} | {l.principle or '—'} | {', '.join(l.targets)} | （以降の記録なし） |")
            continue
        hit = sum(1 for x in later if set(x.tags) & set(l.targets))
        rows.append(f"| {labels[i]} | {l.principle or '—'} | {', '.join(l.targets)} | {hit}/{len(later)} 件で再発 |")
    if rows:
        out += ["### 次のアクションのその後", "",
                "| 日付 | 原則 | 対象タグ | 以降の記録での再発 |", "|---|---|---|---|", *rows, ""]

    # 判定の材料（機械的な候補。最終判断は本文を読んで行う）
    grow, issue = [], []
    for a, (m1, m2, m, _) in axis_stats.items():
        if m1 is not None and m2 is not None and m2 - m1 >= 0.5:
            grow.append(f"軸「{a}」の平均が {fmt(m1)} → {fmt(m2)}")
        if m1 is not None and m2 is not None and m1 <= 3 and m2 <= 3:
            issue.append(f"軸「{a}」が前半・後半とも平均3以下（{fmt(m1)} → {fmt(m2)}）")
    for t, (c1, c2) in ranked:
        r1 = c1 / len(first) if first else 0
        r2 = c2 / len(second) if second else 0
        if first and r1 >= 0.5 and r2 <= r1 - 0.25:
            grow.append(f"タグ「{t}」が減少（前半 {c1}/{len(first)} → 後半 {c2}/{len(second)}）")
        if r1 >= 0.4 and r2 >= 0.4:
            issue.append(f"タグ「{t}」が前半・後半とも4割以上（{c1}/{len(first)} → {c2}/{len(second)}）")
    out += ["### 機械的に出した候補（本文を読んで確かめること）", "",
            "伸びている候補:", *(f"- {g}" for g in grow or ["（該当なし）"]), "",
            "継続的な課題の候補:", *(f"- {s}" for s in issue or ["（該当なし）"]), ""]
    out += ["### 読んだ記録", "", *(f"- {l.path.name}" for l in logs)]
    print("\n".join(out))
    return 0


# ---------------------------------------------------------------- check

def cmd_check(args) -> int:
    tags = set(known_tags())
    bad = 0
    for f in args.files:
        problems, warns = [], []
        try:
            log = Log(Path(f))
        except ValueError as e:
            print(f"NG {f}: {e}")
            bad += 1
            continue
        for a in AXES:
            v = log.scores[a]
            if v is not None and v not in (1, 2, 3, 4, 5):
                problems.append(f"{a} の点数 {v} が1〜5の整数でない")
        for k in log.fm.get("scores", {}):
            if k not in AXES:
                problems.append(f"未知の軸「{k}」")
        exp = expected_total(log.scores)
        if exp is None:
            problems.append("採点した軸が一つもない")
        elif log.total != exp:
            problems.append(f"total が {log.total}。軸の平均×20の四捨五入は {exp}")
        for t in dict.fromkeys(log.tags + log.targets):
            if tags and t not in tags:
                warns.append(f"一覧にないタグ「{t}」（log-format.md に追加するか表記を揃える）")
        for t in log.targets:
            if t not in log.tags:
                warns.append(f"next_targets の「{t}」が tags にない")
        if not log.fm.get("next_principle"):
            warns.append("next_principle が空")
        if log.fm.get("cross_check") not in ("passed", "revised", "self", "skipped"):
            warns.append("cross_check が passed / revised / self / skipped のどれでもない")
        if problems:
            bad += 1
        status = "NG" if problems else "OK"
        print(f"{status} {f}")
        for p in problems:
            print(f"   - {p}")
        for w in warns:
            print(f"   ? {w}")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("chart", help="1回分の点数グラフ")
    c.add_argument("file")
    t = sub.add_parser("trend", help="期間の集計")
    t.add_argument("--from", dest="date_from", help="YYYY-MM-DD（この日を含む）")
    t.add_argument("--to", dest="date_to", help="YYYY-MM-DD（この日を含む）")
    t.add_argument("--last", type=int, help="直近N件だけ")
    t.add_argument("--dir", default="feedback-log")
    k = sub.add_parser("check", help="記録の検査")
    k.add_argument("files", nargs="+")
    args = ap.parse_args()
    return {"chart": cmd_chart, "trend": cmd_trend, "check": cmd_check}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
