import sys
from pathlib import Path

def _root() -> Path:
    """Dev: project root. PyInstaller frozen: exe parent directory."""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent
    return Path(__file__).parent.parent

ROOT            = _root()
DATA_DIR        = ROOT / "data"
CONFIG_PATH     = ROOT / "config.json"
MAP_CACHE_PATH  = DATA_DIR / "map_cache.db"
GTFS_CACHE_DIR  = DATA_DIR / "gtfs"
HISTORY_PATH    = DATA_DIR / "history" / "regularite-ter.csv"

TILE_SERVER = "https://cartodb-basemaps-a.global.ssl.fastly.net/dark_all/{z}/{x}/{y}.png"

# France bounding box (NW, SE) for tile prefetch
FRANCE_NW = (51.1, -5.1)
FRANCE_SE = (41.3,  9.6)
