import sys

import pytest

from run_sweep import SHARES, WIDTHS, main, plan_key, todo


def test_sweep_rejects_shares_off_the_grid(monkeypatch):
    # 0.25 would be saved under key s0.2 while 20 % of customers get a window
    monkeypatch.setattr(sys, "argv", ["run_sweep.py", "--days", "9", "--shares", "0.25"])
    with pytest.raises(SystemExit):
        main()


def test_plan_key_format():
    assert plan_key(2, 0.6, 1, 600) == "d2_s0.6_w1_t600"
    assert plan_key(1, 1.0, 4, 1800.0) == "d1_s1.0_w4_t1800"


def test_a_day_has_31_plans():
    plans = todo(1, SHARES, WIDTHS, 600, set())
    keys = [k for _, _, k in plans]
    assert len(plans) == 31 == len(set(keys)) and keys.count("d1_s0.0_w0_t600") == 1
    assert all(w == 0 for s, w, _ in plans if s == 0)


def test_todo_skips_done_plans():
    plans = todo(1, SHARES, WIDTHS, 600, {"d1_s0.5_w2_t600"})
    assert len(plans) == 30 and "d1_s0.5_w2_t600" not in [k for _, _, k in plans]
