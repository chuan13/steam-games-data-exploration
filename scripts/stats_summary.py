# /// script
# requires-python = ">=3.10"
# ///

"""
統計精簡版 data/games.db 各資料表筆數、欄位缺值/零值狀況與核心數值分布，
供確認資料品質與檢視統計摘要使用。
"""

import sqlite3
from pathlib import Path

DB_PATH = Path("data/games.db")


def print_quantiles(cur: sqlite3.Cursor, col: str, where: str = "1=1") -> None:
    rows = [
        r[0]
        for r in cur.execute(
            f"SELECT {col} FROM games WHERE {col} IS NOT NULL AND ({where}) ORDER BY {col}"
        ).fetchall()
    ]
    n = len(rows)
    if n == 0:
        print(f"  {col}: (no data)")
        return
    mean = sum(rows) / n
    q25 = rows[int(n * 0.25)]
    q50 = rows[int(n * 0.50)]
    q75 = rows[int(n * 0.75)]
    p95 = rows[int(n * 0.95)]
    print(
        f"  {col} (n={n:,}): min={rows[0]}, Q1={q25}, median={q50}, Q3={q75}, P95={p95}, max={rows[-1]}, mean={mean:.4f}"
    )


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    print("=== 1. 各資料表筆數 ===")
    for tbl in ["games", "genres", "game_genres"]:
        cnt = cur.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        print(f"  {tbl}: {cnt:,}")

    total = cur.execute("SELECT COUNT(*) FROM games").fetchone()[0]

    print("\n=== 2. games 欄位缺值 (NULL/空字串) 與 0 值統計 ===")
    cols = [
        "name",
        "release_date",
        "release_year",
        "is_free",
        "estimated_owners",
        "positive",
        "negative",
        "total_reviews",
        "positive_ratio",
        "median_playtime_forever",
    ]
    for c in cols:
        null_cnt = cur.execute(
            f"SELECT COUNT(*) FROM games WHERE {c} IS NULL OR {c} = ''"
        ).fetchone()[0]
        zero_cnt = cur.execute(
            f"SELECT COUNT(*) FROM games WHERE {c} = 0"
        ).fetchone()[0]
        print(
            f"  {c:26s} | NULL/empty: {null_cnt:7,} ({null_cnt/total*100:5.2f}%) | zero: {zero_cnt:7,} ({zero_cnt/total*100:5.2f}%)"
        )

    distinct_games = cur.execute(
        "SELECT COUNT(DISTINCT app_id) FROM game_genres"
    ).fetchone()[0]
    distinct_genres = cur.execute(
        "SELECT COUNT(*) FROM genres"
    ).fetchone()[0]
    print(
        f"\n=== 3. Genre 覆蓋率 ===\n  有 Genre: {distinct_games:,} 款 ({distinct_games/total*100:.2f}%), 不重複 Genre: {distinct_genres:,}"
    )

    print("\n=== 4. 免費 vs 付費 & 樣本門檻 ===")
    for label, cond in [
        ("免費遊戲 (is_free=1)", "is_free = 1"),
        ("付費遊戲 (is_free=0)", "is_free = 0"),
        ("有評論 (total_reviews > 0)", "total_reviews > 0"),
        ("評論數 >= 30", "total_reviews >= 30"),
        ("遊玩時間 > 0", "median_playtime_forever > 0"),
        ("評論 >= 30 且遊玩時間 > 0", "total_reviews >= 30 AND median_playtime_forever > 0"),
    ]:
        cnt = cur.execute(f"SELECT COUNT(*) FROM games WHERE {cond}").fetchone()[0]
        print(f"  {label:30s}: {cnt:7,} ({cnt/total*100:5.2f}%)")

    print("\n=== 5. 數值分布 (四分位數與極值) ===")
    print_quantiles(cur, "release_year")
    print_quantiles(cur, "total_reviews")
    print_quantiles(cur, "total_reviews", "total_reviews > 0")
    print_quantiles(cur, "positive_ratio", "total_reviews > 0")
    print_quantiles(cur, "positive_ratio", "total_reviews >= 30")
    print_quantiles(cur, "median_playtime_forever", "median_playtime_forever > 0")
    print_quantiles(cur, "median_playtime_forever", "median_playtime_forever > 0 AND total_reviews >= 30")

    conn.close()


if __name__ == "__main__":
    main()
