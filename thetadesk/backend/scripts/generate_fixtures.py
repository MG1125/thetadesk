#!/usr/bin/env python3
"""
Generate realistic options chain fixtures for all 7 ThetaDesk ETFs.

Uses Black-Scholes to compute self-consistent Greeks and mid prices at
specific delta targets, then writes one JSON file per ticker to
backend/app/fixtures/.

Run from thetadesk/backend:
    python scripts/generate_fixtures.py
"""
from __future__ import annotations

import json
import math
from datetime import date, timedelta
from pathlib import Path

RISK_FREE  = 0.045
OUTPUT_DIR = Path(__file__).parent.parent / "app" / "fixtures"

# ── Black-Scholes ──────────────────────────────────────────────────────────────

def _cdf(x: float) -> float:
    return (1.0 + math.erf(x / math.sqrt(2.0))) / 2.0

def _phi(x: float) -> float:
    return math.exp(-0.5 * x**2) / math.sqrt(2 * math.pi)

def bs_price(S: float, K: float, T: float, r: float, sigma: float, otype: str) -> float:
    if T <= 0 or sigma <= 0 or S <= 0 or K <= 0:
        return 0.01
    d1 = (math.log(S / K) + (r + 0.5 * sigma**2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    disc = math.exp(-r * T)
    if otype == "call":
        return max(0.01, S * _cdf(d1) - K * disc * _cdf(d2))
    return max(0.01, K * disc * _cdf(-d2) - S * _cdf(-d1))

def bs_greeks(S: float, K: float, T: float, r: float, sigma: float, otype: str) -> dict:
    if T <= 0 or sigma <= 0 or S <= 0 or K <= 0:
        return {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0}
    d1    = (math.log(S / K) + (r + 0.5 * sigma**2) * T) / (sigma * math.sqrt(T))
    d2    = d1 - sigma * math.sqrt(T)
    phi1  = _phi(d1)
    disc  = math.exp(-r * T)
    if otype == "call":
        delta = _cdf(d1)
        theta = (-(S * phi1 * sigma) / (2 * math.sqrt(T)) - r * K * disc * _cdf(d2)) / 365
    else:
        delta = _cdf(d1) - 1.0
        theta = (-(S * phi1 * sigma) / (2 * math.sqrt(T)) + r * K * disc * _cdf(-d2)) / 365
    gamma = phi1 / (S * sigma * math.sqrt(T))
    vega  = S * phi1 * math.sqrt(T) / 100.0
    return {
        "delta": round(delta, 4),
        "gamma": round(gamma, 6),
        "theta": round(theta, 4),
        "vega":  round(vega, 4),
    }

def find_strike(S: float, target_delta: float, T: float, r: float, sigma: float, otype: str) -> float:
    """Binary search for the strike that produces target_delta."""
    if otype == "put":
        lo, hi = S * 0.60, S * 0.999
        for _ in range(64):
            K = (lo + hi) / 2
            d = bs_greeks(S, K, T, r, sigma, "put")["delta"]
            # more OTM (lower K) → less negative delta → d > target → need higher K
            if d > target_delta:
                lo = K
            else:
                hi = K
    else:
        lo, hi = S * 1.001, S * 1.40
        for _ in range(64):
            K = (lo + hi) / 2
            d = bs_greeks(S, K, T, r, sigma, "call")["delta"]
            # more OTM (higher K) → lower delta → d < target → need lower K
            if d > target_delta:
                lo = K
            else:
                hi = K
    return (lo + hi) / 2

def tick_round(K: float, tick: float) -> float:
    return round(round(K / tick) * tick, 2)

def bid_ask(mid: float) -> tuple[float, float]:
    spread = max(0.05, min(0.60, mid * 0.045))
    return round(max(0.01, mid - spread / 2), 2), round(mid + spread / 2, 2)

def next_friday(dte: int) -> str:
    """Return the nearest Friday at least `dte` calendar days from today."""
    d = date.today() + timedelta(days=dte)
    while d.weekday() != 4:
        d += timedelta(days=1)
    return d.isoformat()


# ── Ticker configs ─────────────────────────────────────────────────────────────
#
# base_iv      : near-ATM implied volatility
# put_skew     : additional IV per 1% further OTM on puts (steepness of put wing)
# call_skew    : IV reduction per 1% further OTM on calls (usually small)

CONFIGS: dict[str, dict] = {
    "SPY": {
        "price": 528.50, "change_pct":  0.42, "base_iv": 0.178,
        "ivr": 62,  "skew": 1.13, "score_mod":  8, "tick": 1.0,
        "put_skew": 0.30, "call_skew": 0.10,
        "sparkline": [510.2, 515.8, 512.3, 518.9, 522.1, 519.4, 525.3, 528.1, 527.5, 528.5],
    },
    "QQQ": {
        "price": 445.20, "change_pct": -0.38, "base_iv": 0.220,
        "ivr": 58,  "skew": 1.18, "score_mod":  8, "tick": 1.0,
        "put_skew": 0.35, "call_skew": 0.12,
        "sparkline": [422.1, 428.4, 432.8, 429.5, 435.2, 438.6, 441.3, 443.0, 444.8, 445.2],
    },
    "IWM": {
        "price": 198.40, "change_pct": -0.72, "base_iv": 0.262,
        "ivr": 71,  "skew": 1.24, "score_mod":  2, "tick": 0.5,
        "put_skew": 0.40, "call_skew": 0.15,
        "sparkline": [201.2, 199.8, 202.3, 198.6, 195.4, 197.8, 199.2, 196.8, 198.9, 198.4],
    },
    "TLT": {
        "price":  92.30, "change_pct": -0.18, "base_iv": 0.158,
        "ivr": 55,  "skew": 1.08, "score_mod":  2, "tick": 0.5,
        "put_skew": 0.20, "call_skew": 0.08,
        "sparkline": [94.8, 94.2, 93.6, 93.9, 93.1, 92.8, 92.5, 92.6, 92.4, 92.3],
    },
    "XLK": {
        "price": 218.60, "change_pct":  0.55, "base_iv": 0.214,
        "ivr": 60,  "skew": 1.16, "score_mod":  8, "tick": 0.5,
        "put_skew": 0.33, "call_skew": 0.12,
        "sparkline": [208.4, 211.2, 213.8, 212.5, 215.0, 216.3, 217.8, 218.1, 218.9, 218.6],
    },
    "XLE": {
        "price":  89.40, "change_pct": -0.45, "base_iv": 0.238,
        "ivr": 68,  "skew": 1.22, "score_mod":  2, "tick": 0.5,
        "put_skew": 0.38, "call_skew": 0.14,
        "sparkline": [91.2, 90.8, 91.5, 90.2, 89.8, 90.3, 89.6, 88.9, 89.2, 89.4],
    },
    "GLD": {
        "price": 230.50, "change_pct":  0.63, "base_iv": 0.138,
        "ivr": 72,  "skew": 1.05, "score_mod":  8, "tick": 0.5,
        "put_skew": 0.18, "call_skew": 0.06,
        "sparkline": [218.6, 221.3, 223.8, 225.2, 226.9, 228.1, 229.4, 229.8, 230.3, 230.5],
    },
}

PUT_TARGETS  = [-0.30, -0.25, -0.20, -0.15]
CALL_TARGETS = [ 0.30,  0.25,  0.20,  0.15]
DTE_TARGETS  = [35, 49]


def generate_fixture(sym: str) -> dict:
    cfg  = CONFIGS[sym]
    S    = cfg["price"]
    iv   = cfg["base_iv"]
    tick = cfg["tick"]

    expiries  = [next_friday(d) for d in DTE_TARGETS]
    contracts = []

    for exp_str in expiries:
        dte = (date.fromisoformat(exp_str) - date.today()).days
        T   = dte / 365.0

        # ── OTM puts (bull / credit setups) ───────────────────────────────────
        for target in PUT_TARGETS:
            K_raw     = find_strike(S, target, T, RISK_FREE, iv, "put")
            K         = tick_round(K_raw, tick)
            moneyness = max(0.0, (S - K) / S)
            put_iv    = round(min(iv + moneyness * cfg["put_skew"], iv * 1.60), 4)
            g         = bs_greeks(S, K, T, RISK_FREE, put_iv, "put")
            mid       = bs_price(S, K, T, RISK_FREE, put_iv, "put")
            b, a      = bid_ask(mid)
            oi        = max(600, int(14000 * abs(g["delta"])))
            contracts.append({
                "ticker":           f"{sym}{exp_str.replace('-','')[2:]}P{int(K * 1000):08d}",
                "contract_type":    "put",
                "expiration_date":  exp_str,
                "strike":           K,
                "dte":              dte,
                "delta":            g["delta"],
                "theta":            g["theta"],
                "vega":             g["vega"],
                "gamma":            g["gamma"],
                "iv":               put_iv,
                "bid":              b,
                "ask":              a,
                "volume":           max(120, int(oi * 0.15)),
                "open_interest":    oi,
                "underlying_price": S,
            })

        # ── OTM calls (bear / credit setups) ──────────────────────────────────
        for target in CALL_TARGETS:
            K_raw     = find_strike(S, target, T, RISK_FREE, iv, "call")
            K         = tick_round(K_raw, tick)
            moneyness = max(0.0, (K - S) / S)
            call_iv   = round(max(iv - moneyness * cfg["call_skew"], iv * 0.82), 4)
            g         = bs_greeks(S, K, T, RISK_FREE, call_iv, "call")
            mid       = bs_price(S, K, T, RISK_FREE, call_iv, "call")
            b, a      = bid_ask(mid)
            oi        = max(400, int(10000 * g["delta"]))
            contracts.append({
                "ticker":           f"{sym}{exp_str.replace('-','')[2:]}C{int(K * 1000):08d}",
                "contract_type":    "call",
                "expiration_date":  exp_str,
                "strike":           K,
                "dte":              dte,
                "delta":            g["delta"],
                "theta":            g["theta"],
                "vega":             g["vega"],
                "gamma":            g["gamma"],
                "iv":               call_iv,
                "bid":              b,
                "ask":              a,
                "volume":           max(90, int(oi * 0.12)),
                "open_interest":    oi,
                "underlying_price": S,
            })

    return {
        "ticker":          sym,
        "price":           S,
        "change_pct":      cfg["change_pct"],
        "contracts":       contracts,
        "sparkline":       cfg["sparkline"],
        "ticker_ivr":      cfg["ivr"],
        "put_call_skew":   cfg["skew"],
        "earnings_flag":   False,
        "rv_iv_score_mod": cfg["score_mod"],
        "_generated":      date.today().isoformat(),
    }


if __name__ == "__main__":
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Generating fixtures → {OUTPUT_DIR}\n")
    for sym in CONFIGS:
        fixture = generate_fixture(sym)
        path    = OUTPUT_DIR / f"{sym.lower()}.json"
        path.write_text(json.dumps(fixture, indent=2))

        exps   = sorted({c["expiration_date"] for c in fixture["contracts"]})
        deltas = [round(c["delta"], 2) for c in fixture["contracts"][:4]]
        print(
            f"  {sym:4s}  ${fixture['price']:7.2f}  iv={int(CONFIGS[sym]['base_iv']*100)}%"
            f"  ivr={fixture['ticker_ivr']}  {len(fixture['contracts'])} contracts"
            f"  exp: {' / '.join(exps)}"
        )
        print(f"        put deltas: {deltas}")
    print(f"\nDone.")
