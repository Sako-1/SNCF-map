import csv
from pathlib import Path
from dataclasses import dataclass
from typing import Optional, List

from src.paths import HISTORY_PATH
HISTORY_URL = (
    "https://ressources.data.sncf.com/api/explore/v2.1/catalog/datasets"
    "/regularite-mensuelle-ter/exports/csv?delimiter=%3B"
)

@dataclass
class MonthlyRecord:
    date: str
    route: str
    regularity: float

class HistoryDB:
    def __init__(self, path: Path = HISTORY_PATH):
        self.records: List[MonthlyRecord] = []
        if path.exists():
            self._load(path)

    def _load(self, path: Path):
        with open(path, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f, delimiter=";"):
                try:
                    reg_key = next(
                        (k for k in row if "regularite" in k.lower() or "taux" in k.lower()), None
                    )
                    axe_key = next((k for k in row if "axe" in k.lower()), None)
                    date_key = next((k for k in row if "date" in k.lower()), None)
                    if not reg_key or not axe_key or not date_key:
                        continue
                    self.records.append(MonthlyRecord(
                        date=row[date_key],
                        route=row[axe_key],
                        regularity=float(row[reg_key] or 0)
                    ))
                except (ValueError, KeyError, StopIteration):
                    continue

    def reliability_score(self, route: str) -> Optional[float]:
        matching = [r for r in self.records if route.lower() in r.route.lower()]
        if not matching:
            return None
        return sum(r.regularity for r in matching) / len(matching)

    def summary(self, route: str) -> dict:
        matching = [r for r in self.records if route.lower() in r.route.lower()]
        if not matching:
            return {}
        avg = sum(r.regularity for r in matching) / len(matching)
        worst = min(matching, key=lambda r: r.regularity)
        return {
            "months": len(matching),
            "avg_regularity": round(avg, 1),
            "worst_month": worst.date,
            "worst_regularity": worst.regularity
        }

def download_history(dest: Path = HISTORY_PATH):
    import requests
    dest.parent.mkdir(parents=True, exist_ok=True)
    print("Downloading SNCF historical data...")
    r = requests.get(HISTORY_URL, timeout=60)
    r.raise_for_status()
    dest.write_bytes(r.content)
