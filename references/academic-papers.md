# Academic papers

## Where to search

| Source | Good for | Access |
|---|---|---|
| Semantic Scholar | All fields, citations, links between papers | API, with a higher limit with a key |
| arXiv | Preprints in physics, mathematics, computer science | Open API, about one request every three seconds |
| PubMed | Medicine and life sciences | E-utilities API |
| OpenAlex, Crossref | Metadata and DOIs | Open APIs |
| Publisher pages | The version of record | Often a paywall |

## Commands

```powershell
python scripts/paper_search.py search "retrieval augmented generation evaluation" --limit 10
python scripts/paper_search.py arxiv "cat:cs.CL AND ti:retrieval" --limit 10
python scripts/paper_search.py detail 2310.06825
python scripts/paper_search.py citations 10.1038/nature14539 --limit 20
python scripts/paper_search.py download 2310.06825 --out-dir papers
python scripts/paper_search.py read papers/2310.06825.pdf --max-pages 12
```

Semantic Scholar often answers with HTTP 429 when no key is set. The script waits and retries, then stops with an error. `S2_API_KEY` raises the limit. `read` needs `pypdf`.

## Search strategy

- Start with a recent survey to learn the vocabulary.
- Go back through references for the foundations, and forward through citations for what came later.
- Write down the query, the date and the number of results, so someone else can repeat the search.
- Define inclusion criteria before you read titles.
- Stop when new searches bring back papers you already have.

## Read in three passes

- **First pass:** title, abstract, figures, conclusion. Decide whether it matters.
- **Second pass:** method, data, main results, limitations.
- **Third pass:** proofs, hyperparameters or protocols, only when you build on it.

For each paper, record the question, method, data, main result with numbers, limits stated by the authors, and limits you see.

## Judge the evidence

- A preprint has not been peer reviewed. Look for a published version, a newer arXiv version or a retraction.
- Citation counts favor old papers and popular topics. They do not measure correctness.
- Check the baseline, the sample size and whether code and data are available.
- A result on one benchmark supports a claim about that benchmark.
- The `tldr_machine_generated` field is a model's summary. Do not cite it.

## Cite correctly

Take title, authors, year, venue and DOI from the API or the publisher, never from memory. Open each reference before you cite it. An abstract supports only what the abstract says, so state when you did not read the full text.

## Access and rights

Use open copies: arXiv, repositories, the `open_pdf` field, or the author's page. Ask a library for the rest. Do not use sites that share papers without permission. Text layers in PDFs lose formulas and tables, so check numbers against the page itself.
