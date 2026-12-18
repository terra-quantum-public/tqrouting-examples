import numpy as np
import pandas as pd
from tqrouting import validate_input

from plan import FIXED_COST_S, FUEL_PER_KM, VAN_PER_DAY, build_instance, driver_cost_per_hour, route_rows


def test_driver_day_costs_33601_driver_seconds():
    assert FIXED_COST_S == 33601
    assert round(driver_cost_per_hour(), 2) == 18.75 and round(VAN_PER_DAY, 2) == 21.56
    assert round(FUEL_PER_KM, 4) == 0.2563


def test_instance_matches_orders_and_matrices():
    o = pd.DataFrame({"order_id": [1, 2, 3], "lat": [51.51, 51.52, 51.53], "lon": [-0.25, -0.24, -0.23],
                      "service_time_s": [300, 420, 360], "u_hour": [0.01, 0.5, 0.99], "u_class": [0.2, 0.5, 0.8]})
    dur = np.full((4, 4), 60.0)
    dur[0, 1], dur[0, 2] = 10.5, 11.5
    np.fill_diagonal(dur, 0)
    inst = build_instance(o, 1.0, 1, dur, dur * 10)
    validate_input(inst.to_dict())
    assert [c.id for c in inst.customers] == [1, 2, 3] == [c.location.matrix_id for c in inst.customers]
    v = inst.fleet[0]
    assert (v.id, v.shift_start, v.shift_end, v.max_duration, v.n_vehicles, v.fixed_vehicle_cost) == \
           ("driver", 23400, 81000, 28800, 1, 33601)
    assert v.start_location.matrix_id == 0
    assert inst.duration_matrix[0][1] == 10 and inst.duration_matrix[0][2] == 12


def test_route_rows_reads_a_saved_solution():
    sol = {"routes": [{"id": 0, "route_start_time": 23400, "route_end_time": 50000, "route_driving_time": 9000,
                       "route_service_time": 15000, "route_waiting_time": None, "route_distance": 41000,
                       "customer_sequence": [{}, {}, {}]}]}
    assert route_rows(sol) == [{"route": 0, "start_s": 23400, "end_s": 50000, "driving_s": 9000, "service_s": 15000,
                                "waiting_s": 0, "distance_m": 41000, "stops": 3}]
