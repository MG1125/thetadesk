# ThetaDesk — Claude Code Briefing
> Paste this as your first message in any new Claude Code session.
> Say "build X" or "fix Y" and Claude picks up exactly where we left off.

---

## What ThetaDesk Is
An AI-powered ETF options copilot for premium-selling strategies (short puts, credit spreads, iron condors). It scans ETF options chains, scores setups by expected value, generates AI trade theses, and produces plain-English trade briefs. The user approves every trade — the engine does the research.

---

## Stack
| Layer | Tech |
|---|---|
| Frontend | Next.js 14 App Router, TypeScript, Tailwind CSS |
| Backend | Python FastAPI, uvicorn |
| Data | Polygon.io (price/aggs), yfinance (options chain) |
| AI | Anthropic Claude API (sonnet-4-6) |
| Cache | In-process TTL dict (10 min), `backend/app/services/cache.py` |

---

## Project Layout
```
thetadesk/
├── .env                          # POLYGON_API_KEY, ANTHROPIC_API_KEY
├── thetadesk_v1.html             # Original single-file prototype
├── ThetaDesk_Technical_Brief.html
│
├── backend/
│   ├── .venv/                    # Python virtualenv
│   ├── requirements.txt
│   └── app/
│       ├── main.py               # FastAPI app, includes all routers
│       ├── config.py             # loads .env → POLYGON_API_KEY, ANTHROPIC_API_KEY
│       ├── services/
│       │   ├── cache.py          # TTL dict cache (get_cached/set_cached)
│       │   ├── market_data.py    # yfinance options chain + Polygon price (free tier)
│       │   ├── polygon.py        # Polygon options snapshot (Options Starter tier)
│       │   ├── claude_service.py # Thesis generation (tool use, prompt cached)
│       │   ├── scorer.py         # Claude batch scorer (deduped, prompt cached)
│       │   ├── volatility.py     # RV/IV spread calc (polygon-api-client)
│       │   ├── ivr.py            # Real IV Rank via 90-day RV range (Polygon aggs)
│       │   ├── vix.py            # VIX + VIX3M term structure (yfinance)
│       │   ├── regime.py         # Market Regime Detector (6 regimes)
│       │   ├── discovery.py      # Strategy Discovery Engine (EV + Kelly sizing)
│       │   └── report_service.py # Plain-English trade brief (Claude tool use)
│       └── api/routes/
│           ├── scan.py           # POST /api/scan — options chain + discovery
│           ├── thesis.py         # POST /api/thesis — full AI trade thesis
│           ├── score.py          # POST /api/score-batch, GET /api/volatility/{sym}
│           ├── regime.py         # GET /api/regime/{symbol}
│           └── report.py         # POST /api/report
│
└── frontend/
    ├── .env.local                # NEXT_PUBLIC_API_URL, NEXT_PUBLIC_MOCK_SCAN
    ├── app/
    │   ├── globals.css           # Design tokens (CSS vars), CRT overlay
    │   ├── layout.tsx
    │   └── page.tsx              # Dashboard — all state, all fetch logic lives here
    ├── components/
    │   ├── Header.tsx            # Logo, live dot, portfolio stats
    │   ├── TickerTape.tsx        # ETF ticker bar (SPY QQQ IWM TLT XLK XLE GLD)
    │   ├── ScannerPanel.tsx      # Left panel — setup list, filter buttons (dumb component)
    │   ├── TradeCard.tsx         # Individual setup card with score/bias
    │   ├── DetailPanel.tsx       # Center panel — Greeks, thesis, regime badge, Brief button
    │   ├── ReportModal.tsx       # Plain-English trade brief overlay
    │   ├── RulesPanel.tsx        # Right panel top — risk rules + perf stats
    │   └── JournalPanel.tsx      # Right panel bottom — trade history
    └── lib/
        ├── types.ts              # Trade, Regime, ReportData, DiscoveredSetup, etc.
        ├── api.ts                # fetchScan, fetchThesis, fetchScoreBatch, fetchRegime, fetchReport
        ├── transform.ts          # contractsToTrades, discoveredToTrades
        ├── mockData.ts           # TICKERS, TRADES, RULES, JOURNAL (mock fallback)
        └── utils.ts              # ivrColor, biasColor, biasBg, biasBorder
```

---

## API Contracts

### POST /api/scan
```json
Request:  { "ticker": "SPY" }
Response: {
  "ticker": "SPY", "price": 528.50, "change_pct": 0.42,
  "contracts": [...],
  "discovered_setups": [...]    ← ranked by EV, top 10
}
Query: ?mock=1  → returns hardcoded SPY chain (bypasses yfinance/Polygon)
```

### POST /api/score-batch
```json
Request:  { "setups": [{ "symbol", "strategy", "delta", "ivr", "prob", "dte", "credit", "maxLoss" }] }
Response: { "scores": [{ "symbol", "strategy", "score": 82, "bias": "bull" }] }
```

### POST /api/thesis
```json
Request:  { "sym", "strategy", "bias", "price", "strikes", "expiry", "dte", "credit",
            "maxGain", "maxLoss", "prob", "ivr", "iv", "delta", "theta", "vega", "gamma", "be" }
Response: { "thesis": "...", "invalidation": ["...x3"], "cautions": ["...x2-3"] }
```

