# -*- coding: utf-8 -*-
"""Save the current PPSSPP client area as a screen reference (refs/<kind>[__tag].png)."""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
import psp_win as W
from psp_screens import REF_DIR

sys.stdout.reconfigure(encoding='utf-8')
if len(sys.argv) < 2:
    print('usage: _psp_capture_ref.py <kind> [tag]')
    raise SystemExit(2)
kind = sys.argv[1]
tag = sys.argv[2] if len(sys.argv) > 2 else ''
h = W.find_window()
if not h:
    print('no PPSSPP window')
    raise SystemExit(2)
print('focus', W.focus(h, None, print))
im = W.capture_client(h)
os.makedirs(REF_DIR, exist_ok=True)
name = kind + ('__' + tag if tag else '') + '.png'
p = os.path.join(REF_DIR, name)
im.save(p)
print('saved', p, im.size)
