"""
Strategy Discovery Engine.

Constructs all viable defined-risk options setups from a raw contracts array,
scores each by Expected Value, applies regime filtering, and returns the top 10.

Supported structures: Short Put, Put Credit Spread, Call Credit Spread, Iron Condor.
"""

from __future__ import annotations

from app.services.cache import get_cached, set_cached

DELTA_TARGETS = [0.15, 0.20, 0.25, 0.30]


# ── Contract lookup helpers ───────────────────────────────────────────────────

def _mid(c: dict) -> float:
    bid = c.get("bid") or 0
    ask = c.get("ask") or bid
    return (bid + ask) / 2


def _nearest_delta(contracts: list[dict], ctype: str, expiry: str, target: float) -> dict | None:
    pool = [
        c for c in contracts
        if c["contract_type"] == ctype
        and c["expiration_date"] == expiry
        and c.get("delta") is not None
        and (c.get("bid") or 0) > 0.05
    ]
    if not pool:
        return None
    signed = -target if ctype == "put" else target
    return min(pool, key=lambda c: abs(c["delta"] - signed))


def _long_leg(contracts: list[dict], ctype: str, expiry: str, short_strike: float, direction: str) -> dict | None:
    pool = [
        c for c in contracts
        if c["contract_type"] == ctype
        and c["expiration_date"] == expiry
        and c.get("strike") is not None
        and (c.get("ask") or 0) > 0
    ]
    if direction == "lower":
        candidates = [c for c in pool if c["strike"] < short_strike]
        return max(candidates, key=lambda c: c["strike"]) if candidates else None
    candidates = [c for c in pool if c["strike"] > short_strike]
    return min(candidates, key=lambda c: c["strike"]) if candidates else None


# ── EV and Kelly ─────────────────────────────────────────────────────────────

def _ev(credit: float, max_loss: float, prob_profit: float) -> float:
    """Expected value per share of a defined-outcome credit trade.

    ``credit`` is the premium kept on a win; ``max_loss`` is the loss on a
    loss, already net of that credit (e.g. spread width - credit).
    """
    return (prob_profit * credit) - ((1.0 - prob_profit) * max_loss)


def _kelly(prob_profit: float, credit: float, max_loss: float) -> float:
    """Half-Kelly fraction of capital, capped at 25%.

    Win ``credit`` with probability ``prob_profit``; lose ``max_loss`` (net of
    credit) otherwise. Full Kelly is f* = (b*p - q) / b with b = credit / max_loss.
    """
    if credit <= 0 or max_loss <= 0 or not 0.0 < prob_profit < 1.0:
        return 0.0
    b = credit / max_loss
    p = prob_profit
    q = 1.0 - p
    full = max(0.0, (b * p - q) / b)
    return round(min(full * 0.5, 0.25), 4)


def _dte_for_expiry(contracts: list[dict], expiry: str) -> int:
    return next((c["dte"] for c in contracts if c["expiration_date"] == expiry), 0)


# ── Setup constructors ────────────────────────────────────────────────────────

def _short_put(contracts: list[dict], expiry: str, delta: float, symbol: str, price: float) -> dict | None:
    short = _nearest_delta(contracts, "put", expiry, delta)
    if not short:
        return None
    credit   = round(_mid(short), 2)
    if credit < 0.10:
        return None
    max_loss = round((short["strike"] - credit) * 100)
    max_gain = round(credit * 100)
    prob     = round((1 - abs(short["delta"])) * 100)
    ev       = _ev(credit, max_loss / 100, prob / 100)
    return {
        "symbol": symbol, "price": price, "strategy": "Short Put", "bias": "bull",
        "short_strike": short["strike"], "long_strike": None,
        "credit": credit, "max_gain": max_gain, "max_loss": max_loss, "prob": prob,
        "delta": short["delta"], "theta": short.get("theta"), "vega": short.get("vega"),
        "gamma": short.get("gamma"), "iv": short.get("iv"),
        "strikes": f"${short['strike']}", "expiry": expiry,
        "dte": _dte_for_expiry(contracts, expiry), "ev": round(ev, 4),
        "kelly": _kelly(prob / 100, credit, max_loss / 100),
    }


def _put_credit_spread(contracts: list[dict], expiry: str, delta: float, symbol: str, price: float) -> dict | None:
    short = _nearest_delta(contracts, "put", expiry, delta)
    if not short:
        return None
    long  = _long_leg(contracts, "put", expiry, short["strike"], "lower")
    if not long:
        return None
    credit = round(_mid(short) - _mid(long), 2)
    if credit < 0.05:
        return None
    width    = short["strike"] - long["strike"]
    max_loss = round((width - credit) * 100)
    max_gain = round(credit * 100)
    prob     = round((1 - abs(short["delta"])) * 100)
    ev       = _ev(credit, max_loss / 100, prob / 100)
    return {
        "symbol": symbol, "price": price, "strategy": "Put Credit Spread", "bias": "bull",
        "short_strike": short["strike"], "long_strike": long["strike"],
        "credit": credit, "max_gain": max_gain, "max_loss": max_loss, "prob": prob,
        "delta": short["delta"], "theta": short.get("theta"), "vega": short.get("vega"),
        "gamma": short.get("gamma"), "iv": short.get("iv"),
        "strikes": f"${short['strike']} / ${long['strike']}", "expiry": expiry,
        "dte": _dte_for_expiry(contracts, expiry), "ev": round(ev, 4),
        "kelly": _kelly(prob / 100, credit, max_loss / 100),
    }


