# Python 腳本說明

所有腳本皆設計為從**專案根目錄**透過 `uv run` 執行。

## 執行順序與用途

1. **[download.py](download.py)**
   - **用途**：從 Kaggle 下載最新版本的 Steam Games Dataset（`fronkongames/steam-games-dataset`），並整理存放至 `data/` 目錄。
   - **指令**：`uv run scripts/download.py`

2. **[preprocess.py](preprocess.py)**
   - **用途**：以低記憶體串流方式解析 `data/games.json`，擷取核心分析欄位並將一對多的 `genres` 正規化拆表，產出精簡版 SQLite 資料庫 `data/games.db`。
   - **指令**：`uv run scripts/preprocess.py`

3. **[export_dashboard_data.py](export_dashboard_data.py)**
   - **用途**：從 `data/games.db` 計算各維度統計分布、四分位數、Spearman 相關係數與散佈圖抽樣點，輸出為輕量化靜態 JSON（`docs/dashboard_data.json`），供網頁儀表板直接讀取。
   - **指令**：`uv run scripts/export_dashboard_data.py`

4. **[stats_summary.py](stats_summary.py)**
   - **用途**：**唯讀檢驗與統計摘要工具**。查詢 `data/games.db` 並於終端機印出各資料表筆數、欄位 `NULL`/零值比例、免費與付費分布及四分位數，供確認資料品質與檢視統計摘要使用（不會修改資料庫或輸出檔案）。
   - **指令**：`uv run scripts/stats_summary.py`
