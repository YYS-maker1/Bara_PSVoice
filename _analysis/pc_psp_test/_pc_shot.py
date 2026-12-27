# -*- coding: utf-8 -*-
import os, sys, time
from PIL import Image
sys.stdout.reconfigure(encoding='utf-8')
out = sys.argv[1] if len(sys.argv) > 1 else r'D:\Cyc Rose\Bara_re\_analysis\pc_psp_test\_pc_now.png'
src = open(r'D:\Cyc Rose\Bara_re\_analysis\quiz9_all_obs\observe_driver.py', encoding='utf-8').read().rsplit('main()', 1)[0]
ns = {'__name__': 'x'}
exec(compile(src, 'observe_driver', 'exec'), ns)
import json
data = json.load(open(r'D:\Cyc Rose\Bara_re\_analysis\quiz9_all_obs\scene_list.json', encoding='utf-8'))
ns['KNOWN_HEADERS'][:] = [g['header_sig'] for g in data['groups'] if g.get('header_sig')]
pid = ns['find_pid']()
hw, cw, ch = ns['main_window'](pid)
w, h, raw = ns['grab'](hw)
import numpy as np
a = np.frombuffer(raw, dtype=np.uint8)[:w*h*4].reshape(h, w, 4)
Image.fromarray(a[:, :, [2, 1, 0]]).save(out)
print('saved', out, w, h, 'kind', ns['screen_kind']((w, h, raw)))
