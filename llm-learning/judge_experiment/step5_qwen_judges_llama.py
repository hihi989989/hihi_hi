"""第 5 步：qwen2.5:3b 当裁判，检查 llama 提取的 highlights / red_flags。
人工核对：llama 的 20 条说法全部能在原文找到依据（多为原文照抄），所以正确答案都是 True。
"""
import json, os, re, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "step2_judge.py"), encoding="utf-8").read()
ns = {"__file__": os.path.join(HERE, "step2_judge.py")}
marker = "\ntexts = "
assert marker in src, "找不到 step2 的循环起点，避免误跑整个 step2"
exec(src.split(marker)[0], ns)   # 只复用 step2 的 PROMPT / ask / norm，不跑它的循环
ask, norm = ns["ask"], ns["norm"]

texts = {x["id"]: x["text"] for x in json.load(open(os.path.join(HERE, "listings.json"), encoding="utf-8"))}
claims = []
for x in json.load(open(os.path.join(HERE, "llama_extract.json"), encoding="utf-8")):
    for c in x["llama"]["highlights"] + x["llama"]["red_flags"]:
        claims.append((x["id"], c, True))

results = []
for lid, claim, label in claims:
    t0 = time.time()
    ans = ask("qwen2.5:3b", texts[lid], claim)
    pred, quote = bool(ans.get("supported")), ans.get("quote", "")
    q_ok = bool(quote) and norm(quote) in norm(texts[lid])
    results.append({"judge": "qwen2.5:3b", "id": lid, "claim": claim, "label": label, "source": "llama",
                    "pred": pred, "quote": quote, "quote_in_text": q_ok, "sec": round(time.time() - t0, 1)})
    print(f"{lid} {claim[:22]:22} pred={pred!s:5} quote_ok={q_ok}", flush=True)
json.dump(results, open(os.path.join(HERE, "results_qwen_judges_llama.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
