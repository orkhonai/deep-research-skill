#!/usr/bin/env python3
"""Report check for deep-research (SKILL.md section 7).

Usage: reportcheck.py REPORT.md CLAIMS_DIR
       reportcheck.py --selftest

Reads every CLAIMS_DIR/*.jsonl (claims) and CLAIMS_DIR/*.check.jsonl (spot-check results). In REPORT.md it finds
the Evidence blocks (a line starting with "Evidence" as a heading or bold label, up to the next heading, the next
bold label such as **Inference**, or a blank line followed by a heading) and splits them into sentences (list items
count as sentences). It fails (exit 1) when:
  - the report cites a claim id ([web-07]) that is not in any claims file,
  - the report cites a claim whose spot-check result is `fail`,
  - an Evidence sentence carries neither a claim id nor [inference],
  - the report has no Evidence block at all (section 7 requires Evidence per question).
Ids are checked everywhere in the report, sentences only inside Evidence blocks. Prints one JSON line of counts and
the problems. Standard library only, no network.
"""
import glob
import json
import os
import re
import sys
import tempfile

ID = re.compile(r'\[([A-Za-z][\w.-]*-\d+[a-z]?)\]')
INFER = re.compile(r'\[inference\]', re.I)
EVIDENCE_START = re.compile(r'^\s*(?:#+\s*|[-*]\s*)?(?:\*\*|__)?Evidence(?:\*\*|__)?\s*:?\s*(?:\*\*|__)?\s*:?', re.I)
BLOCK_END = re.compile(r'^(#+\s|(?:\*\*|__)?Inference\b|(?:\*\*|__)[^*_\n]{1,40}:\s*(?:\*\*|__)|(?:\*\*|__)[^*_\n]{1,40}(?:\*\*|__)\s*:)', re.I)  # heading, Inference, or a bold label with a colon at column 0


def load_claims(folder):
    ids, failed = set(), set()
    for f in glob.glob(os.path.join(folder, '*.jsonl')):
        is_check = f.endswith('.check.jsonl') or f.endswith('.video-check.jsonl')
        for line in open(f, encoding='utf-8', errors='replace'):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if not isinstance(r, dict) or not r.get('id'):
                continue
            if is_check:
                if str(r.get('result', '')).startswith('fail'):
                    failed.add(str(r['id']))
            else:
                ids.add(str(r['id']))
    return ids, failed


def evidence_blocks(text):
    """Text of every Evidence block (the part after the 'Evidence' label included)."""
    blocks, cur = [], None
    for line in text.splitlines():
        m = EVIDENCE_START.match(line)
        if m:
            if cur is not None:
                blocks.append('\n'.join(cur))
            cur = [line[m.end():]]
            continue
        if cur is not None:
            if BLOCK_END.match(line):
                blocks.append('\n'.join(cur))
                cur = None
            else:
                cur.append(line)
    if cur is not None:
        blocks.append('\n'.join(cur))
    return blocks


def sentences(block):
    out = []
    for item in re.split(r'\n\s*(?:[-*]|\d+\.)\s+|\n\s*\n', '\n' + block):
        item = re.sub(r'\s+', ' ', item).strip()
        if not item:
            continue
        safe = re.sub(r'\([^)]*\)', lambda m: m.group(0).replace('. ', '. '), item)  # keep links/parentheses whole
        parts = re.split(r'(?<=[.!?])\s+(?=[A-Z0-9"“\[])', safe)
        merged = []
        for p in parts:
            p = p.replace(' ', ' ').strip()
            if merged and re.fullmatch(r'(\[[^\]]+\]\s*)+[.,;]?', p):  # trailing [id] after the full stop
                merged[-1] += ' ' + p
            elif p:
                merged.append(p)
        out.extend(m for m in merged if re.search(r'\w', m))
    return out


def check(report_path, claims_dir):
    text = open(report_path, encoding='utf-8', errors='replace').read()
    ids, failed = load_claims(claims_dir)
    cited = ID.findall(text)
    unknown = sorted({c for c in cited if c not in ids})
    failed_cited = sorted({c for c in cited if c in failed})
    blocks = evidence_blocks(text)
    sents = [s for b in blocks for s in sentences(b)]
    with_id = [s for s in sents if ID.search(s)]
    with_inf = [s for s in sents if INFER.search(s)]
    bare = [s for s in sents if not ID.search(s) and not INFER.search(s)]
    res = {'report': report_path, 'claimsKnown': len(ids), 'evidenceBlocks': len(blocks), 'evidenceSentences': len(sents), 'cited': len(with_id),
           'inference': len(with_inf), 'uncited': len(bare), 'idsCited': len(set(cited)),
           'unknownIds': unknown, 'failedIds': failed_cited}
    ok = bool(blocks) and not unknown and not failed_cited and not bare
    res['result'] = 'pass' if ok else 'fail'
    return ok, res, bare


def selftest():
    d = tempfile.mkdtemp(prefix='reportcheck-selftest-')
    cdir = os.path.join(d, 'claims'); os.mkdir(cdir)
    with open(os.path.join(cdir, 'web.jsonl'), 'w') as f:
        f.write(json.dumps({'id': 'web-01', 'claim': 'a', 'url': 'u', 'quote': 'a'}) + '\n')
        f.write(json.dumps({'id': 'web-02', 'claim': 'b', 'url': 'u', 'quote': 'b'}) + '\n')
    with open(os.path.join(cdir, 'web.check.jsonl'), 'w') as f:
        f.write(json.dumps({'id': 'web-01', 'result': 'pass'}) + '\n')
        f.write(json.dumps({'id': 'web-02', 'result': 'fail'}) + '\n')
    good = ("# R\n\n## Q1\n**Evidence:** Vendor A runs in 40 stores [web-01]. Counts are slow. [web-01]\n"
            "**Inference:** So phones win [inference].\n")
    cases = {
        'good': (good, True),
        'unknown_id': (good.replace('[web-01]. Counts', '[web-09]. Counts'), False),
        'failed_id': (good.replace('[web-01]. Counts', '[web-02]. Counts'), False),
        'uncited_sentence': (good.replace('Counts are slow. [web-01]', 'Counts are slow.'), False),
        'no_evidence_block': ('# R\n\nVendor A runs in 40 stores [web-01].\n', False),
    }
    out = []
    for name, (text, want) in cases.items():
        p = os.path.join(d, name + '.md')
        open(p, 'w').write(text)
        ok, res, _ = check(p, cdir)
        out.append({'case': name, 'expected': 'pass' if want else 'fail', 'got': res['result'],
                    'unknownIds': res['unknownIds'], 'failedIds': res['failedIds'], 'uncited': res['uncited']})
    for o in out:
        print(json.dumps(o))
    allok = all(o['expected'] == o['got'] for o in out)
    print(json.dumps({'selftest': 'pass' if allok else 'fail'}))
    return 0 if allok else 1


def main():
    args = sys.argv[1:]
    if args[:1] == ['--selftest']:
        return selftest()
    if len(args) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    ok, res, bare = check(args[0], args[1])
    print(json.dumps(res))
    for s in bare[:50]:
        print('uncited: ' + s[:200])
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
