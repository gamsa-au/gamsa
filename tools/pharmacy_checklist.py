#!/usr/bin/env python3
"""Makes the printable pharmacy visit checklist (static/allies/pharmacy-visit-checklist.pdf). Version 2.0, 27 Dec 2026.

  python3 tools/pharmacy_checklist.py      # needs playwright (with Chromium), pymupdf and segno

To change it: edit the words below, set VERSION, VERSION_DATE and (after reading the sources again) READ, run this, look at
the page, then run python3 tools/site_check.py. The two co-payment amounts come from content/costs.json by themselves.
Each line is (words, source numbers). The numbers are places in SOURCES, counted from 1. Words between ** are bold.
Each tick box works on screen, and its name for screen readers is made from the same words, so the two cannot differ.
"""
import html, json, os, pathlib, re, sys
import pymupdf as fitz, segno
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import pdf_a11y, pdf_brand
OUT = ROOT / "static/allies/pharmacy-visit-checklist.pdf"
VERSION, VERSION_DATE, READ = "2.0", "27 December 2026", "27 December 2026"
PBS = json.loads((ROOT / "content/costs.json").read_text(encoding="utf-8"))["pbsFigures"]

SOURCES = [
    ("Australian Digital Health Agency. Electronic prescriptions", "https://www.digitalhealth.gov.au/initiatives-and-programs/electronic-prescriptions"),
    ("Services Australia. How to get PBS medicines", "https://www.servicesaustralia.gov.au/how-to-get-pbs-medicines"),
    ("Australian Commission on Safety and Quality in Health Care. National standard for labelling dispensed medicines (2021), p. 19", "https://www.safetyandquality.gov.au/sites/default/files/2021-08/labelling2-publish-web-072aug21.pdf"),
    ("Australian Pharmacist. Top tips for supporting transgender patients (2022)", "https://www.australianpharmacist.com.au/top-tips-supporting-transgender-patients/"),
    ("PBS. Fees, patient contributions and Safety Net thresholds", "https://www.pbs.gov.au/healthpro/explanatory-notes/front/fee"),
    ("PBS. Frequently asked questions", "https://www.pbs.gov.au/general/faq"),
    ("Healthdirect. Testogel", "https://www.healthdirect.gov.au/medicines/brand/snomed/3232011000036108/testogel"),
    ("Healthdirect. Testavan", "https://www.healthdirect.gov.au/medicines/brand/snomed/1319231000168104/testavan"),
    ("PBS. Closing the Gap PBS Co-payment Program", "https://www.pbs.gov.au/publication/factsheets/closing-the-gap-pbs-co-payment-measure"),
    ("TGA. Substitution approval extended for HRT patch shortages (23 January 2026)", "https://www.tga.gov.au/safety/shortages-and-supply-disruptions/medicine-shortages/medicine-shortage-alerts/substitution-approval-extended-hrt-patch-shortages"),
    ("TGA. About the shortage of transdermal HRT patches (1 December 2026)", "https://www.tga.gov.au/safety/shortages-and-supply-disruptions/medicine-shortages/major-or-ongoing-medicine-shortages/about-shortage-transdermal-hrt-patches"),
    ("South Australia. Controlled Substances (Poisons) Regulations 2026, regulation 22(2)(f)", "https://www.legislation.sa.gov.au/_legislation-documents/lz/c/r/controlled-substances-poisons-regulations-2026/current/2026.15.auth.pdf"),
    ("Services Australia. PBS Safety Net thresholds", "https://www.servicesaustralia.gov.au/pbs-safety-net-thresholds"),
    ("Department of Health, Disability and Ageing. Eligibility for 60-day prescriptions", "https://www.health.gov.au/cheaper-medicines/60-day-prescriptions"),
]
LEFT = [
    ("Before you go", [
        "The prescription: on paper, or electronic (a token on a phone, or an Active Script List) [1]",
        "Medicare card, and a concession, Health Care or PBS Safety Net card if there is one [2]",
        "The medicine’s name, brand and strength (a photo of the box is enough)"]),
    ("If you are collecting for someone else", [
        "Check they are happy for you to collect it. Ask which name is on the script, and which name they use",
        "Take their Medicare card details, and their concession or Safety Net card details. Without them, the pharmacy may charge the full price [2]",
        "Be ready to sign for it [2]"]),
    ("At the counter", [
        "Ask for the name the person uses to go on the label [3]. The script itself may still show the name Medicare has [4]",
        "Ask if this is the PBS price (the price the government helps pay). It is up to {general} a script, or {conc} with a concession card [5], plus any extra charge for the brand [6]",
        "If you are offered a different brand, ask: “Is it the same medicine, the same strength and the same dose?” **Take care with gels.** Testogel is 1% and Testavan is 2%, so the number of pumps is not the same [7][8]",
        "Aboriginal and Torres Strait Islander people: ask if you are registered for Closing the Gap. It lowers or removes the PBS charge. The pharmacy can check, and a GP can register you [9]",
        "Ask how many repeats are left, and where the next one is: on paper, as a new token, or on the Active Script List [1]"]),
]
RIGHT = [
    ("If it is out of stock", [
        "Ask when more is due, and whether they can order it in",
        "Check gamsa.au/supply for shortages and pharmacy stock reports. Ring other pharmacies before you travel",
        "**Estradiol patches:** until 28 February 2027 [10], the pharmacist can swap to another brand, or to more patches of a lower strength, that give the same dose each day. No new script is needed. Ask if it will cost more [11]",
        "**Any other change** of strength, or a different medicine: ring the prescriber before you accept it",
        "**Run out, with no script?** Ask about a small emergency supply. In South Australia this is usually up to 3 days’ worth, and the pharmacist decides [12]"]),
    ("Afterwards", [
        "Write down when the next supply or injection is due",
        "Store the medicine the way the label says",
        "Paid full price because a card was missing? Keep the receipt. You can claim a refund from Services Australia [2]",
        "Once your family’s PBS total for the year reaches the Safety Net amount (see gamsa.au/costs), ask for a Safety Net card. Scripts then cost less, or nothing with a concession card [13]. Extra brand charges do not count [6]",
        "At the next appointment, ask the **prescriber** about a 60-day script: two months of medicine for one payment [14]"]),
]
NUMBERS = [("QLife: LGBTIQ+ peer support, 3pm to 9pm every day", "1800 184 527"),
           ("1800MEDICARE: talk to a registered nurse at any hour", "1800 633 422"),
           ("Translating and Interpreting Service", "131 450")]
