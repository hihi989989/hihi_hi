"""演示：用已保存的 2 条房源原文调用服务器上的 qwen2.5:3b，边跑边打印。
不访问网站，不写 Excel，不改 history。运行前需要 SSH 隧道（Ollama tunnel 标签页）。"""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "midtown_houses"))
import llm, scoring

for x in json.load(open(os.path.join(HERE, "listings.json"), encoding="utf-8"))[:2]:
    print(f"\n=== 房源 {x['id']}：发送 {len(x['text'])} 字给服务器上的 qwen2.5:3b ...", flush=True)
    t0 = time.time()
    house = llm.extract_house(x["text"]).model_dump()
    print(f"    模型返回，用时 {time.time() - t0:.1f} 秒", flush=True)
    house = scoring.apply_rules(house, x["text"])
    score, reason = scoring.score_house(house, x["text"])
    print(json.dumps({k: house[k] for k in ("title", "price", "parking", "highlights", "red_flags")}, ensure_ascii=False, indent=2))
    print(f"    代码打分：{score} 分（{reason}）", flush=True)
print("\n演示结束")
