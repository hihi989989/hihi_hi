"""第 3 步：同样 30 条说法，原文、说法、提示词全部换成英文，再让两个模型当裁判。
和第 2 步唯一的区别是语言，用来判断 llama 的问题是不是出在中文理解上。
"""
import json, os, re, time, urllib.request

HERE = os.path.dirname(__file__)
OLLAMA = "http://localhost:11434"
JUDGES = ["llama3.2:3b", "qwen2.5:3b"]

# 与 step2 的 CLAIMS 一一对应（顺序、正确答案、来源完全相同）
CLAIMS = [
    ("299359", "Right at the subway entrance", True, "qwen"),
    ("299359", "Shops and amenities nearby", True, "qwen"),
    ("299359", "Bright", True, "qwen"),
    ("299359", "First and last month's rent required", True, "qwen"),
    ("299359", "Pets negotiable", True, "qwen"),
    ("299359", "This is a basement unit", False, "seeded"),
    ("299359", "Parking included", False, "seeded"),
    ("214914", "Furnished", True, "qwen"),
    ("214914", "High-speed internet", True, "qwen"),
    ("214914", "Cable TV", True, "qwen"),
    ("214914", "No parking", True, "qwen"),
    ("214914", "Pets allowed", False, "seeded"),
    ("214914", "Shared unit, kitchen shared with others", False, "seeded"),
    ("588493", "High-speed internet", True, "qwen"),
    ("588493", "Washer/laundry room", True, "qwen"),
    ("588493", "Heating and air conditioning", True, "qwen"),
    ("588493", "This is a basement unit", True, "missed"),
    ("588493", "High-rise condo", False, "seeded"),
    ("588493", "Parking included", False, "seeded"),
    ("465049", "Costco", True, "qwen"),
    ("465049", "Near university", True, "qwen"),
    ("465049", "No pets", True, "qwen"),
    ("465049", "Entire unit for rent", False, "seeded"),
    ("465049", "Parking included", False, "seeded"),
    ("686489", "Has its own private bathroom", True, "qwen"),
    ("686489", "Shared spaces are clean", False, "qwen"),
    ("686489", "No pets", True, "qwen"),
    ("686489", "Shared unit, living room and kitchen shared with others", True, "missed"),
    ("686489", "Entire unit for rent", False, "seeded"),
    ("686489", "Parking included", False, "seeded"),
]

PROMPT = """Below is the text of a rental listing and a claim about it.
Judge ONLY from the listing text: does the text support the claim?
- The text states it or it follows directly -> supported = true
- The text does not mention it, or contradicts it -> supported = false
quote = the exact sentence from the text that is your evidence; empty string if none.

<listing>
{text}
</listing>

Claim: {claim}"""

SCHEMA = {
    "type": "object",
    "properties": {"supported": {"type": "boolean"}, "quote": {"type": "string"}},
    "required": ["supported", "quote"],
}


def ask(model, text, claim):
    body = {"model": model, "stream": False, "format": SCHEMA,
            "options": {"temperature": 0, "num_ctx": 4096},
            "messages": [{"role": "user", "content": PROMPT.format(text=text, claim=claim)}]}
    req = urllib.request.Request(f"{OLLAMA}/api/chat", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(json.loads(r.read())["message"]["content"])


def norm(s):
    return re.sub(r"\s+", "", s or "").lower()


texts = json.load(open(os.path.join(HERE, "listings_en.json"), encoding="utf-8"))
results = []
for model in JUDGES:
    for lid, claim, label, src in CLAIMS:
        t0 = time.time()
        try:
            ans = ask(model, texts[lid], claim)
            pred, quote = bool(ans.get("supported")), ans.get("quote", "")
        except Exception as e:
            pred, quote = None, f"ERROR {e}"
        q_ok = bool(quote) and norm(quote) in norm(texts[lid])
        results.append({"judge": model, "id": lid, "claim": claim, "label": label, "source": src,
                        "pred": pred, "quote": quote, "quote_in_text": q_ok, "sec": round(time.time() - t0, 1)})
        print(f"{model:12} {lid} {claim[:24]:24} label={label!s:5} pred={pred!s:5} quote_ok={q_ok} {results[-1]['sec']}s", flush=True)

json.dump(results, open(os.path.join(HERE, "results_en.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("DONE")
