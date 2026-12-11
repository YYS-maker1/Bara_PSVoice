"""Probe the tail/prefix structure of spt\*.spt (PC script).

spt files are XOR 0xFF.  Layout hypothesis (from earlier probing):
  0..0x67FFF  code (little-endian u32 stream)
  ~0x67Fxx    table of u32 (count in header[0x10])
  0x68100..   message text pool: <prefix><name>\r\n<text>\r\n\0
  0x9B98C..   string pool: <junk><string>\0   (voice ids, bg/ta asset names)

This script prints message-prefix statistics so we can spot the voice slot.
"""
import sys, struct, os, re

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

D = r"D:\Cyc Rose\Bara_re\spt"


def load(name):
    raw = open(os.path.join(D, name), "rb").read()
    return bytes(x ^ 0xFF for x in raw)


def names():
    """Speaker names: charaname.xtx + a few from the PS2 cast list."""
    txt = open(os.path.join(D, "charaname.xtx"), "rb").read().decode("cp932", "replace")
    out = []
    for line in txt.splitlines():
        if "," in line:
            n = line.split(",", 1)[1].strip()
            if n:
                out.append(n)
    return out


def main():
    d = load("0106.spt")
    END = 637324
    msgs = []
    pos = 0
    while pos < END:
        k = d.find(b"\x0d\x0a\x00", pos, END)
        if k < 0:
            break
        msgs.append(d[pos:k + 3])
        pos = k + 3
    print("messages:", len(msgs))
    print("names:", names()[:20])
    for i in range(0, 30):
        m = msgs[i][:-3]
        j = m.find(b"\x0d\x0a")
        head = m[:j] if j >= 0 else m
        tail = m[j + 2:j + 2 + 34] if j >= 0 else b""
        print("%3d head=%-28s %-26s | %s" % (
            i, head.hex(" "), head.decode("cp932", "replace"),
            tail.decode("cp932", "replace")))


if __name__ == "__main__":
    main()
