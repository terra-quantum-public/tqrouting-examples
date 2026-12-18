import warnings

import numpy as np
import pandas as pd
import pytest

from orders import DELIVERY_HOURS, HOUR, TWO_PEAKS, as_matrix, draw_orders, preferred_hour, tiles, windows

# Three populated cells in three different 3x3-cell blocks, two homes in each block.
CELLS = pd.DataFrame({"lat": [51.50, 51.52, 51.54], "lon": [-0.2, -0.2, -0.2], "pop": [100.0, 50.0, 25.0]})
HOMES = pd.DataFrame({
    "lat": [51.50, 51.50, 51.52, 51.52, 51.54, 51.54],
    "lon": [-0.2, -0.1999, -0.2, -0.1999, -0.2, -0.1999],
    "building": ["house", "apartments", "yes", "yes", "house", "yes"],
    "dwelling": ["house", "flat", "unknown", "unknown", "house", "unknown"],
    "footprint_m2": [100.0, 400.0, 100.0, 200.0, 120.0, 300.0],
})


def make_orders(u_hour, u_class):
    return pd.DataFrame({"u_hour": u_hour, "u_class": u_class})


def test_tiles_for_london():
    assert tiles() == [(4, 18)]


def test_draw_orders_is_deterministic():
    a, b = draw_orders(CELLS, HOMES, 50, seed=7), draw_orders(CELLS, HOMES, 50, seed=7)
    pd.testing.assert_frame_equal(a, b)
    assert list(a.columns) == ["order_id", "lat", "lon", "dwelling", "totes", "service_time_s", "u_hour", "u_class"]
    assert list(a.order_id) == list(range(1, 51)) and a.totes.between(2, 9).all()
    assert (a.service_time_s == 180 + 30 * a.totes + 120 * (a.dwelling == "flat")).all()
    assert set(a.dwelling) <= {"house", "flat"}  # 'unknown' resolved by the 150 m2 rule


def test_draw_orders_never_picks_unreachable_homes():
    bad = (HOMES.lat[0], HOMES.lon[0])
    a = draw_orders(CELLS, HOMES, 200, seed=1, unreachable=lambda lat, lon: (lat == bad[0]) & (lon == bad[1]))
    assert not ((a.lat == bad[0]) & (a.lon == bad[1])).any()
    assert ((a.lat == HOMES.lat[1]) & (a.lon == HOMES.lon[1])).any()  # the block itself is still drawn


def test_as_matrix_rejects_unroutable_and_negative():
    assert as_matrix([[0, -0.4], [1.5, 0]]).tolist() == [[0, 0], [1.5, 0]]
    with pytest.raises(ValueError):
        as_matrix([[0, None], [1, 0]])
    with pytest.raises(ValueError):
        as_matrix([[0, -2.0], [1, 0]])


def test_preferred_hours_follow_two_peaks():
    assert abs(sum(TWO_PEAKS.values()) - 1) < 1e-12
    u = (np.arange(100_000) + 0.5) / 100_000
    hours, counts = np.unique(preferred_hour(u), return_counts=True)
    assert list(hours) == list(DELIVERY_HOURS)
    assert np.allclose(counts / 100_000, [TWO_PEAKS[h] for h in hours], atol=1e-3)
    assert list(preferred_hour(np.array([0.01, 0.23, 0.99]))) == [7, 10, 21]


def test_windows_align_to_07_and_clip_at_22():
    o = make_orders([0.01, 0.23, 0.99], [0.5, 0.5, 0.5])  # preferred hours 7, 10, 21
    start, end = windows(o, 1.0, 4)
    assert list(start) == [7 * HOUR, 7 * HOUR, 19 * HOUR]
    assert list(end) == [11 * HOUR, 11 * HOUR, 22 * HOUR]
    assert windows(o, 1.0, 2)[0][1] == 9 * HOUR
    assert windows(o, 1.0, 1)[1][2] == 22 * HOUR


def test_windows_nest_as_share_grows():
    o = make_orders(np.full(1000, 0.5), np.linspace(0, 0.999, 1000))
    has_30 = np.diff(windows(o, 0.3, 1), axis=0)[0] < 15 * HOUR
    has_40 = np.diff(windows(o, 0.4, 1), axis=0)[0] < 15 * HOUR
    assert has_30.sum() == 300 and has_40.sum() == 400
    assert (has_40 | ~has_30).all()


def test_float_share_selects_same_customers():
    o = make_orders(np.full(1000, 0.5), np.linspace(0, 0.999, 1000))
    assert np.array_equal(windows(o, 1 - 0.7, 1), windows(o, 0.3, 1))  # 0.30000000000000004


def test_no_windows_without_warnings():
    o = make_orders([0.01, 0.23, 0.99], [0.1, 0.5, 0.9])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        start, end = windows(o, 0.0, 0)
    assert (start == 7 * HOUR).all() and (end == 22 * HOUR).all()
