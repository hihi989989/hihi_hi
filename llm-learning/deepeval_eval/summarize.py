"""汇总 results_<模型>.jsonl：总准确率，并拆成“真说法认对 / 假说法识破”。"""
import glob
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

for path in sorted(glob.glob(os.path.join(HERE, "results_*.jsonl"))):
    rows = [json.loads(line) for line in open(path, encoding="utf-8")]
    ok = [r for r in rows if r["predicted"] == r["label"]]
    t = [r for r in rows if r["label"]]
    f = [r for r in rows if not r["label"]]
    name = os.path.basename(path)[8:-6]
    print(f"{name}: 总准确率 {len(ok)}/{len(rows)}，"
          f"真说法认对 {sum(r['predicted'] for r in t)}/{len(t)}，"
          f"假说法识破 {sum(not r['predicted'] for r in f)}/{len(f)}，"
          f"平均 {sum(r['sec'] for r in rows) / max(len(rows), 1):.1f} 秒/条")
    for r in rows:
        if r["predicted"] != r["label"]:
            print(f"   ✗ {r['id']} {r['claim']}：人工={r['label']} DeepEval={r['predicted']} score={r['score']}")
