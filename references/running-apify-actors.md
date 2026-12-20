# Running Apify Actors

An Actor is a ready-made scraper that runs on Apify and bills the caller. Use one when a maintained Actor covers the source better than code you would have to maintain.

## Before the first run

- The user creates an Apify account and sets the `APIFY_TOKEN` environment variable. Never ask for the token in chat, and never put it in a URL or a file in the repository.
- Check that the collection itself is permitted. See [access-and-compliance](access-and-compliance.md). Paying for an Actor does not transfer that responsibility.

## Workflow

- **Find candidates.** Start with [apify-actor-catalog.json](../tools/apify-actor-catalog.json), or search: `python scripts/apify_actor.py search google maps`.
- **Inspect.** `python scripts/apify_actor.py info compass/crawler-google-places` prints the pricing and the current input schema. Field names differ between Actors that look alike, so never reuse an input from memory.
- **Plan.** Run the command below without `--yes`. It prints the plan and starts nothing.
- **Confirm.** Show the user the Actor, the input, the record limit and the spending limit. Start only after a clear yes.
- **Test small.** Run 5 to 20 records first and check the fields, then scale up.
- **Validate.** Run `scripts/validate_records.py` on the export before using it.

```powershell
python scripts/apify_actor.py run compass/crawler-google-places --input input.json --max-charge 1 --max-items 20 --out places.json
```

Add `--yes` to start the billed run.

## Limits

| Pricing model | What limits cost |
|---|---|
| Pay per event | `--max-charge` |
| Pay per result | `--max-items` |
| Pay per usage, or rental | The Actor's own input limits and `--timeout` |

The script sends both limits, but an Actor honors only those its pricing model supports. Some Actors require a minimum charge limit, which `info` shows. Set the Actor's own maximum field as well, for example `maxItems` or `resultsLimit`.

The script aborts the run when its waiting time ends, so that a forgotten run does not keep billing. Data collected until then stays available through `results <run-id>`.

## Choose an Actor

Compare recent users, the last update, open issues, the price per thousand results and whether the output has the fields you need. Prefer Actors that work without your login. Never hand over personal account cookies to an Actor.

## Chains

The catalog lists useful chains, such as places first and then contact data from their websites. Between two steps:

- Filter and deduplicate the first result, since each extra record costs money in the second step.
- Keep a join key, for example the website or the place URL.
- Ask for confirmation again when the second step has its own cost.

## When a run fails

| Status or symptom | Check |
|---|---|
| `FAILED` | The run log in the console, then the input against the schema |
| `TIMED-OUT` or aborted | Partial data with `results`, then a smaller input |
| `SUCCEEDED` with 0 items | A private or empty source, wrong URL form, or a changed site |
| HTTP 402 | The account limit. The user decides about more budget |
| Fields missing | Whether an option such as "include details" is off by default |

Apify also offers an MCP server at `mcp.apify.com` with tools to search and inspect Actors. The same confirmation rule applies to runs started there.
