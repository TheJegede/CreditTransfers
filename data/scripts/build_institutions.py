"""Build backend/app/data/institutions.csv from the IPEDS institution file.

Download HD2024.zip from https://nces.ed.gov/ipeds/datacenter/data/HD2024.zip, then:
    python data/scripts/build_institutions.py HD2024.zip

Keeps two- and four-year institutions. Demo institutions that are not in IPEDS are added
from data/fixtures/institutions.json.
"""

import csv
import io
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).parents[2]
COLUMNS = ["UNITID", "INSTNM", "IALIAS", "STABBR", "CONTROL", "ICLEVEL"]


def main(zip_path: str) -> None:
    with zipfile.ZipFile(zip_path) as archive:
        name = next(n for n in archive.namelist() if n.lower().endswith(".csv"))
        raw = archive.read(name)
    try:
        content = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        content = raw.decode("cp1252")
    rows = [
        {c: row[c].strip() for c in COLUMNS}
        for row in csv.DictReader(io.StringIO(content))
        if row["ICLEVEL"].strip() in ("1", "2")
    ]
    known = {row["UNITID"] for row in rows}
    for demo in json.loads((ROOT / "data/fixtures/institutions.json").read_text(encoding="utf-8")):
        if demo["ipeds_unit_id"] not in known:
            level = "2" if demo["type"] in ("community_college", "military") else "1"
            rows.append(
                dict(zip(COLUMNS, [demo["ipeds_unit_id"], demo["name"], "", demo["state"], "1", level]))
            )
    out = ROOT / "backend/app/data/institutions.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: int(r["UNITID"])))
    print(f"{len(rows):,} institutions -> {out}")


if __name__ == "__main__":
    main(sys.argv[1])
