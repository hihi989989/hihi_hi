"""第 1 层：本地模型（Ollama 上的 qwen2.5:3b）只读「详细介绍」这段自由文字。

价格、房型、车位等规整字段由 scraper.parse_fields 用代码读取，不交给模型。
模型给出的每条亮点/避坑点都必须附原文引文，由 verify_quotes 用代码核对（第 2 层）。
"""
import json
import re
import urllib.error
import urllib.request
from typing import List

from pydantic import BaseModel, Field, ValidationError

import config


class Point(BaseModel):
    text: str = Field(min_length=1, description="简短中文标签，2-10 个字")
    quote: str = Field(min_length=1, description="从详细介绍里原样复制的依据句子")


class DescAnalysis(BaseModel):
    highlights: List[Point] = Field(max_length=3, description="最多 3 个优点")
    red_flags: List[Point] = Field(description="描述里明确写到的缺点或限制，没有就空数组")
    shared_living: bool = Field(description="描述里是否写明要和别人合住/共用厨房或客厅")


# 不举具体的避坑词：第一次试跑时提示词举了例子，3B 小模型直接抄进了不相关的房源（幻觉）
SYSTEM_PROMPT = """你是房源信息整理助手。只读用户给的“详细介绍”，输出 JSON，全部用中文。
规则：
1. 只依据详细介绍的内容，不猜测、不编造。
2. highlights：最多 3 个优点，text 是 2-10 个字的简短标签。
3. red_flags：只列详细介绍里明确写到的缺点或限制。没有就 []。
4. 每一条都要有 quote：从详细介绍里原样复制一句作为依据，一个字都不能改。找不到原句的就不要写这一条。
5. shared_living：详细介绍明确写了要和别人合住、共用厨房或客厅时为 true，否则 false。
6. 只输出 JSON。"""


def _chat(messages: list[dict], model: str = None) -> str:
    """调用 Ollama 原生 /api/chat；format 传 JSON Schema，约束输出格式。"""
    body = {
        "model": model or config.OLLAMA_MODEL,
        "messages": messages,
        "format": DescAnalysis.model_json_schema(),
        "stream": False,
        "options": {"temperature": 0, "num_ctx": config.OLLAMA_NUM_CTX},
    }
    req = urllib.request.Request(
        f"{config.OLLAMA_URL}/api/chat",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=config.OLLAMA_TIMEOUT_SEC) as resp:
        return json.loads(resp.read())["message"]["content"]


def check_ollama() -> None:
    """运行前检查：Ollama 能不能连上、模型在不在。"""
    try:
        with urllib.request.urlopen(f"{config.OLLAMA_URL}/api/tags", timeout=5) as resp:
            names = [m["name"] for m in json.loads(resp.read())["models"]]
    except (urllib.error.URLError, OSError) as e:
        raise RuntimeError(
            f"连不上 Ollama（{config.OLLAMA_URL}）：{e}\n"
            "请先在另一个终端开 SSH 隧道：ssh -N -L 11434:127.0.0.1:11434 dw-server"
        )
    if config.OLLAMA_MODEL not in names:
        raise RuntimeError(f"服务器上没有模型 {config.OLLAMA_MODEL}，现有：{names}")


def analyze_description(description: str) -> DescAnalysis:
    """把详细介绍交给模型；格式不对就把错误告诉模型让它改，最多重试几次。"""
    if not description.strip():
        return DescAnalysis(highlights=[], red_flags=[], shared_living=False)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"<description>\n{description}\n</description>"},
    ]
    last_err = None
    for attempt in range(config.LLM_MAX_RETRIES + 1):
        raw = _chat(messages)
        try:
            return DescAnalysis.model_validate(json.loads(raw))
        except (json.JSONDecodeError, ValidationError) as e:
            last_err = e
            print(f"    JSON 校验失败（第 {attempt + 1} 次），让模型修正……")
            messages += [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": f"上面的 JSON 有问题：{e}\n请修正后只输出 JSON。"},
            ]
    raise RuntimeError(f"多次重试后仍无法得到合法 JSON：{last_err}")


# ---------------- 第 2 层：代码核对引文 ----------------
def _norm(s: str) -> str:
    """比较用：去掉空白和常见标点，避免模型改了个逗号就判为不一致。"""
    return re.sub(r"[\s，,。.、；;：:！!？?“”\"'（）()【】\[\]*~\-—…]", "", s or "")


def verify_quotes(points: List[Point], description: str) -> tuple[list[str], list[dict]]:
    """返回 (通过核对的标签, 核对失败的条目)。失败的不直接采用，留给第 3 层裁判或人工。"""
    desc = _norm(description)
    ok, failed = [], []
    for p in points:
        q = _norm(p.quote)
        if q and q in desc:
            ok.append(p.text)
        else:
            failed.append({"text": p.text, "quote": p.quote})
    return ok, failed
