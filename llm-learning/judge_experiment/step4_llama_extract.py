"""第 4 步：用 llama3.2:3b 做提取（同样 5 条中文原文、同样的提示词和 JSON Schema）。"""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "midtown_houses"))
import config
config.OLLAMA_MODEL = "llama3.2:3b"
import llm

out = []
for x in json.load(open(os.path.join(HERE, "listings.json"), encoding="utf-8")):
    t0 = time.time()
    try:
        house, err = llm.extract_house(x["text"]).model_dump(), None
    except Exception as e:
        house, err = None, str(e)[:300]
    sec = round(time.time() - t0, 1)
    print(f"== {x['id']} ({sec}s)")
    print(json.dumps(house, ensure_ascii=False) if house else f"FAILED: {err}")
    out.append({"id": x["id"], "llama": house, "error": err, "sec": sec})
json.dump(out, open(os.path.join(HERE, "llama_extract.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
