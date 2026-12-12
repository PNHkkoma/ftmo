from datetime import timedelta

from app import ingest


def bar(text, o, h, low, c, v=100):
    wall = ingest.broker_wall(text)
    return {
        "wall": wall,
        "t": ingest.broker_to_utc(wall),
        "o": o,
        "h": h,
        "l": low,
        "c": c,
        "v": v,
        "s": 0.3,
    }


def test_broker_time_follows_new_york_dst():
    winter = ingest.broker_to_utc(ingest.broker_wall("2026.12.04 15:30"))
    summer = ingest.broker_to_utc(ingest.broker_wall("2026.07.02 15:30"))
    assert winter % 86400 == 13 * 3600 + 1800  # NFP mùa đông 13:30 UTC
    assert summer % 86400 == 12 * 3600 + 1800  # NFP mùa hè 12:30 UTC


def brexit_day(year):
    return [
        bar(f"{year}.06.24 00:00", 1251.45, 1358.14, 1250.22, 1315.39, 181387),
        bar(f"{year}.06.24 01:00", 1253.05, 1259.02, 1250.34, 1258.44, 4854),
        bar(f"{year}.06.24 07:00", 1320.0, 1358.10, 1319.0, 1340.0, 90000),
        bar(f"{year}.06.24 23:00", 1314.0, 1316.0, 1313.0, 1315.4, 9000),
    ]


def test_merged_daily_bar_is_removed_but_daily_candle_keeps_full_range():
    day = brexit_day(2016)
    clean, dropped = ingest.split_merged_bars(day)
    assert dropped == 1 and clean == day[1:]
    daily = ingest.daily_bars(day)[0]
    assert (daily["o"], daily["h"], daily["l"], daily["c"]) == (1251.45, 1358.14, 1250.22, 1315.4)


def test_rule_is_not_applied_after_the_broken_period():
    _, dropped = ingest.split_merged_bars(brexit_day(2025))
    assert dropped == 0


def test_calendar_offset_and_0830_correction(tmp_path):
    done = tmp_path / "ga_calendar.done"
    done.write_text("2 server=2026.12.12 13:25 gmt=2026.12.12 11:25")
    offset = ingest.calendar_offset(done)
    assert offset == timedelta(hours=2)
    header = (
        "server_time country event_id code name importance "
        "time_mode unit multiplier digits actual forecast previous revised period"
    )
    rows = [
        "2025.11.20 14:30|US|1|nonfarm-payrolls|Nonfarm Payrolls|3|0|0|1|0|119|50|-4||2025.09.01",
        "2026.12.04 15:30|US|1|nonfarm-payrolls|Nonfarm Payrolls|3|0|0|1|0||60|10||2026.11.01",
    ]
    table = tmp_path / "ga_calendar.tsv"
    table.write_text(
        "\n".join(["\t".join(header.split()), *(row.replace("|", "\t") for row in rows)])
    )
    events = ingest.read_calendar(table, offset)
    assert [event["t"] % 86400 for event in events] == [13 * 3600 + 1800] * 2
    assert events[0]["actual"] == 119 and events[1]["actual"] is None
