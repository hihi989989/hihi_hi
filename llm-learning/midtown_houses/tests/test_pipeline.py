"""测这个工具本身。全部离线运行：不访问网站，不调用模型。

- fixtures/listings.json 是 5 条真实房源网页文本（联系方式已隐藏），用来测代码解析
- 模型输出用假数据代替；AI 每次输出都可能不同，所以断言“结构和规则”，不比对具体文字
"""
import json
import os
import sys

import pandas as pd
import pytest
from pydantic import ValidationError

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import config  # noqa: E402
import llm  # noqa: E402
import pipeline  # noqa: E402
import scoring  # noqa: E402
import scraper  # noqa: E402
import storage  # noqa: E402

LISTINGS = json.load(open(os.path.join(HERE, "fixtures", "listings.json"), encoding="utf-8"))


# ---------- 1. 第 0 层：代码解析真实网页文本 ----------
# 期望值是人工对照原网页核对过的
EXPECTED = {
    "299359": {"price": 2600, "fees": "包水", "parking": "无车位", "property_type": "公寓",
               "rental_type": "整套", "floor": "32层", "updated_at": "2026-11-13"},
    "214914": {"price": 2050, "fees": "包水/电/网", "parking": "无车位", "property_type": "公寓",
               "rental_type": "整套", "floor": "29层", "size": "400平方英尺"},
    "588493": {"price": 850, "property_type": "独立屋", "floor": "分门地下室", "rental_type": "套间"},
    "465049": {"price": 1280, "rental_type": "单间", "updated_at": "2024-09-01",
               "tenant_rules": "不吸烟、不养宠物、少煮食"},
    "686489": {"price": 1000, "rooms": "1 Den", "rental_type": "单间", "min_lease": "6个月"},
}


@pytest.mark.parametrize("lid", EXPECTED)
def test_parse_fields_matches_page(lid):
    fields = scraper.parse_fields(LISTINGS[lid])
    for key, value in EXPECTED[lid].items():
        assert fields[key] == value, f"{lid}.{key}"


@pytest.mark.parametrize("lid", LISTINGS)
def test_description_extracted_and_clean(lid):
    desc = scraper.parse_fields(LISTINGS[lid])["description"]
    assert desc, "详细介绍不能为空"
    for section in ("房屋信息", "房屋细则", "出租对象", "物业类型"):
        assert section not in desc, "描述里不应混入其他区块"


def test_missing_label_gives_default():
    fields = scraper.parse_fields("公寓 1房\n$1,500 /月\n")
    assert fields["parking"] == "未说明" and fields["description"] == ""


# ---------- 2. 第 1 层：模型输出的格式 ----------
GOOD = {
    "highlights": [{"text": "近地铁", "quote": "步行至 Eglinton 地铁站（1号线）"}],
    "red_flags": [{"text": "需付首末月", "quote": "需付首末月租金"}],
    "shared_living": False,
}


def test_valid_analysis_passes():
    assert llm.DescAnalysis.model_validate(GOOD).highlights[0].text == "近地铁"


@pytest.mark.parametrize("bad", [
    {**GOOD, "highlights": [{"text": "近地铁"}]},                    # 缺引文
    {**GOOD, "highlights": [{"text": "", "quote": "x"}]},            # 空标签
    {**GOOD, "highlights": [GOOD["highlights"][0]] * 4},             # 超过 3 个
    {k: v for k, v in GOOD.items() if k != "shared_living"},         # 缺字段
])
def test_invalid_analysis_rejected(bad):
    with pytest.raises(ValidationError):
        llm.DescAnalysis.model_validate(bad)


def test_empty_description_skips_model(monkeypatch):
    monkeypatch.setattr(llm, "_chat", lambda *a, **k: pytest.fail("不应调用模型"))
    assert llm.analyze_description("  ").highlights == []


# ---------- 3. 第 2 层：代码核对引文 ----------
DESC = "位于 Midtown 核心 Yonge & Eglinton 的明亮两室两卫公寓。\n- 需付首末月租金"


def test_real_quote_passes_even_with_punctuation_changes():
    ok, bad = llm.verify_quotes([llm.Point(text="明亮", quote="明亮两室两卫公寓")], DESC)
    assert ok == ["明亮"] and bad == []


def test_invented_quote_fails():
    # 模拟幻觉：引文在原文里根本不存在
    ok, bad = llm.verify_quotes([llm.Point(text="近公园", quote="步行 3 分钟到公园")], DESC)
    assert ok == [] and bad[0]["text"] == "近公园"


# ---------- 4. 整条流程（用假模型）----------
def fake_analyze(highlights=(), flags=(), shared=False):
    def _f(desc):
        return llm.DescAnalysis(
            highlights=[llm.Point(text=t, quote=q) for t, q in highlights],
            red_flags=[llm.Point(text=t, quote=q) for t, q in flags],
            shared_living=shared)
    return _f


def test_price_comes_from_code_not_model():
    # 模型不再输出价格；即使模型什么都没给，价格也来自网页
    row = pipeline.process_listing(LISTINGS["299359"], analyze=fake_analyze())
    assert row["price"] == 2600 and row["parking"] == "无车位"