### GET /api/regime/{symbol}
```json
Response: {
  "regime": "MEAN_REVERTING",
  "label": "Mean Reverting",
  "color": "blue",
  "description": "...",
  "optimal_strategies": ["Iron Condor", "Put Credit Spread"],
  "avoid_strategies": ["Bull Debit Spread"],
  "ivr": 42,
  "inputs": { "vix", "vix3m", "term_structure", "contango", "price_vs_ma50", "rv_iv_spread" }
}
```

### GET /api/volatility/{symbol}
```json
Response: { "symbol", "rv", "iv", "spread", "edge": true, "signal": "...", "score_mod": 8 }
```

### POST /api/report
```json
Request:  { "trade": {...}, "regime": {...}, "rv_iv": {...} }
Response: {
  "headline": "SPY Put Credit Spread — Clear Edge, Enter at Open",
  "verdict": "ENTER",
  "plain_english": "...",
  "why_now": "...",
  "the_math": "...",
  "regime_context": "...",
  "what_kills_it": ["...x3"],
  "management_rules": ["...x2-3"]
}
```

---

## Data Flow
```
User selects ticker
  → fetchRegime(symbol)            parallel ─┐
  → fetchScan(symbol)              parallel ─┤
      → discover_setups()                    │
      → discoveredToTrades()                 │
      → fetchScoreBatch()          (pass 2)  │
      → AI score re-ranks setups             │
  → setRegime()                   ←──────────┘
  → setTrades() sorted by score

User clicks a trade card
  → fetchThesis() → aiThesis shown in DetailPanel

User clicks "◎ Brief"
  → fetchReport(trade, regime) → ReportModal opens
```

---

## Key Design Decisions
- **ScannerPanel is a dumb component** — all state and fetch logic lives in `page.tsx`
- **Two-pass scoring**: pass 1 = discovery engine (EV-ranked), pass 2 = Claude batch re-rank
- **Mock mode**: `NEXT_PUBLIC_MOCK_SCAN=true` in `.env.local` bypasses live API calls
- **Prompt caching**: system prompts in `claude_service.py`, `scorer.py`, `report_service.py` all use `cache_control: ephemeral`
- **Regime filtering**: discovery engine suppresses `avoid_strategies` for current regime
- **IVR**: currently `iv * 100` proxy in transform.ts; real IVR via `ivr.py` returned in regime endpoint

---

## Regime System (6 Types)
| Regime | VIX | Term Structure | Trend | Optimal |
|---|---|---|---|---|
| HIGH_VOL_FEAR | ≥28 | any | any | Put Credit Spread, Iron Condor |
| LOW_VOL_GRIND | ≤15 | <0.92 (contango) | flat | Debit Spreads |
| TRENDING_BULL | any | any | >4% above MA50 | CSP, Short Put, Put Credit Spread |
| TRENDING_BEAR | any | any | >4% below MA50 | Call Credit Spread |
| MEAN_REVERTING | <22 | any | ±2.5% of MA50 | Iron Condor, Credit Spreads |
| TRANSITIONAL | any | any | else | Put Credit Spread only |

---

## Build Phases

### Phase 1 — Complete ✅
Basic scan → hardcoded filter → Claude score → Claude thesis

### Phase 2 — Complete ✅
- Real strategy discovery engine (Short Put, PCS, CCS, Iron Condor)
- EV calculation + Kelly sizing
- VIX term structure service
- IVR service (90-day RV range proxy)
- Market Regime Detector (6 regimes)
- RV/IV spread service (connected to scorer via score_mod)

### Phase 3 — Complete ✅
- Discovery engine ranks by EV × regime affinity
- Regime badge in DetailPanel
- Plain-English report (Claude tool use) + ReportModal
- All Claude calls prompt-cached

### Phase 4 — Not Started
- Supabase: schema for scans, setups, scores, trade outcomes
- Performance feedback loop: win rate by strategy + IVR bucket
- Blended PoP: δ-derived × historical win rate
- Scheduled background scanner (every 15 min market hours)
- Put/Call Skew ratio
- GEX (Gamma Exposure) calculation

---

## Running the Project
```bash
# Backend
cd thetadesk/backend
.venv/bin/uvicorn app.main:app --reload --port 8000

# Frontend
cd thetadesk/frontend
npm run dev

# Test mock scan + discovery
curl -X POST "http://localhost:8000/api/scan?mock=1" \
  -H "Content-Type: application/json" -d '{"ticker":"SPY"}'

# Test regime
curl http://localhost:8000/api/regime/SPY

# Health
curl http://localhost:8000/health
```

---

## Known Limitations / Next Targets
1. **Real IVR not yet surfaced in TradeCard** — `ivr.py` exists, returned in regime endpoint, but trade cards still show `iv * 100` from transform.ts
2. **Volatility.py disconnected from scorer** — `score_mod` from RV/IV spread not yet passed into `batch_score_setups`
3. **No Supabase** — journal is mock data, no trade outcome tracking
4. **Polygon free tier** — options snapshot endpoints in `volatility.py` and `polygon.py` require Options Starter plan; `ivr.py` and price aggs work on free tier
5. **VIX via yfinance** — will rate-limit under load; consider caching aggressively or Polygon index data
