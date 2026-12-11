from collections.abc import Iterator

import pandas as pd


def windows(
    index: pd.DatetimeIndex,
    train_months: int = 12,
    valid_months: int = 3,
    test_months: int = 3,
) -> Iterator[dict]:
    start, end = index.min(), index.max()
    cursor = start
    while True:
        train_end = cursor + pd.DateOffset(months=train_months)
        valid_end = train_end + pd.DateOffset(months=valid_months)
        test_end = valid_end + pd.DateOffset(months=test_months)
        if test_end > end:
            break
        yield {
            "train": (cursor, train_end),
            "valid": (train_end, valid_end),
            "test": (valid_end, test_end),
        }
        cursor += pd.DateOffset(months=test_months)
