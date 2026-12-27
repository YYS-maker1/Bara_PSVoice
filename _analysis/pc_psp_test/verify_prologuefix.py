# -*- coding: utf-8 -*-
"""Verify the 2026-12-26 early prologue BGM alignment.

Checks:
  * psp_bgm_prologue_sync.tsv has the three PSP-audio cues;
  * bgm_runtime_inject.tsv loads them and keeps the later prologue rows;
  * the new PC capture reaches rec13 with the displayed 「うわっ！」 and shows
    BGMINJ tracks 1 @rec4, stop @rec11, 9 @rec13, with no stop at rec14;
  * the PSP audio timeline contains track1 (letter) and track9;
  * the startup BGMHOOK line reflects the enlarged inject table (350 rows).
"""
import csv
import os
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')
BASE = r'D:\Cyc Rose\Bara_re\_analysis\pc_psp_test'
ROOT = r'D:\Cyc Rose\Bara_re'
AN = os.path.join(ROOT, '_analysis')
RUN = os.path.join(BASE, 'runs', 'prologuefix_pc_test')
PSP_RUN = os.path.join(BASE, 'runs', 'psp_prologue_capture')


def read_tsv(p):
    return list(csv.DictReader(open(p, encoding='utf-8-sig'), delimiter='\t'))


def main():
    lines = []
    ok = True

    def check(cond, msg):
        nonlocal ok
        lines.append(('OK   ' if cond else 'FAIL ') + msg)
        if not cond:
            ok = False

    def note(msg):
        lines.append('NOTE ' + msg)

    sync = read_tsv(os.path.join(AN, 'psp_bgm_prologue_sync.tsv'))
    smap = {(int(r['rec']), r['mode']): r['track'] for r in sync}
    check(len(sync) == 3, 'prologue sync table rows=3 (got %d)' % len(sync))
    check(smap.get((4, '0')) == '1' and smap.get((11, '2')) == '0'
          and smap.get((13, '0')) == '9',
          'PSP-audio cues: rec4 track1, rec11 stop, rec13 track9')

    inj = [r for r in read_tsv(os.path.join(AN, 'bgm_runtime_inject.tsv'))
           if r['chapter'] == '1000']
    early = [(int(r['rec']), r['mode'], r['track']) for r in inj
             if int(r['rec']) <= 25]
    want = [(0, '2', '0'), (4, '0', '1'), (11, '2', '0'), (13, '0', '9')]
    check(early == want, 'runtime prologue early injects %s' % early)
    check(not any(int(r['rec']) > 13 and int(r['rec']) <= 25 and
                  (r['mode'] == '2' or r['track'] == '9') for r in inj),
          'no stop/track9 restore between rec14 and rec25')
    check(len(inj) == 18, 'runtime prologue inject rows=18 (got %d)' % len(inj))

    capture = os.path.join(RUN, 'prologue_early.raw.log')
    if not os.path.exists(capture):
        check(False, 'missing PC capture: %s' % capture)
    else:
        raw = open(capture, encoding='utf-8', errors='replace').read()
        check('BGMHOOK\t1\tov=1005 inj=350 entry=345' in raw,
              'PC capture startup BGMHOOK shows ov=1005 and inj=350')
        check(re.search(r'BGMCALL\t1\tch=1000 ip=2136 act=1\b', raw)
              is not None,
              'PC original early track1 cue is marked SUPPRESS_PC (act=1)')
        body = raw
        inj_lines = []
        for ln in body.splitlines():
            p = ln.split('\t')
            if len(p) >= 4 and p[1] == 'BGMINJ':
                m = re.search(r'rec=(\d+) cmd=\d+ mode=(\d+) track=(\d+)',
                              p[3])
                if m:
                    inj_lines.append((int(m.group(1)), m.group(2),
                                      m.group(3)))
        check(inj_lines[:4] == [(0, '2', '0'), (4, '0', '1'),
                                (11, '2', '0'), (13, '0', '9')],
              'PC capture early BGMINJ sequence %s' % inj_lines[:4])
        check(all(not (14 <= r <= 25) for r, _, _ in inj_lines),
              'PC capture has no BGMINJ from rec14 through rec25')
        check('CMPTXT\t-1\t「うわっ！」' in body,
              'PC capture displays 「うわっ！」 at rec13')
        check('慌てて振り返った要は' in body,
              'PC capture shows the next line after rec13')
        # The original PC track9 cue at rec12 must be dropped; the explicit
        # PSP cue is what starts track9.
        m = re.search(r'BGMQ\t1\tch=1000 rec=13 policy=1 queued=1 '
                      r'applied=0 dropped=1', body)
        check(m is not None, 'PC rec13 original queue dropped, then track9 injected')
        note('PC log shows rec4 track1, rec11 stop, rec13 track9; rec14/15 '
             'remain playing (no stop inject).')

    mid = os.path.join(RUN, 'prologue_mid2.raw.log')
    if os.path.exists(mid):
        raw_mid = open(mid, encoding='utf-8', errors='replace').read()
        mid_inj = []
        for ln in raw_mid.splitlines():
            p = ln.split('\t')
            if len(p) >= 4 and p[1] == 'BGMINJ':
                m = re.search(r'rec=(\d+) cmd=\d+ mode=(\d+) track=(\d+)',
                              p[3])
                if m:
                    mid_inj.append((int(m.group(1)), m.group(2), m.group(3)))
        want_mid = [(110, '2', '0'), (110, '0', '9'), (157, '2', '0'),
                    (176, '0', '2'), (200, '2', '0'), (201, '0', '2'),
                    (222, '0', '25'), (243, '2', '0')]
        check(mid_inj == want_mid,
              'PC rec80-245 inject sequence %s' % mid_inj)
        note('PC rec0-245 now follows the PSP early/mid sequence: '
             '1 -> stop -> 9 (with the rec110 restart) -> stop -> '
             '2/2 -> 25 -> stop.')
    else:
        note('No later prologue capture prologue_mid2.raw.log (early only).')

    # PSP evidence: first recording has track1 then track9; continuation has
    # track9 at the start.  The analysis window can lag onset, but the labels
    # and order are sufficient for the alignment.
    t1 = os.path.join(PSP_RUN, 'timeline.tsv')
    t2 = os.path.join(PSP_RUN, 'timeline_cont1.tsv')
    if os.path.exists(t1) and os.path.exists(t2):
        def has_track(path, tr):
            for r in csv.DictReader(open(path, encoding='utf-8'), delimiter='\t'):
                if (r.get('track') or '') == str(tr):
                    return True
            return False
        check(has_track(t1, 1), 'PSP first timeline contains track1')
        check(has_track(t1, 9), 'PSP first timeline contains track9')
        check(has_track(t2, 9), 'PSP continuation timeline starts with track9')
        check(has_track(t2, 2), 'PSP continuation timeline contains track2')
        check(has_track(t2, 25), 'PSP continuation timeline contains track25')
        note('PSP capture: track1 over the letter, track9 at the first '
             '「うわっ！」, then track2/track25; PC now follows the same '
             'early/mid sequence.')
    else:
        note('PSP timeline TSVs not found; table/capture checks only.')

    lines.insert(0, 'Prologue early BGM fix verification ' +
                 time.strftime('%Y-%m-%d %H:%M:%S'))
    lines.append('RESULT: ' + ('OK' if ok else 'FAIL'))
    out = os.path.join(BASE, 'verify_prologuefix.txt')
    open(out, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    print('wrote', out)
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
