"""One delivery plan: drivers as a TQrouting vehicle type, the solve, and the routes as table rows.

A driver may start any time from 06:30, works up to 8 hours without a break and is back by 22:30; vans have
no capacity limit. Each driver who goes out costs F = £175 a day: 8 paid hours (£150) plus a van day (£22),
rounded. The solver minimises drivers x F plus driving time plus waiting at doors, all in seconds of driver
time. Fuel is not in F; FUEL_PER_KM only reports its share of the cost.
"""
import math

import numpy as np
import pandas as pd
from tqrouting import Customer, Location, TimeWindow, TQRouter, VehicleType, VRPInstance, VRPSolution

from orders import HOUR, HUB, windows

# Driver: Tesco "Customer Delivery Driver" advert (Croydon, Nov 2025), £14.56 an hour inside the M25;
# Ocado contracts, 40 h a week; 5.6 weeks of statutory paid holiday. Employer costs at gov.uk rates for
# 2025/26: National Insurance 15 % above £5,000 a year, auto-enrolment pension 3 % of £6,240-£50,270.
WAGE_PER_HOUR, HOURS_PER_WEEK, HOLIDAY_WEEKS = 14.56, 40.0, 5.6
NI_RATE, NI_THRESHOLD = 0.15, 5_000.0
PENSION_RATE, PENSION_BAND = 0.03, (6_240.0, 50_270.0)
# Van: Vanarama, Mercedes-Benz Sprinter fridge van on contract hire from £354 a month; insurance £2,400
# and servicing £1,200 a year (assumptions); on the road 364 days a year.
VAN_PER_DAY = (354.0 * 12 + 2_400.0 + 1_200.0) / 364
# Fuel: diesel 199.7 p/l (Fuel Finder, week ending 4 Oct 2026) less 20 % VAT, 13 l/100 km, wear 4 p/km.
FUEL_PER_KM = 1.997 / 1.2 * 0.13 + 0.04
DRIVER_DAY_GBP = 175.0
THREADS = 8


def driver_cost_per_hour() -> float:
    """Employer cost of a worked hour: a year's pay with paid holiday, NI and pension, over the hours worked."""
    pay = WAGE_PER_HOUR * HOURS_PER_WEEK * 52
    ni = NI_RATE * max(0.0, pay - NI_THRESHOLD)
    pension = PENSION_RATE * max(0.0, min(pay, PENSION_BAND[1]) - PENSION_BAND[0])
    return (pay + ni + pension) / (HOURS_PER_WEEK * (52 - HOLIDAY_WEEKS))


FIXED_COST_S = round(DRIVER_DAY_GBP / driver_cost_per_hour() * HOUR)  # F in seconds of driver time


def build_instance(orders: pd.DataFrame, share: float, width_h: int, duration: np.ndarray,
                   distance: np.ndarray) -> VRPInstance:
    """The day's orders with their windows, and one driver type that may start any time and work up to 8 hours."""
    start, end = windows(orders, share, width_h)
    customers = [
        Customer(id=int(o.order_id), location=Location(matrix_id=int(o.order_id), lat=float(o.lat), lon=float(o.lon)),
                 service_time=int(o.service_time_s), time_window=TimeWindow(start=int(s), end=int(e)))
        for o, s, e in zip(orders.itertuples(index=False), start, end)
    ]
    hub = Location(matrix_id=0, lat=HUB[0], lon=HUB[1])
    driver = VehicleType(id="driver", start_location=hub, end_location=hub, shift_start=6 * HOUR + 1800,
                         shift_end=22 * HOUR + 1800, max_duration=8 * HOUR, n_vehicles=math.ceil(len(orders) / 8),
                         fixed_vehicle_cost=FIXED_COST_S)
    return VRPInstance(customers=customers, fleet=[driver],
                       duration_matrix=np.rint(duration).astype(np.int64).tolist(),
                       distance_matrix=np.rint(distance).astype(np.int64).tolist())


def solve(instance: VRPInstance, time_limit: float = 600) -> VRPSolution:
    """Fewest drivers first, then the least driver time; a second of waiting at a door costs a second of driving."""
    return TQRouter().solve(instance, time_limit=time_limit, nb_threads=THREADS, decimal=0,
                            duration_weight=1.0, distance_weight=0.0, penalty_waiting=1.0)


def route_rows(solution: dict) -> list[dict]:
    """One row per route, from solution.to_dict() or a saved solution JSON."""
    return [{"route": r["id"], "start_s": r["route_start_time"], "end_s": r["route_end_time"],
             "driving_s": r["route_driving_time"], "service_s": r["route_service_time"],
             "waiting_s": r.get("route_waiting_time") or 0, "distance_m": r.get("route_distance") or 0,
             "stops": len(r["customer_sequence"])} for r in solution["routes"]]
