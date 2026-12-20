# Market and lead data

The value is in a question answered, not in the number of rows.

## Start from the question

| Question | Data | Watch for |
|---|---|---|
| Is our price competitive? | Same product, same condition, total price with delivery | Variants, bundles, member prices |
| What do customers complain about? | Reviews with date, rating and product | Incentivized reviews, old versions |
| Who sells in this area? | Business listings | Closed shops, duplicates, chains |
| What is a competitor changing? | The same pages captured over time | Redesigns that look like changes |
| Is demand moving? | Search interest, posting volume | Relative indexes, seasonality |
| Which companies fit our offer? | Public company pages and directories | Old data, privacy law |

## Price comparison

- Match products by GTIN, MPN or SKU first. Match by title only with review, since "Pro 128" and "Pro 256" differ by one token.
- Store the list price, the selling price, the currency, tax and delivery as separate fields.
- Compare prices captured at about the same time. Store the capture time.
- Report coverage: "42 of 60 products matched". Leave unmatched products out of the average.
- Use the median and the range. One wrong match can distort a mean.

## Reviews

- Sample across ratings and dates. The default order shows the most helpful or the newest reviews, not a fair sample.
- Group by theme, count each theme and show its share with the sample size.
- Keep a link to the source of each example. Quote briefly, and leave out reviewer names.
- Say what the sample cannot show: buyers who did not write a review.

## Competitor monitoring

- Choose a few pages that reflect decisions: pricing, features, changelog, jobs, locations.
- Capture on a schedule, clean, and compare with `scripts/diff_datasets.py`.
- Separate facts from interpretation: "The starter plan rose from 19 to 25 on 3 March" is a fact. "They are moving upmarket" is a hypothesis.
- Collect only public information. Do not create fake accounts or pose as a customer.

## Local businesses and leads

- Define the ideal customer in fields you can check: industry, location, size, technology, opening signal.
- Source: official registers, business directories and company sites. The [Actor catalog](../tools/apify-actor-catalog.json) has entries for maps and websites.
- Deduplicate by domain, then by name and address.
- Keep published business contact points such as `info@` addresses and office numbers. Avoid guessing personal addresses from name patterns.
- Store the source URL and date for each contact.
- Score with visible rules, for example 3 points for the industry and 2 for the region, so a salesperson can disagree.

Sending marketing messages needs its own legal basis and an opt-out in many countries. Collecting an address does not give consent. Sending is a separate step that the user decides.

## Trends

- A search interest index is relative to its own peak. Two separate exports cannot be compared directly, so request the terms together.
- Compare with the same period of the previous year.
- Support one source with a second kind of signal before calling something a trend.

## Report

State the question, the answer, the number of records, the period, the matching method and the gaps. Put the table after the answer.
