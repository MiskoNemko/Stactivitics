from dataclasses import dataclass
from datetime import date

import h3


@dataclass
class ActivityFilter:
    years: tuple[int, ...] | None = None
    sport_groups: tuple[str, ...] | None = None
    sport_types: tuple[str, ...] | None = None
    purposes: tuple[str, ...] | None = None
    commute: str = "all"
    race: str = "all"
    include_tags: tuple[str, ...] = ()
    exclude_tags: tuple[str, ...] = ()
    tag_match: str = "any"
    min_date: date | None = None
    max_date: date | None = None
    min_distance_m: float | None = None
    max_distance_m: float | None = None
    min_moving_time_s: float | None = None
    max_moving_time_s: float | None = None
    min_elevation_m: float | None = None
    max_elevation_m: float | None = None
    gear: tuple[str, ...] | None = None
    text: str = ""


def filtered_sql(filters: ActivityFilter):
    clauses, params = [], []
    for column, values in (("EXTRACT(YEAR FROM a.local_start_date)", filters.years),
                           ("a.sport_group", filters.sport_groups),
                           ("a.sport_type", filters.sport_types), ("a.purpose", filters.purposes),
                           ("a.gear_name", filters.gear)):
        if values is not None:
            clauses.append("FALSE" if not values else f"{column} IN ({','.join('?' for _ in values)})")
            params.extend(values)
    for column, mode in (("a.is_commute", filters.commute), ("a.is_race", filters.race)):
        if mode == "only":
            clauses.append(f"{column} IS TRUE")
        elif mode == "without":
            clauses.append(f"{column} IS NOT TRUE")
    for column, value, operator in (("a.local_start_date", filters.min_date, ">="),
                                    ("a.local_start_date", filters.max_date, "<="),
                                    ("a.distance_m", filters.min_distance_m, ">="),
                                    ("a.distance_m", filters.max_distance_m, "<="),
                                    ("a.moving_time_s", filters.min_moving_time_s, ">="),
                                    ("a.moving_time_s", filters.max_moving_time_s, "<="),
                                    ("a.elevation_gain_m", filters.min_elevation_m, ">="),
                                    ("a.elevation_gain_m", filters.max_elevation_m, "<=")):
        if value is not None:
            clauses.append(f"{column} {operator} ?")
            params.append(value)
    if filters.text:
        clauses.append("a.name ILIKE ?")
        params.append("%" + filters.text.replace("%", "\\%").replace("_", "\\_") + "%")
    if filters.include_tags:
        sub = "SELECT 1 FROM activity_tags atg JOIN tags t ON t.id=atg.tag_id WHERE atg.activity_id=a.id AND t.normalized_name IN (" + ",".join("?" for _ in filters.include_tags) + ")"
        clauses.append(f"(SELECT COUNT(DISTINCT t.normalized_name) FROM activity_tags atg JOIN tags t ON t.id=atg.tag_id WHERE atg.activity_id=a.id AND t.normalized_name IN ({','.join('?' for _ in filters.include_tags)})) = ?" if filters.tag_match == "all" else f"EXISTS ({sub})")
        params.extend(t.casefold().strip() for t in filters.include_tags)
        if filters.tag_match == "all":
            params.append(len(filters.include_tags))
    if filters.exclude_tags:
        clauses.append("NOT EXISTS (SELECT 1 FROM activity_tags atg JOIN tags t ON t.id=atg.tag_id WHERE atg.activity_id=a.id AND t.normalized_name IN (" + ",".join("?" for _ in filters.exclude_tags) + "))")
        params.extend(t.casefold().strip() for t in filters.exclude_tags)
    return "SELECT a.* FROM effective_activities a" + (" WHERE " + " AND ".join(clauses) if clauses else ""), params


def activities(con, filters, limit=None, offset=0):
    sql, params = filtered_sql(filters)
    if limit is not None:
        sql += " ORDER BY local_start_date DESC NULLS LAST, id LIMIT ? OFFSET ?"
        params += [limit, offset]
    return con.execute(sql, params).df()


def summary(con, filters):
    sql, params = filtered_sql(filters)
    return con.execute(f"""SELECT COUNT(*) activity_count, SUM(distance_m)/1000 distance_km,
      SUM(moving_time_s)/3600 moving_hours, SUM(elevation_gain_m) elevation_gain_m,
      COUNT(distance_m) distance_coverage, COUNT(moving_time_s) time_coverage,
      COUNT(elevation_gain_m) elevation_coverage FROM ({sql})""", params).df().iloc[0].to_dict()


def yearly(con, filters):
    sql, params = filtered_sql(filters)
    return con.execute(f"""SELECT EXTRACT(YEAR FROM local_start_date)::INTEGER AS "year",
      COUNT(*) activity_count, SUM(distance_m)/1000 distance_km,
      SUM(moving_time_s)/3600 moving_hours, SUM(elevation_gain_m) elevation_gain_m
      FROM ({sql}) WHERE local_start_date IS NOT NULL GROUP BY 1 ORDER BY 1""", params).df()


