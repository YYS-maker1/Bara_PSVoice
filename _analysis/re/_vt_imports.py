"""Dump virtual methods of an RTTI class with the imports each one calls.

Usage: python _vt_imports.py <exe> <ClassSubstring>
"""
import struct, sys
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def parse(path):
    data = open(path, "rb").read()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    opt = pe + 24
    imagebase = struct.unpack_from("<I", data, opt + 28)[0]
    secs = []
    so = opt + struct.unpack_from("<H", data, pe + 20)[0]
    for i in range(nsec):
        o = so + i * 40
        name = data[o:o + 8].rstrip(b"\x00").decode("latin1")
        vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", data, o + 8)
        secs.append((name, vaddr, vsize, rptr, rsize))
    # import directory = data dir[1]
    imp_rva, imp_size = struct.unpack_from("<II", data, opt + 96 + 8)
    imports = {}
    if imp_rva:
        o = va2off(secs, imagebase, imagebase + imp_rva)
        while True:
            ilt, tds, fc, name_rva, iat = struct.unpack_from("<IIIII", data, o)
            if name_rva == 0:
                break
            dll = cstr(data, va2off(secs, imagebase, imagebase + name_rva))
            thunk = ilt or iat
            k = 0
            while True:
                t = struct.unpack_from("<I", data, va2off(secs, imagebase, imagebase + thunk + k * 4))[0]
                if t == 0:
                    break
                if not (t & 0x80000000):
                    fn = cstr(data, va2off(secs, imagebase, imagebase + t + 2))
                else:
                    fn = "ord_%d" % (t & 0xFFFF)
                imports[imagebase + iat + k * 4] = "%s!%s" % (dll, fn)
                k += 1
            o += 20
    return data, imagebase, secs, imports


def va2off(secs, imagebase, va):
    rva = va - imagebase
    for name, vaddr, vsize, rptr, rsize in secs:
        if vaddr <= rva < vaddr + max(vsize, rsize):
            return rptr + (rva - vaddr)
    return None


def cstr(data, off):
    if off is None:
        return "?"
    end = data.find(b"\x00", off)
    return data[off:end].decode("latin1")


def find_vtables(data, imagebase, secs, cls):
    needle = (".?AV" + cls + "@@").encode()
    off = data.find(needle)
    if off == -1:
        return []
    name_va = None
    for nm, vaddr, vsize, rptr, rsize in secs:
        if rptr <= off < rptr + rsize:
            name_va = vaddr + (off - rptr) + imagebase
    td = name_va - 8
    out = []
    for nm, vaddr, vsize, rptr, rsize in secs:
        if nm not in (".rdata", ".data"):
            continue
        blob = data[rptr:rptr + rsize]
        pat = struct.pack("<I", td)
        j = blob.find(pat)
        while j != -1:
            if j >= 12 and data[rptr + j - 12] in (0, 1):
                col = vaddr + j - 12 + imagebase
                cpat = struct.pack("<I", col)
                k = blob.find(cpat)
                while k != -1:
                    vt = vaddr + k + 4 + imagebase
                    meths = []
                    p = k + 4
                    while p + 4 <= len(blob):
                        m = struct.unpack_from("<I", blob, p)[0]
                        if m == 0 or not (imagebase + 0x1000 <= m < imagebase + 0x1603B3):
                            break
                        meths.append(m)
                        p += 4
                        if len(meths) > 80:
                            break
                    out.append((vt, meths))
                    k = blob.find(cpat, k + 1)
            j = blob.find(pat, j + 1)
    return out


def main():
    exe, cls = sys.argv[1], sys.argv[2]
    data, imagebase, secs, imports = parse(exe)
    vts = find_vtables(data, imagebase, secs, cls)
    print("vtables: %d  imports: %d" % (len(vts), len(imports)))
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    md.detail = False
    for vt, meths in vts:
        print("\n=== vftable %08X (%d methods) ===" % (vt, len(meths)))
        seen = set()
        for idx, m in enumerate(meths):
            if m in seen:
                continue
            seen.add(m)
            off = va2off(secs, imagebase, m)
            code = data[off:off + 500]
            calls = []
            for ins in md.disasm(code, m):
                if ins.mnemonic == "call":
                    op = ins.op_str
                    if op.startswith("dword ptr [") and op.endswith("]"):
                        try:
                            tgt = int(op[12:-1], 16)
                        except ValueError:
                            continue
                        if tgt in imports:
                            calls.append(imports[tgt].split("!")[-1])
                    elif op.startswith("0x"):
                        try:
                            calls.append("sub_%X" % int(op, 16))
                        except ValueError:
                            pass
                if ins.mnemonic in ("ret", "retn") and ins.address > m + 30:
                    break
            print("  [%2d] %08X  %s" % (idx, m, " ".join(calls[:10]) or "-"))


if __name__ == "__main__":
    main()