def _call_credit_spread(contracts: list[dict], expiry: str, delta: float, symbol: str, price: float) -> dict | None:
    short = _nearest_delta(contracts, "call", expiry, delta)
    if not short:
        return None
    long  = _long_leg(contracts, "call", expiry, short["strike"], "higher")
    if not long:
        return None
    credit = round(_mid(short) - _mid(long), 2)
    if credit < 0.05:
        return None
    width    = long["strike"] - short["strike"]
    max_loss = round((width - credit) * 100)
    max_gain = round(credit * 100)
    prob     = round((1 - abs(short["delta"])) * 100)
    ev       = _ev(credit, max_loss / 100, prob / 100)
    return {
        "symbol": symbol, "price": price, "strategy": "Call Credit Spread", "bias": "bear",
        "short_strike": short["strike"], "long_strike": long["strike"],
        "credit": credit, "max_gain": max_gain, "max_loss": max_loss, "prob": prob,
        "delta": short["delta"], "theta": short.get("theta"), "vega": short.get("vega"),
        "gamma": short.get("gamma"), "iv": short.get("iv"),
        "strikes": f"${short['strike']} / ${long['strike']}", "expiry": expiry,
        "dte": _dte_for_expiry(contracts, expiry), "ev": round(ev, 4),
        "kelly": _kelly(prob / 100, credit, max_loss / 100),
    }


def _iron_condor(contracts: list[dict], expiry: str, put_delta: float, call_delta: float, symbol: str, price: float) -> dict | None:
    ps = _put_credit_spread(contracts, expiry, put_delta, symbol, price)
    cs = _call_credit_spread(contracts, expiry, call_delta, symbol, price)
    if not ps or not cs:
        return None
    credit   = round(ps["credit"] + cs["credit"], 2)
    max_gain = round(credit * 100)
    put_w    = ps["short_strike"] - ps["long_strike"]
    call_w   = cs["long_strike"] - cs["short_strike"]
    max_loss = round((max(put_w, call_w) - credit) * 100)
    # Profit needs price to stay between both short strikes, so the chance of
    # finishing beyond either wing adds up rather than averaging.
    prob     = max(0, round((1 - abs(ps["delta"]) - abs(cs["delta"])) * 100))
    ev       = _ev(credit, max_loss / 100, prob / 100)
    return {
        "symbol": symbol, "price": price, "strategy": "Iron Condor", "bias": "neutral",
        "short_strike": ps["short_strike"], "long_strike": ps["long_strike"],
        "short_call_strike": cs["short_strike"], "long_call_strike": cs["long_strike"],
        "credit": credit, "max_gain": max_gain, "max_loss": max_loss, "prob": prob,
        "delta": round((ps["delta"] or 0) + (cs["delta"] or 0), 4),
        "theta": round((ps["theta"] or 0) + (cs["theta"] or 0), 4),
        "vega":  round((ps["vega"]  or 0) + (cs["vega"]  or 0), 4),
        "gamma": round((ps["gamma"] or 0) + (cs["gamma"] or 0), 6),
        "iv":    round(((ps["iv"] or 0) + (cs["iv"] or 0)) / 2, 4),
        "strikes": f"${ps['long_strike']}/{ps['short_strike']} · ${cs['short_strike']}/{cs['long_strike']}",
        "expiry": expiry, "dte": ps["dte"], "ev": round(ev, 4),
        "kelly": _kelly(prob / 100, credit, max_loss / 100),
    }


# ── Main entry point ──────────────────────────────────────────────────────────

def discover_setups(
    symbol: str,
    price: float,
    contracts: list[dict],
    regime: dict | None = None,
) -> list[dict]:
    """
    Construct and rank all viable setups from the raw contracts array.
    Returns top 10 by EV, filtered by regime if provided.
    """
    regime_key = ""
    if regime:
        regime_key = "|".join([
            str(regime.get("regime", "")),
            ",".join(sorted(regime.get("avoid_strategies", []))),
            ",".join(sorted(regime.get("optimal_strategies", []))),
        ])
    cache_key = f"discovery:{symbol}:{round(price, 0)}:{regime_key}"
    cached = get_cached(cache_key)
    if cached:
        return cached

    expiries = sorted(set(c["expiration_date"] for c in contracts))
    candidates: list[dict] = []

    for expiry in expiries:
        exp_contracts = [c for c in contracts if c["expiration_date"] == expiry]
        dte = _dte_for_expiry(exp_contracts, expiry)
        if not (20 <= dte <= 52):
            continue

        for dt in DELTA_TARGETS:
            for builder in (_short_put, _put_credit_spread):
                s = builder(exp_contracts, expiry, dt, symbol, price)
                if s:
                    candidates.append(s)

            s = _call_credit_spread(exp_contracts, expiry, dt, symbol, price)
            if s:
                candidates.append(s)

            # Iron Condor: symmetric deltas
            ic = _iron_condor(exp_contracts, expiry, dt, dt * 0.9, symbol, price)
            if ic:
                candidates.append(ic)

    # Regime filter and boost
    avoid    = set(regime.get("avoid_strategies", []))    if regime else set()
    optimal  = set(regime.get("optimal_strategies", []))  if regime else set()

    def _score(c: dict) -> float:
        if c["strategy"] in avoid:
            return -9999.0
        boost = 1.5 if c["strategy"] in optimal else 1.0
        return c["ev"] * boost

    candidates = [c for c in candidates if c["strategy"] not in avoid]
    candidates.sort(key=_score, reverse=True)

    # Deduplicate by strategy + strikes + expiry
    seen: set[str] = set()
    unique: list[dict] = []
    for c in candidates:
        key = f"{c['strategy']}:{c['strikes']}:{c['expiry']}"
        if key not in seen:
            seen.add(key)
            unique.append(c)

    result = unique[:10]
    set_cached(cache_key, result)
    return result
