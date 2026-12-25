"""Deterministic offline build. Work from the last complete snapshot."""

import argparse
import csv
import gzip
import hashlib
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BASE = DATA / "processed"


BUNDLED = BASE / "snapshot-2026-12-25.json"


def latest_snapshot():
    return max((DATA / "snapshots").glob("*/snapshot.json"), default=BUNDLED)


def houses_index():
    local = BASE / "houses_full.json"
    if local.exists():
        return read(local)
    with gzip.open(BASE / "houses_full.json.gz", "rt", encoding="utf-8") as stream:
        return json.load(stream)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


cfg = read(ROOT / "config/tatarstan.json")
labels = ["Банки", "Банкоматы", "Магазины", "Услуги красоты", "Производства"]
PHONE = re.compile(r"(?<!\d)(?:\+?7|8)[\s()–-]*\d{3}[\s()–-]*\d{3}[\s–-]*\d{2}[\s–-]*\d{2}(?!\d)")


def text(s):
    s = re.sub(r"^.*?wordlim.*?Crawled:[^;]+;\s*", "", s, flags=re.I)
    return " ".join(PHONE.sub("", s).split()).strip(" ,;")


def norm(s):
    return re.sub("[^0-9а-яa-z]", "", s.casefold().replace("ё", "е"))


def label_id(value):
    """Stable alphabetic labels keep exported identifiers distinct from phone numbers."""
    digits = hashlib.sha256(value.encode()).hexdigest()[:20]
    return digits.translate(str.maketrans("0123456789abcdef", "abcdefghijklmnop"))


def public_employer(name):
    if re.fullmatch(r"ИП № [A-P]{10}", name):
        return name
    if re.search(r"(?i)\b(?:ип|индивидуальный предприниматель)\b", name):
        return "ИП № " + label_id(norm(name))[:10].upper()
    return name


def address(s):
    # The first complete address precedes remarks, repeat addresses and contacts.
    return text(
        re.split(
            r"(?i)https?://|[\w.+-]+@|;|предварит|необходима предварительная|телефон|обратиться|контакт|звонить|собеседован|офис/квартира|обращ|график",
            s,
        )[0]
    )


def dist(a, b):
    # metres, using the local tangent plane
    return 111195 * math.hypot(
        a[0] - b[0], (a[1] - b[1]) * math.cos(math.radians((a[0] + b[0]) / 2))
    )


def street(s):
    s = re.sub(r"(?i)\bул\.\s*", "улица ", s)
    s = re.sub(r"(?i)\bпр-(?:кт|т)\.?\s*", "проспект ", s)
    return re.sub(
        r"^(.+?)(улица|проспект|переулок|проезд|шоссе|бульвар|площадь)$", r"\2\1", norm(s)
    )


def house_no(s):
    return re.sub(r"\s+", "", s.lower()).translate(str.maketrans("abcekmo", "авсекмо"))


def parse_address(s, city):
    parts = re.split(re.escape(city) + r"(?=,|\s|$)", s, maxsplit=1, flags=re.I)
    if len(parts) < 2:
        return None
    tail = parts[1].lstrip(", .")
    m = re.match(
        r"([^,;]+?)(?:,\s*|\s+)(?:дом\s*:?\s*)?(?:д\.\s*)?(\d+(?:/\d+)?[а-яa-z]?(?:\s*к\d+)?)\s*(?=,|;|$)",
        tail,
        re.I,
    )
    return (street(m[1]), house_no(m[2])) if m else None


def osm_objects(raw):
    # Prefer the named settlement node to a boundary centroid. Tie-break by ID.
    places = {}
    for row in sorted(
        (o for o in raw if o[-1] in ("city", "town")), key=lambda o: (o[5][0], int(o[5][1:]))
    ):
        places.setdefault(row[1], row[2:4])
    result = []
    seen = set()
    for o in raw:
        k = (o[0], norm(o[1]), *o[2:4])
        if o[0] == 5 or k in seen:
            continue
        seen.add(k)
        delta, zone = min((dist(o[2:4], p), c) for c, p in places.items())
        result.append(o + [zone if delta <= cfg["zone_km"] * 1000 else "Вне зон"])
    return result, places


def bank_links(objects, banks):
    by_name = defaultdict(list)
    by_id = {b["number"]: b for b in banks}
    for b in banks:
        by_name[norm(re.sub(r"\b(ПАО|АО|ОАО|ЗАО|КБ|АКБ|ООО)\b", "", b["name"], flags=re.I))].append(
            b
        )
    result = {}
    for o in objects:
        if o[0] != 0:
            continue
        exact = by_name[norm(o[1])]
        bank = exact[0] if len(exact) == 1 else by_id.get(cfg["bank_alias"].get(o[1]))
        if bank:
            result[o[5]] = dict(**bank, method="название" if len(exact) == 1 else "словарь")
    return result


