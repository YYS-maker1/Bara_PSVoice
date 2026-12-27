# -*- coding: utf-8 -*-
"""Capture the PPSSPP window to a PNG (default path) for manual/automated checks."""
import ctypes, ctypes.wintypes as wt, sys, os
from PIL import ImageGrab

u = ctypes.WinDLL("user32")
hwnd = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0xba10d8
out = sys.argv[1] if len(sys.argv) > 1 else r"D:\Cyc Rose\Bara_re\_analysis\pc_psp_test\_ppsspp_shot.png"
r = wt.RECT()
if not u.GetWindowRect(hwnd, ctypes.byref(r)):
    raise SystemExit("GetWindowRect failed hwnd=%s" % hex(hwnd))
img = ImageGrab.grab(bbox=(r.left, r.top, r.right, r.bottom))
img.save(out)
print("saved", out, img.size, (r.left, r.top, r.right, r.bottom))
