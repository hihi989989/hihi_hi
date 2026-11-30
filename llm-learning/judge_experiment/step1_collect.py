"""第 1 步：取 5 条房源原文 + qwen2.5:3b 的原始输出（未经代码后处理）。"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "midtown_houses"))
from playwright.sync_api import sync_playwright
import config, scraper, llm

IDS = {  # 挑 5 条类型不同的
    "299359": "toronto-downtown", "214914": "north-york", "588493": "toronto-downtown",
    "465049": "toronto-downtown", "686489": "north-york",
}
out = []
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_context(user_agent=config.USER_AGENT, locale="zh-CN").new_page()
    for lid, area in IDS.items():
        url = f"https://house.51.ca/rental/ontario/toronto/{area}/{lid}"
        text = scraper.fetch_rental_detail(pg, url)
        house = llm.extract_house(text).model_dump()
        print(lid, "| highlights:", house["highlights"], "| red_flags:", house["red_flags"])
        out.append({"id": lid, "url": url, "text": text, "qwen": house})
    b.close()
json.dump(out, open(os.path.join(os.path.dirname(__file__), "listings.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
