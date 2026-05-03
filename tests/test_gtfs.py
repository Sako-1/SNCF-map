import pytest
from pathlib import Path
from datetime import time
from src.gtfs import GTFSFeed, NextDeparture

FIXTURE = Path(__file__).parent / "fixtures" / "mini_gtfs"

def test_load_stops():
    feed = GTFSFeed(FIXTURE)
    stops = feed.find_stops("Tours")
    assert any(s.name == "Gare de Tours" for s in stops)

def test_next_departures_from_stop():
    feed = GTFSFeed(FIXTURE)
    deps = feed.next_departures("S1", after=time(17, 50), count=2)
    assert len(deps) == 2
    assert deps[0].departure_time == time(18, 0)
    assert deps[1].departure_time == time(18, 30)

def test_next_departures_empty_after_last():
    feed = GTFSFeed(FIXTURE)
    deps = feed.next_departures("S1", after=time(19, 0), count=5)
    assert deps == []

def test_missing_stop_returns_empty():
    feed = GTFSFeed(FIXTURE)
    deps = feed.next_departures("S99", after=time(18, 0), count=1)
    assert deps == []
