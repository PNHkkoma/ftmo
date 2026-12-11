from app.services.rate_limit import SlidingWindowRateLimiter


def test_rate_limiter_rejects_events_over_limit():
    limiter = SlidingWindowRateLimiter()
    assert limiter.allow("ea", limit=2)
    assert limiter.allow("ea", limit=2)
    assert not limiter.allow("ea", limit=2)
    assert limiter.allow("different-ea", limit=2)
