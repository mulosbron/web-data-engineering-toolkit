# Selectors and resilience

A selector is a guess about which parts of a page the owner will not change.

## Prefer stable anchors

| Rank | Anchor | Example |
|---|---|---|
| Best | Test or data attributes | `[data-testid="price"]`, `[data-product-id]` |
| Good | Role and accessible name | `getByRole('button', { name: 'Next' })` |
| Good | Semantic markup | `[itemprop="price"]`, `article h1`, `time[datetime]` |
| Good | Meaningful id | `#product-title` |
| Fair | Meaningful class | `.product-card .price` |
| Weak | Text content | Breaks with language and wording |
| Avoid | Generated class | `.css-1a2b3c4`, `.sc-bdVaJa` |
| Avoid | Position | `div > div:nth-child(3) > span` |

## Scope first

Select the repeating card, then read fields inside it. Two separate page-wide lists of names and prices drift apart as soon as one card has no price.

```python
for card in page.css("[data-product-id]"):
    record = {
        "id": card.attrib["data-product-id"],
        "name": card.css("h2::text").get(),
        "price": card.css("[itemprop=price]::attr(content)").get(),
    }
```

## Handle absence on purpose

- Required field missing: reject the record and log the URL.
- Optional field missing: store null. Do not store an empty string, zero or "N/A".
- Zero cards on a page that should have cards: raise an error. An empty list is the usual symptom of a block page or a redesign.
- Distinguish "no results" text from a missing container.

## Fallbacks

One fallback per important field is useful. Five hide a broken page. Log which fallback was used, and alert when its share rises.

Adaptive selectors, such as Scrapling's `auto_save` and `adaptive`, store features of an element and look for the most similar one after a redesign. They keep a collector alive, but they can also match the wrong element, so send records found this way through validation and review. See [scrapling](scrapling.md).

## Test against saved pages

- Save a few real pages as fixtures: a normal one, one with missing fields, an empty result and a block page. Remove personal data first.
- Run the extractor on these files in tests, without network access.
- When a live run fails, save that page and add it to the fixtures before you fix the selector.

## Detect breakage

Compare each run with the previous one: number of records, empty rate per field, and the share of changed values. `scripts/validate_records.py` and `scripts/diff_datasets.py` do this. [datasets-and-monitoring](datasets-and-monitoring.md) explains the thresholds.