BOX = "**Do not** change, skip or top up doses, and do not swap medicines on your own. If something seems wrong, ring the prescriber or pharmacist. In an emergency call **000**."

def money(v): return "$" + str(v).lstrip("$")
FILL = {"{general}": money(PBS["general_copay"]), "{conc}": money(PBS["conc_copay"])}

def fill(t):
    for k, v in FILL.items(): t = t.replace(k, v)
    return t

def rich(t):
    """Words to HTML: bold, source numbers (kept on the line of the word before them) and links to gamsa.au pages."""
    t = html.escape(fill(t), quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(\S+)\s*((?:\[\d+\])+)([.,]?)", r'<span class="nb">\1<sup>\2</sup>\3</span>', t)
    return re.sub(r"gamsa\.au/(\w+)", r'<a href="https://gamsa.au/\1">gamsa.au/\1</a>', t)

def plain(t):
    """The same words for screen readers: no stars, no source numbers."""
    return re.sub(r"\s*\[\d+\]", "", fill(t)).replace("**", "")

def column(groups):
    return "".join(f"<h2>{html.escape(h)}</h2><ul>" + "".join(f'<li><i class="tick"></i><span>{rich(t)}</span></li>' for t in items) + "</ul>" for h, items in groups)

CSS = """@page{size:A4;margin:0}*{box-sizing:border-box}
body{margin:0;width:210mm;height:296mm;padding:9mm 13mm 0;font:9.5pt/1.33 "Liberation Sans",Arial,Helvetica,sans-serif;color:#0d2430}
header{background:rgb(11,92,122);color:#fff;border-radius:2.5mm 2.5mm 0 0;padding:3.4mm 24mm 3.4mm 5mm;margin-bottom:3pt}
header p{margin:0}header .k{font-size:8pt}h1{font-size:18pt;line-height:1.2;margin:.8mm 0}
.g{display:grid;grid-template-columns:1fr 1fr;gap:8mm;margin-top:4mm}
h2{font-size:12pt;line-height:1.2;color:#0b5c7a;margin:3mm 0 1.4mm;border-left:1.2mm solid #7fd8fb;padding-left:2mm}.g>div>h2:first-child{margin-top:0}
ul{list-style:none;margin:0;padding:0}li{display:flex;gap:2.6mm;margin:0 0 1.5mm}
.tick{flex:none;width:11.75pt;height:11.75pt;border:.9pt solid #0b5c7a;border-radius:2pt;margin-top:.7pt}
sup{font-size:6.4pt;line-height:0;color:#0b5c7a}.nb{white-space:nowrap}a{color:#0b5c7a}
.box{background:#eef5f8;border-left:1.2mm solid #0b5c7a;padding:2.2mm 3mm;margin:3mm 0 0}
table{width:100%;border-collapse:collapse}td,th{border-bottom:.2mm solid #c9d9e2;padding:1.2mm 0;text-align:left;vertical-align:top;font-weight:400}td{text-align:right;white-space:nowrap;font-weight:700;padding-left:3mm}
footer{border-top:.2mm solid #c9d9e2;margin-top:3mm;padding-top:1.6mm;font-size:7.2pt;line-height:1.34;color:#3a4f5a}footer p{margin:0 0 1mm}
.end{display:flex;gap:4mm;align-items:center}.end p{flex:1}.end svg{width:15mm;height:15mm;flex:none}"""

def page():
    src = " ".join(f'<b>{i}</b>&nbsp;<a href="{html.escape(u)}">{html.escape(t)}</a>.' for i, (t, u) in enumerate(SOURCES, 1))
    qr = segno.make("https://gamsa.au/downloads", error="m").svg_inline(border=0, omitsize=True, dark="#0d2430")
    qr = qr.replace("<svg", '<svg role="img" aria-label="QR code for gamsa.au/downloads"', 1)
    nums = "".join(f'<tr><th scope="row">{html.escape(a)}</th><td>{b}</td></tr>' for a, b in NUMBERS)
    return f"""<!doctype html><html lang="en-AU"><head><meta charset="utf-8"><title>Pharmacy visit checklist</title><style>{CSS}</style></head><body>
<header><p class="k">GAMSA · Gender-Affirming Medicines South Australia</p><h1>Pharmacy visit checklist</h1><p>For anyone picking up hormone medicine, for yourself or for someone else</p></header>
<div class="g"><div>{column(LEFT)}<p class="box">{rich(BOX)}</p></div><div>{column(RIGHT)}<h2>Useful numbers</h2><table>{nums}</table></div></div>
<footer><p><b>Sources</b> (read {READ}): {src}</p>
<div class="end"><p>Not medical advice. PBS information (not GAMSA’s own): the co-payment amounts. Source: Pharmaceutical Benefits Scheme (PBS) Schedule, reproduced with permission of the Australian Government Department of Health, Disability and Ageing. Extracted from www.pbs.gov.au on {READ}.<br>
Prepared by GAMSA · Last reviewed {READ} · Version {VERSION} · {VERSION_DATE} · Questions or corrections: enquiries@gamsa.au<br>
© {VERSION_DATE[-4:]} GAMSA. All rights reserved, except the PBS information credited above. Current version: <a href="https://gamsa.au/downloads">gamsa.au/downloads</a></p>{qr}</div></footer></body></html>"""

def main():
    items = [plain(t) for _, group in LEFT + RIGHT for t in group]
    raw = OUT.with_suffix(".new.pdf")
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROME") or None); pg = b.new_page(); pg.emulate_media(media="print"); pg.set_content(page())
        boxes = pg.evaluate("[...document.querySelectorAll('.tick')].map(e=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom].map(v=>v*.75)})")
        low = pg.evaluate("document.querySelector('footer').getBoundingClientRect().bottom") * .75
        pg.pdf(path=str(raw), prefer_css_page_size=True, print_background=True, tagged=True, outline=True); b.close()
    d = fitz.open(raw)
    if len(d) != 1 or low > 819: raise SystemExit("Too long for one page with room for a printer's margin: shorten the words")   # A4 is 842 pt high; keeps 8 mm clear
    assert len(boxes) == len(items)
    for n, (r, label) in enumerate(zip(boxes, items), 1):
        w = fitz.Widget(); w.field_type = fitz.PDF_WIDGET_TYPE_CHECKBOX; w.rect = fitz.Rect(r)
        w.field_name = f"check_{n:02d}_" + re.sub(r"[^a-z0-9]+", "_", label.lower())[:32].strip("_"); w.field_label = label
        w.field_value = False; w.border_width = 0; w.text_color = (.051, .141, .188); d[0].add_widget(w)
    m = d.metadata
    m.update(author="GAMSA", subject="A checklist for anyone picking up hormone medicine from a pharmacy, for themselves or for someone else",
             keywords=f"GAMSA; version {VERSION}", creator="GAMSA tools/pharmacy_checklist.py")
    d.set_metadata(m); d.save(OUT, garbage=3, deflate=True); d.close(); raw.unlink()
    svg = (ROOT / "static/logo.svg").read_text().encode()
    logo = fitz.open(stream=fitz.open(stream=svg, filetype="svg").convert_to_pdf(), filetype="pdf")
    print(pdf_brand.brand(OUT, logo), "-", pdf_brand.title(OUT), "-", pdf_a11y.fix(OUT))

if __name__ == "__main__":
    main()
