"""The small tools on some pages. Each is a plain form that src/js/tools.js brings to life; the words round it always show."""
import json
from . import data as D, parts as X
from .assets import icon
from .text import esc

_NJ = '<noscript><p class="say bad">This tool needs JavaScript. Your pharmacist can work it out with you.</p></noscript>'
_PRIV = '<p class="small muted">Worked out on your device. Nothing you enter is saved or sent anywhere.</p>'


def _sel(i, label, opts, hint=""):
    return (f'<div class="f"><label for="{i}">{label}</label><select id="{i}">' + "".join(f'<option value="{esc(v)}"{" selected" if s else ""}>{esc(t)}</option>' for v, t, s in opts)
            + "</select>" + (f'<span class="hint">{hint}</span>' if hint else "") + "</div>")


def _money(x): return X._num(x)


def calculator():
    """What a PBS script costs. Prices come from data/premiums.json and pbsFigures in content/costs.json (both read from the PBS by the robots)."""
    P = D._PBS; cop, con = _money(P["general_copay"]), _money(P["conc_copay"]); items = []
    for m in D.medinfo["medicines"]:
        for code, label in X.pbs_codes_of(m):
            it = X.PRICES.get(code) or {}; g = it.get("general")
            if not g or g == "-": continue
            items.append({"m": X.short(m), "c": code, "l": label or ", ".join(b["name"] for b in it.get("brands", [])[:3]), "g": min(_money(g), cop), "q": _money(it.get("dpmq"))})
    opts, last = "", None
    for i, x in enumerate(items):
        if x["m"] != last: opts += ("</optgroup>" if last else "") + f'<optgroup label="{esc(x["m"])}">'; last = x["m"]
        opts += f'<option value="{i}">{esc(x["m"])}: {esc(x["l"])}</option>'
    data = {"i": [[x["g"], x["q"]] for x in items], "cop": cop, "con": con, "sg": _money(P["sn_general"]), "sc": _money(P["sn_conc"])}
    return ('<form class="tool" id="calc" data-tool="calc"><div class="form2">'
            + _sel("ca-card", "Do you have a concession card?", [("g", "No concession card", True), ("c", "Yes: Pension, Health Care, Seniors Health or DVA card", False)])
            + f'<div class="f"><label for="ca-med">Which medicine?</label><select id="ca-med">{opts}</optgroup></select></div>'
            + _sel("ca-n", "How many times a year do you fill it?", [("12", "Every month (12 times)", True), ("6", "Every 2 months, such as a 60-day script (6 times)", False), ("5", "Every 10 weeks (about 5 times)", False), ("4", "Every 3 months (4 times)", False), ("1", "Once", False)])
            + '<div class="f"><label for="ca-o">Other PBS scripts your household fills each month</label><input id="ca-o" type="number" min="0" max="40" value="0" inputmode="numeric"></div></div>'
            + f'<div class="out" id="ca-out" role="status" aria-live="polite"></div><script type="application/json" id="ca-d">{json.dumps(data)}</script>'
            + f'<p class="small muted">A guide for {esc(P["year"])}, from PBS prices read on {esc(D._prem["checkedAt"])}. It leaves out brand premiums, private scripts and medicines that are not on the PBS. Your pharmacist has the exact figure.</p>{_PRIV}{_NJ}</form>')


def planner():
    kinds = [("3.5", "A patch I change twice a week", True), ("7", "Something I use once a week", False), ("14", "Something I use every 2 weeks", False), ("21", "Something I use every 3 weeks", False), ("w", "An injection every few weeks (choose how many)", False), ("m", "An implant or injection every few months (choose how many)", False)]
    return ('<form class="tool" id="plan" data-tool="plan"><div class="form2">' + _sel("pl-k", "What are you planning?", kinds)
            + '<div class="f" id="pl-nw" hidden><label for="pl-n">Every how many <span id="pl-u">weeks</span>?</label><input id="pl-n" type="number" min="1" max="52" value="12" inputmode="numeric"><span class="hint">Use the number your prescriber gave you.</span></div>'
            '<div class="f"><label for="pl-d">Date of your last one (or your first)</label><input id="pl-d" type="date"></div></div>'
            f'<div class="out" id="pl-out" role="status" aria-live="polite"></div><p class="btns" id="pl-b" hidden><button type="button" class="btn sm" id="pl-ics">{icon("calplus")}Add reminders to my calendar</button></p>'
            '<p class="small muted">The reminders just say “Reminder”, with no medicine named, so nobody who sees your calendar learns more than that. Your own instructions always come first.</p>' + _PRIV + _NJ + "</form>")


def units():
    return ('<form class="tool" id="units" data-tool="units"><div class="form2">' + _sel("un-t", "Which test?", [("e", "Oestradiol (estradiol)", True), ("t", "Testosterone", False)])
            + '<div class="f"><label for="un-v">Your number</label><input id="un-v" type="number" min="0" step="any" inputmode="decimal"></div>'
            + _sel("un-u", "In which unit?", [("o", "pg/mL (overseas)", True), ("a", "pmol/L (Australia)", False)]) + "</div>"
            '<div class="out" id="un-out" role="status" aria-live="polite"></div><p class="small muted">Australian laboratories use pmol/L for oestradiol and nmol/L for testosterone. Two laboratories can still give different numbers for the same sample.</p>' + _PRIV + _NJ + "</form>")


def screening():
    """Which health checks fit a person's body parts and age. The rules are the ones in the table under it (content/healthchecks.json)."""
    box = lambda v, t: f'<label class="ck-l"><input type="checkbox" value="{v}"><span>{t}</span></label>'
    return ('<form class="tool" id="scr" data-tool="scr"><div class="f"><label for="sc-a">Your age</label><input id="sc-a" type="number" min="16" max="110" inputmode="numeric" class="short"></div>'
            '<fieldset class="f"><legend>Tick what is true for you</legend><div class="ck-g">'
            + box("cx", "I have a cervix") + box("br", "I have breasts or chest tissue from birth, with no top surgery") + box("e5", "I have taken estradiol for more than 5 years") + box("pr", "I have a prostate")
            + box("sm", "I smoke now, or quit in the last 10 years") + box("di", "I have diabetes") + box("at", "I am Aboriginal or Torres Strait Islander") + '</div></fieldset>'
            '<div class="out" id="sc-out" role="status" aria-live="polite"></div><p class="small muted">A guide to talk through with your GP. If you have symptoms, do not wait for a screening test.</p>' + _PRIV + _NJ + "</form>")


X.TOOLS.update(screening=screening, calculator=calculator, planner=planner, units=units)
