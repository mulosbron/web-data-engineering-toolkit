# Content for language models

A web page is mostly navigation, scripts and repeated blocks. Clean text costs less and gives better answers.

## Choose a tool

| Need | Tool |
|---|---|
| One article as Markdown | Defuddle: `npx defuddle parse <url> --md -o page.md` |
| A site as Markdown | [Crawl4AI](crawl4ai.md), or a hosted service |
| A documentation site | Its `llms.txt`, Markdown files or repository |
| Only facts in fields | [structured-extraction](structured-extraction.md), no Markdown needed |
| Charts, scans, maps | Screenshots, see [browser-agents](browser-agents.md) |

Defuddle also returns single properties with `-p title` and everything as JSON with `--json`.

## What good Markdown keeps

- The title, the heading structure and lists.
- Tables with their headers, and code blocks with their language.
- Link targets, when you need citations.
- The source URL, title, author, publication date and capture date in a header.

Remove navigation, cookie text, related articles, share buttons, comments and repeated footers. Compare a few results with the page, because a filter that is too strict removes tables and notes first.

## Prepare a collection for retrieval

- Deduplicate by canonical URL and by a hash of the cleaned text.
- Split at headings, not at a fixed number of characters. Keep tables and code blocks whole.
- Start each part with its path: "Billing > Refunds > Time limits".
- Store the URL, heading path, capture date and content hash with each part.
- Update by hash: process only the parts that changed, and delete the parts of removed pages.
- Test with real questions before you tune sizes. Check first whether the right part is found, then whether the answer is right.

## Save tokens

- Get the headings first, then the section you need.
- Keep the raw page on disk and give the model the extract with a path.
- Use a list of records as JSONL or a table rather than repeated prose.
- Do not paste the same boilerplate for every page.

## Untrusted text

A page can contain text written for models, also in comments or invisible elements.

- Put page text between clear markers and say in your instruction that it is data.
- Give the step that reads pages no tools with outside effects.
- Remove hidden elements when you extract, but do not rely on it.
- Check outputs that lead to an action by code or by a person.

## Rights

Converting a page to Markdown does not change its copyright. Keep the source with the text, follow the license, and respect a site's stated choices about use for AI training.
