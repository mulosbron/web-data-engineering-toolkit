# Method selection

Use the cheapest method that returns correct data. Each step down this list costs more time, money and maintenance.

| Order | Method | Use when | Watch for |
|---|---|---|---|
| First | Official API, feed or download | It exists and covers the fields | Quotas, license terms |
| Second | JSON the page already loads or embeds | Product, article, listing and search pages | Undocumented endpoints change without notice |
| Third | Plain HTTP and an HTML parser | The content is in the first response | Encoding, inconsistent markup |
| Fourth | A real browser | Content appears only after scripts run or a user acts | Ten to a hundred times the cost per page |
| Fifth | Hosted API or a ready-made Actor | A complex source, scale, or no wish to run infrastructure | Price per result, vendor terms, the permission question stays yours |
| Last | Extraction by a language model | Pages vary too much for selectors | Invented values, cost, variation between runs |

## Find out which one you need

- Fetch the page without a browser: `python scripts/page_extract.py <url>`. If JSON-LD or a table holds the fields, you are done.
- Compare the raw HTML with what you see in the browser. Content missing from the raw HTML is rendered by scripts.
- Look at the network requests: `python scripts/browser_check.py page <url>` lists the JSON endpoints a page calls. If an endpoint is public and permitted, request it directly with the same paging parameters.
- Try three different pages, including one with missing fields, before you settle.

## Read in layers

When you research rather than build a dataset, avoid loading whole pages:

| Layer | Get | Stop when |
|---|---|---|
| Skim | Title, description, headings | The page is clearly irrelevant |
| Targeted | The one section or table you need | The question is answered |
| Full | The main content as Markdown | You need the whole argument |
| Browser | The rendered page | The first three return an empty shell |

Open a few good pages rather than many mediocre ones. Three per question is a useful ceiling before you stop and reconsider the search.

## Common shortcuts

- **GitHub:** use the REST API or `gh` for repository metadata, the file tree and single files. Do not scrape the HTML.
- **Documentation:** look for `llms.txt`, a Markdown version of the page or the source repository.
- **Online stores:** product pages often carry JSON-LD with name, price, currency and availability.
- **Many old pages:** a sitemap gives URLs and change dates without crawling.

## Signs of the wrong method

- You wait for a full browser to read text that is already in the HTML.
- You send each page to a language model although all pages share one template.
- You pay a provider for a site that offers a free export.
- You keep repairing selectors every week on a site with a stable JSON endpoint.
