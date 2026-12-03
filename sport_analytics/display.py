"""Slovak presentation formats for tables and summary values."""

import json

import pandas as pd


def format_number(value, decimals=2):
    if pd.isna(value):
        return "—"
    formatted = f"{float(value):,.{decimals}f}".replace(",", " ").replace(".", ",")
    if formatted == "-0,00":
        return "0"
    return formatted[:-3] if decimals == 2 and formatted.endswith(",00") else formatted


def format_duration(seconds):
    if pd.isna(seconds):
        return "—"
    total = round(float(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def format_hours(hours):
    return format_duration(hours * 3600) if pd.notna(hours) else "—"


def parse_duration(value):
    if not value.strip():
        return None
    parts = value.split(":")
    if (len(parts) != 3 or len(parts[0]) < 2 or len(parts[1]) != 2
            or len(parts[2]) != 2 or not all(part.isdecimal() for part in parts)):
        raise ValueError("Čas musí mať formát HH:MM:SS")
    hours, minutes, seconds = map(int, parts)
    if minutes > 59 or seconds > 59:
        raise ValueError("Minúty a sekundy musia byť od 00 do 59")
    return hours * 3600 + minutes * 60 + seconds


def format_date(value):
    if pd.isna(value):
        return "—"
    return pd.Timestamp(value).strftime("%d.%m.%Y")


def format_datetime(value):
    if pd.isna(value):
        return "—"
    return pd.Timestamp(value).strftime("%d.%m.%Y %H:%M:%S")


def format_table(frame, labels, date_columns=(), datetime_columns=(),
                 whole_columns=(), duration_hours_columns=()):
    display = frame.rename(columns=labels)
    formatters = {}
    for source in frame.columns:
        target = labels.get(source, source)
        if source in date_columns:
            formatters[target] = format_date
        elif source in datetime_columns:
            formatters[target] = format_datetime
        elif source in duration_hours_columns:
            formatters[target] = format_hours
        elif source in whole_columns:
            formatters[target] = lambda value: str(int(value)) if pd.notna(value) else "—"
        elif pd.api.types.is_numeric_dtype(frame[source]) and not pd.api.types.is_bool_dtype(frame[source]):
            formatters[target] = format_number
    return display.style.format(formatters, na_rep="—")


def import_report(raw):
    if not raw:
        return "—"
    try:
        report = json.loads(raw)
    except (TypeError, ValueError):
        return "—"
    parts = []
    for key, label in (("csv_rows", "Aktivity v CSV"), ("new", "Nové"),
                       ("updated", "Aktualizované"), ("errors", "Chyby")):
        if key in report:
            parts.append(f"{label}: {format_number(report[key], 0)}")
    return "; ".join(parts) or "—"
