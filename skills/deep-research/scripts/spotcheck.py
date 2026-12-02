#!/usr/bin/env python3
"""Live spot-check for research claim files.

Usage: spotcheck.py CLAIMS.jsonl [--all] [--sample 0.3] [--timeout 20]

Re-opens each selected claim's URL and checks that its quote appears on the
live page (case, whitespace, quotes and dashes normalised; a fuzzy window match
of >= 0.90 also passes). Before fetching, every number in the claim (with its
unit: %, $, x, k/m/b) must appear in the quote, else `fail: number not in quote`.
X posts are re-read by id from the public embed endpoint; videos are routed
to videocheck.py (subtitles at the timestamp). Selected = every claim with a digit in it or a
"decides": true flag, plus a random --sample share (min 3) of the rest; --all
checks everything. Writes CLAIMS.check.jsonl next to the input and prints a
summary line. Standard library only.
"""
import difflib
import html
import json
import random
import re
import sys
import time
import urllib.request
from pathlib import Path

UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15'


def norm(s):
    s = html.unescape(s)
    s = s.translate(str.maketrans({'‘': "'", '’': "'", '“': '"', '”': '"',
                                   '–': '-', '—': '-', ' ': ' '}))
    s = re.sub(r'[^\w%$.,\'"-]+', ' ', s.lower())
    return re.sub(r'\s+', ' ', s).strip()


def page_text(url, timeout):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'en-US,en;q=0.9'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        ctype = r.headers.get_content_type()
        if ctype == 'application/pdf' or 'pdf' in ctype:
            raise ValueError('PDF body: check it with a PDF reader (pdftotext) or by hand')
        raw = r.read(6_000_000).decode(r.headers.get_content_charset() or 'utf-8', errors='replace')
    raw = re.sub(r'(?is)<(script|style|noscript)[^>]*>.*?</\1>', ' ', raw)
    return norm(re.sub(r'(?s)<[^>]+>', ' ', raw))


NUM = re.compile(r'(?<![\w#./-])(\$)?(\d[\d,]*(?:\.\d+)?)(?:\s*(%|percent\b|x\b|times\b|k\b|m\b|bn?\b|million\b|billion\b)|(?![\w-]))', re.I)
UNIT = {'%': '%', 'percent': '%', 'x': 'x', 'times': 'x', 'k': 'k', 'm': 'm', 'million': 'm', 'b': 'b', 'bn': 'b', 'billion': 'b'}


def numbers(text):
    """(value, unit) pairs; years 1990-2039 and list ids are ignored, '$' counts as a unit."""
    out = set()
    for m in NUM.finditer(text or ''):
        dollar, raw, unit = m.group(1), m.group(2).replace(',', ''), (m.group(3) or '').lower()
        try:
            v = float(raw)
        except ValueError:
            continue
        if not unit and not dollar and v.is_integer() and 1990 <= v <= 2039:
            continue
        out.add((v, UNIT.get(unit, '') + ('$' if dollar else '')))
    return out


WORDS = {w: str(i) for i, w in enumerate('zero one two three four five six seven eight nine ten eleven twelve'.split())}
WORDS.update(twenty='20', thirty='30', forty='40', fifty='50', hundred='100', dozen='12', half='50%')


def numbers_missing(claim, quote):
    quote = re.sub(r'\b(' + '|'.join(WORDS) + r')\b', lambda m: WORDS[m.group(1).lower()], quote or '', flags=re.I)
    claim = re.sub(r'\b(' + '|'.join(WORDS) + r')\b', lambda m: WORDS[m.group(1).lower()], claim or '', flags=re.I)
    q = numbers(quote)
    qv = {v for v, _ in q}
    miss = []
    for v, u in numbers(claim):
        if (v, u) in q:
            continue
        if not u and v in qv:  # bare number in the claim, unit given only in the quote
            continue
        if u and any(qq == v and (qu == u or not qu) for qq, qu in q) and u not in ('%', 'x'):
            continue
        miss.append(('$' if '$' in u else '') + ('%g' % v) + u.replace('$', ''))
    return miss


