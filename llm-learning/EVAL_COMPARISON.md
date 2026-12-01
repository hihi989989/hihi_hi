# 三种评估方法对比：同一份 30 条人工标注（19 真、11 假）

任务：判断“房源原文是否支持某个说法”。裁判都是 dw-server 上的本地模型（Ollama，CPU）。日期 2026-11-30 ~ 12-01。

| 方法 | 裁判 | 总准确率 | 真说法认对 | 假说法识破 | 引文真实 | 平均每条 |
|---|---|---|---|---|---|---|
| 手写脚本 `judge_experiment/step2_judge.py` | qwen2.5:3b | 24/30（80%） | 14/19 | 10/11 | 11/15 | 2.6 秒 |
| 手写脚本 | llama3.2:3b | 14/30（47%） | 3/19 | 11/11 | 1/3 | 2.5 秒 |
| **promptfoo** `promptfoo_eval/` | qwen2.5:3b | **28/30（93%）** | 18/19 | 10/11 | 26/30 | 2.5 秒 |
| promptfoo | llama3.2:3b | 22/30（73%） | 12/19 | 10/11 | 26/30 | 2.6 秒 |
| **DeepEval** FaithfulnessMetric `deepeval_eval/` | qwen2.5:7b | 19/30（63%） | 15/19 | **4/11** | — | **78 秒** |

（“引文真实”的口径不同：手写脚本只统计给了引文的条目；promptfoo 统计全部 30 条，判“不支持”的条目直接算通过。）

## 发现

1. **同一个模型、同一份数据，换一种调用方式，准确率变了 13 个百分点**。
   手写脚本用 Ollama 原生接口 + JSON Schema 约束；promptfoo 用 OpenAI 兼容接口 + `json_object` 模式，
   提示词末尾多了一句输出格式说明。qwen2.5:3b 从 80% 变成 93%，llama3.2:3b 从 47% 变成 73%。
   → **比较模型时，提示词、接口、输出约束必须完全一致**，否则比的不是模型。

2. **DeepEval 的 Faithfulness 套上本地 7B 模型，识破编造的能力最差（4/11）**。
   “包车位”4 次全部判为支持（score 1.0），原文写的是“无车位”。
   指标内部分多步（提取事实 → 拆分说法 → 逐条判断），英文模板为大模型设计，小模型每一步都可能出错。
   → **框架指标的可信度取决于裁判模型，用之前必须拿人工标注检验**。

3. **只看总准确率会被误导**：手写脚本里 llama 识破假说法 11/11，是因为它几乎全回答“不支持”。必须同时看两个方向。

4. **成本差 30 倍**：DeepEval 每条 78 秒（多次模型调用），另外两种约 2.5 秒。能不能放进 CI，取决于这个数。

5. **工程问题**：DeepEval 的 OllamaModel 默认没有超时，第 1 条请求卡了一整夜，40 分钟的评估跑了 16 小时。

## 工具对比（这次的使用体验）

| | promptfoo | DeepEval |
|---|---|---|
| 写法 | YAML 配置 + JS 断言 | Python / pytest |
| 换模型对比 | 加一行 provider | 改代码或环境变量 |
| 报告 | 自带网页报告 `npx promptfoo view`、`report.html` | 终端输出（云端报告需注册 Confident AI） |
| 适合放进 CI | 有失败时退出码非 0（这次是 100） | pytest 退出码 |
| 内置指标 | 断言为主，也支持模型打分 | Faithfulness、G-Eval 等研究型指标，RAG 指标丰富 |
| 本次结论 | 快、透明，适合做回归评估 | 指标方便，但小模型当裁判不可靠 |

## 复现

```powershell
# 先开隧道：midtown_houses\tunnel.ps1
cd promptfoo_eval; npm install; npx promptfoo eval --no-cache; python summarize.py; npx promptfoo view
cd deepeval_eval;  pip install deepeval==4.3.4 ollama==0.6.3; pytest -q; python summarize.py
```
