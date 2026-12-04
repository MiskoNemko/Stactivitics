import zipfile
from datetime import date

from sport_analytics.analytics import ActivityFilter, heatmap, set_override, set_tag, summary, yearly
from sport_analytics.db import connect
from sport_analytics.importer import cells, import_source, inspect


def test_reference_and_reimport(tmp_path, monkeypatch):
    rows = [
        ("2024", "Ride", "false", "false", 100),
        ("2024", "Ride", "true", "false", 20),
        ("2024", "Ride", "false", "true", 80),
        ("2024", "Run", "false", "false", 10),
        ("2025", "Ride", "false", "false", 120),
        ("2025", "Ride", "true", "false", 30),
        ("2025", "Ride", "false", "true", 90),
        ("2025", "Run", "false", "false", 15),
        ("2025", "Virtual Ride", "false", "false", 40),
        ("2025", "Hike", "false", "false", 12),
    ]
    header = "Activity ID,Activity Name,Activity Type,Activity Date,Distance,Commute,Race,Filename\n"
    csv = header + "".join(f"{i},Synthetic {i},{sport},{year}-06-01 10:00:00,{km},{commute},{race},activities/{i}.gpx\n"
                           for i, (year, sport, commute, race, km) in enumerate(rows, 1))
    gpx = b'<?xml version="1.0"?><gpx version="1.1"><trk><trkseg><trkpt lat="48.1" lon="17.1"/><trkpt lat="48.1001" lon="17.1001"/></trkseg></trk></gpx>'
    archive = tmp_path / "sample.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("activities.csv", csv)
        for i in range(1, 11):
            if i != 9:
                z.writestr(f"activities/{i}.gpx", gpx.replace(b"17.1", f"17.{i:02d}".encode()))
    db_path = tmp_path / "test.duckdb"
    assert inspect(archive)["csv_rows"] == 10
    result = import_source(archive, db_path)
    assert result.get("errors", 0) == 0, result
    assert result["new"] == 10
    with connect(db_path) as db:
        assert yearly(db, ActivityFilter()).distance_km.tolist() == [210, 307]
        assert yearly(db, ActivityFilter(sport_groups=("Cycling",))).distance_km.tolist() == [200, 280]
        assert yearly(db, ActivityFilter(sport_groups=("Cycling",), commute="without",
                                         sport_types=("Ride",))).distance_km.tolist() == [180, 210]
        assert yearly(db, ActivityFilter(race="only")).distance_km.tolist() == [80, 90]
        assert yearly(db, ActivityFilter(commute="only")).distance_km.tolist() == [20, 30]
        assert yearly(db, ActivityFilter(commute="without")).distance_km.tolist() == [190, 277]
        assert summary(db, ActivityFilter(years=(2025,)))["activity_count"] == 6
        assert db.execute("SELECT COUNT(*) FROM activities WHERE has_gps AND local_start_date >= ?", [date(2025, 1, 1)]).fetchone()[0] == 5
        aid = db.execute("SELECT id FROM activities WHERE strava_activity_id='1'").fetchone()[0]
        set_override(db, aid, purpose_override="training", is_commute_override=False)
        set_tag(db, [aid], "Kopce")
        set_tag(db, [aid], "Maratón")
        assert max(x["activity_count"] for x in heatmap(db, ActivityFilter(years=(2024,)))) >= 2
    result = import_source(archive, db_path)
    assert result.get("new", 0) == 0
    with connect(db_path) as db:
        assert db.execute("SELECT purpose,is_commute FROM effective_activities WHERE id=?", [aid]).fetchone() == ("training", False)
        assert summary(db, ActivityFilter(include_tags=("Kopce", "Maratón")))["activity_count"] == 1
    damaged = tmp_path / "damaged.zip"
    with zipfile.ZipFile(archive) as original, zipfile.ZipFile(damaged, "w") as replacement:
        for name in original.namelist():
            replacement.writestr(name, b"invalid GPS" if name == "activities/1.gpx" else original.read(name))
    assert import_source(damaged, db_path)["gps_errors"] == 1
    with connect(db_path) as db:
        assert db.execute("SELECT has_gps,gps_status FROM activities WHERE id=?", [aid]).fetchone() == (True, "imported")
    import shutil
    restored = tmp_path / "restored.duckdb"
    shutil.copyfile(db_path, restored)
    with connect(restored) as db:
        assert db.execute("SELECT purpose FROM effective_activities WHERE id=?", [aid]).fetchone()[0] == "training"
        assert summary(db, ActivityFilter())["distance_km"] == 517
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("SPORT_DATABASE", str(db_path))
    app = AppTest.from_file("app.py").run(timeout=20)
    assert not app.exception
    for page in ("Porovnanie rokov", "Heatmapa", "Aktivity", "Import", "Nastavenia"):
        app.sidebar.radio[0].set_value(page).run(timeout=20)
        assert not app.exception, (page, [x.message for x in app.exception])
        if page == "Heatmapa":
            assert next(item for item in app.checkbox if item.label == "Spojiť GPS body do trás").value


