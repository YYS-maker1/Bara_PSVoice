"""pe_imports.py — 列出 Bara_re.exe 的导入函数，挑出可能影响绘制坐标/层的 API。"""
import sys, struct

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
d = open(r"D:\Cyc Rose\Bara_re\Bara_re.exe", "rb").read()
pe = struct.unpack("<I", d[0x3C:0x40])[0]
opt = pe + 24
nsec = struct.unpack("<H", d[pe + 6:pe + 8])[0]
imp_rva = struct.unpack("<I", d[opt + 104:opt + 108])[0]
sec_off = opt + 224
secs = []
for i in range(nsec):
    o = sec_off + i * 40
    vsize, vaddr, rawsize, rawptr = struct.unpack("<IIII", d[o + 8:o + 24])
    secs.append((vaddr, max(vsize, rawsize), rawptr, rawsize))


def rva2off(rva):
    for vaddr, size, rawptr, rawsize in secs:
        if vaddr <= rva < vaddr + size:
            return rawptr + (rva - vaddr)
    return None


def cstr(off):
    e = d.index(b"\0", off)
    return d[off:e].decode("latin1")


def thunks(rva):
    out = []
    o = rva2off(rva)
    if o is None:
        return out
    while True:
        t = struct.unpack("<I", d[o:o + 4])[0]
        if t == 0:
            break
        if t & 0x80000000:
            out.append(("ord", t & 0xFFFF))
        else:
            out.append(("name", cstr(rva2off(t) + 2)))
        o += 4
    return out


o = rva2off(imp_rva)
allf = {}
while True:
    oft, ts, fc, name_rva, ft = struct.unpack("<IIIII", d[o:o + 20])
    if name_rva == 0:
        break
    dll = cstr(rva2off(name_rva))
    allf[dll] = [n for k, n in thunks(oft or ft) if k == "name"]
    o += 20

for dll in ("GDI32.dll", "gdi32.dll", "USER32.dll", "user32.dll"):
    if dll in allf:
        print("==", dll, "==")
        print("  " + ", ".join(allf[dll]))

print("\n== 关心的 API ==")
want = ["SetViewportOrgEx", "SetWindowOrgEx", "OffsetViewportOrgEx", "OffsetWindowOrgEx",
        "SetGraphicsMode", "SetWorldTransform", "ModifyWorldTransform", "SelectObject",
        "SetTextColor", "SetTextAlign", "ExtTextOutA", "ExtTextOutW", "TextOutW",
        "GetTextColor", "CreateCompatibleDC", "GetDC", "SetMapMode", "GdiTransparentBlt",
        "BitBlt", "AlphaBlend", "CreateFontIndirectA", "GetCurrentObject"]
found = {}
for dll, names in allf.items():
    for n in names:
        if n in want:
            found.setdefault(n, []).append(dll)
for n in want:
    print("  %-22s %s" % (n, found.get(n, ["-"])))
