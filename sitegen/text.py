"""Content markup -> HTML.

Content files use a small markup: **bold**, `code`, [words](#/page) links, and [3] or [3, 7] or [4, p33] for references.
Page(...) keeps what has to be remembered across one page: which medicines were already linked, which words were already
explained, whether "Pharmaceutical Benefits Scheme" was already spelled out, and which references were used.
"""
import html, re
from . import data as D
from .assets import icon

esc = lambda s: html.escape(str(s if s is not None else ""), quote=True)
_MONTH = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def day(iso, long=False):
    """'2026-12-07' -> '7 Dec 2026' (or '7 December 2026')."""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(iso or ""))
    if not m: return str(iso or "")
    t = f"{int(m[3])} {_MONTH[int(m[2]) - 1]} {m[1]}"
    return D._longdate(t) if long else t


def href(h):
    """Content links are written #/page or #/med/<id>, with an optional #anchor -> real addresses."""
    h = str(h)
    if h.startswith("#/"):
        h = h[1:]
        if h.startswith("/med/"): h = "/medicines/" + h[5:]
        p, _, a = h.partition("#")
        f = (D.SPL.get(p) or {}).get("fwd", {}).get(a)
        if f: h = f[0] + "#" + f[1]
    return h


FILE_RX = re.compile(r"\.(pdf|zip)$", re.I)


def file_meta(u, pages=None):
    f = D.FILES.get(u.split("#")[0])
    if not f: return ""
    n = f.get("pages") or pages
    n = (f"{n} page" + ("" if str(n) == "1" else "s")) if str(n or "").isdigit() else (n or "")
    return ", ".join(x for x in (f["type"], n, f["size"]) if x)


def plain(t):
    t = re.sub(r"\[(?!\d[\d,\s]*\])([^\]]+)\]\([^)]*\)", r"\1", str(t or ""))
    t = re.sub(r"\s*\[\d+(?:\s*,[^\]]*)*\]", "", t)
    t = re.sub(r"<[^>]+>", " ", t).replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", t).strip()


def sentence(t, n=158):
    t = plain(t)
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(",;:—- ") + "…"


def first(t, n=160):
    t = plain(t); m = re.match(r"(.+?[.!?])(?:\s|$)", t)
    return sentence(m[1] if m else t, n)


def slug(t):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", plain(t).lower())).strip("-")


# the first time a medicine with its own page is named in a section, the name links to that page
_MEDL = [("estradiol and norethisterone patches|estalis", "estalis-patches"), ("kliogest|kliovance", "kliogest-kliovance"), ("trisequens", "trisequens"),
         ("femoston", "femoston"), ("angeliq", "angeliq"), ("spironolactone|aldactone|spiractin", "spironolactone"),
         ("cyproterone acetate|cyproterone|androcur", "cyproterone-acetate"), ("bicalutamide|cosudex", "bicalutamide"),
         ("estradiol patches|estradiol patch|estradot|estraderm mx|estraderm", "estradiol-patches"), ("estradiol gel|estrogel|sandrena", "estradiol-gel"),
         ("estradiol tablets|estradiol tablet|progynova|zumenon", "estradiol-tablets"), ("micronised progesterone|prometrium|utrogestan", "micronised-progesterone"),
         ("testosterone undecanoate|reandron", "testosterone-undecanoate"), ("testosterone enantate|testosterone esters|sustanon|primoteston depot|primoteston", "testosterone-esters"),
         ("testosterone gel|testogel|testavan", "testosterone-gel"), ("testosterone cream|androforte", "testosterone-cream"), ("gnrh analogues|gnrh analogue", "gnrh-analogues"),
         ("finasteride", "finasteride"), ("minoxidil", "minoxidil-topical"), ("isotretinoin", "isotretinoin"), ("doxycycline", "doxycycline"), ("norethisterone", "norethisterone"),
         ("medroxyprogesterone acetate|medroxyprogesterone", "medroxyprogesterone-acetate"),
         ("levonorgestrel iud|levonorgestrel intrauterine device|levonorgestrel|mirena", "levonorgestrel-iud"), ("vaginal oestrogen", "vaginal-oestrogen")]
_IDS = {m["id"] for m in D.medinfo["medicines"]}
_MEDL = [x for x in _MEDL if x[1] in _IDS]
_MRX = re.compile(r"(?<![\w-])(" + "|".join(x[0] for x in _MEDL) + r")(?![\w-])", re.I)
_MOF = {n: i for ns, i in _MEDL for n in ns.split("|")}
# words from the Easy Read word list that get a dotted underline and a meaning on tap, the first time on a page
_WORDS = ["PBS", "Co-payment", "Concession card", "Safety Net", "E-script", "Brand premium", "Closing the Gap", "PATS", "Telehealth", "60-day", "Referral", "NHMRC"]
WORDDEF = {w["w"].lower(): w for w in D.content["easyread"]["wordlist"] if w["w"] in _WORDS}
_WRX = re.compile(r"(?<![\w-])(" + "|".join(re.escape(w).replace(r"\-", "[- ]?") for w in _WORDS if w.lower() in WORDDEF) + r")(?![\w-])", re.I)

