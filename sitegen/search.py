"""The search list: every page and its sections, read from the finished pages, so nothing has to be kept in step by hand."""
import html, json, re
from . import data as D, parts as X
from .layout import PAGES
from .text import href

_STOP = set("""a an and are am at be been but by can could do does for from get got had has have how i if in into is it its may me more most my no not of on or our out over
 some than that the their them then there these they this to up us was we were what when where which who will with would you your also any each one two page see other about only""".split())
KIND = {"m": "Medicine", "g": "Guide", "e": "Easy Read", "s": "Supply", "x": "This site", "c": "Clinicians"}
# questions people type, and the page that answers them. Everyday words and misspellings are in content/search-synonyms.json.
ASK = {"/where-to-start": ["start hormones", "starting hormones", "start hormone", "starting hormone", "how to start", "start hrt", "starting hrt", "where do i start", "hrt", "first appointment", "first visit", "informed consent", "begin hormones", "beginning hormones", "get on hormones", "gender clinic"],
       "/diy-hormones": ["diy", "diy hormones", "without a prescription", "no prescription", "clean needles", "clean needle", "needle exchange", "needle and syringe", "free needles", "sharps disposal", "hormones online", "buying hormones", "import hormones", "black market", "grey market"],
       "/terminology": ["terminology", "glossary", "words", "words and terms", "pronoun", "pronouns"], "/using": ["how to use", "how do i use"], "/using/patches": ["patch", "patches", "patch falls off"], "/using/gel": ["gel", "gels", "cream"],
       "/using/injecting-at-home": ["injection at home", "injections at home", "inject at home", "injecting at home", "home injection", "home injections", "self injection", "self inject", "inject myself", "inject yourself", "injection", "injections", "inject"],
       "/supply": ["shortage", "shortages", "out of stock", "supply", "cant find", "cannot find", "cant get", "unavailable", "back order"], "/costs": ["cost", "costs", "price", "prices", "how much", "pbs", "co payment", "copayment", "cheap", "cheaper", "afford"],
       "/monitoring": ["blood test", "blood tests", "bloods", "levels", "pathology", "lab results"], "/monitoring/results": ["test results", "my results", "read results", "units", "pmol", "pg ml"], "/doses": ["dose", "doses", "dosage", "how much estradiol should"],
       "/pharmacy": ["pharmacy", "pharmacist", "chemist", "lost script", "ran out", "run out", "emergency supply", "deadname", "label name"], "/parents": ["my child", "my kid", "teenager", "under 18", "puberty"], "/ally-guide": ["my partner", "supporting someone", "helping a friend"],
       "/resources": ["crisis", "help line", "helpline", "support group", "medicare", "surgery fund"], "/clinician-guide": ["prescriber", "for doctors"], "/clinicians": ["clinician", "clinicians", "nurse", "training package", "sop"],
       "/costs/paying-less": ["safety net", "pbs safety net", "safety net card", "closing the gap", "ctg", "60 day", "60 day script"],
       "/starting-hormones": ["wpath", "soc 8", "gp guide", "shared care"], "/related-care": ["fertility", "surgery", "prep", "contraception", "emergency contraception", "morning after pill", "plan b", "pregnant", "pregnancy", "egg freezing", "sperm"], "/feedback": ["contact", "feedback", "mistake", "email"], "/privacy": ["privacy", "cookies", "tracking"], "/easy": ["easy read", "easy english"]}


def _txt(h):
    h = re.sub(r'<(svg|script|style|template|button|form|dialog)\b.*?</\1>|<span class="sr">.*?</span>|<sup class="cite">.*?</sup>', " ", h, flags=re.S)
    return re.sub(r"\s+([.,;:!?)])", r"\1", re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h)))).strip()


def _kind(u):
    if u.startswith("/medicines"): return "m"
    if u.startswith("/easy"): return "e"
    if u in ("/supply", "/sightings", "/alerts", "/pharmacy-reports"): return "s"
    a = (PAGES.get("/" + u.strip("/").split("/")[0]) or {}).get("area", "")
    return "c" if a == "clin" else "x" if a == "about" else "g"


def index(out):
    """-> JSON text for the browser: pages (kind, title, address, description, sections) and the everyday words."""
    syn = json.loads((D.R/"content/search-synonyms.json").read_text())
    ask = {k: list(v) for k, v in ASK.items()}
    for r, ps in syn["pages"].items(): ask.setdefault(href(r), []).extend(ps)
    for m in X.MEDS.values(): ask.setdefault("/medicines/" + m["id"], []).extend([b.lower() for b in m.get("brands") or []] + [m["name"].lower(), m["generic"].lower()])
    rows = []
    for u, page in out.items():
        if u in ("/", "/404", "/search", "/changes"): continue
        body = page[page.index("<main"):page.index("</main>")]
        body = re.sub(r'<nav\b.*?</nav>|<aside\b.*?</aside>|<details class="toc-m">.*?</details>|<details class="refs".*?</details>', " ", body, flags=re.S)
        h1 = _txt(re.search(r"<h1[^>]*>(.*?)</h1>", body, re.S)[1])
        d = re.sub(r"^GAMSA \(.*?\):\s*", "", html.unescape(re.search(r'<meta name="description" content="([^"]*)"', page)[1]))
        parts = re.split(r'(?=<section class="(?:sec|er-sec|sg)\b|<details class="fold[^"]*" id=)', body)
        secs, seen = [], set(re.findall(r"[a-z0-9]{3,}", (h1 + " " + d).lower()))
        for p in parts[1:]:
            i = re.search(r'\bid="([^"]+)"', p[:p.index(">") + 1]); hd = re.search(r"<h([23])[^>]*>(.*?)</h\1>", p, re.S)
            if not hd: continue
            t = _txt(p[hd.end():]); hw = _txt(hd[2])
            ws = sorted({w for w in re.findall(r"[a-z0-9][a-z0-9.]*[a-z0-9]", t.lower()) if len(w) > 2 and w not in _STOP} - set(re.findall(r"[a-z0-9]+", (hw + " " + t[:170]).lower())))
            secs.append([i[1] if i else "", hw, t[:170].rsplit(" ", 1)[0] if len(t) > 170 else t, " ".join(ws)])
        rows.append([_kind(u), h1, u, d, secs, sorted(set(ask.get(u, [])))])
    words = {k: v for k, v in syn["words"].items() if k != v}
    return json.dumps({"k": KIND, "p": rows, "w": words, "a": syn["whole"]}, ensure_ascii=False, separators=(",", ":"))
