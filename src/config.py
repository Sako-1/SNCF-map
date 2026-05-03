import json
from pathlib import Path
from typing import List, Dict
from src.paths import CONFIG_PATH

class Config:
    def __init__(self, path: Path = None):
        if path is None:
            path = CONFIG_PATH
        self._path = path
        self.home_address: str = ""
        self.sncf_api_key: str = ""
        self.gtfs_feeds: List[Dict] = []
        self.favorite_routes: List[Dict] = []
        if path.exists():
            self._load()

    def _load(self):
        data = json.loads(self._path.read_text(encoding="utf-8"))
        self.home_address = data.get("home_address", "")
        self.sncf_api_key = data.get("sncf_api_key", "")
        self.gtfs_feeds = data.get("gtfs_feeds", [])
        self.favorite_routes = data.get("favorite_routes", [])

    def save(self):
        data = {
            "home_address": self.home_address,
            "sncf_api_key": self.sncf_api_key,
            "gtfs_feeds": self.gtfs_feeds,
            "favorite_routes": self.favorite_routes,
        }
        self._path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def is_configured(self) -> bool:
        return bool(self.sncf_api_key)
