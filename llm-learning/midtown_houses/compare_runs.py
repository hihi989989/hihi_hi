"""对比两次运行的 Excel 结果：python compare_runs.py A.xlsx B.xlsx"""
import sys

import pandas as pd

a_path, b_path = sys.argv[1], sys.argv[2]
a = pd.read_excel(a_path).set_index("id")
b = pd.read_excel(b_path).set_index("id")
na, nb = a["model"].iloc[0], b["model"].iloc[0]

print(f"{'':12}{na:>14}{nb:>14}")
for label, fn in [
    ("房源条数", len),
    ("需复核条数", lambda d: (d["needs_review"] == "是").sum()),
    ("平均亮点数", lambda d: d["highlights"].fillna("").map(lambda s: len([x for x in s.split("、") if x])).mean()),
    ("平均避坑点数", lambda d: d["red_flags"].fillna("").map(lambda s: len([x for x in s.split("、") if x])).mean()),
    ("平均分", lambda d: d["score"].mean()),
]:
    va, vb = fn(a), fn(b)
    fmt = (lambda v: f"{v:.1f}") if isinstance(va, float) else str
    print(f"{label:12}{fmt(va):>14}{fmt(vb):>14}")

print("\n逐条对比（只列有差别的字段）：")
for lid in a.index.intersection(b.index):
    ra, rb = a.loc[lid], b.loc[lid]
    diffs = [c for c in ("highlights", "red_flags", "unverified", "score") if str(ra[c]) != str(rb[c])]
    if not diffs:
        continue
    print(f"\n[{lid}] {ra['title']}")
    for c in diffs:
        print(f"   {c:11} {na}: {'' if pd.isna(ra[c]) else ra[c]}")
        print(f"   {'':11} {nb}: {'' if pd.isna(rb[c]) else rb[c]}")
