from datetime import datetime, timedelta, timezone

import pytest
from test_v2_features import bars

from app.ml.features import TIMEFRAME_DURATION, build_features


@pytest.mark.parametrize("missing", ["M15", "H1", "H4"])
def test_missing_newly_closed_candle_blocks_decision(missing):
    decision = datetime(2026, 11, 23, 12, tzinfo=timezone.utc)
    frames = [bars(220, duration, decision) for duration in TIMEFRAME_DURATION.values()]
    index = list(TIMEFRAME_DURATION).index(missing)
    frames[index].pop()
    with pytest.raises(ValueError, match=f"STALE_{missing}_BARS"):
        build_features(*frames, decision, 0.8)


def test_closed_market_gap_in_older_history_does_not_block_fresh_candles():
    decision = datetime(2026, 11, 23, 12, tzinfo=timezone.utc)
    frames = []
    for duration in TIMEFRAME_DURATION.values():
        series = bars(220, duration, decision)
        for bar in series[:-2]:
            bar.time -= timedelta(days=2)
        frames.append(series)
    assert build_features(*frames, decision + timedelta(minutes=14, seconds=59), 0.8).timestamp > decision
