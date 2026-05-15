import json
import anthropic
from app.services.cache import get_cached, set_cached
from app.config import ANTHROPIC_API_KEY

SYSTEM_PROMPT = """You are a trade scoring engine for an options copilot.

Given a list of defined-risk ETF options setups, return ONLY a JSON array.
Each object must have exactly four fields: symbol, strategy, score, bias.

Scoring criteria:
- IV Rank (ivr): Higher = better for credit strategies. 30+ acceptable, 50+ strong. (25%)
- Probability of profit (prob): 70%+ preferred. (25%)
- Theta efficiency: credit / maxLoss ratio. Higher = better. (20%)
- DTE positioning: 30-45 days optimal for theta capture. (15%)
- Delta distance: lower absolute delta = more cushion. (15%)

Bias rules:
- Put Credit Spread, Cash-Secured Put, Bull Debit Spread → "bull"
- Call Credit Spread, Bear Debit Spread → "bear"
- Iron Condor, Covered Call, Wheel → "neutral"

Return ONLY raw JSON. No markdown. No explanation. No preamble.
Example: [{"symbol":"SPY","strategy":"Put Credit Spread","score":82,"bias":"bull"}]"""


def _cache_key(setup: dict) -> str:
    return f"score:{setup['symbol']}:{setup['strategy']}:{setup.get('strikes', '')}:{setup.get('expiry', '')}"


def _combo_key(setup: dict) -> str:
    return f"{setup['symbol']}:{setup['strategy']}"


async def batch_score_setups(setups: list[dict]) -> list[dict]:
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    # Check per-setup cache first
    results: dict[str, dict] = {}
    uncached: list[dict] = []
    for setup in setups:
        key = _cache_key(setup)
        cached = get_cached(key)
        if cached:
            results[key] = cached
        else:
            uncached.append(setup)

    if uncached:
        # Deduplicate by symbol+strategy — send one representative per combo
        seen: dict[str, dict] = {}
        for setup in uncached:
            ck = _combo_key(setup)
            if ck not in seen:
                seen[ck] = setup

        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=1000,
            system=[{
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }],
            messages=[{
                "role": "user",
                "content": f"Score these setups:\n{json.dumps(list(seen.values()), indent=2)}",
            }],
        )

        raw = response.content[0].text.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        scored = json.loads(raw)

        # Build combo → scored item lookup
        combo_scores: dict[str, dict] = {}
        for item in scored:
            combo_scores[_combo_key(item)] = item

        # Fan scores out to every uncached setup with a matching combo
        for setup in uncached:
            ck = _combo_key(setup)
            item = combo_scores.get(ck, {
                "symbol": setup["symbol"],
                "strategy": setup["strategy"],
                "score": 50,
                "bias": "neutral",
            })
            # Each setup keeps its own cache key so individual entries are cached
            key = _cache_key(setup)
            scored_item = {**item, "symbol": setup["symbol"], "strategy": setup["strategy"]}
            set_cached(key, scored_item)
            results[key] = scored_item

    final = []
    for setup in setups:
        key = _cache_key(setup)
        result = results.get(key, {
            "symbol": setup["symbol"],
            "strategy": setup["strategy"],
            "score": 50,
            "bias": "neutral",
        })
        final.append(result)

    final.sort(key=lambda x: x["score"], reverse=True)
    return final
