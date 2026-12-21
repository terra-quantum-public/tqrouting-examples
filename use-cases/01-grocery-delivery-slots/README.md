# What does a delivery window cost?

How many drivers does an online grocer need as more customers pick a 1, 2 or 4 hour delivery window? This folder
answers it for a realistic day of 2,000 grocery orders in London, with every plan solved by TQrouting. The full
story, with charts, is in [delivery_slots.ipynb](delivery_slots.ipynb).

## Key numbers

2,000 orders a day, mean of 3 order days:

| Everyone gets | Drivers | £ per order | vs no windows |
|---|---|---|---|
| no window | 40.0 | 3.50 | — |
| a 4 h window | 51.3 | 4.49 | +28% |
| a 2 h window | 65.7 | 5.75 | +64% |
| a 1 h window | 74.3 | 6.50 | +86% |

- A 1 h window needs 1.45 times the drivers of a 4 h window: about £2 more per order.
- The cost is the evening peak. Customers who pick a time pick the evening, so the day needs a second wave of drivers:
  with 1 h windows the evening wave alone is 40 drivers, as many as the whole day needs without windows.
- Drivers are paid for 8 hours but often needed for the peak only: with 1 h windows, 30 of 74 are out less than 6 hours.
- Slots are capacity: with 50 drivers, a 4 h window can go to 93 % of customers, a 2 h window to half, a 1 h window
  to a third.

![Orders by preferred hour and drivers on the road through the day](images/waves.png)

Every driver of day 1: when they start, what they do, and what is left of 8 paid hours (grey):

![Every driver of day 1 with no windows, 4 h windows and 1 h windows](images/gantt_day1.png)

## What is in this folder

| File | What it does |
|---|---|
| [delivery_slots.ipynb](delivery_slots.ipynb) | The study: setup, a live solve of 400 orders, results and charts |
| [orders.py](orders.py) | A day of orders: OSM homes weighted by GHS-POP population, preferred hours, windows, road matrices |
| [plan.py](plan.py) | Driver cost, the TQrouting instance and the solve |
| [run_sweep.py](run_sweep.py) | Solves every plan (share of customers with a window x window width x day) into `results/` |
| [osrm/](osrm/) | Urban car profile and scripts that build and serve the road graphs in Docker |
| [data/](data/) | Orders of 3 days (2,000 each), and the demo day: the first 400 orders of day 1 with that block of its matrices |
| [results/](results/) | `plans.csv` (a row per plan), `routes.csv` (a row per route), three solutions for the day-1 chart |
| [tests/](tests/) | Unit tests, run with `pytest` |

## Run it

1. **Read** the notebook on GitHub: no install, no license key.
2. **Rerun the notebook**, live solve included:

   ```bash
   pip install -r use-cases/01-grocery-delivery-slots/requirements.txt
   export TQROUTING_LICENSE_KEY="..."
   jupyter lab use-cases/01-grocery-delivery-slots/delivery_slots.ipynb
   ```

3. **Recompute everything**: Docker and about 16 hours of solving. Two road graphs are built from the same map:
   free-flow speeds decide which homes are within 30 minutes of the hub, calibrated speeds (x 0.72) give the travel
   times. With the Geofabrik extract of 14 October 2026, used here, day 1 comes out identical to `data/`; a newer
   extract gives slightly different orders.

   ```bash
   cd use-cases/01-grocery-delivery-slots
   C=~/.cache/tqrouting-use-cases
   curl -L --create-dirs -o $C/osm/greater-london-latest.osm.pbf \
     https://download.geofabrik.de/europe/united-kingdom/england/greater-london-latest.osm.pbf
   osrm/build.sh $C/osm/greater-london-latest.osm.pbf $C/osrm/greater-london/f1.00 1.0
   osrm/build.sh $C/osm/greater-london-latest.osm.pbf $C/osrm/greater-london/f0.72 0.72
   osrm/serve.sh $C/osrm/greater-london/f0.72 5055
   osrm/serve.sh $C/osrm/greater-london/f1.00 5056
   until curl -sf localhost:5055/nearest/v1/driving/-0.26,51.53 && curl -sf localhost:5056/nearest/v1/driving/-0.26,51.53
   do sleep 2; done >/dev/null   # wait until both servers have loaded their graphs
   for day in 1 2 3; do python orders.py --orders 2000 --day $day; done
   rm results/plans.csv results/routes.csv   # the saved results: plans already there are skipped
   python run_sweep.py   # 93 plans x 600 s; stop it any time, a rerun resumes
   ```

## Your city

Edit the city lines at the top of `orders.py` (`CITY`, the Geofabrik `REGION`, `HUB`, `RADIUS_KM`, `CATCHMENT_MIN`)
and the costs at the top of `plan.py`, then follow step 3 with your region's map; the notebook's text still says London.
The speed factor 0.72 makes London vans average about 17 km/h on the road; check that it fits your city.

## Limitations

- Vans have no capacity limit: without windows a driver delivers 50 orders a day, more than a van holds in one trip,
  so the no-window plan is optimistic.
- Drivers take no breaks; travel times do not depend on the hour of the day; orders are synthetic; which customers
  pick a window, and which one, is set rather than modelled.
- Only transport is costed. Each driver costs £175 a day (8 paid hours and a van); fuel would add 6-8 %.

## Data and licenses

- Contains information from [OpenStreetMap](https://www.openstreetmap.org/copyright) (© OpenStreetMap contributors),
  made available under the [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/1-0/). The files in
  `data/` (orders and road matrices) are a derivative database under the ODbL, see [data/README.md](data/README.md);
  `results/`, the charts and the notebook outputs are produced from it.
- Population: Schiavina, Freire, Carioli, MacManus (2023), GHS-POP R2023A - GHS population grid multitemporal
  (1975-2030), European Commission, Joint Research Centre, doi:10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE,
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Used to weight where orders are drawn; not redistributed.
- `osrm/car_urban.lua` loads the stock OSRM car profile (BSD-2-Clause) and swaps in the urban speed table of
  [cartoway/osrm-profiles-car](https://github.com/cartoway/osrm-profiles-car) (MIT; notice in the file).
- Costs: Tesco driver advert, Ocado driver contracts, gov.uk employer rates, Vanarama van lease, Fuel Finder diesel
  prices; details and assumptions in `plan.py`. Contains public sector information licensed under the
  [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
- `results/` were computed with TQrouting 1.0.0, 600 s a plan on 8 threads. The solver is a time-limited heuristic,
  so a fresh run gives slightly different numbers.
