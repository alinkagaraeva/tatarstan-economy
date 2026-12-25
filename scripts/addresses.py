"""Build the full regional house index independently of the current jobs."""

import argparse
import json
from pathlib import Path

import osmium as osm
import shapely
from shapely.geometry import shape

root = Path(__file__).resolve().parents[1]
folder = root / "data/processed"


def main(src):
    region = shape(json.loads((folder / "boundary.geojson").read_text())["geometry"])
    shapely.prepare(region)
    houses = []
    stream = (
        osm.FileProcessor(str(src), osm.osm.NODE | osm.osm.WAY)
        .with_locations("sparse_mem_array")
        .with_filter(osm.filter.KeyFilter("addr:housenumber"))
    )
    for obj in stream:
        tags = obj.tags
        street = tags.get("addr:street")
        if not street or not tags.get("addr:housenumber"):
            continue
        if obj.is_node():
            x, y = obj.location.lon, obj.location.lat
        else:
            if not obj.nodes or not obj.nodes[0].location.valid():
                continue
            x, y = obj.nodes[0].lon, obj.nodes[0].lat
        if not shapely.contains_xy(region, x, y):
            continue
        if obj.is_way():
            points = [(n.lon, n.lat) for n in obj.nodes if n.location.valid()]
            if len(points) < 2:
                continue
            x, y = shapely.LineString(points).centroid.coords[0]
        houses.append(
            [
                street,
                tags["addr:housenumber"],
                round(y, 6),
                round(x, 6),
                tags.get("addr:city", ""),
                obj.type_str() + str(obj.id),
            ]
        )
    if len(houses) < 1000:
        raise ValueError("Недостаточно адресов для замены индекса")
    out = folder / "houses_full.json"
    temp = out.with_suffix(".tmp")
    temp.write_text(json.dumps(houses, ensure_ascii=False, separators=(",", ":")))
    temp.replace(out)
    print("Адресов в регионе", len(houses))


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--pbf", type=Path, default=root / "data/raw/volga-latest.osm.pbf")
    main(args.parse_args().pbf)
