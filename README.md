# AgriSense — Smart Farming Dashboard

## MVP status

After sign-in, farmers enter their state, district, crop, farm size, water access, and soil type. The dashboard saves this profile locally and offers filters by crop, state, district, and variety; comparison exports; a dark mode; and clearer market price and history charts. The main market comparison fetches the latest published Mandi API report for each selected mandi where the API has matching data, and shows the arrival date and source beside each price. The price trend graph requests the latest 30 days of published state-average reports from the API. When live data is unavailable for a selected filter, the row is marked as a bundled snapshot and its saved data date is shown; if the API has no month of history, the graph labels and shows only the saved dates available. The service publishes reports on its own schedule, so the latest report date may lag the calendar date; the app does not replace it with today's date. The bundled `CROP DATA.csv` file remains the source for archived comparisons and chart fallback. Weather is fetched in the background for the farmer's home district and used only to calculate a small, clearly labeled planning guide alongside reported prices. It does not change reported mandi prices. Accounts and farm profiles are stored locally in `app_users.sqlite3`; passwords are stored as salted PBKDF2 hashes. CSV upload is not available in the interface.

The bundled historical file has 19,014 records through 15 October 2026. A supplied 14 October snapshot is included for archived comparison and chart history. These dates apply only to the saved history file; current market cards use the latest published API reports when available. Price prediction has been removed; the chart shows reported historical prices only.

