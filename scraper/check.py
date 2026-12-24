#!/usr/bin/env python3
"""Fail the refresh if the data and the content pages have drifted apart.

Run after the scrapers. Catches the failure mode where a supply id the medicine
pages link to stops existing, which would silently drop the status from a page.
"""
import json, pathlib, re, sys

R = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R))
from sitegen import shared  # noqa: E402  (content/medicines.json with its shared wording and references filled in)

supply = {m["id"] for m in json.loads((R / "data/medicines.json").read_text())["medicines"]}
meds = shared.load(R)["medicines"]

problems = []
for m in meds:
    missing = [s for s in m.get("supplyIds", []) if s not in supply]
    if missing:
        problems.append(f'{m["id"]}: supplyIds not in data/medicines.json -> {", ".join(missing)}')

CITE = re.compile(r"\[(\d+(?:\s*,\s*(?:\d+|pp?\s?[\d-]+))*)\](?!\()")


def words(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, (dict, list)):
        for v in o.values() if isinstance(o, dict) else o:
            yield from words(v)


def refs_ok(name, d):
    """Every number a file cites is in its reference list, once. Gaps are fine: each page numbers its own list."""
    ns = [r["n"] for r in d.get("references") or []]
    if len(ns) != len(set(ns)):
        problems.append(f"{name}: a reference number is used twice")
    text = " ".join(words({k: v for k, v in d.items() if k != "references"}))
    lost = {int(n) for m in CITE.finditer(text) for n in re.split(r"\s*,\s*", m.group(1)) if n.isdigit()} - set(ns)
    if ns and lost:
        problems.append(f"{name}: cites {sorted(lost)}, not in its reference list")


for f in sorted((R / "content").glob("*.json")):
    d = json.loads(f.read_text())
    if f.name != "medicines.json" and isinstance(d, dict):
        refs_ok(f.name, d)
for m in meds:
    refs_ok(m["id"], m)

known = {}
for row in json.loads((R / "data/medicines.json").read_text())["medicines"]:
    for b in [row.get("brand")] + list(row.get("brands") or []):
        if b:
            known.setdefault(row["id"], set()).add(b.strip())

drift = []
for m in meds:
    listed = [b.lower() for b in m.get("brands", [])]
    for sid in m.get("supplyIds", []):
        for b in known.get(sid, set()):
            bl = b.lower()
            # a strength or pack suffix is not a new brand: "Estradot 50" matches "Estradot"
            if any(l in bl or bl in l for l in listed):
                continue
            if any(part.strip() and any(part.strip() in l or l in part.strip() for l in listed)
                   for part in bl.replace("(", "/").replace(")", "/").split("/")):
                continue
            drift.append(f'{m["id"]}: supply data lists brand "{b}", the medicine page does not')
for d in drift:
    print("NOTE: " + d)

if problems:
    print("Data and content have drifted:", file=sys.stderr)
    for p in problems:
        print("  - " + p, file=sys.stderr)
    sys.exit(1)
print(f"OK: {len(meds)} medicine pages, {len(supply)} supply records, references consistent.")
