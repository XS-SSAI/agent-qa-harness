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
