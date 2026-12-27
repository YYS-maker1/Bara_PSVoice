# -*- coding: utf-8 -*-
"""Update CNB v1.4.1 release body/title."""
import json
import os
import sys

import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
TOKEN = os.environ["CNB_TOKEN"]
BASE = "https://api.cnb.cool/BAPATCH/ba-fi-ps-voice-patch"
BODY = r"D:\Cyc Rose\Bara_re\发布\notes\v1.4.1.release.md"
TITLE = "语音补丁 v1.4.1（BGM 共享 rec 入口同步修复）"
release = json.load(open(r"D:\Cyc Rose\Bara_re\_analysis\_cnb_release_141.json",
                         encoding="utf-8"))
RID = str(release["id"])

s = requests.Session()
s.trust_env = False
h = {"Authorization": "Bearer " + TOKEN, "Accept": "application/json",
     "Content-Type": "application/json"}
body = open(BODY, encoding="utf-8").read()
r = s.patch(f"{BASE}/-/releases/{RID}", headers=h,
            json={"name": TITLE, "body": body, "draft": False,
                  "prerelease": False, "make_latest": "true"},
            timeout=120)
print("PATCH", r.status_code, r.text[:500], flush=True)
r.raise_for_status()
r = s.get(f"{BASE}/-/releases/{RID}", headers={k: v for k, v in h.items()
                                                 if k != "Content-Type"},
          timeout=60)
r.raise_for_status()
d = r.json()
print("release", d.get("id"), d.get("tag_name"), d.get("name"),
      "latest", d.get("is_latest"), flush=True)
print("assets", [(a.get("name"), a.get("size")) for a in d.get("assets") or []],
      flush=True)