def test_segments_and_empty_filter():
    points = [(0, 48.1, 17.1, None, None), (0, 48.1, 17.1, None, None),
              (1, 49.1, 18.1, None, None)]
    assert len(cells(points)) >= 2
    from sport_analytics.analytics import filtered_sql
    sql, _ = filtered_sql(ActivityFilter(years=()))
    assert "FALSE" in sql


def test_activity_pagination_controls(tmp_path, monkeypatch):
    header = "Activity ID,Activity Name,Activity Type,Activity Date,Distance\n"
    rows = "".join(f"{i},Synthetic {i},Ride,2025-06-01,{i}\n" for i in range(1, 32))
    archive = tmp_path / "pages.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("activities.csv", header + rows)
    db_path = tmp_path / "pages.duckdb"
    assert import_source(archive, db_path)["new"] == 31

    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("SPORT_DATABASE", str(db_path))
    app = AppTest.from_file("app.py").run(timeout=20)
    app.sidebar.radio[0].set_value("Aktivity").run(timeout=20)
    assert not app.exception
    size = next(item for item in app.selectbox if item.label == "Záznamov na stránku")
    size.set_value(25).run(timeout=20)
    assert not app.exception
    assert next(item for item in app.selectbox if item.label == "Strana").value == 1
    assert len(app.dataframe[0].value) == 25

    next(item for item in app.button if item.label == "›|").click().run(timeout=20)
    assert not app.exception
    assert next(item for item in app.selectbox if item.label == "Strana").value == 2
    assert len(app.dataframe[0].value) == 6

    next(item for item in app.button if item.label == "<").click().run(timeout=20)
    assert next(item for item in app.selectbox if item.label == "Strana").value == 1
    next(item for item in app.button if item.label == "›").click().run(timeout=20)
    assert next(item for item in app.selectbox if item.label == "Strana").value == 2

    next(item for item in app.button if item.label == "|<").click().run(timeout=20)
    assert not app.exception
    assert next(item for item in app.selectbox if item.label == "Strana").value == 1
    next(item for item in app.button if item.label == "›|").click().run(timeout=20)
    next(item for item in app.selectbox if item.label == "Záznamov na stránku").set_value(50).run(timeout=20)
    assert not app.exception
    assert next(item for item in app.selectbox if item.label == "Strana").value == 1
    assert len(app.dataframe[0].value) == 31


def test_corrupt_gps_keeps_csv_and_zip_traversal_is_rejected(tmp_path):
    archive = tmp_path / "broken.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("activities.csv", "Activity ID,Activity Name,Activity Type,Activity Date,Distance,Filename\n1,Broken,Ride,2025-01-01,3,activities/1.gpx\n")
        z.writestr("activities/1.gpx", "not XML")
    db_path = tmp_path / "broken.duckdb"
    report = import_source(archive, db_path)
    assert report["gps_errors"] == 1
    with connect(db_path) as db:
        assert db.execute("SELECT gps_status,distance_m FROM activities").fetchone() == ("error", 3000)
    unsafe = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(unsafe, "w") as z:
        z.writestr("../outside.gpx", "content")
    import pytest
    with pytest.raises(ValueError, match="Unsafe"):
        inspect(unsafe)


def test_csv_duplicate_columns_and_units():
    from sport_analytics.importer import csv_data, distance_m
    raw = '\ufeffActivity ID,Distance,Distance,Activity Name\n1,2,3,"Quoted, name"\n'.encode()
    headers, mapping, rows = csv_data(raw)
    assert headers[1:3] == ["Distance", "Distance"]
    assert mapping["distance"] is None
    assert rows[0][3] == "Quoted, name"
    assert csv_data(raw, {"distance": 2})[1]["distance"] == 2
    assert distance_m("3", "km") == 3000
    assert distance_m("3", "m") == 3