_PBS_LINE = re.compile(r"^PBS information \(not GAMSA[’']s own\):\s*")
_PBS_LONG = re.compile(r"^(.*?)\.?\s*Source: Pharmaceutical Benefits Scheme \(PBS\) Schedule, reproduced with permission of the Australian Government "
                       r"Department of Health, Disability and Ageing\. Extracted from www\.pbs\.gov\.au on (.+?)\.?\s*$", re.S)


class Page:
    def __init__(self, own=None, link=True):
        self.own, self.link, self.meds, self.words, self.pbs, self.pbs_dates = own, link, set(), set(), False, []

    def section(self):
        """A new section: medicine names may link again."""
        self.meds = set()

    def __call__(self, t, auto=True):
        """Inline markup -> HTML."""
        if "Pharmaceutical Benefits Scheme" in str(t): self.pbs = True
        s = esc(t)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"`([^`<]+)`", r"<code>\1</code>", s)
        s = re.sub(r"\[(?!\d[\d,\s]*\])([^\]]+)\]\(([^)\s]+)\)", self._link, s)
        s = self._cites(s)
        if auto and self.link: s = self._auto(s)
        return s

    def _link(self, m):
        t, u = m[1], html.unescape(m[2])
        if u.startswith("http"): return f'<a href="{esc(u)}" class="ext" target="_blank" rel="noopener">{t}<span class="sr"> (opens in a new tab)</span></a>'
        u = href(u)
        if FILE_RX.search(u):
            meta = file_meta(u); t2 = re.sub(r"\s*\((?:PDF|ZIP|zip file)[^)]*\)\s*$", "", t)
            return f'<a href="{esc(u)}" class="file" download>{t2}' + (f' <span class="meta">({esc(meta)})</span>' if meta else "") + "</a>"
        q = re.match(r"/medicines/([a-z0-9-]+)", u)
        if q: self.meds.add(q[1])
        return f'<a href="{esc(u)}">{t}</a>'

    @staticmethod
    def _cites(s):
        def one(n): return f'<a href="#ref-{n}" aria-label="Reference {n}">{n}</a>'
        def at(a, x):   # a page or section number: read out, and shown in the box that opens; the list at the end names them all
            return re.sub(r' data-p="([^"]*)"', lambda m: f' data-p="{m[1]}, {x}"', a, count=1) if " data-p=" in a else a.replace("<a ", f'<a data-p="{x}" ', 1)
        def rep(m):
            parts, nums = [], []
            for g in re.findall(r"\[([^\]]+)\]", m[0]):
                for x in g.split(","):
                    x = x.strip()
                    if x.isdigit(): parts.append(one(x)); nums.append(int(x))
                    elif parts: parts[-1] = at(parts[-1], x)
            parts = [t for _, t in sorted(zip(nums, parts), key=lambda y: y[0])]   # smallest number first
            # the full stop or comma after a reference stays on the same line as the number and the word before it
            return '<sup class="cite">\u2060' + '<span aria-hidden="true">,</span>'.join(parts) + "</sup>"
        return re.sub(r"(?:\s*\[\d+(?:\s*,\s*[^\]\[<>]*)*\])+", rep, s)

    def _auto(self, s):
        parts, depth = re.split(r"(<[^>]+>)", s), 0
        for i, p in enumerate(parts):
            if p.startswith("<"):
                if re.match(r"<(a|sup|code)[\s>]", p): depth += 1
                elif re.match(r"</(a|sup|code)>", p): depth -= 1
                continue
            if depth or not p.strip(): continue
            def med(m):
                i_ = _MOF[re.sub(r"\s+", " ", m[1].lower())]
                if i_ == self.own or i_ in self.meds or re.search(r"(oral|estradiol and|and) $", p[max(0, m.start() - 14):m.start()], re.I): return m[0]
                self.meds.add(i_); return f'<a href="/medicines/{i_}">{m[1]}</a>'
            p2 = _MRX.sub(med, p)
            out = []
            for j, q in enumerate(re.split(r"(<a [^>]*>.*?</a>)", p2)):
                if j % 2: out.append(q); continue
                def word(m):
                    k = next((k for k in WORDDEF if re.sub(r"[- ]", "", k) == re.sub(r"[- ]", "", m[1].lower())), None)
                    if not k or k in self.words: return m[0]
                    if WORDDEF[k]["w"].isupper() and m[1] != WORDDEF[k]["w"]: return m[0]
                    self.words.add(k)
                    return f'<button type="button" class="term" data-w="{esc(WORDDEF[k]["d"])}">{m[1]}</button>'
                out.append(_WRX.sub(word, q))
            parts[i] = "".join(out)
        return "".join(parts)

    def para(self, t, cls=""):
        """A paragraph. The PBS credit lines written in the content ("PBS information (not GAMSA's own): ...") are collected
        and shown once, at the end of the page (pbs_credit), not after every section."""
        m = _PBS_LINE.match(t)
        if m:
            b = t[m.end():]; L = _PBS_LONG.match(b)
            self.pbs_dates.append((L[1], L[2]) if L else (b, "")); return ""
        return f"<p{' class=' + chr(34) + cls + chr(34) if cls else ''}>{self(t)}</p>"

    def pbs_credit(self, more=()):
        """The dated credit the Department asks for (permission of 6 Nov 2026): once per page, wherever PBS Schedule text is used."""
        L = list(self.pbs_dates) + list(more)
        if not L: return ""
        dates = []
        for _, d in L:
            if d and d not in dates: dates.append(d)
        what = [w for w, _ in L if w]
        name = "PBS Schedule" if self.pbs else "Pharmaceutical Benefits Scheme (PBS) Schedule"
        w = what[0] if len(what) == 1 else "the PBS item numbers, listings, restriction wording, brands and prices on this page"
        w = re.sub(r"\bin this section\b", "on this page", w)
        w = w[:1].upper() + w[1:]
        return (f'<p class="pbs-credit"><strong>From the PBS:</strong> {self(w.rstrip("."), auto=False)}. Source: {name}, www.pbs.gov.au, extracted {esc(" and ".join(dates))}; '
                "reproduced with permission of the Australian Government Department of Health, Disability and Ageing. The rest of this page is GAMSA’s own explanation.</p>")


