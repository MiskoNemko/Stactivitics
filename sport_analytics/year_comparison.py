"""Daily cumulative distance comparison and its hover detail."""

import json
from calendar import isleap
from datetime import date

import pandas as pd
import plotly.express as px
import plotly.io as pio

from .display import format_number


CALENDAR_DAYS = tuple(day.strftime("%d.%m.") for day in pd.date_range("2000-01-01", "2000-12-31"))


def cumulative_curves(daily, years, today, reference=None):
    rows = []
    for year in years:
        year = int(year)
        end = date(year, 12, 31)
        if year == today.year:
            end = min(end, today)
        if reference:
            day = 28 if reference.month == 2 and reference.day == 29 and not isleap(year) else reference.day
            end = min(end, date(year, reference.month, day))
        dates = pd.date_range(date(year, 1, 1), end)
        values = (daily[daily.local_start_date.dt.year == year]
                  .set_index("local_start_date")["km"] if not daily.empty else pd.Series(dtype=float))
        cumulative = values.reindex(dates, fill_value=0).fillna(0).cumsum()
        rows.extend({"deň": day.strftime("%d.%m."), "rok": year, "km": float(km)}
                    for day, km in cumulative.items())
    return pd.DataFrame(rows, columns=["deň", "rok", "km"])


def comparison_rows(curves, years):
    values = {(int(row.rok), row.deň): float(row.km) for row in curves.itertuples()}
    result = {}
    for day in CALENDAR_DAYS:
        available = {int(year): values[(int(year), day)] for year in years
                     if (int(year), day) in values}
        if not available:
            continue
        maximum = max(available.values())
        result[day] = []
        for year in reversed(years):
            year = int(year)
            km = available.get(year)
            previous = available.get(year - 1)
            difference = km - previous if km is not None and previous is not None else None
            from_maximum = km - maximum if km is not None else None
            previous_text = format_number(difference) if difference is not None else "—"
            result[day].append([
                str(year), format_number(km),
                "+" + previous_text if difference is not None and difference > 0
                and previous_text != "0" else previous_text,
                format_number(from_maximum),
            ])
    return result


