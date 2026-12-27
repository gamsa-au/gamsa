# Saved for later

Finished pages that are not on the site. Nothing in this folder is built or published. Ted asked in December 2026 to
leave these out for now and keep all of them. None has ever been on the live site.

| Page | Folder | What it covers | Taken out |
|---|---|---|---|
| Gender-affirming surgery in South Australia | `saved/surgery/` | What is done in Adelaide, public hospitals, costs, Medicare, insurance, super, the usual steps | 26 Dec 2026 |
| Updating your name and gender | `saved/documents/` | Medicare, legal name, birth certificate, driver licence, passport. With an Easy Read guide | 27 Dec 2026 |
| My Health Record and your privacy | `saved/my-health-record/` | What the record shows, keeping things out, who can see it, ages 14 to 17. With an Easy Read guide | 27 Dec 2026 |
| Affirming your gender without medicine | `saved/without-medicine/` | Binding, tucking, packing and padding, voice, hair removal, under 18 | 27 Dec 2026 |

Each folder holds everything that belongs to its page:

- `wording.md`: the whole wording, easy to read here
- `page-….json`: the whole page, word for word, with its references
- `easy.json`: its Easy Read guide, if it has one
- `put-back.json`: its title and menu place, its search words, the pages listed beside it, and every sentence on other
  pages that linked to it (`then` is the sentence with the link, `now` is the sentence on the site today)

No other code was removed. The page layout, icons and Easy Read button for these pages are still in `sitegen/`.

## To put one back

With the project on a computer, run `python3 tools/saved.py back documents` (or `surgery`, `my-health-record`,
`without-medicine`). It puts back the page, the Easy Read guide, the menu, the search words and the links, and lists
anything left to do by hand.

Without a computer set up for it, do the same on github.com:

1. Copy `page-….json` into `content/`.
2. Open `put-back.json`. Copy `site_pages`, `menu` and `related` into `content/site.json`, and `search_words` into
   `content/search-synonyms.json` (take the same words off any other page there).
3. Copy `easy.json` into the list of guides in `content/easyread.json`.
4. In each file under `sentences`, change the `now` sentence back to the `then` sentence.

Then check every fact, price and link again, because they date from December 2026, and have the wording reviewed. The
page comes back marked `"draft": "yes"`, so it cannot go live until that line is taken out.

## Still on the site

- **Surgery:** "Hormones around surgery" on `/related-care`, the "Before surgery" lines on the medicine pages, and
  "Surgery: costs and referrals" on `/resources`.
- **Name and gender:** "Getting your name right on the label" on `/pharmacy`, which also says how to change it with Medicare.
