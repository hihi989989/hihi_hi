"""读 promptfoo 的 results.json，按裁判统计，并拆成“真说法认对 / 假说法识破”。

为什么要拆：之前的实验里 llama3.2:3b 几乎全部回答“不支持”，
总准确率看起来一般，“假说法识破”却是满分——只看一个数字会被误导。
"""
import argparse
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))


def collect(path):
    data = json.load(open(path, encoding="utf-8"))
    rows = data["results"]["results"]
    stats = defaultdict(lambda: defaultdict(int))
    for r in rows:
        judge = (r.get("provider") or {}).get("label") or (r.get("provider") or {}).get("id")
        s = stats[judge]
        label = r["vars"]["label"]
        comps = {c.get("assertion", {}).get("metric"): c.get("pass")
                 for c in (r.get("gradingResult") or {}).get("componentResults", [])}
        correct = bool(comps.get("判断正确"))
        s["总数"] += 1
        s["判断正确"] += correct
        s["格式正确"] += bool(comps.get("格式正确"))
        s["引文真实"] += bool(comps.get("引文真实"))
        s["真说法"] += label
        s["真说法认对"] += label and correct
        s["假说法"] += not label
        s["假说法识破"] += (not label) and correct
        s["耗时ms"] += r.get("latencyMs") or 0
    return stats


def report(stats) -> None:
    print(f"{'裁判':14}{'总准确率':>10}{'真说法认对':>12}{'假说法识破':>12}{'格式正确':>10}{'引文真实':>10}{'平均耗时':>10}")
    for judge, s in stats.items():
        n = s["总数"]
        print(f"{judge:14}{s['判断正确']:>6}/{n:<3}{s['真说法认对']:>8}/{s['真说法']:<3}"
              f"{s['假说法识破']:>8}/{s['假说法']:<3}{s['格式正确']:>6}/{n:<3}{s['引文真实']:>6}/{n:<3}"
              f"{s['耗时ms'] / n / 1000:>8.1f}s")


def gate(stats, judge: str, min_accuracy: float, min_reject: float) -> list[str]:
    """质量门禁：返回不达标的原因；空列表表示通过。
    同时卡两个指标：只卡总准确率的话，一个“全答不支持”的裁判也可能过关。"""
    if judge not in stats:
        return [f"结果里没有裁判 {judge}（现有：{list(stats)}）"]
    s = stats[judge]
    acc = s["判断正确"] / s["总数"]
    rej = s["假说法识破"] / s["假说法"] if s["假说法"] else 1.0
    fails = []
    if acc < min_accuracy:
        fails.append(f"总准确率 {acc:.0%} < 要求 {min_accuracy:.0%}")
    if rej < min_reject:
        fails.append(f"假说法识破率 {rej:.0%} < 要求 {min_reject:.0%}")
    if s["格式正确"] < s["总数"]:
        fails.append(f"有 {s['总数'] - s['格式正确']} 条输出格式不对")

    # 在 GitHub Actions 里写一条注解：不登录也能从运行页面 / API 看到分数
    if os.getenv("GITHUB_ACTIONS"):
        level = "error" if fails else "notice"
        print(f"::{level}::{judge} 总准确率 {s['判断正确']}/{s['总数']}（{acc:.0%}），"
              f"假说法识破 {s['假说法识破']}/{s['假说法']}（{rej:.0%}），"
              f"格式正确 {s['格式正确']}/{s['总数']}")

    # 在 GitHub Actions 的运行页面上显示一张汇总表
    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"## 裁判评估：{judge}\n\n| 指标 | 结果 | 门槛 |\n|---|---|---|\n"
                    f"| 总准确率 | {s['判断正确']}/{s['总数']}（{acc:.0%}） | ≥ {min_accuracy:.0%} |\n"
                    f"| 假说法识破 | {s['假说法识破']}/{s['假说法']}（{rej:.0%}） | ≥ {min_reject:.0%} |\n"
                    f"| 格式正确 | {s['格式正确']}/{s['总数']} | 全部 |\n\n"
                    f"**{'❌ 不通过：' + '；'.join(fails) if fails else '✅ 通过'}**\n")
    return fails


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", default=os.path.join(HERE, "results.json"))
    ap.add_argument("--gate", metavar="裁判", help="对这个裁判执行质量门禁，不达标时退出码为 1")
    ap.add_argument("--min-accuracy", type=float, default=0.85)
    ap.add_argument("--min-reject", type=float, default=0.80)
    args = ap.parse_args()

    stats = collect(args.path)
    report(stats)
    if args.gate:
        fails = gate(stats, args.gate, args.min_accuracy, args.min_reject)
        print("\n质量门禁：" + ("❌ 不通过：" + "；".join(fails) if fails else "✅ 通过"))
        sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
