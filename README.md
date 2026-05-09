# 💹 Crypto Market ETL Pipeline

A production-style time-series ETL pipeline that tracks 30 cryptocurrency prices via the CoinGecko API, stores incremental snapshots in a multi-table SQLite warehouse, detects price anomalies using z-score analysis, and serves real-time market analytics through an interactive dashboard.

---

## 🏗️ Architecture

```
CoinGecko API
     │
     ▼
[ EXTRACT ]  → raw_data/snapshot_YYYYMMDD_HHMMSS.json
  • 30 coins per snapshot
  • Timestamp every run
  • API fallback to sample data
     │
     ▼
[ TRANSFORM ] → clean_coins.csv + clean_prices.csv
  • Type coercion
  • Volume/MarketCap ratio
  • Market-relative 24h change
  • Z-score anomaly detection
  • Market cap tier classification
     │
     ▼
[ LOAD ] → crypto_warehouse.db (SQLite)
  ┌─────────────────────────────────────┐
  │  coins table   → UPSERT (static)   │
  │  price_history → APPEND ONLY       │  ← incremental
  │  pipeline_runs → audit log         │
  └─────────────────────────────────────┘
     │
     ▼
[ DASHBOARD ] → crypto_dashboard.html
```

---

## 📊 What It Analyzes

- 30 cryptocurrencies across 9 categories: Layer1, DeFi, Gaming tokens, Payments, etc.
- Price history across all pipeline runs (incremental time-series)
- 24h and 7d price change tracking
- Anomaly detection — coins with moves >2 standard deviations from market average
- Market-relative performance: `vs_market_24h = coin_change - market_avg_change`
- Volume/MarketCap ratio for trading activity analysis
- Market cap tier classification: Large Cap / Mid Cap / Small Cap / Micro Cap

---

## 🧠 Key Data Engineering Concepts Demonstrated

| Concept | Where |
|---|---|
| Incremental loading | `load.py` — `price_history` appends, never overwrites |
| Full vs incremental strategy | `load.py` — coins UPSERT, prices INSERT-only |
| Time-series design | `load.py` — `UNIQUE(coin_id, snapshot_ts)` constraint |
| Deduplication guard | `load.py` — silent skip on duplicate snapshots |
| Anomaly detection (z-score) | `transform.py` — flags >2σ price moves |
| Derived metrics | `transform.py` — `volume_to_mcap`, `vs_market_24h` |
| Multi-table warehouse | `load.py` — coins + price_history schema |
| API fallback pattern | `extract.py` — graceful degradation to sample data |

---

## 🗂️ Project Structure

```
crypto-etl-pipeline/
├── extract.py             # Stage 1: CoinGecko API + sample fallback
├── transform.py           # Stage 2: Clean, enrich, anomaly detection
├── load.py                # Stage 3: Multi-table incremental load
├── crypto_dashboard.html  # Stage 4: Interactive market dashboard
├── crypto_warehouse.db    # SQLite warehouse (generated)
└── raw_data/
    ├── snapshot_*.json      # Raw snapshots (one per run, kept forever)
    ├── latest_snapshot.json # Pointer to most recent snapshot
    ├── clean_coins.csv      # Transformed coin metadata
    └── clean_prices.csv     # Transformed price snapshot
```

---

## 🚀 Getting Started

**Install dependencies:**
```bash
pip install requests pandas
```

**Run one snapshot:**
```bash
python extract.py   # Pull latest prices
python transform.py # Clean and enrich
python load.py      # Load into warehouse
```

**Open the dashboard:**
```bash
open crypto_dashboard.html   # macOS
start crypto_dashboard.html  # Windows
```

---

## 🗃️ Data Warehouse Schema

```sql
-- Static coin metadata — one row per coin, upserted each run
CREATE TABLE coins (
    coin_id            TEXT PRIMARY KEY,
    symbol             TEXT,
    name               TEXT,
    category           TEXT,      -- Layer1, DeFi, Gaming, etc.
    market_cap_tier    TEXT,      -- Large/Mid/Small/Micro Cap
    market_cap_rank    INTEGER,
    last_seen          TEXT
);

-- Time-series price history — grows every pipeline run
CREATE TABLE price_history (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    coin_id          TEXT,
    snapshot_ts      TEXT,        -- ISO timestamp of this snapshot
    current_price    REAL,
    market_cap       REAL,
    total_volume     REAL,
    price_change_24h REAL,
    price_change_7d  REAL,
    volume_to_mcap   REAL,        -- trading activity ratio
    vs_market_24h    REAL,        -- relative to market average
    is_anomaly       INTEGER,     -- 1 if >2σ from market mean
    UNIQUE(coin_id, snapshot_ts)  -- deduplication guard
);
```

---

## 🔍 Anomaly Detection Logic

```python
# Z-score approach: flag coins moving more than 2 std devs from market mean
market_avg = df["price_change_24h"].mean()
market_std  = df["price_change_24h"].std()

df["is_anomaly"] = (
    (df["price_change_24h"] - market_avg).abs() > 2 * market_std
).astype(int)
```

---

## 🛠️ Tech Stack

- **Python 3.11+** — core language
- **pandas** — transformation and enrichment
- **requests** — CoinGecko API calls
- **sqlite3** — time-series warehouse
- **Chart.js** — interactive price charts

---

## 📈 Dashboard Features

- KPI cards: coins tracked, total price snapshots, market avg 24h, anomaly count, pipeline runs
- Category distribution donut chart
- Market cap tier breakdown
- Top movers bar chart (with anomaly flags)
- BTC vs ETH price history across all runs (dual-axis)
- SOL price trend line
- Full coins table with live 24h/7d % changes and tier badges
- Color-coded up/down price moves
- Pipeline run history with rows inserted per run

---

*Built as part of a data engineering portfolio. Demonstrates time-series incremental loading, multi-table warehouse design, statistical anomaly detection, and the full ETL lifecycle.*
