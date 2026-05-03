import json
import pytest
from pathlib import Path
from src.config import Config

def test_load_missing_file_returns_defaults(tmp_path):
    cfg = Config(tmp_path / "config.json")
    assert cfg.sncf_api_key == ""
    assert cfg.home_address == ""
    assert cfg.favorite_routes == []

def test_load_existing_file(tmp_path):
    data = {
        "sncf_api_key": "abc123",
        "home_address": "12 rue de la Paix",
        "favorite_routes": [],
        "gtfs_feeds": []
    }
    path = tmp_path / "config.json"
    path.write_text(json.dumps(data))
    cfg = Config(path)
    assert cfg.sncf_api_key == "abc123"
    assert cfg.home_address == "12 rue de la Paix"

def test_save_and_reload(tmp_path):
    path = tmp_path / "config.json"
    cfg = Config(path)
    cfg.sncf_api_key = "xyz"
    cfg.save()
    cfg2 = Config(path)
    assert cfg2.sncf_api_key == "xyz"

def test_is_configured_false_when_empty(tmp_path):
    cfg = Config(tmp_path / "config.json")
    assert cfg.is_configured() is False

def test_is_configured_true_when_key_set(tmp_path):
    cfg = Config(tmp_path / "config.json")
    cfg.sncf_api_key = "abc"
    assert cfg.is_configured() is True