_TERM = re.compile(r'(\(?<button type="button" class="term"[^>]*>[^<]*</button>(?:<sup class="cite">.*?</sup>)?[.,;:)!?’”]*)')


def term_ends(h):
    """A comma, full stop or bracket stays on the same line as the glossary word it belongs to (Safari and Firefox would let it start the next line)."""
    return _TERM.sub(lambda m: m[0] if m[0].startswith("<button") and m[0].endswith("</button>") else f'<span class="nw">{m[0]}</span>', h)


_PHONE = re.compile(r"(?<![\d(,.–-])(0477 13 11 14|1[38]00 \d{3} \d{3}|1[38]00 \d\d \d{4}|13 \d\d \d\d|13 \d{4}|131 \d{3}|\(0[2-8]\) \d{4} \d{4}|000)(?![\d–-]|[.,]\d)")   # 0477 13 11 14 is Lifeline by text message


def phone_links(h):
    """Every phone number in the words of a page opens the dialler when tapped (not inside links, buttons, headings, form fields or the reference list)."""
    if '<details class="refs"' in h:
        a, b = h.split('<details class="refs"', 1); r, c = b.split("</details>", 1)
        return phone_links(a) + '<details class="refs"' + r + "</details>" + phone_links(c)
    out, depth = [], 0
    for p in re.split(r"(<[^>]+>)", h):
        if p.startswith("<"):
            m = re.match(r"<(/?)(a|button|h[1-6]|summary|script|style|option|textarea|svg|label|legend|code)\b", p)
            if m and not p.endswith("/>"): depth += -1 if m[1] else 1
        elif not depth and p:
            p = _PHONE.sub(lambda m: f'<a href="{"sms" if m[0].startswith("04") else "tel"}:{re.sub(r"[^0-9]", "", m[0])}">{m[0]}</a>', p)
        out.append(p)
    return "".join(out)


def references(refs, body="", title="References"):
    """The list at the end of a page. `body` is the page so far: the pages it cites in a long source are listed with that source."""
    if not refs: return ""
    lis, pages = "", {}
    for loc, n in re.findall(r'<a data-p="([^"]*)" href="#ref-(\d+)"', body):
        for a, b in re.findall(r"(\d+)(?:[\u2013-](\d+))?", loc): pages.setdefault(int(n), set()).add((int(a), int(b or a)))
    for r in refs:
        u = r.get("url", ""); t = esc(r.get("text", ""))
        if u.startswith("/"): t += f' <a href="{esc(u)}" class="file" download>Download <span class="meta">({esc(file_meta(u))})</span></a>'
        elif u: t += f' <a href="{esc(u)}" class="ext" target="_blank" rel="noopener">{esc(re.sub(r"^www[.]", "", u.split("/")[2]))}<span class="sr"> (opens in a new tab)</span></a>'
        if r["n"] in pages: t += ' <span class="meta">Pages cited here: ' + ", ".join(f"{a}" if a == b else f"{a}\u2013{b}" for a, b in sorted(pages[r["n"]])) + ".</span>"
        lis += f'<li id="ref-{r["n"]}" tabindex="-1">{t}</li>'
    return (f'<details class="refs" id="references"><summary><h2>{title} <span class="count">{len(refs)}</span></h2>{icon("chev", "chev")}</summary><ol>{lis}</ol></details>')
