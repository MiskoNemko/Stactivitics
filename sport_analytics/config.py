import os
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


def settings():
    values = {"timezone": "Europe/Bratislava", "database": "data/database/sports.duckdb",
              "max_file_mb": 200, "max_zip_members": 50000,
              "csv_distance_unit": "auto", "csv_columns": {}}
    path = ROOT / "config.yaml"
    if path.exists():
        values.update(yaml.safe_load(path.read_text(encoding="utf-8")) or {})
    values["timezone"] = os.getenv("SPORT_TIMEZONE", values["timezone"])
    db = Path(os.getenv("SPORT_DATABASE", values["database"]))
    values["database"] = db if db.is_absolute() else ROOT / db
    return values
