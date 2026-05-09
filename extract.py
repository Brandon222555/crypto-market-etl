"""
=============================================================
CRYPTO ETL — STAGE 1: EXTRACT
=============================================================
NEW concepts vs Project 1:
  - Snapshot timestamp: every extract is stamped with WHEN
    it ran. This is what makes time-series possible.
  - Two extraction modes:
      * Live: hits CoinGecko API (free, no key needed)
      * Sample: generates realistic data for offline use
  - We save raw data with the timestamp IN the filename
    so every run's raw data is preserved separately.

CoinGecko free API:
  - 50 calls/min, no API key needed
  - Returns: price, market_cap, 24h_volume, 24h_change, 7d_change
  - Endpoint: /coins/markets
=============================================================
"""

import requests
import json
import os
import time
import random
from datetime import datetime, timezone

random.seed()  # Random seed so each run gets slightly different prices

RAW_DIR = "raw_data"

# ── The 30 coins we track ──
COINS = [
    "bitcoin", "ethereum", "binancecoin", "ripple", "cardano",
    "solana", "dogecoin", "polkadot", "avalanche-2", "chainlink",
    "matic-network", "litecoin", "uniswap", "stellar", "cosmos",
    "algorand", "vechain", "filecoin", "tron", "ethereum-classic",
    "axie-infinity", "decentraland", "the-sandbox", "gala", "enjincoin",
    "apecoin", "aave", "compound-governance-token", "maker", "curve-dao-token"
]

COIN_META = {
    "bitcoin":          {"symbol": "BTC",  "name": "Bitcoin",        "category": "Layer1"},
    "ethereum":         {"symbol": "ETH",  "name": "Ethereum",       "category": "Layer1"},
    "binancecoin":      {"symbol": "BNB",  "name": "BNB",            "category": "Exchange"},
    "ripple":           {"symbol": "XRP",  "name": "XRP",            "category": "Payments"},
    "cardano":          {"symbol": "ADA",  "name": "Cardano",        "category": "Layer1"},
    "solana":           {"symbol": "SOL",  "name": "Solana",         "category": "Layer1"},
    "dogecoin":         {"symbol": "DOGE", "name": "Dogecoin",       "category": "Meme"},
    "polkadot":         {"symbol": "DOT",  "name": "Polkadot",       "category": "Layer0"},
    "avalanche-2":      {"symbol": "AVAX", "name": "Avalanche",      "category": "Layer1"},
    "chainlink":        {"symbol": "LINK", "name": "Chainlink",      "category": "Oracle"},
    "matic-network":    {"symbol": "MATIC","name": "Polygon",        "category": "Layer2"},
    "litecoin":         {"symbol": "LTC",  "name": "Litecoin",       "category": "Payments"},
    "uniswap":          {"symbol": "UNI",  "name": "Uniswap",        "category": "DeFi"},
    "stellar":          {"symbol": "XLM",  "name": "Stellar",        "category": "Payments"},
    "cosmos":           {"symbol": "ATOM", "name": "Cosmos",         "category": "Layer0"},
    "algorand":         {"symbol": "ALGO", "name": "Algorand",       "category": "Layer1"},
    "vechain":          {"symbol": "VET",  "name": "VeChain",        "category": "Enterprise"},
    "filecoin":         {"symbol": "FIL",  "name": "Filecoin",       "category": "Storage"},
    "tron":             {"symbol": "TRX",  "name": "TRON",           "category": "Layer1"},
    "ethereum-classic": {"symbol": "ETC",  "name": "Ethereum Classic","category": "Layer1"},
    "axie-infinity":    {"symbol": "AXS",  "name": "Axie Infinity",  "category": "Gaming"},
    "decentraland":     {"symbol": "MANA", "name": "Decentraland",   "category": "Gaming"},
    "the-sandbox":      {"symbol": "SAND", "name": "The Sandbox",    "category": "Gaming"},
    "gala":             {"symbol": "GALA", "name": "Gala",           "category": "Gaming"},
    "enjincoin":        {"symbol": "ENJ",  "name": "Enjin Coin",     "category": "Gaming"},
    "apecoin":          {"symbol": "APE",  "name": "ApeCoin",        "category": "Gaming"},
    "aave":             {"symbol": "AAVE", "name": "Aave",           "category": "DeFi"},
    "compound-governance-token": {"symbol": "COMP", "name": "Compound", "category": "DeFi"},
    "maker":            {"symbol": "MKR",  "name": "Maker",          "category": "DeFi"},
    "curve-dao-token":  {"symbol": "CRV",  "name": "Curve DAO",      "category": "DeFi"},
}

