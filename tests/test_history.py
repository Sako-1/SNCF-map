import csv
import pytest
from pathlib import Path
from src.history import HistoryDB

FIXTURE_CSV = Path(__file__).parent / "fixtures" / "sample_history.csv"

@pytest.fixture(autouse=True)
def make_fixture():
    rows = [
        {"Date": "2026-01", "Axe": "Paris - Tours",
         "Trains programmes": "100", "Trains en retard": "12", "Taux de regularite": "88.0"},
        {"Date": "2026-02", "Axe": "Paris - Tours",
         "Trains programmes": "95", "Trains en retard": "5", "Taux de regularite": "94.7"},
        {"Date": "2026-01", "Axe": "Paris - Lyon",
         "Trains programmes": "200", "Trains en retard": "10", "Taux de regularite": "95.0"},
    ]
    FIXTURE_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(FIXTURE_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)

def test_reliability_score_for_known_route():
    db = HistoryDB(FIXTURE_CSV)
    score = db.reliability_score("Paris - Tours")
    assert 88.0 <= score <= 95.0

def test_reliability_score_unknown_route_returns_none():
    db = HistoryDB(FIXTURE_CSV)
    assert db.reliability_score("Paris - Nulle Part") is None

def test_summary_returns_stats():
    db = HistoryDB(FIXTURE_CSV)
    summary = db.summary("Paris - Tours")
    assert summary["months"] == 2
    assert summary["avg_regularity"] > 0
    assert "worst_month" in summary
