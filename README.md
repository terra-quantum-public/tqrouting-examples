# TQrouting Examples

This repository contains runnable Jupyter notebook examples for **TQrouting**, Terra Quantum's Python SDK for vehicle routing optimization. Use it to explore modeled routing scenarios and run the examples locally.

Only the notebooks and their example data live here. The SDK itself is installed separately from Terra Quantum's package index and needs a license key (see [Getting started](#getting-started)). For complete modeling guidance, see the [TQrouting documentation](https://routing-docs.terraquantum.io/).

TQrouting computes optimized routes for a fleet of vehicles serving a set of customers: capacities (one- or two-dimensional), time windows, driver shifts, route duration and distance limits, mixed pickups and deliveries (to and from the depot), multi-trip reloads, heterogeneous fleets with vehicle types allowed per customer, multiple depots, prize-collecting with optional and required customers, and any combination of these. Distance matrices come from your own data, from OSRM, or from Google Maps.

## Tutorials

Short notebooks that walk through the SDK feature by feature, in this order:

| Notebook | What's inside |
|---|---|
| [quickstart.ipynb](tutorials/quickstart.ipynb) | **Start here.** Build a small capacitated VRP, solve it, plot the routes. |
| [constraints.ipynb](tutorials/constraints.ipynb) | Everything that decides which solutions are *allowed*: time windows, capacities (1-D and 2-D), route limits, shifts, pickup & delivery, multi-trip reloads, heterogeneous fleets and the vehicle types allowed per customer, multiple depots. |
| [objectives.ipynb](tutorials/objectives.ipynb) | What the solver *minimizes*: duration/distance trade-off, prize-collecting with optional and required customers, fixed vehicle costs, waiting-time pricing, soft constraints. |
| [workflow.ipynb](tutorials/workflow.ipynb) | The practical plumbing: JSON round-trips, time formats, schedules and departure times, infeasibility and warnings. |
| [real_world_osrm.ipynb](tutorials/real_world_osrm.ipynb) | GPS coordinates and road-network matrices via OSRM (public demo server, or a local Docker server for a 500-customer instance), map plots. |

Run the setup cell at the top of each notebook first. In `constraints.ipynb` and
`objectives.ipynb` every section then stands on its own; the other notebooks
build step by step, so run them in order.

**Browsing vs. running:** you can read the rendered notebooks and their outputs directly on GitHub, without installing TQrouting or obtaining a license key. Running notebooks locally requires the SDK, a valid license key, and internet connectivity for license verification (see [Getting started](#getting-started)).
Running the 500-customer section of `real_world_osrm.ipynb` yourself needs Docker; its first run downloads and preprocesses the Upper Bavaria map. The solver is a time-limited heuristic, so a fresh run can give slightly different numbers from the saved outputs.

## Use cases

Business questions answered with TQrouting on realistic data, one folder each:

| Use case | What's inside |
|---|---|
| [01-grocery-delivery-slots](use-cases/01-grocery-delivery-slots/) | What a delivery window costs: drivers needed for 2,000 grocery orders in London as more customers pick 1, 2 or 4 hour windows. |

## Getting started

You need Python 3.11–3.14 on Linux or Windows (x86-64 with AVX2, roughly 2013
or newer), or macOS 14 or newer (Apple Silicon), and a TQrouting license key.

```bash
git clone https://github.com/terra-quantum-public/tqrouting-examples.git
cd tqrouting-examples
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export TQROUTING_LICENSE_KEY="..."
# Windows: $env:TQROUTING_LICENSE_KEY = "..."
jupyter lab tutorials/quickstart.ipynb
```

TQrouting is published on Terra Quantum's package index, and `requirements.txt`
already points pip there. To install the SDK by hand:

```bash
pip install "tqrouting[osrm-local]==1.1.0" --extra-index-url https://europe-python.pkg.dev/bright-primacy-486519-b9/tq-public/simple
```

**Linux:** the bundled solver needs `libcurl4` and `libgomp1`. Desktop
distributions have them; minimal container images may need
`apt-get install -y libcurl4 libgomp1` (Debian/Ubuntu) or
`dnf install -y libcurl libgomp` (RHEL/Fedora).

**License key:** every solve verifies the key online, so the machine needs
internet access.

A valid license key is required to use the library. To request access, please
sign up on the [TQrouting page](https://terraquantum.swiss/vehicle-routing-optimization-engine/).

**Docker** is only needed for the local-OSRM section of `tutorials/real_world_osrm.ipynb`.

## Documentation

The full SDK documentation (installation, problem definition, matrices,
solver configuration, results, and one page per feature) is published at
[routing-docs.terraquantum.io](https://routing-docs.terraquantum.io/).

## Data

`tutorials/data/` holds synthetic instances: four plane-coordinate instances
generated by a script that ships with them, and one 500-customer instance for
the OSRM notebook that places synthetic orders on real OpenStreetMap buildings
around Munich, across Upper Bavaria.
Details in [tutorials/data/README.md](tutorials/data/README.md).

## Running a notebook without opening Jupyter

```bash
jupyter nbconvert --to notebook --execute tutorials/quickstart.ipynb --output-dir output
```

The executed copy lands in `output/`. The Docker section of
`tutorials/real_world_osrm.ipynb` needs a running Docker daemon and downloads a map
extract on first use.

## Support

Found a bug in TQrouting or in an example notebook, need help with installation
or licensing, or want to request a feature? Contact us at
[support@terraquantum.swiss](mailto:support@terraquantum.swiss).

To help us investigate, please include:

- Your TQrouting version (`python -m pip show tqrouting`, run in the same environment as your Jupyter kernel);
- Your operating system and Python version;
- The notebook or script you ran;
- A minimal instance where applicable, built from synthetic or anonymized data (`instance.to_json(...)`);
- The complete error message and traceback;
- The steps needed to reproduce the problem.

Never send your license key, passwords or tokens, real customer data, or confidential information. If a problem only reproduces on real data, tell us and we will agree on a secure way to share it. For licensing questions, give the email address your license was issued to.

## License

The notebooks and data files in this repository, and the TQrouting SDK itself
(installed from `requirements.txt`), are licensed under the
[Terra Quantum End User License Agreement](https://terraquantum.io/content/legal/eula-tq42-tqml/)
and require a valid license key. See [LICENSE.md](LICENSE.md). The exceptions
are `tutorials/data/bayern_instance.json` and the files in
`use-cases/01-grocery-delivery-slots/data/`, which contain OpenStreetMap data and
are available under the [ODbL](https://opendatacommons.org/licenses/odbl/1-0/).
