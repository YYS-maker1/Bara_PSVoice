# -*- coding: utf-8 -*-
"""Verify the final v1.4.2 archive SHA256 manifests."""
import hashlib
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ARC = os.path.join(r"D:\Cyc Rose", "\u6210\u679c\u5f52\u6863")
TARGETS = [
    os.path.join(ARC, "02_\u95ee\u5377\u4e0e\u7b54\u6848", "quiz10.sha256"),
    os.path.join(ARC, "01_\u7d20\u6750", "BGM", "SHA256.txt"),
    os.path.join(ARC, "07_quiz10\u9a8c\u8bc1", "SHA256.txt"),
    os.path.join(ARC, "\u53d1\u5e03", "SHA256.txt"),
]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


for target in TARGETS:
    base = os.path.dirname(target)
    bad = missing = n = 0
    with open(target, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 1)
            if len(parts) != 2:
                continue
            want, rel = parts[0].upper(), parts[1].strip()
            p = os.path.join(base, rel.replace("/", os.sep))
            n += 1
            if not os.path.isfile(p):
                missing += 1
                print("MISSING", target, rel)
                continue
            if sha(p) != want:
                bad += 1
                print("MISMATCH", target, rel)
    print("%s entries=%d bad=%d missing=%d" %
          (os.path.relpath(target, ARC), n, bad, missing), flush=True)
