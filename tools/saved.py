#!/usr/bin/env python3
"""Pages saved for later (saved/README.md): finished pages that are not on the site.

  python3 tools/saved.py              list them
  python3 tools/saved.py back ID      put one back: its wording, Easy Read guide, menu place, search words and the links to it

Each saved/ID/ folder holds the page's own file (page-ID.json), its Easy Read guide if it has one (easy.json) and
put-back.json, which says where everything else goes. A page comes back as a draft, so it cannot go live until a person
has checked it. The folder in saved/ stays until you delete it.
"""
import json, pathlib, re, sys

R = pathlib.Path(__file__).resolve().parent.parent
SAVED, CONTENT = R / "saved", R / "content"


def read(p): return json.loads(p.read_text())


def write(p, o):
    """Keeps the file's own indent, so the change is easy to look over."""
    m = re.search(r"\n( +)\S", p.read_text()); p.write_text(json.dumps(o, ensure_ascii=False, indent=len(m[1]) if m else 1) + "\n")


def items(): return sorted(d.name for d in SAVED.iterdir() if (d / "put-back.json").exists())


def swap(o, now, then, after=None):
    """The same data with one sentence changed, or added after another one. Returns (data, how many times)."""
    if isinstance(o, dict): got = {k: swap(v, now, then, after) for k, v in o.items()}; return {k: v[0] for k, v in got.items()}, sum(v[1] for v in got.values())
    if isinstance(o, list):
        out, n = [], 0
        for v in o:
            x, c = swap(v, now, then, after); out.append(x); n += c
            if now is None and v == after: out.append(then); n += 1
        return out, n
    return (then, 1) if now is not None and o == now else (o, 0)


def back(name):
    d = SAVED / name; b = read(d / "put-back.json"); route = b["route"]; by_hand = []
    site = read(CONTENT / "site.json")
    if route in site["pages"]: sys.exit(f"{route} is already on the site.")
    (CONTENT / f"page-{name}.json").write_text((d / f"page-{name}.json").read_text())
    site["pages"][route] = b["site_pages"]; site["related"][route] = [r for r in b["related"] if r in site["pages"] or r[1:] not in items()]
    for r, place in b["related_on"].items():
        if r in site["related"]: site["related"][r].insert(place, route)
    for m in b["menu"]:
        cols = next(x for x in site["menu"] if x["id"] == m["menu"])["cols"]; col = next((c for c in cols if c["h"] == m["column"]), None)
        if col: col["l"].insert(m["place"], route)
        else: by_hand.append(f'content/site.json, menu: add "{route}" to a column (it was in "{m["column"]}")')
    write(CONTENT / "site.json", site)
    if b["easy_read"]:
        e = read(CONTENT / "easyread.json"); ids = [g["id"] for g in e["guides"]]
        e["guides"].insert(ids.index(b["easy_read_after"]) + 1 if b["easy_read_after"] in ids else len(ids), read(d / b["easy_read"])); write(CONTENT / "easyread.json", e)
    syn = read(CONTENT / "search-synonyms.json")
    for r, words in list(syn["pages"].items()):
        syn["pages"][r] = [w for w in words if w not in b["search_words"]]
        if not syn["pages"][r]: del syn["pages"][r]
    syn["pages"][route] = b["search_words"]; write(CONTENT / "search-synonyms.json", syn)
    for s in b["sentences"]:
        f = R / s["file"]; o, n = swap(read(f), s["now"], s["then"], s.get("after"))
        if n == 1: write(f, o)
        else: by_hand.append(f'{s["file"]}: the sentence has changed since. Add the link by hand: {s["then"]}')
    print(f"{route} is back, as a draft. Next: check every fact and price again, then python3 easy_sync.py and python3 tools/site_check.py.")
    for x in by_hand: print("BY HAND", x)
    # links to other pages that are still saved for later
    for n in items():
        if n != name and read(SAVED / n / "put-back.json")["route"] not in read(CONTENT / "site.json")["pages"] and f'(#/{n}' in (CONTENT / f"page-{name}.json").read_text(): print(f"BY HAND content/page-{name}.json links to /{n}, which is still saved for later: change that link, or put /{n} back too.")


if __name__ == "__main__":
    if sys.argv[1:2] == ["back"] and len(sys.argv) == 3 and sys.argv[2] in items(): back(sys.argv[2])
    elif sys.argv[1:]: sys.exit(__doc__)
    else:
        for n in items(): b = read(SAVED / n / "put-back.json"); print(f'{n:18} {b["site_pages"]["title"]} (saved {b["saved"]}{", with an Easy Read guide" if b["easy_read"] else ""})')
