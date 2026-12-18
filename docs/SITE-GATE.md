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

### Forms and mail (`[contact]` in the rulebook, aqh/contact_check.py)

A site can pass every other check and still lose every lead. This part checks every way a visitor can reach the business.

- `form_endpoint`: every `<form>` has an action that resolves: a file in the build, an external URL, or a server
  endpoint listed in `[contact] server_endpoints` (PHP or an API deployed outside the build). No action, `#`,
  `javascript:`, an unlisted file, or a POST to a static page = FAIL.
- `form_fields`: every field has a `name` (else the browser never sends it), the form has a submit button, and a POST
  lead form requires an email or phone. Missing = FAIL.
- `contact_link`: `mailto:` addresses are valid and not on a reserved test domain; `tel:`/`sms:` and WhatsApp
  (`wa.me`, `api.whatsapp.com`) numbers have 7-15 digits with country code. Malformed = FAIL.
- `mail_dns` (needs `--net` or `--dns-records FILE`): every mail domain (addresses on the site, `mailboxes`,
  `mail_domains`, the site's own domain) has MX, exactly one SPF record and no `+all`, one DMARC record, and a DKIM
  key at `dkim_selectors` (or a common selector; NOTE if none and none listed). Missing = FAIL; lookup failure = ERROR.
  `--dns-records` takes a registrar dump (`{"domain", "items": [...]}`, e.g. Spaceship `dns_records_get`) or
  `{"name": {"TYPE": [values]}}`, for machines that can't reach DNS. A registrar dump is the registrar's record
  list, not what resolvers see: Spaceship merges several SPF entries into one published record. So when a dump lists
  more than one SPF entry, the gate asks public DNS for the published TXT and judges that (one published record =
  PASS with a note; two or more published = FAIL; no live answer = ERROR, never FAIL). The `{"name": {...}}` form is
  taken as published records, so two SPF entries there still FAIL.
- `form_live` (`--test-forms [URL]`, default `--base-url`): one submission per endpoint, every text field
  "TEST aqh gate <token> - please ignore", honeypots left empty, email set to `test_email`. PASS = 2xx that lands on a
  `success_paths` page or says the message was received. 4xx/5xx, blank or error page = FAIL; unreachable = ERROR.
  The report lists each token: whoever has inbox access confirms the notification arrived.
- `dns_required` / `live_forms_required` (on in `site-default.toml`): without the DNS lookup or the live test the gate
  is ERROR, never PASS. Run the live test from a machine that can reach the site (staging before go-live, live after).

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
