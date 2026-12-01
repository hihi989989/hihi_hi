"""读 promptfoo 的 results.json，按裁判统计，并拆成“真说法认对 / 假说法识破”。

为什么要拆：之前的实验里 llama3.2:3b 几乎全部回答“不支持”，
总准确率看起来一般，“假说法识破”却是满分——只看一个数字会被误导。
"""
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))


def main(path=os.path.join(HERE, "results.json")):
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

    print(f"{'裁判':14}{'总准确率':>10}{'真说法认对':>12}{'假说法识破':>12}{'格式正确':>10}{'引文真实':>10}{'平均耗时':>10}")
    for judge, s in stats.items():
        n = s["总数"]
        print(f"{judge:14}{s['判断正确']:>6}/{n:<3}{s['真说法认对']:>8}/{s['真说法']:<3}"
              f"{s['假说法识破']:>8}/{s['假说法']:<3}{s['格式正确']:>6}/{n:<3}{s['引文真实']:>6}/{n:<3}"
              f"{s['耗时ms'] / n / 1000:>8.1f}s")


if __name__ == "__main__":
    main(*sys.argv[1:])
