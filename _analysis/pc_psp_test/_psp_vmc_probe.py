# -*- coding: utf-8 -*-
"""Probe PSP .vmc record extraction (text/voice) and BGM events.

This is a read-only analysis helper; it does not touch the running game.
"""
import csv
import os
import re
import struct
import sys

sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
AN = os.path.join(ROOT, '_analysis')
sys.path.insert(0, os.path.join(AN, 're'))
sys.path.insert(0, AN)
import vmc_decode as D
import vmc_pairs as V
from vmc_bgm_extract import psp_words, decode_words, extract_bgm


def extract_psp(path):
    b = open(path, 'rb').read()
    wc = struct.unpack('<I', b[:4])[0]
    ps = D.pool_start(b, 4 + wc * 4)
    if ps is None:
        raise ValueError('pool start not found')
    W = struct.unpack('<%dI' % ((ps - 4) // 4), b[4:ps])
    items = D.parse_pool(b, ps)
    at = {p: (k, v, i) for i, (k, p, v) in enumerate(items)}
    minptr = min(p for _, p, _ in items) // 4
    ins, exact = decode_words(W)
    recs, cur = [], None
    for pos, op, args in ins:
        if op == 18 and len(args) == 3 and args[0] == 1:
            if cur:
                recs.append(cur)
            cur = {'pos': pos, 'no': None, 'id': None, 'txt': None}
            continue
        if op == 20 and len(args) == 3 and args[0] == 4:
            if cur:
                recs.append(cur)
            cur = None
            continue
        if cur is None:
            continue
        if op == 3 and len(args) == 1:
            v = args[0]
            if v >= minptr:
                bp = 4 * v + 8
                if bp in at:
                    k, s, idx = at[bp]
                    if k == 'ID' and cur['id'] is None:
                        cur['id'] = s
                    elif k == 'TXT' and re.fullmatch(r'[0-9]{8}', s) and cur['id'] is None:
                        cur['id'] = s
                    elif k == 'TXT' and cur['txt'] is None:
                        cur['txt'] = s
            else:
                if cur['no'] is None:
                    cur['no'] = v
        elif op == 18 and len(args) == 3:
            pass
    if cur:
        recs.append(cur)
    return W, ins, recs, exact, extract_bgm(ins)


if __name__ == '__main__':
    name = sys.argv[1] if len(sys.argv) > 1 else '0102_2'
    path = os.path.join(AN, 'psp', 'vmc', name + '.vmc')
    W, ins, recs, exact, bgms = extract_psp(path)
    print(name, 'ins', len(ins), 'exact', exact, 'recs', len(recs), 'bgms', len(bgms))
    for r in recs[:20]:
        print(r['pos'], r['no'], r['id'], (r['txt'] or '')[:60])
    print('--- text records containing titles ---')
    for r in recs:
        t = r['txt'] or ''
        if any(x in t for x in ('傷の手当て', '死について', 'カメラ', '手紙', '行方不明', 'うなされる', 'キッス', '要くん', 'ただいま帰りました', '秘密倶楽部')):
            print(r['pos'], r['no'], r['id'], t[:100])
    print('--- bgm ---')
    for b in bgms:
        print(b)
