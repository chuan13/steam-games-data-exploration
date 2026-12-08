# Steam Games Dataset 資料分析與互動式探索專案

本專案使用 Kaggle 上的 **Steam Games Dataset** 進行資料清理、正規化儲存、統計分析，並透過純靜態網頁（ECharts.js）提供互動式資料探索儀表板（支援 GitHub Pages 部署）。

- **線上儀表板**：[Steam Games 互動式探索儀表板](https://chuan13.github.io/steam-games-data-exploration/)
- **資料來源**：[Steam Games Dataset (Kaggle)](https://www.kaggle.com/datasets/fronkongames/steam-games-dataset)

## 目錄結構

| 目錄／檔案 | Git 追蹤 | 說明 |
| --- | :---: | --- |
| `data/` | ❌（`.gitignore`） | 存放下載之原始資料（`games.json`、`games.csv`）與前處理產出之 SQLite 資料庫（`games.db`） |
| `docs/` | 部分追蹤 | GitHub Pages 靜態網頁根目錄；`index.html`、`app.js`、`styles.css` 進版控，`docs/dashboard_data.json` 由腳本產生並列入 `.gitignore` |
| `scripts/` | ✅ | 存放所有資料下載、前處理、統計檢驗與匯出用 Python 腳本，詳見 [scripts/README.md](scripts/README.md) |
| `temp/` | ❌（`.gitignore`） | 存放開發與撰寫過程中的草稿與暫存檔案 |
| [AGENTS.md](AGENTS.md) | ✅ | AI 協作規範與靜態網頁開發原則 |
| [.gitignore](.gitignore) | ✅ | 排除大型資料集、衍生 JSON 與本地暫存／規則檔案 |

## 快速開始

於專案根目錄依序透過 `uv run` 執行 `scripts/` 下的腳本即可重建所有本地資料與網頁數據：

```powershell
# 1. 下載資料集至 data/
uv run scripts/download.py

# 2. 串流解析 games.json 並建立精簡正規化資料庫 data/games.db
uv run scripts/preprocess.py

# 3. 匯出靜態網頁所需的聚合 JSON 至 docs/dashboard_data.json
uv run scripts/export_dashboard_data.py

# 4.（選用）檢視資料庫欄位筆數、缺值率與四分位數摘要
uv run scripts/stats_summary.py
```

完成後即可直接透過靜態網頁伺服器開啟 `docs/`（或部署至 GitHub Pages）檢視互動式儀表板。
