
# /// script
# dependencies = [
#     "kagglehub",
# ]
# ///

import shutil
from pathlib import Path

import kagglehub

# 以目前執行目錄為基準
work_dir = Path.cwd()
target_dir = work_dir / "data"

# 下載資料集
download_path = Path(
    kagglehub.dataset_download("fronkongames/steam-games-dataset")
)

print(f"Downloaded to: {download_path}")

# 如果 data 已存在，先完整清空
if target_dir.exists():
    shutil.rmtree(target_dir)

# 建立 data 資料夾
target_dir.mkdir(parents=True, exist_ok=True)

# 將下載內容搬入 data
for item in download_path.iterdir():
    destination = target_dir / item.name

    if item.is_dir():
        shutil.move(str(item), str(destination))
    else:
        shutil.move(str(item), str(destination))

print(f"Dataset saved to: {target_dir}")
