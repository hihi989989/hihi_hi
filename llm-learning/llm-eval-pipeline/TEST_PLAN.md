# 测试计划与需求覆盖

> 由 `llm-eval-pipeline/plan.py` 生成：模型 `gemma2:9b`，2026-11-30 17:21。测试点和覆盖关系都是**模型的初稿，需要人工审阅**。

- 测试点 25 个：自动 25，人工 0，不适用 0
- 已有测试覆盖：自动测试点 **18/25**，全部（不含不适用）**18/25**
- 需求原文：拼接 R-07, R-08, R-11, R-12, R-13, R-14, R-15, R-16, R-17, R-18, R-19, R-23；找不到 无

| 编号 | 优先级 | 需求原文 | 测试点 | 方式 | 状态 | 对应测试 | 说明 |
|---|---|---|---|---|---|---|---|
| R-01 | P0 | 目标平台：加国无忧房屋频道（house.51.ca），第一阶段先针对这一个网站编写完整逻辑。 | 工具采集数据仅限于 house.51.ca 网站。 | 自动 | ❌ 未覆盖 | — | 现有测试集中没有针对工具采集数据范围的测试。 |
| R-02 | P0 | 业务类型与筛选条件：   * 类型：买房和租房都要采集（两类分别抓取、分别标记） | 工具能够区分并分别采集买房和租房信息。 | 自动 | ❌ 未覆盖 | — | 现有测试集中没有直接验证工具对买房和租房信息的区分能力。 |
| R-03 | P1 | 区域：多伦多 Midtown（包括 Yonge & Eglinton、Davisville、Mount Pleasant、Forest Hill 等周边社区） | 工具采集的多伦多房源信息均位于 Midtown 区域。 | 自动 | ❌ 未覆盖 | — | 现有测试集中没有针对房源区域的测试。 |
| R-04 | P1 | 预算：     * 买房：挂牌总价不超过 100 万加元（≤ $1,000,000 CAD）     * 租房：月租不超过 3,000 加元（≤ $3,000 CAD/月） | 工具采集的买房信息挂牌总价不超过 100 万加元，租房信息月租不超过 3,000 加元。 | 自动 | ✅ 已覆盖 | `test_price_comes_from_code_not_model`<br>`test_hallucinated_point_goes_to_review` | 这两个测试函数都涉及到价格信息的提取和验证，能够覆盖测试点中关于买房信息挂牌总价不超过 100 万加元以及租房信息月租不超过 3,000 加元的测试需求。 |
| R-05 | P1 | 采集频率与数量：每天运行一次，按“最新发布”排序，买房、租房各抓取前 20 条新房源（每天最多 40 条）。 | 工具每天运行一次，并按“最新发布”排序，分别抓取买房和租房的前 20 条新房源。 | 自动 | ❌ 未覆盖 | — | 现有测试集中没有函数直接验证工具每天运行一次并按“最新发布”排序抓取新房源的行为。 |
| R-06 | P2 | 采集方式要求：   * 使用 Playwright（无头模式可配置开关，方便我前期肉眼调试）模拟真实浏览器访问。 | 工具使用 Playwright 模拟真实浏览器访问网页。 | 自动 | ❌ 未覆盖 | — | 现有测试集中没有直接验证使用 Playwright 模拟浏览器访问网页的测试。 |
| R-07 | P2 | 采集方式要求：   * 列表页翻页和进入详情页之间，必须设置随机等待时间（3-6秒），并设置合理的 User-Agent 防止触发反爬。 ⚠拼接原文 | 工具在列表页翻页和进入详情页之间设置 3-6 秒的随机等待时间，并使用合理的 User-Agent。 | 自动 | ❌ 未覆盖 | — | 现有测试集中没有针对工具在列表页翻页和进入详情页之间设置随机等待时间的测试。 |
| R-08 | P2 | 采集方式要求：   * 只提取房源详情页的主体纯文本（`inner_text`），过滤掉页眉、页脚和广告推荐，以节省大模型 Token 消耗。 ⚠拼接原文 | 工具只提取房源详情页主体纯文本，并过滤掉页眉、页脚和广告推荐。 | 自动 | ✅ 已覆盖 | `test_parse_fields_matches_page`<br>`test_description_extracted_and_clean` | 这两个测试函数都检查了代码是否能正确提取房源详情页主体文本，并过滤掉其他内容。 |
| R-09 | P0 | 请使用 `openai` 兼容 SDK 调用阿里云百炼（DashScope）的 `qwen-plus` 模型，将抓取到的房源纯文本发送给模型，开启 JSON Mode，强制要求严格按以下字段结构输出： | 工具使用 `openai` 兼容 SDK 调用阿里云百炼（DashScope）的 `qwen-plus` 模型，并开启 JSON Mode。 | 自动 | ❌ 未覆盖 | — | 现有测试集中没有针对 `openai` 兼容 SDK 调用阿里云百炼（DashScope）的 `qwen-plus` 模型，并开启 JSON Mode 的测试。 |
| R-10 | P0 | 请使用 `openai` 兼容 SDK 调用阿里云百炼（DashScope）的 `qwen-plus` 模型，将抓取到的房源纯文本发送给模型，开启 JSON Mode，强制要求严格按以下字段结构输出： * **基础信息**：   * `listing_type`: 房源类型，只能是“买房”或“租房”（买房的 `price` 是总价，租房的 `price` 是月租，Excel 里按此列区分） | 模型输出包含 `listing_type` 字段，且值为“买房”或“租房”。 | 自动 | ✅ 已覆盖 | `test_valid_analysis_passes`<br>`test_invalid_analysis_rejected` | 这两个测试函数检查模型输出的格式，包括 `listing_type` 字段的值是否为“买房”或“租房”。 |
| R-11 | P0 | 请使用 `openai` 兼容 SDK 调用阿里云百炼（DashScope）的 `qwen-plus` 模型，将抓取到的房源纯文本发送给模型，开启 JSON Mode，强制要求严格按以下字段结构输出： * **基础信息**：   * `title`: 房源标题 ⚠拼接原文 | 模型输出包含 `title` 字段，且值为房源标题。 | 自动 | ✅ 已覆盖 | `test_valid_analysis_passes`<br>`test_invalid_analysis_rejected` | 这两个测试函数检查模型输出的格式，其中包含 `title` 字段。 |
| R-12 | P0 | 请使用 `openai` 兼容 SDK 调用阿里云百炼（DashScope）的 `qwen-plus` 模型，将抓取到的房源纯文本发送给模型，开启 JSON Mode，强制要求严格按以下字段结构输出： * **基础信息**：   * `address`: 详细地址或交叉路口 ⚠拼接原文 | 模型输出包含 `address` 字段，且值为房源详细地址或交叉路口。 | 自动 | ✅ 已覆盖 | `test_valid_analysis_passes`<br>`test_invalid_analysis_rejected` | 这两个测试函数可以验证模型输出是否包含address字段，并检查其值是否为房源详细地址或交叉路口。 |
| R-13 | P0 | 请使用 `openai` 兼容 SDK 调用阿里云百炼（DashScope）的 `qwen-plus` 模型，将抓取到的房源纯文本发送给模型，开启 JSON Mode，强制要求严格按以下字段结构输出： * **基础信息**：   * `price`: 挂牌价格或月租金（提取为纯数字，方便后续 Excel 排序） ⚠拼接原文 | 模型输出包含 `price` 字段，且值为房源挂牌价格或月租金，格式为纯数字。 | 自动 | ✅ 已覆盖 | `test_price_comes_from_code_not_model` | 该测试点验证了模型输出中是否包含 `price` 字段，且值为房源挂牌价格或月租金，格式为纯数字。 |
| R-14 | P0 | 请使用 `openai` 兼容 SDK 调用阿里云百炼（DashScope）的 `qwen-plus` 模型，将抓取到的房源纯文本发送给模型，开启 JSON Mode，强制要求严格按以下字段结构输出： * **基础信息**：   * `fees_or_tax`: 物业管理费（Condo Fee）或地税（如未提及填“未说明”） ⚠拼接原文 | 模型输出包含 `fees_or_tax` 字段，且值为房源物业管理费或地税，若未提及则为“未说明”。 | 自动 | ✅ 已覆盖 | `test_valid_analysis_passes`<br>`test_invalid_analysis_rejected` | 这两个测试函数可以验证模型输出是否包含 `fees_or_tax` 字段，并检查其值是否为房源物业管理费或地税，或者“未说明”。 |
| R-15 | P0 | 请使用 `openai` 兼容 SDK 调用阿里云百炼（DashScope）的 `qwen-plus` 模型，将抓取到的房源纯文本发送给模型，开启 JSON Mode，强制要求严格按以下字段结构输出： * **基础信息**：   * `property_type`: 建筑类型（如 Condo, Townhouse, Detached 等） ⚠拼接原文 | 模型输出包含 `property_type` 字段，且值为房源建筑类型。 | 自动 | ✅ 已覆盖 | `test_valid_analysis_passes`<br>`test_invalid_analysis_rejected` | 这两个测试函数检查模型输出的格式，其中包含 `property_type` 字段。 |
| R-16 | P0 | 请使用 `openai` 兼容 SDK 调用阿里云百炼（DashScope）的 `qwen-plus` 模型，将抓取到的房源纯文本发送给模型，开启 JSON Mode，强制要求严格按以下字段结构输出： * **基础信息**：   * `bedrooms`: 卧室数（如 2 或 2+1） ⚠拼接原文 | 模型输出包含 `bedrooms` 字段，且值为房源卧室数。 | 自动 | ✅ 已覆盖 | `test_valid_analysis_passes`<br>`test_invalid_analysis_rejected` | 这两个测试函数检查模型输出的格式，其中包含 `bedrooms` 字段。 |
| R-17 | P0 | 请使用 `openai` 兼容 SDK 调用阿里云百炼（DashScope）的 `qwen-plus` 模型，将抓取到的房源纯文本发送给模型，开启 JSON Mode，强制要求严格按以下字段结构输出： * **基础信息**：   * `bathrooms`: 卫生间数 ⚠拼接原文 | 模型输出包含 `bathrooms` 字段，且值为房源卫生间数。 | 自动 | ✅ 已覆盖 | `test_valid_analysis_passes`<br>`test_invalid_analysis_rejected` | 这两个测试函数检查模型输出的格式，其中包含 `bathrooms` 字段。 |
| R-18 | P0 | 请使用 `openai` 兼容 SDK 调用阿里云百炼（DashScope）的 `qwen-plus` 模型，将抓取到的房源纯文本发送给模型，开启 JSON Mode，强制要求严格按以下字段结构输出： * **基础信息**：   * `parking`: 车位数 ⚠拼接原文 | 模型输出包含 `parking` 字段，且值为房源车位数。 | 自动 | ✅ 已覆盖 | `test_valid_analysis_passes`<br>`test_invalid_analysis_rejected` | 这两个测试函数检查模型输出的格式，包括 `parking` 字段 |
| R-19 | P0 | 请使用 `openai` 兼容 SDK 调用阿里云百炼（DashScope）的 `qwen-plus` 模型，将抓取到的房源纯文本发送给模型，开启 JSON Mode，强制要求严格按以下字段结构输出： * **基础信息**：   * `days_on_market`: 挂牌天数或发布时间 ⚠拼接原文 | 模型输出包含 `days_on_market` 字段，且值为房源挂牌天数或发布时间。 | 自动 | ✅ 已覆盖 | `test_valid_analysis_passes`<br>`test_invalid_analysis_rejected` | 这两个测试函数可以验证模型输出是否包含 `days_on_market` 字段，并且该字段的值是房源挂牌天数或发布时间。 |
| R-20 | P0 | 核心亮点提炼   * `highlights`: 用 3 个简短中文标签总结房屋优势（例如：近地铁站、包水电网、高层无遮挡）。 | 模型输出包含 `highlights` 字段，且值为 3 个简短中文标签，总结房屋优势。 | 自动 | ✅ 已覆盖 | `test_valid_analysis_passes`<br>`test_invalid_analysis_rejected` | 这两个测试函数可以验证模型输出的格式，包括 `highlights` 字段。 |
| R-21 | P0 | 潜在避坑点   * `red_flags`: 从描述中识别隐含缺点或限制条件（例如：地下室/半地下、无车位、租约未到期、朝向马路吵闹、需翻新）。 | 模型输出包含 `red_flags` 字段，且值为房源的潜在避坑点。 | 自动 | ✅ 已覆盖 | `test_valid_analysis_passes`<br>`test_invalid_analysis_rejected` | 这两个测试函数可以验证模型输出的格式，包括 `red_flags` 字段。 |
| R-22 | P0 | 性价比评估   * `score`: 结合多伦多 Midtown 区域市场行情，给出 1-10 分的推荐指数（纯数字）。 | 模型输出包含 `score` 字段，且值为 1-10 的整数，代表房源性价比。 | 自动 | ✅ 已覆盖 | `test_score_is_between_1_and_10` | 只有 `test_score_is_between_1_and_10` 直接测试了模型输出的 `score` 字段值范围。 |
| R-23 | P0 | 性价比评估   * `reason`: 一句话说明打分理由。 ⚠拼接原文 | 模型输出包含 `reason` 字段，且值为一句话，说明房源评分理由。 | 自动 | ✅ 已覆盖 | `test_valid_analysis_passes`<br>`test_invalid_analysis_rejected` | 这两个测试函数可以验证模型输出的格式，包括是否包含 `reason` 字段。 |
| R-24 | P1 | 去重机制   * 通过房源详情页的 URL 或唯一 ID 进行比对，本地维护一个记录已抓取 ID 的文件（如 `history.json`），已抓取过的房源直接跳过，不重复调用 Qwen API。 | 工具使用 `history.json` 文件进行去重，避免重复采集已抓取的房源信息。 | 自动 | ✅ 已覆盖 | `test_history_roundtrip`<br>`test_reposted_listing_is_deduplicated` | 这两个测试分别验证了 `history.json` 文件的读写功能以及去重效果。 |
| R-25 | P1 | 最终输出   * 将每天新增并整理好的数据，自动追加保存到本地的 `midtown_houses.xlsx` 文件中，并保留房源原始链接方便我点击查看。 | 工具将每天新增的房源信息保存到 `midtown_houses.xlsx` 文件中，并保留房源原始链接。 | 自动 | ✅ 已覆盖 | `test_history_roundtrip`<br>`test_excel_appends_not_overwrites` | 这两个测试能验证房源信息被保存到 `midtown_houses.xlsx` 文件中，并保留原始链接。 |

## 审阅时重点看
1. 有没有漏掉的需求（模型只列出了它看到的）。
2. ❌ 未覆盖的是否真的需要补测试。
3. ✅ 已覆盖的测试是否真的能证明测试点成立（模型可能把“沾边”当成覆盖）。
