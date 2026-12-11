import struct, os, sys, glob, collections

ROOT = r'D:\Cyc Rose\Bara_re'
sj = lambda b: b.decode('cp932', 'replace')

def dump(path, n=512):
    b = open(path, 'rb').read(n)
    print('---', os.path.basename(path), os.path.getsize(path), 'bytes ---')
    print('hex:', b[:64].hex(' '))
    print('cp932:', repr(sj(b))[:400])
    print()

print('##### .vpk header #####')
dump(os.path.join(ROOT, 'cdvaw', 'sh.vpk'), 256)

print('##### .vtb #####')
p = os.path.join(ROOT, 'cdvaw', 'sh.vtb')
b = open(p, 'rb').read()
print('size', len(b), 'mod12', len(b) % 12, 'mod8', len(b) % 8)
print('hex first 96:', b[:96].hex(' '))
print('cp932 slice:', repr(sj(b[:96])))
print()

print('##### scenevoice.xtx (first 600 chars, cp932) #####')
b = open(os.path.join(ROOT, 'nya', 'scenevoice.xtx'), 'rb').read()
print('size', len(b))
print(sj(b[:800]))
print('...')
print('##### buttonVoice0.xtx #####')
b2 = open(os.path.join(ROOT, 'nya', 'buttonVoice0.xtx'), 'rb').read()
print(sj(b2[:600]))
print('##### systemse.xtx #####')
b3 = open(os.path.join(ROOT, 'nya', 'systemse.xtx'), 'rb').read()
print(sj(b3[:400]))
