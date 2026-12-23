import sys, struct

sys.stdout.reconfigure(encoding='utf-8')
for f in ['spt/0304.spt', 'spt/op.spt']:
    b = bytes(x ^ 0xFF for x in open(f, 'rb').read())
    print('====', f, len(b))
    for off in range(0, 256, 16):
        chunk = b[off:off+16]
        hx = ' '.join(f'{c:02X}' for c in chunk)
        asc = ''.join(chr(c) if 32 <= c < 127 else '.' for c in chunk)
        print(f'{off:04X}  {hx:<48}  {asc}')
    print('u32 head:', [hex(x) for x in struct.unpack_from('<16I', b, 0)])
