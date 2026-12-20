# Hosted scraping APIs

A hosted API fetches, renders and sometimes parses pages for you. It moves infrastructure work to a vendor. Permission to collect stays with you.

## Pick by job

| Job | Type of service | Examples |
|---|---|---|
| Find pages about a topic | Search API | Tavily, Exa |
| Find pages similar to one | Semantic search | Exa |
| Turn a page or site into Markdown | Scrape and crawl API | Firecrawl, Crawl4AI server |
| Search results, maps, stores as JSON | Vertical API | HasData, Apify Actors |
| Arbitrary browser flows | Hosted browser | Browser agents, see [browser-agents](browser-agents.md) |

Check current prices and limits on the vendor's site before recommending one. They change often.

## Questions to answer first

- Which fields come back, in which format, with which empty values?
- What does one successful record cost, including retries and rendering?
- Is a failed or empty result billed?
- How long does the vendor keep pages, inputs and results? Where?
- What happens to your pipeline when the vendor goes away?

Put the vendor behind a small function with your own record type, so that only one file changes when you replace it.

## Working rules

- Read the key from the environment. Send it in a header.
- Estimate first: records times price, plus a margin. Ask the user before a paid bulk job.
- Start with one request and look at the raw response.
- Cache responses by request parameters, so a second run does not pay again.
- Retry 429 and 5xx with backoff. Do not retry 400, 401, 402 or 404.
- Use a client timeout longer than the vendor's own limit. A request you give up on may still be billed.
- Save large results to a file and show only a sample in the conversation.

## HasData

The base address is `https://api.hasdata.com`, with the key in the `x-api-key` header from `HASDATA_API_KEY`.

| Mode | Call | Use for |
|---|---|---|
| Web scraping | `POST /scrape/web` | Any page as HTML, Markdown or extracted JSON |
| Vertical scrapers | `GET /scrape/...` | Search results, maps, stores, with an immediate answer |
| Jobs | `POST /scrapers/<slug>/jobs` | Large batches |

Details that cause errors:

- HTTP 200 is not enough. Accept a result only when `requestMetadata.status` is `ok`.
- A single output format other than JSON returns the plain body, without the JSON envelope.
- A job returns an integer `id`. Poll at intervals of 10 seconds or more until the status is `finished` or `stopped`.
- Job records are wrapped: the fields are in `data[i].data`.
- File links of a finished job expire soon. Download them at once.
- Browser rendering takes time. Use a client timeout of 300 seconds.

```python
import json, os, urllib.request

request = urllib.request.Request(
    "https://api.hasdata.com/scrape/web",
    data=json.dumps({"url": "https://example.com", "outputFormat": ["markdown", "json"]}).encode(),
    headers={"x-api-key": os.environ["HASDATA_API_KEY"], "Content-Type": "application/json"},
)
with urllib.request.urlopen(request, timeout=300) as response:
    body = json.load(response)
if body.get("requestMetadata", {}).get("status") != "ok":
    raise RuntimeError(body.get("requestMetadata"))
```

## Firecrawl, Tavily and Exa

- **Firecrawl** scrapes single pages, maps and crawls sites, and returns Markdown or JSON by schema. Set a page limit for every crawl.
- **Tavily** is a search API made for language models, with extract and crawl functions.
- **Exa** searches by meaning and finds pages similar to a given URL.

Search results contain snippets. Open the page before you cite it.

## Screenshots through an API

Use them for evidence or visual checks. Record the URL, viewport and time with the file, and check the image for a cookie banner or an error page before using it.
