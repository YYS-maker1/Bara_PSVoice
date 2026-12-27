# -*- coding: utf-8 -*-
"""Create CNB v1.4.0 release (idempotent-ish)."""
import json
import os
import sys

import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
TOKEN = os.environ["CNB_TOKEN"]
BASE = "https://api.cnb.cool/BAPATCH/ba-fi-ps-voice-patch"
BODY = r"D:\Cyc Rose\Bara_re\发布\notes\v1.4.0.release.md"
TITLE = "语音补丁 v1.4.0（quiz10 实机重制 + BGM 事件级对齐）"

s = requests.Session()
s.trust_env = False
h = {"Authorization": "Bearer " + TOKEN, "Accept": "application/json"}

r = s.get(BASE + "/-/releases/tags/v1.4.0", headers=h, timeout=60)
print("lookup", r.status_code)
if r.status_code == 200:
    d = r.json()
    print("exists", d.get("id"), d.get("tag_name"), d.get("name"))
    print("assets", [(a.get("name"), a.get("size")) for a in d.get("assets") or []])
    sys.exit(0)

body = open(BODY, encoding="utf-8").read()
payload = {
    "tag_name": "v1.4.0",
    "target_commitish": "master",
    "name": TITLE,
    "body": body,
    "draft": False,
    "prerelease": False,
    "make_latest": "true",
}
r = s.post(BASE + "/-/releases", headers={**h, "Content-Type": "application/json"},
           json=payload, timeout=60)
print("create", r.status_code, r.text[:1000])
if r.status_code not in (200, 201):
    raise SystemExit("create failed")
d = r.json()
with open(r"D:\Cyc Rose\Bara_re\_analysis\_cnb_release_140.json", "w", encoding="utf-8") as f:
    json.dump(d, f, ensure_ascii=False, indent=2)
print("created id", d.get("id"), "tag", d.get("tag_name"), "latest", d.get("is_latest"))
