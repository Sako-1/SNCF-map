import pytest
from unittest.mock import patch, MagicMock
from src.sncf import SNCFClient, TrainDeparture, Disruption

def make_client():
    return SNCFClient(api_key="test_key")

def test_get_departures_returns_list(mocker):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "departures": [
            {
                "display_informations": {"headsign": "12345", "direction": "Lyon Part-Dieu"},
                "stop_date_time": {
                    "departure_date_time": "20260502T173000",
                    "base_departure_date_time": "20260502T170000"
                },
                "route": {"name": "TER Lyon"}
            }
        ]
    }
    mocker.patch("src.sncf.requests.Session").return_value.get.return_value = mock_resp
    client = make_client()
    deps = client.get_departures("stop_area:SNCF:87722025")
    assert len(deps) == 1
    assert deps[0].train_number == "12345"
    assert deps[0].delay_minutes == 30

def test_get_disruptions_returns_list(mocker):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "disruptions": [
            {
                "id": "disr_1",
                "severity": {"effect": "SIGNIFICANT_DELAYS"},
                "messages": [{"text": "Retard 20 min"}],
                "impacted_objects": [
                    {"pt_object": {"embedded_type": "line", "name": "TER Bordeaux"}}
                ]
            }
        ]
    }
    mocker.patch("src.sncf.requests.Session").return_value.get.return_value = mock_resp
    client = make_client()
    disruptions = client.get_disruptions()
    assert len(disruptions) == 1
    assert "Retard" in disruptions[0].message

def test_bad_api_key_raises(mocker):
    mock_resp = MagicMock()
    mock_resp.status_code = 401
    mock_resp.json.return_value = {"error": {"id": "auth"}}
    mocker.patch("src.sncf.requests.Session").return_value.get.return_value = mock_resp
    client = make_client()
    with pytest.raises(ValueError, match="SNCF API key invalide"):
        client.get_departures("stop_area:SNCF:87722025")
