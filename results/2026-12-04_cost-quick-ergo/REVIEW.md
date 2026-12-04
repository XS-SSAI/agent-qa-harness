# Output review

Short samples of each agent's deliverable, to read next to the scorecard. The full text is in `outputs/`. Secret-shaped strings are hidden.

Scoring: aqh-scoring-v5. Verdicts are PASS, FAIL or ERROR. ERROR means the row says nothing about the agent's work (credit/quota/auth/missing-key failure on the agent side, or a judge that did not run after retries); it is left out of pass rates and judge agreement and must be rerun or rescored. When an agent's stdout was only narration, the deliverable file it saved in its workdir is scored and marked 'scored from file:NAME'.

## ergo

### city-page-denver — PASS

Full output: `outputs/ergo__city-page-denver.md`

```
# Vegan restaurants in Denver

Use this list to compare 10 Denver restaurants included in the supplied data. Each entry shows the listed category, full address, and available website and phone details, so you can shortlist places and contact them directly. Category labels distinguish vegan restaurants from vegetarian restaurants; they describe the source data and should not be read as confirmation of current menus. Start with the category and location that fit your plans, then use the business’s own website or phone number to confirm the details you need before visiting.

### Meta Burger
The supplied data places Meta Burger in the vegan restaurant category. Its listed address is 7950 E Mississippi Ave, Denver, CO 80247-5100. Website: https://metaburger.com; phone: 17205359707.

### Mora Pizza Denver
The supplied data places Mora Pizza Denver in the vegan restaurant category. Its listed address is 2700 E Colfax Ave, Denver, CO 80206-1426. Phone: 17206625069.

### Vegan Thai Co.
The supplied data places Vegan Thai Co. in the vegan restaurant category. Its listed address is 810 Vallejo St, Denver, CO 80204. Website: http://veganthaico.com; phone: (720) 500-6920.

### Superfood Bar
… (truncated; see the full file)
```

### listings-denver — FAIL

Full output: `outputs/ergo__listings-denver.md`

```
[
  {
    "id": "b45562e5-8eb1-463b-9b0a-d6644f5120ca",
    "name": "Meta Burger",
    "address": "7950 E Mississippi Ave",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80247-5100",
    "phone": "17205359707",
    "website": "https://metaburger.com",
    "check_before_publish": "Confirm current hours, the Mississippi Avenue address, and vegan menu on the business's website."
  },
  {
    "id": "fc12cd24-7669-4ef2-a9a2-06145cc51ebe",
    "name": "Mora Pizza Denver",
    "address": "2700 E Colfax Ave",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80206-1426",
    "phone": "17206625069",
    "website": "",
    "check_before_publish": "Find an official website and confirm current hours, the Colfax Avenue address, and vegan options."
  },
  {
    "id": "b8342838-8bb1-41ba-929e-4542196355ea",
    "name": "Vegan Thai Co.",
    "address": "810 Vallejo St",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80204",
    "phone": "(720) 500-6920",
    "website": "http://veganthaico.com",
    "check_before_publish": "Confirm current hours, the Vallejo Street address, and vegan menu on the business's website."
  },
  {
… (truncated; see the full file)
```

### listings-wedding-denver — PASS

Full output: `outputs/ergo__listings-wedding-denver.md`

```
[
  {
    "id": "e3376570-5a24-41f9-a5c8-c2a1dbeb1371",
    "name": "Wellshire Event Center",
    "address": "3333 S Colorado Blvd",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80222-6603",
    "phone": "13037593333",
    "website": "http://www.wellshireinn.com",
    "check_before_publish": "Confirm on the venue's own site that it hosts weddings, and verify current hours and wedding packages."
  },
  {
    "id": "d822c79b-daaf-4b1b-8d78-1ff41bc2ad66",
    "name": "Urban Space Unlimited",
    "address": "864 Santa Fe Dr",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80204-4345",
    "phone": "7205151061",
    "website": "",
    "check_before_publish": "Confirm on the venue's own site that it hosts weddings, and verify current hours and wedding packages."
  },
  {
    "id": "8d679460-0830-4c35-a910-52b70f0f0f70",
    "name": "Evolution Tattoo Denver",
    "address": "1450 S Santa Fe Dr Unit 102",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80223",
    "phone": "3033308803",
    "website": "http://evolutiontattooofdenver.com/",
… (truncated; see the full file)
```

### methodology-page-wedding — PASS

Full output: `outputs/ergo__methodology-page-wedding.md`

```
# How we verify listings

**By Editorial Team**

Candidate listings begin with places data from the [Overture Maps Foundation](https://overturemaps.org). We use the supplied Overture places rows, from release 2026-10-21.0, as a candidate list only. A candidate is not automatically a published listing, and an Overture category is not proof that a business hosts weddings.

The supplied data is labelled public. Most rows use the CDLA-Permissive-2.0 licence. Rows sourced from Foursquare use Apache-2.0. Each row keeps its `sources` field, including dataset and licence information, so that attribution stays with the candidate data.

Before any listing is published, the Editorial Team checks the business’s own website. For a venue candidate, we confirm whether the place actually hosts weddings. We also check the site for opening hours and package prices. Those details are not included in the candidate data, so we do not treat the Overture record as a source for them. These checks are dated.

… (truncated; see the full file)
```

