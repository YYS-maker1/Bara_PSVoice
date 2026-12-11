import sys, os, struct, re, glob, collections

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\Cyc Rose\Bara_re'
read = lambda p: open(p, 'rb').read()
sj = lambda b: b.decode('cp932', 'replace')

print('===== nya\\scenevoice.xtx 前 1200 字符 =====')
txt = sj(read(os.path.join(ROOT, 'nya', 'scenevoice.xtx')))
print(txt[:1200])
print('...')
print('总行数:', txt.count('\n') + 1)

print()
print('===== nya\\systemse.xtx 全部 =====')
print(sj(read(os.path.join(ROOT, 'nya', 'systemse.xtx')))[:1500])
