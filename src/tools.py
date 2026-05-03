import re
from enum import Enum
from dataclasses import dataclass, field
from typing import List, Optional
from pathlib import Path
from datetime import datetime
from src.config import Config
from src.sncf import SNCFClient
from src.gtfs import GTFSFeed, download_gtfs
from src.history import HistoryDB
from src.journey import JourneyEngine
from src import geo

from src.paths import GTFS_CACHE_DIR
GTFS_CACHE = GTFS_CACHE_DIR

class Intent(Enum):
    DELAY_CHECK = "delay"
    RELIABILITY = "reliability"
    DEPARTURE_ADVICE = "departure"
    ITINERARY = "itinerary"
    NEARBY_STATIONS = "nearby"
    STATION_LOOKUP = "station_lookup"
    DEPARTURES = "departures"
    UNKNOWN = "unknown"

@dataclass
class MapMarker:
    lat: float
    lon: float
    name: str
    color: str = "red"

@dataclass
class ContextResult:
    text: str
    markers: List[MapMarker] = field(default_factory=list)
    center: Optional[tuple] = None
    zoom: Optional[int] = None

RELIABILITY_KEYWORDS = ["souvent", "fiable", "historique", "regularite", "d habitude", "en general"]
DEPARTURE_KEYWORDS = ["partir", "quelle heure", "quand partir", "je dois partir"]
DELAY_KEYWORDS = ["retard", "delayed", "en retard", "a l heure", "ponctuel", "trafic", "perturbation"]
ITINERARY_KEYWORDS = [
    "itineraire", "itinéraire", "comment aller", "aller de", "trajet de",
    "trains de", "train de", "tgv de", "ter de", "rejoindre", "aller a", "aller à",
    "voyager de", "voyager depuis"
]
NEARBY_KEYWORDS = ["gares autour", "gares proches", "stations autour", "gares nearby", "gares pres"]
STATION_LOOKUP_KEYWORDS = [
    "gare à", "gare a", "gare de", "une gare", "il y a une gare", "y a-t-il",
    "est-ce qu'il y a", "existe", "dessert", "passe par", "s'arrête", "s arrête",
    "quelle gare", "quelles gares", "gare near", "station de", "arrêt de"
]
DEPARTURES_KEYWORDS = [
    "prochain train", "prochains trains", "prochain départ", "prochains départs",
    "horaire", "horaires", "quand part", "à quelle heure part", "a quelle heure part",
    "prochains departs", "prochain depart"
]

