# -*- coding: utf-8 -*-
import ctypes, time, sys, os, hashlib
sys.path.insert(0, os.path.dirname(__file__))
import psp_win as W
u = ctypes.WinDLL('user32')
h = W.find_window()
mode = sys.argv[1] if len(sys.argv) > 1 else 'x_shift'
out = r'D:\Cyc Rose\Bara_re\_analysis\pc_psp_test'
def send(vk, hold=0.07):
    u.keybd_event(vk, 0, 0, 0); time.sleep(hold); u.keybd_event(vk, 0, 2, 0)
for i in range(4):
    send(0x58)
    if mode == 'x_shift':
        time.sleep(0.02)
        send(0x10, 0.02)
    time.sleep(1.5)
    im = W.capture_client(h, os.path.join(out, '_test_%s_%d.png' % (mode, i)))
    print(i, hashlib.sha256(im.tobytes()).hexdigest()[:12])
