# -*- coding: utf-8 -*-
"""Manual PPSSPP navigation helper for calibration.

Usage: python _psp_nav.py key circle,wait,2.0,shot,path...  (comma-separated actions)
Actions:
  key:<name>[:after]   circle/cross/square/triangle/up/down/left/right/L/R/start
  wait:<seconds>
  shot:<path>
  kind                 print current screen kind (needs refs/)
  focus
  audio
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import common as C
import psp_win as W
from psp_screens import Screens

sys.stdout.reconfigure(encoding='utf-8')
h = W.find_window()
if not h:
    print('no PPSSPP window')
    raise SystemExit(2)
inp = W.Input(h, pause=None, log=print)
screens = Screens()
actions = sys.argv[1:]
if not actions:
    actions = ['shot:' + os.path.join(C.BASE, '_psp_now.png'), 'kind']
for a in actions:
    parts = a.split(':', 1)
    cmd = parts[0]
    if cmd == 'key':
        sub = parts[1].split(':')
        name = sub[0]
        after = float(sub[1]) if len(sub) > 1 else 0.3
        inp.key(name, after=after)
        print('key', name)
    elif cmd == 'wait':
        time.sleep(float(parts[1]))
    elif cmd == 'shot':
        path = parts[1] if len(parts) > 1 else os.path.join(C.BASE, '_psp_now.png')
        W.focus(h, None, print)
        im = W.capture_client(h, path)
        print('shot', path, im.size)
    elif cmd == 'kind':
        W.focus(h, None, print)
        im = W.capture_client(h)
        k, sc = screens.kind(im)
        print('kind', k, {kk: round(vv, 3) for kk, vv in sc.items()})
    elif cmd == 'focus':
        print('focus', W.focus(h, None, print))
    elif cmd == 'audio':
        print('audio', inp.audio_toggle())
    else:
        print('unknown', a)
