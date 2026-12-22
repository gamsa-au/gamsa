// Which community sightings may show without a person reading them first (functions/api/reports.js, Dec 2026).
import { MEDICINE_WORDS } from "./medicine_words.js";

const KNOWN = new Set(MEDICINE_WORDS);
// words people add to a medicine's name: they never make an unknown name known
const EXTRA = new Set(("mg mcg ug g ml microgram micrograms milligram milligrams hour hours day days week weeks month months " +
  "patch patches gel tablet tablets tab tabs capsule capsules cap caps cream injection injections vial vials ampoule ampoules " +
  "implant implants pump sachet sachets pessary pessaries solution pack packs box boxes strength brand generic " +
  "the and or of in for per x n s low sequi conti forte continuous extra men women mixed depot topical vaginal oral " +
  "sequential with without intrauterine device transdermal system puberty blocker blockers analogues esters").split(" "));

/** True if every word is a medicine or brand on the site, a strength or a form, and at least one is a medicine or brand. */
export function knownMedicine(text) {
  const words = String(text || "").toLowerCase().match(/[a-z]+/g) || [];
  return words.some((w) => KNOWN.has(w)) && words.every((w) => KNOWN.has(w) || EXTRA.has(w));
}

/** True for a short plain name such as "Norwood 5067" or "Chemist on Prospect Rd": no sentences, no odd characters. */
export function plainPlace(text, maxWords) {
  const t = String(text || "").trim();
  return /^[\p{L}\d][\p{L}\d '\u2019&.,()\/-]*$/u.test(t) && t.split(/\s+/).length <= maxWords;
}
