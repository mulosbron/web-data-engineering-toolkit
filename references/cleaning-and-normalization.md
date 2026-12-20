# Cleaning and normalization

Clean with explicit rules. A value that needs a guess is an issue to report, not a value to store.

## Order of steps

- Decode HTML entities, then normalize Unicode.
- Trim and collapse whitespace. Remove zero-width characters.
- Turn empty markers such as "-", "N/A" and "null" into real nulls.
- Resolve relative URLs against the page they came from.
- Convert types: numbers, prices, dates, booleans.
- Validate ranges and patterns.
- Merge duplicates.
- Sort and export.

Deduplicate after cleaning, because `/p/1` and `https://example.com/p/1` are the same page only after the URL step.

```powershell
python scripts/clean_records.py raw.json --rules tools/cleaning-rules-example.json --out clean.json --report issues.json
```

## Traps by type

| Type | Trap | Rule |
|---|---|---|
| Number | `1.234` is 1234 in German and 1.234 in English | Set `"decimal"` for each source |
| Price | `$` is used by more than twenty currencies | Take the currency from the page, the JSON-LD or the site setting |
| Price | "from 19.90", "19.90 - 29.90", old price next to new price | Use separate fields, never the first number found |
| Date | `03/04/2026` | Set `"order"` for each source |
| Date | "3 hours ago" | Compute from the capture time, and store the precision |
| Rating | 8 out of 10 and 4 out of 5 | Set `"scale"`, convert to one scale and keep the original |
| Phone | No country code | Leave it unconverted, or use the country of the record and a phone library |
| Text | Curly and straight quotes, composed and decomposed accents | NFC for storage. Fold only in comparison keys |
| Boolean | A missing stock label | Unknown is null, not false |

NFKC rewrites characters such as `²` and `½`, so use it for search keys and not for stored text. It does not turn curly quotes into straight ones.

## Duplicates

Choose the key by meaning:

| Records | Key |
|---|---|
| Products | Source plus product ID, or canonical URL |
| Jobs | Title, company and location, or the posting ID |
| Events | Title, date and venue |
| Business contacts | Domain, or business name and address |
| Articles | Canonical URL |

Strip tracking parameters such as `utm_source` from URLs before comparing, but keep parameters that select content. Never merge records with an incomplete key: two records with an empty ID are not the same record.

## Keep the original

Store raw values next to the converted ones, at least until the rules have settled. Set `"keep_raw": true` in the rules file. Raw data lets you fix a rule without visiting the site again.

## Enrichment

Derived fields such as a price in another currency or a category guess need their own field name, the method and the date of the rate used. Do not overwrite collected values.
