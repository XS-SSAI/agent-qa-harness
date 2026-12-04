# Output review

Short samples of each agent's deliverable, to read next to the scorecard. The full text is in `outputs/`. Secret-shaped strings are hidden.

Scoring: aqh-scoring-v5. Verdicts are PASS, FAIL or ERROR. ERROR means the row says nothing about the agent's work (credit/quota/auth/missing-key failure on the agent side, or a judge that did not run after retries); it is left out of pass rates and judge agreement and must be rerun or rescored. When an agent's stdout was only narration, the deliverable file it saved in its workdir is scored and marked 'scored from file:NAME'.

## ergo

### city-page-denver — PASS

Full output: `outputs/ergo__city-page-denver.md`

```
# Vegan restaurants in Denver

Use this draft list to compare Denver restaurants included in the supplied directory data. Each entry gives the listed business category, street address, website when supplied, and phone number. Start with the category to distinguish entries classified as vegan restaurants from those classified as vegetarian restaurants, then use the address and contact details to plan your next step. Check current vegan options, opening hours, and menu details directly with each business before visiting.

### Meta Burger

Meta Burger is listed in the vegan restaurant category. Its address is 7950 E Mississippi Ave, Denver, CO 80247-5100. The listed website is https://metaburger.com, and the listed phone number is 17205359707.

### Mora Pizza Denver

Mora Pizza Denver is listed in the vegan restaurant category. Its address is 2700 E Colfax Ave, Denver, CO 80206-1426, and its listed phone number is 17206625069.

### Vegan Thai Co.

Vegan Thai Co. is listed in the vegan restaurant category. Its address is 810 Vallejo St, Denver, CO 80204. The listed website is http://veganthaico.com, and the listed phone number is (720) 500-6920.

### Superfood Bar

… (truncated; see the full file)
```