def test_tcx_segments_and_gzip(tmp_path):
    import gzip
    from sport_analytics.importer import gps_points, Source
    tcx = b'''<TrainingCenterDatabase><Activities><Activity><Lap><Track>
    <Trackpoint><Position><LatitudeDegrees>48.1</LatitudeDegrees><LongitudeDegrees>17.1</LongitudeDegrees></Position></Trackpoint>
    </Track><Track><Trackpoint><Position><LatitudeDegrees>49.1</LatitudeDegrees><LongitudeDegrees>18.1</LongitudeDegrees></Position></Trackpoint></Track>
    </Lap></Activity></Activities></TrainingCenterDatabase>'''
    assert [p[0] for p in gps_points(tcx, "tcx")] == [0, 1]
    path = tmp_path / "test.tcx.gz"
    path.write_bytes(gzip.compress(tcx))
    source = Source(path)
    try:
        assert source.read(path.name) == tcx
    finally:
        source.close()


def test_fit_semicircles_with_mock(monkeypatch):
    import sport_analytics.importer as importer
    from datetime import datetime, timezone

    class Frame:
        name = "record"

        def __init__(self, values):
            self.values = values

        def get_value(self, key, fallback=None):
            return self.values.get(key, fallback)

    class Reader:
        def __init__(self, stream):
            pass

        def __enter__(self):
            return [Frame({"position_lat": 2**30, "position_long": 2**29,
                           "timestamp": datetime(2025, 1, 1, tzinfo=timezone.utc)})]

        def __exit__(self, *args):
            pass

    import sport_analytics.sensors as sensors
    monkeypatch.setattr(sensors.fitdecode, "FitReader", Reader)
    monkeypatch.setattr(sensors.fitdecode, "FitDataMessage", Frame)
    result = importer.gps_points(b"synthetic", "fit")
    assert result[0][1:3] == (90, 45)


def test_sensor_import_and_reimport(tmp_path, monkeypatch):
    import json
    import sport_analytics.importer as importer
    from sport_analytics.analytics import sensor_metrics, sensor_records
    from sport_analytics.sensors import FitResult

    archive = tmp_path / "sensors.zip"
    csv = ("Activity ID,Activity Name,Activity Type,Activity Date,Distance,Average Watts,"
           "Average Heart Rate,Filename\n1,Synthetic,Ride,2025-01-01,10,200,120,activities/1.fit\n")
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("activities.csv", csv)
        z.writestr("activities/1.fit", b"synthetic FIT")
    parsed = FitResult([], [(0, None, 190, 125, 80, -2, 1, "[5,10]", "[3,4]")],
                       {"avg_power_w": 180, "max_power_w": 400, "radar_total_raw": 7})
    monkeypatch.setattr(importer, "parse_fit", lambda raw: parsed)
    db_path = tmp_path / "sensors.duckdb"
    assert import_source(archive, db_path).get("errors", 0) == 0
    with connect(db_path) as db:
        metrics = sensor_metrics(db, ActivityFilter())
        assert metrics.set_index("metric").loc["avg_power_w", "value"] == 200
        assert metrics.set_index("metric").loc["avg_power_w", "source"] == "csv"
        assert metrics.set_index("metric").loc["max_power_w", "value"] == 400
        aid = db.execute("SELECT id FROM activities").fetchone()[0]
        records = sensor_records(db, aid)
        assert records.iloc[0].temperature_c == -2
        assert json.loads(records.iloc[0].radar_ranges_raw) == [5, 10]
        assert db.execute("SELECT COUNT(*) FROM activity_sensor_records").fetchone()[0] == 1
    assert import_source(archive, db_path).get("new", 0) == 0
    with connect(db_path) as db:
        assert db.execute("SELECT COUNT(*) FROM activity_sensor_records").fetchone()[0] == 1
        db.execute("DELETE FROM activity_sensor_sources")
        db.execute("DELETE FROM activity_sensor_records")
    assert import_source(archive, db_path).get("errors", 0) == 0
    with connect(db_path) as db:
        assert db.execute("SELECT COUNT(*) FROM activity_sensor_records").fetchone()[0] == 1
    monkeypatch.setattr(importer, "parse_fit", lambda raw: (_ for _ in ()).throw(ValueError("bad FIT")))
    damaged = tmp_path / "damaged_sensors.zip"
    with zipfile.ZipFile(damaged, "w") as z:
        z.writestr("activities.csv", csv)
        z.writestr("activities/1.fit", b"damaged FIT")
    assert import_source(damaged, db_path)["gps_errors"] == 1
    with connect(db_path) as db:
        assert db.execute("SELECT COUNT(*) FROM activity_sensor_records").fetchone()[0] == 1
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("SPORT_DATABASE", str(db_path))
    app = AppTest.from_file("app.py").run(timeout=20)
    assert "Najvyššia hodnota" in app.dataframe[1].value.columns
    app.sidebar.radio[0].set_value("Senzory").run(timeout=20)
    assert not app.exception
    assert "Najvyššia hodnota" in app.dataframe[0].value.columns
    app.sidebar.radio[0].set_value("Aktivity").run(timeout=20)
    assert not app.exception


