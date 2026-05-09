"""
=============================================================
CRYPTO ETL — STAGE 2: TRANSFORM
=============================================================
NEW concepts vs Project 1:
  - Anomaly detection: flag coins with unusual price moves
  - Derived metrics: 24h/7d % change, volume/market cap ratio
  - Two output DataFrames: coin_info (static) + price_snapshot (time-series)
  - Market-relative scoring: how does a coin compare to market avg?
=============================================================
"""

import json
import os
import pandas as pd
from datetime import datetime, timezone


def load_latest_snapshot() -> list[dict]:
    path = "raw_data/latest_snapshot.json"
    if not os.path.exists(path):
        raise FileNotFoundError(f"No snapshot found at {path}. Run extract.py first.")
    with open(path) as f:
        return json.load(f)


def transform_coins(raw: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Returns two DataFrames:
      1. coins_df    — static info per coin (one row per coin, upserted)
      2. prices_df   — time-series snapshot (one row per coin per run, appended)
    """
    print("\n  Transforming coin data...")
    df = pd.DataFrame(raw)

    # ── Clean & type-fix ──
    df["current_price"]  = pd.to_numeric(df["current_price"],  errors="coerce").fillna(0)
    df["market_cap"]     = pd.to_numeric(df["market_cap"],     errors="coerce").fillna(0)
    df["total_volume"]   = pd.to_numeric(df["total_volume"],   errors="coerce").fillna(0)
    df["price_change_percentage_24h"] = pd.to_numeric(df.get("price_change_percentage_24h"), errors="coerce").fillna(0)
    df["price_change_percentage_7d"]  = pd.to_numeric(df.get("price_change_percentage_7d"),  errors="coerce").fillna(0)
    df["circulating_supply"] = pd.to_numeric(df.get("circulating_supply"), errors="coerce").fillna(0)

    snapshot_ts = df["_snapshot_ts"].iloc[0] if "_snapshot_ts" in df.columns else datetime.now(timezone.utc).isoformat()

    # ── Derived metrics ──
    # Volume/MarketCap ratio: how actively is this coin being traded?
    # High ratio = lots of trading activity relative to its size
    df["volume_to_mcap"] = (df["total_volume"] / df["market_cap"].replace(0, float("nan"))).round(4)

    # Market-relative change: is this coin beating or lagging the market?
    market_avg_24h = df["price_change_percentage_24h"].mean()
    df["vs_market_24h"] = (df["price_change_percentage_24h"] - market_avg_24h).round(2)

    # ── Anomaly detection ──
    # A coin is "anomalous" if its 24h change is > 2 standard deviations from mean
    # This is a z-score check — a standard statistical technique
    std_24h = df["price_change_percentage_24h"].std()
    df["is_anomaly"] = (
        (df["price_change_percentage_24h"].abs() - market_avg_24h.real) > 2 * std_24h
    ).astype(int)

    anomaly_count = df["is_anomaly"].sum()
    print(f"  Market avg 24h change: {market_avg_24h:.2f}%")
    print(f"  Anomalies detected: {anomaly_count} coins with unusual moves")

    # ── Tier classification (like Project 1 but for market cap) ──
    def mcap_tier(mcap):
        if mcap >= 10_000_000_000:  return "Large Cap"
        elif mcap >= 1_000_000_000: return "Mid Cap"
        elif mcap >= 100_000_000:   return "Small Cap"
        else:                        return "Micro Cap"

    df["market_cap_tier"] = df["market_cap"].apply(mcap_tier)

    # ── Build coins_df (static metadata, upserted each run) ──
    coins_df = df[[
        "id", "symbol", "name", "category", "market_cap_tier",
        "circulating_supply", "market_cap_rank",
    ]].rename(columns={"id": "coin_id"}).copy()
    coins_df["last_seen"] = snapshot_ts

    # ── Build prices_df (time-series, appended each run) ──
    prices_df = df[[
        "id", "current_price", "market_cap", "total_volume",
        "price_change_percentage_24h", "price_change_percentage_7d",
        "volume_to_mcap", "vs_market_24h", "is_anomaly",
    ]].rename(columns={"id": "coin_id"}).copy()
    prices_df["snapshot_ts"] = snapshot_ts

    print(f"  coins_df:  {len(coins_df)} rows")
    print(f"  prices_df: {len(prices_df)} rows")
    return coins_df, prices_df


def run_transform() -> tuple[pd.DataFrame, pd.DataFrame]:
    print("=" * 55)
    print("  CRYPTO ETL — STAGE 2: TRANSFORM")
    print("=" * 55)

    raw = load_latest_snapshot()
    print(f"  Loaded {len(raw)} raw coins")

    coins_df, prices_df = transform_coins(raw)

    os.makedirs("raw_data", exist_ok=True)
    coins_df.to_csv("raw_data/clean_coins.csv", index=False)
    prices_df.to_csv("raw_data/clean_prices.csv", index=False)

    print("\n  Saved: raw_data/clean_coins.csv")
    print("  Saved: raw_data/clean_prices.csv")
    print("=" * 55)
    return coins_df, prices_df


if __name__ == "__main__":
    coins_df, prices_df = run_transform()
    print("\n--- Top 5 coins by market cap ---")
    print(coins_df[["coin_id","symbol","market_cap_tier"]].head())
    print("\n--- Anomalous coins ---")
    anomalies = prices_df[prices_df["is_anomaly"] == 1][["coin_id","price_change_percentage_24h","vs_market_24h"]]
    print(anomalies.to_string(index=False) if len(anomalies) else "  None detected")
