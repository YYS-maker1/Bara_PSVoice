# -*- coding: utf-8 -*-
import sys, time, ctypes, json
from PIL import Image
import numpy as np
sys.stdout.reconfigure(encoding='utf-8')
src = open(r'D:\Cyc Rose\Bara_re\_analysis\quiz9_all_obs\observe_driver.py', encoding='utf-8').read().rsplit('main()', 1)[0]
ns = {'__name__': 'x'}
exec(compile(src, 'observe_driver', 'exec'), ns)
data = json.load(open(r'D:\Cyc Rose\Bara_re\_analysis\quiz9_all_obs\scene_list.json', encoding='utf-8'))
ns['KNOWN_HEADERS'][:] = [g['header_sig'] for g in data['groups'] if g.get('header_sig')]
pid = ns['find_pid'](); hw, cw, ch = ns['main_window'](pid)
# focus
u = ctypes.WinDLL('user32'); k = ctypes.WinDLL('kernel32')
u.ShowWindow(hw, 9); u.BringWindowToTop(hw)
if u.GetForegroundWindow() != hw:
    fg = u.GetForegroundWindow(); tfg = u.GetWindowThreadProcessId(fg, 0); tme = k.GetCurrentThreadId()
    u.AttachThreadInput(tme, tfg, True)
    u.keybd_event(0x12, 0, 0, 0); u.SetForegroundWindow(hw); u.SetFocus(hw); u.keybd_event(0x12, 0, 2, 0)
    u.AttachThreadInput(tme, tfg, False)
    time.sleep(0.3)
args = sys.argv[1:]
i = 0
while i < len(args):
    cmd = args[i]
    if cmd == 'click' or cmd == 'right':
        x = int(args[i+1]); y = int(args[i+2]); i += 3
        if u.GetForegroundWindow() != hw:
            print('refocus'); u.SetForegroundWindow(hw); time.sleep(0.2)
        ns['click'](hw, x, y, 150, right=(cmd == 'right'))
        time.sleep(0.6)
    elif cmd == 'shot':
        out = args[i+1]; i += 2
        w, h, raw = ns['grab'](hw)
        a = np.frombuffer(raw, dtype=np.uint8)[:w*h*4].reshape(h, w, 4)
        Image.fromarray(a[:, :, [2, 1, 0]]).save(out)
        print('shot', out, 'kind', ns['screen_kind'](ns['grab'](hw)))
    elif cmd == 'sleep':
        time.sleep(float(args[i+1])); i += 2
    elif cmd == 'kind':
        print('kind', ns['screen_kind'](ns['grab'](hw))); i += 1
    else:
        print('unknown', cmd); i += 1
