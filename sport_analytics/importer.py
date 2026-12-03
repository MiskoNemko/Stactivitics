"""Bounded local import. Source files are read, never modified."""

import csv
import gzip
import hashlib
import io
import json
import uuid
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from zoneinfo import ZoneInfo

import gpxpy
import h3
import pyarrow as pa
from defusedxml import ElementTree as ET

from .config import settings
from .db import connect
from .sensors import METRICS, csv_metrics, observed_export, parse_fit


FORMATS = (".fit", ".gpx", ".tcx")
SPORTS = {
    "ride": "Cycling", "road ride": "Cycling", "mountain bike ride": "Cycling",
    "gravel ride": "Cycling", "e-bike ride": "Cycling", "virtual ride": "Cycling",
    "run": "Running", "trail run": "Running", "virtual run": "Running",
    "walk": "Walking", "hike": "Hiking", "swim": "Swimming",
    "alpine ski": "Winter Sports", "nordic ski": "Winter Sports",
    "backcountry ski": "Winter Sports", "snowboard": "Winter Sports",
}
FIELDS = {
    "id": ("Activity ID",), "name": ("Activity Name", "Name"),
    "sport": ("Activity Type", "Sport Type", "Type"),
    "date": ("Activity Date", "Start Date", "Date"),
    "distance": ("Distance",), "moving": ("Moving Time",),
    "elapsed": ("Elapsed Time",), "elevation": ("Elevation Gain",),
    "commute": ("Commute",), "race": ("Race",),
    "workout": ("Workout Type",), "gear": ("Gear", "Gear Name"),
    "filename": ("Filename", "File Name"),
}


def kind(name):
    lower = name.lower()
    if lower.endswith(".gz"):
        lower = lower[:-3]
    return next((x[1:] for x in FORMATS if lower.endswith(x)), None)


def safe_name(name):
    p = PurePosixPath(name.replace("\\", "/"))
    return not (p.is_absolute() or ".." in p.parts or ":" in p.parts[0])


class Source:
    def __init__(self, path):
        self.path = Path(path).expanduser().resolve()
        self.cfg = settings()
        self.archive = None
        if self.path.is_file() and zipfile.is_zipfile(self.path):
            self.archive = zipfile.ZipFile(self.path)
            infos = self.archive.infolist()
            if len(infos) > self.cfg["max_zip_members"]:
                raise ValueError("ZIP has too many members")
            self.members = {}
            for item in infos:
                if not safe_name(item.filename) or ((item.external_attr >> 16) & 0o170000) == 0o120000:
                    raise ValueError("Unsafe ZIP member")
                if item.file_size > self.limit:
                    raise ValueError("ZIP member exceeds size limit")
                if not item.is_dir():
                    self.members[item.filename] = item
        elif self.path.is_dir():
            self.members = {str(p.relative_to(self.path)).replace("\\", "/"): p
                            for p in self.path.rglob("*") if p.is_file()}
        elif self.path.is_file():
            self.members = {self.path.name: self.path}
        else:
            raise FileNotFoundError(self.path)

    @property
    def limit(self):
        return int(self.cfg["max_file_mb"]) * 1024 * 1024

    def read(self, name):
        if name not in self.members:
            raise FileNotFoundError(name)
        if self.archive:
            with self.archive.open(self.members[name]) as f:
                raw = f.read(self.limit + 1)
        else:
            path = self.members[name]
            if path.stat().st_size > self.limit:
                raise ValueError("File exceeds size limit")
            raw = path.read_bytes()
        if len(raw) > self.limit:
            raise ValueError("File exceeds size limit")
        if name.lower().endswith(".gz"):
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
                raw = f.read(self.limit + 1)
        if len(raw) > self.limit:
            raise ValueError("Decompressed file exceeds size limit")
        return raw

    def close(self):
        if self.archive:
            self.archive.close()


