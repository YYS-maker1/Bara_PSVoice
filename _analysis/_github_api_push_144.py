# -*- coding: utf-8 -*-
import base64
import json
import subprocess
import sys

import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
REPO = "YYS-maker1/Bara_PSVoice"
BASE = "https://api.github.com/repos/" + REPO
OLD_LOCAL = "72ca29cb0a73be09b78547a207f1ba30087fa925"
PARENT_GH = "44c9701cdac513a98637df6df19296ade31032d1"


def git(args, binary=False):
    p = subprocess.run(["git", "-c", "core.quotepath=false"] + args,
                       cwd=ROOT, capture_output=True)
    if p.returncode != 0:
        raise SystemExit(p.stderr.decode("utf-8", "replace"))
    return p.stdout if binary else p.stdout.decode("utf-8", "replace")


NEW = git(["rev-parse", "HEAD"]).strip()
MESSAGE = git(["show", "-s", "--format=%s", NEW]).strip()
AUTHOR_NAME = git(["show", "-s", "--format=%an", NEW]).strip()
AUTHOR_EMAIL = git(["show", "-s", "--format=%ae", NEW]).strip()
AUTHOR_DATE = git(["show", "-s", "--format=%aI", NEW]).strip()
TAG = "v1.4.4"

token = subprocess.check_output(["gh", "auth", "token"]).decode().strip()
s = requests.Session()
s.trust_env = False
H = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
     "X-GitHub-Api-Version": "2022-11-28"}

old_tree = git(["rev-parse", OLD_LOCAL + "^{tree}"]).strip()
new_tree = git(["rev-parse", NEW + "^{tree}"]).strip()
print("local old tree", old_tree)
print("local new tree", new_tree)
r = s.get(BASE + "/git/commits/" + PARENT_GH, headers=H, timeout=60)
r.raise_for_status()
gh_parent_tree = r.json()["tree"]["sha"]
print("gh parent", PARENT_GH, "tree", gh_parent_tree)
if gh_parent_tree != old_tree:
    print("WARNING: GH parent tree differs from local old tree")
if new_tree == old_tree:
    raise SystemExit("no tree changes")

raw = subprocess.check_output(["git", "-c", "core.quotepath=false", "diff",
                               "--name-only", "-z", OLD_LOCAL, NEW], cwd=ROOT)
paths = [p.decode("utf-8") for p in raw.split(b"\0") if p]
print("changed", len(paths))

tree_raw = subprocess.check_output(["git", "ls-tree", "-r", "-z", NEW], cwd=ROOT)
entries = {}
for rec in tree_raw.split(b"\0"):
    if not rec:
        continue
    meta, path = rec.split(b"\t", 1)
    mode, typ, sha = meta.decode().split()
    entries[path.decode("utf-8")] = (mode, typ, sha)
print("local tree entries", len(entries))

uploads = []
for path in paths:
    mode, typ, sha = entries[path]
    if typ != "blob":
        raise SystemExit("not a blob: " + path)
    blob = subprocess.check_output(["git", "cat-file", "blob", sha], cwd=ROOT)
    b64 = base64.b64encode(blob).decode("ascii")
    r = s.post(BASE + "/git/blobs", headers=H,
               json={"content": b64, "encoding": "base64"}, timeout=180)
    if r.status_code not in (200, 201):
        print("BLOB FAIL", path, r.status_code, r.text[:500])
        sys.exit(1)
    uploads.append({"path": path, "mode": mode, "type": "blob",
                    "sha": r.json()["sha"]})
    print("blob", path, len(blob), r.json()["sha"], flush=True)

r = s.post(BASE + "/git/trees", headers=H,
           json={"base_tree": gh_parent_tree, "tree": uploads}, timeout=180)
if r.status_code not in (200, 201):
    print("TREE FAIL", r.status_code, r.text[:1000])
    sys.exit(2)
t = r.json()
print("api tree", t["sha"], "local tree", new_tree, "match", t["sha"] == new_tree)
if t["sha"] != new_tree:
    print("TREE MISMATCH - stopping before commit")
    sys.exit(3)

AUTHOR = {"name": AUTHOR_NAME, "email": AUTHOR_EMAIL, "date": AUTHOR_DATE}
payload = {"message": MESSAGE, "tree": t["sha"], "parents": [PARENT_GH],
           "author": AUTHOR, "committer": AUTHOR}
r = s.post(BASE + "/git/commits", headers=H, json=payload, timeout=120)
print("commit", r.status_code, r.text[:1000])
if r.status_code not in (200, 201):
    sys.exit(4)
c = r.json()
print("api commit", c.get("sha"), "local", NEW, "match", c.get("sha") == NEW)
print("author", c.get("author"))
print("committer", c.get("committer"))
out = {"tag": TAG, "local_commit": NEW, "api_commit": c.get("sha"),
       "tree": t["sha"], "parent_gh": PARENT_GH,
       "message": MESSAGE, "author": AUTHOR}
json.dump(out, open(ROOT + r"\_analysis\_github_push_result_144.json", "w",
                    encoding="utf-8"), ensure_ascii=False, indent=2)
print("wrote result JSON")
