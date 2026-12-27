# -*- coding: utf-8 -*-
"""Upload v1.4.0 release assets to CNB (direct connection, no proxy)."""
import json
import os
import sys
import time

import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
TOKEN = os.environ["CNB_TOKEN"]
BASE = "https://api.cnb.cool/BAPATCH/ba-fi-ps-voice-patch"
REL = r"D:\Cyc Rose\Bara_re\发布"
FILES = [
    ("locale_patch_v1.4.0.zip", os.path.join(REL, "locale_patch_v1.4.0.zip")),
    ("source_v1.4.0.zip", os.path.join(REL, "source_v1.4.0.zip")),
    ("voice_patch_v1.4.0.zip", os.path.join(REL, "voice_patch_v1.4.0.zip")),
]
release = json.load(open(r"D:\Cyc Rose\Bara_re\_analysis\_cnb_release_140.json", encoding="utf-8"))
RID = str(release["id"])
H = {"Authorization": "Bearer " + TOKEN, "Accept": "application/json"}


def main():
    s = requests.Session()
    s.trust_env = False
    r = s.get(f"{BASE}/-/releases/{RID}", headers=H, timeout=60)
    r.raise_for_status()
    existing = {a.get("name"): a for a in (r.json().get("assets") or [])}
    print("release", RID, "existing", [(n, a.get("size")) for n, a in existing.items()], flush=True)
    for name, path in FILES:
        if len(sys.argv) > 1 and sys.argv[1] not in name:
            continue
        size = os.path.getsize(path)
        if name in existing and existing[name].get("size") == size:
            print("SKIP", name, size, flush=True)
            continue
        t0 = time.time()
        r = s.post(f"{BASE}/-/releases/{RID}/asset-upload-url", headers={**H, "Content-Type": "application/json"},
                   json={"asset_name": name, "size": size, "overwrite": True}, timeout=120)
        print("URL", name, r.status_code, r.text[:400], flush=True)
        r.raise_for_status()
        up = r.json()
        upload_url = up["upload_url"]
        verify_url = up["verify_url"]
        print("PUT", name, "%.1f MB" % (size / 1e6), flush=True)
        with open(path, "rb") as fh:
            r = s.put(upload_url, headers={"Authorization": "Bearer " + TOKEN,
                                           "Content-Type": "application/octet-stream"},
                      data=fh, timeout=3600)
        print("PUT result", r.status_code, r.text[:300], "%.1fs" % (time.time() - t0), flush=True)
        if r.status_code not in (200, 201, 204):
            raise SystemExit("upload failed: " + name + " " + str(r.status_code))
        r = s.post(verify_url, headers=H, timeout=300)
        print("VERIFY", name, r.status_code, r.text[:400], flush=True)
        if r.status_code not in (200, 201, 204):
            raise SystemExit("confirm failed: " + name + " " + str(r.status_code))
    r = s.get(f"{BASE}/-/releases/{RID}", headers=H, timeout=60)
    r.raise_for_status()
    d = r.json()
    print("FINAL ASSETS", [(a.get("name"), a.get("size")) for a in d.get("assets") or []], flush=True)


if __name__ == "__main__":
    main()
