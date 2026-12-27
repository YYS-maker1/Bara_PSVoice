# -*- coding: utf-8 -*-
"""Bring the PC game window to the foreground, using AttachThreadInput + Alt trick."""
import ctypes, time, sys, json, os
u = ctypes.WinDLL('user32'); k = ctypes.WinDLL('kernel32')
h = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0
if not h:
    import importlib.util
    sys.path.insert(0, r'D:\Cyc Rose\Bara_re\_analysis\quiz9_all_obs')
    src = open(r'D:\Cyc Rose\Bara_re\_analysis\quiz9_all_obs\observe_driver.py', encoding='utf-8').read().rsplit('main()', 1)[0]
    ns = {'__name__': 'x'}; exec(compile(src, 'observe_driver', 'exec'), ns)
    pid = ns['find_pid'](); hw, cw, ch = ns['main_window'](pid); h = hw
u.ShowWindow(h, 9)
u.BringWindowToTop(h)
fg = u.GetForegroundWindow()
tfg = u.GetWindowThreadProcessId(fg, 0)
tme = k.GetCurrentThreadId()
u.AttachThreadInput(tme, tfg, True)
u.keybd_event(0x12, 0, 0, 0)
try:
    u.SetForegroundWindow(h)
    u.SetFocus(h)
except Exception as e:
    print('err', e)
u.keybd_event(0x12, 0, 2, 0)
u.AttachThreadInput(tme, tfg, False)
time.sleep(0.5)
print('attempt hwnd', hex(h), 'fg', hex(u.GetForegroundWindow()), 'ok', u.GetForegroundWindow() == h)
