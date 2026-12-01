"""需求覆盖检查：requirement.md → 测试点 → 对照现有 pytest → TEST_PLAN.md

第 1 步（模型）：从需求里列出测试点，每条附需求原文。
第 2 步（代码）：核对原文是否真的在需求里，找不到的标“需人工确认”。
第 3 步（代码）：用 ast 读出现有测试函数名和所在分组，不运行它们。
第 4 步（模型）：判断每个测试点被哪些现有测试覆盖。
第 5 步（代码）：去掉模型编出来的、不存在的测试名，生成人看的 TEST_PLAN.md。

用法（先开 SSH 隧道 midtown_houses/tunnel.ps1）：
    python plan.py
    python plan.py --model qwen2.5:7b --tests ../midtown_houses/tests   # 换模型对比
"""
import argparse
import ast
import json
import os
import re
import time
import urllib.request

from pydantic import BaseModel, ValidationError

from schema import Coverage, TestPlan

HERE = os.path.dirname(os.path.abspath(__file__))
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")


# ---------------- 调用模型 ----------------
def ollama_chat(messages: list[dict], model: str, schema: dict, timeout: int = 900) -> str:
    body = {
        "model": model,
        "messages": messages,
        "format": schema,                      # JSON Schema 约束输出格式
        "stream": False,
        "keep_alive": "1m",                    # 共享服务器：用完 1 分钟后释放内存（默认 5 分钟）
        "options": {"temperature": 0, "num_ctx": 8192},
    }
    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())["message"]["content"]


def ask_json(chat, messages: list[dict], model: str, cls: type[BaseModel], retries: int = 2):
    """调用模型并用 pydantic 校验；不合格把错误发回去让它改。chat 可换成假模型做测试。"""
    for attempt in range(retries + 1):
        raw = chat(messages, model, cls.model_json_schema())
        try:
            return cls.model_validate(json.loads(raw))
        except (json.JSONDecodeError, ValidationError) as e:
            if attempt == retries:
                raise RuntimeError(f"多次重试后仍不合格：{e}")
            messages = messages + [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": f"上面的 JSON 有问题：{e}\n请修正后只输出 JSON。"},
            ]


# ---------------- 第 1、2 步：列测试点 + 核对原文 ----------------
PLAN_PROMPT = """你是资深 QA 工程师。阅读需求文档，列出需要验证的测试点，输出 JSON，全部用中文。
规则：
1. 每个测试点只验证一件事，要具体、能判断对错，不写“功能正常”这类空话。
2. requirement_ref 从需求文档里原样复制一句话作为依据，不能改字。
3. 需求里的数字（预算、等待时间、条数）都要有对应的测试点，包括边界情况。
4. method：能用代码自动判断对错的填“自动”（大多数测试点都应该是自动）；只有必须人眼判断的
   （比如打开 Excel 看排版）才填“人工”；需求明确说不做或待定的填“不适用”。
5. 编号从 R-01 开始连续编号。核心功能 P0，重要 P1，其他 P2。
6. 只依据需求文档，不发明需求里没有的内容。"""


def _norm(s: str) -> str:
    return re.sub(r"[\s，,。.、；;：:！!？?“”\"'‘’（）()【】\[\]*`#\-—…~/|]", "", s or "").lower()


def ref_status(plan: TestPlan, requirement: str) -> dict[str, str]:
    """核对每条 requirement_ref：
    - "原文"：整句出自需求；
    - "拼接"：不是连续原文，但拆开后每一段都出自需求（模型把几行拼在了一起）；
    - "找不到"：有片段在需求里找不到，可能是模型编的。
    """
    req = _norm(requirement)
    result = {}
    for p in plan.points:
        if _norm(p.requirement_ref) in req:
            result[p.id] = "原文"
            continue
        pieces = [_norm(x) for x in re.split(r"[*\n]|\s{2,}", p.requirement_ref)]
        pieces = [x for x in pieces if len(x) >= 4]
        result[p.id] = "拼接" if pieces and all(x in req for x in pieces) else "找不到"
    return result


