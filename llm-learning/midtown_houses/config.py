"""所有可调参数集中在这里。网站改版时，优先检查本文件的 URL 和选择器。"""
import os

# ---------------- 浏览器 ----------------
# 前期调试设为 False，可以看到浏览器窗口；稳定后改回 True
HEADLESS = os.getenv("HEADLESS", "true").lower() != "false"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
WAIT_MIN_SEC, WAIT_MAX_SEC = 3, 6          # 每次翻页/进详情页前随机等待
PAGE_TIMEOUT_MS = 30_000

# ---------------- 租房 ----------------
RENT_ENABLED = True
RENT_MAX_PRICE = 3000                      # 月租上限（加元）
RENT_MAX_NEW = 20                          # 每天最多新增条数
RENT_MAX_PAGES_PER_STATION = 3             # 每个地铁站最多翻几页
# 网站没有 "Midtown" 这个区域选项，所以按 Midtown 的 1 号线地铁站分别搜索。
# 编号是网站内部的 geoIds，已在 2026-11-30 核对过名称。
MIDTOWN_STATIONS = {
    "Lawrence": 5650,
    "Eglinton": 5651,
    "Davisville": 5652,
    "St. Clair": 5653,
}
# {geo_id} {price} {page} 会被代码替换。sortBy=update-time&sortOrder=desc 即“最新发布”
RENT_LIST_URL = (
    "https://house.51.ca/rental?page={page}&sortBy=update-time&sortOrder=desc"
    "&priceRange=%28%2C{price}%5D&geoIds={geo_id}&geoIdType=metro"
)

# ---------------- 买房 ----------------
# 买房（MLS）房源需要登录并同意 MLS 使用条款才能查看，见 README“买房部分”。
BUY_ENABLED = False
BUY_MAX_PRICE = 1_000_000
BUY_MAX_NEW = 20

# ---------------- CSS 选择器（网站改版时改这里）----------------
SEL_LIST_ITEM = "a.wg51__rental-list-item"           # 列表页：每条房源（不含广告位）
SEL_DETAIL_MAIN = "div.rental-main-info-box"         # 详情页：标题/价格/地址/出租类型
SEL_DETAIL_ROWS = "div.rental-detail-container > div > div.row"  # 详情页：各个信息区块
DETAIL_ROW_KEEP = ("房屋信息", "房屋细则")             # 只保留以这些字开头的区块

# ---------------- 本地模型（dw-server 上的 Ollama）----------------
# Ollama 只监听服务器本机 127.0.0.1:11434。在你电脑上先开 SSH 隧道：
#   ssh -N -L 11434:127.0.0.1:11434 dw-server
# 之后访问 localhost:11434 就等于访问服务器上的 Ollama。
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
# 2026-11-30 从 qwen2.5:3b 换成 7b：裁判实验中 7b 准确率 93% vs 3b 80%，每次约慢 2.4 倍。
# 想换回更快的 3b：$env:OLLAMA_MODEL = "qwen2.5:3b"
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
OLLAMA_TIMEOUT_SEC = 300                   # CPU 推理慢，单条最多等 5 分钟
OLLAMA_NUM_CTX = 4096                      # 上下文长度；房源文本一般 1000 token 以内
LLM_MAX_RETRIES = 2                        # JSON 校验失败后最多重试次数

# ---------------- 规则打分（代码算，不让模型拍脑袋）----------------
SCORE_NEAR_SUBWAY_WORDS = ("地铁", "subway", "station")
SCORE_GOOD_WORDS = ("整套", "独厨", "独卫", "独厕", "包水", "包电", "包网", "车位", "阳台")

# ---------------- 输出 ----------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HISTORY_FILE = os.path.join(BASE_DIR, "history.json")
EXCEL_FILE = os.path.join(BASE_DIR, "midtown_houses.xlsx")
