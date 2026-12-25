"""Download an immutable, dated sample. No changes to the published site."""

import argparse
import hashlib
import html
import json
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "config/tatarstan.json").read_text())
origin = "https://www.centrrabota.ru"


def get(url):
    return subprocess.check_output(
        [
            "curl",
            "-fsSL",
            "--retry",
            "1",
            "--connect-timeout",
            "8",
            "--max-time",
            "35",
            "-A",
            "RegionalAtlas/1.0 (educational research)",
            url,
        ]
    )


def plain(s):
    return " ".join(html.unescape(re.sub("<[^>]*>", " ", s)).split())


def rows(body):
    for tr in re.findall(r"<tr\b[^>]*>(.*?)</tr>", body, re.S | re.I):
        cells = re.findall(r"<td\b[^>]*>(.*?)</td>", tr, re.S | re.I)
        if cells:
            yield cells


def parse_jobs(body, city, url):
    for cells in rows(body):
        if len(cells) != 5:
            continue
        link = re.search(r'href="(/(?:vahta|vacancies)/vacancy/[^"?#]+_(\d+))"', cells[0])
        if not link:
            continue
        title, company, address, date, pay = map(plain, cells)
        salary = re.search(r"от\s*([\d ]+)", pay)
        yield dict(
            id="cr-" + link[2],
            city=city,
            title=title,
            company=company,
            address=address,
            date=date,
            pay=int(salary[1].replace(" ", "")) if salary else None,
            url=urljoin(origin, link[1]),
            source=url,
        )


def parse_banks(body):
    for cells in rows(body):
        if len(cells) != 9:
            continue
        v = list(map(plain, cells))
        if v[7] == "Действующая" and v[2] and v[4]:
            yield dict(number=v[2], name=v[4], ogrn=v[3])


def collect(pages):
    stamp = datetime.now(ZoneInfo("Europe/Moscow")).strftime("%Y-%m-%d_%H%M%S")
    raw = ROOT / "data/raw" / stamp
    raw.mkdir(parents=True)
    records, files = [], []

    def fetch(name, url):
        data = get(url)
        (raw / name).write_bytes(data)
        files.append(dict(file=name, url=url, sha256=hashlib.sha256(data).hexdigest()))
        return data.decode("utf-8-sig")

    body = fetch("cbr.html", CFG["cbr"])
    banks = list(parse_banks(body))
    if len(banks) < 100:
        raise ValueError("Неполный справочник ЦБ")
    for city, slug in CFG["cities"].items():
        base = origin + "/vacancies/city/" + slug
        for n in range(1, pages + 1):
            time.sleep(0.65)
            url = base + (f"?page={n}" if n > 1 else "")
            body = fetch(f"{slug}-{n}.html", url)
            batch = list(parse_jobs(body, city, url))
            if not batch:
                raise ValueError("Нет строк на странице " + url)
            records.extend(batch)
            print(city, n, len(batch), flush=True)
            if f'{slug}?page={n + 1}"' not in body:
                break
    snapshot = dict(stamp=stamp, files=files, banks=banks, jobs=records, pages=pages)
    out = ROOT / "data/snapshots" / stamp
    out.mkdir(parents=True)
    (out / "snapshot.json").write_text(json.dumps(snapshot, ensure_ascii=False, indent=1))
    print(out, len(records), len(banks))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--pages", type=int, choices=range(1, 6), default=CFG["pages"])
    collect(p.parse_args().pages)
