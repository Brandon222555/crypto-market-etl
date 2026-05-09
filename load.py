"""
=============================================================
CRYPTO ETL — STAGE 3: LOAD
=============================================================
NEW concepts vs Project 1:
  - Multi-table warehouse: coins + price_history
  - Mixed strategy:
      coins table       → UPSERT (one row per coin, always current)
      price_history table → INSERT ONLY (append, never overwrite)
  - Deduplication guard: skip if snapshot_ts already exists
  - market_summary view: pre-computed aggregates for the dashboard
=============================================================
"""

import sqlite3
import pandas as pd
import os
import json
import shutil
from datetime import datetime

DB_TMP  = "/tmp/crypto_warehouse.db"
DB_COPY = "crypto_warehouse.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS coins (
    coin_id           TEXT PRIMARY KEY,
    symbol            TEXT,
    name              TEXT,
    category          TEXT,
    market_cap_tier   TEXT,
    circulating_supply REAL,
    market_cap_rank   INTEGER,
    last_seen         TEXT
);

-- price_history grows every run — one row per coin per snapshot
-- We NEVER upsert here — every snapshot is its own permanent record
CREATE TABLE IF NOT EXISTS price_history (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    coin_id           TEXT NOT NULL,
    snapshot_ts       TEXT NOT NULL,
    current_price     REAL,
    market_cap        REAL,
    total_volume      REAL,
    price_change_24h  REAL,
    price_change_7d   REAL,
    volume_to_mcap    REAL,
    vs_market_24h     REAL,
    is_anomaly        INTEGER,
    UNIQUE(coin_id, snapshot_ts)   -- deduplication guard
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id       TEXT PRIMARY KEY,
    started_at   TEXT,
    completed_at TEXT,
    status       TEXT,
    rows_coins   INTEGER,
    rows_prices  INTEGER
);
"""


def setup_db(conn):
    conn.executescript(SCHEMA)
    conn.commit()


def load_coins(conn, coins_df: pd.DataFrame):
    """UPSERT coins — keeps one current row per coin."""
    rows = coins_df.to_dict(orient="records")
    conn.executemany("""
        INSERT OR REPLACE INTO coins
        (coin_id, symbol, name, category, market_cap_tier, circulating_supply, market_cap_rank, last_seen)
        VALUES (:coin_id,:symbol,:name,:category,:market_cap_tier,:circulating_supply,:market_cap_rank,:last_seen)
    """, rows)
    conn.commit()
    print(f"  Upserted {len(rows)} coins")


def load_prices(conn, prices_df: pd.DataFrame) -> int:
    """
    APPEND price snapshots — never overwrites.
    The UNIQUE(coin_id, snapshot_ts) constraint silently skips
    duplicates if the same snapshot is loaded twice (idempotency!).
    """
    rows = prices_df.rename(columns={
        "price_change_percentage_24h": "price_change_24h",
        "price_change_percentage_7d":  "price_change_7d",
    }).to_dict(orient="records")

    inserted = 0
    for row in rows:
        try:
            conn.execute("""
                INSERT INTO price_history
                (coin_id, snapshot_ts, current_price, market_cap, total_volume,
                 price_change_24h, price_change_7d, volume_to_mcap, vs_market_24h, is_anomaly)
                VALUES (:coin_id,:snapshot_ts,:current_price,:market_cap,:total_volume,
                        :price_change_24h,:price_change_7d,:volume_to_mcap,:vs_market_24h,:is_anomaly)
            """, row)
            inserted += 1
        except sqlite3.IntegrityError:
            pass  # Duplicate snapshot — skip silently
    conn.commit()

    total = conn.execute("SELECT COUNT(*) FROM price_history").fetchone()[0]
    print(f"  Inserted {inserted} new price rows (total history: {total})")
    return inserted


def run_load(coins_df=None, prices_df=None) -> str:
    print("=" * 55)
    print("  CRYPTO ETL — STAGE 3: LOAD")
    print("=" * 55)

    started_at = datetime.now().isoformat()
    run_id = f"run_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    if coins_df is None:
        coins_df  = pd.read_csv("raw_data/clean_coins.csv")
        prices_df = pd.read_csv("raw_data/clean_prices.csv")

    conn = sqlite3.connect(DB_TMP)
    setup_db(conn)

    load_coins(conn, coins_df)
    rows_prices = load_prices(conn, prices_df)

    # Log run
    conn.execute("""
        INSERT OR REPLACE INTO pipeline_runs (run_id, started_at, completed_at, status, rows_coins, rows_prices)
        VALUES (?,?,?,?,?,?)
    """, (run_id, started_at, datetime.now().isoformat(), "success", len(coins_df), rows_prices))
    conn.commit()
    conn.close()

    shutil.copy2(DB_TMP, DB_COPY)
    print(f"  DB: {DB_TMP}  ({os.path.getsize(DB_TMP)//1024} KB)")
    print(f"  Run: {run_id}")
    print("=" * 55)
    return DB_TMP


if __name__ == "__main__":
    run_load()
