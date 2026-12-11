from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class TimeSplit:
    train: pd.Index
    valid: pd.Index
    test: pd.Index


def purged_split(index: pd.DatetimeIndex, train_end, valid_end, embargo_bars=32) -> TimeSplit:
    if not index.is_monotonic_increasing or index.has_duplicates:
        raise ValueError("chronological unique index required")
    train_end, valid_end = pd.Timestamp(train_end), pd.Timestamp(valid_end)
    train = index[index < train_end][: -embargo_bars or None]
    valid_all = index[(index >= train_end) & (index < valid_end)]
    valid = valid_all[embargo_bars : -embargo_bars or None]
    test = index[index >= valid_end][embargo_bars:]
    if set(train) & set(test):
        raise ValueError("split overlap")
    return TimeSplit(train, valid, test)


def purged_event_split(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """60/20/20 chronological split purged by full future label end timestamps.

    Counting candidate rows is incorrect: signals are irregularly spaced. Boundary
    purging uses the actual M15 label horizon recorded by the dataset builder.
    """
    if len(data) < 5 or not {"timestamp", "label_end"} <= set(data):
        raise ValueError("event timestamps and label horizons required")
    times, ends = pd.DatetimeIndex(data.timestamp), pd.DatetimeIndex(data.label_end)
    if times.tz is None or ends.tz is None or not times.is_monotonic_increasing or times.has_duplicates:
        raise ValueError("chronological unique aware timestamps required")
    if ends.hasnans or (ends <= times).any():
        raise ValueError("future label horizon required")
    if "exit_time" in data:
        exits = pd.DatetimeIndex(data.exit_time)
        if exits.tz is None or exits.hasnans or (exits <= times).any() or (exits > ends).any():
            raise ValueError("exit time must be after decision and within the label horizon")
    calibration_start, test_start = times[int(len(data) * 0.6)], times[int(len(data) * 0.8)]
    train = data.loc[(times < calibration_start) & (ends < calibration_start)].copy()
    calibration = data.loc[(times >= calibration_start) & (times < test_start) & (ends < test_start)].copy()
    test = data.loc[times >= test_start].copy()
    if any(part.empty for part in (train, calibration, test)):
        raise ValueError("purging removed an entire partition")
    return train, calibration, test
