# US Laptop Price Tracker (`laptop_price_tracker`)

自動化美國筆電價格追蹤工具，支援 **Best Buy、Amazon US、B&H Photo Video、Newegg、Micro Center** 五大電商。透過 **GitHub Actions** 定時抓取價格、累積歷史紀錄（CSV / JSON）、產生靜態價格趨勢儀表板（GitHub Pages），並在達到目標價或大幅降價時透過 **Discord / Telegram / Slack** 發送通知。

## 功能特色

- **支援 5 大美國電商**：
  - `bestbuy`：支援官方 Best Buy Products API（設定 `BESTBUY_API_KEY` 時自動優先使用）與 HTML/JSON-LD 解析
  - `amazon`：Amazon US 商品頁價格與庫存解析
  - `bhphoto`：B&H Photo Video JSON-LD 與頁面價格解析
  - `newegg`：Newegg US 商品頁價格與庫存解析
  - `microcenter`：Micro Center 商品頁價格與庫存解析
- **智慧降價通知**：
  - 價格 `<= target_price`（達到目標價）
  - 較前一次紀錄降幅 `>= min_drop_percent`（預設 5%）
  - 創下歷史新低價
- **自動紀錄與視覺化報表**：
  - 歷史價格保存於 `data/price_history.csv` 與 `data/latest_prices.json`
  - 自動產出 `docs/index.html` 靜態儀表板（含電商篩選與 Chart.js 歷史走勢圖）
- **免伺服器全自動運行**：內建 `.github/workflows/track_prices.yml`，每天自動執行一次（14:00 UTC／台灣時間 22:00）並回寫最新價格與儀表板。

## 專案結構

```text
├── .github/workflows/track_prices.yml  # GitHub Actions 定時排程
├── config/laptops.yaml                 # 筆電追蹤清單與目標價設定
├── data/                               # 價格歷史紀錄 (CSV / JSON)
├── docs/index.html                     # 靜態儀表板 (可搭配 GitHub Pages)
├── src/laptop_tracker/
│   ├── scrapers/                       # 各電商爬蟲 (Best Buy, Amazon, B&H, Newegg, Micro Center)
│   ├── storage.py                      # 設定讀取、CSV/JSON 讀寫、降價條件判斷
│   ├── notifier.py                     # Discord / Telegram / Slack 通知
│   ├── report.py                       # HTML 價格儀表板產生器
│   └── cli.py                          # 主程式 CLI
└── tests/                              # 單元測試
```

## 快速開始（本機執行）

```bash
pip install -r requirements.txt

# 實際抓取並更新 data/ 與 docs/index.html
PYTHONPATH=src python -m laptop_tracker

# 僅測試抓取結果，不寫檔、不發通知
PYTHONPATH=src python -m laptop_tracker --dry-run

# 僅根據現有資料重新產生 docs/index.html
PYTHONPATH=src python -m laptop_tracker --report-only
```

## 設定追蹤清單

編輯 [`config/laptops.yaml`](config/laptops.yaml)，新增或修改想追蹤的筆電：

```yaml
laptops:
  - id: "macbook-air-m3-15-bestbuy"
    name: "Apple MacBook Air 15\" M3 (16GB / 512GB)"
    retailer: "bestbuy"
    url: "https://www.bestbuy.com/site/.../6602767.p?skuId=6602767"
    sku: "6602767"
    target_price: 1299.00
    specs: "M3 / 16GB RAM / 512GB SSD / 15.3\""
    enabled: true
```

## 設定 GitHub Actions 通知與 API Key（選用）

在 GitHub Repo 的 **Settings → Secrets and variables → Actions** 中新增以下任意 Secret：

| Secret 名稱 | 用途 |
| --- | --- |
| `DISCORD_WEBHOOK_URL` | Discord 頻道 Webhook 通知 |
| `TELEGRAM_BOT_TOKEN` | Telegram Bot Token（需搭配 `TELEGRAM_CHAT_ID`） |
| `TELEGRAM_CHAT_ID` | Telegram 聊天室 / 群組 ID |
| `SLACK_WEBHOOK_URL` | Slack Incoming Webhook 通知 |
| `BESTBUY_API_KEY` | Best Buy 官方 Products API Key（可提高 Best Buy 抓取穩定度） |

## 啟用 GitHub Pages 儀表板

1. 到 GitHub Repo 的 **Settings → Pages**
2. **Source** 選擇 **Deploy from a branch**
3. 分支選擇 `main`，資料夾選擇 `/docs` 後儲存，即可在瀏覽器查看即時價格與歷史趨勢圖。

## 執行測試

```bash
pip install pytest
pytest
```
