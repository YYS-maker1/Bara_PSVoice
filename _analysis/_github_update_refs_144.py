# -*- coding: utf-8 -*-
import json
import subprocess
import sys

import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
REPO = "YYS-maker1/Bara_PSVoice"
BASE = "https://api.github.com/repos/" + REPO
TAG = "v1.4.4"
res = json.load(open(ROOT + r"\_analysis\_github_push_result_144.json", encoding="utf-8"))
COMMIT = res["api_commit"]
print("using gh commit", COMMIT)

token = subprocess.check_output(["gh", "auth", "token"]).decode().strip()
s = requests.Session()
s.trust_env = False
H = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
     "X-GitHub-Api-Version": "2022-11-28"}

r = s.get(BASE + "/git/ref/heads/master", headers=H, timeout=60)
print("master get", r.status_code, r.text[:300])
if r.status_code == 200:
    cur = r.json()
    if cur.get("object", {}).get("sha") != COMMIT:
        r = s.patch(BASE + "/git/refs/heads/master", headers=H,
                    json={"sha": COMMIT, "force": True}, timeout=120)
        print("master patch", r.status_code, r.text[:500])
        r.raise_for_status()
    else:
        print("master already at", COMMIT)

r = s.get(BASE + "/git/ref/tags/" + TAG, headers=H, timeout=60)
print("tag get", r.status_code, r.text[:300])
if r.status_code == 200:
    print("tag exists", r.json())
else:
    tagger_date = subprocess.check_output(
        ["git", "for-each-ref", "refs/tags/" + TAG, "--format=%(taggerdate:iso-strict)"],
        cwd=ROOT).decode().strip()
    tagger_name = subprocess.check_output(
        ["git", "for-each-ref", "refs/tags/" + TAG, "--format=%(taggername)"],
        cwd=ROOT).decode().strip()
    tagger_email = subprocess.check_output(
        ["git", "for-each-ref", "refs/tags/" + TAG, "--format=%(taggeremail)"],
        cwd=ROOT).decode().strip().strip("<>")
    msg = subprocess.check_output(
        ["git", "tag", "-l", "--format=%(contents)", TAG],
        cwd=ROOT).decode().strip()
    r = s.post(BASE + "/git/tags", headers=H, json={
        "tag": TAG, "message": msg, "object": COMMIT, "type": "commit",
        "tagger": {"name": tagger_name, "email": tagger_email,
                   "date": tagger_date},
    }, timeout=120)
    print("tag create", r.status_code, r.text[:500])
    r.raise_for_status()
    tag_obj = r.json()["sha"]
    r = s.post(BASE + "/git/refs", headers=H,
               json={"ref": "refs/tags/" + TAG, "sha": tag_obj}, timeout=120)
    print("ref create", r.status_code, r.text[:500])
    r.raise_for_status()

r = s.get(BASE + "/git/ref/tags/" + TAG, headers=H, timeout=60)
print("tag final", r.status_code, r.text[:400])