def test_maximum_sensor_activity_uses_raw_values_and_latest_tie():
    import pandas as pd

    from sport_analytics.analytics import maximum_sensor_activity

    measured = pd.DataFrame({
        "activity_id": ["older", "newer", "rounded", "other"],
        "metric": ["avg_power_w", "avg_power_w", "avg_power_w", "max_power_w"],
        "value": [200.004, 200.004, 200.003, 400],
        "local_start_date": pd.to_datetime(["2024-01-01", "2025-01-01", "2026-01-01", "2024-01-01"]),
    })

    assert maximum_sensor_activity(measured, "avg_power_w").activity_id == "newer"
    assert maximum_sensor_activity(measured, "missing") is None


def test_schema_upgrade_from_version_one(tmp_path):
    import duckdb
    from sport_analytics.db import MIGRATION
    path = tmp_path / "legacy.duckdb"
    old = duckdb.connect(str(path))
    old.execute(MIGRATION)
    old.execute("INSERT INTO schema_migrations VALUES (1)")
    old.close()
    with connect(path) as upgraded:
        assert upgraded.execute("SELECT version FROM schema_migrations ORDER BY version").fetchall() == [(1,), (2,)]
        assert upgraded.execute("SELECT COUNT(*) FROM activity_sensor_records").fetchone()[0] == 0


def test_fit_record_session_fields_with_mock(monkeypatch):
    import sport_analytics.sensors as sensors
    from datetime import datetime, timezone

    class Frame:
        def __init__(self, name, values):
            self.name = name
            self.values = values

        def get_value(self, key, fallback=None):
            return self.values.get(key, fallback)

    class Reader:
        def __init__(self, stream):
            pass

        def __enter__(self):
            return [Frame("record", {"timestamp": datetime(2025, 1, 1, tzinfo=timezone.utc),
                                      "power": 220, "heart_rate": 130, "cadence": 85,
                                      "temperature": -3, "radar_current": 2,
                                      "radar_ranges": (10, 20), "radar_speeds": (3, 5)}),
                    Frame("session", {"avg_power": 200, "normalized_power": 210,
                                       "radar_total": 8})]

        def __exit__(self, *args):
            pass

    monkeypatch.setattr(sensors.fitdecode, "FitReader", Reader)
    monkeypatch.setattr(sensors.fitdecode, "FitDataMessage", Frame)
    result = sensors.parse_fit(b"synthetic")
    assert result.gps == []
    assert result.sensors[0][2:7] == (220, 130, 85, -3, 2)
    assert result.summaries == {"avg_power_w": 200, "normalized_power_w": 210,
                                "radar_total_raw": 8}


def test_observed_csv_profile():
    from sport_analytics.importer import csv_data, csv_distance_unit
    from sport_analytics.sensors import observed_export
    headers = [f"Unused {i}" for i in range(104)]
    for position, title in {0: "Activity ID", 3: "Activity Type", 5: "Elapsed Time",
                            6: "Distance", 9: "Commute", 11: "Activity Gear",
                            17: "Distance", 50: "Commute"}.items():
        headers[position] = title
    assert observed_export(headers)
    _, mapping, _ = csv_data((",".join(headers) + "\n").encode())
    assert (mapping["sport"], mapping["distance"], mapping["elapsed"],
            mapping["commute"], mapping["gear"]) == (3, 17, 5, 9, 11)
    assert csv_distance_unit(headers, "auto") == "m"
