# Lookup routes per source channel

Routes that need no login and no paid key. Use them for Quick lookups and for the second route in the spot-check. Brief each lane by the evidence it must return, not by the tool.

| Lane | Route |
|---|---|
| X | Native X search in a model that has it, or the X API. Re-read a post by id through the public embed (oEmbed) endpoint. |
| Video | `yt-dlp --skip-download --write-auto-subs` for subtitles. A video-capable model for what is shown but not said. |
| Web | Web search, then open every page you quote. |
| Pages | Plain fetch first, a headless browser for JS pages, `pdftotext` for PDFs. |
| Forums | Reddit thread JSON (the thread URL plus `.json`), HN item pages or the Algolia HN API. Open the post behind the search result. |
| Papers | arXiv, Semantic Scholar or OpenAlex for discovery. Read the PDF, not the abstract. |

Run `python3 scripts/spotcheck.py claims/<lane>.jsonl` for the quote check. A local spot-check verifies a source. It says nothing about whether a remote research job finished.
