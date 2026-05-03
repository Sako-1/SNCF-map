import requests
from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime

BASE_URL = "https://api.sncf.com/v1/coverage/sncf"

@dataclass
class TrainDeparture:
    train_number: str
    direction: str
    scheduled_time: datetime
    actual_time: datetime
    delay_minutes: int
    line_name: str

@dataclass
class Disruption:
    id: str
    effect: str
    message: str
    affected_line: str

@dataclass
class StopArea:
    id: str
    name: str
    lat: float
    lon: float

@dataclass
class JourneySection:
    from_name: str
    to_name: str
    departure: datetime
    arrival: datetime
    line: str

@dataclass
class Journey:
    from_name: str
    to_name: str
    departure: datetime
    arrival: datetime
    duration_minutes: int
    sections: List[JourneySection] = field(default_factory=list)
    from_coords: Optional[tuple] = None
    to_coords: Optional[tuple] = None

class SNCFClient:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.session = requests.Session()
        self.session.auth = (api_key, "")

    def _get(self, endpoint: str, params: dict = None) -> dict:
        url = f"{BASE_URL}/{endpoint}"
        resp = self.session.get(url, params=params or {}, timeout=10)
        if resp.status_code == 401:
            raise ValueError("SNCF API key invalide")
        resp.raise_for_status()
        return resp.json()

    def get_departures(self, stop_area_id: str, count: int = 20) -> List[TrainDeparture]:
        data = self._get(f"stop_areas/{stop_area_id}/departures", {"count": count})
        result = []
        for dep in data.get("departures", []):
            info = dep["display_informations"]
            sdt = dep["stop_date_time"]
            scheduled = _parse_dt(sdt["base_departure_date_time"])
            actual = _parse_dt(sdt["departure_date_time"])
            delay = int((actual - scheduled).total_seconds() / 60)
            result.append(TrainDeparture(
                train_number=info["headsign"],
                direction=info["direction"],
                scheduled_time=scheduled,
                actual_time=actual,
                delay_minutes=delay,
                line_name=dep.get("route", {}).get("name", "")
            ))
        return result

    def get_disruptions(self) -> List[Disruption]:
        data = self._get("disruptions", {"count": 50})
        result = []
        for d in data.get("disruptions", []):
            msgs = d.get("messages", [])
            msg = msgs[0]["text"] if msgs else ""
            affected = ""
            for obj in d.get("impacted_objects", []):
                pt = obj.get("pt_object", {})
                if pt:
                    affected = pt.get("name", "")
                    break
            result.append(Disruption(
                id=d["id"],
                effect=d["severity"]["effect"],
                message=msg,
                affected_line=affected
            ))
        return result

    def find_stop_area(self, name: str) -> Optional[str]:
        areas = self.find_stop_areas(name, count=1)
        return areas[0].id if areas else None

    def find_stop_areas(self, name: str, count: int = 3) -> List[StopArea]:
        data = self._get("places", {"q": name, "type[]": "stop_area", "count": count})
        result = []
        for p in data.get("places", []):
            sa = p.get("stop_area", p)
            coord = sa.get("coord", {})
            try:
                result.append(StopArea(
                    id=p["id"],
                    name=p.get("name", sa.get("name", "")),
                    lat=float(coord.get("lat", 0)),
                    lon=float(coord.get("lon", 0))
                ))
            except (KeyError, ValueError):
                continue
        return result

    def get_nearby_stop_areas(self, lat: float, lon: float, count: int = 15) -> List[StopArea]:
        try:
            data = self._get(f"coords/{lon};{lat}/stop_areas", {"count": count})
        except Exception:
            return []
        result = []
        for sa in data.get("stop_areas", []):
            coord = sa.get("coord", {})
            try:
                result.append(StopArea(
                    id=sa["id"],
                    name=sa["name"],
                    lat=float(coord.get("lat", lat)),
                    lon=float(coord.get("lon", lon))
                ))
            except (KeyError, ValueError):
                continue
        return result

    def get_journey(self, from_id: str, to_id: str, dt: datetime = None, count: int = 3) -> List[Journey]:
        params = {"from": from_id, "to": to_id, "count": count}
        if dt:
            params["datetime"] = dt.strftime("%Y%m%dT%H%M%S")
        try:
            data = self._get("journeys", params)
        except Exception:
            return []
        result = []
        for j in data.get("journeys", []):
            if j.get("status") in ("no_solution", "destination_not_reached"):
                continue
            try:
                dep = _parse_dt(j["departure_date_time"])
                arr = _parse_dt(j["arrival_date_time"])
            except (KeyError, ValueError):
                continue
            dur = j.get("duration", 0) // 60
            sections_raw = j.get("sections", [])
            sections = []
            for s in sections_raw:
                if s.get("type") != "public_transport":
                    continue
                di = s.get("display_informations", {})
                try:
                    sections.append(JourneySection(
                        from_name=s.get("from", {}).get("name", ""),
                        to_name=s.get("to", {}).get("name", ""),
                        departure=_parse_dt(s["departure_date_time"]),
                        arrival=_parse_dt(s["arrival_date_time"]),
                        line=di.get("headsign", di.get("name", ""))
                    ))
                except (KeyError, ValueError):
                    continue
            from_place = sections_raw[0].get("from", {}) if sections_raw else {}
            to_place = sections_raw[-1].get("to", {}) if sections_raw else {}
            result.append(Journey(
                from_name=from_place.get("name", from_id),
                to_name=to_place.get("name", to_id),
                departure=dep,
                arrival=arr,
                duration_minutes=dur,
                sections=sections,
                from_coords=_extract_coords(from_place),
                to_coords=_extract_coords(to_place)
            ))
        return result

def _extract_coords(place: dict) -> Optional[tuple]:
    coord = (place.get("stop_area") or place.get("stop_point") or {}).get("coord") or place.get("coord")
    if coord:
        try:
            return float(coord["lat"]), float(coord["lon"])
        except (KeyError, ValueError):
            pass
    return None

def _parse_dt(s: str) -> datetime:
    return datetime.strptime(s, "%Y%m%dT%H%M%S")
