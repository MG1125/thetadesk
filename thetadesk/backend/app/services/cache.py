import time

_cache: dict = {}
CACHE_TTL_SECONDS = 600  # 10 minutes


def get_cached(key: str):
    if key in _cache:
        val, ts = _cache[key]
        if time.time() - ts < CACHE_TTL_SECONDS:
            return val
        del _cache[key]
    return None


def set_cached(key: str, value):
    _cache[key] = (value, time.time())


def delete_cached(key: str):
    if key in _cache:
        del _cache[key]


def clear_cache():
    _cache.clear()
