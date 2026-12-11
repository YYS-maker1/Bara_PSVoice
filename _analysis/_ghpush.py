"""_ghpush.py — 用 GitHub 的 **Git Data API** 把文件提交进仓库。

为什么不用 git push：这台机器上 `git ls-remote` 连 github.com:443 会被重置
（"Recv failure: Connection was reset"），但 `gh api`（api.github.com）是通的。

做法：读 blob → 建 tree（base_tree = 当前 main 的 tree）→ 建 commit（parent = main）
     → PATCH refs/heads/main。这样是**快进式追加**，不删远端已有的文件。

用法：
    python _analysis\\_ghpush.py <owner/repo> <branch> <message> <本地路径>...
    例：python _analysis\\_ghpush.py YYS-maker1/Bara_PSVoice main "v1.2.0-beta" README.md _jp/jpvoice.c
"""
import base64
import json
import os
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"


def gh(args, payload=None):
    """调 gh api；payload 走 --input 临时文件（避免命令行长度/引号问题）"""
    cmd = ["gh"] + args
    tmp = None
    if payload is not None:
        fd, tmp = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(payload, f, ensure_ascii=False)
        cmd += ["--input", tmp]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", cwd=ROOT)
    finally:
        if tmp:
            os.remove(tmp)
    if out.returncode != 0:
        raise SystemExit("gh 失败：%s\n%s\n%s" % (" ".join(cmd), out.stdout, out.stderr))
    return json.loads(out.stdout) if out.stdout.strip() else {}


def main():
    if len(sys.argv) < 5:
        print(__doc__)
        return 1
    repo, branch, msg = sys.argv[1], sys.argv[2], sys.argv[3]
    files = sys.argv[4:]

    ref = gh(["api", "repos/%s/git/ref/heads/%s" % (repo, branch)])
    head = ref["object"]["sha"]
    commit = gh(["api", "repos/%s/git/commits/%s" % (repo, head)])
    base_tree = commit["tree"]["sha"]
    print("当前 %s = %s（tree %s）" % (branch, head[:8], base_tree[:8]))

    entries = []
    for rel in files:
        p = os.path.join(ROOT, rel)
        if not os.path.isfile(p):
            raise SystemExit("找不到本地文件：%s" % rel)
        raw = open(p, "rb").read()
        blob = gh(["api", "repos/%s/git/blobs" % repo, "--method", "POST"],
                  {"content": base64.b64encode(raw).decode("ascii"), "encoding": "base64"})
        entries.append({"path": rel.replace(os.sep, "/"), "mode": "100644",
                        "type": "blob", "sha": blob["sha"]})
        print("  blob %-46s %8d B  %s" % (rel, len(raw), blob["sha"][:8]))

    tree = gh(["api", "repos/%s/git/trees" % repo, "--method", "POST"],
              {"base_tree": base_tree, "tree": entries})
    print("tree = %s" % tree["sha"][:8])

    nc = gh(["api", "repos/%s/git/commits" % repo, "--method", "POST"],
            {"message": msg, "tree": tree["sha"], "parents": [head]})
    print("commit = %s" % nc["sha"][:8])

    upd = gh(["api", "repos/%s/git/refs/heads/%s" % (repo, branch), "--method", "PATCH"],
             {"sha": nc["sha"]})
    print("refs/heads/%s -> %s" % (branch, upd["object"]["sha"][:8]))
    return 0


sys.exit(main())
