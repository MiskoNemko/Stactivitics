import pandas as pd

from sport_analytics.chart_display import (annual_distance_chart, monthly_distance_chart,
                                           radar_readings_chart, sensor_activity_chart,
                                           sensor_record_chart, sensor_year_chart)


def test_distance_chart_hovers_use_slovak_labels_and_numbers():
    annual = pd.DataFrame({"year": [2025], "distance_km": [12345.67]})
    yearly = annual_distance_chart(annual).data[0]
    assert yearly.customdata[0][0] == "12 345,67"
    assert "Rok:" in yearly.hovertemplate
    assert "Vzdialenosť:" in yearly.hovertemplate
    assert "distance_km" not in yearly.hovertemplate

    months = pd.DataFrame({"year": [2025], "month": [2], "distance_km": [1234.5]})
    monthly = monthly_distance_chart(months).data[0]
    assert monthly.customdata[0].tolist() == ["2025", "február", "1 234,50"]
    assert "Mesiac:" in monthly.hovertemplate


def test_sensor_chart_hovers_format_dates_values_and_sources():
    selected = pd.DataFrame({
        "local_start_date": pd.to_datetime(["2025-02-03"]),
        "value": [1234.5], "sport_group": ["Cycling"], "source": ["csv"],
    })
    activity = sensor_activity_chart(selected, "Priemerný výkon", "W").data[0]
    assert activity.customdata[0].tolist() == ["03.02.2025", "1 234,50", "Strava CSV"]
    assert "Skupina športu:" in activity.hovertemplate
    assert "source" not in activity.hovertemplate

    years = pd.DataFrame({"rok": [2025], "priemer": [1234.5], "aktivity": [1234]})
    trend = sensor_year_chart(years, "W").data[0]
    assert trend.customdata[0].tolist() == ["2025", "1 234,50", "1 234"]

    records = pd.DataFrame({"timestamp_utc": pd.to_datetime(["2025-02-03 04:05:06"]),
                            "record_index": [1234], "power_w": [234.5]})
    timed = sensor_record_chart(records, "timestamp_utc", "power_w", "Výkon", "W").data[0]
    indexed = sensor_record_chart(records, "record_index", "power_w", "Výkon", "W").data[0]
    assert timed.customdata[0].tolist() == ["03.02.2025 04:05:06", "234,50"]
    assert indexed.customdata[0].tolist() == ["1 234", "234,50"]
    assert "Čas (UTC):" in timed.hovertemplate

    readings = pd.DataFrame({"record_index": [1234], "hodnota": [32.5], "poradie": [2]})
    radar = radar_readings_chart(readings, "Vzdialenosť vozidla", "m").data[0]
    assert radar.customdata[0].tolist() == ["1 234", "32,50", "2"]
    assert "Pozícia v poli:" in radar.hovertemplate
