# Site gate procedure

Every site page passes this gate before it goes live. The gate is two steps, and both must pass.
The rulebook sets `judges_required = 3`, so a run with fewer judges ends ERROR, never PASS.

## 1. Code checks (any session that did not build the pages)

```
aqh site check --dir dist --base-url https://SITE --rulebook rulebooks/site-SITE.toml \
  --builder-session BUILDER --checker-session CHECKER --src . --out results/site-DATE-code
```

Fix every FAIL and rerun until the only problem left is `judges_required` (ERROR). That ERROR means
"code checks clean, judges still to run".
`page_speed_ran` (ERROR) means Lighthouse or Chrome is missing where the check ran: run it where both are installed.

### Design proof (rulebooks with `[design_proof] required = true`)

The site source must hold `design-proof.json`: one item per borrowed component or screen pattern
(21st.dev, Mobbin or any other source), each with `id`, `vendor`, `ref`, `files[].path`, `pages` and
`markers`. The check is code only and costs nothing. It FAILs when the file is missing, when a listed
path does not exist under `--src`, or when none of the item's markers appears in its source files or in
the built HTML of its pages. Without `--src` it is an ERROR. Builders add a marker on each component's
root element, for example `data-ref="21st:26891"`; an existing credit comment also counts if it is listed.

With `require_skill_events = true` the file also needs `skills_evidence`: one entry per builder session with each
Skill call's `skill`, `event_id` and `at` from the session transcript, or `"status": "no evidence"`. A self-reported
skills list without event ids fails. `required_skills` must each appear at least once with an event id. The check
confirms ids are given; it can't open transcripts to confirm they are real.

**Element tokens.** Every 21st.dev or Mobbin item in `design-proof.json` must use the site's own fonts and colors
(`design_proof_tokens`). Its listed source files and the marked element in the built page FAIL on a hard-coded color
that isn't one of the site's token values (custom properties such as `--accent`), a Tailwind default-palette color
class (`bg-indigo-500`, `text-[#hex]`), or a font family the site doesn't define (`@font-face` or a `--font-*`
token). `var(--x)` always counts as on-token. The fail names the element, the file and the off-token values.
Turn it off for one site with `check_tokens = false` under `[design_proof]`.

### Skill checks (rulebooks that list `required_skills`)

A skill only counts as used when the transcript shows it was called **and** the built site follows its rules.
`aqh/skill_checks.py` holds 4 or 5 code checks per skill, each taken from that skill's SKILL.md and citing the
section, run on the built HTML and its CSS (inline, `style=""` and linked local stylesheets). Check names are
`skill:<skill>:<check>`; a FAIL fails its page, or the site when it comes from CSS.

| Skill | Code checks |
|---|---|
| 21st-dev-components | no demo/lorem/placeholder content, reduced-motion fallback, viewport fits 390px, an element is listed (or `no_21st_reason`) |
| ux-readability-and-page-length | paragraphs (R1), sentences (R2), H1 and duplicate H2s (R3), home sections ≤8 (R4), no TODO/[n]/Preview markers (R12) |
| premium-site-design-standard | ≤2 font families, `font-display: swap`, hover inside `@media (hover:hover)`, H2 not a bare label, images with width/height |
| anti-slop-frontend-design | gradient text, stock indigo, `transition: all`, side-stripe borders, "unlock the power/seamless/supercharge" |
| frontend-design | arrow appended to buttons, middot meta strings, decorative numbers (01, 1/7, Slide 2), cream + terracotta pair |
| impeccable | letter-spacing ≥ -0.04em (≥ -0.05em when premium is also required: premium wins), no 999/9999 z-index, reveals don't hide content without JS, side stripes, gradient text |
| ui-ux-pro-max | zoom not blocked, no heading jumps, labelled fields, no emoji icons, lazy images below the first three |
| design-taste-frontend | no em/en dashes (incl. alt), no pure #000, Fraunces and Instrument Serif banned (§4.1), filler words and generic names |
| landing-page-conversion-simplification | a button before the first H2, no placeholder-only labels, buttons say what happens, no fake urgency |

