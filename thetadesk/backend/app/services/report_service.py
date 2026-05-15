"""
Plain-English trade brief generator.

Produces a structured, jargon-free one-pager explaining a setup to a non-trader.
System prompt is prompt-cached — only the trade data varies per call.
"""

from __future__ import annotations

import asyncio
import math
from typing import Any

import anthropic

from app.config import ANTHROPIC_API_KEY

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

_SYSTEM = """\
You are a financial analyst writing plain-English trade briefs for retail options traders.
Your writing is direct and uses concrete dollar figures. Use analogies to make concepts real
(e.g. "selling insurance", "paying rent to the market", "renting time").
Every number in the brief must come from the data provided — never invent figures.
Write as if explaining to a smart friend who doesn't trade options.
"""

_TOOL: dict[str, Any] = {
    "name": "submit_report",
    "description": "Submit a structured plain-English trade brief.",
    "input_schema": {
        "type": "object",
        "properties": {
            "headline": {
                "type": "string",
                "description": "One-line trade summary under 80 characters. Include verdict.",
            },
            "verdict": {
                "type": "string",
                "enum": ["ENTER", "PASS", "WATCH"],
                "description": "ENTER = clear edge. PASS = skip. WATCH = wait for better entry.",
            },
            "plain_english": {
                "type": "string",
                "description": "2-3 sentences explaining what the trade IS using a plain analogy. No jargon.",
            },
            "why_now": {
                "type": "string",
                "description": "Why current market conditions favor this trade (2-3 sentences, cite the data).",
            },
            "the_math": {
                "type": "string",
                "description": "Plain-English walkthrough of the key numbers: credit received, max loss, breakeven, daily theta.",
            },
            "regime_context": {
                "type": "string",
                "description": "How the current market regime supports or undermines this trade specifically.",
            },
            "what_kills_it": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Exactly 3 specific scenarios that would make you exit immediately.",
                "minItems": 3,
                "maxItems": 3,
            },
            "management_rules": {
                "type": "array",
                "items": {"type": "string"},
                "description": "2-3 concrete management rules specific to this trade (e.g. close at 50% profit, exit if delta exceeds X).",
                "minItems": 2,
                "maxItems": 3,
            },
        },
        "required": [
            "headline", "verdict", "plain_english", "why_now",
            "the_math", "regime_context", "what_kills_it", "management_rules",
        ],
    },
}


def _build_prompt(trade: dict, regime: dict | None, rv_iv: dict | None) -> str:
    iv       = trade.get("iv") or 0.0
    dte      = trade.get("dte") or 30
    price    = trade.get("price") or 0.0
    exp_move = round(price * iv * math.sqrt(dte / 365.0), 2)
    credit   = trade.get("credit") or trade.get("credit", 0)

    regime_block = ""
    if regime:
        inputs = regime.get("inputs", {})
        regime_block = (
            f"\nMarket Regime: {regime.get('label', 'Unknown')} — {regime.get('description', '')}"
            f"\n  VIX: {inputs.get('vix', 'n/a')}  "
            f"VIX3M: {inputs.get('vix3m', 'n/a')}  "
            f"Term Structure: {inputs.get('term_structure', 'n/a')} "
            f"({'contango' if inputs.get('contango') else 'backwardation'})"
            f"\n  Price vs 50d MA: {inputs.get('price_vs_ma50', 0):+.1f}%"
            f"\n  Optimal for this regime: {', '.join(regime.get('optimal_strategies', []))}"
        )

    rv_iv_block = ""
    if rv_iv:
        rv_iv_block = (
            f"\nVolatility Edge: {rv_iv.get('signal', 'n/a')}"
            f"\n  RV (30d realized): {rv_iv.get('rv', 0):.1%}"
            f"\n  IV (implied):      {rv_iv.get('iv', 0):.1%}"
            f"\n  Spread (IV-RV):    {rv_iv.get('spread', 0):+.1%}"
            f"\n  Edge present: {'Yes' if rv_iv.get('edge') else 'No'}"
        )

    sym      = trade.get("sym") or trade.get("symbol", "")
    maxGain  = trade.get("maxGain") or trade.get("max_gain", 0)
    maxLoss  = trade.get("maxLoss") or trade.get("max_loss", 0)

    return (
        f"Generate a plain-English trade brief for this setup:\n\n"
        f"Ticker:    {sym}\n"
        f"Strategy:  {trade.get('strategy', '')} ({trade.get('bias', '')} bias)\n"
        f"Underlying:${price}\n"
        f"Strikes:   {trade.get('strikes', '')}\n"
        f"Expiry:    {trade.get('expiry', '')} ({dte} DTE)\n"
        f"Credit:    ${round(credit * 100):.0f} per contract\n"
        f"Breakeven: {trade.get('be', 'n/a')}\n"
        f"Max Gain:  ${maxGain}\n"
        f"Max Loss:  ${maxLoss}\n"
        f"Win Prob:  {trade.get('prob', 0)}%\n"
        f"Score:     {trade.get('score', 0)}/100\n"
        f"1σ Move:   ±${exp_move}\n\n"
        f"Greeks:\n"
        f"  Delta  {trade.get('delta', 0):.4f}\n"
        f"  Theta  ${round((trade.get('theta', 0) or 0) * 100, 2):.2f}/day\n"
        f"  Vega   {trade.get('vega', 0):.4f}\n"
        f"  Gamma  {trade.get('gamma', 0):.6f}\n"
        f"{regime_block}\n"
        f"{rv_iv_block}\n"
    )


def _sync_generate(trade: dict, regime: dict | None, rv_iv: dict | None) -> dict:
    response = _client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1500,
        system=[{"type": "text", "text": _SYSTEM, "cache_control": {"type": "ephemeral"}}],
        tools=[_TOOL],
        tool_choice={"type": "any"},
        messages=[{"role": "user", "content": _build_prompt(trade, regime, rv_iv)}],
    )
    for block in response.content:
        if block.type == "tool_use" and block.name == "submit_report":
            return dict(block.input)  # type: ignore[union-attr]
    raise ValueError("Report generation failed — Claude did not invoke submit_report")


async def generate_report(
    trade: dict,
    regime: dict | None = None,
    rv_iv: dict | None = None,
) -> dict:
    return await asyncio.to_thread(_sync_generate, trade, regime, rv_iv)
