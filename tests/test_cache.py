"""Tests for the in-memory TTL cache."""

import pytest

from app.cache import TTLCache


def test_ttl_cache_expires_with_injected_clock() -> None:
    """Expired values are removed and return None."""
    now = 100.0
    cache = TTLCache[str, str](ttl_seconds=10, clock=lambda: now)

    cache.set("city", "Delhi")
    now += 11

    assert cache.get("city") is None


def test_ttl_cache_evicts_oldest_entry_at_capacity() -> None:
    """The oldest retained entry is evicted when capacity is exceeded."""
    now = [0.0]
    cache = TTLCache[str, int](ttl_seconds=60, max_entries=2, clock=lambda: now[0])

    cache.set("first", 1)
    now[0] += 1
    cache.set("second", 2)
    now[0] += 1
    cache.set("third", 3)

    assert cache.get("first") is None
    assert cache.get("second") == 2
    assert cache.get("third") == 3


@pytest.mark.parametrize("ttl_seconds", [-1])
def test_ttl_cache_rejects_negative_ttl(ttl_seconds: float) -> None:
    """Negative TTL values are invalid."""
    with pytest.raises(ValueError, match="ttl_seconds"):
        TTLCache(ttl_seconds=ttl_seconds)