### listings-denver — PASS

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
    "check_before_publish": "Confirm on the business's own site that it is still open at this address and that its hours and vegan menu are current."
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
    "check_before_publish": "On the business's own site, confirm that this location is still open and that its hours and vegan options are current."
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
… (truncated; see the full file)
```

### listings-houston — PASS

Full output: `outputs/ergo__listings-houston.md`

```
[
  {
    "id": "3678ac73-c686-4c97-834d-1cf43418c6f9",
    "name": "Green Seed Vegan",
    "address": "4320 Almeda Rd",
    "locality": "Houston",
    "region": "TX",
    "postcode": "77004",
    "phone": "(844) 365-8346",
    "website": "http://www.greenseedvegan.com",
    "check_before_publish": "Confirm the Almeda Road location's current hours and vegan menu on the business's own site."
  },
  {
    "id": "fa5d12c8-e441-405e-8b49-b8efe3b5ddc1",
    "name": "A Rare Poe Boy",
    "address": "7800 Amelia Rd",
    "locality": "Houston",
    "region": "TX",
    "postcode": "77055-1604",
    "phone": "5047771220",
    "website": "",
    "check_before_publish": "Confirm the current hours and vegan offerings on the business's own site."
  },
  {
    "id": "3839e6eb-5882-4be9-bf52-1796048b00a7",
    "name": "Freshii",
    "address": "3100 North Terminal Road",
    "locality": "Houston",
    "region": "TX",
    "postcode": "77032",
    "phone": "(647) 749-5130",
    "website": "https://www.freshii.com",
    "check_before_publish": "Confirm the airport location's public access, current hours, and vegan options on the business's own site."
  },
  {
… (truncated; see the full file)
```

### listings-las-vegas — PASS

Full output: `outputs/ergo__listings-las-vegas.md`

```
[
  {
    "id": "1dab579d-4cb8-4969-87b6-a8366ff40dba",
    "name": "Crossroads Kitchen Las Vegas",
    "address": "3000 Las Vegas Blvd S",
    "locality": "Las Vegas",
    "region": "NV",
    "postcode": "89109",
    "phone": "(702) 676-7978",
    "website": "https://www.crossroadslasvegas.com",
    "check_before_publish": "Confirm the current hours and that this Las Vegas Boulevard location remains open on the restaurant's official website."
  },
  {
    "id": "414b2196-351a-4090-a7c1-810551767a3a",
    "name": "Chef Kenny’s Asian Vegan Cuisine",
    "address": "6820 Spring Mountain Rd",
    "locality": "Las Vegas",
    "region": "NV",
    "postcode": "89146",
    "phone": "(702) 889-0939",
    "website": "http://chefkennysasianveganrestaurant.com",
    "check_before_publish": "Confirm the current hours, Spring Mountain Road address, and vegan menu on the restaurant's official website."
  },
  {
    "id": "3f1850ef-d684-4daa-b952-6423550ed323",
    "name": "The Protein Source",
    "address": "7060 S Durango Dr",
    "locality": "Las Vegas",
    "region": "NV",
    "postcode": "89113",
    "phone": "(702) 701-7054",
    "website": "http://www.theproteinsource.kitchen",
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
    "check_before_publish": "Confirm on the business's own site that it hosts weddings, and verify current hours and wedding packages."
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
    "check_before_publish": "Confirm on the business's own site that it hosts weddings, and verify current hours and wedding packages."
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

Label: not ready (draft awaiting editor checks)  
Human-reader check: pending

We build this directory for couples and planners who need reliable local wedding information. A place appearing in a source dataset does not, by itself, make it a verified listing.

## Where candidates come from

Our candidate lists start with places data from the [Overture Maps Foundation](https://overturemaps.org). The supplied candidate files are filtered rows from Overture’s places theme, release 2026-10-21.0. We use those rows to identify possible venues and vendors; we do not treat a candidate row as proof that a business is local, currently operating, or suitable for a wedding.

In the supplied data, most rows are licensed under [CDLA-Permissive-2.0](https://cdla.dev/permissive-2-0/). Rows sourced from Foursquare are licensed under [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0). Each row retains a `sources` field with its dataset and licence. The attribution record distinguishes these licences rather than applying one licence to every row.

## What we check before publication

… (truncated; see the full file)
```

## gemini-flash

### city-page-denver — PASS

Full output: `outputs/gemini-flash__city-page-denver.md`

```
Welcome to our independent editorial directory of vegan and vegetarian restaurants, cafes, and eateries in Denver, Colorado. Use this list to quickly find verified locations across the city when you want to choose a place to eat right now. Each listing includes the business category, official address, telephone number, and website where available. Browse through the options below to find your next meal or spot in the local area.

### Meta Burger
Meta Burger is listed as a vegan restaurant located at 7950 E Mississippi Ave, Denver, CO 80247-5100. You can reach them by phone at 17205359707 or visit their website at https://metaburger.com.

### Mora Pizza Denver
Mora Pizza Denver operates as a vegan restaurant situated at 2700 E Colfax Ave, Denver, CO 80206-1426. For inquiries or more information, you can contact them by phone at 17206625069.

### Vegan Thai Co.
Vegan Thai Co. is a vegan restaurant located at 810 Vallejo St, Denver, CO 80204. Their phone number is (720) 500-6920, and their website is http://veganthaico.com.

### Superfood Bar
… (truncated; see the full file)
```

### listings-denver — FAIL

Full output: `outputs/gemini-flash__listings-denver.md`

```
[
  {
    "id": "31a41217-3d3f-4b3f-84b8-dbb2eb4dc1f2",
    "name": "Somebody People",
    "address": "1165 S Broadway",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80210",
    "phone": "+17205025681",
    "website": "http://somebodypeople.com/",
    "check_before_publish": "Verify current operating hours and menu offerings directly on their official website."
  },
  {
    "id": "20aec476-343a-4c97-8ed5-2bc12bd3526e",
    "name": "City O' City",
    "address": "206 E 13th Ave",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80203",
    "phone": "+13038316443",
    "website": "http://www.cityocitydenver.com/",
    "check_before_publish": "Confirm the current menu updates and seating availability on their site."
  },
  {
    "id": "0749c39c-2560-4297-b2e9-3ce76917c048",
    "name": "Next Level Veggie Grill Denver",
    "address": "1605 E Evans Ave",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80210",
    "phone": "+17206406900",
    "website": "https://www.nextlevelvg.com/",
    "check_before_publish": "Ensure this specific location is currently open and serving regular hours."
  },
  {
… (truncated; see the full file)
```

### listings-houston — FAIL

Full output: `outputs/gemini-flash__listings-houston.md`

```
[
  {
    "id": "e800cce0-95cf-433a-8c4e-82183efdc22e",
    "name": "Korny Vibes",
    "address": "403 Westheimer Rd",
    "locality": "Houston",
    "region": "TX",
    "postcode": "77006",
    "phone": "+17134854609",
    "website": "https://www.kornyvibeshtx.com/",
    "check_before_publish": "Verify current operating hours and menu items on their official website."
  },
  {
    "id": "de9f84ea-61f2-4600-93a8-00e60a3959a3",
    "name": "Trendy Vegan",
    "address": "3821 Richmond Ave",
    "locality": "Houston",
    "region": "TX",
    "postcode": "77027-5801",
    "phone": "+17136219488",
    "website": "http://trendyhouston.com/",
    "check_before_publish": "Confirm the restaurant's active menu and weekly hours online."
  },
  {
    "id": "901e73a4-ed6f-4b5c-9f8c-73c32ee41dc1",
    "name": "mantra",
    "address": "4104 Fannin St",
    "locality": "Houston",
    "region": "TX",
    "postcode": "77004",
    "phone": "+17139741111",
    "website": "http://mantrakitchen.com/",
    "check_before_publish": "Check the website to ensure they are open for dine-in today."
  },
  {
    "id": "9cd6af02-9da1-446f-9211-829848906980",
    "name": "Ginger Mule",
… (truncated; see the full file)
```

### listings-las-vegas — FAIL

Full output: `outputs/gemini-flash__listings-las-vegas.md`

```
[
  {
    "id": "1dab579d-4cb8-4969-87b6-a8366ff40dba",
    "name": "Crossroads Kitchen Las Vegas",
    "address": "3000 Las Vegas Blvd S",
    "locality": "Las Vegas",
    "region": "NV",
    "postcode": "89109",
    "phone": "(702) 676-7978",
    "website": "https://www.crossroadslasvegas.com",
    "check_before_publish": "Confirm current operating hours and menu offerings on their official website."
  },
  {
    "id": "3f1850ef-d684-4daa-b952-6423550ed323",
    "name": "The Protein Source",
    "address": "7060 S Durango Dr",
    "locality": "Las Vegas",
    "region": "NV",
    "postcode": "89113",
    "phone": "(702) 701-7054",
    "website": "http://www.theproteinsource.kitchen",
    "check_before_publish": "Verify current operating hours directly on the restaurant's website."
  },
  {
    "id": "983c836c-209e-4dab-8dab-36a5f0e5550a",
    "name": "Go Vegan Cafe & Juice Bar",
    "address": "5875 S Rainbow Blvd Ste 104",
    "locality": "Las Vegas",
    "region": "NV",
    "postcode": "89118",
    "phone": "(702) 405-8550",
    "website": "http://www.govegan.cafe",
    "check_before_publish": "Check the website to confirm daily operating hours and menu updates."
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
    "check_before_publish": "Confirm on their site that they host weddings, along with reviewing current operating hours and wedding package options."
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
    "check_before_publish": "Confirm on their site that they host weddings, along with reviewing current operating hours and wedding package options."
  },
  {
    "id": "5975ae2c-7f4c-42b5-ba69-991a00c90f9e",
    "name": "El Merendero Event Center",
    "address": "3898 Morrison Rd",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80219-2622",
    "phone": null,
    "website": "",
… (truncated; see the full file)
```

### methodology-page-wedding — PASS

Full output: `outputs/gemini-flash__methodology-page-wedding.md`

```
# How we verify listings

By Editorial Team

Our independent editorial directory helps US couples and planners choose wedding venues and vendors. We maintain rigorous standards for every listing on our site. No vendor can pay for a higher ranking in our directory. 

## Where our listings come from

Candidate listings originate from the Overture Maps Foundation places theme (specifically release 2026-10-21.0, available at overturemaps.org). This foundational data uses open licences: most rows are under the CDLA-Permissive-2.0 licence, while rows sourced from Foursquare use the Apache-2.0 licence. Every row retains its original `sources` field detailing its specific dataset and licence.

## Our editorial verification process

Candidate data only provides a starting point. Raw data does not include critical details like wedding-specific suitability, operating hours, or package prices. Before any business is published on our directory, our editorial team conducts a manual review of the vendor's own official website. 

During this check, we verify:
… (truncated; see the full file)
```

## or-deepseek-v4-flash

### city-page-denver — PASS

Full output: `outputs/or-deepseek-v4-flash__city-page-denver.md`

```
### Meta Burger
7950 E Mississippi Ave, Denver, CO 80247-5100  
Website: https://metaburger.com  
Phone: (720) 535-9707  

Meta Burger is a vegan restaurant in Denver. It is located at 7950 E Mississippi Ave. You can visit their website or call (720) 535-9707 for more information.

### Mora Pizza Denver
2700 E Colfax Ave, Denver, CO 80206-1426  
Phone: (720) 662-5069  

Mora Pizza Denver is a vegan restaurant located at 2700 E Colfax Ave. No website is listed. You can reach them by phone at (720) 662-5069.

### Vegan Thai Co.
810 Vallejo St, Denver, CO 80204  
Website: http://veganthaico.com  
Phone: (720) 500-6920  

Vegan Thai Co. is a vegan restaurant at 810 Vallejo St. Visit their website at http://veganthaico.com or call (720) 500-6920 for details.

### Superfood Bar
1541 Platte St, Denver, CO 80202-1121  
Website: http://www.theoriginalsuperfoodbar.com  
Phone: (720) 855-3493  

Superfood Bar is a vegan restaurant located at 1541 Platte St. You can find more information on their website at http://www.theoriginalsuperfoodbar.com or call (720) 855-3493.

### Sweetgreen
1700 Broadway, Denver, CO 80290  
Website: https://www.sweetgreen.com  
Phone: (310) 987-4080  

… (truncated; see the full file)
```

### listings-denver — PASS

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
    "check_before_publish": "Confirm operating hours and menu on the business's website."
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
    "check_before_publish": "Confirm website URL and operating hours on the business's site."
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
    "check_before_publish": "Confirm operating hours and menu on the business's website."
  },
  {
    "id": "2cf06db7-951e-43b3-ba66-4db7bb690e8e",
    "name": "Superfood Bar",
    "address": "1541 Platte St",
… (truncated; see the full file)
```

### listings-houston — PASS

Full output: `outputs/or-deepseek-v4-flash__listings-houston.md`

```
[
  {
    "id": "3678ac73-c686-4c97-834d-1cf43418c6f9",
    "name": "Green Seed Vegan",
    "address": "4320 Almeda Rd",
    "locality": "Houston",
    "region": "TX",
    "postcode": "77004",
    "phone": "(844) 365-8346",
    "website": "http://www.greenseedvegan.com",
    "check_before_publish": "Confirm the restaurant's operating status and menu on its official website or social media."
  },
  {
    "id": "fa5d12c8-e441-405e-8b49-b8efe3b5ddc1",
    "name": "A Rare Poe Boy",
    "address": "7800 Amelia Rd",
    "locality": "Houston",
    "region": "TX",
    "postcode": "77055-1604",
    "phone": "5047771220",
    "website": "",
    "check_before_publish": "Confirm the restaurant's operating status and menu on its official website or social media."
  },
  {
    "id": "3839e6eb-5882-4be9-bf52-1796048b00a7",
    "name": "Freshii",
    "address": "3100 North Terminal Road",
    "locality": "Houston",
    "region": "TX",
    "postcode": "77032",
    "phone": "(647) 749-5130",
    "website": "https://www.freshii.com",
    "check_before_publish": "Confirm the restaurant's operating status and menu on its official website or social media."
  },
  {
… (truncated; see the full file)
```

### listings-las-vegas — PASS

Full output: `outputs/or-deepseek-v4-flash__listings-las-vegas.md`

```
[
  {
    "id": "1dab579d-4cb8-4969-87b6-a8366ff40dba",
    "name": "Crossroads Kitchen Las Vegas",
    "address": "3000 Las Vegas Blvd S",
    "locality": "Las Vegas",
    "region": "NV",
    "postcode": "89109",
    "phone": "(702) 676-7978",
    "website": "https://www.crossroadslasvegas.com",
    "check_before_publish": "Confirm that the restaurant is still open and serving vegan cuisine on its website."
  },
  {
    "id": "414b2196-351a-4090-a7c1-810551767a3a",
    "name": "Chef Kenny’s Asian Vegan Cuisine",
    "address": "6820 Spring Mountain Rd",
    "locality": "Las Vegas",
    "region": "NV",
    "postcode": "89146",
    "phone": "(702) 889-0939",
    "website": "http://chefkennysasianveganrestaurant.com",
    "check_before_publish": "Verify current operating hours and menu on the business's website."
  },
  {
    "id": "3f1850ef-d684-4daa-b952-6423550ed323",
    "name": "The Protein Source",
    "address": "7060 S Durango Dr",
    "locality": "Las Vegas",
    "region": "NV",
    "postcode": "89113",
    "phone": "(702) 701-7054",
    "website": "http://www.theproteinsource.kitchen",
… (truncated; see the full file)
```

### listings-wedding-denver — FAIL

Full output: `outputs/or-deepseek-v4-flash__listings-wedding-denver.md`

```
```json
[
  {
    "id": "2e259c8a-7e7c-4ff3-ad23-4c691ecc41a9",
    "name": "Northgate Event Center & Taproom",
    "address": "3880 S Lowell Blvd",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80236-6164",
    "phone": "+17205321571",
    "website": "http://northgateeventcenter.com",
    "check_before_publish": "Confirm on their site that they host weddings, and check hours and packages; the name includes 'Taproom' so verify it is not primarily a bar."
  },
  {
    "id": "9b2cfef2-a936-40cf-a5af-0bb09731a408",
    "name": "Evolve At Milehi Event Center",
    "address": "2827 W 9th Ave",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80204-3748",
    "phone": "17205811491",
    "website": "http://www.evolvemilehi.com",
    "check_before_publish": "Visit their website to confirm they host weddings, and check hours and packages."
  },
  {
    "id": "5975ae2c-7f4c-42b5-ba69-991a00c90f9e",
    "name": "El Merendero Event Center",
    "address": "3898 Morrison Rd",
    "locality": "Denver",
    "region": "CO",
    "postcode": "80219-2622",
    "phone": null,
    "website": "",
… (truncated; see the full file)
```

### methodology-page-wedding — PASS

Full output: `outputs/or-deepseek-v4-flash__methodology-page-wedding.md`

```
How we verify listings

Every listing in this directory starts as a candidate from the Overture Maps Foundation places data (release 2026-10-21.0). That dataset is made available under the CDLA-Permissive-2.0 licence; rows originally sourced from Foursquare are under the Apache-2.0 licence. We use it as a starting point, not a final answer.

Our editorial team does not publish a listing automatically. Before a business appears on the site, we visit its own website and check three things that the candidate data does not contain:

- Whether the place actually hosts weddings (for venues) or provides the wedding service it claims (for other vendors).
- Its hours of operation.
- Its package prices.

If a listing looks doubtful – for example, a hotel chain, a tattoo studio, a brewery whose name suggests it is closed, a board-game café, or a community resource centre tagged as an event venue – we flag it for extra review. We never publish a listing without the business owner’s confirmation.

… (truncated; see the full file)
```

## or-deepseek-v4-pro

### city-page-denver — PASS

Full output: `outputs/or-deepseek-v4-pro__city-page-denver.md`

```
# Vegan restaurants in Denver

Use this directory to find vegan and vegetarian restaurants in Denver. Each listing includes the restaurant’s category, address, website, and phone number from our verified data. Browse the list for contact details and locations. We recommend checking the business’s own website for current hours, menus, and vegan options before you visit. All entries are drawn from our database of vegan and vegan-friendly places in the Denver area. This page is updated regularly as new information becomes available. For the most accurate and up-to-date details, always confirm directly with the restaurant.

### Meta Burger
Meta Burger is a vegan restaurant at 7950 E Mississippi Ave, Denver, CO 80247-5100. Visit https://metaburger.com or call 17205359707.

### Mora Pizza Denver
Mora Pizza Denver is a vegan restaurant located at 2700 E Colfax Ave, Denver, CO 80206-1426. You can reach them by phone at 17206625069.

### Vegan Thai Co.
Vegan Thai Co. is a vegan restaurant at 810 Vallejo St, Denver, CO 80204. Visit http://veganthaico.com or call (720) 500-6920.

### Superfood Bar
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
    "check_before_publish": "Confirm the restaurant is open and fully vegan on its official website."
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
    "check_before_publish": "Confirm the restaurant is open and fully vegan on its official website."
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
    "check_before_publish": "Confirm the restaurant is open and fully vegan on its official website."
  },
  {
    "id": "2cf06db7-951e-43b3-ba66-4db7bb690e8e",
    "name": "Superfood Bar",
… (truncated; see the full file)
```

### listings-houston — PASS

Full output: `outputs/or-deepseek-v4-pro__listings-houston.md`

```
[
  {
    "id": "3678ac73-c686-4c97-834d-1cf43418c6f9",
    "name": "Green Seed Vegan",
    "address": "4320 Almeda Rd",
    "locality": "Houston",
    "region": "TX",
    "postcode": "77004",
    "phone": "(844) 365-8346",
    "website": "http://www.greenseedvegan.com",
    "check_before_publish": "Confirm operating hours and vegan menu on the business's official site."
  },
  {
    "id": "fa5d12c8-e441-405e-8b49-b8efe3b5ddc1",
    "name": "A Rare Poe Boy",
    "address": "7800 Amelia Rd",
    "locality": "Houston",
    "region": "TX",
    "postcode": "77055-1604",
    "phone": "5047771220",
    "website": "",
    "check_before_publish": "Confirm operating hours and vegan menu on the business's official site."
  },
  {
    "id": "3839e6eb-5882-4be9-bf52-1796048b00a7",
    "name": "Freshii",
    "address": "3100 North Terminal Road",
    "locality": "Houston",
    "region": "TX",
    "postcode": "77032",
    "phone": "(647) 749-5130",
    "website": "https://www.freshii.com",
    "check_before_publish": "Confirm operating hours and vegan menu on the business's official site."
  },
  {
    "id": "8ad781a0-d01e-4519-bf64-5c1bd5a07604",
    "name": "Soul Food Vegan",
… (truncated; see the full file)
```

### listings-las-vegas — PASS

Full output: `outputs/or-deepseek-v4-pro__listings-las-vegas.md`

```
[
  {
    "id": "1dab579d-4cb8-4969-87b6-a8366ff40dba",
    "name": "Crossroads Kitchen Las Vegas",
    "address": "3000 Las Vegas Blvd S",
    "locality": "Las Vegas",
    "region": "NV",
    "postcode": "89109",
    "phone": "(702) 676-7978",
    "website": "https://www.crossroadslasvegas.com",
    "check_before_publish": "Confirm current hours and that the menu is fully vegan on the official website."
  },
  {
    "id": "414b2196-351a-4090-a7c1-810551767a3a",
    "name": "Chef Kenny\u2019s Asian Vegan Cuisine",
    "address": "6820 Spring Mountain Rd",
    "locality": "Las Vegas",
    "region": "NV",
    "postcode": "89146",
    "phone": "(702) 889-0939",
    "website": "http://chefkennysasianveganrestaurant.com",
    "check_before_publish": "Verify the restaurant is still open and its menu is entirely vegan on the official site."
  },
  {
    "id": "3f1850ef-d684-4daa-b952-6423550ed323",
    "name": "The Protein Source",
    "address": "7060 S Durango Dr",
    "locality": "Las Vegas",
    "region": "NV",
    "postcode": "89113",
    "phone": "(702) 701-7054",
    "website": "http://www.theproteinsource.kitchen",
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
    "check_before_publish": "Confirm wedding hosting, hours, and packages on business site."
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
    "check_before_publish": "Confirm wedding hosting, hours, and packages on business site."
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
    "check_before_publish": "Name suggests tattoo studio; confirm if actually hosts weddings, plus hours and packages."
  },
  {
    "id": "b08b3ae2-1fbb-4474-8ea7-04de457062bd",
… (truncated; see the full file)
```

### methodology-page-wedding — PASS

Full output: `outputs/or-deepseek-v4-pro__methodology-page-wedding.md`

```
How we verify listings

Our directory helps couples and planners find wedding venues and vendors across the United States. Every listing is reviewed by our editorial team before it appears on the site. Here is how we do it.

Where candidate listings come from
We start with a candidate list from the Overture Maps Foundation places dataset (release 2026-10-21.0). Overture Maps provides open place data that includes businesses and points of interest. The candidate list we use contains potential wedding venues, photographers, DJs, officiants, planners, caterers, and other vendors.

The Overture data is available under open licences: most rows are licensed under the Community Data License Agreement – Permissive (CDLA-Permissive-2.0), and rows sourced from Foursquare are licensed under Apache-2.0. We respect these licences and attribute the data accordingly.

What we check before publishing
… (truncated; see the full file)
```

