"""_pe.py — 极简 PE 解析：文件偏移 <-> RVA/VA 互转、按字符串找引用。

用法:
    python _analysis/_pe.py str continueVoice        # 找字符串的 VA + 谁引用它
    python _analysis/_pe.py va 0x1234                # 打印 file offset 对应的 VA
"""
import re
import struct
import sys

EXE = r"Bara_re.exe"


def load():
    b = open(EXE, "rb").read()
    e_lfanew = struct.unpack_from("<I", b, 0x3C)[0]
    nsec = struct.unpack_from("<H", b, e_lfanew + 6)[0]
    opt_size = struct.unpack_from("<H", b, e_lfanew + 20)[0]
    image_base = struct.unpack_from("<I", b, e_lfanew + 24 + 28)[0]
    secs = []
    off = e_lfanew + 24 + opt_size
    for i in range(nsec):
        s = off + i * 40
        name = b[s:s + 8].rstrip(b"\0").decode("latin1")
        vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", b, s + 8)
        secs.append(dict(name=name, va=va, vsize=vsize, rawsize=rawsize, rawptr=rawptr))
    return b, image_base, secs


def foff_to_rva(secs, foff):
    for s in secs:
        if s["rawptr"] <= foff < s["rawptr"] + s["rawsize"]:
            return s["va"] + (foff - s["rawptr"])
    return None


def main():
    b, base, secs = load()
    if sys.argv[1] == "str":
        needle = sys.argv[2].encode()
        for m in re.finditer(re.escape(needle), b):
            rva = foff_to_rva(secs, m.start())
            if rva is None:
                continue
            va = base + rva
            print("字符串 %r  file=0x%X  RVA=0x%X  VA=0x%08X" % (needle, m.start(), rva, va))
            pat = va.to_bytes(4, "little")
            for h in re.finditer(re.escape(pat), b):
                hr = foff_to_rva(secs, h.start())
                print("   引用(指针) file=0x%X  VA=0x%08X" % (h.start(), base + hr))
    elif sys.argv[1] == "va":
        foff = int(sys.argv[2], 0)
        rva = foff_to_rva(secs, foff)
        print("file=0x%X -> RVA=0x%X VA=0x%08X" % (foff, rva, base + rva))
    else:
        for s in secs:
            print(s)


main()
