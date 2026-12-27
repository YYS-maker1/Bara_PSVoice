# -*- coding: utf-8 -*-
"""Move wrongly-captured PSP scene artifacts into rejects/ and remove them from the checkpoint."""
import argparse
import json
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import common as C

ap = argparse.ArgumentParser()
ap.add_argument("--run", default="0102_psp_test")
ap.add_argument("--keys", required=True, help="comma-separated keys like 6:17,6:32")
ap.add_argument("--tag", default="wrongpage")
args = ap.parse_args()
cp_path = os.path.join(C.STATE_DIR, "psp_checkpoint_%s.json" % args.run)
cp = C.load_json(cp_path, {"done": {}, "sessions": []})
run_dir = os.path.join(C.RUNS_DIR, args.run)
rej = os.path.join(C.BASE, "rejects", "%s_psp_badrun_%s" % (args.run, args.tag))
os.makedirs(rej, exist_ok=True)
for key in [x.strip() for x in args.keys.split(",") if x.strip()]:
    meta = cp.get("done", {}).pop(key, None)
    if meta:
        # run-dir artifacts named with key tag
        tagkey = key.replace(":", "_")
        for fn in os.listdir(run_dir):
            if ("_" + tagkey + "_") in fn.replace(":", "_") or fn.startswith("psp_" + tagkey + "_"):
                src = os.path.join(run_dir, fn)
                if os.path.isfile(src):
                    shutil.move(src, os.path.join(rej, fn))
        for p in (meta.get("audio_copy"), meta.get("audio")):
            if p and os.path.exists(p):
                try:
                    shutil.move(p, os.path.join(rej, os.path.basename(p)))
                except Exception:
                    pass
        adir = os.path.join(run_dir, "analysis")
        for fn in os.listdir(adir) if os.path.isdir(adir) else []:
            if fn.startswith(tagkey + "_"):
                shutil.move(os.path.join(adir, fn), os.path.join(rej, fn))
        with open(os.path.join(rej, "removed_%s.json" % tagkey), "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=1)
        print("removed", key)
    else:
        print("not in done", key)
cp.setdefault("failed", {}).pop(args.keys, None)
C.atomic_json(cp_path, cp)
print("wrote", cp_path, "done now", sorted(cp["done"], key=lambda k: int(k.split(":")[1])))