The supplied research paper, [Agentic AI-driven autonomous decision support system for smart agriculture](https://doi.org/10.1038/s41598-026-39472-w), is useful as a design reference for combining soil measurements, crop context, weather, and explanations. Its described crop and fertilizer models require measured NPK and pH data plus domain validation. Those models are not trained or reproduced here; soil type alone is not enough to make crop or fertilizer recommendations safely.

The pesticide adviser now uses the supplied September 30, 2026 MUP tables. Farmers choose a crop, pesticide group (insecticide, bio-insecticide, fungicide, bio-fungicide or herbicide), and a crop-specific pest or disease from dropdowns. The description field appears only after **Other** is selected. The saved `mup_registered_uses.csv` maps MUP crop-target entries to the registered active composition and source document/page. An Other description returns a match only when the farmer explicitly names a target listed for that crop; the app does not diagnose symptoms. Plant growth regulators are not included in this pesticide selector.

The MUP tables do not contain commercial brand names or comparative efficacy results. A pesticide brand is shown only when a company product page or label supports the selected crop and target and its active ingredient strength and formulation match the MUP entry. The matcher handles documented crop synonyms (for example Chickpea/Bengal gram) and grouped pest names while keeping the supported company target visible on the product card. Company statements are labeled as company claims and are not presented as independent efficacy evidence or a best-brand ranking. `crop_brand_comparisons.csv` includes product mappings for Coragen, Proclaim and Fame across supported brinjal, cotton, rice, tomato, cabbage, pulse, chilli, okra, soybean, maize, groundnut, green gram, bitter gourd, tea and grapes targets. If no supported brand mapping is available, the app shows the MUP composition without inventing a brand. Local shop stock is not checked; farmers must confirm current registration and the product pack label for dose, timing, safety directions and harvest interval before use.

The fertilizer adviser keeps its crop/state/season nutrient guidance separate from product composition. `fertilizer_product_catalog.csv` provides manufacturer-listed branded products for common grades such as urea 46% N, DAP 18:46:0, NPK 10:26:26, NPK 12:32:16, and water-soluble grades. Farmers select the grade from a soil test or local crop recommendation to view product names, nutrient composition and company links. The catalog does not calculate a crop dose or prove local dealer stock. The fertilizer brands and compositions are sourced from IFFCO, KRIBHCO, Coromandel and Paradeep Phosphates product pages. The supplied Kaggle fertilizer files and pest image/host datasets do not include reviewed crop-specific product labels, so they are not used to set fertilizer rates or pesticide brand matches.

The separate `crop_protection_catalog.csv` contains a PPQS package-label match for brinjal fruit and shoot borer: Cypermethrin 3% + Quinalphos 20% EC from UPL Limited, including the label rate (350–400 mL formulation/ha in 500–600 L water/ha), crop stage, pre-harvest and re-entry intervals, spray limit, and label safety warnings. The brinjal comparison also includes one Raichur Kharif 2017 field study. It reports results for generic chlorantraniliprole, emamectin benzoate and flubendiamide formulations, not Coragen, Proclaim or Fame as branded packs. Results from one older local trial cannot establish a universal best brand, and the dataset does not include local prices or a price-value ranking.

The brinjal comparison includes one Raichur Kharif 2017 field study. It reports fruit damage, yield and benefit:cost ratio for generic chlorantraniliprole, emamectin benzoate and flubendiamide formulations, not Coragen, Proclaim or Fame as branded packs. Company marketing claims are shown separately from these trial observations. Results from one older local trial cannot establish a universal best brand, and the dataset does not include local prices or a price-value ranking. For crop/issue pairs without a matching field trial, the app shows company claims and official label details without asserting comparative efficacy. Farmers must confirm current registration and label directions on the original pack before use.

For Andhra Pradesh brinjal in Kharif, `crop_fertilizer_rates.csv` records the ICAR 2025 advisory of 75% RDF (75:45:100 kg N:P₂O₅:K₂O/ha), 25 t FYM/ha and Arka Microbial Consortium 12.5 kg/ha. The app shows this only for a matching crop, state and season. It is a regional nutrient schedule, not a fertilizer-bag rate; users should adjust it to their current soil test and local KVK or university advice. `crop_advisory_guidance.csv` stores additional crop-specific IPM guidance and official ICAR links.

This local account flow is for a classroom/demo MVP. Before hosting the app publicly, replace it with a reviewed authentication service and configure production secrets and access controls.

## Run locally

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -m streamlit run app.py
```

## Shared accounts across devices

By default, accounts and farm profiles are stored in the local `app_users.sqlite3` file and are available only to that app installation. To share logins across devices, deploy the app so each device reaches the same hosted app, create a PostgreSQL database, and set the app host's `DATABASE_URL` environment variable to its PostgreSQL connection string. The app creates the account and profile tables on startup. Install dependencies from `requirements.txt` when deploying. Keep the database URL private and use the database provider's TLS connection string. Without `DATABASE_URL`, the app continues using local SQLite.

Accounts currently in a local SQLite file are not copied automatically into PostgreSQL. Users need to create accounts in the shared deployment, or the existing account records must be migrated deliberately.

## Live data setup

Weather works without a key and uses the farmer profile district to retrieve a three-day forecast. The planning guide uses a simple, visible scenario rule: +1.5% for 5–19 mm forecast rain, +3% for 20 mm or more, and +1% for forecast highs of 38°C or more. These adjustments are illustrative and do not represent a measured relationship between weather and mandi prices. They apply only to prices in the farmer's home district; other districts retain reported prices. The live price source is the [Mandi API](https://mandi-api.onrender.com/v1/prices?state=Maharashtra&commodity=Onion), which does not require a user-provided API key. The app uses its `/states`, `/commodities`, and `/markets` endpoints for live filters, `/prices` for market/variety/date-filtered records, and `/prices/history` for state averages or a selected mandi trend. The API documents five supported states and a limit of 100 requests per 15 minutes; lookup lists are cached for six hours, prices for five minutes, and history for 15 minutes. Its current Maharashtra commodity list omits Onion even though `/prices` returns Onion records, so the crop selector also includes the local dataset's crop names. Use **Refresh now** to clear the live source cache. Weather is cached for 15 minutes.

## Data expected

CSV columns: `State`, `District`, `Market`, `Commodity`, `Arrival_Date`, and `Modal_x0020_Price` (or `Modal Price`). Minimum and maximum price columns are used when present.

## Next development steps

1. Collect multiple dates for the same crop and market; record the source and download date.
2. Validate duplicates, missing values, date ranges, price units, and market/crop name consistency.
3. Add a simple baseline forecast and compare it with a time-aware holdout split before selecting a model.
4. Review the MUP crop-target extraction against the original tables and refresh it when official registrations change. Expand the crop adviser only with crop-specific choices and recommendations reviewed against current ICAR or state agriculture sources. Keep label and safety checks rule-based; enable comparative product ranking only after validated brand-specific efficacy and current price data are available. Machine learning must not invent pesticide use or dosage advice.
