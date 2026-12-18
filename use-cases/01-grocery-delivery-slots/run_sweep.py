"""Solve every plan: share of customers with a window x window width, for each day of orders.

Usage: python run_sweep.py [--days 1 2 3] [--shares 0 0.1 ... 1] [--widths 1 2 4] [--time-limit 600]
Needs data/<city>_n2000_d<day>.csv and .npz (orders.py) and TQROUTING_LICENSE_KEY. Plans already in
results/plans.csv are skipped, so a stopped sweep resumes; every solution goes to results/solutions/.
Time-limit check: python run_sweep.py --days 1 --shares 0 1 --widths 1 --time-limit 1800
"""
import argparse
import time
from importlib.metadata import version
from pathlib import Path

import pandas as pd

from orders import load_day
from plan import THREADS, build_instance, route_rows, solve

N_ORDERS = 2000
SHARES = [round(0.1 * i, 1) for i in range(11)]
WIDTHS = (1, 2, 4)
RESULTS = Path(__file__).parent / "results"


def plan_key(day: int, share: float, width_h: int, time_limit: float) -> str:
    return f"d{day}_s{share:.1f}_w{width_h}_t{time_limit:g}"


def todo(day: int, shares, widths, time_limit: float, done: set[str]) -> list[tuple[float, int, str]]:
    """(share, width, key) of the day's plans not yet done; with no windows the width is 0."""
    plans = [(s, w, plan_key(day, s, w, time_limit)) for s in shares for w in ([0] if s == 0 else widths)]
    return [p for p in plans if p[2] not in done]


def append(rows: list[dict], path: Path) -> None:
    pd.DataFrame(rows).to_csv(path, mode="a", header=not path.exists(), index=False)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--days", type=int, nargs="+", default=[1, 2, 3])
    p.add_argument("--shares", type=float, nargs="+", default=SHARES, choices=SHARES)
    p.add_argument("--widths", type=int, nargs="+", default=WIDTHS)
    p.add_argument("--time-limit", type=float, default=600)
    a = p.parse_args()
    (RESULTS / "solutions").mkdir(parents=True, exist_ok=True)
    plans_csv = RESULTS / "plans.csv"
    done = set(pd.read_csv(plans_csv)["plan"]) if plans_csv.exists() else set()
    for day in a.days:
        orders, duration, distance = load_day(N_ORDERS, day)
        for share, width, key in todo(day, a.shares, a.widths, a.time_limit, done):
            started = time.monotonic()
            solution = solve(build_instance(orders, share, width, duration, distance), a.time_limit)
            solution.to_json(RESULTS / "solutions" / f"{key}.json")
            d = solution.to_dict()
            # routes first: a plan row only exists once its routes are written
            append([{"plan": key, **row} for row in route_rows(d)], RESULTS / "routes.csv")
            append([{"plan": key, "day": day, "share": share, "width_h": width, "time_limit_s": a.time_limit,
                     "threads": THREADS, "tqrouting": version("tqrouting"), "status": d["solution_status"],
                     "violations": len(solution.constraint_violations), "drivers": len(d["routes"])}], plans_csv)
            print(f"{key}: {d['solution_status']}, {len(d['routes'])} drivers, {time.monotonic() - started:.0f} s",
                  flush=True)


if __name__ == "__main__":
    main()
