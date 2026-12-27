# -*- coding: utf-8 -*-
"""Update JPVoice.map text fallback from quiz10's PSP voice ids.

The map format is key<TAB>id<TAB>play<TAB>chapter<TAB>rec.  We update the
entries that belong to the quiz10 PC lines: PSP voice rows get the PSP id/play=1,
while native and no-voice rows are marked play=0 so an old PS2 fallback cannot
fire.  Entries for the main story outside the quiz10 PC table are left alone.
"""
import argparse
import collections
import csv
import os
import shutil
import sys
import time

ROOT = r'D:\Cyc Rose\Bara_re'
AN = os.path.join(ROOT, '_analysis')
PREFILL = os.path.join(AN, 'quiz10', 'prefill.tsv')
MAP = os.path.join(ROOT, 'JPVoice.map')
sys.path.insert(0, AN)
import apply_scene_map as ASM


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--out', default=MAP)
    a = ap.parse_args()
    lines = open(MAP, encoding='utf-8').read().split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    idx = collections.defaultdict(list)
    for i, line in enumerate(lines):
        idx[line.split('\t')[0]].append(i)
    upd = add = zero = 0
    psprows = 0
    for r in csv.DictReader(open(PREFILL, encoding='utf-8'), delimiter='\t'):
        label = (r.get('chapter') or '').strip()
        if label == 'op':
            continue
        try:
            ch = str(int(label))
            rec = int(r['rec'])
        except (TypeError, ValueError):
            continue
        kind = r.get('kind') or ''
        native = (r.get('native') or '') == '1'
        src = r.get('source') or ''
        if kind not in ('line', 'psych') and not native:
            continue  # narration has no patch voice
        body = ASM.norm_key(r.get('text') or '')
        if not body:
            continue
        keys = [body]
        spk = (r.get('speaker') or '').strip()
        if spk:
            keys.append(ASM.norm_key(spk + (r.get('text') or '')))
        target = (r.get('ps_vid') or '').strip() if src == 'psp' else ''
        if target:
            psprows += 1
        for k in dict.fromkeys(keys):
            hits = idx.get(k, [])
            same = [i for i in hits
                    if len(lines[i].split('\t')) >= 5 and
                    lines[i].split('\t')[3] == ch and
                    lines[i].split('\t')[4] == str(rec)]
            if target:
                if same:
                    for i in same:
                        p = lines[i].split('\t')
                        if p[1] != target or p[2] != '1':
                            p[1] = target
                            p[2] = '1'
                            lines[i] = '\t'.join(p)
                            upd += 1
                else:
                    lines.append('%s\t%s\t1\t%s\t%d' % (k, target, ch, rec))
                    idx[k].append(len(lines) - 1)
                    add += 1
            else:
                for i in same:
                    p = lines[i].split('\t')
                    if p[2] != '0':
                        p[2] = '0'
                        lines[i] = '\t'.join(p)
                        zero += 1
    print('quiz10 psp rows=%d map updated=%d added=%d set play0=%d rows=%d'
          % (psprows, upd, add, zero, len(lines)))
    if a.dry:
        print('[dry] not written')
        return 0
    bak = MAP + '.bak-quiz10-' + time.strftime('%Y%m%d-%H%M%S')
    shutil.copy2(MAP, bak)
    open(a.out, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')
    print('backup', bak)
    print('wrote', a.out)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
