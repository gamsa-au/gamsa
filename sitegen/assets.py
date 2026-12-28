"""Stylesheet, scripts and icons -> one cached file each, named by their content (so a browser may keep them for a year)."""
import hashlib, json, re
from .data import R

ICONS = {k: v for k, v in json.loads((R/"src/icons.json").read_text()).items() if not k.startswith("_")}
EASY_ICONS = json.loads((R/"src/easy-icons.json").read_text())

try: from rcssmin import cssmin
except ImportError: cssmin = None
try: from rjsmin import jsmin
except ImportError: jsmin = None


def icon(name, cls=""):
    if name not in ICONS: raise SystemExit(f"icon '{name}' is not in src/icons.json")
    return f'<svg class="i{" " + cls if cls else ""}" viewBox="0 0 24 24" aria-hidden="true" focusable="false">{ICONS[name]}</svg>'


def easy_icon(name):
    return f'<svg class="er-icon" viewBox="0 0 120 120" aria-hidden="true" focusable="false">{EASY_ICONS.get(name) or EASY_ICONS["doc"]}</svg>'


def _block(css, i):
    """The {...} block that starts at css[i] == '{' -> (inside, index after it)."""
    d = 0
    for j in range(i, len(css)):
        if css[j] == "{": d += 1
        elif css[j] == "}":
            d -= 1
            if not d: return css[i + 1:j], j + 1
    raise SystemExit("src/css: a { is never closed")


def _macro(css, name, fn):
    while (i := css.find(name + "{")) >= 0:
        inner, j = _block(css, i + len(name))
        css = css[:i] + fn(inner) + css[j:]
    return css


def _scope(rules, pre):
    """Put 'html.compact' (or another prefix) in front of every selector of a run of plain rules."""
    def one(m):
        out, depth, cur = [], 0, ""
        for ch in m[1].strip():   # split on commas that are not inside :is(...)
            if ch == "(": depth += 1
            elif ch == ")": depth -= 1
            if ch == "," and not depth: out.append(cur); cur = ""
            else: cur += ch
        out.append(cur)
        return ",".join(f"{pre} {s.strip()}" for s in out) + "{"
    return re.sub(r"([^{}]+)\{", one, rules)


def build_css():
    css = "\n".join(f.read_text() for f in sorted((R/"src/css").glob("*.css")))
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    # @compact{...}: the narrow header. For narrow windows, and for wide ones where the reader chose big text (site.js adds the class)
    css = _macro(css, "@compact", lambda x: "@media (max-width:59.99em){" + x + "}" + _scope(x, "html.compact"))
    # @snug{...}: the full header drawn tighter, for small laptops, half-width windows and tablets on their side; also for a little bigger text (head.js)
    css = _macro(css, "@snug", lambda x: "@media (min-width:60em) and (max-width:74.99em){" + x + "}" + _scope(x, "html.snug"))
    # @one{...}: one column at the top of the home page, for narrow windows and for big text on wider ones
    css = _macro(css, "@one", lambda x: "@media (max-width:50em){" + x + "}" + _scope(x, "html.one"))
    # @tight{...}: the phone header, also for big text on a phone or tablet (head.js adds the class; "mini" is the tightest step)
    css = _macro(css, "@tight", lambda x: "@media (max-width:32.75em){" + x + "}" + _scope(x, "html.tight"))
    # @wide{...}: contents column beside the words; not with very big text
    css = _macro(css, "@wide", lambda x: "@media (min-width:64em){" + _scope(x, "html:not(.ts150):not(.ts175)") + "}@media (min-width:96em){" + _scope(x, "html:is(.ts150,.ts175)") + "}")
    # "x :is(…)" is written "x *:is(…)" (the same thing) before it is made smaller: inside @container, rcssmin drops that space, which changes what the rule is about
    css = re.sub(r"[^{};]+\{", lambda m: re.sub(r"(?<=[\w\])*]) +:(?=[a-z])", " *:", m[0]), css)
    return cssmin(css) if cssmin else css


def build_js(name):
    js = (R/"src/js"/name).read_text()
    return jsmin(js) if jsmin else js


def hashed(folder, name, ext, text):
    """(served path, text) with the content's hash in the name."""
    return f"/{folder}/{name}.{hashlib.sha256(text.encode()).hexdigest()[:12]}.{ext}", text
