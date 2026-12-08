# /// script
# requires-python = ">=3.10"
# ///

"""
從 data/games.db 彙整計算儀表板所需的統計數據與抽樣散佈點，
輸出為輕量化靜態 JSON (docs/dashboard_data.json)，供 GitHub Pages 前端 ECharts 直接讀取。
"""

import json
import math
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path("data/games.db")
OUT_PATH = Path("docs/dashboard_data.json")


def five_num_summary(sorted_vals: list[float]) -> list[float] | None:
    """回傳 [min, Q1, median, Q3, max]。"""
    n = len(sorted_vals)
    if n == 0:
        return None
    return [
        round(float(sorted_vals[0]), 4),
        round(float(sorted_vals[int(n * 0.25)]), 4),
        round(float(sorted_vals[int(n * 0.50)]), 4),
        round(float(sorted_vals[int(n * 0.75)]), 4),
        round(float(sorted_vals[-1]), 4),
    ]


def rank_list(xs: list[float]) -> list[float]:
    idx = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and xs[idx[j + 1]] == xs[idx[i]]:
            j += 1
        avg_r = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            r[idx[k]] = avg_r
        i = j + 1
    return r


def spearman_corr(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n < 3:
        return None
    rx = rank_list(xs)
    ry = rank_list(ys)
    mx = sum(rx) / n
    my = sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return round(num / den, 4) if den else 0.0


def parse_owners_min(s: str | None) -> int:
    if not s or "-" not in s:
        return -1
    try:
        return int(s.split("-")[0].strip().replace(",", ""))
    except ValueError:
        return -1


def parse_owners_mid(s: str | None) -> float | None:
    if not s or "-" not in s:
        return None
    try:
        parts = s.split("-")
        lo = int(parts[0].strip().replace(",", ""))
        hi = int(parts[1].strip().replace(",", ""))
        return (lo + hi) / 2.0
    except ValueError:
        return None


MIN_REVIEWS_THRESHOLD = 50


def build_slice(conn: sqlite3.Connection, is_free_filter: int | None) -> dict:
    cur = conn.cursor()
    th = MIN_REVIEWS_THRESHOLD
    where_free = "1=1" if is_free_filter is None else f"is_free = {is_free_filter}"
    where_free_m = "1=1" if is_free_filter is None else f"m.is_free = {is_free_filter}"

    # 1. KPI
    total_games = cur.execute(f"SELECT COUNT(*) FROM games WHERE {where_free}").fetchone()[0]
    games_with_reviews = cur.execute(
        f"SELECT COUNT(*) FROM games WHERE {where_free} AND total_reviews > 0"
    ).fetchone()[0]
    games_ge_30 = cur.execute(
        f"SELECT COUNT(*) FROM games WHERE {where_free} AND total_reviews >= {th}"
    ).fetchone()[0]
    games_playtime_ge_30 = cur.execute(
        f"SELECT COUNT(*) FROM games WHERE {where_free} AND total_reviews >= {th} AND median_playtime_forever > 0"
    ).fetchone()[0]

    # 1b. 評論數對數級距分桶分布 (0, 1~9, 10~99, 100~999, 1,000+)
    review_bucket_row = cur.execute(
        f"""
        SELECT
            SUM(CASE WHEN total_reviews = 0 THEN 1 ELSE 0 END),
            SUM(CASE WHEN total_reviews BETWEEN 1 AND 9 THEN 1 ELSE 0 END),
            SUM(CASE WHEN total_reviews BETWEEN 10 AND 99 THEN 1 ELSE 0 END),
            SUM(CASE WHEN total_reviews BETWEEN 100 AND 999 THEN 1 ELSE 0 END),
            SUM(CASE WHEN total_reviews >= 1000 THEN 1 ELSE 0 END)
        FROM games
        WHERE {where_free}
        """
    ).fetchone()
    review_buckets = [
        {"label": "0", "count": int(review_bucket_row[0] or 0)},
        {"label": "1–9", "count": int(review_bucket_row[1] or 0)},
        {"label": "10–99", "count": int(review_bucket_row[2] or 0)},
        {"label": "100–999", "count": int(review_bucket_row[3] or 0)},
        {"label": "1,000+", "count": int(review_bucket_row[4] or 0)},
    ]

    # 2. 發行年份趨勢
    year_rows = cur.execute(
        f"""
        SELECT release_year, COUNT(*)
        FROM games
        WHERE {where_free} AND release_year IS NOT NULL
        GROUP BY release_year
        ORDER BY release_year
        """
    ).fetchall()

    # 3. 好評率分布 (未過濾 >0 vs 過濾 >=30)
    ratios_all = [
        r[0]
        for r in cur.execute(
            f"SELECT positive_ratio FROM games WHERE {where_free} AND total_reviews > 0 ORDER BY positive_ratio"
        ).fetchall()
    ]
    ratios_30 = [
        r[0]
        for r in cur.execute(
            f"SELECT positive_ratio FROM games WHERE {where_free} AND total_reviews >= {th} ORDER BY positive_ratio"
        ).fetchall()
    ]

    # 3b. Steam 官方評論分級四區間 (1-9, 10-49, 50-499, 500+)
    tier_defs = [
        ("1–9 則", "total_reviews BETWEEN 1 AND 9"),
        ("10–49 則", "total_reviews BETWEEN 10 AND 49"),
        ("50–499 則", "total_reviews BETWEEN 50 AND 499"),
        ("500+ 則", "total_reviews >= 500"),
    ]
    ratio_tiers = []
    for tier_label, tier_cond in tier_defs:
        t_vals = [
            r[0]
            for r in cur.execute(
                f"SELECT positive_ratio FROM games WHERE {where_free} AND {tier_cond} ORDER BY positive_ratio"
            ).fetchall()
        ]
        ratio_tiers.append(
            {
                "label": tier_label,
                "n": len(t_vals),
                "box": five_num_summary([v * 100 for v in t_vals]),
            }
        )

    def make_hist_10(vals: list[float]) -> list[int]:
        bins = [0] * 10
        for v in vals:
            idx = min(int(v * 10), 9)
            bins[idx] += 1
        return bins

    # 4. 好評率 vs 持續遊玩時間中位數
    pt_rows = cur.execute(
        f"""
        SELECT median_playtime_forever, positive_ratio, total_reviews, name
        FROM games
        WHERE {where_free} AND total_reviews >= {th} AND median_playtime_forever > 0
        ORDER BY median_playtime_forever
        """
    ).fetchall()
    pt_vals = [float(r[0]) for r in pt_rows]
    pr_vals = [float(r[1]) for r in pt_rows]
    pt_rho = spearman_corr(pt_vals, pr_vals)

    # 均勻抽樣最多 1,200 筆用於散佈圖 (排除極端 > 20,000 分鐘離群點以利視覺化閱讀，另保留統計全體)
    pt_visual = [r for r in pt_rows if r[0] <= 10000]
    step = max(1, len(pt_visual) // 1200)
    scatter_points = [
        [r[0], round(r[1] * 100, 1), r[2], r[3] or "Unknown"]
        for r in pt_visual[::step][:1200]
    ]

    # 5. Genre 比較 (數量、好評率、持續遊玩時間中位數)
    genre_counts = cur.execute(
        f"""
        SELECT gr.name AS genre,
               COUNT(*) AS count_all,
               SUM(CASE WHEN m.total_reviews >= {th} THEN 1 ELSE 0 END) AS count_30
        FROM game_genres gg
        JOIN genres gr ON gg.genre_id = gr.genre_id
        JOIN games m ON gg.app_id = m.app_id
        WHERE {where_free_m}
        GROUP BY gr.genre_id, gr.name
        HAVING count_30 >= 20
        ORDER BY count_30 DESC
        """
    ).fetchall()

    genres_data = []
    for genre, count_all, count_30 in genre_counts:
        g_ratios = [
            r[0]
            for r in cur.execute(
                f"""
                SELECT m.positive_ratio
                FROM game_genres gg
                JOIN genres gr ON gg.genre_id = gr.genre_id
                JOIN games m ON gg.app_id = m.app_id
                WHERE gr.name = ? AND {where_free_m} AND m.total_reviews >= {th}
                ORDER BY m.positive_ratio
                """,
                (genre,),
            ).fetchall()
        ]
        g_playtimes = [
            r[0]
            for r in cur.execute(
                f"""
                SELECT m.median_playtime_forever
                FROM game_genres gg
                JOIN genres gr ON gg.genre_id = gr.genre_id
                JOIN games m ON gg.app_id = m.app_id
                WHERE gr.name = ? AND {where_free_m} AND m.total_reviews >= {th} AND m.median_playtime_forever > 0
                ORDER BY m.median_playtime_forever
                """,
                (genre,),
            ).fetchall()
        ]
        genres_data.append(
            {
                "genre": genre,
                "count_all": count_all,
                "count_30": count_30,
                "ratio_box": five_num_summary([round(v * 100, 2) for v in g_ratios]),
                "playtime_count": len(g_playtimes),
                "playtime_box": five_num_summary(g_playtimes),
            }
        )

    # 6. Estimated Owners 輔助觀察 (互動網頁專屬)
    owner_groups = cur.execute(
        f"""
        SELECT estimated_owners, COUNT(*)
        FROM games
        WHERE {where_free} AND estimated_owners IS NOT NULL
        GROUP BY estimated_owners
        """
    ).fetchall()
    owner_groups.sort(key=lambda x: parse_owners_min(x[0]))

    owners_data = []
    for bracket, cnt in owner_groups:
        rev_vals = [
            r[0]
            for r in cur.execute(
                f"""
                SELECT total_reviews
                FROM games
                WHERE {where_free} AND estimated_owners = ? AND total_reviews > 0
                ORDER BY total_reviews
                """,
                (bracket,),
            ).fetchall()
        ]
        rat_vals = [
            r[0]
            for r in cur.execute(
                f"""
                SELECT positive_ratio
                FROM games
                WHERE {where_free} AND estimated_owners = ? AND total_reviews >= {th}
                ORDER BY positive_ratio
                """,
                (bracket,),
            ).fetchall()
        ]
        owners_data.append(
            {
                "bracket": bracket,
                "game_count": cnt,
                "reviews_gt0_count": len(rev_vals),
                "reviews_box": five_num_summary(rev_vals),
                "ratio_ge30_count": len(rat_vals),
                "ratio_median": round(rat_vals[len(rat_vals) // 2] * 100, 1)
                if rat_vals
                else None,
            }
        )

    owner_corr_rows = cur.execute(
        f"""
        SELECT estimated_owners, total_reviews
        FROM games
        WHERE {where_free} AND estimated_owners IS NOT NULL AND total_reviews > 0
        """
    ).fetchall()
    owner_xs: list[float] = []
    owner_ys: list[float] = []
    for br, rev in owner_corr_rows:
        mid = parse_owners_mid(br)
        if mid is not None:
            owner_xs.append(mid)
            owner_ys.append(float(rev))
    owners_rho = spearman_corr(owner_xs, owner_ys)

    pt_sorted = sorted(pt_vals)
    return {
        "kpi": {
            "total_games": total_games,
            "games_with_reviews": games_with_reviews,
            "games_ge_30": games_ge_30,
            "games_playtime_ge_30": games_playtime_ge_30,
            "median_positive_ratio_ge_30": round(ratios_30[len(ratios_30) // 2] * 100, 1)
            if ratios_30
            else None,
            "median_playtime_ge_30": int(pt_sorted[len(pt_sorted) // 2])
            if pt_sorted
            else None,
        },
        "year_trend": {
            "years": [r[0] for r in year_rows],
            "counts": [r[1] for r in year_rows],
        },
        "review_buckets": review_buckets,
        "positive_ratio_dist": {
            "unfiltered": {
                "n": len(ratios_all),
                "mean": round(sum(ratios_all) / len(ratios_all) * 100, 2) if ratios_all else 0,
                "box": five_num_summary([v * 100 for v in ratios_all]),
                "hist": make_hist_10(ratios_all),
            },
            "filtered_30": {
                "n": len(ratios_30),
                "mean": round(sum(ratios_30) / len(ratios_30) * 100, 2) if ratios_30 else 0,
                "box": five_num_summary([v * 100 for v in ratios_30]),
                "hist": make_hist_10(ratios_30),
            },
            "tiers": ratio_tiers,
        },
        "playtime_vs_ratio": {
            "n": len(pt_rows),
            "spearman_rho": pt_rho,
            "scatter": scatter_points,
        },
        "genres": genres_data,
        "owners_extension": owners_data,
        "owners_spearman_rho": owners_rho,
    }


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"找不到資料庫：{DB_PATH}")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)

    payload = {
        "meta": {
            "source_name": "Steam Games Dataset (Kaggle)",
            "source_url": "https://www.kaggle.com/datasets/fronkongames/steam-games-dataset",
            "generated_at": datetime.now().strftime("%Y-%m-%d"),
            "min_reviews_threshold": MIN_REVIEWS_THRESHOLD,
        },
        "slices": {
            "all": build_slice(conn, None),
            "paid": build_slice(conn, 0),
            "free": build_slice(conn, 1),
        },
    }
    conn.close()

    with OUT_PATH.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))

    size_kb = OUT_PATH.stat().st_size / 1024
    print(f"Exported dashboard data to {OUT_PATH} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
