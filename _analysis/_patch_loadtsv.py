"""给问卷页面加「载入 TSV」：把之前导出的 scene_XXXX.tsv 灌回页面。

问卷（quiz3 / quiz4）把答案存在 `ans` 里：键是 `DATA.pc[i].no`，值是 `"A1"` 这种
"场景字母 + 本场景编号"。导出时 `pc_no` 写成 `p.no + 1`，所以载入就是把这个映射
反过来写回 `ans`。

本脚本是**幂等**的：已经打过的文件直接跳过。

用法：
    python _analysis/_patch_loadtsv.py _analysis/quiz3 _analysis/quiz4

注意：同一份模板也存在于 `scene_quiz.py`（生成器），改完这里记得同步那里，
否则以后重新生成页面会把按钮冲掉。
"""
import io
import os
import sys

BTN_ANCHOR = '<button class="primary" onclick="exportTSV()">导出 TSV</button>'
BTN_NEW = (BTN_ANCHOR +
           '\n  <button onclick="pickTSV()" '
           'title="把之前导出的 scene_XXXX.tsv 灌回来">载入 TSV</button>')

JS_ANCHOR = "\nboot(); render(); prog();"

JS_NEW = r"""
/* ---- 载入之前导出的 TSV（把答案灌回来） ----------------------------- */
function pickTSV(){
  const el = document.createElement("input");
  el.type = "file";
  el.accept = ".tsv,.txt,text/tab-separated-values,text/plain";
  el.style.display = "none";
  el.onchange = () => { if (el.files && el.files[0]) loadTSV(el.files[0]); };
  document.body.appendChild(el);
  el.click();
}
function loadTSV(file){
  const fr = new FileReader();
  fr.onerror = () => alert("读不了这个文件：" + file.name);
  fr.onload = () => applyTSV(String(fr.result), file.name);
  fr.readAsText(file, "utf-8");
}
function applyTSV(text, name){
  const rows = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n")
                   .split("\n").filter(l => l.length);
  if (!rows.length) { alert("文件是空的：" + name); return; }
  const head = rows[0].split("\t").map(s => s.trim());
  const ix = {};
  head.forEach((h, i) => ix[h] = i);
  if (ix.pc_no === undefined || ix.ps_num === undefined) {
    alert("这个 TSV 不是问卷导出的格式。\n需要列 pc_no / ps_num，实际表头：\n"
          + head.join(" | "));
    return;
  }
  // pc_no 是 p.no + 1，按它反查 pc 行
  const byNo = {};
  DATA.pc.forEach(p => { byNo[p.no + 1] = p; });
  // 本章可用的 PS 编号（r.n，形如 "A1"）
  const valid = {};
  DATA.ps.forEach(r => { if (r.n) valid[r.n] = 1; });
  // 老数据兼容：纯数字补上场景字母（和 boot() 里的迁移规则一致）
  const tagOf = {};
  DATA.scenes.forEach(sc => {
    for (let k = sc.pc_at; k < sc.pc_end && k < DATA.pc.length; k++)
      tagOf[DATA.pc[k].no] = sc.tag || "";
  });

  const set = {};
  let hit = 0, blank = 0, badNum = 0, badRow = 0, chap = "";
  for (let i = 1; i < rows.length; i++) {
    const c = rows[i].split("\t");
    const no = parseInt(c[ix.pc_no], 10);
    let v = (c[ix.ps_num] || "").trim();
    if (ix.chapter !== undefined && !chap) chap = (c[ix.chapter] || "").trim();
    const p = byNo[no];
    if (!p || !p.mapped) { badRow++; continue; }
    if (!v) { set[p.no] = ""; blank++; continue; }
    if (/^\d+$/.test(v) && tagOf[p.no]) v = tagOf[p.no] + v;
    if (!valid[v]) { badNum++; continue; }
    set[p.no] = v; hit++;
  }

  if (chap && chap !== DATA.chapter &&
      !confirm("这份 TSV 是第 " + chap + " 章的答案，当前页面是 "
               + DATA.chapter + " 章。\n真的要灌进去吗？")) return;

  let msg = "文件：" + name + "\n\n有答案 " + hit + " 条\n空着 " + blank + " 条";
  if (badNum) msg += "\n编号在本章找不到（跳过）" + badNum + " 条";
  if (badRow) msg += "\n行号对不上（跳过）" + badRow + " 条";
  msg += "\n\n会覆盖当前页面的填写，继续吗？";
  if (!confirm(msg)) return;

  for (const k in set) { if (set[k]) ans[k] = set[k]; else delete ans[k]; }
  save(); render(); prog();
  const info = document.getElementById("findinfo");
  if (info) info.textContent = "已载入 " + hit + " 条（" + name + "）";
}
"""


def patch_file(path):
    raw = open(path, "rb").read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    s = raw.decode("utf-8-sig")
    if "function pickTSV" in s:
        return "skip"
    if BTN_ANCHOR not in s:
        return "no-button-anchor"
    if JS_ANCHOR not in s:
        return "no-js-anchor"
    s = s.replace(BTN_ANCHOR, BTN_NEW, 1)
    s = s.replace(JS_ANCHOR, "\n" + JS_NEW + JS_ANCHOR, 1)
    out = s.encode("utf-8")
    if bom:
        out = b"\xef\xbb\xbf" + out
    open(path, "wb").write(out)
    return "patched"


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    total = {}
    for d in sys.argv[1:]:
        for name in sorted(os.listdir(d)):
            if not name.endswith(".html") or name == "index.html":
                continue
            r = patch_file(os.path.join(d, name))
            total[r] = total.get(r, 0) + 1
            if r not in ("patched", "skip"):
                print("  ! %s/%s -> %s" % (d, name, r))
    print("结果：", ", ".join("%s=%d" % (k, v) for k, v in sorted(total.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
