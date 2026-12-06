"""Central application configuration."""
import os
from pathlib import Path
ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("AEROPULSE_DB", ROOT / "data" / "aeropulse.sqlite3"))
DEFAULT_HIGH_PM25 = 60.0
RANDOM_SEED = 42