def csv_data(raw, overrides=None):
    stream = io.StringIO(raw.decode("utf-8-sig"), newline="")
    reader = csv.reader(stream)
    headers = next(reader, [])
    positions = {}
    for field, aliases in FIELDS.items():
        matches = [i for i, h in enumerate(headers) if h.strip().casefold()
                   in {a.casefold() for a in aliases}]
        positions[field] = matches[0] if len(matches) == 1 else None
    if observed_export(headers):
        positions.update(sport=3, elapsed=5, distance=17, commute=9, gear=11)
    for field, chosen in (overrides or {}).items():
        if field not in FIELDS:
            raise ValueError(f"Unknown CSV field mapping: {field}")
        if isinstance(chosen, int) and 0 <= chosen < len(headers):
            positions[field] = chosen
        elif isinstance(chosen, str) and headers.count(chosen) == 1:
            positions[field] = headers.index(chosen)
        else:
            raise ValueError(f"Invalid or ambiguous CSV column mapping: {field}")
    rows = [row for row in reader if any(x.strip() for x in row)]
    return headers, positions, rows


def inspect(source):
    src = Source(source)
    try:
        names = list(src.members)
        csv_name = next((n for n in names if PurePosixPath(n).name.lower() == "activities.csv"), None)
        result = {"members": len(names), "formats": dict(Counter(kind(n) for n in names if kind(n))),
                  "bytes": sum(x.file_size if src.archive else x.stat().st_size
                               for x in src.members.values()), "csv_rows": 0,
                  "headers": [], "mapping": {}, "ambiguous": [], "missing_files": 0}
        if csv_name:
            headers, positions, rows = csv_data(src.read(csv_name), src.cfg["csv_columns"])
            result["csv_rows"] = len(rows)
            result["headers"] = [{"position": i, "name": h} for i, h in enumerate(headers)]
            result["mapping"] = positions
            result["distance_unit"] = csv_distance_unit(headers, src.cfg["csv_distance_unit"])
            result["ambiguous"] = [f for f, aliases in FIELDS.items() if positions[f] is None
                                   and sum(h.strip().casefold() in {a.casefold() for a in aliases}
                                           for h in headers) > 1]
            ix = positions["filename"]
            if ix is not None:
                result["missing_files"] = sum(1 for r in rows if len(r) > ix and r[ix]
                                              and r[ix].replace("\\", "/") not in src.members)
        return result
    finally:
        src.close()


def number(value):
    try:
        v = float(value.replace(",", ".")) if value and value.strip() else None
        return v if v is None or v >= 0 else None
    except ValueError:
        return None


def distance_m(value, unit):
    factors = {"m": 1, "km": 1000, "mi": 1609.344}
    if unit not in factors:
        raise ValueError("csv_distance_unit must be m, km or mi")
    amount = number(value)
    return amount * factors[unit] if amount is not None else None


def csv_distance_unit(headers, configured):
    return ("m" if observed_export(headers) else "km") if configured == "auto" else configured


def boolean(value):
    return {"true": True, "1": True, "yes": True, "false": False,
            "0": False, "no": False}.get((value or "").strip().casefold())


def date_value(value, tz):
    if not value:
        return None, None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        dt = None
        for pattern in ("%b %d, %Y, %I:%M:%S %p", "%Y-%m-%d %H:%M:%S", "%d.%m.%Y %H:%M:%S"):
            try:
                dt = datetime.strptime(value, pattern)
                break
            except ValueError:
                pass
        if dt is None:
            return None, None
    local = dt.replace(tzinfo=ZoneInfo(tz)) if dt.tzinfo is None else dt.astimezone(ZoneInfo(tz))
    return local.astimezone(timezone.utc), local.date()


