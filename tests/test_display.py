from datetime import date, datetime

import pandas as pd
import pytest

from sport_analytics.display import (format_date, format_datetime, format_duration,
                                     format_hours, format_number, format_table,
                                     import_report, parse_duration)


def test_slovak_numbers_and_dates():
    assert format_number(1234567.8) == "1 234 567,80"
    assert format_number(1234567) == "1 234 567"
    assert format_number(-12345.6) == "-12 345,60"
    assert format_number(None) == "—"
    assert format_date(date(2026, 12, 3)) == "03.12.2026"
    assert format_datetime(datetime(2026, 12, 3, 14, 5, 6)) == "03.12.2026 14:05:06"
    assert format_duration(7505) == "02:05:05"
    assert format_hours(7505 / 3600) == "02:05:05"
    assert parse_duration("02:05:05") == 7505
    assert parse_duration("") is None
    with pytest.raises(ValueError):
        parse_duration("2:5:5")


def test_table_headers_and_cell_formats():
    table = pd.DataFrame({"day": [date(2026, 12, 3)], "year": [12345],
                          "value": [12345.6], "hours": [7505 / 3600]})
    styled = format_table(table, {"day": "Dátum", "year": "Rok", "value": "Hodnota",
                                  "hours": "Čas"}, date_columns=("day",),
                          whole_columns=("year",), duration_hours_columns=("hours",))
    rendered = styled.to_html()
    assert list(styled.data) == ["Dátum", "Rok", "Hodnota", "Čas"]
    assert "03.12.2026" in rendered
    assert "12 345,60" in rendered
    assert ">12345<" in rendered
    assert "02:05:05" in rendered


def test_import_report_summary():
    assert import_report('{"csv_rows":1234,"new":1200,"errors":1}') == (
        "Aktivity v CSV: 1 234; Nové: 1 200; Chyby: 1")
    assert import_report("not json") == "—"