def test_hallucinated_point_goes_to_review():
    row = pipeline.process_listing(LISTINGS["299359"], analyze=fake_analyze(
        highlights=[("明亮", "明亮两室两卫公寓"), ("近公园", "步行 3 分钟到公园")]))
    assert row["highlights"] == ["明亮"]
    assert "近公园" in row["unverified"] and row["needs_review"] == "是"


def test_shared_living_needs_model_and_text_evidence():
    # 686489 描述里写了“共享客厅、厨房”“找女室友”，表单却写“独用厨房”
    row = pipeline.process_listing(LISTINGS["686489"], analyze=fake_analyze(shared=True))
    assert "合租" in row["red_flags"]
    # 描述里没有合住相关的字时，模型说合租也不采纳
    row = pipeline.process_listing(LISTINGS["299359"], analyze=fake_analyze(shared=True))
    assert "合租" not in row["red_flags"]


def test_basement_detected_by_code():
    row = pipeline.process_listing(LISTINGS["588493"], analyze=fake_analyze())
    assert "地下室" in row["red_flags"] and "地下室 -2" in row["reason"]


# ---------- 5. 打分规则 ----------
BASE = {"price": 2600, "red_flags": []}
TEXT = "公寓 20层2房1厅 独厨独厕 $2,600 /月 包水 近地铁 出租类型：整套"


def test_score_is_between_1_and_10():
    for price in (None, 0, 500, 2999, 3000, 9999):
        s, reason = scoring.score_house({**BASE, "price": price}, TEXT)
        assert 1 <= s <= 10 and reason


def test_cheaper_scores_higher():
    assert scoring.score_house({**BASE, "price": 1500}, TEXT)[0] > scoring.score_house({**BASE, "price": 2950}, TEXT)[0]


def test_over_budget_is_penalised():
    assert "超预算" in scoring.score_house({**BASE, "price": 3500}, TEXT)[1]


@pytest.mark.parametrize("text", ["公寓 无车位", "微波炉 ***没有停车位***", "不提供车位", "无阳台"])
def test_negated_features_earn_no_bonus(text):
    _, reason = scoring.score_house(BASE, text)
    assert "车位" not in reason and "阳台" not in reason


def test_real_parking_still_earns_bonus():
    assert "车位" in scoring.score_house(BASE, "公寓 含1个地下车位")[1]


def test_positive_tags_removed_from_red_flags():
    house = scoring.apply_rules({**BASE, "title": "x", "red_flags": ["近大学", "不养宠物"]}, TEXT)
    assert house["red_flags"] == ["不养宠物"]


@pytest.mark.parametrize("raw", ["<公寓 7层1房>", "【公寓 7层1房】", "  公寓 7层1房 "])
def test_title_symbols_cleaned(raw):
    assert scoring.clean_title(raw) == "公寓 7层1房"


# ---------- 6. 隐私：联系方式不能发给模型 ----------
def test_contact_info_removed():
    main = "公寓 $2,600 /月\n联 系 人：\n张三\n微信号：abc123\n647-555-0199"
    body = "详细介绍\n请电话 416 555 1234 或微信 wxid_888 或 a@b.com 联系"
    out = scraper.clean_text(main, cut_contact_block=True) + scraper.clean_text(body)
    for leaked in ("张三", "abc123", "647-555", "416 555", "wxid_888", "a@b.com"):
        assert leaked not in out
    assert "详细介绍" in out


def test_listing_id_from_url():
    assert scraper.listing_id("https://house.51.ca/rental/ontario/toronto/north-york/214914") == "rent-214914"


# ---------- 7. 去重和 Excel ----------
@pytest.fixture
def tmp_files(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "HISTORY_FILE", str(tmp_path / "history.json"))
    monkeypatch.setattr(config, "EXCEL_FILE", str(tmp_path / "out.xlsx"))
    return tmp_path


def _row(i, price=2600):
    row = pipeline.process_listing(LISTINGS["299359"], analyze=fake_analyze(highlights=[("明亮", "明亮两室两卫公寓")]))
    return {**row, "price": price, "listing_type": "租房", "model": "fake", "scraped_at": "2026-11-30 12:00",
            "station": "Eglinton", "url": f"https://house.51.ca/rental/x/{i}", "id": f"rent-{i}"}


def test_history_roundtrip(tmp_files):
    assert storage.load_history() == set()
    storage.save_history({"rent-1", "rent-2"})
    assert storage.load_history() == {"rent-1", "rent-2"}


def test_excel_appends_not_overwrites(tmp_files):
    storage.append_to_excel([_row(1, 2000), _row(2, 2001)])
    storage.append_to_excel([_row(3, 2002)])
    df = pd.read_excel(config.EXCEL_FILE)
    assert list(df["id"]) == ["rent-1", "rent-2", "rent-3"]
    assert list(df.columns) == storage.COLUMNS


def test_reposted_listing_is_deduplicated(tmp_files):
    storage.append_to_excel([_row(1), _row(2)])
    assert list(pd.read_excel(config.EXCEL_FILE)["id"]) == ["rent-1"]


def test_excel_url_is_clickable(tmp_files):
    from openpyxl import load_workbook
    storage.append_to_excel([_row(1)])
    ws = load_workbook(config.EXCEL_FILE).active
    assert ws.cell(row=2, column=storage.COLUMNS.index("url") + 1).hyperlink is not None
