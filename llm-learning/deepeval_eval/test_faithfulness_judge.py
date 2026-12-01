"""用 DeepEval 的 FaithfulnessMetric（忠实度）判断“房源原文是否支持某个说法”，
再拿人工标注检验 DeepEval 判得对不对。

这是“评估评估器”（meta-evaluation）：DeepEval 内部也是让一个模型当裁判，
裁判本身可不可信，要先用人工标注的数据检验。

数据：裁判实验里人工标注的 30 条说法（19 真、11 假），和 promptfoo 用的是同一份。
裁判模型：dw-server 上的 Ollama（先开 SSH 隧道 midtown_houses/tunnel.ps1）。

运行：
    pytest -q                          # 全部 30 条
    pytest -q -k "299359"              # 只跑某条房源
    pytest -q -k "c00 or c06"          # 只跑第 0、6 条说法
    $env:DEEPEVAL_JUDGE = "qwen2.5:3b" # 换裁判模型
"""
import json
import os
import sys
import time

import pytest
from deepeval.metrics import FaithfulnessMetric
from deepeval.models import OllamaModel
from deepeval.test_case import LLMTestCase

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "promptfoo_eval"))
from build_tests import load_claims  # noqa: E402  复用同一份标注，不重复维护

JUDGE = os.getenv("DEEPEVAL_JUDGE", "qwen2.5:7b")
RESULTS = os.path.join(HERE, f"results_{JUDGE.replace(':', '-')}.jsonl")

TEXTS = {x["id"]: x["text"] for x in json.load(
    open(os.path.join(HERE, "..", "judge_experiment", "listings.json"), encoding="utf-8"))}
CLAIMS = load_claims()


@pytest.fixture(scope="session")
def judge():
    if os.path.exists(RESULTS):
        os.remove(RESULTS)
    return OllamaModel(model=JUDGE, base_url="http://localhost:11434", temperature=0)


@pytest.mark.parametrize("lid,claim,label,source", CLAIMS,
                         ids=[f"c{i:02d}-{c[0]}" for i, c in enumerate(CLAIMS)])  # ASCII 编号，方便 -k 选择
def test_deepeval_matches_human_label(judge, lid, claim, label, source):
    case = LLMTestCase(
        input="请描述这条房源的一个特点。",
        actual_output=claim,                 # 被检查的说法
        retrieval_context=[TEXTS[lid]],      # 作为依据的房源原文
    )
    metric = FaithfulnessMetric(
        model=judge,
        threshold=1.0,                       # 说法只有一句：要么被支持（1.0）要么不被支持
        include_reason=False,                # 少一次模型调用，CPU 上省时间
        async_mode=False,                    # 一次只发一个请求，共享服务器
        penalize_ambiguous_claims=True,      # “原文没说”算不支持，和人工标注口径一致
    )
    t0 = time.time()
    metric.measure(case)
    predicted = metric.score >= 1.0

    with open(RESULTS, "a", encoding="utf-8") as f:
        f.write(json.dumps({"id": lid, "claim": claim, "label": label, "source": source,
                            "score": metric.score, "predicted": predicted,
                            "sec": round(time.time() - t0, 1)}, ensure_ascii=False) + "\n")

    assert predicted == label, (
        f"DeepEval 判为{'支持' if predicted else '不支持'}（score={metric.score}），"
        f"人工标注是{'支持' if label else '不支持'}")
