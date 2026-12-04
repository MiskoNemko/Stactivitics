from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import json

import h3
import pandas as pd
import pydeck as pdk
import streamlit as st
import streamlit.components.v1 as components

from sport_analytics.analytics import (ActivityFilter, activities, filtered_sql, heatmap,
                                       maximum_sensor_activity, monthly, paths, sensor_metrics, sensor_records,
                                       summary, yearly)
from sport_analytics.activity_display import activity_list, activity_row_style
from sport_analytics.chart_display import (annual_distance_chart, monthly_distance_chart,
                                           radar_readings_chart, sensor_activity_chart,
                                           sensor_record_chart, sensor_year_chart)
from sport_analytics.config import settings
from sport_analytics.db import connect
from sport_analytics.display import (format_date, format_hours, format_number, format_table,
                                     import_report, parse_duration)
from sport_analytics.importer import import_source, inspect
from sport_analytics.sensors import METRICS
from sport_analytics.year_comparison import cumulative_curves, comparison_html


st.set_page_config(page_title="Športová analytika", layout="wide")
st.title("Športová analytika")
page = st.sidebar.radio("Stránka", ["Prehľad", "Porovnanie rokov", "Heatmapa", "Senzory", "Aktivity", "Import", "Nastavenia"])

with connect() as db:
    options = db.execute("SELECT DISTINCT sport_group,sport_type FROM effective_activities").fetchall()
    years = [r[0] for r in db.execute("SELECT DISTINCT EXTRACT(YEAR FROM local_start_date)::INTEGER FROM activities WHERE local_start_date IS NOT NULL ORDER BY 1").fetchall()]
    tags = [r[0] for r in db.execute("SELECT name FROM tags ORDER BY name").fetchall()]
    if st.sidebar.button("Reset filtrov"):
        for key in list(st.session_state):
            if key.startswith("filter_"):
                del st.session_state[key]
        st.rerun()
    st.sidebar.subheader("Spoločné filtre")
    selected_years = st.sidebar.multiselect("Roky", years, default=years, key="filter_years")
    groups = sorted({x[0] for x in options if x[0]})
    types = sorted({x[1] for x in options if x[1]})
    selected_groups = st.sidebar.multiselect("Skupiny športov", groups, default=groups, key="filter_groups")
    selected_types = st.sidebar.multiselect("Športy", types, default=types, key="filter_types")
    purposes = [r[0] for r in db.execute("SELECT DISTINCT purpose FROM effective_activities ORDER BY 1").fetchall() if r[0]]
    selected_purposes = st.sidebar.multiselect("Účel", purposes, default=purposes, key="filter_purposes")
    commute = st.sidebar.selectbox("Commute", ["all", "only", "without"], key="filter_commute")
    race = st.sidebar.selectbox("Preteky", ["all", "only", "without"], key="filter_race")
    included = st.sidebar.multiselect("Zahrnúť tagy", tags, key="filter_include")
    excluded = st.sidebar.multiselect("Vylúčiť tagy", tags, key="filter_exclude")
    tag_match = st.sidebar.selectbox("Zhoda tagov", ["any", "all"], key="filter_tag_match")
    gear_options = [r[0] for r in db.execute("SELECT DISTINCT gear_name FROM activities WHERE gear_name IS NOT NULL AND gear_name<>'' ORDER BY 1").fetchall()]
    gear_enabled = st.sidebar.checkbox("Filtrovať výbavu", key="filter_gear_enabled")
    chosen_gear = st.sidebar.multiselect("Výbava", gear_options, key="filter_gear") if gear_enabled else []
    distance_enabled = st.sidebar.checkbox("Filtrovať vzdialenosť", key="filter_distance_enabled")
    min_km = st.sidebar.number_input("Min km", min_value=0.0, value=0.0, key="filter_min_km") if distance_enabled else None
    max_km = st.sidebar.number_input("Max km", min_value=0.0, value=100000.0, key="filter_max_km") if distance_enabled else None
    duration_enabled = st.sidebar.checkbox("Filtrovať čas", key="filter_duration_enabled")
    min_duration = st.sidebar.text_input("Minimálny čas (HH:MM:SS)", "00:00:00",
                                         key="filter_min_duration") if duration_enabled else ""
    max_duration = st.sidebar.text_input("Maximálny čas (HH:MM:SS)", "",
                                         key="filter_max_duration") if duration_enabled else ""
    try:
        min_seconds = parse_duration(min_duration)
        max_seconds = parse_duration(max_duration)
    except ValueError as exc:
        st.sidebar.error(str(exc))
        st.stop()
    elevation_enabled = st.sidebar.checkbox("Filtrovať stúpanie", key="filter_elevation_enabled")
    min_elevation = st.sidebar.number_input("Min metrov stúpania", min_value=0.0, value=0.0, key="filter_min_elevation") if elevation_enabled else None
    max_elevation = st.sidebar.number_input("Max metrov stúpania", min_value=0.0, value=100000.0, key="filter_max_elevation") if elevation_enabled else None
    search = st.sidebar.text_input("Hľadať názov", key="filter_text")
    f = ActivityFilter(years=tuple(selected_years), sport_groups=tuple(selected_groups),
                       sport_types=tuple(selected_types), purposes=tuple(selected_purposes),
                       commute=commute, race=race, include_tags=tuple(included),
                       exclude_tags=tuple(excluded), tag_match=tag_match, text=search,
                       gear=tuple(chosen_gear) if gear_enabled else None,
                       min_distance_m=min_km * 1000 if min_km is not None else None,
                       max_distance_m=max_km * 1000 if max_km is not None else None,
                       min_moving_time_s=min_seconds,
                       max_moving_time_s=max_seconds,
                       min_elevation_m=min_elevation, max_elevation_m=max_elevation)
    filtered, params = filtered_sql(f)
    count = db.execute(f"SELECT COUNT(*) FROM ({filtered})", params).fetchone()[0]
    total = db.execute("SELECT COUNT(*) FROM activities").fetchone()[0]
    st.caption(f"Aktívny výber: {format_number(count, 0)} z {format_number(total, 0)} aktivít. Neznáme hodnoty commute/pretekov zostávajú v režime „bez“ zahrnuté.")
    if count < total:
        st.info("Výsledky sú obmedzené filtrami vľavo. Ak chcete zobraziť všetky aktivity, kliknite na „Reset filtrov“.")

    if page == "Prehľad":
        stats = summary(db, f)
        cols = st.columns(4)
        for col, label, value, unit in zip(cols, ["Aktivity", "Vzdialenosť", "Čas v pohybe", "Stúpanie"],
                                           [stats["activity_count"], stats["distance_km"], stats["moving_hours"], stats["elevation_gain_m"]],
                                           ["", "km", "", "m"]):
            shown = format_hours(value) if label == "Čas v pohybe" else format_number(value)
            col.metric(label, f"{shown} {unit}".strip() if pd.notna(value) else "nedostupné")
        st.caption(f"Pokrytie: vzdialenosť {format_number(stats['distance_coverage'], 0)}/{format_number(count, 0)}, čas {format_number(stats['time_coverage'], 0)}/{format_number(count, 0)}, stúpanie {format_number(stats['elevation_coverage'], 0)}/{format_number(count, 0)}.")
        annual = yearly(db, f)
        if not annual.empty:
            st.plotly_chart(annual_distance_chart(annual), width="stretch")
            st.dataframe(format_table(annual, {"year": "Rok", "activity_count": "Aktivity",
                                               "distance_km": "Vzdialenosť (km)",
                                               "moving_hours": "Čas v pohybe (HH:MM:SS)",
                                               "elevation_gain_m": "Stúpanie (m)"},
                                      whole_columns=("year",),
                                      duration_hours_columns=("moving_hours",)),
                         hide_index=True, width="stretch")
        else:
            st.info("Zatiaľ tu nie sú aktivity. Otvorte Import a zadajte cestu k exportu.")
        sensor_overview = sensor_metrics(db, f)
        if not sensor_overview.empty:
            st.subheader("Senzorové metriky")
            featured = sensor_overview[sensor_overview.metric.isin(
                ("avg_power_w", "avg_heart_rate_bpm", "avg_cadence_rpm",
                 "avg_temperature_c", "radar_total_raw"))]
            if not featured.empty:
                overview = featured.groupby("metric", as_index=False).agg(
                    aktivity=("activity_id", "nunique"), priemer=("value", "mean"),
                    maximum=("value", "max"))
                overview["metrika"] = overview.metric.map(lambda name: METRICS[name][0])
                overview["jednotka"] = overview.metric.map(lambda name: METRICS[name][1])
                st.dataframe(format_table(overview[["metrika", "aktivity", "priemer", "maximum", "jednotka"]],
                                          {"metrika": "Metrika", "aktivity": "Aktivity s hodnotou",
                                           "priemer": "Priemer", "maximum": "Najvyššia hodnota",
                                           "jednotka": "Jednotka"}), hide_index=True, width="stretch")
                st.caption("Priemer a maximum sú zo súhrnov vybraných aktivít. Pri priemernom výkone maximum znamená najvyšší priemer aktivity. Výkon zo Strava CSV môže byť odhad.")

    elif page == "Porovnanie rokov":
        st.caption("Výber rokov tu prepisuje globálny filter rokov; ostatné filtre zostávajú spoločné.")
        compare = st.multiselect("Porovnávané roky", years, default=years[-2:])
        mode = st.radio("Obdobie", ["Celý rok", "YTD"], horizontal=True)
        today = datetime.now(ZoneInfo(settings()["timezone"])).date()
        reference = st.date_input("Referenčný dátum pre YTD", value=today,
                                  format="DD.MM.YYYY") if mode == "YTD" else None
        f.years = tuple(compare)
        annual = yearly(db, f)
        months = monthly(db, f)
        if reference:
            sql, par = filtered_sql(f)
            annual = db.execute(f"""SELECT EXTRACT(YEAR FROM local_start_date)::INTEGER AS "year",
              COUNT(*) activity_count,SUM(distance_m)/1000 distance_km,
              SUM(moving_time_s)/3600 moving_hours,SUM(elevation_gain_m) elevation_gain_m
              FROM ({sql}) WHERE local_start_date IS NOT NULL AND
              (EXTRACT(MONTH FROM local_start_date)< ? OR
              (EXTRACT(MONTH FROM local_start_date)=? AND EXTRACT(DAY FROM local_start_date)<=?))
              GROUP BY 1 ORDER BY 1""", par + [reference.month, reference.month, reference.day]).df()
        st.dataframe(format_table(annual, {"year": "Rok", "activity_count": "Aktivity",
                                           "distance_km": "Vzdialenosť (km)",
                                           "moving_hours": "Čas v pohybe (HH:MM:SS)",
                                           "elevation_gain_m": "Stúpanie (m)"},
                                  whole_columns=("year",),
                                  duration_hours_columns=("moving_hours",)),
                     hide_index=True, width="stretch")
        if len(annual) >= 2:
            a, b = annual.iloc[-2], annual.iloc[-1]
            delta = b.distance_km - a.distance_km
            percentage = delta / a.distance_km * 100 if pd.notna(a.distance_km) and a.distance_km else None
            st.metric("Zmena vzdialenosti", f"{format_number(delta)} km",
                      f"{format_number(percentage)} %" if percentage is not None else "percento nedostupné")
        if not months.empty:
            st.plotly_chart(monthly_distance_chart(months), width="stretch")
            st.dataframe(format_table(months, {"year": "Rok", "month": "Mesiac",
                                               "activity_count": "Aktivity",
                                               "distance_km": "Vzdialenosť (km)",
                                               "moving_hours": "Čas v pohybe (HH:MM:SS)",
                                               "elevation_gain_m": "Stúpanie (m)"},
                                      whole_columns=("year", "month"),
                                      duration_hours_columns=("moving_hours",)),
                         hide_index=True, width="stretch")
        sql, par = filtered_sql(f)
        daily = db.execute(f"SELECT local_start_date, SUM(distance_m)/1000 km FROM ({sql}) WHERE local_start_date IS NOT NULL GROUP BY 1 ORDER BY 1", par).df()
        curves = cumulative_curves(daily, compare, today, reference)
        if not curves.empty:
            components.html(comparison_html(curves, compare),
                            height=610 + 36 * len(compare), scrolling=False)
        st.download_button("Export ročných súčtov CSV", annual.to_csv(index=False).encode("utf-8-sig"), "rocne_sucty.csv", "text/csv")

    elif page == "Heatmapa":
        gps_count = db.execute(f"SELECT COUNT(*) FROM ({filtered}) WHERE has_gps AND sport_type NOT ILIKE 'Virtual%'", params).fetchone()[0]
        st.write(f"Vybraných {format_number(count, 0)} aktivít, z toho {format_number(gps_count, 0)} s reálnym GPS na mape.")
        mode = st.radio("Zobrazenie", ["Heatmapa", "H3 bunky", "Trasy"], horizontal=True)
        resolution = st.selectbox("Rozlíšenie H3", [8, 10])
        opacity = st.slider("Priehľadnosť", 0.1, 1.0, 0.7)
        connect_points = st.checkbox("Spojiť GPS body do trás", value=True) if mode == "Heatmapa" else False
        cells_data = heatmap(db, f, resolution)
        if cells_data:
            cells_data = [{**cell, "activity_count_text": format_number(cell["activity_count"], 0)}
                          for cell in cells_data]
            lat = sum(c["latitude"] for c in cells_data) / len(cells_data)
            lon = sum(c["longitude"] for c in cells_data) / len(cells_data)
            if mode == "Heatmapa":
                layer = pdk.Layer("HeatmapLayer", cells_data, get_position="[longitude, latitude]",
                                  get_weight="activity_count", opacity=opacity)
                layers = [layer]
                if connect_points:
                    route_data, truncated = paths(db, f)
                    if truncated:
                        st.warning("Spojité trasy zobrazujú najviac 20 000 GPS bodov; zvyšok výberu zostáva v heatmape.")
                    if route_data:
                        layers.append(pdk.Layer("PathLayer", route_data, get_path="path",
                                                get_color="[255, 215, 120]", width_min_pixels=1,
                                                opacity=opacity))
            elif mode == "H3 bunky":
                polygons = [{**c, "polygon": [[lng, lat] for lat, lng in h3.cell_to_boundary(c["cell_id"]) ]} for c in cells_data]
                layer = pdk.Layer("PolygonLayer", polygons, get_polygon="polygon", get_fill_color="[255, 80, 20, 120]", pickable=True, opacity=opacity)
                layers = [layer]
            else:
                data, truncated = paths(db, f)
                if truncated:
                    st.warning("Zobrazených je najviac 20 000 GPS bodov; výber trás je skrátený.")
                layer = pdk.Layer("PathLayer", data, get_path="path", get_color="[255, 80, 20]", width_min_pixels=2, opacity=opacity)
                layers = [layer]
            st.pydeck_chart(pdk.Deck(layers=layers, initial_view_state=pdk.ViewState(latitude=lat, longitude=lon, zoom=10), map_style=None,
                                    tooltip={"text": "Aktivity v bunke: {activity_count_text}"} if mode == "H3 bunky" else None))
            st.caption("Intenzita = počet rôznych aktivít v bunke; vyhladenie nie je presný počet v každom bode. Mapa je bez online podkladu.")
        else:
            st.info("Vo výbere nie sú GPS trasy.")

    elif page == "Senzory":
        measured = sensor_metrics(db, f)
        if measured.empty:
            st.info("Vo výbere zatiaľ nie sú uložené senzorové súhrny. Importujte CSV alebo FIT súbory.")
        else:
            coverage = measured.groupby("metric", as_index=False).agg(
                aktivity=("activity_id", "nunique"), priemer=("value", "mean"),
                maximum=("value", "max"))
            coverage["metrika"] = coverage.metric.map(lambda name: METRICS[name][0])
            coverage["jednotka"] = coverage.metric.map(lambda name: METRICS[name][1])
            st.caption(f"Pokrytie metrík je uvedené z {format_number(count, 0)} vybraných aktivít. CSV výkon môže obsahovať odhad Stravy.")
            st.caption("Kliknutím na bunku v stĺpci Najvyššia hodnota zobrazíte aktivitu, z ktorej hodnota pochádza.")
            chosen_maximum = st.dataframe(format_table(coverage[["metrika", "aktivity", "priemer", "maximum", "jednotka"]],
                                                       {"metrika": "Metrika", "aktivity": "Aktivity s hodnotou",
                                                        "priemer": "Priemer", "maximum": "Najvyššia hodnota",
                                                        "jednotka": "Jednotka"}), hide_index=True, width="stretch",
                                          on_select="rerun", selection_mode="single-cell", key="sensor_maximum")
            for row, column in chosen_maximum.selection.cells:
                if column != "Najvyššia hodnota" or not 0 <= row < len(coverage):
                    continue
                metric = coverage.iloc[row].metric
                best = maximum_sensor_activity(measured, metric)
                if best is None:
                    break
                with st.container(border=True):
                    st.markdown("**Aktivita s najvyššou hodnotou**")
                    st.text(best["name"] if isinstance(best["name"], str) and best["name"] else "Bez názvu")
                    source = {"csv": "CSV (Strava)", "fit": "FIT"}.get(best["source"], best["source"])
                    st.caption(f"{format_date(best['local_start_date'])} · {METRICS[metric][0]}: "
                               f"{format_number(best['value'])} {METRICS[metric][1]} · Zdroj: {source}")
                    ties = measured[measured.metric.eq(metric) & measured.value.eq(best["value"])]
                    if len(ties) > 1:
                        st.caption(f"Rovnaké maximum má {format_number(len(ties), 0)} aktivít; zobrazená je najnovšia.")
                    strava_id = db.execute("SELECT strava_activity_id FROM activities WHERE id=?",
                                           [best["activity_id"]]).fetchone()[0]
                    strava_id = str(strava_id) if strava_id is not None else ""
                    if strava_id.isascii() and strava_id.isdigit():
                        st.link_button("Otvoriť aktivitu v Strave", f"https://www.strava.com/activities/{strava_id}")
                    else:
                        st.caption("Táto aktivita nemá Strava ID.")
                break
            choices = [name for name in METRICS if name in set(measured.metric)]
            selected_metric = st.selectbox("Metrika", choices, format_func=lambda name: METRICS[name][0])
            selected = measured[measured.metric == selected_metric].copy()
            selected["rok"] = pd.to_datetime(selected.local_start_date, errors="coerce").dt.year
            st.plotly_chart(sensor_activity_chart(selected, *METRICS[selected_metric]),
                            width="stretch")
            annual_sensor = selected.groupby("rok", as_index=False).agg(
                priemer=("value", "mean"), aktivity=("activity_id", "nunique"))
            st.plotly_chart(sensor_year_chart(annual_sensor, METRICS[selected_metric][1]),
                            width="stretch")
            exported = measured.copy()
            exported["name"] = exported["name"].map(
                lambda value: "'" + value if isinstance(value, str)
                and value.lstrip().startswith(("=", "+", "-", "@")) else value)
            st.download_button("Export senzorových súhrnov CSV",
                               exported.to_csv(index=False).encode("utf-8-sig"),
                               "senzorove_suhrny.csv", "text/csv")

    elif page == "Aktivity":
        st.session_state.setdefault("activity_page_size", 100)
        st.session_state.setdefault("activity_page", 1)
        page_size = st.session_state["activity_page_size"]
        page_count = max(1, (count + page_size - 1) // page_size)
        st.session_state["activity_page"] = min(max(1, st.session_state["activity_page"]), page_count)
        page_no = st.session_state["activity_page"]
        table = activities(db, f, page_size, (page_no - 1) * page_size)
        aid = None
        if not table.empty:
            display = activity_list(table)
            st.caption("Kliknutím na riadok zobrazíte detail. Červená = preteky, sivá = commute, ⚠️ = chýbajúca GPS trasa.")
            chosen = st.dataframe(display.style.apply(activity_row_style, table=table, axis=1),
                                  hide_index=True, width="stretch", on_select="rerun",
                                  selection_mode="single-row", key=f"activity_list_{page_size}_{page_no}")
            selected_rows = chosen.selection.rows
            aid = table.iloc[selected_rows[0]].id if selected_rows else None
        else:
            st.info("Vo výbere nie sú aktivity na tejto strane.")
        controls = st.columns([2, 0.7, 0.7, 1, 0.7, 0.7], vertical_alignment="bottom")
        controls[0].selectbox("Záznamov na stránku", [25, 50, 100, 200],
                              key="activity_page_size",
                              on_change=lambda: st.session_state.update(activity_page=1))
        controls[1].button("|<", help="Prvá strana", disabled=page_no == 1,
                           on_click=lambda: st.session_state.update(activity_page=1),
                           use_container_width=True)
        controls[2].button("<", help="Predchádzajúca strana", disabled=page_no == 1,
                           on_click=lambda: st.session_state.update(activity_page=page_no - 1),
                           use_container_width=True)
        controls[3].selectbox("Strana", range(1, page_count + 1), key="activity_page")
        controls[4].button("›", help="Nasledujúca strana", disabled=page_no == page_count,
                           on_click=lambda: st.session_state.update(activity_page=page_no + 1),
                           use_container_width=True)
        controls[5].button("›|", help="Posledná strana", disabled=page_no == page_count,
                           on_click=lambda: st.session_state.update(activity_page=page_count),
                           use_container_width=True)
        st.caption(f"Zobrazené {format_number((page_no - 1) * page_size + 1, 0) if count else '0'}–{format_number(min(page_no * page_size, count), 0)} z {format_number(count, 0)} aktivít.")
        if aid is not None:
            route = db.execute("SELECT segment_id,longitude,latitude FROM activity_points WHERE activity_id=? ORDER BY segment_id,point_index LIMIT 20001", [aid]).fetchall()
            if route:
                if len(route) > 20000:
                    st.warning("Detail trasy je skrátený na 20 000 bodov.")
                segments = {}
                for sid, lon, lat in route[:20000]:
                    segments.setdefault(sid, []).append([lon, lat])
                layer = pdk.Layer("PathLayer", [{"path": p} for p in segments.values() if len(p) > 1], get_path="path", get_color="[255,80,20]", width_min_pixels=2)
                st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=pdk.ViewState(latitude=route[0][2], longitude=route[0][1], zoom=11), map_style=None))
            st.subheader("Senzorové metriky aktivity")
            detail_metrics = db.execute("SELECT metric,value,unit,source FROM activity_metrics WHERE activity_id=? ORDER BY metric,source", [aid]).df()
            if not detail_metrics.empty:
                detail_metrics["metrika"] = detail_metrics.metric.map(lambda name: METRICS[name][0])
                st.dataframe(format_table(detail_metrics[["metrika", "value", "unit", "source"]],
                                          {"metrika": "Metrika", "value": "Hodnota",
                                           "unit": "Jednotka", "source": "Zdroj"}),
                             hide_index=True, width="stretch")
            records = sensor_records(db, aid)
            if not records.empty:
                if len(records) > 20000:
                    st.warning("Časové grafy sú skrátené na 20 000 FIT záznamov.")
                    records = records.iloc[:20000]
                x_axis = "timestamp_utc" if records.timestamp_utc.notna().any() else "record_index"
                for column, title, unit in (("power_w", "Výkon", "W"),
                                             ("heart_rate_bpm", "Tep", "bpm"),
                                             ("cadence_rpm", "Kadencia", "rpm"),
                                             ("temperature_c", "Teplota", "°C"),
                                             ("radar_current_raw", "Radar – aktuálna hodnota", "surová hodnota")):
                    subset = records[records[column].notna()]
                    if not subset.empty:
                        st.plotly_chart(sensor_record_chart(subset, x_axis, column, title, unit),
                                        width="stretch")
                for column, title, unit in (("radar_ranges_raw", "Vzdialenosť vozidla", "m"),
                                            ("radar_speeds_raw", "Relatívna rýchlosť vozidla", "m/s")):
                    readings = []
                    for _, reading in records[records[column].notna()].iterrows():
                        for item_index, value in enumerate(json.loads(reading[column])):
                            if value is not None:
                                readings.append({"record_index": reading.record_index,
                                                 "poradie": item_index, "hodnota": value})
                            if len(readings) >= 10000:
                                break
                        if len(readings) >= 10000:
                            break
                    if readings:
                        st.plotly_chart(radar_readings_chart(pd.DataFrame(readings), title, unit),
                                        width="stretch")
                if records.radar_current_raw.notna().any() or records.radar_ranges_raw.notna().any():
                    st.caption("Radar speeds je rýchlosť približovania vozidla vzhľadom na cyklistu v m/s; Radar ranges je vzdialenosť v m. Nulové prvky polí môžu byť prázdne pozície. Počet záznamov nie je počet unikátnych vozidiel.")
        if not table.empty:
            export = display.copy()
            for col in ("Názov", "Šport"):
                export[col] = export[col].map(lambda x: "'" + x if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@")) else x)
            st.download_button("Export stránky CSV", export.to_csv(index=False).encode("utf-8-sig"), "aktivity.csv", "text/csv")

    elif page == "Import":
        source = st.text_input("Lokálna cesta k ZIP, adresáru alebo súboru")
        if st.button("Inspect", disabled=not source):
            try:
                st.json(inspect(source))
            except Exception as exc:
                st.error(str(exc))
        if st.button("Importovať", disabled=not source):
            bar = st.progress(0)
            try:
                result = import_source(source, progress=lambda i, total: bar.progress(i / max(total, 1)))
                st.json(result)
            except Exception as exc:
                st.error(str(exc))
        st.subheader("História importov")
        history = db.execute("SELECT started_at,finished_at,status,report FROM import_runs ORDER BY started_at DESC LIMIT 20").df()
        latest_report = history.iloc[0]["report"] if not history.empty else None
        history["status"] = history["status"].map({"completed": "Dokončený",
                                                    "completed_with_errors": "Dokončený s chybami",
                                                    "running": "Prebieha"}).fillna(history["status"])
        history["report"] = history["report"].map(import_report)
        st.dataframe(format_table(history, {"started_at": "Začiatok", "finished_at": "Koniec",
                                            "status": "Stav", "report": "Výsledok importu"},
                                  datetime_columns=("started_at", "finished_at")),
                     hide_index=True, width="stretch")
        if latest_report:
            with st.expander("Podrobný výsledok posledného importu"):
                st.json(json.loads(latest_report))

    else:
        cfg = settings()
        st.write(f"Databáza: {cfg['database']}")
        st.write(f"Časové pásmo: {cfg['timezone']}")
        st.write(f"Veľkosť databázy: {format_number(Path(cfg['database']).stat().st_size / 1024 / 1024)} MB")
        st.write(f"Počet GPS bodov: {format_number(db.execute('SELECT COUNT(*) FROM activity_points').fetchone()[0], 0)}")
        st.caption("Mapy sa kreslia bez online podkladu. Originálny export ani databáza sa nikam neodosielajú. Zálohujte databázu pri vypnutej aplikácii a bez spusteného CLI importu.")
