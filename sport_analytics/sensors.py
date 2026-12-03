"""FIT sensor extraction; radar fields retain their source values and unknown units."""

import io
import json
import math
from dataclasses import dataclass

import fitdecode


METRICS = {
    "avg_power_w": ("Priemerný výkon", "W"),
    "max_power_w": ("Maximálny výkon", "W"),
    "weighted_avg_power_w": ("Vážený priemer výkonu (Strava)", "W"),
    "normalized_power_w": ("Normalized Power (FIT)", "W"),
    "avg_heart_rate_bpm": ("Priemerný tep", "bpm"),
    "max_heart_rate_bpm": ("Maximálny tep", "bpm"),
    "avg_cadence_rpm": ("Priemerná kadencia", "rpm"),
    "max_cadence_rpm": ("Maximálna kadencia", "rpm"),
    "avg_temperature_c": ("Priemerná teplota", "°C"),
    "max_temperature_c": ("Maximálna teplota", "°C"),
    "total_work_j": ("Celková práca", "J"),
    "training_load": ("Tréningová záťaž", "zdrojová hodnota"),
    "radar_total_raw": ("Radar total (zdrojová hodnota)", "bez overenej jednotky"),
}

CSV_METRICS = {
    "avg_power_w": "Average Watts",
    "max_power_w": "Max Watts",
    "weighted_avg_power_w": "Weighted Average Power",
    "avg_heart_rate_bpm": "Average Heart Rate",
    "max_heart_rate_bpm": "Max Heart Rate",
    "avg_cadence_rpm": "Average Cadence",
    "max_cadence_rpm": "Max Cadence",
    "avg_temperature_c": "Average Temperature",
    "max_temperature_c": "Max Temperature",
    "total_work_j": "Total Work",
    "training_load": "Training Load",
}

FIT_SESSION_METRICS = {
    "avg_power_w": "avg_power",
    "max_power_w": "max_power",
    "normalized_power_w": "normalized_power",
    "avg_heart_rate_bpm": "avg_heart_rate",
    "max_heart_rate_bpm": "max_heart_rate",
    "avg_cadence_rpm": "avg_cadence",
    "max_cadence_rpm": "max_cadence",
    "avg_temperature_c": "avg_temperature",
    "max_temperature_c": "max_temperature",
    "total_work_j": "total_work",
    "radar_total_raw": "radar_total",
}

OBSERVED_EXPORT_COLUMNS = {0: "Activity ID", 3: "Activity Type", 5: "Elapsed Time",
                           6: "Distance", 9: "Commute", 11: "Activity Gear",
                           17: "Distance", 50: "Commute"}


def observed_export(headers):
    return all(len(headers) > position and headers[position] == name
               for position, name in OBSERVED_EXPORT_COLUMNS.items())


def finite_number(value, allow_negative=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    result = float(value)
    return result if math.isfinite(result) and (allow_negative or result >= 0) else None


def raw_array(value):
    if not isinstance(value, (tuple, list)):
        return None
    clean = [finite_number(item, allow_negative=True) for item in value]
    return json.dumps(clean) if clean else None


def csv_metrics(row, headers):
    if row is None:
        return {}
    values = {}
    for metric, column in CSV_METRICS.items():
        positions = [i for i, title in enumerate(headers) if title.strip().casefold() == column.casefold()]
        if column == "Max Heart Rate" and observed_export(headers):
            positions = [30]
        if len(positions) != 1 or positions[0] >= len(row):
            continue
        try:
            value = float(row[positions[0]].strip().replace(",", "."))
        except ValueError:
            continue
        value = finite_number(value, allow_negative=metric.endswith("temperature_c"))
        if value is not None:
            values[metric] = value
    return values


@dataclass
class FitResult:
    gps: list
    sensors: list
    summaries: dict


def parse_fit(raw):
    gps, sensors, summaries = [], [], {}
    segment_id = 0
    last_gps_time = None
    record_index = 0
    with fitdecode.FitReader(io.BytesIO(raw)) as reader:
        for frame in reader:
            if not isinstance(frame, fitdecode.FitDataMessage):
                continue
            if frame.name == "session":
                for metric, field in FIT_SESSION_METRICS.items():
                    value = finite_number(frame.get_value(field, fallback=None),
                                          allow_negative=metric.endswith("temperature_c"))
                    if value is not None:
                        summaries[metric] = value
                continue
            if frame.name != "record":
                continue
            def get(field):
                return frame.get_value(field, fallback=None)
            stamp = get("timestamp")
            power = finite_number(get("power"))
            heart_rate = finite_number(get("heart_rate"))
            cadence = finite_number(get("cadence"))
            temperature = finite_number(get("temperature"), allow_negative=True)
            radar_current = finite_number(get("radar_current"))
            radar_ranges = raw_array(get("radar_ranges"))
            radar_speeds = raw_array(get("radar_speeds"))
            if any(value is not None for value in (power, heart_rate, cadence, temperature,
                                                   radar_current, radar_ranges, radar_speeds)):
                sensors.append((record_index, stamp, power, heart_rate, cadence, temperature,
                                radar_current, radar_ranges, radar_speeds))
            lat, lon = get("position_lat"), get("position_long")
            if lat is None or lon is None:
                segment_id += 1
            else:
                if isinstance(lat, int):
                    lat = lat * 180 / 2**31
                if isinstance(lon, int):
                    lon = lon * 180 / 2**31
                if (-90 <= lat <= 90 and -180 <= lon <= 180):
                    if last_gps_time and stamp and (stamp - last_gps_time).total_seconds() > 300:
                        segment_id += 1
                    gps.append((segment_id, float(lat), float(lon), get("altitude"), stamp))
                    last_gps_time = stamp
            record_index += 1
    return FitResult(gps, sensors, summaries)
