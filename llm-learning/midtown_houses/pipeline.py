"""一条房源的完整处理流程（不含浏览器和存储），方便离线测试。

  第 0 层  scraper.parse_fields     代码读取规整字段（价格、房型、车位……）
  第 1 层  llm.analyze_description  模型只读“详细介绍”，给出亮点/避坑点 + 原文引文
  第 2 层  llm.verify_quotes        代码核对引文；对不上的不采用，标记“需复核”
  打分     scoring                  代码规则
"""
import llm
import scoring
import scraper


def process_listing(text: str, analyze=llm.analyze_description) -> dict:
    """analyze 可替换成假函数，用来在测试里模拟模型输出。"""
    fields = scraper.parse_fields(text)
    description = fields.pop("description")

    analysis = analyze(description)
    highlights, bad_h = llm.verify_quotes(analysis.highlights, description)
    flags, bad_f = llm.verify_quotes(analysis.red_flags, description)
    unverified = bad_h + bad_f

    house = {**fields, "red_flags": flags}
    house = scoring.apply_rules(house, text, shared_living=analysis.shared_living)
    score, reason = scoring.score_house(house, text)

    return {
        **house,
        "highlights": highlights,
        "unverified": "；".join(f"{u['text']}（引文：{u['quote']}）" for u in unverified),
        "needs_review": "是" if unverified else "",
        "score": score,
        "reason": reason,
    }
