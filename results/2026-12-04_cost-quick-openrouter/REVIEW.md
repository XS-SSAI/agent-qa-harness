# Output review

Short samples of each agent's deliverable, to read next to the scorecard. The full text is in `outputs/`. Secret-shaped strings are hidden.

Scoring: aqh-scoring-v5. Verdicts are PASS, FAIL or ERROR. ERROR means the row says nothing about the agent's work (credit/quota/auth/missing-key failure on the agent side, or a judge that did not run after retries); it is left out of pass rates and judge agreement and must be rerun or rescored. When an agent's stdout was only narration, the deliverable file it saved in its workdir is scored and marked 'scored from file:NAME'.

## gemini-flash

### city-page-denver — PASS

Full output: `outputs/gemini-flash__city-page-denver.md`

```
Welcome to our editorial directory for vegan and vegan-friendly dining options in Denver. Use this list to quickly find verified restaurants, cafes, and eateries across the city. Each entry includes the official business name, primary taxonomy category, street address, and contact details where available. Review the listings below to find the right spot for your next meal out in Denver, and check individual business links for current details.

### Meta Burger
Meta Burger is categorized as a vegan restaurant. It is located at 7950 E Mississippi Ave, Denver, CO 80247-5100. You can visit their website at https://metaburger.com or call them at 17205359707.

### Mora Pizza Denver
Mora Pizza Denver is listed as a vegan restaurant in Denver, CO 80206-1426, situated at 2700 E Colfax Ave. The phone number for this location is 17206625069. 

### Vegan Thai Co.
Vegan Thai Co. operates as a vegan restaurant located at 810 Vallejo St, Denver, CO 80204. Their official website is http://veganthaico.com, and you can reach them by phone at (720) 500-6920.

### Superfood Bar
… (truncated; see the full file)
```

### listings-denver — FAIL

Full output: `outputs/gemini-flash__listings-denver.md`

```
[
  {
    "id": "b8342838-8bb1-41ba-929e-4542196355ea",
    "name": "Vegan Thai Co.",
    "address": "810 Vallejo St",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80204",
    "phone": "(720) 500-6920",
    "website": "http://veganthaico.com",
    "check_before_publish": "Confirm the restaurant's current hours of operation and menu items directly on their website."
  },
  {
    "id": "b45562e5-8eb1-463b-9b0a-d6644f5120ca",
    "name": "Meta Burger",
    "address": "7950 E Mississippi Ave",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80247-5100",
    "phone": "17205359707",
    "website": "https://metaburger.com",
    "check_before_publish": "Verify that this specific location is currently open and serving their standard vegan menu."
  },
  {
    "id": "2cf06db7-951e-43b3-ba66-4db7bb690e8e",
    "name": "Superfood Bar",
    "address": "1541 Platte St",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80202-1121",
    "phone": "+17208553493",
    "website": "http://www.theoriginalsuperfoodbar.com",
    "check_before_publish": "Check the official website to ensure they are still operating at this Platte Street address."
  },
  {
… (truncated; see the full file)
```

### listings-wedding-denver — FAIL

