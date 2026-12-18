# -*- coding: utf-8 -*-
"""Upload remaining v1.3.8 Gitee assets after old v1.3.3 release freed quota."""
import os
import sys
import time

import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TOKEN = os.environ["GITEE_TOKEN"]
BASE = "https://gitee.com/api/v5/repos/yzyan1104/ba-fu-ps-voice-patch"
RID = 1471337
ROOT = r"D:\Cyc Rose\Bara_re\发布"

assets = [
    "voice_patch_v1.3.8.zip.part04",
    "voice_patch_v1.3.8.zip.part05",
    "voice_patch_v1.3.8.zip.part06",
    "voice_patch_v1.3.8.zip.part07",
    "locale_patch_v1.3.8.zip",
    "source_v1.3.8.zip",
]


def main():
    s = requests.Session()
    for i, name in enumerate(assets, 1):
        path = os.path.join(ROOT, name)
        t = time.time()
        print("UPLOAD %d/%d %s (%d B)" % (i, len(assets), name, os.path.getsize(path)),
              flush=True)
        with open(path, "rb") as fh:
            r = s.post(BASE + "/releases/%d/attach_files" % RID,
                       params={"access_token": TOKEN},
                       files={"file": (name, fh, "application/octet-stream")},
                       timeout=1800)
        print("  ->", r.status_code, r.text[:250], "%.1fs" % (time.time() - t), flush=True)
        if r.status_code not in (200, 201):
            raise SystemExit("upload failed for " + name)

    print("== verify ==", flush=True)
    r = s.get(BASE + "/releases/%d" % RID,
              params={"access_token": TOKEN}, timeout=120)
    print("GET", r.status_code, flush=True)
    print(r.text[:2000], flush=True)


if __name__ == "__main__":
    main()
