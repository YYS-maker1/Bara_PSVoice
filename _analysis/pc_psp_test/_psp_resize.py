# -*- coding: utf-8 -*-
"""Resize the PPSSPP outer window so its client area is 1440x810 (16:9)."""
import ctypes
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
import psp_win as W

u = ctypes.WinDLL('user32')
h = W.find_window()
if not h:
    print('no PPSSPP window')
    raise SystemExit(2)
x0, y0, x1, y1 = W.window_rect(h)
cx, cy, cw, ch = W.client_rect(h)
print('before outer', x0, y0, x1, y1, 'client', cw, ch)
want_w, want_h = 1440, 810
ow = (x1 - x0) + (want_w - cw)
oh = (y1 - y0) + (want_h - ch)
new_x, new_y = 140, 120
print('move to', new_x, new_y, ow, oh)
u.MoveWindow(h, new_x, new_y, ow, oh, True)
import time
time.sleep(0.8)
print('after', W.window_rect(h), W.client_rect(h))