def gps_points(raw, fmt):
    points = []
    if fmt in ("gpx", "tcx") and (b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper()):
        raise ValueError("DTD and entities are forbidden")
    if fmt == "gpx":
        doc = gpxpy.parse(raw.decode("utf-8-sig"))
        segments = [seg.points for track in doc.tracks for seg in track.segments]
        segments += [route.points for route in doc.routes]
        for sid, segment in enumerate(segments):
            for p in segment:
                points.append((sid, p.latitude, p.longitude, p.elevation, p.time))
    elif fmt == "tcx":
        root = ET.fromstring(raw)
        tracks = root.findall(".//{*}Track")
        for sid, track in enumerate(tracks):
            for p in track.findall("{*}Trackpoint"):
                lat = p.findtext("{*}Position/{*}LatitudeDegrees")
                lon = p.findtext("{*}Position/{*}LongitudeDegrees")
                if lat and lon:
                    stamp = p.findtext("{*}Time")
                    points.append((sid, float(lat), float(lon),
                                   number(p.findtext("{*}AltitudeMeters")),
                                   datetime.fromisoformat(stamp.replace("Z", "+00:00")) if stamp else None))
    elif fmt == "fit":
        points = parse_fit(raw).gps
    clean = []
    for sid, lat, lon, alt, stamp in points:
        if lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180:
            clean.append((sid, float(lat), float(lon), alt, stamp))
    return clean


def cells(points, resolution=10):
    by_segment = {}
    for sid, lat, lon, _, stamp in points:
        by_segment.setdefault(sid, []).append((lat, lon, stamp))
    result = set()
    for segment in by_segment.values():
        previous = None
        for lat, lon, stamp in segment:
            result.add(h3.latlng_to_cell(lat, lon, resolution))
            if previous:
                a, b, old_time = previous
                km = h3.great_circle_distance((a, b), (lat, lon), unit="km")
                seconds = (stamp - old_time).total_seconds() if stamp and old_time else None
                if km <= 1 and (seconds is None or seconds <= 300) and (seconds is None or seconds <= 0 or km / (seconds / 3600) <= 150):
                    for step in range(1, min(int(km * 1000 / 20), 1000)):
                        fraction = step / max(1, int(km * 1000 / 20))
                        result.add(h3.latlng_to_cell(a + (lat-a)*fraction,
                                                      b + (lon-b)*fraction, resolution))
            previous = (lat, lon, stamp)
    return result


def _value(row, positions, field):
    ix = positions[field]
    return row[ix].strip() if ix is not None and ix < len(row) else ""


