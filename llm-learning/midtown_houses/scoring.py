"""模型输出的后处理 + 规则打分：完全由代码计算，结果可解释、可重复、可测试。

后处理（apply_rules）：
  · 清洗标题里的 <> 【】 等符号（模型会模仿提示词里的 <listing> 标签）
  · 用代码从原文识别关键缺点（地下室/单间/合租），补进 red_flags —— 不依赖模型是否注意到
  · 去掉模型误判成缺点的优点（如“近大学”）

打分（score_house），满分 10 分，从 5 分起加减：
  价格：每低于预算 10% 加 1 分（最多 +3）；超预算或价格未知 -2
  地铁：文本提到地铁 +1
  条件：整套/独厨独卫/包费用/车位/阳台，每项 +0.5（最多 +2）
  硬伤：地下室 -2，单间/合租 -1（代码识别，单独计算）
  其他避坑点：每条 -0.5（最多 -2）
"""
import re

import config

# 代码直接识别的硬伤：原文关键词 -> (标签, 扣分)
HARD_FLAGS = {
    "地下室": ("地下室", 2),
    "半地下": ("地下室", 2),
    "basement": ("地下室", 2),
    "单间": ("单间（非整套）", 1),
    "合租": ("合租", 1),
    # 不用英文 "share"：会误伤 "shared laundry" 这类说法
}
# 这些是优点，模型如果把它们放进 red_flags 就删掉
POSITIVE_TAGS = ("近地铁", "近大学", "近学校", "costco", "华人超市", "包水", "包电", "包网",
                 "配套家具", "高速上网", "健身房", "泳池", "阳台", "采光", "认证房源")


def clean_title(title: str) -> str:
    return re.sub(r"[<>《》【】\[\]\"“”]", "", title or "").strip()


def detect_hard_flags(raw_text: str) -> list[str]:
    text = raw_text.lower()
    labels = []
    for word, (label, _) in HARD_FLAGS.items():
        if word in text and label not in labels:
            labels.append(label)
    return labels


SHARED_WORDS = ("室友", "共用", "共享客厅", "共享厨房", "合租", "合住")


def apply_rules(house: dict, raw_text: str, shared_living: bool = False) -> dict:
    """返回清洗后的 house（不修改原对象）。

    shared_living：模型读描述后判断“要和别人合住”。只有描述里确实出现合住相关的字，
    才采纳并加上“合租”标签（模型判断 + 代码佐证，两者都满足才算）。
    """
    house = dict(house)
    house["title"] = clean_title(house.get("title", ""))
    hard = detect_hard_flags(raw_text)
    if shared_living and any(w in raw_text for w in SHARED_WORDS) and "合租" not in hard:
        hard.append("合租")
    model_flags = [
        f for f in (house.get("red_flags") or [])
        if not any(p in f.lower() for p in POSITIVE_TAGS)          # 去掉误判的优点
        and not any(h.split("（")[0] in f for h in hard)            # 和代码识别的重复就不要
    ]
    house["red_flags"] = hard + model_flags
    return house


def score_house(house: dict, raw_text: str, budget: float = None) -> tuple[int, str]:
    """house 应先经过 apply_rules。"""
    budget = budget or config.RENT_MAX_PRICE
    score, reasons = 5.0, []

    price = house.get("price")
    if not price or price <= 0:
        score -= 2
        reasons.append("价格未知 -2")
    elif price > budget:
        score -= 2
        reasons.append(f"超预算 ${price:.0f} -2")
    else:
        bonus = min(3, int((budget - price) / budget * 10))
        if bonus:
            score += bonus
            reasons.append(f"低于预算 {int((budget - price) / budget * 100)}% +{bonus}")

    text = raw_text.lower()
    if any(w in text for w in config.SCORE_NEAR_SUBWAY_WORDS):
        score += 1
        reasons.append("近地铁 +1")

    # 也要覆盖“没有停车位”“不提供车位”这类写法
    positive_text = re.sub(r"(无|没有|不含|不提供|不包)\s*(停?车位|阳台|水|电|网)", "", raw_text)
    good = [w for w in config.SCORE_GOOD_WORDS if w in positive_text]
    if good:
        bonus = min(2.0, 0.5 * len(good))
        score += bonus
        reasons.append(f"{'/'.join(good)} +{bonus:g}")

    # 硬伤：按代码识别的标签扣分
    hard_labels = {label: pts for label, pts in HARD_FLAGS.values()}
    flags = house.get("red_flags") or []
    for f in flags:
        if f in hard_labels:
            score -= hard_labels[f]
            reasons.append(f"{f} -{hard_labels[f]}")
    others = [f for f in flags if f not in hard_labels]
    if others:
        penalty = min(2.0, 0.5 * len(others))
        score -= penalty
        reasons.append(f"{len(others)} 个其他限制 -{penalty:g}")

    final = max(1, min(10, round(score)))
    return final, "；".join(reasons) or "无加减分"
