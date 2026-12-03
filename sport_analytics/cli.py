import argparse
import json

from .analytics import ActivityFilter, heatmap
from .db import connect
from .importer import import_source, inspect


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("inspect", "import"):
        sub.add_parser(command).add_argument("--source", required=True)
    sub.add_parser("validate")
    sub.add_parser("rebuild-heatmaps")
    args = parser.parse_args()
    if args.command == "inspect":
        result = inspect(args.source)
    elif args.command == "import":
        result = import_source(args.source)
    elif args.command == "validate":
        with connect() as con:
            result = {"activities": con.execute("SELECT COUNT(*) FROM activities").fetchone()[0],
                      "gps_points": con.execute("SELECT COUNT(*) FROM activity_points").fetchone()[0],
                      "sensor_records": con.execute("SELECT COUNT(*) FROM activity_sensor_records").fetchone()[0],
                      "sensor_metrics": con.execute("SELECT COUNT(*) FROM activity_metrics").fetchone()[0],
                      "heatmap_cells": len(heatmap(con, ActivityFilter()))}
    else:
        from .importer import cells
        with connect() as con:
            con.execute("DELETE FROM activity_heatmap_cells")
            ids = con.execute("SELECT id FROM activities WHERE has_gps").fetchall()
            for (aid,) in ids:
                points = [(sid, lat, lon, alt, stamp) for sid, lat, lon, alt, stamp in
                          con.execute("SELECT segment_id,latitude,longitude,altitude_m,timestamp_utc FROM activity_points WHERE activity_id=? ORDER BY segment_id,point_index", [aid]).fetchall()]
                con.executemany("INSERT INTO activity_heatmap_cells VALUES (?,?,?,1)",
                                [(aid, res, cell) for res in (8, 10) for cell in cells(points, res)])
            result = {"rebuilt_activities": len(ids)}
    print(json.dumps(result, indent=2, default=str, ensure_ascii=False))


if __name__ == "__main__":
    main()
