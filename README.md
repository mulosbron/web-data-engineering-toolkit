# Web Data Engineering Toolkit

An agent toolkit for collecting data from the web: scraping, crawling, browser automation, Apify Actors, data cleaning, market and social data, research and transcripts. It works with Claude Code and other coding agents that read `SKILL.md`.

It has two modes. **Mode A** creates something: a collection plan, a scraper, a clean dataset or a cited report. **Mode B** audits a collector or dataset you already have, using several specialists and one final report.

The toolkit checks whether data may be collected before it decides how. It does not bypass logins, paywalls, CAPTCHAs or blocks.

## Repository structure

```text
web-data-engineering-toolkit/
├── SKILL.md
├── README.md
├── agents/
│   ├── browser-automation-engineer.md
│   ├── collection-report-synthesizer.md
│   ├── collection-strategist.md
│   ├── crawler-engineer.md
│   ├── data-quality-engineer.md
│   ├── extraction-engineer.md
│   ├── market-and-social-data-analyst.md
│   ├── media-and-transcript-specialist.md
│   ├── provider-and-actor-engineer.md
│   └── web-research-analyst.md
├── references/
│   ├── academic-papers.md
│   ├── access-and-compliance.md
│   ├── browser-agents.md
│   ├── building-apify-actors.md
│   ├── cleaning-and-normalization.md
│   ├── content-for-llms.md
│   ├── crawl4ai.md
│   ├── crawling-and-pagination.md
│   ├── datasets-and-monitoring.md
│   ├── go-browser-automation.md
│   ├── hosted-scraping-apis.md
│   ├── market-and-lead-data.md
│   ├── method-selection.md
│   ├── pacing-and-errors.md
│   ├── playwright-automation.md
│   ├── running-apify-actors.md
│   ├── scrapling.md
│   ├── selectors-and-resilience.md
│   ├── social-platform-data.md
│   ├── structured-extraction.md
│   ├── video-and-transcripts.md
│   └── web-research-workflow.md
├── scripts/
│   ├── apify_actor.py
│   ├── audit_scraper.py
│   ├── browser_check.py
│   ├── clean_records.py
│   ├── diff_datasets.py
│   ├── page_extract.py
│   ├── paper_search.py
│   ├── record_io.py
│   ├── robots_check.py
│   ├── test_toolkit.py
│   ├── validate_records.py
│   ├── validate_toolkit.py
│   └── video_transcript.py
└── tools/
    ├── actor-config-example.json
    ├── actor-dataset-schema-example.json
    ├── actor-input-schema-example.json
    ├── actor-output-schema-example.json
    ├── actor-store-schema-example.json
    ├── apify-actor-catalog.json
    ├── cleaning-rules-example.json
    ├── collection-brief.schema.json
    ├── collection-finding.schema.json
    ├── collection-plan-template.md
    ├── record-schema-example.json
    ├── research-report-template.md
    ├── scrapling-spider-example.py
    ├── source-card-template.md
    └── third-party-notices.md
```

There are no nested subdirectories inside `agents/`, `references/`, `scripts/` or `tools/`.

## Agent map

| Agent | Work |
|---|---|
| `agents/collection-strategist.md` | Access review, source choice and method plan |
| `agents/extraction-engineer.md` | Structured data, selectors and field mapping |
| `agents/browser-automation-engineer.md` | Rendered pages, interaction flows and browser agents |
| `agents/crawler-engineer.md` | Multi-page crawls, pagination, pacing and resume |
| `agents/provider-and-actor-engineer.md` | Apify Actors and hosted scraping APIs |
| `agents/data-quality-engineer.md` | Cleaning, validation, comparison and monitoring |
| `agents/market-and-social-data-analyst.md` | Prices, reviews, competitors, leads and public social data |
| `agents/web-research-analyst.md` | Web, news and academic research with citations |
| `agents/media-and-transcript-specialist.md` | Transcripts, video summaries and reusable media |
| `agents/collection-report-synthesizer.md` | One verified, ranked audit report |

## Example prompts

> Check whether we may collect the product prices on this site, and plan the simplest way to do it.

> Write a crawler for this documentation site that can resume after a stop.

> Audit the scraper in `./collector` and the dataset it produced yesterday.

> Compare today's export with last week's and tell me which prices changed.

> Find recent papers on retrieval evaluation and summarize where they disagree.

> Get the transcript of this video and list the main points with time links.

## References

| Area | Files in `references/` |
|---|---|
| Plan | `access-and-compliance.md`, `method-selection.md` |
| Extract and clean | `structured-extraction.md`, `selectors-and-resilience.md`, `cleaning-and-normalization.md` |
| Crawl | `crawling-and-pagination.md`, `pacing-and-errors.md`, `crawl4ai.md`, `scrapling.md` |
| Browser | `playwright-automation.md`, `go-browser-automation.md`, `browser-agents.md` |
| Providers | `running-apify-actors.md`, `building-apify-actors.md`, `hosted-scraping-apis.md` |
| Analysis | `market-and-lead-data.md`, `social-platform-data.md` |
| Research and media | `web-research-workflow.md`, `academic-papers.md`, `video-and-transcripts.md`, `content-for-llms.md` |
| Operate | `datasets-and-monitoring.md` |

## Scripts

Run these from the repository folder.

```powershell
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

```powershell
python scripts/validate_toolkit.py
python -m unittest scripts/test_toolkit.py -v
```

## Tools

`tools/` holds JSON Schemas for the collection brief and audit findings, example rules and record schemas, a catalog of Apify Actors, example Actor configuration files, Markdown templates and a runnable Scrapling spider.

## Requirements

- Python 3.10 or newer. Most scripts use only the standard library.
- `playwright` with Chromium for `browser_check.py page`.
- `yt-dlp` for fetching captions.
- `pypdf` for reading PDFs in `paper_search.py`.
- `scrapling[fetchers]` for the example spider.
- `APIFY_TOKEN` for running Actors. `S2_API_KEY` is optional and raises the Semantic Scholar limit.

## Limitations

- The access checks support your decision. They are not legal advice.
- `page_extract.py` does not run JavaScript.
- `audit_scraper.py` matches patterns. Its findings need a look at the code.
- Library versions, Actor names and prices change. Check the current documentation and `apify_actor.py info`.
- Semantic Scholar often limits requests without a key.

## Credits and sources

The toolkit was rewritten from a collection of open skills and project documentation. Projects, licenses and notices are listed in [tools/third-party-notices.md](tools/third-party-notices.md).
