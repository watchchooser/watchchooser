# Monetization

Three ways the site can earn money, all set in **`monetize.json`**. Nothing shows until that file has real values, so the live site looks the same until you switch something on.

**Preview everything:** add `?wcmdemo=1` to any page URL. You'll see the sponsored strip (the 3 biggest brands stand in as sponsors), affiliate-tagged maker links (`?ref=DEMO`), "Also available at" buttons and dashed placeholder boxes wherever an ad would go. Your browser remembers it; `?wcmdemo=0` turns it off.

**Test branch:** this work lives on the `monetization` branch. Every push to it deploys to **https://monetization.watchchooser.pages.dev** (a Cloudflare Pages preview, which isn't indexed by search engines), never to watchchooser.com. When you're happy, merge the branch into `main` to go live.

## 1. Featured (sponsored) brands

Where it shows: a **Sponsored** strip above the watch finder results (up to `slots` brands, only watches that match the visitor's current filters, shuffled each visit) and a **Featured** badge on that brand's cards. The **/advertise/** page sells it, using the `pricing` list and `contact_email`.

To add a sponsor, add an entry to `featured.brands`:

```json
{"brand": "Zelos Watches", "until": "2027-01-31", "tagline": "Bronze divers, made to be worn", "watch": "Mako V3"}
```

- `brand` must match the brand name on the site exactly (the build prints a warning if it doesn't).
- `until` is the last day it shows. It switches itself off after that. `from` (optional) is the first day.
- `watch` (optional) pins one model by its name or id. Without it, a random matching watch is shown.
- Delete the `Example Brand` entry once you have a real sponsor.

Sponsor enquiries go to the same address as the Feedback page (watchchooser@gmail.com), assembled in the browser so bots can't harvest it. To use a different address, set `contact_email` in `monetize.json`.

## 2. Affiliate links

Maker links stay the main link. There are two ways to earn on them:

**A brand's own program** (Shopify Collabs, UpPromote, Refersion, GoAffPro…). Many microbrands run one. Once a brand approves you, add it to `affiliate.brands`:

```json
"Zelos Watches": {"params": {"ref": "watchchooser"}}
```
or, if the program gives you a tracking link that redirects:
```json
"Some Brand": {"template": "https://somebrand.com/a/xyz?redirect={path}"}
```
(`{url}` = the full product URL, `{url_enc}` = URL-encoded, `{path}` = just the path part)

**Retailers.** These add "Also available at" buttons on watch pages. Jomashop and Amazon are set up but switched off. After you're approved, put your tag or deep link in and set `"enabled": true`:
- Amazon Associates: replace `YOURTAG-20` in the `search` URL with your tag.
- Jomashop (through a network like CJ, Awin or Impact): put the network's deep-link format in `wrap`, using `{url_enc}` where the destination URL goes.
- `brands` limits which brands get the button. `["*"]` means all.

Every affiliate link gets `rel="sponsored"` and a disclosure line next to it. Chrono24 is deliberately left out, and the build warns if it's added.

## 3. Ads (Google AdSense)

1. Apply at adsense.google.com with watchchooser.com. Approval takes days to weeks, and Google needs the **/privacy/** page, which is now built.
2. Put your publisher id (`ca-pub-…`) in `ads.client`. The build then writes `/ads.txt`, which AdSense checks.
3. In AdSense, create a *display ad unit* for each slot you want and paste its slot id:
   - `grid`: a full-width row in the finder after every `grid_every` cards (at most 3 per page)
   - `sidebar`: under the filters (desktop only)
   - `watch`: on each watch page, under the specs
   - `list`: at the bottom of brand, browse and collection pages
4. Leave a slot empty to keep it off.

If you get visitors from the EU or UK, Google requires a consent banner. AdSense has a free one: AdSense → Privacy & messaging → European regulations.
