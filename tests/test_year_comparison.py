from datetime import date

import pandas as pd

from sport_analytics.year_comparison import cumulative_curves, comparison_html, comparison_rows


def test_hover_comparison_aligns_calendar_days_and_deltas():
    daily = pd.DataFrame({
        "local_start_date": pd.to_datetime([
            "2024-01-01", "2024-02-29", "2024-03-01",
            "2025-01-01", "2025-03-01", "2026-01-01", "2026-03-01",
        ]),
        "km": [10, 5, 2, 8, 3, 7, 6],
    })
    years = [2024, 2025, 2026]
    curves = cumulative_curves(daily, years, date(2026, 3, 2))
    details = comparison_rows(curves, years)

    assert details["01.03."] == [
        ["2026", "13", "+2", "-4"],
        ["2025", "11", "-6", "-6"],
        ["2024", "17", "—", "0"],
    ]
    assert details["29.02."] == [
        ["2026", "—", "—", "—"],
        ["2025", "—", "—", "—"],
        ["2024", "15", "—", "0"],
    ]
    assert not ((curves.rok == 2026) & (curves["deň"] == "03.03.")).any()

    ytd = cumulative_curves(daily, years, date(2026, 3, 2), date(2024, 2, 29))
    assert not ((ytd.rok == 2025) & (ytd["deň"] == "01.03.")).any()
    assert ((ytd.rok == 2024) & (ytd["deň"] == "29.02.")).any()


def test_hover_uses_localized_km_and_single_date_heading():
    daily = pd.DataFrame({
        "local_start_date": pd.to_datetime(["2025-01-01", "2026-01-01"]),
        "km": [1234.5, 1200.25],
    })
    curves = cumulative_curves(daily, [2025, 2026], date(2026, 1, 2))
    html = comparison_html(curves, [2025, 2026])

    assert '"1 234,50"' in html
    assert '"1 200,25"' in html
    assert "Δ oproti maximu (km)" in html
    assert "Maximum k dátumu (km)" not in html
    assert "deň=%{x}" not in html
    assert '"hovertemplate":"Rok %{fullData.name}: %{customdata} km' in html
    assert 'aria-label="Celá obrazovka"' in html
    assert "root.requestFullscreen()" in html
    assert "document.exitFullscreen()" in html
    assert "Plotly.relayout(plot, {height})" in html
    assert "chartContainer.style.height = height + 'px'" in html
    assert "#comparison-chart { display: block; width: 100%; height: 440px; }" in html
    assert "#comparison-root .modebar { right: 38px !important; }" in html
    assert "#comparison-root { position: relative; display: block; }" in html
    assert (html.index('id="comparison-content"') < html.index('id="comparison-chart"')
            < html.index('id="cumulative-distance"') < html.index('id="comparison-table"'))
    assert "#comparison-root:fullscreen" in html
    assert "display: block !important;" in html
    assert "clear: both;" in html
    assert "document.getElementById('comparison-table').scrollHeight" in html
    assert "window.innerHeight * 0.68" in html
