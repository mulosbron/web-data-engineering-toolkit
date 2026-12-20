# Structured extraction

Look for data the site has already structured before you write selectors.

## Where structured data hides

| Source | How to recognize it | Typical content |
|---|---|---|
| JSON-LD | `<script type="application/ld+json">` | Product, Article, Event, JobPosting, LocalBusiness, BreadcrumbList |
| Framework state | `__NEXT_DATA__`, `__NUXT__`, `window.__INITIAL_STATE__` | Everything the page renders |
| Microdata and RDFa | `itemprop`, `itemscope`, `property` | Products, reviews, addresses |
| Open Graph | `<meta property="og:...">` | Title, image, canonical URL |
| HTML tables | `<table>` with `th` | Specifications, prices, statistics |
| Network JSON | `fetch` requests in developer tools | Search results, comments, stock |

`python scripts/page_extract.py <url> --only jsonld --type Product` covers JSON-LD. Run it without options to add metadata, tables, headings and links.

## JSON-LD details that cause errors

- One page can hold several blocks, arrays and a `@graph` list. Read all of them.
- `@type` can be a string or a list.
- `offers` can be one object, a list, or an `AggregateOffer` with `lowPrice` and `highPrice`. Do not store the low price as the price.
- Values are often strings: `"price": "19.90"`.
- Structured data can be stale or copied from a template. Compare a sample with the visible page.

## Framework state

Parse the script content as JSON instead of matching text with regular expressions. The structure belongs to the application and may change with any release, so read through a small mapping function and fail loudly when a path disappears.

```python
import json
from html.parser import HTMLParser

class NextData(HTMLParser):
    data, _on = None, False
    def handle_starttag(self, tag, attrs):
        self._on = tag == "script" and dict(attrs).get("id") == "__NEXT_DATA__"
    def handle_data(self, text):
        if self._on and self.data is None:
            self.data = json.loads(text)
```

Assume that state can contain more than the page shows, such as internal IDs or other users' details. Keep only the fields in your brief.

## Tables

- Use `thead` or the first row of `th` cells as field names. A selector such as `tr:not(:first-child)` drops a real row when the header sits in `thead`.
- `colspan` and `rowspan` shift columns. Expand them before mapping.
- A nested table must not leak its cells into the outer one.
- Keep units from the header with the value: "Weight (kg)".

## Field mapping

Write the mapping down before coding:

| Field | Primary source | Fallback | If both are missing |
|---|---|---|---|
| name | JSON-LD `name` | `h1` | Reject the record |
| price | JSON-LD `offers.price` | `[itemprop=price]` | Store null and count it |
| url | canonical link | Request URL | Cannot happen |

Store where each value came from while you develop. It makes wrong values quick to trace.

## Extraction with a language model

Use it for irregular text, not for templates.

- Give a JSON schema and ask for null when a value is absent.
- Ask for the exact source text of each important value, then check by code that this text occurs on the page.
- Validate with `scripts/validate_records.py` and review a sample by hand before scaling up.
- Separate page text clearly from your instructions, and give the model no tools while it reads pages.