def unverified_refs(plan: TestPlan, requirement: str) -> list[str]:
    """返回 requirement_ref 在需求里找不到的测试点编号（拼接的原文不算）。"""
    return [k for k, v in ref_status(plan, requirement).items() if v == "找不到"]


def make_plan(chat, requirement: str, model: str) -> TestPlan:
    messages = [
        {"role": "system", "content": PLAN_PROMPT},
        {"role": "user", "content": f"<requirement>\n{requirement}\n</requirement>"},
    ]
    return ask_json(chat, messages, model, TestPlan)


# ---------------- 第 3 步：读现有测试（不运行）----------------
def collect_tests(tests_dir: str) -> dict[str, str]:
    """返回 {测试函数名: 所在分组}，分组取自 `# ---------- 5. 打分规则 ----------` 这样的注释。"""
    found: dict[str, str] = {}
    for fname in sorted(os.listdir(tests_dir)):
        if not (fname.startswith("test_") and fname.endswith(".py")):
            continue
        with open(os.path.join(tests_dir, fname), encoding="utf-8") as f:
            src = f.read()
        sections = [(m.start(), m.group(1).strip())
                    for m in re.finditer(r"^# -{3,}\s*(.+?)\s*-{3,}\s*$", src, re.M)]
        line_starts = [0] + [m.end() for m in re.finditer("\n", src)]
        for node in ast.parse(src).body:
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                pos = line_starts[node.lineno - 1]
                section = next((s for p, s in reversed(sections) if p < pos), "")
                doc = ast.get_docstring(node) or ""
                found[node.name] = section + (f"｜{doc.splitlines()[0]}" if doc else "")
    return found


# ---------------- 第 4、5 步：对照覆盖 ----------------
COVER_PROMPT = """你在检查测试覆盖。给你一个测试点和现有测试函数列表（函数名 + 所在分组）。
判断哪些现有测试能验证这个测试点。只从列表里选，函数名必须完全一致；没有能验证的就给 []。
只是沾边、不能真正证明测试点成立的，不算覆盖。note 用一句中文说明理由。只输出 JSON。"""


def map_coverage(chat, plan: TestPlan, tests: dict[str, str], model: str) -> dict[str, dict]:
    listing = "\n".join(f"- {name}  （{info}）" for name, info in tests.items())
    result = {}
    for p in plan.points:
        # “人工”也要对照：模型分类不可靠（第一次 gemma 把 19 条全标成人工，覆盖检查等于没做）
        if p.method == "不适用":
            result[p.id] = {"covered_by": [], "invented": [], "note": "需求说明不做，不做对照"}
            continue
        messages = [
            {"role": "system", "content": COVER_PROMPT},
            {"role": "user", "content": f"测试点：{p.test_point}\n\n现有测试：\n{listing}"},
        ]
        cov = ask_json(chat, messages, model, Coverage)
        real = [t for t in cov.covered_by if t in tests]
        invented = [t for t in cov.covered_by if t not in tests]  # 模型编的函数名
        result[p.id] = {"covered_by": real, "invented": invented, "note": cov.note}
        print(f"  {p.id} → {real or '未覆盖'}" + (f"（丢弃编造的：{invented}）" if invented else ""))
    return result


def status(point_method: str, cov: dict) -> str:
    if point_method == "不适用":
        return "— 不适用"
    if cov["covered_by"]:
        return "✅ 已覆盖"
    return "👤 人工验证" if point_method == "人工" else "❌ 未覆盖"


_REF_MARK = {"原文": "", "拼接": " ⚠拼接原文", "找不到": " ⚠需人工确认原文"}


