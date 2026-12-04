"""Slovak labels and hover values for Plotly charts."""

import pandas as pd
import plotly.express as px

from .display import format_date, format_datetime, format_number


MONTH_NAMES = ("január", "február", "marec", "apríl", "máj", "jún",
               "júl", "august", "september", "október", "november", "december")


def annual_distance_chart(annual):
    shown = annual.assign(hover_km=annual.distance_km.map(format_number))
    chart = px.bar(shown, x="year", y="distance_km", custom_data=["hover_km"],
                   title="Ročné kilometre",
                   labels={"year": "Rok", "distance_km": "Vzdialenosť (km)"})
    chart.update_traces(hovertemplate="Rok: %{x}<br>Vzdialenosť: %{customdata[0]} km<extra></extra>")
    chart.update_xaxes(dtick=1, tickformat="d")
    return chart


def monthly_distance_chart(months):
    shown = months.assign(hover_year=months.year.astype(str),
                          hover_month=months.month.map(lambda value: MONTH_NAMES[int(value) - 1]),
                          hover_km=months.distance_km.map(format_number))
    chart = px.bar(shown, x="month", y="distance_km", color="hover_year",
                   custom_data=["hover_year", "hover_month", "hover_km"],
                   barmode="group", title="Mesačné kilometre",
                   labels={"month": "Mesiac", "distance_km": "Vzdialenosť (km)",
                           "hover_year": "Rok"})
    chart.update_traces(hovertemplate="Rok: %{customdata[0]}<br>Mesiac: %{customdata[1]}"
                      "<br>Vzdialenosť: %{customdata[2]} km<extra></extra>")
    chart.update_xaxes(dtick=1)
    return chart


def sensor_activity_chart(selected, label, unit):
    shown = selected.assign(hover_date=selected.local_start_date.map(format_date),
                            hover_value=selected.value.map(format_number),
                            hover_source=selected.source.map(
                                lambda value: {"csv": "Strava CSV", "fit": "FIT"}.get(value, value or "—")))
    chart = px.scatter(shown, x="local_start_date", y="value", color="sport_group",
                       custom_data=["hover_date", "hover_value", "hover_source"],
                       title=label,
                       labels={"local_start_date": "Dátum", "value": f"{label} ({unit})",
                               "sport_group": "Skupina športu"})
    chart.update_traces(hovertemplate=f"Dátum: %{{customdata[0]}}<br>{label}: "
                        f"%{{customdata[1]}} {unit}<br>Skupina športu: "
                        "%{fullData.name}<br>Zdroj: %{customdata[2]}<extra></extra>")
    chart.update_xaxes(tickformat="%d.%m.%Y")
    return chart


def sensor_year_chart(annual_sensor, unit):
    shown = annual_sensor.assign(hover_year=annual_sensor.rok.map(
        lambda value: str(int(value)) if pd.notna(value) else "—"),
        hover_average=annual_sensor.priemer.map(format_number),
        hover_count=annual_sensor.aktivity.map(lambda value: format_number(value, 0)))
    chart = px.line(shown, x="rok", y="priemer", markers=True,
                    custom_data=["hover_year", "hover_average", "hover_count"],
                    title="Priemer dostupných aktivít podľa roku",
                    labels={"rok": "Rok", "priemer": f"Priemer ({unit})"})
    chart.update_traces(hovertemplate="Rok: %{customdata[0]}<br>Priemer: "
                        f"%{{customdata[1]}} {unit}<br>Aktivity: "
                        "%{customdata[2]}<extra></extra>")
    chart.update_xaxes(dtick=1, tickformat="d")
    return chart


def sensor_record_chart(subset, x_axis, column, label, unit):
    shown = subset.assign(hover_x=subset[x_axis].map(
        format_datetime if x_axis == "timestamp_utc" else lambda value: format_number(value, 0)),
        hover_value=subset[column].map(format_number))
    x_label = "Čas (UTC)" if x_axis == "timestamp_utc" else "Číslo záznamu"
    chart = px.line(shown, x=x_axis, y=column, custom_data=["hover_x", "hover_value"],
                    title=f"{label} ({unit})", labels={x_axis: x_label, column: f"{label} ({unit})"})
    suffix = f" {unit}" if unit != "surová hodnota" else ""
    chart.update_traces(hovertemplate=f"{x_label}: %{{customdata[0]}}<br>{label}: "
                        f"%{{customdata[1]}}{suffix}<extra></extra>")
    if x_axis == "timestamp_utc":
        chart.update_xaxes(tickformat="%d.%m.%Y %H:%M:%S")
    return chart


def radar_readings_chart(readings, label, unit):
    shown = readings.assign(hover_record=readings.record_index.map(
        lambda value: format_number(value, 0)),
        hover_value=readings.hodnota.map(format_number),
        poradie=readings.poradie.astype(str))
    chart = px.scatter(shown, x="record_index", y="hodnota", color="poradie",
                       custom_data=["hover_record", "hover_value", "poradie"],
                       title=f"{label} ({unit})",
                       labels={"record_index": "Číslo záznamu", "hodnota": f"{label} ({unit})",
                               "poradie": "Pozícia v poli"})
    chart.update_traces(hovertemplate="Číslo záznamu: %{customdata[0]}<br>"
                        f"{label}: %{{customdata[1]}} {unit}<br>"
                        "Pozícia v poli: %{customdata[2]}<extra></extra>")
    return chart
