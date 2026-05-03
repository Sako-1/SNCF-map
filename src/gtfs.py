import csv
import zipfile
import requests
from pathlib import Path
from dataclasses import dataclass
from datetime import time
from typing import List, Optional, Dict

CACHE_DIR = Path(__file__).parent.parent / "data" / "gtfs"

@dataclass
class Stop:
    id: str
    name: str
    lat: float
    lon: float

@dataclass
class NextDeparture:
    stop_id: str
    stop_name: str
    route_name: str
    departure_time: time

class GTFSFeed:
    def __init__(self, path: Path):
        self.path = path
        self._stops: Dict[str, Stop] = {}
        self._stop_times: List[dict] = []
        self._routes: Dict[str, str] = {}
        self._trips: Dict[str, str] = {}
        self._load()

    def _read_csv(self, filename: str) -> List[dict]:
        p = self.path / filename
        if not p.exists():
            return []
        with open(p, encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    def _load(self):
        for row in self._read_csv("stops.txt"):
            self._stops[row["stop_id"]] = Stop(
                id=row["stop_id"],
                name=row["stop_name"],
                lat=float(row.get("stop_lat", 0)),
                lon=float(row.get("stop_lon", 0))
            )
        for row in self._read_csv("routes.txt"):
            self._routes[row["route_id"]] = (
                row.get("route_short_name") or row.get("route_long_name", "")
            )
        for row in self._read_csv("trips.txt"):
            self._trips[row["trip_id"]] = row["route_id"]
        self._stop_times = self._read_csv("stop_times.txt")

    def find_stops(self, query: str) -> List[Stop]:
        q = query.lower()
        return [s for s in self._stops.values() if q in s.name.lower()]

    def next_departures(self, stop_id: str, after: time, count: int = 5) -> List[NextDeparture]:
        results = []
        for st in self._stop_times:
            if st["stop_id"] != stop_id:
                continue
            dep_time = _parse_time(st["departure_time"])
            if dep_time is None or dep_time <= after:
                continue
            route_id = self._trips.get(st["trip_id"], "")
            route_name = self._routes.get(route_id, route_id)
            stop = self._stops.get(stop_id)
            results.append(NextDeparture(
                stop_id=stop_id,
                stop_name=stop.name if stop else stop_id,
                route_name=route_name,
                departure_time=dep_time
            ))
        results.sort(key=lambda x: x.departure_time)
        return results[:count]

def download_gtfs(url: str, name: str) -> Path:
    dest = CACHE_DIR / name
    dest.mkdir(parents=True, exist_ok=True)
    zip_path = CACHE_DIR / f"{name}.zip"
    print(f"Downloading GTFS {name}...")
    r = requests.get(url, timeout=60, stream=True)
    r.raise_for_status()
    with open(zip_path, "wb") as f:
        for chunk in r.iter_content(65536):
            f.write(chunk)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(dest)
    zip_path.unlink()
    return dest

def _parse_time(s: str) -> Optional[time]:
    try:
        parts = s.strip().split(":")
        h, m, sec = int(parts[0]), int(parts[1]), int(parts[2])
        if h >= 24:
            h -= 24
        return time(h, m, sec)
    except Exception:
        return None
