"""Recreate the simplified road and river lines used on the offline map."""

import json
from pathlib import Path

import osmium as osm
import shapely
from shapely.geometry import shape

root = Path(__file__).resolve().parents[1]
folder = root / "data/processed"


def main():
    region = shape(json.loads((folder / "boundary.geojson").read_text())["geometry"])
    shapely.prepare(region)
    lines = []
    stream = (
        osm.FileProcessor(
            str(root / "data/raw/volga-latest.osm.pbf"), osm.osm.NODE | osm.osm.WAY
        )
        .with_locations("sparse_mem_array")
        .with_filter(osm.filter.KeyFilter("highway", "waterway"))
    )
    for obj in stream:
        if not obj.is_way() or not obj.nodes or not obj.nodes[0].location.valid():
            continue
        river = obj.tags.get("waterway") == "river"
        if not river and obj.tags.get("highway") not in (
            "trunk",
            "motorway",
            "primary",
        ):
            continue
        if not shapely.contains_xy(region, obj.nodes[0].lon, obj.nodes[0].lat):
            continue
        pts = [(n.lon, n.lat) for n in obj.nodes if n.location.valid()]
        if len(pts) < 2:
            continue
        line = shapely.LineString(pts).simplify(0.001)
        if line.length > 0.002:
            lines.append(
                [int(river), [[round(y, 4), round(x, 4)] for x, y in line.coords]]
            )
    if not lines:
        raise ValueError("Пустой набор линий")
    (folder / "roads.json").write_text(json.dumps(lines))


if __name__ == "__main__":
    main()
