"""Wording and references that more than one page uses, kept once in content/shared.json.

In any content file:
  {{S:name}}   puts in the shared text called "name". On its own in a list, a shared list is spread into it.
In content/medicines.json only:
  [@key]       cites the shared reference called "key" ([@key, p24] adds a page). It gets the page's next free number.
  [@pi]        cites the page's own product information. "own": {"pi": [2, 3]} says which of its references that means.
A page's own references keep the numbers they have in the file. Shared ones are added after them, in the order they are cited.
The checks in scraper/ read the pages through load(), so they see the same text a reader does.
"""
import json, pathlib, re

R = pathlib.Path(__file__).resolve().parent.parent
_S = re.compile(r"\{\{S:([a-z0-9-]+)(?:\.([a-z]+))?\}\}")
_KEY = re.compile(r"\[@([a-z0-9-]+)((?:\s*,[^\]\[<>]*)?)\]")


def _snippet(name, part, texts):
    if name not in texts: raise SystemExit(f"FAIL: content/shared.json has no text called {name}")
    v = texts[name]
    return v[part] if part else v


def _fill(x, texts):
    """Put the shared texts in. Shared text can use other shared text."""
    if isinstance(x, str):
        while True:
            m = _S.search(x)
            if not m: return x
            v = _snippet(m.group(1), m.group(2), texts)
            if not isinstance(v, str): raise SystemExit(f"FAIL: shared text {m.group(1)} is a list, so it must stand alone in a list")
            x = x[:m.start()] + v + x[m.end():]
    if isinstance(x, list):
        out = []
        for y in x:
            m = _S.fullmatch(y.strip()) if isinstance(y, str) else None
            v = _snippet(m.group(1), m.group(2), texts) if m else None
            out += _fill(v, texts) if isinstance(v, list) else [_fill(y, texts)]
        return out
    if isinstance(x, dict): return {k: _fill(v, texts) for k, v in x.items()}
    return x


def expand(med, shared):
    """One medicine page with its shared text and references filled in."""
    m = _fill(med, shared["text"])
    refs = [dict(r) for r in m.get("references", [])]
    num, own = {}, m.get("own") or {}

    def sub(x):
        if isinstance(x, str):
            def one(g):
                k, tail = g.group(1), g.group(2)
                if k in own: return "".join(f"[{n}{tail}]" for n in own[k])
                if k not in num:
                    if k not in shared["refs"]: raise SystemExit(f"FAIL: {med.get('id')}: content/shared.json has no reference called {k}")
                    refs.append(dict(shared["refs"][k], n=len(refs) + 1)); num[k] = len(refs)
                return f"[{num[k]}{tail}]"
            return _KEY.sub(one, x)
        if isinstance(x, list): return [sub(y) for y in x]
        if isinstance(x, dict): return {k: (v if k == "references" else sub(v)) for k, v in x.items()}
        return x
    m = sub(m)
    m["references"] = refs
    return m


def fill(x, root=R):
    """Any other content file with its {{S:name}} texts put in (those pages keep their own reference lists)."""
    return _fill(x, json.loads((root/"content/shared.json").read_text())["text"])


def load(root=R):
    """content/medicines.json, filled in: {"reviewed": ..., "medicines": [...]}."""
    d = json.loads((root/"content/medicines.json").read_text())
    s = json.loads((root/"content/shared.json").read_text())
    return dict(d, medicines=[expand(m, s) for m in d["medicines"]])
