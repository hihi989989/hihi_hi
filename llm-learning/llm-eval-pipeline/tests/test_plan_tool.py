"""离线测试 plan.py：用假模型，不连 Ollama。"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import plan  # noqa: E402
from schema import TestPlan  # noqa: E402

REQ = "租房：月租不超过 3,000 加元。\n列表页和详情页之间随机等待 3-6 秒。\n买房暂不实现。"
TESTS = {"test_over_budget_is_penalised": "5. 打分规则", "test_contact_info_removed": "6. 隐私"}


def point(i, ref, method="自动", text="超预算房源被扣分"):
    return {"id": f"R-{i:02d}", "requirement_ref": ref, "test_point": text,
            "method": method, "priority": "P0"}


def fake_chat(*replies):
    """依次返回给定的回复；记录收到的 messages 方便断言。"""
    replies = list(replies)
    calls = []

    def chat(messages, model, schema):
        calls.append(messages)
        r = replies.pop(0)
        return r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)
    chat.calls = calls
    return chat


# ---------- 模型输出格式 ----------
def test_valid_plan_accepted():
    chat = fake_chat({"points": [point(1, "月租不超过 3,000 加元")]})
    p = plan.make_plan(chat, REQ, "m")
    assert len(p.points) == 1


@pytest.mark.parametrize("bad", [
    {"points": []},                                                   # 空列表
    {"points": [point(1, "x" * 5) | {"id": "1"}]},                    # 编号格式错
    {"points": [point(1, "月租不超过") | {"method": "半自动"}]},        # 不在可选值里
    {"points": [point(1, "月租不超过"), point(1, "随机等待")]},          # 编号重复
])
def test_invalid_plan_rejected(bad):
    with pytest.raises(Exception):
        TestPlan.model_validate(bad)


def test_retry_sends_error_back_then_succeeds():
    chat = fake_chat("不是 JSON", {"points": [point(1, "月租不超过 3,000 加元")]})
    p = plan.make_plan(chat, REQ, "m")
    assert len(p.points) == 1
    assert "JSON 有问题" in chat.calls[1][-1]["content"]


def test_gives_up_after_retries():
    chat = fake_chat("坏", "坏", "坏")
    with pytest.raises(RuntimeError):
        plan.make_plan(chat, REQ, "m")


# ---------- 原文核对 ----------
def test_quote_check_ignores_punctuation_but_catches_invention():
    p = TestPlan.model_validate({"points": [
        point(1, "月租不超过3000加元"),           # 少了逗号和空格，仍算原文
        point(2, "每天最多抓取 100 条房源"),       # 需求里没有
    ]})
    assert plan.unverified_refs(p, REQ) == ["R-02"]


def test_spliced_quote_is_not_called_invented():
    # 模型把不相邻的两行拼成一句（第一次 gemma 实跑时 6 条都是这种情况）
    p = TestPlan.model_validate({"points": [
        point(1, "月租不超过 3,000 加元。 * 买房暂不实现。"),
        point(2, "月租不超过 3,000 加元。 * 每天最多 100 条"),
    ]})
    assert plan.ref_status(p, REQ) == {"R-01": "拼接", "R-02": "找不到"}


# ---------- 读现有测试 ----------
def test_collect_tests_reads_names_and_sections(tmp_path):
    (tmp_path / "test_x.py").write_text(
        "# ---------- 1. 解析 ----------\ndef test_a():\n    '''价格解析'''\n\n"
        "# ---------- 2. 打分 ----------\ndef test_b():\n    pass\ndef helper():\n    pass\n",
        encoding="utf-8")
    (tmp_path / "notes.py").write_text("def test_ignored(): pass\n", encoding="utf-8")
    found = plan.collect_tests(str(tmp_path))
    assert found == {"test_a": "1. 解析｜价格解析", "test_b": "2. 打分"}


def test_collect_real_midtown_tests():
    d = os.path.join(os.path.dirname(__file__), "..", "..", "midtown_houses", "tests")
    if not os.path.isdir(d):
        pytest.skip("midtown_houses 不在旁边")
    found = plan.collect_tests(d)
    assert "test_contact_info_removed" in found
    assert len(found) >= 20


# ---------- 覆盖对照 ----------
def test_invented_test_names_are_dropped():
    p = TestPlan.model_validate({"points": [point(1, "月租不超过 3,000 加元")]})
    chat = fake_chat({"covered_by": ["test_over_budget_is_penalised", "test_made_up"], "note": "x"})
    cov = plan.map_coverage(chat, p, TESTS, "m")
    assert cov["R-01"]["covered_by"] == ["test_over_budget_is_penalised"]
    assert cov["R-01"]["invented"] == ["test_made_up"]


def test_only_not_applicable_points_skip_the_model():
    p = TestPlan.model_validate({"points": [
        point(1, "买房暂不实现", method="不适用"), point(2, "月租不超过", method="人工")]})
    chat = fake_chat({"covered_by": ["test_over_budget_is_penalised"], "note": "x"})
    cov = plan.map_coverage(chat, p, TESTS, "m")
    assert len(chat.calls) == 1                  # 只有“人工”那条调用了模型
    assert cov["R-01"]["covered_by"] == []
    assert cov["R-02"]["covered_by"] == ["test_over_budget_is_penalised"]


def test_manual_point_with_a_test_counts_as_covered():
    assert plan.status("人工", {"covered_by": ["t"]}) == "✅ 已覆盖"
    assert plan.status("人工", {"covered_by": []}) == "👤 人工验证"
    assert plan.status("自动", {"covered_by": []}) == "❌ 未覆盖"
    assert plan.status("不适用", {"covered_by": ["t"]}) == "— 不适用"


# ---------- 生成的 Markdown ----------
def test_markdown_marks_status_and_unverified_refs():
    p = TestPlan.model_validate({"points": [
        point(1, "月租不超过 3,000 加元"),
        point(2, "随机等待 3-6 秒", text="间隔在 3-6 秒"),
        point(3, "买房暂不实现", method="不适用"),
    ]})
    cov = {"R-01": {"covered_by": ["test_over_budget_is_penalised"], "invented": [], "note": "a"},
           "R-02": {"covered_by": [], "invented": [], "note": "b | c"},
           "R-03": {"covered_by": [], "invented": [], "note": "d"}}
    refs = {"R-01": "原文", "R-02": "找不到", "R-03": "拼接"}
    md = plan.render_md(p, cov, refs, {"model": "m", "generated_at": "t"})
    assert "✅ 已覆盖" in md and "❌ 未覆盖" in md and "— 不适用" in md
    assert "自动测试点 **1/2**" in md
    assert "⚠需人工确认原文" in md and "⚠拼接原文" in md
    assert "b \\| c" in md  # 内容里的 | 被转义，不会把表格弄乱
