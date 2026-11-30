"""去重记录（history.json）和 Excel 输出。"""
import json
import os
import re

import pandas as pd
from openpyxl import load_workbook

import config

COLUMNS = [
    # 结果
    "scraped_at", "listing_type", "score", "reason", "needs_review",
    # 代码直接读取的字段（第 0 层）
    "title", "price", "fees", "address", "rental_type", "property_type", "rooms",
    "kitchen_bath", "parking", "floor", "size", "min_lease", "move_in", "updated_at",
    "tenants", "tenant_rules", "features",
    # 模型读描述得出、并通过引文核对的（第 1、2 层）
    "highlights", "red_flags", "unverified",
    # 其他
    "station", "model", "url", "id",
]


def load_history() -> set:
    if not os.path.exists(config.HISTORY_FILE):
        return set()
    with open(config.HISTORY_FILE, encoding="utf-8") as f:
        return set(json.load(f))


def save_history(ids: set) -> None:
    with open(config.HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(ids), f, ensure_ascii=False, indent=2)


def _norm(v) -> str:
    """比较用：去掉空格、符号，统一小写。"""
    return re.sub(r"[\s<>()（）/,，.]", "", str(v)).lower()


def drop_duplicate_listings(df: pd.DataFrame) -> pd.DataFrame:
    """同一房东重复发帖时 ID 不同，但标题、价格、地址一样，只保留最早的一条。"""
    key = df["title"].map(_norm) + "|" + df["price"].map(_norm) + "|" + df["address"].map(_norm)
    return df[~key.duplicated(keep="first")].reset_index(drop=True)


def append_to_excel(rows: list[dict]) -> None:
    """把新数据追加到 Excel；列表字段转成“、”分隔的文字；链接做成可点击的超链接。"""
    if not rows:
        return
    new = pd.DataFrame(rows)
    for col in ("highlights", "red_flags"):
        new[col] = new[col].apply(lambda v: "、".join(v) if isinstance(v, list) else v)
    new = new.reindex(columns=COLUMNS)

    if os.path.exists(config.EXCEL_FILE):
        old = pd.read_excel(config.EXCEL_FILE)
        new = pd.concat([old, new], ignore_index=True)
    before = len(new)
    new = drop_duplicate_listings(new)
    if len(new) < before:
        print(f"  去掉 {before - len(new)} 条重复发布的房源（标题+价格+地址相同）")
    new.to_excel(config.EXCEL_FILE, index=False)

    # 把 url 列变成可点击链接，并调一下列宽
    wb = load_workbook(config.EXCEL_FILE)
    ws = wb.active
    url_col = COLUMNS.index("url") + 1
    for r in range(2, ws.max_row + 1):
        cell = ws.cell(row=r, column=url_col)
        if cell.value:
            cell.hyperlink = cell.value
            cell.style = "Hyperlink"
    widths = {"title": 30, "address": 28, "highlights": 30, "red_flags": 30, "reason": 40, "url": 45}
    for i, name in enumerate(COLUMNS, start=1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = widths.get(name, 12)
    ws.freeze_panes = "A2"
    wb.save(config.EXCEL_FILE)