# Base prices (realistic as of 2025) — sample data drifts from these
BASE_PRICES = {
    "bitcoin": 65000, "ethereum": 3200, "binancecoin": 420, "ripple": 0.55,
    "cardano": 0.45, "solana": 145, "dogecoin": 0.12, "polkadot": 7.5,
    "avalanche-2": 28, "chainlink": 14, "matic-network": 0.85, "litecoin": 72,
    "uniswap": 8.5, "stellar": 0.11, "cosmos": 8.2, "algorand": 0.18,
    "vechain": 0.028, "filecoin": 4.8, "tron": 0.115, "ethereum-classic": 26,
    "axie-infinity": 6.5, "decentraland": 0.42, "the-sandbox": 0.38,
    "gala": 0.032, "enjincoin": 0.28, "apecoin": 1.1, "aave": 88,
    "compound-governance-token": 42, "maker": 1650, "curve-dao-token": 0.38,
}


def generate_sample_snapshot() -> list[dict]:
    """
    Generates one realistic market snapshot — mirrors CoinGecko API response shape.
    Prices drift slightly each run to simulate real market movement.
    """
    snapshot_time = datetime.now(timezone.utc).isoformat()
    coins = []

    for coin_id in COINS:
        meta  = COIN_META[coin_id]
        base  = BASE_PRICES[coin_id]

        # Drift price ±3% from base (realistic short-term movement)
        price = round(base * random.uniform(0.97, 1.03), 6)

        # 24h change: usually small, occasionally a spike (anomaly simulation)
        is_spike = random.random() < 0.08   # 8% chance of big move
        change_24h = round(random.uniform(-18, 18) if is_spike else random.uniform(-4, 4), 2)
        change_7d  = round(random.uniform(-25, 25) if is_spike else random.uniform(-10, 10), 2)

        market_cap   = round(price * random.randint(5_000_000, 20_000_000_000), 0)
        volume_24h   = round(market_cap * random.uniform(0.03, 0.15), 0)
        circulating  = round(market_cap / price, 0)

        coins.append({
            "id":                   coin_id,
            "symbol":               meta["symbol"],
            "name":                 meta["name"],
            "category":             meta["category"],
            "current_price":        price,
            "market_cap":           market_cap,
            "market_cap_rank":      COINS.index(coin_id) + 1,
            "total_volume":         volume_24h,
            "price_change_24h":     round(price * change_24h / 100, 6),
            "price_change_percentage_24h": change_24h,
            "price_change_percentage_7d":  change_7d,
            "circulating_supply":   circulating,
            "last_updated":         snapshot_time,
            "_snapshot_ts":         snapshot_time,   # Our audit field
        })

    return coins


def extract_from_api() -> list[dict]:
    """Try CoinGecko API, fall back to sample data if unreachable."""
    print("  Trying CoinGecko API...")
    try:
        url = "https://api.coingecko.com/api/v3/coins/markets"
        params = {
            "vs_currency": "usd",
            "ids": ",".join(COINS),
            "order": "market_cap_desc",
            "per_page": 100,
            "price_change_percentage": "24h,7d",
        }
        resp = requests.get(url, params=params, timeout=8)
        resp.raise_for_status()
        data = resp.json()
        ts = datetime.now(timezone.utc).isoformat()
        for coin in data:
            coin["_snapshot_ts"] = ts
            coin["category"] = COIN_META.get(coin["id"], {}).get("category", "Other")
        print(f"  API returned {len(data)} coins")
        return data
    except Exception as e:
        print(f"  API unavailable ({e}) — using sample data")
        return generate_sample_snapshot()


def run_extract() -> dict:
    print("=" * 55)
    print("  CRYPTO ETL — STAGE 1: EXTRACT")
    print("=" * 55)

    started = datetime.now()
    ts_label = started.strftime("%Y%m%d_%H%M%S")

    coins = extract_from_api()

    # Save raw snapshot — filename includes timestamp so every run is kept
    os.makedirs(RAW_DIR, exist_ok=True)
    raw_path = os.path.join(RAW_DIR, f"snapshot_{ts_label}.json")
    with open(raw_path, "w") as f:
        json.dump(coins, f, indent=2)

    # Also write a "latest" pointer for downstream stages
    latest_path = os.path.join(RAW_DIR, "latest_snapshot.json")
    with open(latest_path, "w") as f:
        json.dump(coins, f, indent=2)

    elapsed = (datetime.now() - started).total_seconds()
    print(f"  Snapshot saved: {raw_path}")
    print(f"  Coins: {len(coins)}  |  Time: {elapsed:.1f}s")
    print("=" * 55)

    return {"snapshot_path": raw_path, "latest_path": latest_path,
            "coin_count": len(coins), "snapshot_ts": ts_label}


if __name__ == "__main__":
    result = run_extract()
    import json as j
    with open(result["latest_path"]) as f:
        sample = j.load(f)
    print(f"\nSample coin: {j.dumps(sample[0], indent=2)}")
