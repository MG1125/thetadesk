"""
Claude-powered trade thesis generation.

System prompt is cached with cache_control so repeated calls for different
contracts reuse the cached tokens — only the user message varies per request.
"""

from __future__ import annotations

import asyncio
import math
from typing import Any

import anthropic

from app.config import ANTHROPIC_API_KEY

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

_SYSTEM = """\
You are a professional options analyst specializing in premium-selling strategies \
(short puts, short calls, credit spreads, iron condors). You evaluate options setups \
using Black-Scholes Greeks, implied volatility, and probability mechanics.

When analyzing a trade you consider:
- Whether IV is elevated, making premium collection favorable
- The credit received vs the 1-sigma expected move (S × IV × √(DTE/365))
- Delta as directional exposure and the threshold at which the trade is threatened
- Theta as daily income — and how gamma risk grows as DTE shrinks toward expiry
- Vega exposure: premium-selling is short vega, so IV expansion is adverse
- Breakeven vs current price to gauge cushion against adverse moves

Your thesis must be specific and data-driven (2-3 sentences). \
Invalidation signals must reference exact price levels or measurable events. \
Cautions must be actionable risk warnings specific to this contract.\
"""

_TOOL: dict[str, Any] = {
    "name": "submit_thesis",
    "description": "Submit a structured trade thesis for a premium-selling options setup.",
    "input_schema": {
        "type": "object",
        "properties": {
            "thesis": {
                "type": "string",
                "description": (
                    "2-3 sentence trade thesis explaining why this setup makes sense "
                    "given the current IV, Greeks, credit, and expected move."
                ),
            },
            "invalidation": {
                "type": "array",
                "items": {"type": "string"},
                "description": (
                    "Exactly 3 specific exit/invalidation signals: "
                    "price levels breached, IV events, or time-based triggers."
                ),
                "minItems": 3,
                "maxItems": 3,
            },
            "cautions": {
                "type": "array",
                "items": {"type": "string"},
                "description": (
                    "2-3 risk warnings specific to this contract "
                    "(liquidity, earnings, gamma risk, etc.)."
                ),
                "minItems": 2,
                "maxItems": 3,
            },
        },
        "required": ["thesis", "invalidation", "cautions"],
    },
}


def _build_prompt(d: dict[str, Any]) -> str:
    iv = d.get("iv") or 0.0
    dte = d.get("dte") or 30
    price = d.get("price") or 0.0
    exp_move = round(price * iv * math.sqrt(dte / 365.0), 2)
    iv_pct = round(iv * 100, 1)
    credit_usd = round((d.get("credit") or 0) * 100, 0)
    theta_usd = round((d.get("theta") or 0) * 100, 2)

    return (
        f"Analyze this premium-selling setup:\n\n"
        f"Ticker:     {d['sym']}\n"
        f"Strategy:   {d['strategy']} ({d['bias']} bias)\n"
        f"Underlying: ${price}\n"
        f"Strike:     {d['strikes']}\n"
        f"Expiry:     {d['expiry']} ({dte} DTE)\n"
        f"Credit:     ${credit_usd:.0f} per contract\n"
        f"Breakeven:  {d.get('be', 'n/a')}\n"
        f"Max gain:   ${d.get('maxGain', 0)}\n"
        f"Max loss:   ${d.get('maxLoss', 0)}\n\n"
        f"Greeks:\n"
        f"  Delta  {d.get('delta', 0):.4f}\n"
        f"  Theta  ${theta_usd:.2f}/day\n"
        f"  Vega   {d.get('vega', 0):.4f}\n"
        f"  Gamma  {d.get('gamma', 0):.6f}\n\n"
        f"Volatility:\n"
        f"  IV:           {iv_pct}%\n"
        f"  IVR (proxy):  {d.get('ivr', 0)}\n"
        f"  1σ exp. move: ±${exp_move}\n\n"
        f"Liquidity:\n"
        f"  Open interest: {(d.get('open_interest') or 0):,}\n"
        f"  Volume:        {(d.get('volume') or 0):,}\n\n"
        f"Win probability (1 − |delta|): {d.get('prob', 0)}%\n"
    )


def _to_str_list(items: list[Any]) -> list[str]:
    """Coerce a list of strings or dicts to plain strings."""
    out = []
    for item in items:
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, dict):
            # Claude sometimes wraps in {"trigger": "..."} or {"text": "..."}
            out.append(next(iter(item.values()), ""))
    return out


def _sync_generate(d: dict[str, Any]) -> dict[str, Any]:
    response = _client.messages.create(
        model="claude-opus-4-7",
        max_tokens=1024,
        system=[
            {
                "type": "text",
                "text": _SYSTEM,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        tools=[_TOOL],
        tool_choice={"type": "any"},
        messages=[{"role": "user", "content": _build_prompt(d)}],
    )

    for block in response.content:
        if block.type == "tool_use" and block.name == "submit_thesis":
            raw = block.input  # type: ignore[union-attr]
            return {
                "thesis":        raw.get("thesis", ""),
                "invalidation":  _to_str_list(raw.get("invalidation", [])),
                "cautions":      _to_str_list(raw.get("cautions", [])),
            }

    raise ValueError("Claude did not invoke submit_thesis tool")


async def generate_thesis(trade: dict[str, Any]) -> dict[str, Any]:
    """Run the sync Anthropic SDK call in a thread pool."""
    return await asyncio.to_thread(_sync_generate, trade)
