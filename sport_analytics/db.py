from contextlib import contextmanager
from pathlib import Path

import duckdb

from .config import settings


MIGRATION = """
CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY);
CREATE TABLE IF NOT EXISTS activities(
 id VARCHAR PRIMARY KEY, strava_activity_id VARCHAR UNIQUE, name VARCHAR,
 sport_type_raw VARCHAR, sport_type VARCHAR, sport_group VARCHAR,
 start_time_utc TIMESTAMPTZ, local_start_date DATE, start_timezone VARCHAR,
 distance_m DOUBLE, moving_time_s DOUBLE, elapsed_time_s DOUBLE, elevation_gain_m DOUBLE,
 is_commute_source BOOLEAN, is_race_source BOOLEAN, workout_type_raw VARCHAR,
 purpose_source VARCHAR, gear_name VARCHAR, has_gps BOOLEAN DEFAULT false,
 gps_status VARCHAR DEFAULT 'missing', source_metadata VARCHAR,
 canonical_hash VARCHAR, created_at TIMESTAMP DEFAULT current_timestamp,
 updated_at TIMESTAMP DEFAULT current_timestamp
);
CREATE TABLE IF NOT EXISTS source_files(
 activity_id VARCHAR, source_path VARCHAR, format VARCHAR, sha256 VARCHAR,
 size_bytes BIGINT, status VARCHAR, PRIMARY KEY(activity_id, sha256)
);
CREATE TABLE IF NOT EXISTS activity_points(
 activity_id VARCHAR, segment_id INTEGER, point_index INTEGER,
 timestamp_utc TIMESTAMPTZ, latitude DOUBLE, longitude DOUBLE, altitude_m DOUBLE,
 PRIMARY KEY(activity_id, segment_id, point_index)
);
CREATE TABLE IF NOT EXISTS activity_heatmap_cells(
 activity_id VARCHAR, resolution INTEGER, cell_id VARCHAR, algorithm_version INTEGER,
 PRIMARY KEY(activity_id, resolution, cell_id)
);
CREATE TABLE IF NOT EXISTS activity_overrides(
 activity_id VARCHAR PRIMARY KEY, sport_type_override VARCHAR, sport_group_override VARCHAR,
 purpose_override VARCHAR, is_commute_override BOOLEAN, is_race_override BOOLEAN,
 note VARCHAR, updated_at TIMESTAMP DEFAULT current_timestamp
);
CREATE TABLE IF NOT EXISTS tags(id VARCHAR PRIMARY KEY, name VARCHAR, normalized_name VARCHAR UNIQUE);
CREATE TABLE IF NOT EXISTS activity_tags(activity_id VARCHAR, tag_id VARCHAR,
 PRIMARY KEY(activity_id, tag_id));
CREATE TABLE IF NOT EXISTS import_runs(id VARCHAR PRIMARY KEY, started_at TIMESTAMP,
 finished_at TIMESTAMP, source VARCHAR, status VARCHAR, report VARCHAR);
CREATE OR REPLACE VIEW effective_activities AS SELECT a.* EXCLUDE(sport_type, sport_group),
 COALESCE(o.sport_type_override,a.sport_type) AS sport_type,
 COALESCE(o.sport_group_override,a.sport_group) AS sport_group,
 COALESCE(o.purpose_override,a.purpose_source) AS purpose,
 COALESCE(o.is_commute_override,a.is_commute_source) AS is_commute,
 COALESCE(o.is_race_override,a.is_race_source) AS is_race
 FROM activities a LEFT JOIN activity_overrides o ON a.id=o.activity_id;
"""

MIGRATION_2 = """
CREATE TABLE IF NOT EXISTS activity_metrics(
 activity_id VARCHAR, metric VARCHAR, value DOUBLE, unit VARCHAR, source VARCHAR,
 PRIMARY KEY(activity_id, metric, source)
);
CREATE TABLE IF NOT EXISTS activity_sensor_records(
 activity_id VARCHAR, record_index INTEGER, timestamp_utc TIMESTAMPTZ,
 power_w DOUBLE, heart_rate_bpm DOUBLE, cadence_rpm DOUBLE, temperature_c DOUBLE,
 radar_current_raw DOUBLE, radar_ranges_raw VARCHAR, radar_speeds_raw VARCHAR,
 PRIMARY KEY(activity_id, record_index)
);
CREATE TABLE IF NOT EXISTS activity_sensor_sources(
 activity_id VARCHAR PRIMARY KEY, sha256 VARCHAR, record_count BIGINT,
 updated_at TIMESTAMP DEFAULT current_timestamp
);
"""


@contextmanager
def connect(path=None, read_only=False):
    db = Path(path or settings()["database"])
    if not read_only:
        db.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db), read_only=read_only)
    try:
        if not read_only:
            con.execute(MIGRATION)
            con.execute("INSERT INTO schema_migrations VALUES (1) ON CONFLICT DO NOTHING")
            if not con.execute("SELECT 1 FROM schema_migrations WHERE version=2").fetchone():
                con.execute("BEGIN TRANSACTION")
                try:
                    con.execute(MIGRATION_2)
                    con.execute("INSERT INTO schema_migrations VALUES (2)")
                    con.execute("COMMIT")
                except Exception:
                    con.execute("ROLLBACK")
                    raise
        yield con
    finally:
        con.close()
