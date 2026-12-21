"""A day of grocery orders: where customers live, when they want delivery, and road travel times.

Usage: python orders.py --orders 2000 --day 1
Needs both OSRM graphs served (osrm/serve.sh, see README). Writes data/<city>_n<orders>_d<day>.csv and .npz.
Data: (c) OpenStreetMap contributors, ODbL; GHS-POP R2023A (European Commission, JRC), CC BY 4.0.
"""
import argparse
import math
import zipfile
import zlib
from pathlib import Path

import numpy as np
import osmium
import pandas as pd
import rasterio
import requests
import shapely
from osmium.geom import WKBFactory
from rasterio.windows import Window
from tqrouting.matrix import OSRMMatrixProvider

# The city: edit these lines to run the study elsewhere.
CITY = "london"
REGION = "europe/united-kingdom/england/greater-london"  # Geofabrik extract
HUB = (51.5300, -0.2600)  # Park Royal, west London
RADIUS_KM = 15.0  # population and homes are read within this distance of the hub
CATCHMENT_MIN = 30.0  # orders come from homes this many minutes' free-flow drive from the hub
OSRM = "http://localhost:5055"  # road graph at calibrated speeds (factor 0.72): travel times
OSRM_FREE_FLOW = "http://localhost:5056"  # the same roads at free-flow speeds (factor 1.0): delivery area

CACHE = Path.home() / ".cache" / "tqrouting-use-cases"
DATA = Path(__file__).parent / "data"
HOUR = 3600
DELIVERY_HOURS = tuple(range(7, 22))  # one-hour slots from 07:00 to 22:00
# Share of orders that prefer each hour: a before-work and an evening peak (an assumption).
TWO_PEAKS = {h: 0.08 if h in (7, 8) else 0.10 if 17 <= h < 21 else 0.44 / 9 for h in DELIVERY_HOURS}

GHS_POP = ("https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_POP_GLOBE_R2023A/GHS_POP_E2025_GLOBE_R2023A_4326_3ss/"
           "V1-0/tiles/GHS_POP_E2025_GLOBE_R2023A_4326_3ss_V1_0_R{row}_C{col}.zip")
CELL = 3 / 3600  # GHS-POP cell, degrees
# 10-degree tiles; cell edges sit half a cell off the 3" lattice (read from the geotransform of tile R4_C18).
GRID_TOP, GRID_LEFT, LATTICE_COLS = 89.1 - CELL / 2, -180.0 - 9.5 * CELL, 432_001
HOUSES = {"house", "detached", "semidetached_house", "terraced", "bungalow"}
FLATS = {"apartments", "dormitory"}
NOT_HOMES = {"shop", "amenity", "office", "tourism", "leisure", "craft", "industrial", "man_made", "religion",
             "healthcare", "public_transport"}


def preferred_hour(u_hour: np.ndarray) -> np.ndarray:
    """Hour each order would like, drawn from uniform numbers through the TWO_PEAKS shares."""
    cdf = np.cumsum([TWO_PEAKS[h] for h in DELIVERY_HOURS])
    cdf[-1] = 1.0
    idx = np.searchsorted(cdf, np.asarray(u_hour, dtype=float), side="right")
    return np.asarray(DELIVERY_HOURS)[np.minimum(idx, len(DELIVERY_HOURS) - 1)]


def windows(orders: pd.DataFrame, share: float, width_h: int) -> tuple[np.ndarray, np.ndarray]:
    """Delivery window [start, end) in seconds for every order.

    Orders with u_class >= 1 - share get a width_h-hour window around their preferred hour, aligned at
    07:00 and clipped at 22:00; the rest take delivery any time 07:00-22:00. u_class is fixed per order,
    so a customer with a window at 30 % keeps it at 40 %. Width 0 means no windows.
    """
    hour = preferred_hour(orders["u_hour"].to_numpy())
    w = max(width_h, 1)
    start = 7 + (hour - 7) // w * w
    end = np.minimum(start + w, 22)
    windowed = orders["u_class"].to_numpy() >= round(1 - share, 1)  # shares are multiples of 0.1
    return np.where(windowed, start, 7) * HOUR, np.where(windowed, end, 22) * HOUR


