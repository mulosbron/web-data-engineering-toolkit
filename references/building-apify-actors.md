# Building Apify Actors

Build your own Actor when no existing one fits, or when you want to run your scraper on a managed platform with storage and schedules.

## Start

```powershell
npm install -g apify-cli
apify create my-actor -t ts_empty
```

Templates for an empty start are `project_empty`, `ts_empty` and `python-empty`. The user signs in with `apify login`.

| Content | Library |
|---|---|
| Static HTML | Crawlee `CheerioCrawler`, or `ParselCrawler` in Python |
| Rendered by scripts | `PlaywrightCrawler` |
| API | `HttpCrawler`, or a plain HTTP client |

Typical concurrency is 10 to 50 for HTTP crawlers and 1 to 5 for browsers on the platform. Stay below what the target site can take.

## Project files

| File | Holds | Example |
|---|---|---|
| `.actor/actor.json` | Name, version, links to schemas | [actor-config-example.json](../tools/actor-config-example.json) |
| `.actor/input_schema.json` | Input form and validation | [actor-input-schema-example.json](../tools/actor-input-schema-example.json) |
| `.actor/dataset_schema.json` | Record fields and the table view | [actor-dataset-schema-example.json](../tools/actor-dataset-schema-example.json) |
| `.actor/key_value_store_schema.json` | Files and state | [actor-store-schema-example.json](../tools/actor-store-schema-example.json) |
| `.actor/output_schema.json` | Links shown after a run | [actor-output-schema-example.json](../tools/actor-output-schema-example.json) |

The official JSON Schemas are in the npm package `@apify/json_schemas`. Validate against them in CI.

## A minimal crawler

```typescript
import { Actor, log } from 'apify';
import { CheerioCrawler } from 'crawlee';

interface Input { startUrls: { url: string }[]; maxItems?: number }

await Actor.init();
const input = await Actor.getInput<Input>();
if (!input?.startUrls?.length) await Actor.fail('startUrls is required');
const { startUrls, maxItems = 100 } = input!;
let saved = 0;

const crawler = new CheerioCrawler({
    maxConcurrency: 5,
    maxRequestsPerMinute: 60,
    maxRequestRetries: 3,
    respectRobotsTxtFile: true,
    async requestHandler({ $, request, enqueueLinks }) {
        for (const card of $('[data-product-id]').toArray()) {
            if (saved >= maxItems) return;
            saved += 1;
            await Actor.pushData({
                name: $(card).find('h2').text().trim(),
                url: new URL($(card).find('a').attr('href') ?? '', request.loadedUrl).href,
                scrapedAt: new Date().toISOString(),
            });
        }
        if (saved < maxItems) await enqueueLinks({ selector: 'a[rel=next]' });
    },
    failedRequestHandler({ request }) { log.error('Request failed', { url: request.url }); },
});
await crawler.run(startUrls);
if (saved === 0) await Actor.fail('No records found. The page layout may have changed.');
await Actor.exit();
```

## Rules that prevent trouble

- Validate input early and end with a message a user can act on.
- Use `apify/log` in JavaScript and `Actor.log` in Python. They mask tokens, which `console.log` and `print` do not.
- Fail a run that found nothing. A green run with an empty dataset hides a broken selector.
- Respect `maxItems` under concurrency: reserve the slot before the asynchronous write, as above.
- Save state for long runs. The platform can move an Actor to another server, so handle the `migrating` event or use Crawlee's queue.
- Treat scraped data as untrusted. Do not pass it to a shell, a template or a database query without escaping.

## Run and publish

```powershell
apify run
apify push
```

Local input is in `storage/key_value_stores/default/INPUT.json`, and results are in `storage/datasets/default`. Local storage is not synchronized with the platform. `apify push` uploads code, so do it only when the user asks, and check that no secrets are in the folder.

## Convert an existing program

- **JavaScript or TypeScript:** wrap the work in `Actor.init()` and `Actor.exit()`, then read `Actor.getInput()`.
- **Python:** put the work inside `async with Actor:`.
- **Other languages:** write a start script that uses `apify actor:get-input`, `apify actor:push-data` and `apify actor:set-value`. Quote every value taken from the input.

Map command-line options to input fields, tables to the dataset and files to the key-value store. Keep the program usable without Apify.

## Standby mode

Standby keeps an Actor running as a web service. Set `usesStandbyMode` in `actor.json`, listen on the port the platform provides, and answer requests with the header `x-apify-container-server-readiness-probe` quickly with status 200. Do not switch off standby in an existing Actor without asking its owner.

## Pricing

With pay per event, call `Actor.charge({ eventName: 'result' })` at the moment the user receives value. Stop when the result says that the user's limit is reached. Publishing an Actor or setting its price is the user's decision.
