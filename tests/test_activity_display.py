from datetime import date

import pandas as pd

from sport_analytics.activity_display import activity_list, activity_row_style


def test_activity_list_formatting_and_row_colors():
    activities = pd.DataFrame([
        {"name": "Pretek", "local_start_date": date(2026, 12, 3), "sport_type": "Ride",
         "distance_m": 42195, "moving_time_s": 7505, "is_race": True,
         "is_commute": True, "gps_status": "imported"},
        {"name": "Cesta", "local_start_date": date(2026, 1, 8), "sport_type": "Ride",
         "distance_m": 5040, "moving_time_s": 3599, "is_race": False,
         "is_commute": True, "gps_status": "missing"},
        {"name": "Bez údajov", "local_start_date": None, "sport_type": "Walk",
         "distance_m": None, "moving_time_s": None, "is_race": None,
         "is_commute": None, "gps_status": "error"},
    ])

    display = activity_list(activities)
    assert list(display) == ["Názov", "Dátum", "Šport", "Vzdialenosť (km)",
                            "Čas v pohybe (HH:MM:SS)"]
    assert display.iloc[0].tolist() == ["Pretek", "03.12.2026", "Ride", "42,20", "02:05:05"]
    assert display.iloc[1].tolist() == ["Cesta ⚠️", "08.01.2026", "Ride", "5,04", "00:59:59"]
    assert display.iloc[2].tolist() == ["Bez údajov", "", "Walk", "", ""]
    assert "#6e2929" in activity_row_style(display.iloc[0], activities)[0]
    assert "#42454d" in activity_row_style(display.iloc[1], activities)[0]
    assert activity_row_style(display.iloc[2], activities) == [""] * 5
