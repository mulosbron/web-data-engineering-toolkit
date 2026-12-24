# Web Data Engineering Toolkit

Helps you collect data from the web and trust the result: scraping, crawling, browser automation, Apify Actors, cleaning, price and social data, research and transcripts.

It checks whether data may be collected before it decides how. It does not bypass logins, paywalls, CAPTCHAs or blocks.

## Try asking

- "Check whether we may collect the product prices on this site, and plan the simplest way to do it."
- "Write a crawler for this documentation site that can resume after a stop."
- "Audit the scraper in `./collector` and the dataset it produced yesterday."
- "Compare today's export with last week's and tell me which prices changed."
- "Find recent papers on retrieval evaluation and summarize where they disagree."
- "Get the transcript of this video and list the main points with time links."

## Install

```bash
git clone https://github.com/mulosbron/web-data-engineering-toolkit ~/.claude/skills/web-data-engineering-toolkit
```

This is the Claude Code skills folder. For another agent that reads `SKILL.md`, clone into its skills folder instead. Then describe your task in plain language: [SKILL.md](SKILL.md) picks the mode and the agents.

## Modes

| Mode | Use it when | You get |
|---|---|---|
| **A: Create** | You need data, a scraper or research | A collection plan, a working scraper, a clean dataset or a cited report |
| **B: Audit** | You have a scraper or dataset to check | Several specialist reviews merged into one report |

## Agents

| Agent | Use it for |
|---|---|
| [collection-strategist](agents/collection-strategist.md) | Access review, source choice and method |
| [extraction-engineer](agents/extraction-engineer.md) | Structured data, selectors and field mapping |
| [browser-automation-engineer](agents/browser-automation-engineer.md) | Rendered pages, interaction flows and browser agents |
| [crawler-engineer](agents/crawler-engineer.md) | Multi-page crawls, pagination, pacing and resuming |
| [provider-and-actor-engineer](agents/provider-and-actor-engineer.md) | Apify Actors and hosted scraping APIs |
| [data-quality-engineer](agents/data-quality-engineer.md) | Cleaning, validation, comparison and monitoring |
| [market-and-social-data-analyst](agents/market-and-social-data-analyst.md) | Prices, reviews, competitors, leads and public social data |
| [web-research-analyst](agents/web-research-analyst.md) | Web, news and academic research with citations |
| [media-and-transcript-specialist](agents/media-and-transcript-specialist.md) | Transcripts and video summaries |
| [collection-report-synthesizer](agents/collection-report-synthesizer.md) | Merging audit findings into one report |

## What's inside

| Folder | Contents |
|---|---|
| `agents/` | Ten specialist prompts |
| `references/` | Guides for access, extraction, crawling, browsers, providers and research |
| `scripts/` | Extraction, cleaning, validation, comparison and audit |
| `tools/` | Brief and finding schemas, example rules, Actor catalog and configuration, report templates, a runnable Scrapling spider |

## References

| Topic | Guides |
|---|---|
| Plan | [access-and-compliance](references/access-and-compliance.md), [method-selection](references/method-selection.md) |
| Extract and clean | [structured-extraction](references/structured-extraction.md), [selectors-and-resilience](references/selectors-and-resilience.md), [cleaning-and-normalization](references/cleaning-and-normalization.md) |
| Crawl | [crawling-and-pagination](references/crawling-and-pagination.md), [pacing-and-errors](references/pacing-and-errors.md), [crawl4ai](references/crawl4ai.md), [scrapling](references/scrapling.md) |
| Browser | [playwright-automation](references/playwright-automation.md), [go-browser-automation](references/go-browser-automation.md), [browser-agents](references/browser-agents.md) |
| Providers | [running-apify-actors](references/running-apify-actors.md), [building-apify-actors](references/building-apify-actors.md), [hosted-scraping-apis](references/hosted-scraping-apis.md) |
| Analysis | [market-and-lead-data](references/market-and-lead-data.md), [social-platform-data](references/social-platform-data.md) |
| Research and media | [web-research-workflow](references/web-research-workflow.md), [academic-papers](references/academic-papers.md), [video-and-transcripts](references/video-and-transcripts.md), [content-for-llms](references/content-for-llms.md) |
| Operate | [datasets-and-monitoring](references/datasets-and-monitoring.md) |

## Scripts

Run from the toolkit folder.

```bash
python scripts/robots_check.py https://example.com/products
python scripts/page_extract.py https://example.com/products/1 --only jsonld,tables
python scripts/browser_check.py page http://localhost:3000 --viewports desktop,mobile --out-dir shots
python scripts/clean_records.py raw.json --rules tools/cleaning-rules-example.json --out clean.json
python scripts/validate_records.py clean.json --schema tools/record-schema-example.json --unique url
python scripts/diff_datasets.py old.json new.json --key url --max-drop 0.3
python scripts/audit_scraper.py path/to/scraper
python scripts/apify_actor.py search google maps
python scripts/paper_search.py arxiv "graph neural networks" --limit 5
python scripts/video_transcript.py fetch <youtube-url> --timestamps --out transcript.md
```

`apify_actor.py run` prints a plan and starts a billed run only when you add `--yes`. It always needs a spending limit.

Check the toolkit itself:

```bash
python scripts/validate_toolkit.py
python -m unittest scripts/test_toolkit.py -v
```

## Requirements

- Python 3.10 or newer. Most scripts use only the standard library.
- `playwright` with Chromium for `browser_check.py page`.
- `yt-dlp` for fetching captions.
- `pypdf` for reading PDFs in `paper_search.py`.
- `scrapling[fetchers]` for the example spider.
- `APIFY_TOKEN` for running Actors. `S2_API_KEY` is optional and raises the Semantic Scholar limit.

## Limits

- The access checks support your decision. They are not legal advice.
- `page_extract.py` does not run JavaScript.
- `audit_scraper.py` matches patterns. Its findings need a look at the code.
- Library versions, Actor names and prices change. Check the current documentation and `apify_actor.py info`.
- Semantic Scholar often limits requests without a key.

## Related toolkits

- [document-processing-toolkit](https://github.com/mulosbron/document-processing-toolkit): OCR, PDF and Office files
- [database-engineering-toolkit](https://github.com/mulosbron/database-engineering-toolkit): schemas, queries and migrations
- [seo-and-geo-toolkit](https://github.com/mulosbron/seo-and-geo-toolkit): search visibility and content structure

## Credits

The toolkit was rewritten from a collection of open skills and project documentation. Projects, licenses and notices are listed in [tools/third-party-notices.md](tools/third-party-notices.md).
