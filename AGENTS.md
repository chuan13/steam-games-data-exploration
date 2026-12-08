# AGENTS.md

在本專案進行任何開發、修改或分析前，**請先閱讀根目錄的 [README.md](README.md)**，以了解完整的目錄結構、檔案職責與 Git 追蹤範圍。

## 核心開發規範

1. **執行環境**：
   - 所有 Python 腳本皆須從**專案根目錄**透過 `uv run` 執行（例如 `uv run scripts/export_dashboard_data.py`）。
   - 嚴禁將 `data/`、`docs/dashboard_data.json` 提交至版本控制（已列於 [.gitignore](.gitignore)）。

2. **公開靜態網頁（`docs/`）開發原則**：
   - **公開展示語氣**：`docs/` 預計透過 GitHub Pages 公開分享，頁面內容應維持公開互動式儀表板的展示語氣。
   - **禁止寫死日期與統計數值**：`docs/index.html` 與 `docs/app.js` 必須完全由 `scripts/` 產出的 `docs/dashboard_data.json` 動態驅動（包含總遊戲數、年份選單範圍、評論數門檻與資料產出日期等），確保未來重新下載更新資料集（例如 2027 年或以後的資料）並重跑腳本後，網頁仍能正常執行與完整呈現。
