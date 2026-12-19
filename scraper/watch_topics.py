"""What the clinical-update watch robot (watch.py) looks for, and which gamsa.au pages each find may affect.

Added 19 Dec 2026 (Ted: "I can't tell when there are relevant clinical updates, make this more obvious").
An item the robot finds is CLINICAL when it names one of GAMSA's medicines or one of its care topics below (a TGA
warning about finasteride, a change to the NHMRC guidelines). Anything that only matches a generic word in GENERIC
(the word "shortage" or "hormone" on its own) is ROUTINE: it is listed at the bottom of a clinical issue, or just in the
run's Summary page, and never emailed on its own.

To add a medicine or page: add its name to the right pattern, or a new entry to TOPICS. Every page path must be one that
gamsa.au has (scraper/tests/test_watch.py checks them against dist/sitemap.xml).
"""
import re

SITE = "https://gamsa.au"

# key, label used in the issue title, pattern (case-insensitive), pages that may need a look: (path, name)
TOPICS = [
    ("finasteride", "Finasteride", r"finasteride|dutasteride|propecia|proscar|avodart", [
        ("/medicines/finasteride", "Finasteride"), ("/doses/androgen-blockers", "Doses: androgen blockers")]),
    ("testosterone", "Testosterone", r"testosteron|reandron|testogel|androforte|primoteston|nebido|sustanon|testim|tostran|androderm", [
        ("/medicines/testosterone-esters", "Testosterone injections"), ("/medicines/testosterone-undecanoate", "Testosterone undecanoate"),
        ("/medicines/testosterone-gel", "Testosterone gel"), ("/medicines/testosterone-cream", "Testosterone cream"),
        ("/doses/testosterone", "Doses: testosterone"), ("/monitoring/testosterone", "Monitoring: testosterone")]),
    ("oestrogen", "Oestrogen", r"o?estradiol|o?estrogen|estradot|estraderm|climara|sandrena|estrogel|progynova|zumenon|estalis|femoston|kliogest|kliovance|trisequens|angeliq|premarin|menopausal hormone|hormone replacement therapy", [
        ("/medicines/estradiol-patches", "Estradiol patches"), ("/medicines/estradiol-tablets", "Estradiol tablets"),
        ("/medicines/estradiol-gel", "Estradiol gel"), ("/doses/oestrogen", "Doses: oestrogen"), ("/monitoring/estradiol", "Monitoring: estradiol")]),
    ("progestogens", "Progestogens", r"progesteron|progestogen|norethisterone|medroxyprogesterone|prometrium|utrogestan|provera|primolut|levonorgestrel|mirena", [
        ("/medicines/micronised-progesterone", "Micronised progesterone"), ("/medicines/norethisterone", "Norethisterone"),
        ("/medicines/medroxyprogesterone-acetate", "Medroxyprogesterone"), ("/medicines/levonorgestrel-iud", "Levonorgestrel IUD"), ("/doses/progestogens", "Doses: progestogens"),
        ("/monitoring/blockers-and-progesterone", "Monitoring: blockers and progesterone")]),
    ("androgen-blockers", "Androgen blockers", r"spironolacton|aldactone|cyproterone|androcur|bicalutamide|casodex", [
        ("/medicines/spironolactone", "Spironolactone"), ("/medicines/cyproterone-acetate", "Cyproterone acetate"),
        ("/doses/androgen-blockers", "Doses: androgen blockers"), ("/monitoring/blockers-and-progesterone", "Monitoring: blockers and progesterone")]),
    ("puberty-blockers", "Puberty blockers", r"gnrh|goserelin|zoladex|leuprorelin|lucrin|eligard|triptorelin|decapeptyl|histrelin|supprelin|puberty[- ](suppress|block)", [
        ("/medicines/gnrh-analogues", "GnRH analogues"), ("/doses/puberty-blockers", "Doses: puberty blockers"), ("/parents", "For parents")]),
    ("add-on", "Add-on medicines", r"isotretinoin|roaccutane|minoxidil|rogaine", [
        ("/medicines/isotretinoin", "Isotretinoin"), ("/medicines/minoxidil-topical", "Topical minoxidil"), ("/add-on-therapies", "Add-on therapies")]),
    ("care", "Gender-care guidance", r"trans and gender diverse|gender[- ]diverse|gender[- ]affirming|gender dysphoria|gender incongruence|transgender|non-binary|cross-sex|standards of care|auspath|pathways (trial|study)|cass review|gender (service|clinic|medicine)", [
        ("/clinician-guide", "Clinician guide"), ("/starting-hormones", "Starting hormones"), ("/where-to-start", "Where to start"),
        ("/parents", "For parents"), ("/resources", "Resources")]),
]

# Words that only add pages to an item that is already clinical.
EXTRA = [
    (r"shortage|supply|discontinu|out of stock|unavailable", [("/supply", "Supply")]),
    (r"\bPBS\b|pharmaceutical benefits|authority|subsid|safety net|schedule of", [("/costs/pbs-medicines", "Costs: PBS medicines")]),
]

# Generic words: on their own they make an item ROUTINE (worth a glance, never an email).
GENERIC = r"puberty|gender|\btrans\b|hormone|shortage|doxycycline|retinoid"

# Emails with these subjects list every medicine in short supply that week. The Supply page already follows the TGA's shortage
# database every day, so such a report is routine unless its own subject names a GAMSA medicine.
ROUTINE_SUBJECT = re.compile(r"shortages? information report|medicine shortages report", re.I)

_TOPICS = [(k, label, re.compile(p, re.I), pages) for k, label, p, pages in TOPICS]
_EXTRA = [(re.compile(p, re.I), pages) for p, pages in EXTRA]
# Everything GAMSA treats as clinical (shortage alerts name every medicine in short supply, so that feed uses only this).
CLINICAL = re.compile("|".join(p for _, _, p, _ in TOPICS), re.I)
# Everything the robot picks up at all.
KEYWORDS = re.compile(CLINICAL.pattern + "|" + GENERIC, re.I)


def topics_in(text):
    """The topics (key, label, pattern, pages) that a piece of text is about, in table order."""
    return [t for t in _TOPICS if t[2].search(text or "")]


def is_clinical(text):
    return bool(CLINICAL.search(text or ""))


def pages_for(text, source=""):
    """[(path, name)] that an item may affect: its topics' pages, then supply or PBS pages if it mentions them. No repeats."""
    out, seen = [], set()
    def add(pages):
        for p in pages:
            if p[0] not in seen:
                seen.add(p[0]); out.append(p)
    for _, _, _, pages in topics_in(text):
        add(pages)
    if out:
        for rx, pages in _EXTRA:
            if rx.search(f"{text} {source}"):
                add(pages)
    return out
