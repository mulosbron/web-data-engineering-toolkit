# Scrapling

Scrapling is a Python library with fast parsing, HTTP fetchers and a spider framework. Class names were checked against version 0.5.2. License: BSD-3-Clause.

## Install

```powershell
pip install -U "scrapling[fetchers]"
```

The `fetchers` extra matters: an older `curl_cffi` next to a newer Scrapling fails with an error about an unexpected keyword argument.

## Choose a fetcher

| Class | What it does | Use for |
|---|---|---|
| `Fetcher`, `AsyncFetcher` | HTTP requests | Static pages and JSON endpoints |
| `FetcherSession` | Keeps cookies and connections | Several pages of one site |
| `Selector` | Parses HTML you already have | Saved pages, and pages rendered elsewhere |

Version 0.5 has no plain browser fetcher. Its browser classes are built around stealth and challenge solving, which this toolkit leaves out on purpose. For pages that need rendering, load them with Playwright and parse the result:

```python
from scrapling.parser import Selector

html = page.content()  # a Playwright page, see playwright-automation
names = Selector(html).css("[data-product-id] h2::text").getall()
```

## Parse

```python
from scrapling.fetchers import Fetcher

page = Fetcher.get("https://quotes.toscrape.com/", timeout=20)
if page.status != 200:
    raise RuntimeError(page.status)
for quote in page.css(".quote"):
    print(quote.css(".text::text").get(), quote.css(".author::text").get())
```

- `.css()` and `.xpath()` return lists. `.get()` takes the first value, `.getall()` all of them.
- `::text` and `::attr(name)` select text and attributes.
- `find_similar()` finds elements built like the one you have.

## Spiders

[scrapling-spider-example.py](../tools/scrapling-spider-example.py) is a complete runnable spider. These defaults need your attention:

| Setting | Default | Suggested |
|---|---|---|
| `robots_txt_obey` | `False` | `True` |
| `allowed_domains` | empty | Always set |
| `concurrent_requests` | 4 | 1 to 4 for each site |
| `download_delay` | 0 | 1 second or more |
| `autothrottle_enabled` | `False` | `True` for long crawls |

Autothrottle adapts the delay to response times and honors `Retry-After`.

- Callbacks are async generators that yield dictionaries or requests.
- `response.follow(url, callback=self.parse_item)` resolves relative links.
- Pass `crawldir="state"` to pause with Ctrl+C and resume later.
- `development_mode = True` caches responses on disk while you write selectors. Turn it off for real runs.
- `CrawlSpider` follows links by rule, `SitemapSpider` reads sitemaps, and `XMLFeedSpider` and `CSVFeedSpider` read feeds.
- `result.items.to_json(path)` and `to_jsonl(path)` export. `result.stats` holds counts, including requests refused by robots.txt.

Check `failed_requests_count` and `blocked_requests_count` after each run. A finished spider is not proof of complete data.

## Adaptive selectors

```python
from scrapling.fetchers import Fetcher

Fetcher.configure(adaptive=True)
page = Fetcher.get("https://example.com/product")
price = page.css("#price", auto_save=True)   # first run stores the element's features
price = page.css("#price", adaptive=True)    # later runs find the closest match
```

The match is by similarity and can be wrong. Validate the values, and log when the plain selector stopped matching.

## Proxies

A proxy is a legitimate tool for seeing a site from a region where you operate, or for leaving through an approved company address. Do not rotate proxies to escape a limit or a block.