def render_md(plan: TestPlan, coverage: dict, refs: dict[str, str], meta: dict) -> str:
    def cell(s: str) -> str:
        return str(s).replace("|", "\\|").replace("\n", " ")

    rows = []
    for p in plan.points:
        cov = coverage[p.id]
        ref = cell(p.requirement_ref) + _REF_MARK[refs.get(p.id, "原文")]
        tests = "<br>".join(f"`{t}`" for t in cov["covered_by"]) or "—"
        rows.append(f"| {p.id} | {p.priority} | {ref} | {cell(p.test_point)} | {p.method} "
                    f"| {status(p.method, cov)} | {tests} | {cell(cov['note'])} |")

    auto = [p for p in plan.points if p.method == "自动"]
    covered = sum(1 for p in auto if coverage[p.id]["covered_by"])
    checked = [p for p in plan.points if p.method != "不适用"]
    covered_all = sum(1 for p in checked if coverage[p.id]["covered_by"])
    spliced = [k for k, v in refs.items() if v == "拼接"]
    missing = [k for k, v in refs.items() if v == "找不到"]
    lines = [
        "# 测试计划与需求覆盖",
        "",
        f"> 由 `llm-eval-pipeline/plan.py` 生成：模型 `{meta['model']}`，{meta['generated_at']}。"
        "测试点和覆盖关系都是**模型的初稿，需要人工审阅**。",
        "",
        f"- 测试点 {len(plan.points)} 个：自动 {len(auto)}，"
        f"人工 {sum(p.method == '人工' for p in plan.points)}，"
        f"不适用 {sum(p.method == '不适用' for p in plan.points)}",
        f"- 已有测试覆盖：自动测试点 **{covered}/{len(auto)}**，全部（不含不适用）**{covered_all}/{len(checked)}**",
        f"- 需求原文：拼接 {', '.join(spliced) or '无'}；找不到 {', '.join(missing) or '无'}",
        "",
        "| 编号 | 优先级 | 需求原文 | 测试点 | 方式 | 状态 | 对应测试 | 说明 |",
        "|---|---|---|---|---|---|---|---|",
        *rows,
        "",
        "## 审阅时重点看",
        "1. 有没有漏掉的需求（模型只列出了它看到的）。",
        "2. ❌ 未覆盖的是否真的需要补测试。",
        "3. ✅ 已覆盖的测试是否真的能证明测试点成立（模型可能把“沾边”当成覆盖）。",
        "",
    ]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--requirement", default=os.path.join(HERE, "requirement.md"))
    ap.add_argument("--tests", default=os.path.join(HERE, "..", "midtown_houses", "tests"))
    # 默认用 Google 的 gemma2:9b（和 midtown 的 qwen 不同厂商，减少同一模型的共同盲区）
    ap.add_argument("--model", default=os.getenv("PLAN_MODEL", "gemma2:9b"))
    ap.add_argument("--out-dir", default=HERE)
    args = ap.parse_args()

    with open(args.requirement, encoding="utf-8") as f:
        requirement = f.read()
    tests = collect_tests(args.tests)
    print(f"现有测试 {len(tests)} 个；模型 {args.model}（CPU 推理，可能要几分钟）")

    t0 = time.time()
    plan = make_plan(ollama_chat, requirement, args.model)
    refs = ref_status(plan, requirement)
    bad = [k for k, v in refs.items() if v != "原文"]
    print(f"第 1 步：{len(plan.points)} 个测试点，原文非整句 {bad or '无'}（{time.time() - t0:.0f} 秒）")

    coverage = map_coverage(ollama_chat, plan, tests, args.model)
    meta = {"model": args.model, "generated_at": time.strftime("%Y-%m-%d %H:%M"),
            "seconds": round(time.time() - t0)}

    with open(os.path.join(args.out_dir, "test_plan.json"), "w", encoding="utf-8") as f:
        json.dump({**meta, "ref_status": refs, "points": plan.model_dump()["points"],
                   "coverage": coverage}, f, ensure_ascii=False, indent=2)
    with open(os.path.join(args.out_dir, "TEST_PLAN.md"), "w", encoding="utf-8") as f:
        f.write(render_md(plan, coverage, refs, meta))
    print(f"完成，共 {meta['seconds']} 秒 → TEST_PLAN.md / test_plan.json")


if __name__ == "__main__":
    main()
