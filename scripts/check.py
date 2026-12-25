"""Verify the snapshot, its local provenance, tables, stats and public assets."""

import csv
import hashlib
import json
import re
import statistics

from build import BUNDLED, DATA, PHONE, ROOT, houses_index, read


def check(out):
    def records(name):
        with (out / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.reader(f, delimiter=";"))[1:]

    def safe(val):
        return "" if val is None else str(val)

    def same(rows, expected):
        assert len(rows) == len(expected)
        for actual, wanted in zip(rows, expected):
            assert [v.removeprefix("'") for v in actual] == [
                safe(v).removeprefix("'") for v in wanted
            ], name_of(wanted)

    def name_of(row):
        return row[0]

    for csv_path in out.glob("*.csv"):
        with csv_path.open(encoding="utf-8-sig", newline="") as stream:
            for number, row in enumerate(csv.reader(stream, delimiter=";"), 1):
                for value in row:
                    if PHONE.search(value) or re.search(r"[\w.+-]+@[\w.-]+\.\w+", value):
                        raise ValueError(f"Возможный контакт в {csv_path.name}, строка {number}")

    d = json.loads((out / "data.js").read_text()[8:])
    met = read(out / "metrics.json")
    assert d["meta"] == met["meta"]
    stamp = met["meta"]["stamp"]
    snapshot = DATA / "snapshots" / stamp / "snapshot.json"
    snap = read(snapshot if snapshot.exists() else BUNDLED)
    assert snap["stamp"] == stamp
    raw = DATA / "raw" / stamp
    if raw.exists():
        for entry in snap["files"]:
            assert hashlib.sha256((raw / entry["file"]).read_bytes()).hexdigest() == entry["sha256"]
    objects = d["objects"]
    ids = {o[5] for o in objects}
    assert len(ids) == len(objects) == met["objects"] == sum(x["n"] for x in d["zones"].values())
    assert len(d["banks"]) == met["linkedBanks"]
    assert len(records("banks")) == sum(o[0] == 0 for o in objects)
    assert set(d["banks"]) <= ids
    assert {v["number"] for v in d["banks"].values()} <= {b["number"] for b in snap["banks"]}
    assert all(53 < o[2] < 57 and 47 < o[3] < 55 and 0 <= o[0] < 5 for o in objects)
    same(records("objects"), [o + [d["banks"].get(o[5], {}).get("number")] for o in objects])
    assert len(records("zones")) == len(d["zones"])
    houses = {h[5]: h[2:4] for h in houses_index()}
    for ix, s in enumerate(d["sets"]):
        assert {k: v for k, v in s.items() if k != "jobs"} == met["samples"][ix]
        jobs = s["jobs"]
        suffix = "-archive" if s["history"] else ""
        q = s["summary"]
        assert (
            len(jobs)
            == len({j["id"] for j in jobs})
            == q["n"]
            == sum(s["status"].values())
            == sum(x["n"] for x in s["cities"].values())
        )
        assert s["raw"] - q["n"] == len(records("excluded" + suffix)) == sum(s["excluded"].values())
        assert q["geo"] == sum(bool(j["point"]) for j in jobs)
        assert q["matched"] == sum(bool(j["matches"]) for j in jobs)
        rates = [j["pay"] for j in jobs if j["pay"]]
        assert (
            len(rates) == q["paid"] and min(rates) > 0 and statistics.median(rates) == q["median"]
        )
        assert all(j["point"] == houses.get(j["house"]) for j in jobs)
        assert all(
            m["osm"] in ids and j["house"] and m["distance"] <= d["meta"]["matchM"]
            for j in jobs
            for m in j["matches"]
        )
        same(
            records("jobs" + suffix),
            [
                [
                    j[k]
                    for k in (
                        "id",
                        "city",
                        "title",
                        "company",
                        "address",
                        "date",
                        "pay",
                        "category",
                        "url",
                        "status",
                        "house",
                    )
                ]
                + (j["point"] or [None, None])
                for j in jobs
            ],
        )
        same(
            records("matches" + suffix),
            [
                [
                    j["id"],
                    j["house"],
                    m["osm"],
                    m["name"],
                    m["distance"],
                    "кандидат",
                    j["address"],
                    m["address"],
                ]
                for j in jobs
                for m in j["matches"]
            ],
        )
        for j in jobs:
            assert (
                not PHONE.search(j["address"])
                and "http" not in j["address"]
                and "wordlim" not in j["title"]
            )
        print("OK", s["asof"], q["n"], "строк, домов", q["geo"], "кандидатов", q["matched"])
    assert (out / "report.pdf").read_bytes().startswith(b"%PDF")
    print("OK", len(ids), "объектов, организаций по названию или словарю", len(d["banks"]))


if __name__ == "__main__":
    check(ROOT / "docs")
    assert (ROOT / "docs/report.pdf").read_bytes() == (ROOT / "report/report.pdf").read_bytes()
