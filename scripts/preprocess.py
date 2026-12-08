# /// script
# requires-python = ">=3.10"
# ///

"""
將 data/games.json 串流解析並正規化寫入精簡版 SQLite 資料庫 (data/games.db)。
將 genres 拆分為 genres 主表與 game_genres 多對多關聯中間表，避免載入近 1 GB JSON 造成記憶體不足。
"""

import json
import re
import sqlite3
import time
from datetime import datetime
from pathlib import Path

JSON_PATH = Path("data/games.json")
DB_PATH = Path("data/games.db")

YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")


def parse_release_year(date_str: str | None) -> int | None:
    """解析發行日期字串，回傳年份整數。"""
    if not date_str or not isinstance(date_str, str):
        return None
    s = date_str.strip()
    for fmt in ("%b %d, %Y", "%b %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).year
        except ValueError:
            continue
    m = YEAR_RE.search(s)
    return int(m.group(1)) if m else None


def init_db(conn: sqlite3.Connection) -> None:
    """建立精簡版正規化資料表結構。"""
    cur = conn.cursor()
    cur.executescript(
        """
        DROP TABLE IF EXISTS game_tags;
        DROP TABLE IF EXISTS game_categories;
        DROP TABLE IF EXISTS game_genres;
        DROP TABLE IF EXISTS genres;
        DROP TABLE IF EXISTS games;

        CREATE TABLE games (
            app_id INTEGER PRIMARY KEY,
            name TEXT,
            release_date TEXT,
            release_year INTEGER,
            is_free INTEGER,
            estimated_owners TEXT,
            positive INTEGER,
            negative INTEGER,
            total_reviews INTEGER,
            positive_ratio REAL,
            median_playtime_forever INTEGER
        );

        CREATE TABLE genres (
            genre_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        );

        CREATE TABLE game_genres (
            app_id INTEGER NOT NULL,
            genre_id INTEGER NOT NULL,
            PRIMARY KEY (app_id, genre_id),
            FOREIGN KEY (app_id) REFERENCES games(app_id),
            FOREIGN KEY (genre_id) REFERENCES genres(genre_id)
        );
        """
    )
    conn.commit()


def create_indexes(conn: sqlite3.Connection) -> None:
    """建立常用查詢索引以加速統計分析與聚合。"""
    conn.executescript(
        """
        CREATE INDEX idx_games_year ON games(release_year);
        CREATE INDEX idx_games_is_free ON games(is_free);
        CREATE INDEX idx_games_total_reviews ON games(total_reviews);
        CREATE INDEX idx_games_playtime ON games(median_playtime_forever);
        CREATE INDEX idx_game_genres_genre_id ON game_genres(genre_id);
        """
    )
    conn.commit()


def stream_json_records(path: Path):
    """串流讀取縮排格式的頂層 JSON 物件 ({ "app_id": { ... }, ... })。"""
    buf: list[str] = []
    in_entry = False

    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if not in_entry:
                if line.startswith('    "') and line.rstrip().endswith("{"):
                    in_entry = True
                    buf = [line]
            else:
                buf.append(line)
                stripped = line.rstrip()
                if stripped == "    }," or stripped == "    }":
                    raw_entry = "".join(buf).strip().rstrip(",")
                    obj = json.loads("{" + raw_entry + "}")
                    for k, v in obj.items():
                        yield int(k), v
                    buf = []
                    in_entry = False


def main() -> None:
    if not JSON_PATH.exists():
        raise FileNotFoundError(f"找不到資料檔：{JSON_PATH}")

    t0 = time.perf_counter()
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA temp_store = MEMORY;")

    init_db(conn)

    games_batch = []
    genres_batch = []
    genre_cache: dict[str, int] = {}
    new_genres_batch: list[tuple[int, str]] = []
    BATCH_SIZE = 5000
    total_count = 0

    def get_genre_id(name: str) -> int:
        gid = genre_cache.get(name)
        if gid is None:
            gid = len(genre_cache) + 1
            genre_cache[name] = gid
            new_genres_batch.append((gid, name))
        return gid

    def flush():
        cur = conn.cursor()
        if new_genres_batch:
            cur.executemany(
                "INSERT OR IGNORE INTO genres (genre_id, name) VALUES (?, ?)",
                new_genres_batch,
            )
            new_genres_batch.clear()
        cur.executemany(
            """
            INSERT INTO games (
                app_id, name, release_date, release_year, is_free,
                estimated_owners, positive, negative, total_reviews,
                positive_ratio, median_playtime_forever
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            games_batch,
        )
        cur.executemany(
            "INSERT OR IGNORE INTO game_genres (app_id, genre_id) VALUES (?, ?)",
            genres_batch,
        )
        conn.commit()
        games_batch.clear()
        genres_batch.clear()

    for app_id, item in stream_json_records(JSON_PATH):
        release_date = item.get("release_date")
        release_year = parse_release_year(release_date)

        price = item.get("price")
        is_free = None if price is None else (1 if float(price) == 0.0 else 0)

        pos = int(item.get("positive") or 0)
        neg = int(item.get("negative") or 0)
        total_reviews = pos + neg
        pos_ratio = (pos / total_reviews) if total_reviews > 0 else None

        games_batch.append(
            (
                app_id,
                item.get("name"),
                release_date,
                release_year,
                is_free,
                item.get("estimated_owners"),
                pos,
                neg,
                total_reviews,
                pos_ratio,
                int(item.get("median_playtime_forever") or 0),
            )
        )

        for g in item.get("genres") or []:
            if g:
                gid = get_genre_id(str(g).strip())
                genres_batch.append((app_id, gid))

        total_count += 1
        if len(games_batch) >= BATCH_SIZE:
            flush()
            print(f"Processed {total_count:,} games...", flush=True)

    if games_batch:
        flush()

    print("Creating indexes...", flush=True)
    create_indexes(conn)
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
    conn.close()

    elapsed = time.perf_counter() - t0
    db_size_mb = DB_PATH.stat().st_size / (1024 * 1024)
    print(f"Done! {total_count:,} games saved to {DB_PATH} ({db_size_mb:.2f} MB) in {elapsed:.1f}s")


if __name__ == "__main__":
    main()
