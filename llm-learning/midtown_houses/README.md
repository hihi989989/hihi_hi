# Midtown 租房采集 + 本地大模型分析

学习项目（AI 学习计划第 1 周第 5 天）：用 Playwright 采集加国无忧（house.51.ca）上多伦多 Midtown 的租房房源，交给服务器上 Ollama 的本地模型 `qwen2.5:3b` 整理成结构化数据，代码打分，输出 Excel。

## 架构：模型只做“读懂文字”，其余交给代码

```
Playwright 采集（你的电脑）
   列表页：按 Lawrence / Eglinton / Davisville / St. Clair 地铁站，月租 ≤ $3000，最新优先
   详情页：只取标题区 + 房屋信息 + 房屋细则，去掉页眉/广告/联系方式
        │
        ▼  SSH 隧道 localhost:11434 → dw-server
qwen2.5:3b（Ollama）  文字 → JSON（format=JSON Schema 约束）
        │
        ▼
pydantic 校验（字段齐全、非空、highlights 恰好 3 个），不合格把错误发回模型重试
        │
        ▼
scoring.py 规则打分（价格/地铁/条件/避坑点，可解释、可测试）
        │
        ▼
history.json 去重  +  midtown_houses.xlsx 追加（链接可点击）
```

## 文件

| 文件 | 作用 |
|---|---|
| `config.py` | 所有参数：预算、地铁站编号、URL、CSS 选择器、模型、打分词表 |
| `scraper.py` | Playwright 采集；`clean_text` 去掉电话/微信/邮箱/联系人 |
| `llm.py` | 调用 Ollama `/api/chat`；`House` 是输出格式（pydantic） |
| `scoring.py` | 规则打分 |
| `storage.py` | 去重记录和 Excel |
| `main.py` | 入口 |
| `tests/test_pipeline.py` | 离线测试：不访问网站、不调用模型 |

## 运行

```powershell
pip install -r requirements.txt
playwright install chromium

# 终端 1：开隧道，保持不关
ssh -N -L 11434:127.0.0.1:11434 dw-server

# 终端 2
python main.py --dry-run      # 只采集、打印文本，检查选择器
python main.py --limit 3      # 小规模试跑
python main.py                # 正式运行（每天一次，最多 20 条）
python -m pytest tests        # 测这个工具本身
```

看浏览器窗口调试：`$env:HEADLESS = "false"`。换模型对比：`$env:OLLAMA_MODEL = "llama3.2:3b"`。

## 试跑中发现并修复的问题（审查 AI 输出的记录）

| 问题 | 原因 | 修复 | 防回归测试 |
|---|---|---|---|
| 29 层整套公寓被标“地下室、合租” | 提示词里举了避坑词的例子，3B 模型直接抄 | 提示词不举具体词，要求每条都能在原文找到 | （人工核对，后续做评估集） |
| 标题、费用为空字符串也通过校验 | pydantic 的 `str` 允许空串 | 加 `min_length=1`；highlights 限定恰好 3 个 | `test_empty_string_is_rejected` 等 |
| “无车位”“没有停车位”被加分 | 关键词匹配没处理否定 | 先用正则去掉否定说法再匹配 | `test_negated_features_earn_no_bonus` |
| 详情正文全部丢失 | 截联系人的正则把后面的正文也删了 | 只在标题区截断 | `test_contact_info_removed` |
| 结果只有一页时重复翻页 | 网站超出页码会返回第 1 页 | 和上一页相同就停止 | — |

## 性能

服务器无 GPU，`qwen2.5:3b` 每条约 15–17 秒；每天 20 条约 6 分钟。服务器是共享的，代码按顺序一条条处理，不并发。

## 网站改版时

选择器都在 `config.py` 的“CSS 选择器”一节。浏览器右键房源“检查”找到新的 class，改完先跑 `--dry-run`。

## 没做的部分

- **买房**：MLS 房源要登录并同意使用条款（VOW 协议），条款一般不允许程序批量抓取，所以不做。
- **两个模型对比**（第 3 周）：手工标注 10 条正确答案，分别用 qwen2.5:3b 和 llama3.2:3b 跑，比较字段准确率。
- **相似房源 / 语义搜索**（第 2 周）：用 bge-m3 做向量检索。
