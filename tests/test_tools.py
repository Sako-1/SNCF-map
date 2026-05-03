import pytest
from unittest.mock import MagicMock
from src.tools import ToolRouter, Intent

def make_router():
    cfg = MagicMock()
    cfg.sncf_api_key = "key"
    cfg.favorite_routes = [{
        "name": "Travail",
        "train_from": "Paris-Montparnasse",
        "train_to": "Tours",
        "connection_stop": "Gare de Tours",
        "connection_line": "Tram A"
    }]
    cfg.home_address = "12 rue test"
    cfg.gtfs_feeds = []
    return ToolRouter(cfg)

def test_detect_intent_delay():
    router = make_router()
    assert router.detect_intent("est-ce que mon train est en retard") == Intent.DELAY_CHECK

def test_detect_intent_reliability():
    router = make_router()
    assert router.detect_intent("ce train est souvent en retard ?") == Intent.RELIABILITY

def test_detect_intent_departure():
    router = make_router()
    assert router.detect_intent("a quelle heure je dois partir") == Intent.DEPARTURE_ADVICE

def test_detect_intent_unknown():
    router = make_router()
    assert router.detect_intent("bonjour comment ca va") == Intent.UNKNOWN

def test_build_context_returns_result():
    from src.tools import ContextResult
    router = make_router()
    result = router.build_context("mon train est en retard ?")
    assert isinstance(result, ContextResult)
    assert isinstance(result.text, str)

def test_detect_intent_itinerary():
    router = make_router()
    assert router.detect_intent("comment aller de Paris a Lyon") == Intent.ITINERARY

def test_extract_stations():
    router = make_router()
    from_s, to_s = router.extract_stations("trains de paris a lyon")
    assert from_s is not None
    assert to_s is not None
