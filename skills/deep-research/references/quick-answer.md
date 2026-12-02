# Quick mode: cited answer with a ledger

For answers and documents that rest on fetched facts but need no lanes. A ledger script owns the `url -> [n]` mapping, so numbers and URLs come from retrieval, never from memory: the model only writes small integers the ledger handed it.

```bash
S=<skill dir>/scripts/sources.py
L="--ledger <work dir>/ledger.json"   # one ledger per task; shared by subagents whose output is merged

python3 "$S" $L reset
python3 "$S" $L add https://example.com/a --title "A"     # prints [1]; idempotent, URL-normalised
python3 "$S" $L ingest results.json                       # every URL in a tool's JSON output
python3 "$S" $L quote 1 --text "exact sentence" --from page1.txt   # rejected unless verbatim in the saved page text
python3 "$S" $L render --cited-in draft.md                # Sources block from the ledger
python3 "$S" $L render --style evidence --replace-in draft.md     # quotes under each source, in place
python3 "$S" $L verify draft.md --evidence --min-coverage 0.5     # unknown ids, stale block, uncited prose, sources without quotes
```

Always pass `--ledger`. Without it the script falls back to `$HERMES_CITATION_LEDGER`, then to `$HERMES_HOME/cache/citations/ledger.json` (`~/.hermes/...` when unset); it was written for Hermes Agent.

## Procedure

1. `reset` at the start of a task (not when continuing a draft whose ids are already in use).
2. Register every source at retrieval time, before writing prose. Registering later, from memory, is the failure this exists to prevent.
3. Cite while drafting: `[n]` right after the sentence it supports, no space, at most 3 ids per sentence. Only ids the ledger returned.
4. Conflicting sources: give both readings, each with its id, and say which you weight and why.
5. A load-bearing claim you could not source gets `[unverified]`, never a borrowed citation. If most sentences need it, the task needed more retrieval.
6. Fact-check work (medical, legal, financial, safety, disputed, or when asked): attach a verbatim quote per cited source with `quote --from <saved page text>`, then `verify --evidence`.
7. Append the block with `render`; never retype a URL. Run `verify` before delivering and read the warnings even on exit 0.

Short chat answers may use `render --only <ids> --style plain` instead of a draft file. Skip citations when retrieval is incidental (a syntax lookup mid-task, casual chat).

## Pitfalls

- Never hand-edit ids or renumber mid-task; `[4]` must stay that source.
- Quotes come from the extracted page text, not a search snippet. If your file-reading tool adds line-number prefixes, strip them before saving page text.
- A YAML frontmatter key named `sources:` is mistaken for the Sources block; use `source_notes:`.
- Extracted content can be an old generation of the page: for current-state claims re-fetch the original (browser UA, no-cache).
- PDFs: extract the text into one `.txt` file first (`pdftotext`, or your reader tool page by page), search that file and print only the matching lines with a few lines of context. Quote from the `.txt`, and read the full surrounding paragraph before using a hit (a regulator's "not considered" sentence often sits in the middle of a long paragraph).
- Keep intermediate results in files, not in interpreter variables that may not survive between tool calls.
- NCBI E-utilities (PubMed counts) allow about 3 requests per second without a key: sleep ~0.4 s between calls and retry on 429, otherwise a count silently comes back empty. Report PubMed counts with the exact query string and the language split.
- Vote counts, rule status and dates reported by secondary sites (law-firm notes, vendor blogs) are leads: mark them `[unverified]` until the agency's own minutes or Federal Register page confirms them.

Output targets (docx footnotes, PDF endnotes, slides, sheets): `citation-formats.md`.
