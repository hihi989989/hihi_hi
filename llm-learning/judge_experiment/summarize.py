"""汇总裁判成绩：python summarize.py results.json [results_en.json]"""
import json, sys
from collections import defaultdict

for path in sys.argv[1:]:
    rs = json.load(open(path, encoding="utf-8"))
    print(f"\n===== {path} =====")
    by = defaultdict(list)
    for r in rs:
        by[r["judge"]].append(r)
    print(f"{'裁判':14}{'总准确率':>8}{'真说法认对':>10}{'假说法识破':>10}{'qwen原输出':>10}{'引文真实':>8}{'平均秒':>7}")
    for judge, xs in by.items():
        ok = [x for x in xs if x["pred"] is not None]
        acc = sum(x["pred"] == x["label"] for x in ok)
        t = [x for x in ok if x["label"]]
        f = [x for x in ok if not x["label"]]
        q = [x for x in ok if x["source"] == "qwen"]
        sup = [x for x in ok if x["pred"]]
        qt = sum(x["quote_in_text"] for x in sup)
        sec = sum(x["sec"] for x in xs) / len(xs)
        print(f"{judge:14}{acc:>5}/{len(ok):<3}{sum(x['pred'] for x in t):>7}/{len(t):<3}"
              f"{sum(not x['pred'] for x in f):>7}/{len(f):<3}{sum(x['pred'] == x['label'] for x in q):>7}/{len(q):<3}"
              f"{qt:>5}/{len(sup):<3}{sec:>6.1f}")
    print("\n判错的条目：")
    for x in rs:
        if x["pred"] != x["label"]:
            print(f"  {x['judge']:12} {x['id']} [{x['source']:6}] {x['claim'][:30]:30} 正确={x['label']!s:5} 裁判={x['pred']!s:5} 引文={x['quote'][:40]!r}")