def found(quote, text):
    q = norm(quote)
    if not q:
        return False, 0.0
    if q in text:
        return True, 1.0
    n = len(q)
    best = 0.0
    step = max(1, n // 4)
    for i in range(0, max(1, len(text) - n + 1), step):
        r = difflib.SequenceMatcher(None, q, text[i:i + n + n // 5]).ratio()
        if r > best:
            best = r
            if best >= 0.9:
                break
    return best >= 0.9, round(best, 3)


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    path = Path(args[0])
    check_all = '--all' in args
    sample = float(args[args.index('--sample') + 1]) if '--sample' in args else 0.3
    timeout = int(args[args.index('--timeout') + 1]) if '--timeout' in args else 20
    claims = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    must = [c for c in claims if check_all or c.get('decides') or re.search(r'\d', c.get('claim', ''))]
    rest = [c for c in claims if c not in must]
    k = min(len(rest), max(3, round(len(rest) * sample)))
    chosen = must + random.Random(7).sample(rest, k)
    out, cache = [], {}
    for c in chosen:
        url = c.get('url', '')
        rec = {'id': c.get('id'), 'url': url}
        miss = numbers_missing(c.get('claim', ''), c.get('quote', ''))
        if miss:
            rec.update(result='fail', note='number not in quote: ' + ', '.join(miss))
            out.append(rec)
            continue
        if c.get('video_url') or re.search(r'(youtube\.com|youtu\.be|tiktok\.com|instagram\.com/reel)', url):
            rec.update(result='unfetchable', route='video', note='check by subtitles at timestamp (SKILL.md section 5)')
            out.append(rec)
            continue
        if c.get('post_id') or re.search(r'//(www\.)?(x|twitter)\.com/', url):
            pid = str(c.get('post_id') or '') or (re.search(r'/status/(\d+)', url) or [None, ''])[1]
            rec['route'] = 'x'
            try:
                # public embed data of one post (no login): the second route for X (SKILL.md section 5)
                req = urllib.request.Request('https://cdn.syndication.twimg.com/tweet-result?token=a&id=' + pid,
                                             headers={'User-Agent': UA})
                d = json.load(urllib.request.urlopen(req, timeout=timeout))
                text = norm(' '.join(str(x) for x in (d.get('text'), (d.get('note_tweet') or {}).get('text'),
                                                      (d.get('quoted_tweet') or {}).get('text')) if x))
                ok, score = found(c.get('quote', ''), text)
                if ok:
                    rec.update(result='pass', score=score)
                else:  # the embed holds only the first ~280 chars and no thread, article or quoted card
                    rec.update(result='unfetchable', score=score,
                               note='quote not in embed text; re-read the full post/thread with a second X-capable agent')
            except Exception as e:
                rec.update(result='unfetchable', note='x route: ' + type(e).__name__ + ': ' + str(e)[:120])
            out.append(rec)
            time.sleep(1.0)
            continue
        try:
            if url not in cache:
                cache[url] = page_text(url, timeout)
                time.sleep(1.0)
            ok, score = found(c.get('quote', ''), cache[url])
            rec.update(result='pass' if ok else 'fail', score=score)
            if not ok and len(cache[url]) < 2000:
                rec['result'] = 'unfetchable'
                rec['note'] = 'page body under 2000 chars; likely JS-rendered or blocked'
        except Exception as e:  # network, HTTP 4xx/5xx, decode
            rec.update(result='unfetchable', note=type(e).__name__ + ': ' + str(e)[:160])
        out.append(rec)
    dest = path.with_name(path.name.replace('.jsonl', '') + '.check.jsonl')
    dest.write_text(''.join(json.dumps(r) + '\n' for r in out))
    counts = {k: sum(r['result'] == k for r in out) for k in ('pass', 'fail', 'unfetchable')}
    print(json.dumps({'file': str(path), 'claims': len(claims), 'checked': len(out), **counts, 'out': str(dest)}))


if __name__ == '__main__':
    main()
