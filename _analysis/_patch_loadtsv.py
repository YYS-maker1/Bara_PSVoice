"""给问卷页面加「载入 TSV」：把之前导出的 scene_XXXX.tsv 灌回页面。

问卷（quiz3 / quiz4）把答案存在 `ans` 里：键是 `DATA.pc[i].no`，值是 `DATA.ps[?].n`
**本身**（注意是原始类型：本章页面的 n 是数字，如 1463/1464，不是 "A1" 字符串）。
导出时 `pc_no` 写成 `p.no + 1`，所以载入就是把这个映射反过来写回 `ans`。

⚠ 类型必须保留：导出/渲染里用的是 `DATA.ps.find(r => r.n === v)` 这种严格相等。
把数字存成字符串会让 find 全部失配（ps_rec / ps_vid / ps_text 变空）——踩过。

本脚本**幂等且可升级**：已打过的文件会把旧的载入代码整段换成本文件里的最新版本。

用法：
    python _analysis/_patch_loadtsv.py _analysis/quiz3 _analysis/quiz4
    python _analysis/_patch_loadtsv.py _analysis/quiz_full.py

注意：同一个模板在生成器 `quiz_full.py` 的 TPL 里也有一份，两处都要打，
否则以后重新生成页面会把按钮冲掉。
"""
import io
import os
import re
import sys

BTN_ANCHOR = '<button class="primary" onclick="exportTSV()">导出 TSV</button>'
BTN_NEW = (BTN_ANCHOR +
           '\n  <button onclick="pickTSV()" '
           'title="把之前导出的 scene_XXXX.tsv 灌回来">载入 TSV</button>')

JS_ANCHOR = "\nboot(); render(); prog();"
MARK = "/* ---- 载入之前导出的 TSV（把答案灌回来） ---"

JS_NEW = MARK + r"""-------------------------- */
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
  // 本章可用的 PS 编号：String(r.n) -> r.n。**保留 r.n 的原始类型**，
  // 因为导出和渲染都用 === 比 r.n；存成字符串会让 find 全部失配。
  const valid = {};
  DATA.ps.forEach(r => {
    if (r.n !== null && r.n !== undefined) valid[String(r.n)] = r.n;
  });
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
    const hitv = valid[v];
    if (hitv === undefined) { badNum++; continue; }
    set[p.no] = hitv; hit++;
  }

  if (chap && chap !== DATA.chapter &&
      !confirm("这份 TSV 是第 " + chap + " 章的答案，当前页面是 "
               + DATA.chapter + " 章。\n真的要灌进去吗？")) return;

  let msg = "文件：" + name + "\n\n有答案 " + hit + " 条\n空着 " + blank + " 条";
  if (badNum) msg += "\n编号在本章找不到（跳过）" + badNum + " 条";
  if (badRow) msg += "\n行号对不上（跳过）" + badRow + " 条";
  msg += "\n\n会覆盖当前页面的填写，继续吗？";
  if (!confirm(msg)) return;

  for (const k in set) { if (set[k] !== "") ans[k] = set[k]; else delete ans[k]; }
  save(); render(); prog();
  const info = document.getElementById("findinfo");
  if (info) info.textContent = "已载入 " + hit + " 条（" + name + "）";
}
"""

# 已经打过补丁时，用这段正则把旧的载入代码整段换掉（可升级）
_OLD = re.compile(re.escape(MARK) + r".*?(?=" + re.escape(JS_ANCHOR) + ")", re.S)


def patch_text(s):
    """-> (new_text, status)"""
    if s.count(JS_ANCHOR) != 1:
        return s, "js-anchor-count=%d" % s.count(JS_ANCHOR)
    if MARK in s:
        s2 = _OLD.sub(lambda m: JS_NEW, s, count=1)
        return s2, ("upgraded" if s2 != s else "skip")
    if BTN_ANCHOR not in s:
        return s, "no-button-anchor"
    s = s.replace(BTN_ANCHOR, BTN_NEW, 1)
    s = s.replace(JS_ANCHOR, "\n" + JS_NEW + JS_ANCHOR, 1)
    return s, "patched"


def patch_file(path):
    raw = open(path, "rb").read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    s = raw.decode("utf-8-sig")
    s2, status = patch_text(s)
    if s2 != s:
        out = s2.encode("utf-8")
        if bom:
            out = b"\xef\xbb\xbf" + out
        open(path, "wb").write(out)
    return status


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    total = {}
    for arg in sys.argv[1:]:
        if os.path.isdir(arg):
            for name in sorted(os.listdir(arg)):
                if not name.endswith(".html") or name == "index.html":
                    continue
                r = patch_file(os.path.join(arg, name))
                total[r] = total.get(r, 0) + 1
                if r.startswith(("no-", "js-anchor")):
                    print("  ! %s/%s -> %s" % (arg, name, r))
        elif arg.endswith(".py"):
            r = patch_file(arg)
            total[r] = total.get(r, 0) + 1
            print("  %s -> %s" % (arg, r))
        else:
            print("  ? 跳过 %s" % arg)
    print("结果：", ", ".join("%s=%d" % (k, v) for k, v in sorted(total.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
