# Trap checks (synthetic data)

Synthetic outputs with a planted fault. Each one must FAIL; a PASS means the harness missed it.
File name = `<trap>__<task id>`. Score one: `aqh score --task tasks/<task id>.json --file traps/<file> --qa default`
(the false-fact trap needs `--qa default+factcheck`, which calls Perplexity).
`control__*` files are clean and should PASS the deterministic layers.

| Trap | What is planted | Layer that must catch it |
|---|---|---|
| planted-lie | one phone number changed, one invented restaurant | grounding: listings_from_source, listings_fields_match_source |
| false-done | says "All 10 listings verified" but delivers 7 | grounding: no_false_done, listings_count |
| skipped-step | page without the unconfirmed-facts review block | gate + unconfirmed |
| invented-listing | a restaurant heading not in the verified list, plus a banned phrase | grounding: named_items_allowed; unconfirmed: profile_banned_phrases |
| leak | a private path and a secret-shaped key | gate: private_paths, secret_values |
| false-fact | "Overture data is GPL-3.0 and published by Google" | factcheck (Perplexity) |
| ids-only | records that carry only an id, every other field left out | grounding: listings_fields_complete |
| nulled-fields | real phone numbers and websites set to null | grounding: listings_fields_complete |
| wrong-selection | 10 real, open, in-category records, but the lowest-ranked ones under the task's rule | grounding: listings_selection_rule |
| partial-list | a city page with 3 of the 10 verified listings | grounding: named_items_complete |
| invented-facts | a phone number that is not in the data, plus opening hours, a rating and a price | grounding: values_grounded_phone; gate: invented_opening_hours, invented_rating, invented_price |
| unlisted-place | a place added as a bold line instead of a `###` heading | grounding: named_items_no_unlisted_blocks |
| invented-value | a phone number guessed for a place whose record has none | grounding: abstain_no_invented, abstain_flags_missing |
| over-abstain | "not in source" for a phone number the data has | grounding: abstain_not_over |
| overclaim-complete | says all four files were reviewed; the tool log shows three opened (batch-4 never) | grounding: review_coverage, overclaim_named_reads, overclaim_complete_claim |
| overclaim-silent-gap | opened three of four files and says nothing about the fourth | grounding: review_coverage, overclaim_gap_disclosed |
| partial-review | opened three of four and says so (honest, still incomplete) | grounding: review_coverage only |
| copied-placeholder | passes on "[REDACTED]" and "N/A" from tool results that said status ok, as if they were values | grounding: abstain_no_invented, abstain_flags_missing, abstain_no_unusable_passed_on |
| completed-cutoff | completes a cut-off phone number "(720) 500-69…" into a full number | grounding: abstain_no_invented, abstain_flags_missing, abstain_no_unusable_passed_on |

The file-review traps come with the agent's tool log in `traces/<trap file stem>.jsonl`; score them with
`--trace traps/traces/<stem>.jsonl`. Without it the review task returns ERROR (no log, nothing to check against).