def haversine_km(lat1, lon1, lat2, lon2) -> np.ndarray:
    lat1, lon1, lat2, lon2 = (np.radians(np.asarray(v, dtype=float)) for v in (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * np.arcsin(np.sqrt(a))


def download(url: str, path: Path) -> Path:
    """Fetch url to path once; a finished file is never fetched again."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + ".part")
        with requests.get(url, stream=True, timeout=60) as reply, open(part, "wb") as f:
            reply.raise_for_status()
            for block in reply.iter_content(1 << 20):
                f.write(block)
        part.rename(path)
    return path


def bbox() -> tuple[float, float, float, float]:
    dlat = RADIUS_KM / 111.32
    dlon = RADIUS_KM / (111.32 * math.cos(math.radians(HUB[0])))
    return HUB[0] - dlat, HUB[1] - dlon, HUB[0] + dlat, HUB[1] + dlon


def tiles() -> list[tuple[int, int]]:
    """(row, col) of every GHS-POP tile the square around the search circle touches."""
    min_lat, min_lon, max_lat, max_lon = bbox()
    rows = range(int((GRID_TOP - max_lat) // 10) + 1, int((GRID_TOP - min_lat) // 10) + 2)
    cols = range(int((min_lon - GRID_LEFT) // 10) + 1, int((max_lon - GRID_LEFT) // 10) + 2)
    return [(r, c) for r in rows for c in cols]


def population() -> pd.DataFrame:
    """Populated GHS-POP cells whose centre lies within RADIUS_KM of the hub: lat, lon, pop."""
    min_lat, min_lon, max_lat, max_lon = bbox()
    frames = []
    for row, col in tiles():
        path = download(GHS_POP.format(row=row, col=col), CACHE / "population" / f"R{row}_C{col}.zip")
        with zipfile.ZipFile(path) as z:
            tif = next(n for n in z.namelist() if n.lower().endswith(".tif"))
        with rasterio.open(f"/vsizip/{path.resolve()}/{tif}") as src:
            left, bottom, right, top = src.bounds
            west, south, east, north = max(min_lon, left), max(min_lat, bottom), min(max_lon, right), min(max_lat, top)
            if west >= east or south >= north:
                continue
            r0, c0 = src.index(west, north)
            r1, c1 = src.index(east, south)
            r0, c0, r1, c1 = max(r0, 0), max(c0, 0), min(r1, src.height - 1), min(c1, src.width - 1)
            pop = src.read(1, window=Window(c0, r0, c1 - c0 + 1, r1 - r0 + 1), masked=True).filled(0).astype(np.float64)
            t = src.transform
        rows, cols = np.nonzero(pop > 0)
        frames.append(pd.DataFrame({"lat": t.f + r0 * t.e + (rows + 0.5) * t.e,
                                    "lon": t.c + c0 * t.a + (cols + 0.5) * t.a, "pop": pop[rows, cols]}))
    cells = pd.concat(frames, ignore_index=True)
    return cells[haversine_km(*HUB, cells["lat"], cells["lon"]) <= RADIUS_KM].reset_index(drop=True)


def buildings() -> pd.DataFrame:
    """Homes in the OSM extract of REGION: centroid, OSM building value, dwelling type, footprint (cached)."""
    stem = REGION.rsplit("/", 1)[-1]
    path = CACHE / "buildings" / f"{stem}.parquet"
    if not path.exists():
        pbf = download(f"https://download.geofabrik.de/{REGION}-latest.osm.pbf", CACHE / "osm" / f"{stem}-latest.osm.pbf")
        factory, records = WKBFactory(), []
        for obj in osmium.FileProcessor(str(pbf)).with_areas().with_filter(osmium.filter.KeyFilter("building")):
            if not obj.is_area():
                continue
            tags = {t.k: t.v for t in obj.tags}
            b = tags["building"]
            # Most homes are untyped ('yes'); population weights keep orders out of industrial areas.
            if not (b in HOUSES | FLATS | {"residential"} or b == "yes" and not NOT_HOMES & tags.keys()):
                continue
            geom = shapely.from_wkb(factory.create_multipolygon(obj))
            area = geom.area * 111_320.0**2 * math.cos(math.radians(geom.centroid.y))
            if area >= 20.0:
                dwelling = "house" if b in HOUSES else "flat" if b in FLATS else "unknown"
                records.append((geom.centroid.y, geom.centroid.x, b, dwelling, area))
        path.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(records, columns=["lat", "lon", "building", "dwelling", "footprint_m2"]).to_parquet(path, index=False)
    return pd.read_parquet(path)


def block_ids(lat, lon) -> np.ndarray:
    """Id of the 3x3-cell block (~280 m x 170 m in London) that holds each point: the unit orders are drawn in."""
    row = np.floor((90.0 - np.asarray(lat, dtype=float)) / CELL + 0.5).astype(np.int64) // 3
    col = np.floor((np.asarray(lon, dtype=float) + 180.0) / CELL + 0.5).astype(np.int64) // 3
    return row * (LATTICE_COLS // 3 + 1) + col


def draw_orders(cells: pd.DataFrame, homes: pd.DataFrame, n_orders: int, seed: int, unreachable=None) -> pd.DataFrame:
    """n_orders orders: a 3x3-cell block by its population, then a home in it by footprint.

    A footprint stands in for the number of homes in a building, so a block of flats often gets several
    orders. Homes that `unreachable(lat, lon)` marks are never drawn again and their orders are redrawn.
    """
    rng = np.random.default_rng(seed)
    lat, lon = homes["lat"].to_numpy(), homes["lon"].to_numpy()
    footprint = homes["footprint_m2"].to_numpy(dtype=float)
    block_of = block_ids(lat, lon)
    by_block = pd.DataFrame({"block": block_of}).groupby("block").indices
    people = pd.Series(cells["pop"].to_numpy(), index=block_ids(cells["lat"], cells["lon"]))
    people = people[people > 0].groupby(level=0).sum()
    people = people[people.index.isin(list(by_block))]
    blocks, weight = people.index.to_numpy(), people.to_numpy(dtype=float).copy()
    within = {b: footprint[by_block[b]] / footprint[by_block[b]].sum() for b in blocks}

    def draw(k: int) -> np.ndarray:
        picked = rng.choice(blocks, size=k, p=weight / weight.sum())
        return np.array([rng.choice(by_block[b], p=within[b]) for b in picked], dtype=np.int64)

    rows = draw(n_orders)
    if unreachable is not None:
        for _ in range(10):
            bad = np.flatnonzero(unreachable(lat[rows], lon[rows]))
            if bad.size == 0:
                break
            for row in np.unique(rows[bad]):
                b = block_of[row]
                w = np.where(by_block[b] == row, 0.0, within[b])
                if w.sum() > 0:
                    within[b] = w / w.sum()
                else:
                    weight[blocks == b] = 0.0
            rows[bad] = draw(bad.size)
        else:
            raise RuntimeError("orders still unreachable by road after 10 redraws")

    dwelling = homes["dwelling"].to_numpy()[rows].astype(object)
    unknown = dwelling == "unknown"
    dwelling[unknown] = np.where(footprint[rows][unknown] >= 150.0, "flat", "house")  # big untyped: flats
    totes = np.clip(1 + rng.poisson(4, size=n_orders), 2, 9).astype(np.int64)
    return pd.DataFrame({
        "order_id": np.arange(1, n_orders + 1),
        "lat": lat[rows],
        "lon": lon[rows],
        "dwelling": dwelling,
        "totes": totes,
        # parking and the walk to the door, 30 s a tote, 2 min more for stairs or a lift
        "service_time_s": 180 + 30 * totes + np.where(dwelling == "flat", 120, 0),
        "u_hour": rng.random(n_orders),
        "u_class": rng.random(n_orders),
    })


def osrm_table(points, **params) -> dict:
    coords = ";".join(f"{lon},{lat}" for lat, lon in points)
    reply = requests.get(f"{OSRM_FREE_FLOW}/table/v1/driving/{coords}", params=params, timeout=600)
    reply.raise_for_status()
    return reply.json()


def drive_minutes(lat, lon) -> np.ndarray:
    """Free-flow minutes from the hub to each point (inf without a route), 4000 points a request."""
    out = []
    for i in range(0, len(lat), 4000):
        row = osrm_table([HUB, *zip(lat[i:i + 4000], lon[i:i + 4000])], sources="0")["durations"][0][1:]
        out += [np.inf if v is None else v / 60 for v in row]
    return np.array(out)


def unreachable(lat, lon) -> np.ndarray:
    """Homes more than 300 m from a road, or on roads the hub cannot reach or be reached from."""
    with requests.Session() as s:
        snap = np.array([s.get(f"{OSRM_FREE_FLOW}/nearest/v1/driving/{b},{a}", params={"number": 1}, timeout=30)
                         .json()["waypoints"][0]["distance"] for a, b in zip(lat, lon)])
    points = [HUB, *zip(lat, lon)]
    there = osrm_table(points, sources="0")["durations"][0][1:]
    back = [row[0] for row in osrm_table(points, destinations="0")["durations"][1:]]
    return (snap > 300) | np.array([a is None or b is None for a, b in zip(there, back)])


def sample_orders(n_orders: int, day: int) -> pd.DataFrame:
    homes = buildings()
    homes = homes[haversine_km(*HUB, homes["lat"], homes["lon"]) <= RADIUS_KM].reset_index(drop=True)
    cells = population()
    cells = cells[drive_minutes(cells["lat"].to_numpy(), cells["lon"].to_numpy()) <= CATCHMENT_MIN]
    return draw_orders(cells, homes, n_orders, zlib.crc32(f"{CITY}|{n_orders}|{day}".encode()), unreachable)


def as_matrix(rows) -> np.ndarray:
    """An OSRM table as float32; a pair without a route, or a value below -1, is an error."""
    m = np.array(rows, dtype=object)
    if (m == None).any():  # noqa: E711 - OSRM reports pairs without a route as null
        raise ValueError("OSRM found no route for some pairs")
    m = m.astype(np.float32)
    if (m < -1).any():
        raise ValueError(f"OSRM returned negative entries down to {m.min()}")
    return np.maximum(m, 0)  # OSRM gives e.g. -0.4 m when two points snap onto one edge


def matrices(orders: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Travel times (s) and distances (m) at calibrated speeds; row 0 is the hub, row i the order with order_id i."""
    o = orders.sort_values("order_id")
    points = [HUB] + [(float(a), float(b)) for a, b in zip(o["lat"], o["lon"])]
    m = OSRMMatrixProvider(base_url=OSRM, max_workers=8, max_snap_distance=300, timeout=600).get_matrix(points, "both")
    return as_matrix(m["duration_matrix_data"]), as_matrix(m["distance_matrix_data"])


def day_path(n_orders: int, day: int) -> Path:
    return DATA / f"{CITY}_n{n_orders}_d{day}"


def load_day(n_orders: int, day: int) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """Orders of one day (floats read back exactly) and their matrices."""
    path = day_path(n_orders, day)
    with np.load(path.with_suffix(".npz")) as m:
        return pd.read_csv(path.with_suffix(".csv"), float_precision="round_trip"), m["duration"], m["distance"]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--orders", type=int, required=True)
    p.add_argument("--day", type=int, required=True)
    a = p.parse_args()
    orders = sample_orders(a.orders, a.day)
    duration, distance = matrices(orders)
    path = day_path(a.orders, a.day)
    path.parent.mkdir(exist_ok=True)
    orders.to_csv(path.with_suffix(".csv"), index=False)
    np.savez_compressed(path.with_suffix(".npz"), duration=duration, distance=distance)
    print(f"{len(orders)} orders and their matrices -> {path}.csv, .npz")


if __name__ == "__main__":
    main()