def job_category(title):
    for group, pat in [
        ("Торговля", "кассир|продав|магазин|мерченд|торгов"),
        ("Транспорт", "водител|экспедитор|машинист|курьер"),
        ("Медицина", "врач|медицин|медсестр|фельдшер"),
        ("Образование", "педагог|учител|воспитател|преподават"),
        (
            "Техника и производство",
            "инженер|слесар|электр|токар|сварщик|монтаж|наладчик|фрезеров|станоч",
        ),
        ("Услуги и питание", "пекарь|повар|уборщик|дворник|официант|парикмахер|мастер маникюра"),
    ]:
        if re.search(pat, title, re.I):
            return group
    return "Прочее"


def baseline():
    for city, title, company, addr, dt, pay, url in read(BASE / "listings.json"):
        yield dict(city=city, title=title, company=company, address=addr, date=dt, pay=pay, url=url)


def clean(records, asof, places, history):
    seen = set()
    audit = []
    result = []
    for src in sorted(records, key=lambda j: j["date"], reverse=True):
        j = {k: text(src[k]) for k in ("city", "title", "company", "date", "url")}
        j["company"] = public_employer(j["company"])
        j["address"] = address(src["address"])
        pay = src["pay"]
        j["pay"] = pay if isinstance(pay, int) and pay > 0 else None
        j["category"] = job_category(j["title"])
        city = j["city"]
        title = j["title"]
        key = (
            city,
            norm(title.replace("пр-кт", "проспект")),
            norm(j["company"]),
            norm(j["address"]),
            pay,
        )
        ident = src.get("id") or "archive-" + label_id(str(key))
        j["id"] = ident
        if urlparse(j["url"]).hostname not in {"www.centrrabota.ru", "centrrabota.ru"} or not j[
            "url"
        ].startswith("https://"):
            raise ValueError("Неизвестный источник")
        reason = ""
        if (
            city not in places
            or not title
            or not j["company"]
            or date.fromisoformat(j["date"]) > date.fromisoformat(asof)
        ):
            reason = "поля или дата"
        elif any(
            t != city and len(t) > 5 and t in title
            for t in list(places) + ["Ижевск", "Москва", "Москва и МО", "Санкт-Петербург"]
        ):
            reason = "другой город"
        elif ident in seen:
            reason = "повтор"
        elif (
            not history
            and norm(j["company"]) in {"пятерочка", "fixprice"}
            and not re.search(
                "магазин|кассир|продавец$|пекарь|сборщик заказов|торгового зала|мерчендайзер",
                title,
                re.I,
            )
        ):
            reason = "проверить сеть и должность"
        if reason:
            audit.append([ident, city, reason, title, j["url"]])
            continue
        seen.add(ident)
        result.append(j)
    return result, audit


def geolocate(jobs, houses, objects, places):
    by_street = defaultdict(list)
    for s, no, y, x, city, oid in houses:
        by_street[street(s), house_no(no)].append(([y, x], city, oid))
    named = [(norm(o[1]), o) for o in objects if o[0] != 1 and len(norm(o[1])) >= 5]
    for j in jobs:
        city = j["city"]
        key = parse_address(j["address"], city)
        candidates = [
            (pt, oid)
            for pt, town, oid in by_street.get(key, [])
            if (not town or norm(town) == norm(city))
            and dist(pt, places[city]) < 1000 * cfg["house_km"]
        ]
        j.update(
            point=None, house=None, matches=[], status="нет дома" if key else "не разобран адрес"
        )
        if len(candidates) > 1:
            j["status"] = "несколько домов"
        if len(candidates) != 1:
            continue
        pt, oid = candidates[0]
        j.update(point=pt, house=oid, status="один дом")
        company = norm(j["company"])
        for name, o in named:
            if name not in company:
                continue
            delta = dist(pt, o[2:4])
            if delta < cfg["match_m"]:
                j["matches"].append(
                    dict(osm=o[5], name=o[1], distance=round(delta, 1), address=o[4])
                )
        j["matches"].sort(key=lambda m: (m["distance"], m["osm"]))
        if j["matches"]:
            j["status"] = "кандидат"


def summary(jobs):
    rates = [j["pay"] for j in jobs if j["pay"]]
    count = Counter(j["company"] for j in jobs)
    return dict(
        n=len(jobs),
        paid=len(rates),
        median=statistics.median(rates) if rates else None,
        mean=round(statistics.mean(rates)) if rates else None,
        geo=sum(bool(j["point"]) for j in jobs),
        matched=sum(bool(j["matches"]) for j in jobs),
        employers=len(count),
        top=count.most_common(1)[0] if count else None,
    )


