"""入口：
  python main.py            正常运行：采集 → 本地模型整理 → 代码打分 → 写 Excel
  python main.py --dry-run  只采集并打印文本，不调用模型、不写文件（调试选择器用）
  python main.py --limit 3  只处理前 3 条（先小规模试跑）
运行前先开 SSH 隧道：ssh -N -L 11434:127.0.0.1:11434 dw-server
"""
import argparse
import time
from datetime import datetime

from playwright.sync_api import sync_playwright

import config
import llm
import pipeline
import scraper
import storage


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="不调用模型，不写 history/Excel")
    ap.add_argument("--limit", type=int, default=None, help="最多处理几条")
    args = ap.parse_args()

    history = storage.load_history()
    print(f"已抓取过 {len(history)} 条房源")
    if config.BUY_ENABLED:
        print("买房采集尚未实现：MLS 房源需要登录并同意使用条款，见 README。")
    if not config.RENT_ENABLED:
        return
    if not args.dry_run:
        llm.check_ollama()  # 先确认模型可用，避免白跑一趟浏览器
        print(f"本地模型：{config.OLLAMA_MODEL} @ {config.OLLAMA_URL}")

    rows, ok_ids = [], set()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=config.HEADLESS)
        page = browser.new_context(user_agent=config.USER_AGENT, locale="zh-CN").new_page()

        print("== 租房：收集列表 ==")
        items = scraper.collect_rental_links(page, history)
        if args.limit:
            items = items[: args.limit]
        print(f"本次待处理 {len(items)} 条")

        for n, item in enumerate(items, 1):
            print(f"[{n}/{len(items)}] {item['url']}")
            try:
                text = scraper.fetch_rental_detail(page, item["url"])
            except Exception as e:  # 单条失败不影响其他房源
                print(f"    打开详情页失败，跳过：{e}")
                continue

            if args.dry_run:
                print("-" * 40 + f"\n{text}\n" + "-" * 40 + f"\n（共 {len(text)} 字）")
                continue

            t0 = time.time()
            try:
                house = pipeline.process_listing(text)
            except Exception as e:
                print(f"    模型处理失败，跳过（下次运行会重试）：{e}")
                continue

            review = "  ⚠️需复核" if house["needs_review"] else ""
            price = f"${house['price']:.0f}" if house["price"] else "价格未知"
            print(f"    {house['score']} 分 | {price} | {house['title']}"
                  f"（模型用时 {time.time() - t0:.0f} 秒）{review}")
            rows.append({
                **house,
                "listing_type": "租房",
                "model": config.OLLAMA_MODEL,
                "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "station": item["station"],
                "url": item["url"],
                "id": item["id"],
            })
            ok_ids.add(item["id"])

        browser.close()

    if args.dry_run:
        print("dry-run 结束，没有写入任何文件。")
        return

    storage.append_to_excel(rows)
    storage.save_history(history | ok_ids)  # 只记录成功处理的，失败的下次再试
    print(f"完成：新增 {len(rows)} 条，已写入 {config.EXCEL_FILE}")


if __name__ == "__main__":
    main()
