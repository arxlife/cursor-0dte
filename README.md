# 0DTE SPY Scalping Engine

Automated day-trading engine for **SPY 0DTE options** on Alpaca. Combines five intraday signal strategies, scores them into a composite entry, and manages fast exits with take-profit, stop-loss, and trailing stops.

## Strategies

| Strategy | Logic |
|----------|-------|
| **VWAP Bounce** | Reclaim/rejection at session VWAP, mean reversion when extended |
| **EMA Momentum** | 9/21 EMA cross + MACD histogram acceleration |
| **Bollinger Reversion** | Pierces lower/upper band then reverses; avoids squeeze |
| **Breakout** | 30-bar range break with volume surge or ATR momentum burst |
| **RSI Extreme** | Oversold/overbought reversals with candle confirmation |

Signals are weighted and aggregated. An entry fires when composite score ≥ `min_composite_score` (default 0.55).

## Quick start (Docker — recommended)

On Windows, run Docker through **WSL** (Docker Desktop with WSL2 backend):

```bash
# From WSL
cd /mnt/c/Users/arxli/OneDrive/Cursor/0dte
cp .env.example .env          # add your Alpaca keys
docker compose up --build -d
```

Or from PowerShell:

```powershell
wsl -e bash -lc "cd /mnt/c/Users/arxli/OneDrive/Cursor/0dte && docker compose up --build -d"
```

Dashboard: **http://localhost:47823**

```bash
docker compose logs -f        # tail engine output
docker compose down           # stop
```

Set `DRY_RUN=false` in `.env` when ready for paper orders.

## Quick start (local Python)

```bash
cd 0dte
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
copy .env.example .env        # add your Alpaca keys
```

### Paper trade (recommended first)

```bash
python -m src.main --dry-run    # signals only, no orders
python -m src.main              # live paper orders
```

### Live web dashboard

```bash
# Docker (port 47823)
docker compose up --build

# Local
python -m src.run_with_dashboard --dry-run
# Open http://127.0.0.1:8787
```

The dashboard streams via WebSocket:
- Live P&L curve (realized + unrealized)
- Composite + per-strategy signals
- Open positions with mark-to-market
- Full trade log and activity feed

### One-shot diagnostics

```bash
python scripts/signal_check.py
python -m src.main --once --dry-run
```

## Configuration

Edit `config.yaml`:

- **Frequency**: `poll_interval_seconds`, `max_daily_trades` (default 80)
- **Risk**: `take_profit_pct`, `stop_loss_pct`, `trailing_stop_pct`, `daily_loss_limit_pct`
- **Sizing**: `contracts_per_trade`, `max_open_positions`
- **Session**: `session_start` / `session_end` (US/Eastern)

## Alpaca MCP integration

The engine uses the **Alpaca Python SDK** (same API as the Cursor Alpaca MCP server). Use MCP tools to monitor and override while the engine runs:

| MCP Tool | Use |
|----------|-----|
| `get_account_info` | Equity, buying power, options level |
| `get_clock` | Market open/close |
| `get_stock_bars` | Verify SPY bar data |
| `get_option_contracts` | Inspect today's SPY chain |
| `get_all_positions` | Open 0DTE positions |
| `place_option_order` | Manual entry/exit |
| `close_all_positions` | Emergency flat |

## Architecture

```
SPY 1-min bars → indicators (VWAP, EMA, BB, RSI, MACD, ATR)
              → 5 strategies → composite scorer
              → option selector (ATM 0DTE)
              → risk manager → Alpaca execution
```

## CI/CD (GitHub Actions + self-hosted runner)

Pipeline: **test → Docker build → deploy** on push to `main`.

### 1. Register a self-hosted runner on your server

```bash
# On the Linux deploy server
export RUNNER_URL="https://github.com/YOUR_USER/0dte"
export RUNNER_TOKEN="<token from GitHub → Settings → Actions → Runners → New>"
chmod +x scripts/setup-runner.sh
./scripts/setup-runner.sh
```

Runner labels: `self-hosted`, `linux`, `0dte`

### 2. Prepare production directory

```bash
sudo mkdir -p /opt/0dte
sudo cp .env.example /opt/0dte/.env   # fill in Alpaca keys
```

### 3. GitHub repository variables (optional)

| Variable | Default | Purpose |
|----------|---------|---------|
| `DEPLOY_DIR` | `/opt/0dte` | Where containers run |
| `HEALTH_URL` | `http://127.0.0.1:47823/api/health` | Post-deploy check |

### 4. Push to deploy

```bash
git push origin main   # triggers build, test, deploy on runner
```

PRs run tests + optional Docker smoke (uses `/opt/0dte/.env` if present).

### Run tests locally

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest tests/ -v
```

## Risk disclaimer

0DTE options are extremely risky. Theta decay, wide spreads, and slippage can erase gains quickly. This is educational software — start on **paper**, size small, and never risk capital you cannot afford to lose.
