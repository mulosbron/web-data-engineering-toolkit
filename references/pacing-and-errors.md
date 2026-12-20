# Pacing and errors

The site's capacity sets your speed. A crawler that slows down for a struggling server also gets better data.

## Starting values

| Situation | Concurrency per host | Delay |
|---|---|---|
| Small or unknown site | 1 | 2 to 5 seconds |
| Large public site | 2 to 4 | About 1 second |
| API with a documented limit | What the limit allows, minus a margin | From the rate headers |
| Your own site | What load tests support | Agreed with the team |

Use the `Crawl-delay` in robots.txt when it is longer. Add a small random share to the delay to spread the load. Its purpose is to avoid bursts, not to look human.

## Decide by response

| Response | Meaning | Action |
|---|---|---|
| 200 with the expected content | Fine | Continue |
| 200 with a challenge, login or empty shell | Not your data | Stop this host, do not save it as a record |
| 301, 302 | Moved | Follow a few hops, stay on allowed hosts |
| 304 | Unchanged | Keep the stored copy |
| 400, 422 | Your request is wrong | Fix it, never retry unchanged |
| 401, 403 | Not allowed | Stop, and review access |
| 404, 410 | Gone | Mark the record as removed |
| 429 | Too fast | Wait for `Retry-After`, then halve the rate |
| 500, 502, 503, 504 | Temporary problem | Retry with backoff, a few times |
| Timeout or reset | Network or overload | Retry with backoff, and lower concurrency |

## Retry rules

- Wait 1, 2, 4, 8 seconds with jitter, up to a ceiling. `Retry-After` wins when it is present. It can be a number of seconds or a date.
- Retry at most three to five times, then record the failure and move on.
- Retry only requests that are safe to repeat. A lost answer to a POST that starts a paid job may still have started it.
- Set connect and read timeouts on every request.

```python
import email.utils, random, time

def wait_before_retry(attempt: int, retry_after: str | None) -> float:
    if retry_after:
        if retry_after.isdecimal():
            return min(float(retry_after), 600)
        when = email.utils.parsedate_to_datetime(retry_after)
        return min(max(0.0, when.timestamp() - time.time()), 600)
    return min(2 ** attempt, 60) * random.uniform(0.5, 1.0)
```

## Circuit breaker

Pause the host when errors pass a threshold, for example ten in a row or 20% of the last hundred. Try one request after the pause. Stop the run and tell a person when it fails again.

## Caching

Keep responses on disk while you develop, so that changing a selector does not send the same requests again. Scrapling calls this `development_mode`, and Crawl4AI uses `CacheMode.ENABLED`.

## Log enough to explain a bad record

URL, final URL, status, size, time, attempt, parser version and the number of records found. Leave out cookies, authorization headers and personal data.
