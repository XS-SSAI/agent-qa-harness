# Show gate: nothing reaches the owner unchecked

Same design as the nightly audit and the site gate, applied to everything an agent shows its owner:
visuals, LinkedIn posts, reports, site copy.

## The rule

1. The session that made the thing never checks it. A different session runs `aqh show check`
   (`--builder-session` and `--checker-session` must differ, or the verdict is ERROR).
2. The owner's ask goes in whole (`--ask` file, his message verbatim, links included). No ask = FAIL.
   A link that appears twice in the ask = FAIL: ask him before running on a bad input.
   A model he named that did not make the output (`--made-by`) = FAIL.
3. Code checks from his hard rules (`rulebooks/show-cesar.toml`): slide numbers on visuals (OCR on the
   whole image and on upscaled corners), JPEG preview first (GIF/MP4 only with `--approved-final`), never GIF and
   MP4 of the same piece, preview size cap, banned words and phrases, em dashes, bullets, a "Comment KEYWORD" CTA in
   post text, brand names in posts, hashtag stacks, hidden unicode, secrets.
4. Judges: visuals and posts are never PASS without them. Judges come from families other than the maker's and
   other than the agent's own (anthropic), one per family, and grade the item next to images of his
   best-performing posts (`--library`). Pass = score 7+ and no blocking tag, majority vote.
   A judge that did not run = ERROR, never PASS. Spend goes through the spend ledger and its cap.
5. Repeat offenders: every FAIL, and every rejection he gives (`aqh show label`), goes to an append-only ledger.
   A check or tag that failed on 2 different days becomes hard: one judge reporting it fails the item.
6. FAIL and ERROR are never shown. Right before showing, `aqh show verify` proves the files are byte-identical to
   the ones that passed (sha256 receipt).

## Commands

```
aqh show check ITEM... --kind visual|post|report|copy --ask ask.txt --made-by MODEL \
  --builder-session MAKER --checker-session CHECKER --ledger repeat-offenders.jsonl \
  [--library DIR --judges 3] [--approved-final] --out results/show-DATE
aqh show verify ITEM... --receipt results/show-DATE/gate-receipt.json
aqh show label --ledger repeat-offenders.jsonl --item NAME --tags low_density,slide_numbers --note "his words"
```

Needs `tesseract` and Pillow for visuals (missing = ERROR). Judges need `OPENROUTER_API_KEY` and network access to
OpenRouter, so they run on the owner's PC; check the model ids in the rulebook's judge pool against OpenRouter's
model list first.

## Known limits

- Corner OCR found the "N/7" numbers on 5 of 7 LADDER frames in testing; judges carry a `slide_numbers` tag for the
  rest. Treat OCR as a floor, not a proof.
- The gate cannot prove the ask file is his exact message; the brief that starts the work must carry it.
- Judges are not calibrated yet against his own verdicts. Each rejection logged with `aqh show label` is a label for
  that calibration (target from the nightly audit: 30 labels, 90% hit, 10% false alarm).
