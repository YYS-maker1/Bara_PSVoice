# -*- coding: utf-8 -*-
"""Add the versionless "最新版" link line to the old v1.4.1 release bodies."""
import json
import os
import subprocess
import sys

import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AN = r"D:\Cyc Rose\Bara_re\_analysis"
NOTE = (
    "> **最新版**：[GitHub Releases](https://github.com/YYS-maker1/Bara_PSVoice/releases) "
    "｜ [CNB Releases](https://cnb.cool/BAPATCH/ba-fi-ps-voice-patch/-/releases)\n\n---\n\n"
)
GH_REPO = "YYS-maker1/Bara_PSVoice"
TAG = "v1.4.1"


def gh(args):
    p = subprocess.run(["gh"] + args, capture_output=True)
    if p.returncode != 0:
        raise SystemExit(p.stderr.decode("utf-8", "replace"))
    return p.stdout.decode("utf-8")


# GitHub
raw = gh(["api", "repos/%s/releases/tags/%s" % (GH_REPO, TAG)])
d = json.loads(raw)
body = d.get("body") or ""
if not body.startswith(NOTE):
    nb = NOTE + body
    path = os.path.join(AN, "_release_new_github_v1.4.1_latestlink.md")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(nb)
    gh(["release", "edit", TAG, "-R", GH_REPO, "--notes-file", path])
    print("github v1.4.1 updated", flush=True)
else:
    print("github v1.4.1 already has note", flush=True)

# CNB
cred = subprocess.check_output(
    ["git", "credential", "fill"],
    input=b"protocol=https\nhost=cnb.cool\n\n").decode("utf-8", "replace")
token = ""
for line in cred.splitlines():
    if line.startswith("password="):
        token = line.split("=", 1)[1]
if not token:
    raise SystemExit("no CNB token")
base = "https://api.cnb.cool/BAPATCH/ba-fi-ps-voice-patch"
s = requests.Session()
s.trust_env = False
h = {"Authorization": "Bearer " + token, "Accept": "application/json",
     "Content-Type": "application/json"}
r = s.get(base + "/-/releases/tags/" + TAG, headers=h, timeout=60)
r.raise_for_status()
d = r.json()
rid = str(d["id"])
body = d.get("body") or ""
if body.startswith(NOTE):
    print("cnb v1.4.1 already has note", flush=True)
else:
    nb = NOTE + body
    with open(os.path.join(AN, "_release_new_cnb_v1.4.1_latestlink.md"),
              "w", encoding="utf-8", newline="\n") as f:
        f.write(nb)
    r = s.patch(base + "/-/releases/" + rid, headers=h,
                json={"body": nb}, timeout=120)
    print("cnb patch", r.status_code, r.text[:200], flush=True)
    r.raise_for_status()
print("DONE", flush=True)