class ToolRouter:
    def __init__(self, config: Config):
        self.config = config
        self.sncf: Optional[SNCFClient] = None
        self.gtfs_feeds: List[GTFSFeed] = []
        self.history = HistoryDB()
        self.engine = JourneyEngine()
        self._home_coords: Optional[tuple] = None
        if config.sncf_api_key:
            self.sncf = SNCFClient(config.sncf_api_key)

    def geocode_home(self) -> Optional[tuple]:
        if self._home_coords:
            return self._home_coords
        if not self.config.home_address:
            return None
        self._home_coords = geo.geocode(self.config.home_address)
        return self._home_coords

    def ensure_gtfs(self, on_progress=print):
        for feed in self.config.gtfs_feeds:
            name = feed.get("name", "feed")
            dest = GTFS_CACHE / name
            if not dest.exists() or not any(dest.iterdir()):
                on_progress(f"Telechargement GTFS {name}...")
                path = download_gtfs(feed["url"], name)
                self.gtfs_feeds.append(GTFSFeed(path))
                on_progress(f"GTFS {name} pret.")
            else:
                self.gtfs_feeds.append(GTFSFeed(dest))

    def detect_intent(self, text: str) -> Intent:
        t = text.lower()
        if any(k in t for k in NEARBY_KEYWORDS):
            return Intent.NEARBY_STATIONS
        if any(k in t for k in ITINERARY_KEYWORDS):
            return Intent.ITINERARY
        if any(k in t for k in DEPARTURES_KEYWORDS):
            return Intent.DEPARTURES
        if any(k in t for k in STATION_LOOKUP_KEYWORDS):
            return Intent.STATION_LOOKUP
        if any(k in t for k in RELIABILITY_KEYWORDS):
            return Intent.RELIABILITY
        if any(k in t for k in DEPARTURE_KEYWORDS):
            return Intent.DEPARTURE_ADVICE
        if any(k in t for k in DELAY_KEYWORDS):
            return Intent.DELAY_CHECK
        # Fallback: if a location is detectable, do a station lookup
        if self._extract_location(text):
            return Intent.STATION_LOOKUP
        return Intent.UNKNOWN

    def _extract_location(self, text: str) -> Optional[str]:
        t = text.lower()
        patterns = [
            r"(?:gares?\s+(?:à|a|de)|stations?\s+(?:à|a|de))\s+([\w\-àâéèêëîïôùûü]+(?:\s[\w\-àâéèêëîïôùûü]+){0,2})(?:\s*[?!.,]|$|\s+(?:est|il|y|a|une|des|les|a-t))",
            r"(?:passe\s+par|dessert|s'arrête\s+à|s arrête\s+à)\s+([\w\-àâéèêëîïôùûü]+(?:\s[\w\-àâéèêëîïôùûü]+){0,2})",
            r"(?:^|\s)(?:à|a)\s+([\w\-àâéèêëîïôùûü]+(?:\s[\w\-àâéèêëîïôùûü]+){0,2})(?:\s*[?!.,]|$|\s+(?:est|il|y|a|une|des|les|a-t))",
        ]
        for p in patterns:
            m = re.search(p, t)
            if m:
                loc = m.group(1).strip().title()
                # Filter noise words
                noise = {"moi", "toi", "lui", "vous", "nous", "eux", "heure", "heure", "gare", "train", "bus"}
                if len(loc) > 2 and loc.lower() not in noise:
                    return loc
        return None

    def extract_stations(self, text: str) -> tuple:
        t = text.lower()
        patterns = [
            r"(?:de|depuis)\s+([\w\s\-àâéèêëîïôùûü]+?)\s+(?:à|a|jusqu'à|jusqu'a|pour|vers)\s+([\w\s\-àâéèêëîïôùûü]+?)(?:\s*[?!.,]|$)",
            r"(?:trains?|tgv|ter|intercit[eé]s?)\s+(?:de|depuis)\s+([\w\s\-àâéèêëîïôùûü]+?)\s+(?:à|a|pour|vers)\s+([\w\s\-àâéèêëîïôùûü]+?)(?:\s*[?!.,]|$)",
        ]
        for pattern in patterns:
            m = re.search(pattern, t)
            if m:
                from_s = m.group(1).strip().title()
                to_s = m.group(2).strip().title()
                if len(from_s) > 2 and len(to_s) > 2:
                    return from_s, to_s
        return None, None

    def build_context(self, user_message: str) -> ContextResult:
        intent = self.detect_intent(user_message)
        try:
            if intent == Intent.ITINERARY:
                return self._fetch_itinerary_context(user_message)
            if intent == Intent.NEARBY_STATIONS:
                return self._fetch_nearby_context()
            if intent == Intent.STATION_LOOKUP:
                return self._fetch_station_lookup_context(user_message)
            if intent == Intent.DEPARTURES:
                return self._fetch_departures_context(user_message)
            if intent == Intent.DELAY_CHECK:
                return ContextResult(text=self._fetch_delay_text())
            if intent == Intent.RELIABILITY:
                return ContextResult(text=self._fetch_reliability_text())
            if intent == Intent.DEPARTURE_ADVICE:
                return ContextResult(text=self._fetch_departure_text())
        except Exception as e:
            return ContextResult(text=f"[Donnees non disponibles: {e}]")
        return ContextResult(text="")

    def _fetch_station_lookup_context(self, text: str) -> ContextResult:
        if not self.sncf:
            return ContextResult(text="[Cle API SNCF non configuree]")
        query = self._extract_location(text)
        if not query:
            m = re.search(r'\b([A-ZÁÀÂÉÈÊËÎÏÔÙÛÜ][a-záàâéèêëîïôùûü\-]+(?:\s[A-ZÁÀÂÉÈÊËÎÏÔÙÛÜ][a-záàâéèêëîïôùûü\-]+){0,2})\b', text)
            query = m.group(1) if m else None
        if not query:
            return ContextResult(text="[Impossible d'identifier la ville/gare dans la question]")

        # 1. Try direct name search — keep only relevant matches
        areas = self.sncf.find_stop_areas(query, count=8)
        query_words = [w.lower() for w in query.split() if len(w) > 2]
        relevant = [
            a for a in areas
            if any(w in a.name.lower() for w in query_words)
        ]

        # 2. Fallback: geocode the city + nearby SNCF stops
        if not relevant:
            coords = geo.geocode(query)
            if coords:
                lat, lon = coords
                nearby = self.sncf.get_nearby_stop_areas(lat, lon, count=10)
                if nearby:
                    markers = [MapMarker(lat=s.lat, lon=s.lon, name=s.name, color="blue") for s in nearby]
                    lines = [f"Gares SNCF autour de {query}:"] + [f"- {s.name}" for s in nearby]
                    return ContextResult(text="\n".join(lines), markers=markers, center=coords, zoom=11)
            return ContextResult(text=f"Aucune gare SNCF trouvee pour '{query}'.")

        markers = [MapMarker(lat=a.lat, lon=a.lon, name=a.name, color="blue") for a in relevant]
        lines = [f"Gares SNCF trouvees pour '{query}':"] + [f"- {a.name}" for a in relevant]
        center = (relevant[0].lat, relevant[0].lon)
        return ContextResult(text="\n".join(lines), markers=markers, center=center, zoom=12)

    def _fetch_departures_context(self, text: str) -> ContextResult:
        if not self.sncf:
            return ContextResult(text="[Cle API SNCF non configuree]")
        query = self._extract_location(text)
        if not query:
            from_s, _ = self.extract_stations(text)
            query = from_s
        if not query:
            return ContextResult(text="[Precisez la gare de depart, ex: 'prochains trains depuis Colomiers']")
        areas = self.sncf.find_stop_areas(query, count=1)
        if not areas:
            return ContextResult(text=f"Gare '{query}' introuvable dans l'API SNCF.")
        area = areas[0]
        deps = self.sncf.get_departures(area.id, count=10)
        if not deps:
            return ContextResult(
                text=f"Aucun depart trouve a {area.name}.",
                markers=[MapMarker(lat=area.lat, lon=area.lon, name=area.name, color="blue")],
                center=(area.lat, area.lon), zoom=13
            )
        lines = [f"Prochains departs depuis {area.name}:"]
        for d in deps:
            delay = f" (+{d.delay_minutes} min)" if d.delay_minutes > 0 else ""
            lines.append(f"- {d.scheduled_time.strftime('%H:%M')}{delay} → {d.direction} ({d.train_number})")
        return ContextResult(
            text="\n".join(lines),
            markers=[MapMarker(lat=area.lat, lon=area.lon, name=area.name, color="blue")],
            center=(area.lat, area.lon), zoom=13
        )

    def _fetch_itinerary_context(self, text: str) -> ContextResult:
        if not self.sncf:
            return ContextResult(text="[Cle API SNCF non configuree]")
        from_name, to_name = self.extract_stations(text)
        if not from_name or not to_name:
            return ContextResult(text="[Impossible de detecter les gares. Precisez 'de X a Y'.]")
        from_areas = self.sncf.find_stop_areas(from_name, count=1)
        to_areas = self.sncf.find_stop_areas(to_name, count=1)
        if not from_areas:
            return ContextResult(text=f"[Gare '{from_name}' non trouvee dans l'API SNCF]")
        if not to_areas:
            return ContextResult(text=f"[Gare '{to_name}' non trouvee dans l'API SNCF]")
        from_area = from_areas[0]
        to_area = to_areas[0]
        journeys = self.sncf.get_journey(from_area.id, to_area.id, dt=datetime.now())
        markers = [
            MapMarker(lat=from_area.lat, lon=from_area.lon, name=from_area.name, color="green"),
            MapMarker(lat=to_area.lat, lon=to_area.lon, name=to_area.name, color="red"),
        ]
        center = ((from_area.lat + to_area.lat) / 2, (from_area.lon + to_area.lon) / 2)
        if not journeys:
            return ContextResult(
                text=f"Aucun trajet direct trouve entre {from_area.name} et {to_area.name}.",
                markers=markers, center=center, zoom=7
            )
        lines = [f"Prochains trajets {from_area.name} → {to_area.name}:"]
        for j in journeys[:3]:
            dep = j.departure.strftime("%H:%M")
            arr = j.arrival.strftime("%H:%M")
            dur = f"{j.duration_minutes // 60}h{j.duration_minutes % 60:02d}"
            lines.append(f"- Depart {dep} → Arrivee {arr} ({dur})")
            for s in j.sections:
                lines.append(f"  Train {s.line}: {s.from_name} {s.departure.strftime('%H:%M')} → {s.to_name} {s.arrival.strftime('%H:%M')}")
        return ContextResult(text="\n".join(lines), markers=markers, center=center, zoom=7)

    def _fetch_nearby_context(self) -> ContextResult:
        if not self.sncf:
            return ContextResult(text="[Cle API SNCF non configuree]")
        coords = self.geocode_home()
        if not coords:
            return ContextResult(text="[Adresse domicile non configuree. Renseignez-la dans les parametres.]")
        lat, lon = coords
        stops = self.sncf.get_nearby_stop_areas(lat, lon, count=10)
        if not stops:
            return ContextResult(text="Aucune gare trouvee a proximite.")
        markers = [MapMarker(lat=s.lat, lon=s.lon, name=s.name, color="blue") for s in stops]
        lines = ["Gares SNCF proches de chez vous:"] + [f"- {s.name}" for s in stops]
        return ContextResult(text="\n".join(lines), markers=markers, center=coords, zoom=11)

    def _fetch_delay_text(self) -> str:
        if not self.sncf:
            return "[Cle API SNCF non configuree]"
        disruptions = self.sncf.get_disruptions()
        if not disruptions:
            return "Aucune perturbation SNCF en ce moment."
        lines = ["Perturbations SNCF actuelles:"]
        for d in disruptions[:5]:
            lines.append(f"- {d.affected_line}: {d.message} ({d.effect})")
        return "\n".join(lines)

    def _fetch_reliability_text(self) -> str:
        if not self.config.favorite_routes:
            return "[Aucun trajet configure]"
        route = self.config.favorite_routes[0]
        route_name = f"{route.get('train_from','')} - {route.get('train_to','')}"
        summary = self.history.summary(route_name)
        if not summary:
            return "Donnees historiques non disponibles."
        return (
            f"Fiabilite de {route_name}: {summary['avg_regularity']}% de regularite "
            f"sur {summary['months']} mois. Pire mois: {summary['worst_month']} "
            f"({summary['worst_regularity']}%)."
        )

    def _fetch_departure_text(self) -> str:
        if not self.sncf or not self.config.favorite_routes:
            return "[Trajets favoris non configures]"
        route = self.config.favorite_routes[0]
        stop_id = self.sncf.find_stop_area(route.get("train_from", ""))
        if not stop_id:
            return "[Gare non trouvee dans l API SNCF]"
        departures = self.sncf.get_departures(stop_id, count=5)
        if not departures:
            return "Aucun depart trouve."
        next_train = departures[0]
        advice = self.engine.departure_advice(home_to_station_minutes=25, train=next_train)
        return advice.message
