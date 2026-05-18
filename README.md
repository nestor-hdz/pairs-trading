# Pairs Trading Engine — PEP / KO

> Statistical Arbitrage monitor using Z-Score mean-reversion on **PepsiCo (PEP)** and **Coca-Cola (KO)**.

---

## Strategy Overview

**Pairs Trading** exploits the long-run co-integration between two historically correlated assets.  
When the spread deviates beyond a statistical threshold, the model flags a high-probability mean-reversion trade.

```
Ratio  =  Price(PEP) / Price(KO)

Z-Score  =  (Ratio − Rolling Mean) / Rolling Std Dev
```

| Z-Score        | Signal                          | Action                          |
|---------------|----------------------------------|---------------------------------|
| Z ≥ +2.0      | PEP overvalued vs KO             | **SELL PEP** · **BUY KO**       |
| Z ≤ −2.0      | PEP undervalued vs KO            | **BUY PEP** · **SELL KO**       |
| \|Z\| ≤ 0.5   | Spread reverted to mean          | **CLOSE** open position         |
| otherwise     | Neutral zone                     | Monitor only                    |

---

## Features

- **Live market data** — downloads the last 60 sessions via `yfinance`
- **Rolling Z-Score** — 20-day rolling mean and standard deviation
- **Rich terminal UI** — color-coded alerts, ASCII gauge, historical table
- **Visual Z-Score gauge** — one-line bar showing current position vs ±2 thresholds
- **Statistics panel** — correlation, ratio extremes, active signal count
- **Docker-ready** — multi-stage build, non-root user, color terminal support

---

## Project Structure

```
pairs-trading/
├── src/
│   └── pairs_trading.py    # Core engine
├── Dockerfile               # Multi-stage production build
├── docker-compose.yml       # Single-command runner
├── .dockerignore
├── requirements.txt
└── README.md
```

---

## Quick Start

### Option A — Python (local)

```bash
# 1. Create virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run
python src/pairs_trading.py
```

### Option B — Docker

```bash
# Build and run (one command)
docker compose up --build

# Or with plain Docker
docker build -t pairs-trading .
docker run --rm -it pairs-trading
```

---

## Sample Output

```
╔══════════════════════════════════════════╗
║   PAIRS TRADING ENGINE   v1.0            ║
║   Arbitraje Estadístico · PEP vs KO      ║
╚══════════════════════════════════════════╝

  Precios de Cierre Ajustado
  ┌────────┬───────────────┬────────────────┬──────────┬──────────┐
  │ Ticker │ Precio Actual │ Cierre Anterior│ Cambio 1D│ Cambio 60D│
  ├────────┼───────────────┼────────────────┼──────────┼──────────┤
  │  PEP   │    $148.32    │    $147.90     │  +0.28%  │  -3.12%  │
  │  KO    │     $62.15    │     $62.40     │  -0.40%  │  +1.87%  │
  └────────┴───────────────┴────────────────┴──────────┴──────────┘

  ━━  SEÑAL DE TRADING  ━━

  ╭─── Medidor Z-Score ──────────────────────────────────╮
  │  ─────────────────▏────────┼────────────●────────▏── │
  │  -3.5             -2.0     0           +2.0     +3.5  │
  │  Z-Score actual: +2.3471                              │
  ╰──────────────────────────────────────────────────────╯

  ╔══ ⚡ ALERTA ACTIVA ⚡ ═══════════════════════════════╗
  ║  🔴 VENDER PEP / COMPRAR KO                          ║
  ║                                                       ║
  ║  ▲ LONG  →  KO   (subvaluado respecto al par)        ║
  ║  ▼ SHORT →  PEP  (sobrevaluado respecto al par)      ║
  ╚═══════════════════════════════════════════════════════╝
```

---

## Configuration

All parameters are defined as constants at the top of `src/pairs_trading.py`:

| Parameter        | Default | Description                             |
|------------------|---------|-----------------------------------------|
| `TICKER_A`       | `PEP`   | First leg of the pair                   |
| `TICKER_B`       | `KO`    | Second leg of the pair                  |
| `LOOKBACK_DAYS`  | `60`    | Sessions to download and analyse        |
| `ROLLING_WINDOW` | `20`    | Rolling window for mean/std (days)      |
| `Z_ENTRY`        | `2.0`   | Entry threshold (absolute Z-Score)      |
| `Z_EXIT`         | `0.5`   | Exit / mean-reversion threshold         |

---

## Dependencies

| Package   | Role                              |
|-----------|-----------------------------------|
| `yfinance`| Market data download (Yahoo Finance) |
| `pandas`  | Time-series manipulation          |
| `numpy`   | Numerical computations            |
| `rich`    | Terminal UI — tables, panels, colors |

---

## Extending the Engine

- **Live loop** — wrap `main()` in a `while True` with `time.sleep(60)` for intraday polling
- **Backtesting** — replace `fetch_prices()` output with a CSV feed
- **Notifications** — add Slack/Telegram webhook on `abs(z) >= Z_ENTRY`
- **Multiple pairs** — generalize the ticker config to a list of pairs
- **Cointegration test** — add `statsmodels.tsa.stattools.coint` for pair validation

---

## Disclaimer

This tool is for **educational and research purposes only**.  
It does not constitute financial advice. Past statistical relationships do not guarantee future performance.  
Always consult a licensed financial professional before trading.
