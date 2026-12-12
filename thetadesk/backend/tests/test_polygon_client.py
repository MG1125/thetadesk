"""Shared Polygon client: one request per ticker, clear errors, key never in URL."""
import asyncio

import httpx
import pytest

from app.services import cache, polygon_client


def _bars(n=150):
    return [{"c": 100.0 + i * 0.5, "o": 100.0, "h": 101.0, "l": 99.0, "v": 1} for i in range(n)]


@pytest.fixture
def fake_polygon(monkeypatch):
    calls = []
    state = {"status": 200, "retry_after": "0"}

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if state["status"] != 200:
            return httpx.Response(state["status"], headers={"Retry-After": state["retry_after"]},
                                  json={"status": "ERROR", "error": "nope"})
        return httpx.Response(200, json={"results": _bars()})

    real = httpx.AsyncClient
    monkeypatch.setattr(polygon_client.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(polygon_client, "POLYGON_API_KEY", "test-key")
    cache.clear_cache()
    yield calls, state
    cache.clear_cache()


def test_scan_inputs_share_one_request(fake_polygon):
    from app.services.ivr import get_iv_rank
    from app.services.market_data import get_sparkline, get_stock_snapshot
    from app.services.regime import _get_price_vs_ma50
    from app.services.volatility import get_rv_spread_simple

    calls, _ = fake_polygon

    async def run():
        return await asyncio.gather(
            get_stock_snapshot("SPY"), get_sparkline("SPY"), get_iv_rank("SPY", 0.2),
            get_rv_spread_simple("SPY", 0.2), _get_price_vs_ma50("SPY"),
        )

    snap, spark, ivr, rv, ma = asyncio.run(run())
    assert len(calls) == 1
    assert snap["price"] == 174.5 and len(spark) == 10
    assert 0 <= ivr <= 100 and rv["rv"] >= 0 and ma > 0


def test_key_sent_in_header_not_url(fake_polygon):
    calls, _ = fake_polygon
    asyncio.run(polygon_client.get_daily_bars("QQQ"))
    assert "test-key" not in str(calls[0].url)
    assert calls[0].headers["Authorization"] == "Bearer test-key"


def test_rate_limit_retries_then_explains(fake_polygon):
    calls, state = fake_polygon
    state["status"] = 429
    with pytest.raises(polygon_client.PolygonError) as err:
        asyncio.run(polygon_client.get_daily_bars("IWM"))
    assert err.value.status == 429
    assert "rate limit" in err.value.message
    assert len(calls) == polygon_client.MAX_RETRIES + 1


def test_bad_key_message(fake_polygon):
    _, state = fake_polygon
    state["status"] = 401
    with pytest.raises(polygon_client.PolygonError) as err:
        asyncio.run(polygon_client.get_daily_bars("DIA"))
    assert err.value.status == 401 and "POLYGON_API_KEY" in err.value.message


def test_missing_key(monkeypatch):
    monkeypatch.setattr(polygon_client, "POLYGON_API_KEY", "")
    cache.clear_cache()
    with pytest.raises(polygon_client.PolygonError) as err:
        asyncio.run(polygon_client.get_daily_bars("XLF"))
    assert err.value.status == 503
