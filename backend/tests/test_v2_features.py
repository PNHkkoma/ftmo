from datetime import datetime, timedelta, timezone

import pytest

from app.domain.schemas import Bar
from app.ml import FEATURE_SCHEMA_VERSION
from app.ml.features import build_features


def bars(count, step, decision):
    start = decision - step * count
    return [
        Bar(
            time=start + step * i,
            open=1.08 + i * 0.00001,
            high=1.0805 + i * 0.00001,
            low=1.0795 + i * 0.00001,
            close=1.0801 + i * 0.00001,
            tick_volume=100 + i % 7,
        )
        for i in range(count)
    ]


def test_feature_schema_is_stable_and_finite():
    decision = datetime(2026, 8, 25, 12, tzinfo=timezone.utc)
    vector = build_features(
        bars(220, timedelta(minutes=15), decision),
        bars(220, timedelta(hours=1), decision),
        bars(220, timedelta(hours=4), decision),
        decision,
        0.8,
    )
    assert vector.schema_version == FEATURE_SCHEMA_VERSION
    assert "m15_return_16" in vector.values


def test_unclosed_bar_is_rejected():
    decision = datetime(2026, 8, 25, 12, tzinfo=timezone.utc)
    m15 = bars(220, timedelta(minutes=15), decision)
    m15[-1] = m15[-1].model_copy(update={"time": decision})
    with pytest.raises(ValueError, match="UNCLOSED_OR_FUTURE"):
        build_features(
            m15, bars(220, timedelta(hours=1), decision), bars(220, timedelta(hours=4), decision), decision, 0.8
        )
