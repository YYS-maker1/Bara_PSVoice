# -*- coding: utf-8 -*-
"""Publish v1.3.8 to Gitee and remove the old v1.3.3 voice-patch release."""
import os
import sys
import time

import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TOKEN = os.environ["GITEE_TOKEN"]
OWNER = "yzyan1104"
REPO = "ba-fu-ps-voice-patch"
BASE = "https://gitee.com/api/v5/repos/%s/%s" % (OWNER, REPO)
ROOT = r"D:\Cyc Rose\Bara_re\发布"
BODY = os.path.join(ROOT, "notes", "v1.3.8.release.md")
VER = "v1.3.8"
OLD_RELEASE_ID = 1459243


def main():
    s = requests.Session()
    body = open(BODY, encoding="utf-8").read()

    print("== create release %s ==" % VER, flush=True)
    r = s.post(BASE + "/releases", params={"access_token": TOKEN}, data={
        "tag_name": VER,
        "name": "语音补丁 v1.3.8（正式版：native 语音行不再加补丁 ♪ + 活动写真追忆修复）",
        "body": body,
        "prerelease": "false",
        "target_commitish": "master",
    }, timeout=180)
    print("CREATE", r.status_code, r.text[:400], flush=True)
    if r.status_code not in (200, 201):
        raise SystemExit("create release failed")
    rel = r.json()
    rid = rel["id"]
    print("release id", rid, flush=True)
    with open(os.path.join(ROOT, "notes", "_gitee_138_release_id.txt"), "w") as f:
        f.write(str(rid) + "\n")

    assets = []
    for i in range(1, 8):
        assets.append("voice_patch_v1.3.8.zip.part%02d" % i)
    assets += ["locale_patch_v1.3.8.zip", "source_v1.3.8.zip"]

    for i, name in enumerate(assets, 1):
        path = os.path.join(ROOT, name)
        t = time.time()
        print("UPLOAD %d/%d %s (%d B)" % (i, len(assets), name, os.path.getsize(path)),
              flush=True)
        with open(path, "rb") as fh:
            r = s.post(BASE + "/releases/%d/attach_files" % rid,
                       params={"access_token": TOKEN},
                       files={"file": (name, fh, "application/octet-stream")},
                       timeout=1800)
        print("  ->", r.status_code, r.text[:250], "%.1fs" % (time.time() - t), flush=True)
        if r.status_code not in (200, 201):
            raise SystemExit("upload failed for " + name)

    print("== delete old v1.3.3 release id %d ==" % OLD_RELEASE_ID, flush=True)
    r = s.delete(BASE + "/releases/%d" % OLD_RELEASE_ID,
                 params={"access_token": TOKEN}, timeout=120)
    print("DELETE", r.status_code, r.text[:300], flush=True)
    if r.status_code not in (200, 204):
        raise SystemExit("delete old release failed")

    print("== verify releases ==", flush=True)
    r = s.get(BASE + "/releases", params={"access_token": TOKEN}, timeout=120)
    print("GET", r.status_code, flush=True)
    for x in r.json():
        print(" ", x.get("id"), x.get("tag_name"), x.get("name"), flush=True)


if __name__ == "__main__":
    main()