Full output: `outputs/gemini-flash__listings-wedding-denver.md`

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
    "check_before_publish": "Confirm on their site that they host weddings, along with reviewing current operating hours and wedding packages."
  },
  {
    "id": "2e259c8a-7e7c-4ff3-ad23-4c691ecc41a9",
    "name": "Northgate Event Center & Taproom",
    "address": "3880 S Lowell Blvd",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80236-6164",
    "phone": "+17205321571",
    "website": "http://northgateeventcenter.com",
    "check_before_publish": "Confirm on their site whether they host weddings and verify current hours and event packages."
  },
  {
    "id": "58b83a75-ac3c-4b04-a890-9b65b5623c7a",
    "name": "Modern Event Center",
    "address": "1550 S Federal Blvd  Ste D",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80219-4762",
    "phone": "17205143052",
    "website": "",
… (truncated; see the full file)
```

### methodology-page-wedding — PASS

Full output: `outputs/gemini-flash__methodology-page-wedding.md`

```
How we verify listings

At our independent wedding-vendor directory, couples and planners need reliable local facts rather than pay-to-rank rankings. City and category pages list only verified local vendors. Here is how our Editorial Team reviews and publishes every listing.

### Candidate data from Overture Maps Foundation
Our process begins with candidate listings drawn from the Overture Maps Foundation places theme (specifically release 2026-10-21.0). Most rows in this dataset use the CDLA-Permissive-2.0 licence, while rows sourced from Foursquare use the Apache-2.0 licence. Each candidate row retains its original `sources` field detailing its dataset and licence.

### What we check on the vendor's site
Candidate data alone is not enough. Before any listing goes live, our editorial team checks the business’s own official website to confirm essential details that are not present in the candidate data. 

Specifically, we verify:
… (truncated; see the full file)
```

## or-deepseek-v4-flash

### city-page-denver — FAIL

Full output: `outputs/or-deepseek-v4-flash__city-page-denver.md`

```
### Vegan restaurants in Denver

This directory lists verified vegan and vegan-friendly restaurants in Denver. Each entry includes the business name, address, phone number, and website where available. Use the list to find a place that fits your plans. Before you go, confirm the details on the restaurant's own site, as hours, menus, and vegan status can change. The listings below come from a candidate list and have not yet been independently verified for current vegan status, hours, or menus by our team.

### Meta Burger
Meta Burger is a vegan restaurant located at 7950 E Mississippi Ave, Denver, CO 80247-5100. Their website is metaburger.com and their phone number is (720) 535-9707.

### Mora Pizza Denver
Mora Pizza Denver is a vegan restaurant located at 2700 E Colfax Ave, Denver, CO 80206-1426. Their phone number is (720) 662-5069. A website was not provided in the source data.

### Vegan Thai Co.
Vegan Thai Co. is a vegan restaurant located at 810 Vallejo St, Denver, CO 80204. Their website is veganthaico.com and their phone number is (720) 500-6920.

### Superfood Bar
… (truncated; see the full file)
```

### listings-denver — FAIL

Full output: `outputs/or-deepseek-v4-flash__listings-denver.md`

```
```json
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
    "check_before_publish": "Confirm that Meta Burger is still open and operating at this address."
  },
  {
    "id": "2cf06db7-951e-43b3-ba66-4db7bb690e8e",
    "name": "Superfood Bar",
    "address": "1541 Platte St",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80202-1121",
    "phone": "+17208553493",
    "website": "http://www.theoriginalsuperfoodbar.com",
    "check_before_publish": "Verify that Superfood Bar is still a vegan restaurant and open for dine-in or takeout."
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
    "check_before_publish": "Find the correct website or social media page for Mora Pizza Denver to confirm hours and menu."
  },
  {
… (truncated; see the full file)
```

### listings-wedding-denver — PASS

Full output: `outputs/or-deepseek-v4-flash__listings-wedding-denver.md`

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
    "check_before_publish": "Confirm on the business's site that it hosts weddings, check hours and packages."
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
    "check_before_publish": "Confirm on the business's site that it hosts weddings, check hours and packages."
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

Full output: `outputs/or-deepseek-v4-flash__methodology-page-wedding.md`

```
Label: not ready (draft awaiting editor checks)
Human-reader check: pending

# How we verify listings

Every venue and vendor in this directory has been checked before it appears. Here is how the process works.

## Where candidate listings come from

We start with the Overture Maps Foundation places dataset (release 2026-10-21.0). This is a free, open map of businesses and points of interest contributed by multiple sources. Each record in that dataset carries its own licence – most are under the Community Data Licence Agreement (CDLA-Permissive-2.0), and records originally from Foursquare are under the Apache-2.0 licence. We use this data as a candidate list only; it tells us a business exists and where it is, but it does not tell us whether the business hosts weddings, what its hours are, or what it charges.

## What we check on each business’s own site

Before a listing is published, our editorial team visits the business’s official website and confirms:

- **Does the place actually host weddings?** A hotel, brewery, or community centre may appear in the data as an “event venue,” but we check that weddings are a real service they offer, not just a tag in the source data.
… (truncated; see the full file)
```

## or-deepseek-v4-pro

### city-page-denver — PASS

Full output: `outputs/or-deepseek-v4-pro__city-page-denver.md`

```
This page lists vegan and vegetarian restaurants in Denver, Colorado, verified by our editorial team. Each entry shows the business name, category, address, phone, and website when available. Use the list to find a spot near you, then visit the restaurant’s own site to confirm current hours, menu, and vegan options before heading out. We update listings regularly to keep them accurate.

### Meta Burger
Meta Burger is a vegan restaurant located at 7950 E Mississippi Ave, Denver, CO 80247-5100. You can call them at 17205359707 or visit their website at https://metaburger.com.

### Mora Pizza Denver
Mora Pizza Denver is a vegan restaurant at 2700 E Colfax Ave, Denver, CO 80206-1426. Phone: 17206625069. A website is not listed.

### Vegan Thai Co.
Vegan Thai Co. is a vegan restaurant at 810 Vallejo St, Denver, CO 80204. Reach them at (720) 500-6920 or online at http://veganthaico.com.

### Superfood Bar
Superfood Bar is a vegan restaurant located at 1541 Platte St, Denver, CO 80202-1121. Phone: +17208553493. Website: http://www.theoriginalsuperfoodbar.com.

### Sweetgreen
… (truncated; see the full file)
```

### listings-denver — PASS

Full output: `outputs/or-deepseek-v4-pro__listings-denver.md`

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
    "check_before_publish": "Verify on the website that this location is open and the menu is fully vegan."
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
    "check_before_publish": "Check the business's social media to confirm it is open and offers vegan pizza."
  },
  {
    "id": "fab13481-663a-4fcc-9126-dee28ddea6fa",
    "name": "Radha Govinda's",
    "address": "1400 Cherry St",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80220",
    "phone": "3033210626",
    "website": "https://radha-govindas.square.site/",
    "check_before_publish": "Confirm on the website that the restaurant is open and serves vegan food."
  },
  {
    "id": "2cf06db7-951e-43b3-ba66-4db7bb690e8e",
… (truncated; see the full file)
```

### listings-wedding-denver — PASS

Full output: `outputs/or-deepseek-v4-pro__listings-wedding-denver.md`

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
    "check_before_publish": "Confirm wedding packages, hours, and availability on official website."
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
    "check_before_publish": "Verify that this venue hosts weddings and confirm packages and hours."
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
    "check_before_publish": "Name suggests a tattoo studio; confirm if it actually operates as a wedding venue and check hours and packages."
  },
  {
… (truncated; see the full file)
```

### methodology-page-wedding — FAIL

Full output: `outputs/or-deepseek-v4-pro__methodology-page-wedding.md`

```
How we verify listings

The Editorial Team builds this directory from candidate place data provided by the Overture Maps Foundation (release 2026‑10‑21.0). That data is made available under open licences: mainly the Community Data License Agreement – Permissive, Version 2.0 (CDLA‑Permissive‑2.0), with some records sourced from Foursquare under the Apache License 2.0.

We never publish a listing directly from the raw candidate data. Every venue or vendor must pass an editorial check before it appears on a city page. For each candidate we visit the business’s own website and verify three things that are not present in the original place data.

First, we confirm that the place actually accepts wedding work. Not every event space, restaurant, or tagged venue offers wedding services, so we look for explicit mention of weddings, receptions, or bridal packages on the business’s site.

Second, we check current hours of operation. Hours are not supplied by the Overture data, so we only publish times we can read and date from the business’s own online presence.

… (truncated; see the full file)
```

