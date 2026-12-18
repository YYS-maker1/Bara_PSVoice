# -*- coding: utf-8 -*-
"""Split voice_patch_v1.3.8.zip into <=95 MiB parts for Gitee attachments."""
import hashlib
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re\发布"
src = os.path.join(ROOT, "voice_patch_v1.3.8.zip")
CHUNK = 99_614_720

size = os.path.getsize(src)
parts = []
with open(src, "rb") as f:
    i = 1
    while True:
        b = f.read(CHUNK)
        if not b:
            break
        name = os.path.join(ROOT, "voice_patch_v1.3.8.zip.part%02d" % i)
        with open(name, "wb") as out:
            out.write(b)
        parts.append((name, len(b)))
        i += 1

print("source", src, size)
for name, n in parts:
    print(os.path.basename(name), n)
print("parts", len(parts), "sum", sum(n for _, n in parts))
h = hashlib.sha256()
for name, _ in parts:
    with open(name, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
print("joined sha256", h.hexdigest().upper())