def import_source(source, db_path=None, progress=None):
    src = Source(source)
    report = Counter()
    errors = []
    try:
        names = list(src.members)
        csv_name = next((n for n in names if PurePosixPath(n).name.lower() == "activities.csv"), None)
        if csv_name:
            headers, positions, rows = csv_data(src.read(csv_name), src.cfg["csv_columns"])
            if positions["id"] is None:
                raise ValueError("CSV requires unambiguous Activity ID column")
            report["csv_rows"] = len(rows)
            entries = [(row, _value(row, positions, "filename")) for row in rows]
            distance_unit = csv_distance_unit(headers, src.cfg["csv_distance_unit"])
        else:
            positions = None
            entries = [(None, name) for name in names if kind(name)]
            distance_unit = None
        report["supported_files"] = sum(bool(kind(n)) for n in names)
        run_id = str(uuid.uuid4())
        with connect(db_path) as con:
            con.execute("INSERT INTO import_runs(id,started_at,source,status) VALUES (?,current_timestamp,?,'running')",
                        [run_id, str(src.path)])
            for index, (row, filename) in enumerate(entries):
                try:
                    fmt = kind(filename) if filename else None
                    raw = src.read(filename) if fmt and filename in src.members else None
                    digest = hashlib.sha256(raw).hexdigest() if raw else None
                    external = _value(row, positions, "id") if row is not None else None
                    existing = con.execute("SELECT id,strava_activity_id,canonical_hash FROM activities WHERE strava_activity_id=? OR canonical_hash=?",
                                           [external or "", digest or ""]).fetchall()
                    ids = {x[0] for x in existing}
                    if len(ids) > 1 or (existing and external and any(x[1] not in (None, external) for x in existing)):
                        report["conflicts"] += 1
                        continue
                    aid = next(iter(ids)) if ids else str(uuid.uuid4())
                    sport = _value(row, positions, "sport") if row is not None else "Unknown"
                    commute = boolean(_value(row, positions, "commute")) if row is not None else None
                    race = boolean(_value(row, positions, "race")) if row is not None else None
                    workout = _value(row, positions, "workout") if row is not None else ""
                    purpose = "race" if race else "commute" if commute else "regular" if row else "unknown"
                    dt, local = date_value(_value(row, positions, "date"), src.cfg["timezone"]) if row else (None, None)
                    if sport.casefold() not in SPORTS:
                        report["unknown_sports"] += 1
                    virtual = sport.casefold().startswith("virtual")
                    gps_error = None
                    fit_result = None
                    try:
                        fit_result = parse_fit(raw) if raw and fmt == "fit" else None
                        points = ([] if virtual else fit_result.gps) if fit_result else (
                            gps_points(raw, fmt) if raw and not virtual else [])
                    except Exception as exc:
                        points = []
                        gps_error = str(exc)[:200]
                        report["gps_errors"] += 1
                        errors.append({"item": index + 1, "error": "GPS: " + gps_error})
                    status = "virtual" if virtual else "imported" if points else "missing" if not raw else "error"
                    metadata = {"csv_headers": headers if row else [], "csv_row": row if row else None,
                                "units": f"CSV Distance interpreted as {distance_unit}",
                                "gps_error": gps_error}
                    csv_values = csv_metrics(row, headers) if row else {}
                    con.execute("BEGIN TRANSACTION")
                    if ids:
                        report["updated"] += 1
                        if row:
                            con.execute("""UPDATE activities SET strava_activity_id=?,name=?,sport_type_raw=?,
                             sport_type=?,sport_group=?,start_time_utc=?,local_start_date=?,start_timezone=?,
                             distance_m=?,moving_time_s=?,elapsed_time_s=?,elevation_gain_m=?,
                             is_commute_source=?,is_race_source=?,workout_type_raw=?,purpose_source=?,gear_name=?,
                             source_metadata=?,updated_at=current_timestamp WHERE id=?""",
                             [external, _value(row, positions, "name"), sport, sport,
                              SPORTS.get(sport.casefold(), "Other"), dt, local, src.cfg["timezone"],
                              distance_m(_value(row, positions, "distance"), distance_unit),
                              number(_value(row, positions, "moving")), number(_value(row, positions, "elapsed")),
                              number(_value(row, positions, "elevation")), commute, race, workout, purpose,
                              _value(row, positions, "gear"), json.dumps(metadata), aid])
                    else:
                        report["new"] += 1
                        con.execute("""INSERT INTO activities(id,strava_activity_id,name,sport_type_raw,sport_type,
                         sport_group,start_time_utc,local_start_date,start_timezone,distance_m,moving_time_s,
                         elapsed_time_s,elevation_gain_m,is_commute_source,is_race_source,workout_type_raw,
                         purpose_source,gear_name,source_metadata,canonical_hash) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                         [aid, external, _value(row, positions, "name") if row else Path(filename).stem,
                          sport, sport, SPORTS.get(sport.casefold(), "Other"), dt, local, src.cfg["timezone"],
                          distance_m(_value(row, positions, "distance"), distance_unit) if row else None,
                          number(_value(row, positions, "moving")) if row else None,
                          number(_value(row, positions, "elapsed")) if row else None,
                          number(_value(row, positions, "elevation")) if row else None,
                          commute, race, workout, purpose, _value(row, positions, "gear") if row else None,
                          json.dumps(metadata), digest])
                    if row:
                        con.execute("DELETE FROM activity_metrics WHERE activity_id=? AND source='csv'", [aid])
                        if csv_values:
                            con.executemany("INSERT INTO activity_metrics VALUES (?,?,?,?,?)",
                                            [(aid, metric, value, METRICS[metric][1], "csv")
                                             for metric, value in csv_values.items()])
                    if raw:
                        previous_hash = existing[0][2] if existing else None
                        if digest != previous_hash and not (gps_error and ids):
                            con.execute("DELETE FROM activity_points WHERE activity_id=?", [aid])
                            con.execute("DELETE FROM activity_heatmap_cells WHERE activity_id=?", [aid])
                            if points:
                                counters = Counter()
                                batches = []
                                for sid, lat, lon, alt, stamp in points:
                                    batches.append((aid, sid, counters[sid], stamp, lat, lon, alt))
                                    counters[sid] += 1
                                columns = ("activity_id", "segment_id", "point_index", "timestamp_utc",
                                           "latitude", "longitude", "altitude_m")
                                con.register("gps_batch", pa.table({column: [record[i] for record in batches]
                                                                     for i, column in enumerate(columns)}))
                                try:
                                    con.execute("INSERT INTO activity_points SELECT * FROM gps_batch")
                                finally:
                                    con.unregister("gps_batch")
                                con.executemany("INSERT INTO activity_heatmap_cells VALUES (?,?,?,1)",
                                                [(aid, res, cell) for res in (8, 10)
                                                 for cell in cells(points, res)])
                            con.execute("UPDATE activities SET canonical_hash=?,has_gps=?,gps_status=? WHERE id=?",
                                        [digest, bool(points), status, aid])
                        if fit_result:
                            sensor_source = con.execute(
                                "SELECT sha256 FROM activity_sensor_sources WHERE activity_id=?", [aid]
                            ).fetchone()
                            if not sensor_source or sensor_source[0] != digest:
                                con.execute("DELETE FROM activity_sensor_records WHERE activity_id=?", [aid])
                                con.execute("DELETE FROM activity_metrics WHERE activity_id=? AND source='fit_session'", [aid])
                                if fit_result.sensors:
                                    columns = ("record_index", "timestamp_utc", "power_w", "heart_rate_bpm",
                                               "cadence_rpm", "temperature_c", "radar_current_raw",
                                               "radar_ranges_raw", "radar_speeds_raw")
                                    data = {"activity_id": [aid] * len(fit_result.sensors)}
                                    data.update({column: [record[i] for record in fit_result.sensors]
                                                 for i, column in enumerate(columns)})
                                    con.register("sensor_batch", pa.table(data))
                                    try:
                                        con.execute("INSERT INTO activity_sensor_records SELECT * FROM sensor_batch")
                                    finally:
                                        con.unregister("sensor_batch")
                                if fit_result.summaries:
                                    con.executemany("INSERT INTO activity_metrics VALUES (?,?,?,?,?)",
                                                    [(aid, metric, value, METRICS[metric][1], "fit_session")
                                                     for metric, value in fit_result.summaries.items()])
                                con.execute("INSERT INTO activity_sensor_sources(activity_id,sha256,record_count) VALUES (?,?,?) ON CONFLICT(activity_id) DO UPDATE SET sha256=excluded.sha256,record_count=excluded.record_count,updated_at=now()",
                                            [aid, digest, len(fit_result.sensors)])
                        con.execute("INSERT INTO source_files VALUES (?,?,?,?,?,?) ON CONFLICT DO NOTHING",
                                    [aid, filename, fmt, digest, len(raw), status])
                    elif filename:
                        report["missing_files"] += 1
                    con.execute("COMMIT")
                    report["gps_routes"] += bool(points)
                    report["without_gps"] += not bool(points)
                    report["sensor_records"] += len(fit_result.sensors) if fit_result else 0
                    report["sensor_activities"] += bool(csv_values or (fit_result and fit_result.sensors))
                except Exception as exc:
                    try:
                        con.execute("ROLLBACK")
                    except Exception:
                        pass
                    report["errors"] += 1
                    errors.append({"item": index + 1, "error": str(exc)[:200]})
                if progress:
                    progress(index + 1, len(entries))
            result = dict(report)
            result["errors_detail"] = errors[:50]
            con.execute("UPDATE import_runs SET finished_at=current_timestamp,status=?,report=? WHERE id=?",
                        ["completed_with_errors" if errors else "completed", json.dumps(result), run_id])
        return result
    finally:
        src.close()
