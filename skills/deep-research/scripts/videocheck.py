#!/usr/bin/env python3
"""Subtitle check for video claims (SKILL.md section 5).

Usage: videocheck.py CLAIMS.jsonl SUBS_DIR

For each claim with video_url + timestamp + transcript_line, finds SUBS_DIR/<video id>*.srt|.vtt
(download first: yt-dlp --skip-download --write-auto-subs --sub-langs en --convert-subs srt -o 'SUBS_DIR/%(id)s'),
and passes the claim when transcript_line appears in the subtitle text within +-30 s of timestamp, and the
claim's numbers appear in its quote. Writes CLAIMS.video-check.jsonl and prints a summary. Standard library only.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spotcheck import norm, numbers_missing  # noqa: E402


def secs(t):
    p = [float(x) for x in re.split('[:]', t.replace(',', '.'))]
    s = 0.0
    for x in p:
        s = s * 60 + x
    return s


def cues(path):
    out = []
    for block in re.split(r'\n\s*\n', path.read_text(errors='replace')):
        m = re.search(r'(\d+:\d+:\d+[.,]\d+)\s*-->\s*(\d+:\d+:\d+[.,]\d+)', block)
        if m:
            text = ' '.join(l for l in block.splitlines()[block.splitlines().index(next(l for l in block.splitlines() if '-->' in l)) + 1:])
            out.append((secs(m.group(1)), secs(m.group(2)), re.sub(r'<[^>]+>', '', text)))
    return out


def vid(url):
    m = re.search(r'(?:v=|youtu\.be/|shorts/)([\w-]{6,})', url or '')
    return m.group(1) if m else None


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    claims_path, subs = Path(sys.argv[1]), Path(sys.argv[2])
    out = []
    for line in claims_path.read_text().splitlines():
        if not line.strip():
            continue
        c = json.loads(line)
        rec = {'id': c.get('id')}
        v = vid(c.get('video_url') or c.get('url'))
        if not v:
            continue
        miss = numbers_missing(c.get('claim', ''), c.get('quote', ''))
        files = sorted(subs.glob(v + '*.srt')) + sorted(subs.glob(v + '*.vtt'))
        if miss:
            rec.update(result='fail', note='number not in quote: ' + ', '.join(miss))
        elif not files:
            rec.update(result='unverified', note='no subtitle file for ' + v)
        elif not c.get('timestamp') or not c.get('transcript_line'):
            rec.update(result='unverified', note='claim lacks timestamp or transcript_line')
        else:
            t = secs(c['timestamp'] if c['timestamp'].count(':') == 2 else '0:' + c['timestamp'])
            window = ' '.join(x[2] for x in cues(files[0]) if x[1] >= t - 30 and x[0] <= t + 30)
            ok = norm(c['transcript_line']) in norm(window)
            qok = norm(c.get('quote', '')) in norm(window) or norm(c.get('quote', '')) in norm(c['transcript_line'])
            rec.update(result='pass' if ok and qok else 'fail',
                       note=None if ok and qok else 'transcript_line or quote not in subtitles at timestamp +-30 s')
        out.append(rec)
    dest = claims_path.with_name(claims_path.stem + '.video-check.jsonl')
    dest.write_text(''.join(json.dumps(r) + '\n' for r in out))
    counts = {k: sum(r['result'] == k for r in out) for k in ('pass', 'fail', 'unverified')}
    print(json.dumps({'file': str(claims_path), 'checked': len(out), **counts, 'out': str(dest)}))


if __name__ == '__main__':
    main()
