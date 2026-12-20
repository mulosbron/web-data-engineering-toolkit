# Datasets and monitoring

A collector that fails silently is worse than one that stops. Put a gate between collection and use.

## Pipeline

```text
fetch -> store raw -> extract -> clean -> validate -> compare -> publish
```

Publish only what passes. When the gate fails, keep serving the last good dataset with its date.

## Files

| Format | Use |
|---|---|
| JSONL | Working format: append, stream, resume |
| JSON | Small results for an application |
| CSV | People and spreadsheets. Types are lost |
| Parquet or a database | Large or repeated analysis |

Each record needs a unique key, the source URL and the capture time in UTC. Each dataset needs its schema, the version of the collector and the number of failed pages.

## Validate

Describe one record as in [record-schema-example.json](../tools/record-schema-example.json), then run:

```powershell
python scripts/validate_records.py products.json --schema tools/record-schema-example.json --min-records 500 --max-null price=0.05 --unique url
```

| Check | Catches |
|---|---|
| Minimum records | A block page, broken paging |
| Empty rate per field | One broken selector |
| Types and ranges | Cleaning errors, changed formats |
| Unique key | Repeated pages |
| Comparison with the last run | Sudden drops and mass changes |

Set thresholds from a few normal runs, not from a guess. Rows that pass every check can still be wrong, so compare a random sample of about 20 records with the live pages when you build or change a collector.

## Compare captures

```powershell
python scripts/diff_datasets.py yesterday.json today.json --key url --ignore scraped_at --max-drop 0.3 --out changes.json
```

- A large drop stops the run. Find out whether the site or the collector changed.
- A field that changes in almost every record usually means a changed format.
- Confirm that a record is gone with a second run before you report a removal.

## Schedule

- Match the frequency to how fast the source changes and how fast anyone acts on it.
- Prevent overlapping runs with a lock.
- Choose a quiet time for the site, and avoid exactly midnight and full hours.
- Use conditional requests to skip unchanged pages.

## Alerts

Send an alert when there is something to do, with the run, the failed check, the expected and actual numbers and a link to a saved page. Group repeated alerts. Also alert when a run did not happen at all.

Useful signals: records per run, error rate, share of fallback selectors, empty rates, run time, cost and the age of the last good dataset.

## Audit the collector

`python scripts/audit_scraper.py <folder>` looks for secrets in code, missing timeouts, fixed waits, ignored `Retry-After`, fragile selectors and hidden errors. Each result is a lead. Read the code before you report it.

## Keep and delete

Set a period for raw pages, records and logs. Raw pages help to repair old data, but they may hold personal data. Automate deletion, and make sure a request to delete a person's data reaches copies and exports as well.
