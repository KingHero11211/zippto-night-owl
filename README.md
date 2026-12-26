# Zippto Night Owl
## Run the aggregate-only Streamlit dashboard

With Python 3.11 and the version in requirements.txt available, run `python -m streamlit run streamlit_app.py --server.address 127.0.0.1`. It reads public_metrics.json and the generated report directly. The JSON contains filter-level and store-level aggregates plus the twelve published query results. A customer-level repeat rate is recomputed for every supported slice when exporting. The dashboard never averages group percentages. Store drill-down opens weekly values for the selected store and filters. Report and CFO memo, AI judgment, forecast, and local question chat are available in the View selector.

Read report.md on GitHub or open report.html offline. The report includes the twelve answers with SQL, the memo and AI judgment. memo.html is a printable standalone memo.

## Rebuild privately from the official dataset

Use an authorized copy of the v1.1 ZIP. Place it one directory above this project as the only ZIP in that directory. Python 3.11 and SQLite power the source analysis. Run from the project directory.

    python build.py
    python report.py
    python aggregate_data.py
    python -m unittest -v
    python verify_source.py
    python dashboard.py

Open http://127.0.0.1:8765 and use Apply filters. Stop with Ctrl+C. Rebuilding replaces tables in the dedicated night.sqlite derived file. Stop the server before rebuilding. The rebuild commits all table changes in one transaction. verify_source.py independently reads the ZIP, compares order-level data and all twelve queries, and checks experiment rows and filtered HTTP results. Keep the archive read-only. SHA-256 of the supplied v1.1 archive is 51695f151f550dbf3268389acac242c2fae7973002977125c353b34df342946e.

## Evidence and definitions

The two source Markdown files are read directly from the ZIP during inspection. The dataset README gives about 340,000 raw rows. The brief's 300,000 is approximate. Although the service is described as ten-minute grocery, 32,395 raw rows promise 15 minutes. Score each delivered order against its own promise, including equality. An order exactly at midnight belongs to night, and exactly 04:00 belongs to day. Convert Z times by adding 5h30m before determining date, hour and launch eligibility. Plain timestamps represent IST. Launch weeks are Monday to Sunday, 28 September through 22 November inclusive.

The count flow is 340,249 raw to 336,547 unique IDs to 335,647 non-test rows to 326,986 delivered or refund events to 316,981 delivered orders plus 10,005 refund events. Of 917 raw test rows, 900 survive deduplication. Of 102,224 raw Z timestamps, each agrees with the legacy source flag. Among redundant IDs 1,133 are literal repeats, 1,022 differ only in city, 775 only in timestamp representation and source, and 772 in both. build.py asserts agreement after canonicalization, preserving the first representative. The report lists spelling-fix counts among unique non-test rows. Store city verifies each alias. Normalizing a city or converting a timestamp removes zero rows. Exclude cancellations from fulfilled service costs and all per-order denominators.

Strip the refund event's terminal -R and link to the original delivered ID. Attribute its absolute GMV to the original city, time and customer. Net GMV deducts it once. For official contribution, follow the cost sheet literally: 22% times (gross delivered GMV less discounts), plus actual delivery fee, less the IST-hour rider rate, INR 7 packaging and allocated fixed cost. Costs omit corporate overhead and any unlisted items. The report also reverses 22% of refunded GMV as a sensitivity. Money is stored in paise until goods-margin calculation or cost allocation requires fractions. Round only for display.

economics.sql builds the 16 enabled stores x 56 nights before joining demand. Charge INR 2,300 per enabled store-night, spreading it evenly across that store-night's deliveries. All 896 had orders in this archive. An empty night would carry cost with zero orders; its shared cost is split between groups by the city's assignment shares for dashboard filtering. Store and band totals add up; per-order ratios are recomputed. Repeat and on-time denominators are distinct selected buyers and delivered orders respectively. The dashboard covers launch weeks only. Filter to night with everything else set to All to reproduce Q8. Each store drill-down recomputes repeat within that store.

## Experiment interpretation

All 42,000 users enter the assignment analysis, including non-buyers. All assignment dates are launch day. Control night deliveries paid INR 25 (13,589 orders); all 15,754 treatment night deliveries paid zero. Reported allocation and pre-launch order rates by city check observable balance. Random assignment is supplied by the brief; allocation balance cannot verify the randomization mechanism. Conversion means at least one delivered night order, frequency uses all assigned users, and AOV is gross GMV per night delivery. AOV and CM/order compare baskets whose composition the treatment may change. CM/user captures both order volume and allocated economics. The report includes absolute treatment differences and user-level uncertainty. Eight weekly intervals are unadjusted; the shrinking difference suggests novelty but does not test an individual habit or treatment-by-time interaction. Common store capacity can couple outcomes across arms. A longer paid follow-up and a store-level availability experiment would answer different decision questions.

## AI judgment and walkthrough

AI inspected the archive, authored and ran the cleaning, SQL, calculations, dashboard and checks, and drafted the decision. An initial assertion assumed duplicate IDs had byte-identical records. It failed on the actual data. Comparing differing fields exposed city aliases and alternate timestamp representations. The replacement assertion compares normalized records before dropping duplicates. Check this yourself against a repeated ID. Tests also reconcile parent refunds, join counts, calendar costs and dashboard ratios. These checks establish internal consistency; review the cost-sheet wording independently.

