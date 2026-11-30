"""第 4 天练习：结构化输出（需求 -> 测试用例 JSON）

运行前：pip install anthropic pydantic
API key 放在环境变量 ANTHROPIC_API_KEY，不要写进代码。
需求请用自己编的，不要贴公司真实需求或代码。
"""
import json
from typing import List, Literal

import anthropic
from pydantic import BaseModel, ValidationError

MODEL = "claude-haiku-5-5"
client = anthropic.Anthropic()

REQUIREMENT = """
用户可以对 30 天内已签收的订单申请退款。
退款金额不能超过订单实付金额；已申请过退款的订单不能重复申请。
"""


# ---------- 1. 用 pydantic 定义期望的格式 ----------
class TestCase(BaseModel):
    id: str
    title: str
    steps: List[str]
    expected: str
    priority: Literal["P0", "P1", "P2"]


class TestSuite(BaseModel):
    test_cases: List[TestCase]


PROMPT = f"""你是一名资深 QA 工程师。根据下面的需求，写 5 条测试用例，
覆盖正常路径、边界值和异常情况。

<requirement>
{REQUIREMENT}
</requirement>"""


# ---------- 方法 A：只靠提示词 + pydantic 校验 + 重试 ----------
def method_a_prompt_only(max_retries: int = 3) -> TestSuite:
    messages = [{
        "role": "user",
        "content": PROMPT + "\n只输出 JSON，格式为 "
        '{"test_cases": [{"id","title","steps","expected","priority"}]}，'
        "priority 只能是 P0/P1/P2，不要输出任何其他文字。",
    }]
    for attempt in range(1, max_retries + 1):
        resp = client.messages.create(model=MODEL, max_tokens=4000, messages=messages)
        text = next(b.text for b in resp.content if b.type == "text")
        try:
            return TestSuite.model_validate_json(text)
        except ValidationError as e:
            print(f"[方法A] 第 {attempt} 次校验失败：{e.error_count()} 个错误")
            # 把错误反馈给模型，让它改正
            messages += [
                {"role": "assistant", "content": text},
                {"role": "user", "content": f"JSON 校验失败：{e}\n请修正后只输出 JSON。"},
            ]
    raise RuntimeError("重试多次仍然失败")


# ---------- 方法 B：tool use（工具调用）----------
# 模型用“调用工具”的方式交出数据，参数必须符合 input_schema。
# strict=True 让 API 保证参数严格符合 schema。
SAVE_TOOL = {
    "name": "save_test_cases",
    "description": "保存生成好的测试用例",
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "test_cases": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "title": {"type": "string"},
                        "steps": {"type": "array", "items": {"type": "string"}},
                        "expected": {"type": "string"},
                        "priority": {"type": "string", "enum": ["P0", "P1", "P2"]},
                    },
                    "required": ["id", "title", "steps", "expected", "priority"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["test_cases"],
        "additionalProperties": False,
    },
}


def method_b_tool_use() -> TestSuite:
    resp = client.messages.create(
        model=MODEL,
        max_tokens=4000,
        tools=[SAVE_TOOL],
        messages=[{"role": "user", "content": PROMPT + "\n写完后调用 save_test_cases 工具保存。"}],
    )
    tool_call = next(b for b in resp.content if b.type == "tool_use")
    print("[方法B] 模型调用的工具：", tool_call.name)
    return TestSuite.model_validate(tool_call.input)  # 再用 pydantic 校验一遍


# ---------- 方法 C：structured outputs（官方推荐，最省事）----------
def method_c_parse() -> TestSuite:
    resp = client.messages.parse(
        model=MODEL,
        max_tokens=4000,
        messages=[{"role": "user", "content": PROMPT}],
        output_format=TestSuite,
    )
    return resp.parsed_output  # 已经是校验好的 TestSuite 对象


if __name__ == "__main__":
    for name, fn in [("A", method_a_prompt_only), ("B", method_b_tool_use), ("C", method_c_parse)]:
        suite = fn()
        print(f"\n===== 方法 {name}：{len(suite.test_cases)} 条用例 =====")
        print(json.dumps(suite.model_dump(), ensure_ascii=False, indent=2)[:800])
