"""Locate an RTTI class inside a PE: type descriptor -> COL -> vftable -> methods.

Usage:  python _rtti_vt.py <exe> <substring-of-mangled-name>
Example: python _rtti_vt.py Bara_re.exe CCommonBackLog
"""
import struct, sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def load(path):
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
    return data, imagebase, secs


def off2va(secs, imagebase, off):
    for name, vaddr, vsize, rptr, rsize in secs:
        if rptr <= off < rptr + rsize:
            return vaddr + (off - rptr) + imagebase
    return None


def va2off(secs, imagebase, va):
    rva = va - imagebase
    for name, vaddr, vsize, rptr, rsize in secs:
        if vaddr <= rva < vaddr + max(vsize, rsize):
            return rptr + (rva - vaddr)
    return None


def sec_of(secs, imagebase, va):
    rva = va - imagebase
    for name, vaddr, vsize, rptr, rsize in secs:
        if vaddr <= rva < vaddr + max(vsize, rsize):
            return name
    return "?"


def main():
    exe, want = sys.argv[1], sys.argv[2]
    data, imagebase, secs = load(exe)
    print("imagebase=%08X sections=%d" % (imagebase, len(secs)))
    for name, vaddr, vsize, rptr, rsize in secs:
        print("  %-8s VA %08X size %08X raw %08X" % (name, vaddr + imagebase, vsize, rptr))

    # 1) find the mangled name (TypeDescriptor::name)
    needle = (".?AV" + want + "@@").encode()
    hits = []
    i = data.find(needle)
    while i != -1:
        hits.append(i)
        i = data.find(needle, i + 1)
    if not hits:
        # maybe the name is stored without the ".?AV" prefix search (full mangle)
        needle = want.encode()
        i = data.find(needle)
        while i != -1:
            hits.append(i)
            i = data.find(needle, i + 1)
    if not hits:
        print("class name not found")
        return
    print("\nname occurrences: %d" % len(hits))
    td_vas = []
    for off in hits:
        va = off2va(secs, imagebase, off)
        if va is None:
            continue
        # TypeDescriptor: {void*pVFTable; void*spare; char name[]} -> name at +8 (x86)
        td = va - 8
        td_vas.append(td)
        print("  name@%08X -> TypeDescriptor VA %08X (%s)" % (va, td, sec_of(secs, imagebase, td)))
    td_vas = sorted(set(td_vas))

    data_secs = [s for s in secs if s[0] in (".rdata", ".data", ".text")]
    cols = []
    for name, vaddr, vsize, rptr, rsize in secs:
        if name not in (".rdata", ".data"):
            continue
        blob = data[rptr:rptr + rsize]
        for td in td_vas:
            pat = struct.pack("<I", td)
            j = blob.find(pat)
            while j != -1:
                if j >= 12:
                    va = vaddr + j + imagebase
                    sig = data[rptr + j - 12]
                    if sig in (0, 1):
                        cols.append((va - 12, td, sig))
                j = blob.find(pat, j + 1)
    print("\nRTTICompleteObjectLocator candidates: %d" % len(cols))
    for col_va, td, sig in cols:
        print("  COL %08X (sig=%d, td=%08X)" % (col_va, sig, td))

    # 2) find vftables: any 4-byte slot == COL VA, table starts right after
    for col_va, td, sig in cols:
        pat = struct.pack("<I", col_va)
        for name, vaddr, vsize, rptr, rsize in secs:
            if name not in (".rdata", ".data"):
                continue
            blob = data[rptr:rptr + rsize]
            j = blob.find(pat)
            while j != -1:
                vt_va = vaddr + j + 4 + imagebase
                meths = []
                k = j + 4
                while k + 4 <= len(blob):
                    m = struct.unpack_from("<I", blob, k)[0]
                    if m == 0 or m < imagebase or m >= imagebase + 0x400000:
                        break
                    meths.append(m)
                    k += 4
                    if len(meths) > 80:
                        break
                print("  vftable %08X methods=%d" % (vt_va, len(meths)))
                for idx, m in enumerate(meths):
                    print("    [%2d] %08X  (%s)" % (idx, m, sec_of(secs, imagebase, m)))
                j = blob.find(pat, j + 1)


main()
