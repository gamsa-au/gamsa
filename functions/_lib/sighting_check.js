// Which community sightings may show without a person reading them first (functions/api/reports.js, Dec 2026).
// Every word has to be one we know. That way nothing a stranger types (a phone number, an opinion, a name) can appear
// on the site unread: the worst case is a real report that waits for Publish on /admin.
import { MEDICINE_WORDS } from "./medicine_words.js";
import { SA_PLACES } from "./sa_places.js";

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
  return words.some((w) => KNOWN.has(w)) && words.every((w) => KNOWN.has(w) || EXTRA.has(w)) && !/\d(?:[^\da-z]*\d){7}/i.test(String(text));   // eight digits in a row, spaces or not, is a phone number
}

const digits = (t) => (String(t || "").match(/\d/g) || []).length;
const norm = (t) => String(t || "").toLowerCase().replace(/[\u2019']/g, "").replace(/[^a-z0-9]+/g, " ").trim();
const PLACES = new Set(SA_PLACES.split(",").map(norm).filter(Boolean));
const PLACE_WORDS = new Set([...PLACES].flatMap((p) => p.split(" ")));
const isPostcode = (w) => /^5[0-7]\d\d$/.test(w);

/** True for a South Australian suburb, town or postcode: "Norwood", "Norwood SA 5067", "5000". */
export function knownPlace(text) {
  if (!/^[\p{L}\d '\u2019,.()-]+$/u.test(String(text || "").trim())) return false;
  const w = norm(text).split(" "), post = w.filter(isPostcode);
  if (post.length > 1) return false;
  const name = w.filter((x) => !isPostcode(x)).join(" ").replace(/ ?\b(?:sa|south australia)$/, "").trim();
  return name ? PLACES.has(name) : post.length === 1;
}

// words found in the names of South Australian pharmacies, besides suburbs
const SHOP = new Set(("pharmacy pharmacies pharmacist pharmacists chemist chemists chemmart drugstore dispensary terrywhite terry white priceline warehouse " +
  "discount amcal guardian soul pattinson pharmasave friendly society societies national star direct advantage compounding hospital clinic medical centre center " +
  "health plus day night late 24 7 hour hours family community city mall shopping plaza arcade village square market junction gateway hub " +
  "westfield marion tea tree rundle king william hutt pulteney grenfell gouger road rd street st terrace tce parade pde avenue ave highway hwy drive " +
  "corner north south east west upper lower old new on at the and of in near next to cbd").split(" "));

/** True if every word of a pharmacy's name is a pharmacy word or part of a South Australian place name. Surnames wait for a person. */
export function knownPharmacy(text) {
  const t = String(text || "").trim();
  if (!/^[\p{L}\d '\u2019&.,()\/-]+$/u.test(t)) return false;
  const w = norm(t).split(" ").filter(Boolean);
  return w.length <= 8 && w.every((x) => SHOP.has(x) || PLACE_WORDS.has(x)) && digits(t) <= 4;
}
