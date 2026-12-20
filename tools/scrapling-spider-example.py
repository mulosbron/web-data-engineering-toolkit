"""
Example Scrapling spider for a practice site that allows scraping: paced, robots-aware and resumable.

Install: pip install "scrapling[fetchers]"
Run:     python tools/scrapling-spider-example.py
Follow-up: python scripts/validate_records.py quotes.json --min-records 50 --unique text,author

Uses the Scrapling public API (BSD-3-Clause, see tools/third-party-notices.md).
"""
from datetime import datetime, timezone

from scrapling.spiders import Response, Spider


class QuotesSpider(Spider):
    name = "quotes"
    start_urls = ["https://quotes.toscrape.com/"]
    allowed_domains = {"quotes.toscrape.com"}
    robots_txt_obey = True  # Scrapling leaves this off by default
    concurrent_requests = 2
    download_delay = 1.0

    async def parse(self, response: Response):
        for quote in response.css(".quote"):
            yield {
                "text": quote.css(".text::text").get(""),
                "author": quote.css(".author::text").get(""),
                "tags": quote.css(".tag::text").getall(),
                "url": response.url,
                "scraped_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
        next_page = response.css(".next a::attr(href)").get()
        if next_page:
            yield response.follow(next_page, callback=self.parse)


if __name__ == "__main__":
    result = QuotesSpider(crawldir="crawl-state").start()  # Ctrl+C pauses, the next run resumes
    result.items.to_json("quotes.json", indent=True)
    print(f"{len(result.items)} records, {result.stats.requests_count} requests")
