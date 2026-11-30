"""第 2 步：让 llama3.2:3b 和 qwen2.5:3b 当裁判，判断“原文是否支持这个说法”。

正确答案（label）由人工对照原文标注：
  qwen   = qwen 的原始输出（highlights / red_flags）
  missed = qwen 漏掉的真实信息
  seeded = 故意编造的错误说法，用来看裁判能不能识破
"""
import json, os, re, time, urllib.request

HERE = os.path.dirname(__file__)
OLLAMA = "http://localhost:11434"
JUDGES = ["llama3.2:3b", "qwen2.5:3b"]

# (房源 id, 说法, 正确答案, 来源)
CLAIMS = [
    ("299359", "地铁口", True, "qwen"),
    ("299359", "周边设施齐全", True, "qwen"),
    ("299359", "明亮", True, "qwen"),
    ("299359", "需付首末月租金", True, "qwen"),
    ("299359", "如有宠物需求另议", True, "qwen"),
    ("299359", "这是地下室", False, "seeded"),
    ("299359", "包车位", False, "seeded"),
    ("214914", "配套家具", True, "qwen"),
    ("214914", "高速上网", True, "qwen"),
    ("214914", "有线电视", True, "qwen"),
    ("214914", "没有停车位", True, "qwen"),
    ("214914", "可以养宠物", False, "seeded"),
    ("214914", "合租，需要和别人共用厨房", False, "seeded"),
    ("588493", "高速上网", True, "qwen"),
    ("588493", "洗衣机/房", True, "qwen"),
    ("588493", "冷暖空调", True, "qwen"),
    ("588493", "这是地下室", True, "missed"),
    ("588493", "高层公寓", False, "seeded"),
    ("588493", "包车位", False, "seeded"),
    ("465049", "Costco", True, "qwen"),
    ("465049", "近大学", True, "qwen"),
    ("465049", "不养宠物", True, "qwen"),
    ("465049", "整套出租", False, "seeded"),
    ("465049", "包车位", False, "seeded"),
    ("686489", "带独立卫生间", True, "qwen"),
    ("686489", "公共空间整洁", False, "qwen"),   # 原文是“希望室友维持整洁”，不是房子本身的特点
    ("686489", "不养宠物", True, "qwen"),
    ("686489", "合租，需要和别人共用客厅和厨房", True, "missed"),
    ("686489", "整套出租", False, "seeded"),
    ("686489", "包车位", False, "seeded"),
]

PROMPT = """下面是一条租房房源的原文，以及一个关于这条房源的说法。
请只根据原文判断：原文是否支持这个说法？
- 原文明确写了或能直接推出 → supported = true
- 原文没提到，或原文和说法矛盾 → supported = false
quote 填原文里作为依据的那句话（原样摘抄）；没有依据就填空字符串。

<listing>
{text}
</listing>

说法：{claim}"""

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
    return re.sub(r"\s+", "", s or "")


texts = {x["id"]: x["text"] for x in json.load(open(os.path.join(HERE, "listings.json"), encoding="utf-8"))}
results = []
for model in JUDGES:
    for lid, claim, label, src in CLAIMS:
        t0 = time.time()
        try:
            ans = ask(model, texts[lid], claim)
            pred, quote = bool(ans.get("supported")), ans.get("quote", "")
        except Exception as e:
            pred, quote = None, f"ERROR {e}"
        q_ok = bool(quote) and norm(quote) in norm(texts[lid])  # 引用是否真的出自原文
        results.append({"judge": model, "id": lid, "claim": claim, "label": label, "source": src,
                        "pred": pred, "quote": quote, "quote_in_text": q_ok, "sec": round(time.time() - t0, 1)})
        print(f"{model:12} {lid} {claim[:14]:14} label={label!s:5} pred={pred!s:5} quote_ok={q_ok} {results[-1]['sec']}s", flush=True)

json.dump(results, open(os.path.join(HERE, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("DONE")
