# -*- coding: utf-8 -*-
"""Build quiz10_expected_voice.tsv for full 482-scene comparison.

Joins the final quiz10 prefill (all PC lines, native included) to the observed
PC scene ledger and the 482-scene manifest.  The output has the same columns as
the old quiz9 expected table so compare_voice.py can consume it.

Rows are activity-photo lines only (op is excluded).  A row has an expected
PSP voice id only when quiz10 prefilled a PSP target and the line is not
PC-native; native / blank rows are expected_blank.
"""
import csv
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
A = os.path.join(ROOT, '_analysis')
PREFILL = os.path.join(A, 'quiz10', 'prefill.tsv')
SCENE_LINES = os.path.join(A, 'quiz9_all_obs', 'scene_lines.tsv')
MANIFEST = os.path.join(A, 'pc_psp_test', 'manifest.tsv')
OUT = os.path.join(A, 'pc_psp_test', 'quiz10_expected_voice.tsv')
FIELDS = ['group_id', 'group_name', 'scene_idx', 'scene_title', 'scene_note',
          'chapter', 'pc_no', 'rec', 'expected_ps_vid', 'expected_ps_rec',
          'expected_score', 'pc_vid', 'avdry_vid', 'speaker', 'line_text',
          'native']


def main():
    sl = {}
    for r in csv.DictReader(open(SCENE_LINES, encoding='utf-8'), delimiter='\t'):
        if r['chap'] == '1000':
            continue
        sl[(r['chap'], r['pc_no'])] = r
    man = {}
    for r in csv.DictReader(open(MANIFEST, encoding='utf-8'), delimiter='\t'):
        # chapter+scene_idx alone is not unique across groups (5 END/branch
        # scenes share it); group_name/pair disambiguates the 482 scenes.
        man[(r['chapter'], r['scene_idx'], r['group_name'])] = r
    out = []
    missing = 0
    for r in csv.DictReader(open(PREFILL, encoding='utf-8'), delimiter='\t'):
        label = r['chapter']
        if label == 'op':
            continue
        key = (str(int(label)), r['pc_no'])
        s = sl.get(key)
        if not s:
            missing += 1
            continue
        m = man.get((label, s['scene_idx'], s['pair']))
        if not m:
            missing += 1
            continue
        target = (r['source'] == 'psp')
        out.append({
            'group_id': m['group_id'],
            'group_name': m['group_name'],
            'scene_idx': m['scene_idx'],
            'scene_title': m['title'],
            'scene_note': m['note'],
            'chapter': label,
            'pc_no': r['pc_no'],
            'rec': r['rec'],
            'expected_ps_vid': r['ps_vid'] if target else '',
            'expected_ps_rec': r['ps_rec'] if target else '',
            'expected_score': r['score'] if target else '',
            'pc_vid': s['pc_vid'],
            'avdry_vid': s['avdry_vid'],
            'speaker': r['speaker'],
            'line_text': r['text'],
            'native': r['native'],
        })
    out.sort(key=lambda x: (int(x['group_id']), int(x['scene_idx']),
                            int(x['pc_no'])))
    with open(OUT, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, delimiter='\t',
                           lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    targets = sum(1 for x in out if x['expected_ps_vid'])
    native = sum(1 for x in out if x['native'] == '1')
    print('rows=%d scenes=%d targets=%d native=%d missing_join=%d' %
          (len(out), len({(x['group_id'], x['scene_idx']) for x in out}),
           targets, native, missing))
    print('wrote', OUT)


if __name__ == '__main__':
    main()
