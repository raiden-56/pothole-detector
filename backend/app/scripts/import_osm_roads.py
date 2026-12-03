"""Import road segments from a GeoJSON file exported from OpenStreetMap (e.g. via Overpass Turbo).

Overpass Turbo query example (run at https://overpass-turbo.eu, then Export → GeoJSON):

    [out:json][timeout:60];
    way["highway"~"^(trunk|primary|secondary|tertiary|residential|unclassified)$"]({{bbox}});
    out geom;

    python -m app.scripts.import_osm_roads roads.geojson --city-id 1

OSM data is © OpenStreetMap contributors and licensed under the ODbL. Keep the attribution
visible on maps and in exports that include road names / geometry.
Requires PostgreSQL + PostGIS (road snapping uses ST_DWithin on the geography column).
"""
import argparse
import json

from app.db.session import SessionLocal, is_postgres
from app.models import Road
from app.services.geo import set_road_geometry


def to_wkt(coords: list[list[float]]) -> str:
    return "LINESTRING(" + ", ".join(f"{lon} {lat}" for lon, lat, *_ in coords) + ")"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("geojson")
    p.add_argument("--city-id", type=int, default=None)
    args = p.parse_args()
    with open(args.geojson, encoding="utf-8") as f:
        data = json.load(f)
    imported = skipped = 0
    with SessionLocal() as db:
        if not is_postgres(db):
            raise SystemExit("Road import needs PostgreSQL + PostGIS")
        for feat in data.get("features", []):
            geom = feat.get("geometry") or {}
            props = feat.get("properties") or {}
            lines = [geom["coordinates"]] if geom.get("type") == "LineString" else (
                geom["coordinates"] if geom.get("type") == "MultiLineString" else [])
            name = props.get("name") or props.get("ref")
            if not lines or not name:
                skipped += 1
                continue
            for coords in lines:
                if len(coords) < 2:
                    continue
                road = Road(name=name[:200], city_id=args.city_id, road_type=props.get("highway"),
                            osm_id=str(props.get("@id") or props.get("id") or "")[:40] or None)
                db.add(road)
                db.flush()
                set_road_geometry(db, road.id, to_wkt(coords))
                imported += 1
        db.commit()
    print(f"Imported {imported} road segments, skipped {skipped} unnamed features")


if __name__ == "__main__":
    main()