def monthly(con, filters):
    sql, params = filtered_sql(filters)
    return con.execute(f"""SELECT EXTRACT(YEAR FROM local_start_date)::INTEGER AS "year",
      EXTRACT(MONTH FROM local_start_date)::INTEGER AS "month",
      COUNT(*) activity_count, SUM(distance_m)/1000 distance_km,
      SUM(moving_time_s)/3600 moving_hours, SUM(elevation_gain_m) elevation_gain_m
      FROM ({sql}) WHERE local_start_date IS NOT NULL GROUP BY 1,2 ORDER BY 1,2""", params).df()


def sensor_metrics(con, filters):
    sql, params = filtered_sql(filters)
    return con.execute(f"""SELECT activity_id,local_start_date,sport_group,name,
      metric,value,unit,source FROM (
      SELECT a.id activity_id,a.local_start_date,a.sport_group,a.name,
      m.metric,m.value,m.unit,m.source,
      ROW_NUMBER() OVER (PARTITION BY a.id,m.metric ORDER BY CASE WHEN m.source='csv' THEN 0 ELSE 1 END) priority
      FROM ({sql}) a JOIN activity_metrics m ON m.activity_id=a.id
      ) WHERE priority=1 ORDER BY local_start_date,activity_id,metric""", params).df()


def maximum_sensor_activity(measured, metric):
    candidates = measured.loc[measured.metric.eq(metric)].dropna(subset=["value"])
    if candidates.empty:
        return None
    return candidates.sort_values(["value", "local_start_date", "activity_id"],
                                  ascending=[False, False, True]).iloc[0]


def sensor_records(con, activity_id, limit=20000):
    return con.execute("""SELECT record_index,timestamp_utc,power_w,heart_rate_bpm,
      cadence_rpm,temperature_c,radar_current_raw,radar_ranges_raw,radar_speeds_raw
      FROM activity_sensor_records WHERE activity_id=? ORDER BY record_index LIMIT ?""",
                       [activity_id, limit + 1]).df()


def heatmap(con, filters, resolution=8):
    sql, params = filtered_sql(filters)
    rows = con.execute(f"""SELECT h.cell_id, COUNT(DISTINCT h.activity_id) activity_count
      FROM activity_heatmap_cells h JOIN ({sql}) a ON a.id=h.activity_id
      WHERE h.resolution=? AND a.has_gps AND a.sport_type NOT ILIKE 'Virtual%'
      GROUP BY h.cell_id""", params + [resolution]).fetchall()
    return [{"cell_id": cell, "activity_count": count,
             "latitude": h3.cell_to_latlng(cell)[0], "longitude": h3.cell_to_latlng(cell)[1]}
            for cell, count in rows]


def paths(con, filters, max_points=20000):
    sql, params = filtered_sql(filters)
    rows = con.execute(f"""SELECT p.activity_id,p.segment_id,p.latitude,p.longitude
      FROM activity_points p JOIN ({sql}) a ON a.id=p.activity_id
      WHERE a.has_gps AND a.sport_type NOT ILIKE 'Virtual%'
      ORDER BY p.activity_id,p.segment_id,p.point_index LIMIT ?""",
                       params + [max_points + 1]).fetchall()
    truncated = len(rows) > max_points
    result = {}
    for aid, sid, lat, lon in rows[:max_points]:
        result.setdefault((aid, sid), []).append([lon, lat])
    return [{"path": path} for path in result.values() if len(path) >= 2], truncated


def set_override(con, aid, **fields):
    allowed = {"sport_type_override", "sport_group_override", "purpose_override",
               "is_commute_override", "is_race_override", "note"}
    if not fields.keys() <= allowed:
        raise ValueError("Invalid override")
    con.execute("INSERT INTO activity_overrides(activity_id) VALUES (?) ON CONFLICT DO NOTHING", [aid])
    for key, value in fields.items():
        con.execute(f"UPDATE activity_overrides SET {key}=?,updated_at=current_timestamp WHERE activity_id=?",
                    [value, aid])


def set_tag(con, aids, tag, add=True):
    name = " ".join(tag.split())
    if not name:
        return
    normalized = name.casefold()
    con.execute("INSERT INTO tags VALUES (?,?,?) ON CONFLICT DO NOTHING", [normalized, name, normalized])
    for aid in aids:
        if add:
            con.execute("INSERT INTO activity_tags VALUES (?,?) ON CONFLICT DO NOTHING", [aid, normalized])
        else:
            con.execute("DELETE FROM activity_tags WHERE activity_id=? AND tag_id=?", [aid, normalized])