Copy rules that need a reader are judge items in `rulebooks/site-skill-rubric.json` (H1 with a verb, H2 claims,
answer-first summary, plain headline, sourced trust signals); they are added to the judge rubric only for required
skills. Rules that need eyes on the rendered page (palette mood, card grids, collage look) are not covered yet.

The report has a **Skills** table: called, code checks failed, judge items failed, used. A required skill with no
checks written is an ERROR. To waive one check for a site, add `[skill_checks] waive = ["skill:<skill>:<check>"]`
with the reason in a comment. Enabled today for `site-revenueagent.toml` only.

### Sitemap, robots.txt and page speed (once per build, not page by page)
`aqh/site_tech.py` runs these on the whole build; each FAIL is listed under **Site-wide fails** and fails the run.

- **Sitemap**: `sitemap-index.xml` (or `sitemap.xml`) exists and parses, its child sitemaps are in the build, every URL
  is absolute on the site's own host and is the page's canonical URL, no URL is noindex or missing from the build,
  and every indexable page is listed. Pages that may stay out: `[sitemap] exclude`.
- **robots.txt**: exists, has a `Sitemap:` line pointing at the build's sitemap, and does not block the whole site or
  any indexable page for `*`, Googlebot, Bingbot or the AI crawlers in `[robots] ai_crawlers` (GPTBot, OAI-SearchBot,
  ClaudeBot, Claude-SearchBot, PerplexityBot, Google-Extended and more). CITED needs AI crawlers on every page.
- **Page speed** on the home page and the money pages (`money_pages` in the rulebook; empty = home plus up to 4
  money-kind pages). Offline page weight always runs: first-load KB, JS, CSS, biggest image, render-blocking scripts.
  Lighthouse (mobile) runs on the build served from localhost and fails a score under 80 or Google's "poor" band
  (LCP over 4 s, CLS over 0.25, TBT over 600 ms). It needs Chrome (`CHROME_PATH`) and `lighthouse` on PATH
  (or `AQH_LIGHTHOUSE="npx lighthouse"`); without them the run is ERROR `page_speed_ran`, never PASS.
  Every limit is in `[speed]` and a site rulebook changes only the keys it sets.

`aqh site verify` also checks that robots.txt and every sitemap*.xml are the files that passed.

## 2. Judges (on the owner's PC, where the judge keys are)

Cloud sessions have no judge keys and can't reach OpenRouter, so this step runs in a Claude Code session on the
owner's PC. The PC needs the same built pages as step 1:

- build them on the PC from the site's own source (repo branch or the source archive the site channel keeps), or
- if the pages are already on a URL the PC can open (live or a staging host), mirror them with
  `aqh site fetch --base-url URL --out pages`.

Never copy built, unpublished pages into another repo or a public place to move them.

```
git -C agent-qa-harness pull
# with AQH_LEDGER=spend-SITE.jsonl and AQH_CAP_USD=0.25 set in the environment
py -m aqh site check --dir dist --base-url https://SITE --rulebook rulebooks/site-SITE.toml \
  --judges 3 --judge-presets mimo,or:deepseek/deepseek-chat-v3.1,or:google/gemini-2.5-flash-lite \
  --builder-session BUILDER --checker-session PC-SESSION --out results/site-DATE-judged
py -m aqh spend
```

- Spend: $0.25 per run unless the owner sets another cap. Stop the run if one page passes $0.02.
- Judges are one per model family and never the builder's family. Legal pages, 404 and thank-you pages
  are skipped; noindex pages are skipped unless the rulebook says otherwise.
- A rubric item is only asked where it fits: image alt text only on pages with content images, the city-swap test
  only on location pages, the chart item only on guides over 1,500 words.
- A page fails a rubric item when most judges fail it (2 of 3).

## 3. Verdict and publish

- PASS: code checks and all three judges pass. Run `aqh site verify --dir dist --receipt .../gate-receipt.json`
  right before upload; any page changed after the check fails verify.
- FAIL: fix the page, rerun both steps.
- ERROR: a run problem (missing judge, network, keys). Rerun; never publish on ERROR.

Send the owner `report.md` with the publish request: verdict, pages, every fail with its line, and the spend.
