# Crawl4AI

Crawl4AI is a Python crawler built on Playwright that returns Markdown and structured records. These notes were written for version 0.9. Check the installed version with `pip show crawl4ai`, because names have changed between releases.

## Install

```powershell
pip install crawl4ai
crawl4ai-setup
crawl4ai-doctor
```

`crawl4ai-setup` downloads a browser.

## One page to clean Markdown

```python
import asyncio
from crawl4ai import AsyncWebCrawler, BrowserConfig, CacheMode, CrawlerRunConfig
from crawl4ai.content_filter_strategy import PruningContentFilter
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator

async def main():
    run = CrawlerRunConfig(
        cache_mode=CacheMode.ENABLED,
        check_robots_txt=True,
        markdown_generator=DefaultMarkdownGenerator(content_filter=PruningContentFilter()),
        wait_for="css:article",
        page_timeout=30_000,
    )
    async with AsyncWebCrawler(config=BrowserConfig(headless=True)) as crawler:
        result = await crawler.arun("https://example.com/article", config=run)
        if not result.success:
            raise RuntimeError(f"{result.status_code}: {result.error_message}")
        print(result.markdown.fit_markdown)

asyncio.run(main())
```

`raw_markdown` is the whole page. `fit_markdown` is the filtered version and needs a content filter. A filter can remove content you want, so compare both on a few pages.

## Structured records without a model

```python
from crawl4ai import JsonCssExtractionStrategy

schema = {
    "name": "products",
    "baseSelector": "[data-product-id]",
    "fields": [
        {"name": "id", "type": "attribute", "attribute": "data-product-id"},
        {"name": "name", "selector": "h2", "type": "text"},
        {"name": "price", "selector": "[itemprop=price]", "type": "attribute", "attribute": "content"},
    ],
}
run = CrawlerRunConfig(extraction_strategy=JsonCssExtractionStrategy(schema), check_robots_txt=True)
```

`result.extracted_content` is a JSON string. Use `LLMExtractionStrategy` only for pages without a common template. You can also let a model propose a CSS schema once and then run that schema without the model.

## Many pages

- `arun_many(urls, config=run, dispatcher=...)` runs several URLs. `MemoryAdaptiveDispatcher` limits sessions by memory, and `RateLimiter` sets the delay, backoff and retries.
- `BFSDeepCrawlStrategy(max_depth=2, max_pages=50, include_external=False)` follows links. Always set `max_pages`, and add URL filters.
- `stream=True` yields results as they arrive, which keeps memory flat.

## Dynamic pages

- `wait_for="css:.item"` or `wait_for="js:() => document.querySelectorAll('.item').length > 20"` waits for content.
- `js_code` runs an action such as a click on "Load more". `session_id` keeps the page open between calls, and `js_only=True` continues in it.
- Close a session with `crawler.crawler_strategy.kill_session(session_id)`.

## Command line and server

```powershell
crwl https://example.com/docs -o markdown-fit
crwl https://example.com/docs --deep-crawl bfs --max-pages 10
```

The Docker image serves an API on port 11235. Bind it to the local machine, require a token, and do not accept target URLs from strangers: a crawler inside your network can reach internal addresses.

## What to leave off

The library offers options that imitate people or hide automation, such as `magic`, `simulate_user` and `override_navigator`. This toolkit does not use them. See [access-and-compliance](access-and-compliance.md).

## Failure signs

| Symptom | Likely cause |
|---|---|
| Empty Markdown with status 200 | Content loads later. Set `wait_for` |
| `fit_markdown` is empty | No content filter, or the filter is too strict |
| Extracted list is `[]` | `baseSelector` does not match the rendered page |
| Old content | The cache. Use `CacheMode.BYPASS` for a fresh copy |
