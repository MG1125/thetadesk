# ThetaDesk

ETF options copilot for retail traders focused on defined-risk strategies.
An AI-powered ETF options copilot for retail traders focused on premium-selling strategies — short puts, credit spreads, and iron condors. Scans ETF options chains, scores setups by expected value, detects market regime, and generates plain-English trade briefs powered by Claude.

---

## Stack

| Layer    | Technology                               |
|----------|------------------------------------------|
| Frontend | Next.js 14 · Tailwind CSS · TypeScript   |
| Backend  | Python FastAPI                           |
| Data     | Polygon.io options chain API             |
| AI       | Anthropic Claude API                     |
| Layer    | Technology |
|----------|------------|
| Frontend | Next.js 14 App Router · TypeScript · Tailwind CSS |
| Backend  | Python FastAPI · uvicorn |
| Data     | Polygon.io aggs (free tier) · yfinance options chain |
| AI       | Anthropic Claude API (claude-sonnet-4-6) |
| Cache    | In-process TTL dict (10 min) |

---

## Features

- **Strategy Discovery Engine** — constructs Short Put, Put Credit Spread, Call Credit Spread, and Iron Condor setups at delta targets [0.15, 0.20, 0.25, 0.30], ranked by Expected Value × regime affinity
- **Two-Pass Scoring** — Pass 1: EV-ranked discovery. Pass 2: Claude batch re-rank with RV/IV score_mod applied
- **Market Regime Detector** — 6 regimes (High Vol Fear, Low Vol Grind, Trending Bull, Trending Bear, Mean Reverting, Transitional) using VIX, term structure, and price vs 50-day MA
- **Real IV Rank** — 90-day rolling RV range via Polygon daily aggs (free tier)
- **RV/IV Edge Signal** — async realized vol vs implied vol spread, score_mod wired into final rankings
- **Sparklines** — 10-day price history bar charts on every trade card
- **Put/Call Skew** — OTM put IV ÷ OTM call IV displayed in the Greeks panel
- **Earnings Detection** — yfinance calendar flag with amber warning in the detail view
- **Live Risk Rules** — 5 rules derived from regime, VIX, IVR, term structure, and P/C skew
- **AI Trade Thesis** — per-trade Claude analysis with invalidation levels and cautions
- **Plain-English Trade Brief** — full ReportModal via Claude tool use (ENTER / PASS / WATCH verdict)
- **Save to Journal** — localStorage persistence with "✓ Saved!" confirmation
- **Prompt Caching** — all three Claude service calls use `cache_control: ephemeral`
- **Per-Ticker Fixtures** — BS-priced offline fixtures for all 7 ETFs with auto-rolling expiry dates

---

## Getting Started

### Prerequisites

- Node.js 18+
- Python 3.11+
- Polygon.io API key (free tier works)
- Anthropic API key

### 1. Environment

```bash
cp .env.example .env
# fill in POLYGON_API_KEY and ANTHROPIC_API_KEY
# Add POLYGON_API_KEY and ANTHROPIC_API_KEY
```

### 2. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload    # → http://localhost:8000
```

### 2. Frontend
### 3. Frontend

```bash
cd frontend
npm install
npm run dev
# → http://localhost:3000
npm run dev                      # → http://localhost:3000
```

### 3. Backend
### 4. Mock / Offline Mode

Set in `frontend/.env.local` to bypass all live API calls:

```
NEXT_PUBLIC_MOCK_SCAN=true
```

Each of the 7 ETF tickers (SPY, QQQ, IWM, TLT, XLK, XLE, GLD) loads from a pre-generated fixture in `backend/app/fixtures/`. To regenerate:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
# → http://localhost:8000  (docs at /docs)
python scripts/generate_fixtures.py
```

---

## Project Structure

```
thetadesk/
├── frontend/
│   ├── app/              # Next.js App Router
│   ├── components/       # Header, TickerTape, ScannerPanel, DetailPanel, ...
│   └── lib/              # Types, mock data, utilities
├── backend/
│   └── app/
│       ├── api/routes/   # FastAPI route handlers
│       ├── services/     # Polygon + Claude integrations
│       └── models/       # Pydantic schemas
├── .env.example
└── README.md
│   ├── app/
│   │   ├── api/routes/         # scan, thesis, score, regime, report
│   │   ├── services/
│   │   │   ├── cache.py        # TTL dict cache
│   │   │   ├── market_data.py  # Polygon price + yfinance options chain
│   │   │   ├── discovery.py    # Strategy discovery + EV/Kelly sizing
│   │   │   ├── scorer.py       # Claude batch scorer (deduped, prompt cached)
│   │   │   ├── claude_service.py  # AI trade thesis
│   │   │   ├── report_service.py  # Plain-English brief (tool use)
│   │   │   ├── regime.py       # Market regime classifier
│   │   │   ├── ivr.py          # Real IV Rank (Polygon aggs)
│   │   │   ├── volatility.py   # RV/IV spread (free-tier async)
│   │   │   └── vix.py          # VIX + VIX3M term structure
│   │   └── fixtures/           # Offline test data (SPY QQQ IWM TLT XLK XLE GLD)
│   └── scripts/
│       └── generate_fixtures.py
├── frontend/
│   ├── app/
│   │   └── page.tsx            # All state and fetch logic
│   ├── components/
│   │   ├── Header.tsx
│   │   ├── TickerTape.tsx
│   │   ├── ScannerPanel.tsx    # Trade list (dumb component)
│   │   ├── TradeCard.tsx       # Score bar + sparkline + stats grid
│   │   ├── DetailPanel.tsx     # Greeks + thesis + earnings flag + P/C skew
│   │   ├── ReportModal.tsx     # Plain-English trade brief overlay
│   │   ├── RulesPanel.tsx      # Live risk rules from regime
│   │   └── JournalPanel.tsx    # localStorage trade journal
│   └── lib/
│       ├── types.ts
│       ├── api.ts
│       ├── transform.ts        # Discovered setups → Trade objects
│       └── mockData.ts
└── .env.example
```

---

## API Routes

| Method | Route | Description |
|--------|-------|-------------|
| `POST` | `/api/scan` | Options chain + discovery. `?mock=1` loads fixture |
| `POST` | `/api/thesis` | AI trade thesis (Claude tool use) |
| `POST` | `/api/score-batch` | Claude batch scorer with deduplication |
| `GET`  | `/api/regime/{symbol}` | Market regime + IVR |
| `GET`  | `/api/volatility/{symbol}` | RV/IV spread + edge signal |
| `POST` | `/api/report` | Plain-English trade brief (ENTER/PASS/WATCH) |

---

## Regime System

| Regime | Condition | Optimal Strategies |
|--------|-----------|-------------------|
| High Vol Fear | VIX ≥ 28 | Put Credit Spread, Iron Condor |
| Low Vol Grind | VIX ≤ 15 + contango | Debit Spreads |
| Trending Bull | Price > 4% above 50MA | CSP, Short Put, PCS |
| Trending Bear | Price > 4% below 50MA | Call Credit Spread |
| Mean Reverting | VIX < 22, price ±2.5% of 50MA | Iron Condor, Credit Spreads |
| Transitional | Everything else | Put Credit Spread |

---

## Build Status

| Phase | Status | Description |
|-------|--------|-------------|
| Phase 1 | ✅ Complete | Scan → score → AI thesis |
| Phase 2 | ✅ Complete | Discovery engine, regime detector, IVR, RV/IV, VIX |
| Phase 3 | ✅ Complete | Plain-English report, regime badge, prompt caching |
| Phase 4 | 🔲 Planned | Supabase schema, feedback loop, scheduled scanner |
