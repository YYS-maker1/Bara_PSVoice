# -*- coding: utf-8 -*-
"""Verify one captured PC scene against the final quiz10 PSP prefill.

The expected voice for a spoken PC line is quiz10's `ps_vid` only when the
line is not PC-native.  Native PC lines must never produce AV-PLAY.  The script
uses the old 482-scene detail table only to recover the scene's PC line range;
all expected voice data comes from `_analysis/quiz10/prefill.tsv`.
"""
import argparse
import collections
import csv
import difflib
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
A = os.path.join(ROOT, '_analysis')
RUNS = os.path.join(A, 'pc_psp_test', 'runs')
MANIFEST = os.path.join(A, 'pc_psp_test', 'manifest.tsv')
OLDDETAIL = os.path.join(A, 'pc_psp_test', 'reports',
                         'voice_detail_all_pc_test.tsv')
PREFILL = os.path.join(A, 'quiz10', 'prefill.tsv')
sys.path.insert(0, A)
import quiz10_build as Q  # noqa: E402


def scene_range(gid, idx):
    rows = []
    for r in csv.DictReader(open(OLDDETAIL, encoding='utf-8'), delimiter='\t'):
        if r['group_id'] == gid and r['scene_idx'] == idx:
            rows.append(r)
    if not rows:
        raise SystemExit('no old detail rows for %s:%s' % (gid, idx))
    pcs = [int(r['pc_no']) for r in rows if r['pc_no'].isdigit()]
    return rows[0]['chapter'], min(pcs), max(pcs)


def find_scene(label, min_pc, max_pc):
    d, _, _, _ = Q.load_html(label)
    found = []
    for s in d.get('scenes', []):
        try:
            a0 = int(s['pc_at'])
            b0 = int(s['pc_end'])
        except (KeyError, TypeError, ValueError):
            continue
        # pc_no is 1-based; p['no'] is 0-based.
        if a0 + 1 <= min_pc and max_pc <= b0:
            found.append((b0 - a0, a0, b0, s))
    if not found:
        raise SystemExit('no quiz9 scene range contains %s pc %s..%s' %
                         (label, min_pc, max_pc))
    found.sort(key=lambda x: x[0])
    _, a0, b0, s = found[0]
    return a0 + 1, b0, s


def read_events(path):
    patch = collections.defaultdict(list)
    native = collections.defaultdict(list)
    actual = []
    cur = None
    with open(path, encoding='utf-8', errors='replace', newline='') as f:
        for line in f:
            p = line.rstrip('\n').split('\t')
            if len(p) < 2:
                continue
            kind = p[1]
            payload = p[2] if len(p) > 2 else ''
            if kind in ('REC2', 'REC2B'):
                m = re.search(r'chap=(\d+) rec=(\d+)', payload)
                if m:
                    cur = (int(m.group(1)), int(m.group(2)))
            elif kind in ('AV-PLAY', 'AV-DRY') and cur is not None:
                v = payload.strip()
                if v and v != '-':
                    patch[cur].append(v)
                    if kind == 'AV-PLAY':
                        actual.append(v)
            elif kind in ('PC', 'PV') and cur is not None:
                v = payload.strip()
                if v and v != '-':
                    native[cur].append(v)
    return patch, native, actual


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    ap.add_argument('--group', required=True)
    ap.add_argument('--scene', required=True)
    ap.add_argument('--detail', default='')
    args = ap.parse_args()
    gid, idx = str(args.group), str(args.scene)
    label, min_pc, max_pc = scene_range(gid, idx)
    lo, hi, scene = find_scene(label, min_pc, max_pc)
    title = scene.get('title', '')
    # PC-side rows for this scene, in display order.
    rows = []
    for r in csv.DictReader(open(PREFILL, encoding='utf-8'), delimiter='\t'):
        if r['chapter'] != label:
            continue
        pc = int(r['pc_no'])
        if lo <= pc <= hi:
            rows.append(r)
    rows.sort(key=lambda r: int(r['pc_no']))
    expected = [r['ps_vid'].strip() for r in rows
                if r['source'] == 'psp' and r['ps_vid'].strip()]
    ch_int = int(label)
    ev = os.path.join(RUNS, args.run, '%s_%s.events.tsv' % (gid, idx))
    if not os.path.exists(ev):
        raise SystemExit('missing events: ' + ev)
    patch, native, actual = read_events(ev)
    sm = difflib.SequenceMatcher(None, expected, actual, autojunk=False)
    target_ok = target_missing = target_wrong = target_native = 0
    native_viol = native_ok = native_silent = 0
    detail = []
    for r in rows:
        rec = r['rec'].strip()
        key = (ch_int, int(rec)) if rec.isdigit() else None
        av = patch.get(key, []) if key else []
        nv = native.get(key, []) if key else []
        is_native = r['native'] == '1'
        exp = r['ps_vid'].strip() if r['source'] == 'psp' else ''
        if is_native:
            if av:
                status = 'native_patch_violation'
                native_viol += 1
            elif nv:
                status = 'native_ok'
                native_ok += 1
            else:
                status = 'native_silent'
                native_silent += 1
        elif exp:
            if key is None:
                status = 'no_rec'
                target_missing += 1
            elif exp in av:
                status = 'ok'
                target_ok += 1
            elif exp in nv:
                status = 'target_in_native'
                target_native += 1
            else:
                status = 'mismatch'
                target_wrong += 1
        else:
            status = 'blank_no_patch' if not av else 'unexpected_patch'
        detail.append({
            'group_id': gid, 'scene_idx': idx, 'scene_title': title,
            'chapter': label, 'pc_no': r['pc_no'], 'rec': rec,
            'expected_ps_vid': exp, 'native': r['native'],
            'actual_patch': ','.join(av), 'actual_native': ','.join(nv),
            'status': status, 'line_text': r['text'],
        })
    summary = {
        'group_id': gid, 'scene_idx': idx, 'scene_title': title,
        'chapter': label, 'pc_range': '%d-%d' % (lo, hi),
        'rows': len(rows),
        'targets': len(expected), 'native_rows': sum(1 for r in rows if r['native'] == '1'),
        'target_ok': target_ok, 'target_missing': target_missing,
        'target_wrong': target_wrong, 'target_in_native': target_native,
        'native_patch_violation': native_viol, 'native_ok': native_ok,
        'native_silent': native_silent,
        'exp_seq_n': len(expected), 'act_seq_n': len(actual),
        'seq_equal': int(expected == actual), 'seq_ratio': round(sm.ratio(), 4),
        'seq_ops': ' || '.join(
            '%s E[%d:%d]=%s A[%d:%d]=%s' % (
                tag, i1, i2, ','.join(expected[i1:i2]),
                j1, j2, ','.join(actual[j1:j2]))
            for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != 'equal'),
    }
    print(summary)
    if args.detail:
        fields = list(detail[0].keys()) if detail else []
        with open(args.detail, 'w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=fields, delimiter='\t',
                               lineterminator='\n')
            w.writeheader()
            w.writerows(detail)
        print('wrote', args.detail)


if __name__ == '__main__':
    main()
