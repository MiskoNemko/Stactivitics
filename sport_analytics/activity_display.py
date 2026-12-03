"""Presentation of the read-only activity list."""

import pandas as pd

from .display import format_date, format_duration, format_number


def activity_list(table):
    display = pd.DataFrame(index=table.index)
    display["Názov"] = table.apply(
        lambda row: (row["name"] if isinstance(row["name"], str) else "")
        + (" ⚠️" if row["gps_status"] == "missing" else ""), axis=1)
    display["Dátum"] = table["local_start_date"].map(
        lambda value: format_date(value) if pd.notna(value) else "")
    display["Šport"] = table["sport_type"].fillna("")
    display["Vzdialenosť (km)"] = table["distance_m"].map(
        lambda value: format_number(value / 1000) if pd.notna(value) else "")
    display["Čas v pohybe (HH:MM:SS)"] = table["moving_time_s"].map(
        lambda value: format_duration(value) if pd.notna(value) else "")
    return display


def activity_row_style(row, table):
    source = table.loc[row.name]
    color = "#6e2929" if pd.notna(source["is_race"]) and bool(source["is_race"]) else (
        "#42454d" if pd.notna(source["is_commute"]) and bool(source["is_commute"]) else None)
    return [f"background-color: {color}" if color else "" for _ in row]
