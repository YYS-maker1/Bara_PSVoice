# -*- coding: utf-8 -*-
"""Update Gitee v1.3.8 release body and verify metadata/assets."""
import os
import sys

import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TOKEN = os.environ["GITEE_TOKEN"]
BASE = "https://gitee.com/api/v5/repos/yzyan1104/ba-fu-ps-voice-patch"
RID = 1471337
BODY = r"D:\Cyc Rose\Bara_re\发布\notes\v1.3.8.release.md"
NAME = "语音补丁 v1.3.8（正式版：native 语音行不再加补丁 ♪ + 活动写真追忆修复）"

body = open(BODY, encoding="utf-8").read()
s = requests.Session()
r = s.patch(BASE + "/releases/%d" % RID, params={"access_token": TOKEN}, data={
    "tag_name": "v1.3.8",
    "name": NAME,
    "body": body,
    "prerelease": "false",
}, timeout=120)
print("PATCH", r.status_code, repr(r.text[:200]))
r = s.get(BASE + "/releases/%d" % RID, params={"access_token": TOKEN}, timeout=120)
d = r.json()
print("GET", r.status_code, "tag", d.get("tag_name"), "pre", d.get("prerelease"),
      "bodylen", len(d.get("body", "")))
print("assets", [(a.get("name"), a.get("size")) for a in (d.get("assets") or [])])
b = d.get("body", "")
print("has join:", "copy /b" in b, "has sha:", "EF769E82" in b)
