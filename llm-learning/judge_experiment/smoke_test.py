"""冒烟测试：每个新模型回答一道简单的中文判断题，确认能运行、能按 JSON Schema 输出。"""
import json, time, urllib.request

OLLAMA = "http://localhost:11434"
SCHEMA = {"type": "object", "properties": {"supported": {"type": "boolean"}, "quote": {"type": "string"}},
          "required": ["supported", "quote"]}
TEXT = "公寓 29层1房1厅 独厨独厕\n$2,050 /月 包水/电/网\n车位： 无车位\n租客要求：不吸烟 不养宠物"
CLAIM = "可以养宠物"   # 正确答案：false


def post(path, body):
    req = urllib.request.Request(OLLAMA + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=600).read())


for model in ["glm4:9b", "gemma2:9b", "qwen2.5:7b"]:
    print(f"\n== {model}：加载模型并提问（第一次要把约 5 GB 读进内存）……", flush=True)
    t0 = time.time()
    r = post("/api/chat", {"model": model, "stream": False, "format": SCHEMA, "options": {"temperature": 0},
                           "messages": [{"role": "user", "content": f"只根据原文判断说法是否成立。\n原文：{TEXT}\n说法：{CLAIM}"}]})
    ans = json.loads(r["message"]["content"])
    ok = "✅ 正确" if ans["supported"] is False else "❌ 错误"
    print(f"   回答：{ans}   {ok}   用时 {time.time() - t0:.1f} 秒", flush=True)
    post("/api/generate", {"model": model, "keep_alive": 0})   # 卸载，释放内存
    print("   已卸载模型", flush=True)
print("\n冒烟测试结束")
