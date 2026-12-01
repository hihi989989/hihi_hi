"""把裁判实验里人工标注的 30 条说法，转成 promptfoo 的测试用例文件 tests.yaml。

数据来源（不重复维护）：
  ../judge_experiment/step2_judge.py 里的 CLAIMS（用 ast 读取，不执行那个脚本）
  ../judge_experiment/listings.json 里的房源原文
"""
import ast
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.join(HERE, "..", "judge_experiment")


def load_claims() -> list[tuple]:
    src = open(os.path.join(EXP, "step2_judge.py"), encoding="utf-8").read()
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "CLAIMS":
            return ast.literal_eval(node.value)
    raise RuntimeError("step2_judge.py 里没找到 CLAIMS")


def main():
    texts = {x["id"]: x["text"] for x in
             json.load(open(os.path.join(EXP, "listings.json"), encoding="utf-8"))}
    tests = []
    for lid, claim, label, source in load_claims():
        tests.append({
            "description": f"{lid} | {claim} | 正确答案={'支持' if label else '不支持'} | {source}",
            "vars": {"listing": texts[lid], "claim": claim, "label": label,
                     "source": source, "listing_id": lid},
        })
    # JSON 也是合法的 YAML，这样不用额外装 yaml 库
    with open(os.path.join(HERE, "tests.yaml"), "w", encoding="utf-8") as f:
        json.dump(tests, f, ensure_ascii=False, indent=2)
    n_true = sum(t["vars"]["label"] for t in tests)
    print(f"写入 tests.yaml：{len(tests)} 条（支持 {n_true}，不支持 {len(tests) - n_true}）")


if __name__ == "__main__":
    main()