**My independent check.** On the live dashboard, I compared night orders across all four cities with night orders in Bengaluru. Across all cities I saw 29,343 orders and −₹21.52 contribution per order. Bengaluru showed 10,070 orders and −₹1.77 per order.

**My judgment.** I’d test paid night delivery in Bengaluru because its loss of ₹1.77 per order puts it close to break-even. Whether charging a fee brings it to break-even is what I’d test.

**AI’s role.** AI separately checked the contribution calculation against the supplied order and cost data and tested the dashboard filters. I used the live dashboard to make the comparison above.

For a 20-minute walkthrough spend four minutes tracing one duplicate and one refund, five reproducing Q6 from a store-night, five comparing Q8 with the randomized Q12 and week eight, three applying dashboard filters and three defending the CFO decision and refund sensitivity. Try the commands before recording or presenting.

## Submission preparation (owner actions)

Per the supplied evaluation, project and walkthrough each carry 50%. Mandatory rubric points are data quality 12, economics 18, questions 20, experiment 20, dashboard 12, memo 10 and AI judgment 8. All three bonus items are available in the report or local dashboard.

Before public release, verify the event rules, archive redistribution rights and permission to expose outputs. Verify the public repository creation timestamp against the stated cutoff of 21 December 00:00. Commit genuine work as it happens across the five days; no historical commits are supplied and missed days cannot be reconstructed honestly. Preserve the SQL, Python, instructions, tests and matching generated report. Provide an authorized dataset retrieval route if the ZIP cannot be redistributed. Publish the generated report.md, which includes the CFO memo. The listed-platform candidate uses streamlit_app.py and the included aggregate snapshot on Streamlit. The interactive custom server is the local alternative. Verify all mandatory sections and filters on the live link and open the dashboard, report and repository in an incognito window without login. Rebuild from a clean checkout and compare report values with the hosted dashboard. Local completion does not pass the live-link requirement. Stated deadline: 27 December, 11:59 PM IST.

## Three-line description

Zippto Night Owl measures whether midnight grocery delivery pays for itself across four cities.
Python and SQLite clean the supplied archive, link refunds and allocate store costs for an interactive Streamlit dashboard.
End the blanket waiver and test paid nights in Bengaluru while tracking total contribution per assigned user.
## Dashboard design and checks

The custom Python dashboard uses http://127.0.0.1:8765/. Apply the four filters, or use Reset filters to return to all launch deliveries. Sort stores by ID, contribution per order or volume. Choose a store and use View store by week to drill into its six weekly KPIs. The store chart uses a common signed rupee scale and width proportional to delivered orders. The weekly views group the selected fact rows by numeric launch week. CM/order is total contribution divided by delivered orders in that week. Exact-value tables accompany every chart. The server renders KPIs and tables even with JavaScript disabled. Keep dashboard.css and charts.js beside dashboard.py.

See REVIEW.md for the independent audit and its limits. For the optional browser test, use an existing Chromium executable and an environment already containing websocket-client, then run python check_layout.py "path-to-chrome.exe". The custom dashboard and ZIP verifier use the standard library. The full unit suite includes Streamlit AppTest tests. To regenerate the optional standalone HTML files with mistune 3.4.0 available, run python export_report.py.


## Bonus features

The supplied website wording is “Do night users order more during the day too? A 4-week night demand forecast. An ‘ask the data’ chat.” The report contains the daytime association and the forecast. Open the forecast and chat from Explore the data on the dashboard.

**Forecast.** The target is completed night deliveries (00:00 inclusive to 04:00 exclusive IST). Each of the next four Monday–Sunday periods takes the mean of the most recent four completed launch weeks. This deliberately simple baseline gives less weight to launch novelty than the full eight-week mean. The page shows historical counts, one-step rolling mean absolute error, and the single available four-week holdout. Pre-launch weeks had no night service. The forecast carries dashboard city and assignment selections; band is always night and the training window always ends on 22 November. Group forecasts assume the observed fee regime continues. Zero-order users and refunds create no extra deliveries. The recent min/max is descriptive, with no claimed statistical coverage.

**Ask the data.** The chat opens with all launch deliveries in scope. Specify filters in the question. Try “How many night orders in week 8?”, “What about Mumbai?”, “net GMV by city” or “Q12”. A fresh metric question starts from all launch deliveries. Follow-ups retain the last successful metric and any unchanged filters. Official Q numbers use their original scopes and clear follow-up context. Repeat means distinct selected buyers with at least two orders divided by all selected buyers. Net GMV deducts linked refunds, and contribution uses the cost-sheet formula. Replies disclose units, scope, parameterized SQL and bound values. Supported vocabulary is listed on the page. It cannot infer causal explanations or execute arbitrary SQL. The conversation exists only in the open page. No API key, external model or network service is required.

Run python -m unittest -v to check forecast counts against orders plus assignment, all 12 official chat queries, follow-up scopes, and unsupported input. Run python report.py to regenerate the report including the forecast.