def table(out, name, header, rows):
    def safe(x):
        return "'" + x if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@")) else x

    with (out / (name + ".csv")).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(header.split(";"))
        writer.writerows([safe(x) for x in row] for row in rows)


def build(out, snapshot=None):
    out.mkdir(exist_ok=True, parents=True)
    file = snapshot or latest_snapshot()
    snap = read(file)
    raw = read(BASE / "osm.json")
    objects, places = osm_objects(raw)
    banks = bank_links(objects, snap["banks"])
    table(
        out,
        "objects",
        "Код;Название;Широта;Долгота;Адрес;OSM;Тег;Зона;Рег. номер ЦБ",
        [o + [banks.get(o[5], {}).get("number")] for o in objects],
    )
    table(
        out,
        "banks",
        "OSM;Бренд;Зона;Название в реестре;Рег. номер;ОГРН;Метод",
        [
            [
                o[5],
                o[1],
                o[7],
                *[banks.get(o[5], {}).get(k) for k in ("name", "number", "ogrn", "method")],
            ]
            for o in objects
            if o[0] == 0
        ],
    )
    zones = {}
    for zone, n in Counter(o[7] for o in objects).most_common():
        g = [o for o in objects if o[7] == zone]
        zones[zone] = dict(
            n=n,
            named=sum(bool(o[1]) for o in g),
            address=sum(bool(o[4]) for o in g),
            counts=[sum(o[0] == i for o in g) for i in range(5)],
        )
    table(
        out,
        "zones",
        "Зона;Объекты;Есть название;Есть адрес;" + ";".join(labels),
        [[z, v["n"], v["named"], v["address"], *v["counts"]] for z, v in zones.items()],
    )
    sets = []
    houses = houses_index()
    alljobs = []
    for history in (False, True):
        records = list(baseline()) if history else snap["jobs"]
        asof = cfg["baseline"] if history else snap["stamp"][:10]
        suffix = "-archive" if history else ""
        jobs, audit = clean(records, asof, places, history)
        sets.append(
            dict(
                asof=asof,
                history=history,
                jobs=jobs,
                raw=len(records),
                excluded=Counter(r[2] for r in audit),
            )
        )
        alljobs.extend(jobs)
        table(out, "excluded" + suffix, "ID;Город;Причина;Должность;Источник", audit)
    geolocate(alljobs, houses, objects, places)
    for s in sets:
        suffix = "-archive" if s["history"] else ""
        jobs = s["jobs"]
        s.update(
            summary=summary(jobs),
            status=Counter(j["status"] for j in jobs),
            cities={
                c: summary([j for j in jobs if j["city"] == c])
                for c in sorted(set(j["city"] for j in jobs))
            },
        )
        table(
            out,
            "jobs" + suffix,
            "ID;Город;Должность;Работодатель;Адрес;Дата;От руб.;Группа;Источник;Статус;Дом OSM;Широта;Долгота",
            [
                [
                    j[k]
                    for k in [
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
                    ]
                ]
                + (j["point"] or [None, None])
                for j in jobs
            ],
        )
        table(
            out,
            "matches" + suffix,
            "ID вакансии;Дом OSM;Объект OSM;Бренд;Расстояние м;Статус;Адрес вакансии;Адрес объекта",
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
    metadata = dict(
        stamp=snap["stamp"],
        pages=snap["pages"],
        osmDate=cfg["osm_date"],
        houses=len(houses),
        registry=len(snap["banks"]),
        sourcePages=len(snap["files"]) - 1,
        region=cfg["region"],
        zoneKm=cfg["zone_km"],
        houseKm=cfg["house_km"],
        matchM=cfg["match_m"],
    )
    data = dict(
        meta=metadata,
        objects=objects,
        banks=banks,
        places=places,
        zones=zones,
        sets=sets,
        labels=labels,
        border=read(BASE / "boundary.geojson")["geometry"],
        roads=read(BASE / "roads.json"),
    )
    (out / "data.js").write_text(
        "const D=" + json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    )
    metrics = dict(
        meta=metadata,
        objects=len(objects),
        linkedBanks=len(banks),
        samples=[{k: v for k, v in s.items() if k != "jobs"} for s in sets],
    )
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2))
    print(metadata, len(objects), len(banks))
    for sample in sets:
        print(sample["summary"], sample["excluded"], sample["status"])
    return data


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--snapshot", type=Path)
    build(ROOT / "docs", args.parse_args().snapshot)
