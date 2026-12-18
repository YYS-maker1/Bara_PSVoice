# -*- coding: utf-8 -*-
"""Create voice_patch_v1.3.7.zip with root v1.3.7/."""
import os
import sys
import zipfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

src = r"D:\Cyc Rose\Bara_re\发布\v1.3.7"
dst = r"D:\Cyc Rose\Bara_re\发布\voice_patch_v1.3.7.zip"

if os.path.exists(dst):
    raise SystemExit("zip already exists: %s" % dst)

files = []
for root, dirs, names in os.walk(src):
    for name in names:
        full = os.path.join(root, name)
        rel = os.path.relpath(full, src)
        files.append((full, rel))

print("entries:", len(files), flush=True)
with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for i, (full, rel) in enumerate(files, 1):
        arc = os.path.join("v1.3.7", rel)
        z.write(full, arc)
        print("%2d/%d  %s" % (i, len(files), arc), flush=True)
print("WROTE", dst, os.path.getsize(dst), flush=True)
