"""_cfgkeys2.py - scan all config-getter call sites in the exe.

Pattern:  push <stringVA>; call 0x16E80 (RVA)  ->  then store eax somewhere.
Output: key name, call site RVA, and the first `mov [reg+off], eax` after it.

Usage: python _analysis/_cfgkeys2.py [filter substring]
"""
import struct
import sys

EXE = r"Bara_re.exe"
CALL_RVA = 0x16E80
FILTER = sys.argv[1].lower() if len(sys.argv) > 1 else ""

b = open(EXE, "rb").read()
e = struct.unpack_from("<I", b, 0x3C)[0]
nsec = struct.unpack_from("<H", b, e + 6)[0]
optsz = struct.unpack_from("<H", b, e + 20)[0]
base = struct.unpack_from("<I", b, e + 24 + 28)[0]
secs = []
for i in range(nsec):
    s = e + 24 + optsz + i * 40
    nm = b[s:s + 8].rstrip(b"\0").decode("latin1")
    vs, va, rs, rp = struct.unpack_from("<IIII", b, s + 8)
    secs.append((nm, va, rs, rp))


def f2r(f):
    for nm, va, rs, rp in secs:
        if rp <= f < rp + rs:
            return va + (f - rp)
    return None


def r2f(r):
    for nm, va, rs, rp in secs:
        if va <= r < va + rs:
            return rp + (r - va)
    return None


def read_cstr(foff):
    end = b.find(b"\0", foff, foff + 64)
    if end < 0:
        return ""
    return b[foff:end].decode("latin1", "replace")


hits = []
for foff in range(len(b) - 11):
    if b[foff] != 0x68 or b[foff + 5] != 0xE8:
        continue
    rva_here = f2r(foff)
    if rva_here is None:
        continue
    rel = struct.unpack_from("<i", b, foff + 6)[0]
    if rva_here + 10 + rel != CALL_RVA:
        continue
    imm = struct.unpack_from("<I", b, foff + 1)[0]
    sf = r2f(imm - base)
    if sf is None:
        continue
    name = read_cstr(sf)
    if not name or not all(32 <= ord(c) < 127 for c in name):
        continue
    after = b[foff + 10:foff + 10 + 48]
    dest = ""
    for k in range(len(after) - 6):
        if after[k] == 0x89 and (after[k + 1] & 0xC0) == 0x80:
            dest = "reg+0x%X" % struct.unpack_from("<i", after, k + 2)[0]
            break
        if after[k] == 0x89 and (after[k + 1] & 0xC0) == 0x40:
            dest = "reg+0x%X" % struct.unpack_from("<b", after, k + 2)[0]
            break
    hits.append((name, rva_here, dest))

print("config-getter call sites: %d" % len(hits))
for (name, rva, dest) in hits:
    if FILTER and FILTER not in name.lower():
        continue
    print("  %-40s @RVA 0x%05X  -> %s" % (name, rva, dest or "?"))
