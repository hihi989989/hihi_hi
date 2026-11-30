"""第 6 步：换更大的、不同厂商的裁判（gemma2:9b / glm4:9b / qwen2.5:7b），
用和第 2 步完全相同的 30 条中文说法、提示词、正确答案，比较裁判准确率。

为了不占用共享服务器太多内存：每个裁判跑完立刻卸载模型（keep_alive=0），一次只加载一个。
用法：python step6_new_judges.py gemma2:9b glm4:9b qwen2.5:7b
"""
import json, os, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "step2_judge.py"), encoding="utf-8").read()
marker = "\ntexts = "
assert marker in src, "找不到 step2 的循环起点，避免误跑整个 step2"
ns = {"__file__": os.path.join(HERE, "step2_judge.py")}
exec(src.split(marker)[0], ns)          # 复用 CLAIMS / PROMPT / ask / norm，不跑 step2 的循环
CLAIMS, ask, norm, OLLAMA = ns["CLAIMS"], ns["ask"], ns["norm"], ns["OLLAMA"]


def unload(model):
    body = json.dumps({"model": model, "keep_alive": 0}).encode()
    req = urllib.request.Request(f"{OLLAMA}/api/generate", data=body, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=60).read()
    except Exception:
        pass


texts = {x["id"]: x["text"] for x in json.load(open(os.path.join(HERE, "listings.json"), encoding="utf-8"))}
judges = sys.argv[1:] or ["gemma2:9b", "glm4:9b"]
for m in ("qwen2.5:3b", "llama3.2:3b"):   # 先卸载之前实验留在内存里的模型
    unload(m)

results = []
for model in judges:
    print(f"\n== 裁判 {model}", flush=True)
    for lid, claim, label, source in CLAIMS:
        t0 = time.time()
        try:
            ans = ask(model, texts[lid], claim)
            pred, quote = bool(ans.get("supported")), ans.get("quote", "")
        except Exception as e:
            pred, quote = None, f"ERROR {e}"
        q_ok = bool(quote) and norm(quote) in norm(texts[lid])
        results.append({"judge": model, "id": lid, "claim": claim, "label": label, "source": source,
                        "pred": pred, "quote": quote, "quote_in_text": q_ok, "sec": round(time.time() - t0, 1)})
        print(f"{model:12} {lid} {claim[:14]:14} label={label!s:5} pred={pred!s:5} quote_ok={q_ok} {results[-1]['sec']}s", flush=True)
    unload(model)

out = os.path.join(HERE, "results_new_judges.json")
json.dump(results, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("DONE")
