"""Cross-reference: which code calls the virtual methods of an RTTI class.

Usage: python _xref_vt.py <exe> <ClassSubstring>
Prints, for each method of the class vftable(s), the direct `call` sites found in .text.
"""
import struct, sys
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _vt_imports import parse, va2off, find_vtables  # noqa: E402


def main():
    exe, cls = sys.argv[1], sys.argv[2]
    data, imagebase, secs, imports = parse(exe)
    vts = find_vtables(data, imagebase, secs, cls)
    targets = {}
    for vt, meths in vts:
        for m in meths:
            targets.setdefault(m, vt)

    text = [s for s in secs if s[0] == ".text"][0]
    name, vaddr, vsize, rptr, rsize = text
    body = data[rptr:rptr + rsize]
    hits = {}
    for i in range(len(body) - 5):
        if body[i] != 0xE8:
            continue
        rel = struct.unpack_from("<i", body, i + 1)[0]
        src = vaddr + i + imagebase
        dst = src + 5 + rel
        if dst in targets:
            hits.setdefault(dst, []).append(src)

    print("class %s: %d methods, %d called directly" % (cls, len(targets), len(hits)))
    for vt, meths in vts:
        print("=== vftable %08X ===" % vt)
        for idx, m in enumerate(meths):
            callers = hits.get(m, [])
            if not callers:
                continue
            print("  [%2d] %08X  callers(%d): %s" % (
                idx, m, len(callers), ", ".join("%08X" % c for c in callers[:12])))


main()