def comparison_html(curves, years):
    details = comparison_rows(curves, years)
    days_by_year = {int(year): set(curves.loc[curves.rok.eq(year), "deň"]) for year in years}
    common = [day for day in CALENDAR_DAYS if all(day in days_by_year[int(year)] for year in years)]
    initial_day = common[-1] if common else next(iter(details))
    figure = px.line(curves.assign(rok=curves.rok.astype(str)), x="deň", y="km",
                     color="rok", title="Kumulatívne kilometre", render_mode="svg",
                     color_discrete_sequence=px.colors.qualitative.Light24)
    for trace in figure.data:
        trace.customdata = [format_number(value) for value in trace.y]
        trace.hovertemplate = "Rok %{fullData.name}: %{customdata} km<extra></extra>"
    figure.update_layout(template="plotly_dark", height=440, hovermode="x unified",
                         hoverdistance=-1, spikedistance=-1,
                         paper_bgcolor="#0e1117", plot_bgcolor="#0e1117",
                         margin=dict(l=55, r=20, t=55, b=55))
    figure.update_xaxes(categoryorder="array", categoryarray=CALENDAR_DAYS,
                        tickmode="array", tickvals=[f"01.{month:02d}." for month in range(1, 13)],
                        ticktext=[f"01.{month:02d}." for month in range(1, 13)],
                        showspikes=True, spikemode="across", spikesnap="data",
                        spikecolor="#f97316", spikethickness=2)
    figure.update_yaxes(title="Km")
    script = """
        function initializeComparison() {
        const valuesByDay = __DETAILS__;
        const heading = document.getElementById('hover-day');
        const body = document.getElementById('hover-rows');
        function showDay(day) {
            const rows = valuesByDay[day];
            if (!rows) return;
            heading.textContent = 'Stav k ' + day;
            body.replaceChildren();
            for (const values of rows) {
                const tr = document.createElement('tr');
                for (const value of values) {
                    const td = document.createElement('td');
                    td.textContent = value;
                    tr.appendChild(td);
                }
                body.appendChild(tr);
            }
        }
        document.getElementById('{plot_id}').on('plotly_hover', event => {
            if (event.points.length) showDay(String(event.points[0].x));
        });
        const root = document.getElementById('comparison-root');
        const fullscreenButton = document.getElementById('comparison-fullscreen');
        const plot = document.getElementById('{plot_id}');
        const chartContainer = document.getElementById('comparison-chart');
        function resizeComparison() {
            const expanded = document.fullscreenElement === root;
            fullscreenButton.title = expanded ? 'Zavrieť celú obrazovku' : 'Celá obrazovka';
            fullscreenButton.setAttribute('aria-label', fullscreenButton.title);
            const tableHeight = document.getElementById('comparison-table').scrollHeight;
            const height = expanded ? Math.max(280, Math.min(window.innerHeight * 0.68,
                window.innerHeight - tableHeight - 16)) : 440;
            chartContainer.style.height = height + 'px';
            Plotly.relayout(plot, {height}).then(() => Plotly.Plots.resize(plot));
        }
        fullscreenButton.addEventListener('click', () => {
            if (document.fullscreenElement === root) document.exitFullscreen();
            else root.requestFullscreen();
        });
        document.addEventListener('fullscreenchange', resizeComparison);
        window.addEventListener('resize', () => {
            if (document.fullscreenElement === root) resizeComparison();
        });
        showDay(__INITIAL__);
        }
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', initializeComparison, {once: true});
        } else initializeComparison();
    """.replace("__DETAILS__", json.dumps(details, ensure_ascii=False))
    script = script.replace("__INITIAL__", json.dumps(initial_day))
    chart = pio.to_html(figure, full_html=False, include_plotlyjs=True,
                        div_id="cumulative-distance", post_script=script,
                        config={"displaylogo": False, "responsive": True})
    return """
        <style>
            html, body { margin: 0; background: #0e1117; color: #fafafa;
                         font-family: Arial, sans-serif; }
            #comparison-root { position: relative; display: block; }
            #comparison-root:fullscreen { width: 100vw; height: 100vh; overflow-y: auto;
                                          overflow-x: hidden; background: #0e1117;
                                          display: block !important; }
            #comparison-content { display: block !important; width: 100%; }
            #comparison-chart { display: block; width: 100%; height: 440px; }
            #cumulative-distance, #comparison-table { display: block !important;
                                                       width: 100% !important;
                                                       box-sizing: border-box; clear: both; }
            #comparison-toolbar { position: absolute; top: 2px; right: 2px; z-index: 20; }
            #comparison-root:fullscreen #comparison-toolbar { position: fixed; }
            #comparison-root .modebar { right: 38px !important; }
            #comparison-fullscreen { display: flex; align-items: center; justify-content: center;
                                     background: transparent; color: #a9abb3;
                                     border: 0; border-radius: 4px; cursor: pointer;
                                     padding: 4px; width: 30px; height: 30px; }
            #comparison-fullscreen svg { width: 18px; height: 18px; }
            #comparison-fullscreen:hover, #comparison-fullscreen:focus-visible {
                background: #30343b; color: #fafafa; }
            #comparison-table { padding: 8px 16px 16px; overflow-x: auto; }
            #hover-day { margin: 0 0 10px; font-size: 16px; font-weight: 600; }
            table { width: 100%; border-collapse: collapse; font-size: 14px; }
            th, td { padding: 8px 10px; border-bottom: 1px solid #3b3f48; text-align: right; }
            th:first-child, td:first-child { text-align: left; }
            th { color: #c9cbd1; font-weight: 600; }
            .note { color: #a9abb3; font-size: 12px; margin-top: 9px; }
        </style>
        <div id="comparison-root">
        <div id="comparison-toolbar"><button id="comparison-fullscreen" type="button"
            title="Celá obrazovka" aria-label="Celá obrazovka"><svg viewBox="0 0 24 24"
            aria-hidden="true"><path d="M8 3H3v5 M16 3h5v5 M3 16v5h5 M21 16v5h-5"
            fill="none" stroke="currentColor" stroke-width="2"
            stroke-linecap="round" stroke-linejoin="round"/></svg></button></div>
        <div id="comparison-content">
        <div id="comparison-chart">
    """ + chart + """
        </div>
        <div id="comparison-table">
            <div id="hover-day"></div>
            <table><thead><tr>
                <th>Rok</th><th>Km k dátumu</th><th>Δ oproti minulému roku (km)</th>
                <th>Δ oproti maximu (km)</th>
            </tr></thead><tbody id="hover-rows"></tbody></table>
            <div class="note">Porovnanie s predchádzajúcim kalendárnym rokom je dostupné,
            ak je vo výbere. Maximum je najvyššia hodnota z vybraných rokov k rovnakému dňu.</div>
        </div>
        </div>
        </div>
    """
