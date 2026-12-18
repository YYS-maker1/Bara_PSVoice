# -*- coding: utf-8 -*-
"""Replace Gitee v1.3.3 release attachments (delete old by id, upload new)."""
import os, sys, time, requests
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
TOKEN = os.environ["GITEE_TOKEN"]
BASE = "https://gitee.com/api/v5/repos/yzyan1104/ba-fu-ps-voice-patch/releases/1459243"
S = requests.Session()
S.proxies = {"http": "http://127.0.0.1:7897", "https": "http://127.0.0.1:7897"}
ROOT = r"D:\Cyc Rose\Bara_re\发布"
# old id -> (filename, new path)
JOBS = []
if len(sys.argv) > 1 and sys.argv[1] == "source":
    JOBS = [(4170757, "source_v1.3.3.zip", os.path.join(ROOT, "source_v1.3.3.zip"))]
elif len(sys.argv) > 1 and sys.argv[1].startswith("part"):
    i = int(sys.argv[1][4:])
    old = {1:4170760,2:4170761,3:4170766,4:4170767,5:4170770,6:4170772,7:4170774,8:4170775}[i]
    JOBS = [(old, "voice_patch_v1.3.3.zip.part%02d" % i,
             os.path.join(ROOT, "voice_patch_v1.3.3.zip.part%02d" % i))]
else:
    raise SystemExit("usage: script source | partN")

for oldid, name, path in JOBS:
    t = time.time()
    r = S.delete(BASE + "/attach_files/%d" % oldid, params={"access_token": TOKEN}, timeout=60)
    print("DELETE", oldid, name, r.status_code, r.text[:120], flush=True)
    with open(path, "rb") as f:
        r = S.post(BASE + "/attach_files", params={"access_token": TOKEN},
                   files={"file": (name, f, "application/octet-stream")}, timeout=1800)
    print("UPLOAD", name, os.path.getsize(path), r.status_code, r.text[:300],
          "%.1fs" % (time.time() - t), flush=True)
    if r.status_code != 201 and r.status_code != 200:
        raise SystemExit("upload failed")
