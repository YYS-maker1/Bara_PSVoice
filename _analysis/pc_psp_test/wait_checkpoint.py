# -*- coding: utf-8 -*-
"""Wait quietly until the all_pc_quiz10 checkpoint reaches a scene target.

This is only a pacing/monitoring helper for the long capture run.  It does not
touch the game, the capture runner, or the mapping files.
"""
import argparse
import datetime
import json
import os
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
BASE = os.path.join(ROOT, '_analysis', 'pc_psp_test')
CHECKPOINT = os.path.join(BASE, 'state', 'pc_checkpoint_all_pc_quiz10.json')
DONE_MARK = os.path.join(BASE, 'runs', 'all_pc_quiz10_FINISHED.txt')


def stamp():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def done_count():
    try:
        with open(CHECKPOINT, encoding='utf-8-sig') as f:
            return len(json.load(f).get('done', {}))
    except Exception:
        return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--target', type=int, required=True)
    ap.add_argument('--interval', type=int, default=30)
    ap.add_argument('--notify-every', type=int, default=900,
                    help='seconds between progress lines')
    ap.add_argument('--max-seconds', type=int, default=6 * 3600)
    a = ap.parse_args()
    start = time.time()
    last_notify = start
    print('[%s] waiting for %d/482 scenes (currently %d)' % (
        stamp(), a.target, done_count()), flush=True)
    while True:
        n = done_count()
        finished = os.path.exists(DONE_MARK)
        if n >= a.target or finished:
            print('[%s] reached %d/482 (target %d, finished=%s)' % (
                stamp(), n, a.target, finished), flush=True)
            return 0
        now = time.time()
        if now - last_notify >= a.notify_every:
            print('[%s] progress %d/482 (target %d)' % (
                stamp(), n, a.target), flush=True)
            last_notify = now
        if now - start > a.max_seconds:
            print('[%s] timeout at %d/482 (target %d)' % (
                stamp(), n, a.target), flush=True)
            return 3
        time.sleep(a.interval)


if __name__ == '__main__':
    raise SystemExit(main())
