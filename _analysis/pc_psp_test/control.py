# -*- coding: utf-8 -*-
"""Global pause/resume hotkey for the PC/PSP test harness.

Run once before starting a driver:
    python _analysis\pc_psp_test\control.py

Press Ctrl+Alt+P anywhere to toggle pause/resume.  While paused, the flag file
`_analysis/pc_psp_test/PAUSED` exists and every driver must stop sending
synthetic mouse/keyboard events.  The listener is deliberately a separate
process so it keeps working while a driver is sleeping or waiting on a scene.
"""
import ctypes
import ctypes.wintypes as wt
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import common as C

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
HOTKEY_ID = 0x4B50  # "KP"

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
user32.RegisterHotKey.restype = wt.BOOL
user32.UnregisterHotKey.argtypes = [wt.HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wt.BOOL
user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
user32.GetMessageW.restype = ctypes.c_int
user32.PeekMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT, wt.UINT]
user32.PeekMessageW.restype = wt.BOOL
user32.MsgWaitForMultipleObjects.argtypes = [wt.DWORD, wt.LPVOID, wt.BOOL, wt.DWORD, wt.DWORD]
user32.MsgWaitForMultipleObjects.restype = wt.DWORD


def main():
    C.ensure_dirs()
    # Clear a stale pause file from an earlier crashed test?  No: keep it so a
    # crash while paused does not silently resume on the next start.  Log the
    # initial state explicitly.
    initial = C.is_paused()
    C.log("control start pid=%d hotkey=Ctrl+Alt+P initial=%s" %
          (os.getpid(), "PAUSED" if initial else "running"), C.CONTROL_LOG)
    if not user32.RegisterHotKey(None, HOTKEY_ID, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("P")):
        err = ctypes.get_last_error()
        C.log("RegisterHotKey failed err=%d (Ctrl+Alt+P may already be used)" % err, C.CONTROL_LOG)
        return 1
    try:
        msg = wt.MSG()
        while True:
            # Wait indefinitely for the hotkey message, but never spin.
            r = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if r <= 0:
                break
            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                if C.is_paused():
                    try:
                        os.remove(C.PAUSE_FILE)
                    except OSError:
                        pass
                    C.log("RESUMED  (input enabled)", C.CONTROL_LOG)
                else:
                    os.makedirs(C.BASE, exist_ok=True)
                    with open(C.PAUSE_FILE, "w", encoding="utf-8") as f:
                        f.write("%s\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
                    C.log("PAUSED   (all synthetic mouse/keyboard input should stop)", C.CONTROL_LOG)
    except KeyboardInterrupt:
        pass
    finally:
        user32.UnregisterHotKey(None, HOTKEY_ID)
        C.log("control stop", C.CONTROL_LOG)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
