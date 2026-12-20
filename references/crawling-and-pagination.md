# Crawling and pagination

A crawl needs a boundary, a memory and a stop condition before its first request.

## Find URLs

- Read `sitemap.xml` and the sitemaps listed in robots.txt. `scripts/robots_check.py <url> --json` prints them.
- Use category and listing pages when there is no useful sitemap.
- Use link following last, with a rule for which links count.

## Set the boundary

| Limit | Why |
|---|---|
| Allowed hosts and path prefixes | Links lead everywhere |
| Maximum depth | Calendars and filters create endless URLs |
| Maximum pages and records | Protects the site and your budget |
| Maximum run time | Ends a crawl that stopped making progress |
| Refused patterns | Login, cart, logout, search, print and sort URLs |

Never follow links that change state. Logout, delete and add-to-cart links exist as plain GET links on real sites.

## Normalize URLs

Compare URLs after lowercasing the scheme and host, removing the fragment and tracking parameters, and sorting the remaining parameters. Use the canonical link as the identity of a page, unless it points every page to the same place.

## Pagination patterns

| Pattern | How to walk it | Stop when |
|---|---|---|
| Next link | Follow `rel=next` or the next button | The link is missing or repeats a visited URL |
| Page number | Increase `page` | A page is empty or equals the previous one |
| Offset and limit | Increase the offset by the number of items received | Fewer items than the limit arrive |
| Cursor | Send the returned cursor | The cursor is empty |
| Load more or infinite scroll | Call the JSON request behind it | As for a cursor or an offset |
| Date ranges | Split the range into smaller windows | The range is covered |

- Many sites cap listings, for example at 1000 results. Split by category, price or date, and compare the sum with the total the site reports.
- Lists move while you read them. Deduplicate by ID and expect a few missed items with offset paging.
- An out-of-range page number often returns the last page again. Compare the IDs on each page with the ones before.

## Memory and resume

- Store the queue, visited set and results on disk, and write each record when it is complete.
- Make a second run safe: use the unique key to update a record instead of adding another.
- Record failures with URL, status, attempt count and time, so that you can retry only those.
- Use `ETag` and `Last-Modified` with conditional requests, or the sitemap's `lastmod`, to skip unchanged pages.

## Order

Breadth first suits listings and site maps. Depth first suits a narrow branch. A scored queue suits a limited page budget where some sections matter more.

Crawl code with tools: [crawl4ai](crawl4ai.md), [scrapling](scrapling.md), and [building-apify-actors](building-apify-actors.md) for Crawlee.
