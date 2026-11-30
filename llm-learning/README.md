# LLM 学习项目

按“边做项目边学”的方式学习大模型应用开发：用一个模拟项目（多伦多 Midtown 租房信息采集 + 分析）练习调用模型、结构化输出、测试和评估。全部使用本地模型（Ollama），不调用云端 API。

## 目录

| 目录 / 文件 | 内容 | 对应学习计划 |
|---|---|---|
| `req.md` | 模拟项目的需求文档 | — |
| `day4_structured_output.py` | 结构化输出练习：提示词 / tool use / pydantic 三种方法 | 第 1 周第 4 天 |
| `midtown_houses/` | 房源采集 + 分析流水线（Playwright → 代码解析 → 本地模型 → 引文核对 → 规则打分 → Excel），41 个离线 pytest | 第 1 周第 5 天 |
| `judge_experiment/` | 用一个模型检查另一个模型的输出（LLM-as-judge），对比 3B / 7B / 9B 和不同厂商 | 第 3 周预习 |
| `llm-eval-pipeline/` | 需求 → 测试用例 → pytest 骨架（待做） | 第 1 周第 5 天 |

## 主要结论

- 模型只负责“读懂文字”；能用代码确定的（价格、房型、地下室、去重、打分）都交给代码。
- 模型给出的每条结论都必须附原文引文，由代码核对，减少幻觉。
- 裁判实验：llama3.2:3b 47%、qwen2.5:3b 80%、gemma2:9b 97%（30 条人工标注，详见 `judge_experiment/RESULTS.md`）。
- 提取模型从 qwen2.5:3b 换成 qwen2.5:7b：亮点更具体、误判更少，速度约慢一倍。

## 运行

见 `midtown_houses/README.md`。
