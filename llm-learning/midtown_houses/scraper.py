"""网页采集：列表页拿链接，详情页拿正文纯文本。"""
import random
import re
import time
from urllib.parse import urljoin

from playwright.sync_api import Page

import config

BASE = "https://house.51.ca"


def polite_wait():
    """随机等待 3-6 秒，降低访问频率，对网站友好，也不容易被拦截。"""
    time.sleep(random.uniform(config.WAIT_MIN_SEC, config.WAIT_MAX_SEC))


def listing_id(url: str) -> str:
    """从详情页 URL 取出房源唯一 ID，例如 .../toronto-downtown/299359 -> rent-299359"""
    m = re.search(r"/(\d+)(?:\?|$)", url)
    return f"rent-{m.group(1)}" if m else url


def collect_rental_links(page: Page, seen_ids: set) -> list[dict]:
    """按 Midtown 各地铁站搜索租房列表，返回最多 RENT_MAX_NEW 条“没抓过”的房源。

    每个站点的结果已按“最新发布”排序；多个站点之间轮流取一条，
    避免某一个站的房源占满 20 个名额。
    """
    per_station: dict[str, list[dict]] = {}
    for name, geo_id in config.MIDTOWN_STATIONS.items():
        items: list[dict] = []
        last_page_ids: set = set()
        for page_no in range(1, config.RENT_MAX_PAGES_PER_STATION + 1):
            url = config.RENT_LIST_URL.format(
                page=page_no, price=config.RENT_MAX_PRICE, geo_id=geo_id
            )
            polite_wait()
            page.goto(url, timeout=config.PAGE_TIMEOUT_MS)
            anchors = page.locator(config.SEL_LIST_ITEM)
            count = anchors.count()
            before = len(items)
            page_ids = set()
            for i in range(count):
                href = anchors.nth(i).get_attribute("href") or ""
                full = urljoin(BASE, href.split("?")[0])  # 去掉跟踪参数
                lid = listing_id(full)
                page_ids.add(lid)
                if lid in seen_ids or any(x["id"] == lid for x in items):
                    continue
                items.append({"id": lid, "url": full, "station": name})
            print(f"  [{name}] 第 {page_no} 页：{count} 条，累计未抓过 {len(items)} 条")
            # 没有结果、已经够数、或这一页和上一页完全一样（结果只有一页时网站会重复返回第 1 页）就停止翻页
            if count == 0 or len(items) >= config.RENT_MAX_NEW or page_ids == last_page_ids:
                break
            last_page_ids = page_ids
        per_station[name] = items

    # 轮流合并，跨站点去重
    merged: list[dict] = []
    picked = set()
    while len(merged) < config.RENT_MAX_NEW and any(per_station.values()):
        for name in list(per_station):
            if not per_station[name]:
                continue
            item = per_station[name].pop(0)
            if item["id"] not in picked:
                picked.add(item["id"])
                merged.append(item)
            if len(merged) >= config.RENT_MAX_NEW:
                break
    return merged


# 发布者的联系方式（姓名/电话/微信/邮箱）不需要也不应该发给大模型，在这里截掉
_CONTACT_CUT = re.compile(r"联\s*系\s*人[:：].*", re.S)
_PHONE = re.compile(r"\b\d{3}[-\s]?\d{3}[-\s]?[\dx]{4}\b", re.I)
_WECHAT = re.compile(r"(微信|wechat|vx|v信)[^\n]{0,30}", re.I)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def clean_text(text: str, cut_contact_block: bool = False) -> str:
    # 标题区里“联系人”之后全是联系方式，整段截掉；正文区块不能这样截，否则会把描述一起删掉
    if cut_contact_block:
        text = _CONTACT_CUT.sub("", text)
    text = _PHONE.sub("[电话已隐藏]", text)
    text = _WECHAT.sub("[联系方式已隐藏]", text)
    text = _EMAIL.sub("[邮箱已隐藏]", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def _after_label(text: str, label: str) -> str:
    """取“标签：值”的值；值可能在同一行，也可能在下一行。找不到返回“未说明”。"""
    pattern = r"\s*".join(map(re.escape, label)) + r"\s*[：:][ \t]*\n?[ \t]*([^\n]+)"
    m = re.search(pattern, text)
    return m.group(1).strip() if m else "未说明"


def _section(lines: list[str], start: str, ends: tuple[str, ...]) -> list[str]:
    """取 start 那一行之后、遇到任何一个 ends 之前的所有行。"""
    out, inside = [], False
    for line in lines:
        if inside and line in ends:
            break
        if inside:
            out.append(line)
        elif line == start:
            inside = True
    return out


def parse_fields(text: str) -> dict:
    """第 0 层：网页上本来就规整的字段，直接用代码读取，不交给模型。

    输入是 fetch_rental_detail 返回的文本；纯函数，可以用保存的文本离线测试。
    """
    text = text.replace("\xa0", " ")
    lines = [l.strip() for l in text.splitlines() if l.strip()]

    title = next((l for l in lines if not re.fullmatch(r"认\s*证\s*房\s*源", l)), "未说明")

    price, fees = None, "未说明"
    m = re.search(r"\$\s*([\d,]+)\s*/\s*月[ \t]*([^\n]*)", text)
    if m:
        price = float(m.group(1).replace(",", ""))
        fees = m.group(2).strip() or "未说明"

    m = re.search(r"(\d{4}-\d{2}-\d{2})\s*更新", text)
    updated = m.group(1) if m else "未说明"

    address = "未说明"
    if "查看地图" in lines:
        address = lines[lines.index("查看地图") - 1]

    def join(items):
        return "、".join(i.strip() for i in items if i.strip()) or "未说明"

    return {
        "title": title,
        "price": price,
        "fees": fees,
        "updated_at": updated,
        "address": address,
        "rental_type": _after_label(text, "出租类型"),
        "min_lease": _after_label(text, "最低租期"),
        "move_in": _after_label(text, "入住时间"),
        "property_type": _after_label(text, "物业类型"),
        "rooms": _after_label(text, "房间情况"),
        "parking": _after_label(text, "车位"),
        "kitchen_bath": _after_label(text, "厨卫情况"),
        "floor": _after_label(text, "所在楼层"),
        "size": _after_label(text, "使用面积"),
        "features": join(_section(lines, "房源特色", ("详细介绍", "房屋细则"))),
        "tenants": join(re.split(r"\s{2,}", " ".join(_section(lines, "出租对象", ("租客要求",))))),
        "tenant_rules": join(re.split(r"\s{2,}", " ".join(_section(lines, "租客要求", ())))),
        "description": "\n".join(_section(lines, "详细介绍", ("房屋细则",))),
    }


def fetch_rental_detail(page: Page, url: str) -> str:
    """打开详情页，只取主体信息（标题区 + 房屋信息 + 房屋细则），
    不要页眉、页脚、广告和“附近相似房源”，节省 token。"""
    polite_wait()
    page.goto(url, timeout=config.PAGE_TIMEOUT_MS)
    page.wait_for_selector(config.SEL_DETAIL_MAIN, timeout=config.PAGE_TIMEOUT_MS)

    main = page.locator(config.SEL_DETAIL_MAIN).first.inner_text()
    parts = [clean_text(main, cut_contact_block=True)]
    rows = page.locator(config.SEL_DETAIL_ROWS)
    for i in range(rows.count()):
        t = rows.nth(i).inner_text().strip()
        if t.startswith(config.DETAIL_ROW_KEEP):
            parts.append(clean_text(t))
    return "\n".join(parts)
