# -*- coding: utf-8 -*-
"""Build JPVoice.recvoice from quiz10 (PSP VMC voices + PC-native policy).

Rules:
  * one quiz10 answer per (chapter, rec); conflicting recorded voices -> "-";
  * X陵辱X scenes sharing a rec with another scene -> "-";
  * every PC-native (chapter, rec) from quiz10/native_keys.tsv -> "-";
  * all-blank -> "-";
  * keys outside the quiz10 answer set keep the current recvoice baseline.

The quiz10 prefill/answer sheets are produced by `quiz10_build.py`.
"""
import argparse
import collections
import csv
import os
import re
import sys

ROOT = r'D:\Cyc Rose\Bara_re'
AN = os.path.join(ROOT, '_analysis')
PREFILL = os.path.join(AN, 'quiz10', 'prefill.tsv')
ANS_DIR = os.path.join(ROOT, '_answer', 'quiz10')
NATIVE = os.path.join(AN, 'quiz10', 'native_keys.tsv')
BASELINE = os.path.join(ROOT, 'JPVoice.recvoice')
OUT_DEFAULT = os.path.join(ROOT, 'JPVoice.recvoice')
X_RE = re.compile(r'^[^\s（(]+陵辱[^\s（(]+使用')
HEADER = ('# JPVoice.recvoice — quiz10: PSP VMC voice ids; PC-native rows = "-"; '
          'rec conflicts/X-shared = "-"; keys outside quiz10 keep baseline')


def read_answers():
    out = {}
    for fn in sorted(os.listdir(ANS_DIR)):
        if not fn.startswith('scene10_') or not fn.endswith('.tsv'):
            continue
        p = os.path.join(ANS_DIR, fn)
        rows = {}
        for r in csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'):
            try:
                no = int(r['pc_no'])
            except (KeyError, TypeError, ValueError):
                continue
            rows[no] = ((r.get('ps_num') or '').strip(),
                        (r.get('ps_vid') or '').strip())
        if rows:
            # derive chapter label from the first row
            first = next(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'))
            label = (first.get('chapter') or '').strip()
            if label:
                out[label] = rows
    return out


def read_prefill():
    groups = collections.defaultdict(list)
    with open(PREFILL, encoding='utf-8') as f:
        for r in csv.DictReader(f, delimiter='\t'):
            label = (r.get('chapter') or '').strip()
            try:
                pc_no = int(r['pc_no'])
                rec = int(r['rec'])
            except (TypeError, ValueError):
                continue
            groups[label].append({
                'label': label, 'scene': r.get('scene', '') or '',
                'pc_no': pc_no, 'rec': rec,
                'native': (r.get('native') or '') == '1',
                'kind': r.get('kind') or '',
                'x': bool(X_RE.match(r.get('scene', '') or '')),
            })
    return groups


def read_native():
    out = set()
    with open(NATIVE, encoding='utf-8') as f:
        for r in csv.DictReader(f, delimiter='\t'):
            try:
                out.add((int(r['chapter']), int(r['rec'])))
            except (KeyError, TypeError, ValueError):
                pass
    return out


def read_baseline(path):
    out = {}
    with open(path, encoding='utf-8') as f:
        for line in f:
            if line.startswith('#') or not line.strip():
                continue
            a = line.rstrip('\n').split('\t')
            if len(a) >= 3 and a[0].isdigit() and a[1].isdigit():
                out[(int(a[0]), int(a[1]))] = a[2]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=OUT_DEFAULT)
    ap.add_argument('--baseline', default=BASELINE)
    args = ap.parse_args()
    answers = read_answers()
    prefill = read_prefill()
    native = read_native()
    baseline = read_baseline(args.baseline)

    new_quiz = {}
    counts = collections.Counter()
    for label, rows in prefill.items():
        try:
            ch = 1000 if label == 'op' else int(label)
        except ValueError:
            continue
        ans = answers.get(label, {})
        by_rec = collections.defaultdict(list)
        for row in rows:
            if row['kind'] not in ('line', 'psych'):
                continue
            if row['native']:
                continue
            a = ans.get(row['pc_no'])
            vid = a[1] if a else ''
            by_rec[row['rec']].append((row, vid))
        for rec, occ in by_rec.items():
            vids = [v for _, v in occ if v]
            x = any(o['x'] for o, _ in occ) and any(not o['x'] for o, _ in occ)
            if (ch, rec) in native:
                vid, cat = '-', 'native_line'
            elif x:
                vid, cat = '-', 'x_shared'
            elif len(set(vids)) > 1:
                vid, cat = '-', 'rec_conflict'
            elif len(set(vids)) == 1:
                vid, cat = vids[0], 'unique_or_mixed'
                counts['mixed' if any(not v for _, v in occ) else 'unique'] += 1
            else:
                vid, cat = '-', 'all_blank'
            if cat != 'unique_or_mixed':
                counts[cat] += 1
            new_quiz[(ch, rec)] = vid
    # native keys override everything, including baseline entries outside quiz10
    for k in native:
        new_quiz[k] = '-'
    out = dict(baseline)
    out.update(new_quiz)
    rows = sorted(out.items())
    print('quiz10 group keys=%d  native keys=%d  baseline rows=%d  output rows=%d'
          % (len(new_quiz), len(native), len(baseline), len(rows)))
    print('categories:', dict(sorted(counts.items())))
    print('native in output:', sum(1 for k, v in out.items() if k in native and v == '-'))
    if os.path.exists(OUT_DEFAULT):
        cur = read_baseline(OUT_DEFAULT)
        diff = [(k, cur.get(k), out.get(k)) for k in sorted(set(cur) | set(out))
                if cur.get(k) != out.get(k)]
        print('diff vs current %s: %d' % (OUT_DEFAULT, len(diff)))
        for d in diff[:30]:
            print('  DIFF', d)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(HEADER + '\n')
        for (ch, rec), vid in rows:
            f.write('%d\t%d\t%s\n' % (ch, rec, vid))
    print('wrote', args.out)


if __name__ == '__main__':
    main()
