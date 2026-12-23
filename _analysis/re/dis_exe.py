import sys, struct
from capstone import *

sys.stdout.reconfigure(encoding='utf-8')
path = r'D:\Cyc Rose\Bara_re\Bara_re.exe'
raw = open(path, 'rb').read()
peoff = struct.unpack_from('<I', raw, 0x3c)[0]
nsec = struct.unpack_from('<H', raw, peoff + 6)[0]
opt = peoff + 24
optsz = struct.unpack_from('<H', raw, peoff + 20)[0]
base = struct.unpack_from('<I', raw, opt + 28)[0]
sects = []
for i in range(nsec):
    o = peoff + 24 + optsz + i * 40
    name = raw[o:o+8].split(b'\0')[0].decode('latin1')
    vsize, va, rsize, roff = struct.unpack_from('<IIII', raw, o + 8)
    sects.append((name, va, vsize, roff, rsize))
    print(f'{name:8s} VA={va:08x} VS={vsize:08x} RAW={roff:08x} RS={rsize:08x}')

def rva_to_off(rva):
    for name, va, vs, roff, rs in sects:
        if va <= rva < va + max(vs, rs):
            return rva - va + roff
    raise ValueError(hex(rva))

md = Cs(CS_ARCH_X86, CS_MODE_32)
md.detail = True

def dis(rva, n=200):
    off = rva_to_off(rva)
    code = raw[off:off + n]
    print(f'---- RVA {rva:#x} VA {base+rva:#x} ----')
    for ins in md.disasm(code, base + rva):
        print(f'{ins.address:08X}  {ins.bytes.hex():<24} {ins.mnemonic} {ins.op_str}')

start = int(sys.argv[1], 0)
n = int(sys.argv[2], 0) if len(sys.argv) > 2 else 200
dis(start, n)
