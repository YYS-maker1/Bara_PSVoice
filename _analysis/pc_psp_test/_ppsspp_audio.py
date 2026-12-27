# -*- coding: utf-8 -*-
"""Post PPSSPP's audio-record toggle command (ID 40167). Prints before/after AUDIO state."""
import ctypes, os, sys, time, glob

hwnd = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0xba10d8
AUDIO = r"C:\Users\Cecil\OneDrive\文档\PPSSPP\PSP\AUDIO"
u = ctypes.WinDLL("user32")
u.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
u.PostMessageW.restype = ctypes.c_int
def files():
    return sorted(glob.glob(os.path.join(AUDIO, "ULJM05802_*.wav")), key=os.path.getmtime)
before = files()
r = u.PostMessageW(hwnd, 0x0111, 40167, 0)
time.sleep(1.0)
after = files()
print("posted", r, "before", len(before), "after", len(after))
if after:
    print("last", os.path.basename(after[-1]), os.path.getsize(after[-1]))
