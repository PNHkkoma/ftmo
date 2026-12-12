import json
from datetime import datetime, timedelta, timezone

import pytest

from app.services import experiments, market_data


def _drow(day_iso, o, h, low, c):
    t = int(datetime.fromisoformat(day_iso).replace(tzinfo=timezone.utc).timestamp())
    return (t, float(o), float(h), float(low), float(c), 100.0, 0.2)


def _days(start_iso, count):
    start = datetime.fromisoformat(start_iso).replace(tzinfo=timezone.utc)
    return [(start + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(count)]


# ---------------------------------------------------------------------------
# Phép thử thuần trên dữ liệu tổng hợp nhỏ
# ---------------------------------------------------------------------------


def test_sma200_keeps_continuous_when_trending():
    rows = [
        _drow(day, 100, 101, 99, 100 if i < 205 else 100 + (i - 204))
        for i, day in enumerate(_days("2010-01-01", 260))
    ]
    result = experiments.compute_sma200(rows)
    labels = {row["label"]: row["value"] for row in result["rows"]}
    assert labels["Giữ liên tục: tổng lời"] == "55,0%"
    assert labels["Chỉ giữ khi trên SMA200: số lần ra vào"] == "1"
    # Giữ liên tục tốt hơn trên đoạn tăng đều -> conclusion phải nói KHÔNG ủng hộ.
    assert "KHÔNG ủng hộ" in result["conclusion"]


def test_sma200_conclusion_tells_both_sides():
    """Lời ít hơn NHƯNG sụt giảm tối đa nhỏ hơn: kết luận phải nói cả hai mặt."""
    closes = [100.0] * 205
    closes += [100 + 50 * i / 99 for i in range(100)]  # tăng lên 150
    closes += [150 - 60 * i / 59 for i in range(60)]  # rơi xuống 90
    closes += [90 + 70 * i / 199 for i in range(200)]  # hồi lên 160
    rows = [
        _drow(day, c, c + 1, c - 1, c) for day, c in zip(_days("2014-01-01", len(closes)), closes)
    ]
    result = experiments.compute_sma200(rows)
    labels = {row["label"]: row["value"] for row in result["rows"]}
    assert labels["Giữ liên tục: tổng lời"] == "60,0%"
    assert "NHƯNG" in result["conclusion"]
    assert "giảm đau" in result["conclusion"]
    assert "Paul Tudor Jones" in result["conclusion"]


def test_dot_pha_20_hand_computed_single_loss():
    rows = [_drow(day, 100, 101, 99, 100) for day in _days("2010-01-01", 40)]
    rows.append(_drow("2010-02-10", 100, 107, 99, 106))  # phá đỉnh 20 ngày
    rows.append(_drow("2010-02-11", 103, 104, 102, 103))
    rows.append(_drow("2010-02-12", 102, 103, 101, 102))  # rơi vào SL 2N
    rows += [_drow(day, 100, 101, 99, 100) for day in _days("2010-02-13", 10)]
    result = experiments.compute_dot_pha_20(rows)
    labels = {row["label"]: row["value"] for row in result["rows"]}
    assert labels["Số lệnh"] == "1"
    assert labels["Tỷ lệ thắng"] == "0,0%"
    assert labels["R trung bình lệnh thua"] == "-1,00 R"
    assert labels["Tổng R"] == "-1,00 R"


def test_chuoi_thua_remaining_capital():
    rows = [_drow(day, 100, 101, 99, 100) for day in _days("2010-01-01", 40)]
    rows.append(_drow("2010-02-10", 100, 107, 99, 106))
    rows.append(_drow("2010-02-11", 103, 104, 102, 103))
    rows.append(_drow("2010-02-12", 102, 103, 101, 102))
    rows += [_drow(day, 100, 101, 99, 100) for day in _days("2010-02-13", 10)]
    result = experiments.compute_chuoi_thua(rows)
    labels = {row["label"]: row["value"] for row in result["rows"]}
    assert labels["Chuỗi thua dài nhất"] == "1 lệnh, tổng -1,00 R"
    assert labels["Rủi ro 1%/lệnh: còn lại"] == "99,0%"
    assert labels["Rủi ro 5%/lệnh: còn lại"] == "95,0%"
    assert labels["Rủi ro 10%/lệnh: còn lại"] == "90,0%"


def test_after_15a_both_branches():
    lows = [98.4, 96.9]
    highs = [99.0, 99.0]
    assert experiments._after_15a(lows, highs, 0, 100.0, 1.0, 1, 10) is True
    assert experiments._after_15a([98.4], [100.5], 0, 100.0, 1.0, 1, 10) is False


def test_touch_at_prefers_deeper_level_in_same_bar():
    # Cùng nến chạm -3A: tính sâu trước; -6A không chạm thì trả None.
    assert experiments._touch_at([96.9], [99.0], 0, 100.0, 1.0, 1, 3.0, 10) == 0
    assert experiments._touch_at([96.9], [99.0], 0, 100.0, 1.0, 1, 6.0, 10) is None
    # Về hòa vốn trước khi chạm mức: None.
    assert experiments._touch_at([99.4], [100.5], 0, 100.0, 1.0, 1, 1.5, 10) is None


def test_doi_y_2016_uses_session_day_not_bar_open_day():
    """Nến D1 mở 22:00 UTC hôm trước: phiên phải là 08/11/2016, không phải 07/11."""
    rows = [
        _drow("2016-11-07T22:00", 1300, 1301, 1299, 1300),  # mở 07/11, phiên 08/11/2016
        _drow("2016-11-08T22:00", 1299, 1300, 1298, 1299),  # phiên 09/11/2016
        _drow("2016-12-15", 1250, 1251, 1124, 1250),
        _drow("2016-12-30", 1200, 1201, 1180, 1200),
    ]
    result = experiments.compute_doi_y_2016(rows)
    labels = {row["label"]: row["value"] for row in result["rows"]}
    assert labels["Giá đóng 08/11/2016"] == "1.300,00 USD"
    assert labels["Đáy trong 60 ngày sau"].endswith("ngày 15/12/2016")


def test_cat_lo_reports_deep_loss_layers(monkeypatch):
    monkeypatch.setattr(experiments, "CAT_LO_CAP", 10)
    rows = [_drow(day, 100, 101, 99, 100) for day in _days("2013-01-02", 55)]
    rows += [
        _drow("2013-03-04", 100, 96, 92, 93),  # chạm -1,5A và -3A trong một nến
        _drow("2013-03-05", 93, 94, 88, 89),  # chạm -6A trước khi về hòa vốn
    ]
    rows += [_drow(day, 95, 96, 94, 95) for day in _days("2013-03-06", 3)]
    result = experiments.compute_cat_lo(rows)
    labels = {row["label"]: row["value"] for row in result["rows"]}
    assert labels["Đi tiếp tới lỗ 3A trước khi về hòa vốn"] == "100,0%"
    assert labels["Trong số đã lỗ 3A: đi tiếp tới lỗ 6A trước khi về hòa vốn"] == "100,0%"
    assert labels["Lỗ 6A tương đương bao nhiêu tài khoản"] == "4% khi rủi ro 1% ở mức 1,5A"
    assert (
        "Không cắt lỗ nghĩa là đổi nhiều lần thoát nhẹ lấy một lần mất lớn."
        in (result["conclusion"])
    )


def test_don_bay_percentages_hand_computed():
    ranges = [6.0, 2.5, 0.5] + [0.5] * 27  # 3 ngày tính tay + 27 ngày biên 0,5%
    rows = []
    for i, day in enumerate(_days("2013-01-02", len(ranges))):
        half = ranges[i] / 2
        rows.append(_drow(day, 100, 100 + half, 100 - half, 100))
    result = experiments.compute_don_bay(rows)
    labels = {row["label"]: row["value"] for row in result["rows"]}
    assert labels["Số ngày tính từ 2013"] == "30"
    assert labels["Đủ xóa tài khoản full ký quỹ ở 1:20 (giá đi 5,0%)"] == "3,3%"
    assert labels["Đủ xóa tài khoản full ký quỹ ở 1:50 (giá đi 2,0%)"] == "6,7%"
    assert labels["Đủ xóa tài khoản full ký quỹ ở 1:100 (giá đi 1,0%)"] == "6,7%"


def test_sut_giam_hand_computed():
    closes = [100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 105, 95, 88, 90, 100, 110, 111]
    rows = [
        _drow(day, c, c + 1, c - 1, c) for day, c in zip(_days("2010-01-01", len(closes)), closes)
    ]
    result = experiments.compute_sut_giam(rows)
    labels = {row["label"]: row["value"] for row in result["rows"]}
    assert labels["Độ sâu"] == "-20,0%"
    assert labels["Cần hồi để về đỉnh cũ"] == "25,0%"
    assert labels["Số ngày lấy lại đỉnh cũ"] == "3"


def test_mua_dinh_2011_deepest_loss_and_years():
    rows = [
        _drow("2011-01-10", 1500, 1501, 1499, 1500),
        _drow("2011-05-05", 1600, 1601, 1599, 1600),
        _drow("2011-09-05", 1900, 1901, 1899, 1900),
        _drow("2012-05-02", 1550, 1551, 1549, 1550),
        _drow("2014-03-14", 1900, 1901, 1899, 1900),
        _drow("2017-07-01", 1300, 1301, 1299, 1300),
    ]
    result = experiments.compute_mua_dinh_2011(rows)
    labels = {row["label"]: row["value"] for row in result["rows"]}
    # Lỗ sâu nhất = 1300 (2017) so với giá mua 1900.
    assert labels["Lỗ sâu nhất"].startswith("-31,6%")
    assert "2,5" in labels["Số năm chờ hòa vốn"]
    assert labels["Giá đóng mới nhất"].startswith("1.300,00")


def test_mua_dinh_2011_without_breakeven():
    rows = [
        _drow("2011-09-05", 1900, 1901, 1899, 1900),
        _drow("2012-05-02", 1550, 1551, 1549, 1550),
        _drow("2015-07-01", 1300, 1301, 1299, 1300),
    ]
    result = experiments.compute_mua_dinh_2011(rows)
    labels = {row["label"]: row["value"] for row in result["rows"]}
    assert labels["Số năm chờ hòa vốn"].startswith("chưa")


def test_bong_bong_2011_numbers():
    rows = [
        _drow("2010-04-29", 1150, 1151, 1149, 1150),
        _drow("2011-09-05", 1900, 1901, 1899, 1900),
        _drow("2013-09-06", 1350, 1351, 1349, 1350),
    ]
    result = experiments.compute_bong_bong_2011(rows)
    labels = {row["label"]: row["value"] for row in result["rows"]}
    assert labels["Tăng từ 4/2010 tới đỉnh"] == "65,2%"
    assert labels["Hai năm sau đỉnh"].startswith("1.350,00")
    assert "-28,9%" in labels["Hai năm sau đỉnh"]


def test_doi_y_2016_low_after_election():
    rows = [
        _drow("2016-11-08", 1300, 1301, 1299, 1300),
        _drow("2016-12-15", 1250, 1251, 1124, 1250),
        _drow("2016-12-30", 1200, 1201, 1180, 1200),
        _drow("2017-01-05", 1180, 1181, 1179, 1180),
    ]
    result = experiments.compute_doi_y_2016(rows)
    labels = {row["label"]: row["value"] for row in result["rows"]}
    assert labels["Giá đóng 08/11/2016"] == "1.300,00 USD"
    assert labels["Mức giảm"] == "-13,5%"


def test_missing_2011_data_raises():
    rows = [_drow(day, 100, 101, 99, 100) for day in _days("2013-01-01", 40)]
    with pytest.raises(ValueError):
        experiments.compute_mua_dinh_2011(rows)


def test_pearson_perfect_linear():
    assert experiments._pearson([1, 2, 3], [2, 4, 6]) == 1.0
    assert experiments._pearson([1, 2, 3], [6, 4, 2]) == -1.0


# ---------------------------------------------------------------------------
# Chạy tất cả phép thử trên dữ liệu thật tổng hợp trong tmp_path
# ---------------------------------------------------------------------------


MILESTONES = [
    ("2010-01-01", 1100.0),
    ("2011-09-01", 1900.0),
    ("2012-06-01", 1550.0),
    ("2012-06-20", 1480.0),  # rơi nhanh: sinh lệnh thua SL cho phép thử chuỗi thua
    ("2012-08-10", 1600.0),  # bật lại nhanh: sinh lệnh bán thua
    ("2013-08-01", 1400.0),
    ("2015-12-01", 1050.0),
    ("2016-11-08", 1300.0),
    ("2017-01-01", 1180.0),
    ("2017-07-01", 1250.0),
]


def _d1_fixture_rows():
    points = [
        (datetime.fromisoformat(day).replace(tzinfo=timezone.utc), price)
        for day, price in MILESTONES
    ]
    rows = []
    for (d0, p0), (d1, p1) in zip(points, points[1:]):
        n = (d1 - d0).days
        for k in range(n):
            t = int(d0.timestamp()) + k * 86400
            price = p0 + (p1 - p0) * k / max(n - 1, 1)
            rows.append((t, price, price + 1.0, price - 1.0, price, 100.0, 0.2))
    d_last, p_last = points[-1]
    rows.append((int(d_last.timestamp()), p_last, p_last + 1, p_last - 1, p_last, 100.0, 0.2))
    return rows


def _h1_fixture_rows():
    rows = []
    t0 = int(datetime(2013, 1, 1, tzinfo=timezone.utc).timestamp())
    for i in range(800):
        t = t0 + i * 900
        if 100 <= i < 200:
            rows.append((t, 2000.0, 2010.0, 1990.0, 2000.0, 100.0, 0.2))
        else:
            rows.append((t, 2000.0, 2001.0, 1999.0, 2000.0, 100.0, 0.2))
    return rows


def _macro_fixture():
    months = [
        (datetime(2010, 1, 1, tzinfo=timezone.utc) + timedelta(days=30 * i)).strftime("%Y-%m-%d")
        for i in range(91)
    ]
    return {
        "DFII10": [[day, 2.0] for day in months],
        "DGS10": [[day, 4.0] for day in months],
        "DTWEXBGS": [[day, 105.0] for day in months],
        "DFEDTARU": [["2015-12-17", 0.5], ["2016-12-15", 0.75]],
        "SP500": [[day, 1300.0 + 5 * i] for i, day in enumerate(months)],
    }


def _write_csv(path, rows):
    lines = ["time,open,high,low,close,volume,spread"]
    lines += [f"{t},{o},{h},{low},{c},{v},{s}" for t, o, h, low, c, v, s in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture()
def market(tmp_path, monkeypatch):
    _write_csv(tmp_path / "XAUUSD_D1.csv", _d1_fixture_rows())
    _write_csv(tmp_path / "XAUUSD_H1.csv", _h1_fixture_rows())
    (tmp_path / "macro.json").write_text(json.dumps(_macro_fixture()), encoding="utf-8")
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    yield tmp_path
    market_data.clear_cache()


def test_all_eleven_experiments_run(market):
    ids = experiments.experiment_ids()
    assert len(ids) == 11
    for key in ids:
        result = experiments.run(key)
        assert set(result) == {"title", "rows", "conclusion"}, key
        assert result["title"] and result["conclusion"]
        for row in result["rows"]:
            assert set(row) == {"label", "value"}
            assert row["label"] and row["value"] is not None


def test_run_results_are_cached(market):
    first = experiments.run("don_bay")
    assert experiments.run("don_bay") is first


def test_spot_check_values_on_fixture(market):
    don_bay = experiments.run("don_bay")
    labels = {row["label"]: row["value"] for row in don_bay["rows"]}
    # Biên độ ngày của dữ liệu tổng hợp chỉ 2/price -> không ngày nào đủ xóa tài khoản.
    assert labels["Đủ xóa tài khoản full ký quỹ ở 1:100 (giá đi 1,0%)"] == "0,0%"
    mua = experiments.run("mua_dinh_2011")
    labels = {row["label"]: row["value"] for row in mua["rows"]}
    assert labels["Lỗ sâu nhất"].startswith("-44,7%")
    cat_lo = experiments.run("cat_lo")
    labels = {row["label"]: row["value"] for row in cat_lo["rows"]}
    pct_text = labels["Đi tiếp tới lỗ 3A trước khi về hòa vốn"].replace("%", "").replace(",", ".")
    assert float(pct_text) >= 90


def test_unknown_key_raises(market):
    with pytest.raises(ValueError):
        experiments.run("khong-ton-tai")


def test_missing_d1_raises_data_unavailable(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    market_data.clear_cache()
    try:
        with pytest.raises(market_data.DataUnavailable):
            experiments.run("sma200")
    finally:
        market_data.clear_cache()
