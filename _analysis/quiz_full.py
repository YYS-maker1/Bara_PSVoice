"""quiz_full.py — 按「章」出完整剧本问卷：左右两栏都是**整章全文**，不再截窗口。

为什么改：窗口切分只要偏一点，两边就都不全、还会错位。现在把整章 PS 记录和整章 PC 单元
全部写进 HTML，场景只在两栏里插分隔行 + 高亮，用户能自己上下翻着找。

- 左栏：PS 全章记录（rec 顺序不一定是剧情顺序，所以按"匹配到 PC 的落点"重排，尽量和右栏对齐；
  匹配不到的按前后已锚记录插值落点）。只有真有语音的行编号（章内连续编号）。
- 右栏：PC 全章单元（台词/心理/叙述），**PC 还没配音的台词/心理**才有输入框；已有语音标绿。
- 分隔行：每个场景一行，写 `PC01 嫌悪感壱｜要＆あずさ｜PS 嫌悪感・壱 (rec 2812)`。

输出 _analysis/quiz3/<章>.html + index.html
用法: python _analysis/quiz_full.py             # 全部
      python _analysis/quiz_full.py 0103        # 只出这一章
"""
import collections
import difflib
import html as htmllib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quiz_build as qb

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
A = qb.A
OUT = os.path.join(A, "quiz3")


def best_hits(ch, units, tab):
    """给本章每条 PS 记录算一个"最像的 PC 单元"，返回 {rec: (pc_no, ratio)}。"""
    m = qb.Matcher(units)
    out = {}
    for rec, vid, text in tab.get(ch, []):
        sp, body, kind = qb.ps_info(text)
        k = qb.norm(body)
        if len(k) < 6:
            continue
        best = None
        for n, ratio in m.find(k, topk=8):
            u = units[n]
            s = ratio
            if sp and u["speaker"]:
                s = s + 0.12 if sp == u["speaker"] else s * 0.6
            if u["kind"] != kind:
                s *= 0.8
            if best is None or s > best[0]:
                best = (s, n, ratio)
        if best and best[2] >= 0.62:
            out[rec] = (best[1], best[2])
    return out


def build_chapter(ch, units, tab, scenes_meta, mapkeys):
    hits = best_hits(ch, units, tab)
    rows = []
    for rec, vid, text in tab.get(ch, []):
        sp, body, kind = qb.ps_info(text)
        if not body:
            continue
        if re.match(r"^[a-z]{2,4}[0-9]{3,}[a-z]?$", body.strip()):
            continue          # 事件 ID / 内部标记，不是台词
        if re.match(r"^bg[\u3040-\u30ff\u4e00-\u9fff_A-Za-z0-9]+$", body):
            continue        # 背景切换指令，不是台词
        rows.append({"rec": rec, "vid": vid, "spk": sp, "text": body, "kind": kind})
    rows.sort(key=lambda r: r["rec"])
    # 落点：命中用 PC 单元号；没命中的在前后命中之间按序号插值
    idx = [i for i, r in enumerate(rows) if r["rec"] in hits]
    rank = [None] * len(rows)
    for i, r in enumerate(rows):
        if r["rec"] in hits:
            rank[i] = hits[r["rec"]][0]
    if idx:
        for i in range(len(rows)):
            if rank[i] is not None:
                continue
            prev = [j for j in idx if j < i]
            nxt = [j for j in idx if j > i]
            if prev and nxt:
                a, b = prev[-1], nxt[0]
                t = (i - a) / (b - a)
                rank[i] = rank[a] + (rank[b] - rank[a]) * t
            elif prev:
                rank[i] = rank[prev[-1]] + (i - prev[-1]) * 0.6
            else:
                rank[i] = rank[nxt[0]] - (nxt[0] - i) * 0.6
    else:
        rank = list(range(len(rows)))
    # 左栏保持 PS 自己的顺序：按 rec（记录号）排，不做任何重排
    order = sorted(range(len(rows)), key=lambda i: rows[i]["rec"])
    ps = [rows[i] for i in order]
    num = 0
    for r in ps:
        if r["vid"] and not r["vid"].startswith("!"):
            num += 1
            r["n"] = num
        else:
            r["n"] = None
    pos = {id(r): i for i, r in enumerate(ps)}
    vid2n = {r["vid"]: r["n"] for r in ps if r["n"] and r["vid"]}

    # 预填第一遍：全章范围内"文本完全相同"的配对（这一遍是文本验证过的，最可靠）。
    # 同一文本出现多次时（「え？」这种），用左右邻居的位置估一个期望值，挑最近的。
    pre = {}
    bykey = collections.defaultdict(list)
    for r in ps:
        if r["n"]:
            bykey[qb.norm(r["text"])].append(r["n"])
    taken_n = set()
    dups = []
    for u in units:
        if u["kind"] not in ("line", "psych") or not u["key"]:
            continue
        nums = bykey.get(u["key"], ())
        if len(nums) == 1:
            pre[str(u["no"])] = [nums[0], 1.0]
            taken_n.add(nums[0])
        elif len(nums) > 1:
            dups.append(u)
    for u in dups:
        nums = [n for n in bykey[u["key"]] if n not in taken_n]
        if not nums:
            continue
        left = [v[0] for k, v in pre.items() if int(k) < u["no"]]
        right = [v[0] for k, v in pre.items() if int(k) > u["no"]]
        lo = max(left) if left else 0
        hi = min(right) if right else 10 ** 9
        inside = [n for n in nums if lo < n < hi]
        if not inside:
            continue                      # 都在邻居之外 → 不硬填
        pick = min(inside, key=lambda n: abs(n - (lo + hi) // 2))
        pre[str(u["no"])] = [pick, 1.0]
        taken_n.add(pick)

    nat = qb.native_map(ch, units, tab)
    mapdict = {}
    for line in open(os.path.join(qb.ROOT, "JPVoice.map"), encoding="utf-8"):
        q = line.rstrip("\n").split("\t")
        if len(q) >= 5 and q[0]:
            mapdict[q[0]] = q[1]
    pc = []
    for u in units:
        nid = nat.get(u["no"])
        mp = mapdict.get(u["key"])
        state = "native" if nid else ("map" if mp else "todo")
        pc.append({"no": u["no"], "spk": u["speaker"] or "", "text": u["text"],
                   "kind": u["kind"], "state": state, "nvid": nid or "", "mps": mp or "",
                   "native": state == "native", "voiced": state != "todo",
                   "mapped": u["kind"] in ("line", "psych") and state != "native",
                   "key": u["key"]})

    # 场景分隔：PS 侧取该场景记录在左栏里的位置，PC 侧取它的匹配窗口起点
    scenes = []
    for meta in scenes_meta:
        rec = meta["rec"]
        mn = meta.get("ps_recs") or []
        ps_at = None
        cand = [pos[id(r)] for r in ps if r["rec"] in set(mn)]
        if cand:
            ps_at = min(cand)
        pc_at = meta.get("window", (None, None))[0]
        if pc_at is None:
            pc_at = min((hits[r][0] for r in mn if r in hits), default=0)
        scenes.append({"title": "PC%02d %s" % (meta["pc_index"], meta["pc_title"]),
                       "pair": meta["pair"], "ps_title": meta.get("ps_title", ""),
                       "rec": rec, "ps_at": ps_at, "pc_at": pc_at,
                       "recs": set(mn)})
    scenes.sort(key=lambda s: (s["ps_at"] if s["ps_at"] is not None else 10 ** 9, s["rec"]))
    for s in scenes:
        own = [pos[id(r)] for r in ps if r["rec"] in s["recs"]]
        s["ps_end"] = (max(own) + 1) if own else None
        if s["ps_at"] is None or s["ps_end"] is None:
            s["ps_at"] = s["ps_end"] = None
    scenes.sort(key=lambda s: (s["pc_at"], s["rec"]))
    for i, s in enumerate(scenes):
        s["pc_end"] = scenes[i + 1]["pc_at"] if i + 1 < len(scenes) else len(units)
    # 补丁里已经配过、但第一遍没配上的：按 map 里的 ID 反查编号，
    # 只有落在左右邻居之间才补（不破坏顺序），否则留空。
    seq = sorted((int(k), v[0]) for k, v in pre.items())
    for u in units:
        key = str(u["no"])
        if key in pre:
            continue
        mp = mapdict.get(u["key"])
        if not (mp and mp in vid2n):
            continue
        n = vid2n[mp]
        i = sum(1 for pcn, _ in seq if pcn < u["no"])
        lo = seq[i - 1][1] if i > 0 else 0
        hi = seq[i][1] if i < len(seq) else 10 ** 9
        if lo < n < hi:
            pre[key] = [n, 1.0]
            seq.insert(i, (u["no"], n))
    # 补"单空"：左右都配好了、中间只空出几行，而 PS 编号也正好空出同样几个，
    # 且文本对得上（≥0.8）→ 直接按顺序填上（1453/1455 之间补 1454 就是这种）。
    num2key = {r["n"]: qb.norm(r["text"]) for r in ps if r["n"]}
    for _ in range(4):
        seq = sorted((int(k), v[0]) for k, v in pre.items())
        used = {n for _, n in seq}
        filled = 0
        for i in range(len(seq) - 1):
            a, na = seq[i]
            b, nb = seq[i + 1]
            if nb - na < 2 or nb - na > 6:
                continue
            holes = [x for x in range(a + 1, b)
                     if str(x) not in pre and units[x]["kind"] in ("line", "psych")]
            free = [n for n in range(na + 1, nb) if n not in used]
            if not holes or not free:
                continue
            ptr = 0
            took = []
            for h in holes:
                k1 = units[h]["key"]
                if not k1:
                    continue
                best = None
                for j in range(ptr, len(free)):
                    k2 = num2key.get(free[j], "")
                    if not k2:
                        continue
                    if k1 == k2 or k1 in k2 or k2 in k1:
                        best = j
                        break
                    if difflib.SequenceMatcher(None, k1, k2).ratio() >= 0.8:
                        best = j
                        break
                if best is None:
                    continue
                took.append((h, free[best]))
                ptr = best + 1
            for h, n in took:
                pre[str(h)] = [n, 0.95]
                used.add(n)
                filled += 1
        if not filled:
            break
    for e in pc:
        e.pop("key", None)
    for s in scenes:
        s.pop("recs", None)
    return {"chapter": ch, "ps": ps, "pc": pc, "scenes": scenes, "pre": pre}


TPL = r"""<!doctype html><html lang="zh"><head><meta charset="utf-8">
<title>__TITLE__ — 完整剧本台词配对</title>
<style>
 body{font:13.5px/1.55 system-ui,"Microsoft YaHei",sans-serif;margin:0;background:#eef1f5;color:#1d2129}
 header{position:sticky;top:0;background:#fff;border-bottom:1px solid #ccd3dc;padding:7px 14px;z-index:30;box-shadow:0 1px 4px rgba(0,0,0,.06)}
 h1{font-size:15px;margin:0 0 5px;font-weight:700}
 .bar{display:flex;gap:8px;align-items:center;flex-wrap:wrap;font-size:13px}
 button{padding:5px 11px;border:1px solid #9aa4b1;background:#fff;border-radius:6px;cursor:pointer;font-size:13px}
 button:hover{background:#f2f5f9}
 button.primary{background:#2563eb;color:#fff;border-color:#2563eb}
 select{font-size:13px;padding:4px;border:1px solid #9aa4b1;border-radius:6px;max-width:360px}
 .prog{font-variant-numeric:tabular-nums;color:#39424e}
 .cols{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.12fr);gap:0}
 .col{overflow:auto;height:calc(100vh - 92px);background:#fff}
 .col.left{border-right:2px solid #c9d2dd}
 table{width:100%;border-collapse:collapse;font-size:13px;table-layout:fixed}
 th{position:sticky;top:0;background:#f3f5f9;border-bottom:1px solid #d3dae3;padding:5px 6px;text-align:left;z-index:5;font-weight:600}
 td{border-bottom:1px solid #f0f2f5;padding:3px 6px;vertical-align:top}
 .txt{white-space:pre-wrap;word-break:break-word}
 .num{display:inline-block;min-width:26px;text-align:center;font-weight:700;color:#fff;background:#2563eb;border-radius:5px;padding:0 4px;font-variant-numeric:tabular-nums;font-size:12px}
 .num.off{background:transparent;color:#c2c9d2}
 .spk{color:#0f766e;font-weight:600;margin-right:3px}
 input{width:62px;padding:2px 3px;border:1px solid #b8c0cc;border-radius:5px;font-size:13px;text-align:center;font-variant-numeric:tabular-nums}
 input.ok{background:#dcfce7;border-color:#4ade80}
 input.weak{background:#fef9c3;border-color:#facc15}
 .sc{font-size:11px;color:#8a949f}
 tr.narr td{color:#9aa4ae;background:#fcfcfd}
 tr.narr .txt{font-size:12.5px}
 tr.nativo td{color:#5b7a5b;background:#f2faf2}
 tr.nativo .spk{color:#6f8f6f}
 tr.maprow td{background:#fffbeb}
 /* 编号断档：这一行填的号 ≠「上一处算过的号 + 1」（中间漏了号）→ 水蓝色。
    不能盖过柠檬黄：tr.pshl / tr.pcsel 带 !important，优先级比这里高，所以黄还在。
    原生语音行也"占用"一个号，会被当成参考点（否则每个原生行都会误报一次）。 */
 tr.skipnum td{background:#b2ebf2}
 input.mapped{background:#fef3c7;border-color:#f59e0b}
 input.xs{background:#ede9fe;border-color:#8b5cf6;color:#5b21b6;font-weight:700}
 input.flash{background:#bbf7d0 !important;border-color:#16a34a !important}
 tr.fillable{cursor:pointer}
 tr.fillable:hover td{background:#f0f7ff}
 .num.pick{cursor:pointer}
 .num.pick:hover{background:#1d4ed8;transform:scale(1.12)}
 tr.hit td{box-shadow:inset 0 0 0 2px #f59e0b}
 tr.pshl td, tr.pcsel td{background:#fff59d !important}
 .mini{font-size:11px;padding:0 6px;border-radius:10px;border:1px solid #93b4f8;background:#fff;color:#1e40af;cursor:pointer;font-weight:400}
 .mini:hover{background:#e8eefc}
 .vf{font-size:11px;color:#4d7c4d;background:#eef7ee;border:1px solid #cfe3cf;border-radius:8px;padding:0 5px}
 tr.div td{background:#e8eefc;border-top:2px solid #93b4f8;border-bottom:2px solid #93b4f8;font-weight:700;color:#1e40af;position:relative;scroll-margin-top:60px}
 tr.div small{font-weight:400;color:#3b5bab}
 tr.div.cur td{background:#fde68a;border-color:#f59e0b;color:#7c4a03}
 .tagbadge{background:#1e40af;color:#fff;border-radius:8px;padding:0 7px;font-size:11px}
 .foot{padding:5px 14px;color:#57606a;font-size:12px;background:#fff;border-top:1px solid #dde3ea}
 .kbd{font-family:ui-monospace,Consolas,monospace;background:#eceff3;border-radius:3px;padding:0 3px}
</style></head><body>
<header>
 <h1>__TITLE__ — 完整剧本台词配对（左 PS / 右 PC 全是整章全文）</h1>
 <div class="bar">
  <select id="sel" onchange="jump(this.value)"></select>
  <button onclick="jumpNext(-1)">← 上一场景</button>
  <button onclick="jumpNext(1)">下一场景 →</button>
  <span class="prog" id="prog"></span>
  <button class="primary" onclick="exportTSV()">导出 TSV</button>
  <button onclick="pickTSV()" title="把之前导出的 scene_XXXX.tsv 灌回来">载入 TSV</button>
  <button onclick="resetPre()">恢复预填</button>
 <button onclick="jumpSkip(-1)" title="从当前页面位置往「上」找最近的断档（水蓝行）">▲ 断档</button>
 <button onclick="jumpSkip(1)" title="从当前页面位置往「下」找最近的断档（水蓝行）">▼ 断档</button>
 <button onclick="var n=applyAutoFill(1); if(!n) alert('没有可自动补齐的（只差 2 且文本对得上的空格）');">自动补齐（差2）</button>
  <button onclick="clearAll()">清空</button>
  <input id="find" type="text" placeholder="查 PS 台词…（输入即跳，Enter＝下一处）"
         style="width:230px;height:24px;padding:2px 6px;border:1px solid #9aa4b1;border-radius:6px;text-align:left;font-size:13px"
         oninput="doFind(0)" onkeydown="if(event.key==='Enter'){event.preventDefault();doFind(1)}">
  <span id="findinfo" class="prog"></span>
  <label style="font-size:12px;color:#555"><input type="checkbox" id="onlyTodo" onchange="toggleOnly()" style="width:auto">只看没填的</label>
 </div>
</header>
<div class="cols">
 <div class="col left"><table><colgroup><col style="width:42px"><col></colgroup>
  <thead><tr><th>#</th><th>PS 剧本（编号=有语音）</th></tr></thead><tbody id="tb-ps"></tbody></table></div>
 <div class="col right"><table><colgroup><col style="width:46px"><col><col style="width:90px"></colgroup>
  <thead><tr><th>行</th><th>PC 剧本</th><th>对应 PS 编号</th></tr></thead><tbody id="tb-pc"></tbody></table></div>
</div>
<div class="foot">左栏编号带场景字母（A1、B2…）；右栏填编号时可只填数字（=本场景），也可填别的字母去引用**其它场景**的语音（会变成紫色）。
 灰色=旁白，绿=PC 原生有语音，黄框=补丁已配待你核对，白框=待填，<b>水蓝=编号断档</b>（这行填的号不是上一处+1）。<b>双击场景标题</b>左右同步跳转；<span class="kbd">Alt+↑/↓</span> 换场景。</div>
<script>
const DATA = __DATA__;
const KEY = "quiz3:" + DATA.chapter;
let ans = {};
try { ans = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch(e){ ans = {}; }
let curScene = -1;
let PSROWS = [];
let findHits = [], findIdx = -1, findQ = "";
const PS_DIV = {}, PC_DIV = {};
DATA.scenes.forEach((s, i) => {
  if (s.ps_at !== null && s.ps_at !== undefined) PS_DIV[s.ps_at] = i;
  PC_DIV[s.pc_at] = i;
});

function esc(s){ return String(s).replace(/[&<>]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;"}[c])); }
function save(){ localStorage.setItem(KEY, JSON.stringify(ans)); prog(); }
function boot(){
  const pre = DATA.pre || {};
  for (const k in pre) if (!(k in ans)) ans[k] = pre[k][0];
  // 老数据迁移：以前存的是纯数字（本场景 1..n），补上场景字母
  const tagOf = {};
  DATA.scenes.forEach(sc => {
    for (let k = sc.pc_at; k < sc.pc_end && k < DATA.pc.length; k++) tagOf[DATA.pc[k].no] = sc.tag || "";
  });
  for (const k in ans) {
    const v = String(ans[k]).trim();
    if (/^\d+$/.test(v) && tagOf[k]) ans[k] = tagOf[k] + v;
  }
  localStorage.setItem(KEY, JSON.stringify(ans));
}
/* "编号断档"判定（纯函数，方便离线测）：
   按 PC 行顺序走，记住"上一处算过的号"（填过的格子，或者原生语音行占用的号），
   当前这行填了号、且和它不连续（≠ 上一个 +1）→ 收进结果。
   场景切换、或号的场景字母变了，就重新开始比。 */
function vidNumMap(){
  const m = {};
  (DATA.ps || []).forEach(r => { if (r.n && r.vid && !(r.vid in m)) m[r.vid] = r.n; });
  return m;
}
function skipRows(pc, ans, pcDiv, scenes, ps){
  const vidNum = {};
  (ps || []).forEach(r => { if (r.n && r.vid && !(r.vid in vidNum)) vidNum[r.vid] = r.n; });
  const out = new Set();
  let prev = null, ptag = null;
  for (let i = 0; i < pc.length; i++){
    const p = pc[i];
    /* 注意：**不**在场景分隔处重置 —— PS 编号是跨场景连续的
       （0102 第 336 行 1344 → 第 342 行 1346，中间隔着一个场景标题，确实漏了 1345）。 */
    if (p.kind === "nar") continue;
    const v = ans[p.no];
    if (v !== undefined && v !== ""){
      const m = String(v).match(/^([A-Z]?)(\d+)$/);
      if (!m){ prev = null; ptag = null; continue; }
      const tag = m[1] || "", num = parseInt(m[2], 10);   /* 只填数字 = 本章全局编号，不带场景字母 */
      if (prev !== null && tag === ptag){
        /* 只要不是"上一个 +1"就标：漏号(+2..)、倒退(负数)、大跳都算非连续。
           （0102 第 162 行 1462 → 1392 这种"脚本切换重新起号"也会被标，
             用户明确要"不连续就标"，所以不特判。） */
        if (num !== prev + 1) out.add(p.no);
      }
      prev = num; ptag = tag;
      continue;
    }
    /* 没填：原生语音行占用了一个号，也要算进"上一处" */
    if (p.state === "native" && p.nvid && (p.nvid in vidNum)){
      prev = vidNum[p.nvid]; ptag = "";
    }
  }
  return out;
}
function markSkip(){
  const bad = skipRows(DATA.pc, ans, PC_DIV, DATA.scenes, DATA.ps);
  DATA.pc.forEach(p => {
    const row = document.getElementById("pc-" + p.no);
    if (!row) return;
    if (bad.has(p.no)) row.classList.add("skipnum");
    else row.classList.remove("skipnum");
  });
}
/* ---- 自动补齐"只差 2"的空格 ---------------------------------------------------
   场景：上一格填 855、下一格填 857，中间只隔着一句台词没填（856）。
   做法：把中间那句的正文和"PS 编号 856 那句"比一下，够像才补 856。
   比对前先归一化（去空白、去标点），相似度 ≥0.9 才算"对得上"。 */
const NORM_PUNCT = "「」『』（）()…―—－-〜~!！?？、。,.・:：♪☆★";
function normTxt(s){
  return Array.from(String(s || "").replace(/[\s\u3000]/g, ""))
    .filter(c => NORM_PUNCT.indexOf(c) < 0).join("");
}
function simTxt(a, b){
  if (!a || !b) return 0;
  if (a === b) return 1;
  if (a.length > b.length) { const t = a; a = b; b = t; }
  if (b.indexOf(a) >= 0 && a.length >= Math.max(4, b.length * 0.6)) return 0.95;
  const n = a.length, m = b.length;
  let prev = new Array(m + 1).fill(0);
  for (let i = 1; i <= n; i++){
    const cur = new Array(m + 1).fill(0);
    for (let j = 1; j <= m; j++)
      cur[j] = a[i-1] === b[j-1] ? prev[j-1] + 1 : Math.max(prev[j], cur[j-1]);
    prev = cur;
  }
  return prev[m] / Math.max(n, m);
}
/* 纯标点行（「？」「…………」「！？」）归一化后是空串，不能按"空==空"判等 ——
   那样「？」和「…………」会被当成一样。这类改成比**原文**（只去空白）。 */
function textScore(a, b){
  const na = normTxt(a), nb = normTxt(b);
  if (!na && !nb){
    const ra = String(a || "").replace(/[\s\u3000]/g, "");
    const rb = String(b || "").replace(/[\s\u3000]/g, "");
    return ra === rb ? 1 : 0;
  }
  if (!na || !nb) return 0;
  return simTxt(na, nb);
}
function findGapFills(){
  const VNUM = vidNumMap();
  const byNum = {};
  (DATA.ps || []).forEach(r => { if (r.n && r.vid && !(r.n in byNum)) byNum[r.n] = r.text; });
  const used = {};
  DATA.pc.forEach(p => {
    const m = String(ans[p.no] === undefined ? "" : ans[p.no]).match(/^([A-Z]?)(\d+)$/);
    if (m) used[m[1] + parseInt(m[2], 10)] = 1;
  });
  const fills = [];
  let prev = null, ptag = null, between = [];
  for (let i = 0; i < DATA.pc.length; i++){
    const p = DATA.pc[i];
    if (p.kind === "nar") continue;
    const v = ans[p.no];
    if (v !== undefined && v !== ""){
      const m = String(v).match(/^([A-Z]?)(\d+)$/);
      if (!m){ prev = null; ptag = null; between = []; continue; }
      const tag = m[1] || "", num = parseInt(m[2], 10);
      if (prev !== null && tag === ptag && num > prev && between.length){
        /* 这段里"缺的编号" = prev+1 … num-1。中间那几条空行**按文本认领编号**，
           不要求"条数正好相等" —— 中间常夹着没有编号的引文/台词
           （0102 的『匂イモ味モ、暑サ寒サモナイ』就是这样，它把"等长"条件撑破了）。 */
        let j = 0;
        for (let want = prev + 1; want < num && want <= prev + 20; want++){
          if (used[tag + want]) continue;
          const psTxt = byNum[want];
          if (!psTxt) continue;
          for (let r = j; r < between.length; r++){
            const mid = between[r];
            if (!mid.mapped || mid.state === "native") continue;
            if (textScore(mid.text, psTxt) >= 0.9){
              fills.push([mid.no, want, 1.0]);
              j = r + 1;
              break;
            }
          }
        }
      }
      prev = num; ptag = tag; between = [];
      continue;
    }
    if (p.state === "native" && p.nvid && (p.nvid in VNUM)){ prev = VNUM[p.nvid]; ptag = ""; between = []; continue; }

    between.push(p);
  }
  return fills;
}
/* 只有一个"上一格"锚点的情况（下面没有可用的下一个号，或者下一个号是倒退的另一段）：
   上一个已填 N、这一行紧跟着就空着，且它是"这段里第一条没填的台词行"。
   这时候光看编号 N+1 的文本还不够，再加一道**上下文**确认：
   这一行后面紧跟的旁白，要和 PS 里"编号 N+1 那行之后"的旁白对得上（PS 那边旁白也在表里，
   只是没有编号）。两道都对上才补。 */
function findContextFills(){
  const ps = DATA.ps || [];
  const VNUM = vidNumMap();
  const idxOfN = {};
  ps.forEach((r, i) => { if (r.n && !(r.n in idxOfN)) idxOfN[r.n] = i; });
  const used = {};
  DATA.pc.forEach(p => {
    const v = ans[p.no];
    const m = String(v === undefined ? "" : v).match(/^([A-Z]?)([0-9]+)$/);
    if (m) used[m[1] + parseInt(m[2], 10)] = 1;
  });
  const fills = [];
  let prev = null, ptag = null, cand = 0;
  for (let i = 0; i < DATA.pc.length; i++){
    const p = DATA.pc[i];
    if (p.kind === "nar") continue;
    const v = ans[p.no];
    if (v !== undefined && v !== ""){
      const m = String(v).match(/^([A-Z]?)([0-9]+)$/);
      if (!m){ prev = null; ptag = null; cand = 0; continue; }
      prev = parseInt(m[2], 10); ptag = m[1] || ""; cand = 0;
      continue;
    }
    if (p.state === "native" && p.nvid && (p.nvid in VNUM)){
      prev = VNUM[p.nvid]; ptag = ""; cand = 0; continue;
    }
    /* 只有"紧跟着上一个已填号的第一条空行"才试，避免连排空格乱猜 */
    if (prev !== null && cand === 0 && p.mapped && p.state !== "native" && !used[ptag + (prev + 1)]){
      const want = prev + 1, pi = idxOfN[want];
      if (pi !== undefined && ps[pi].text && textScore(p.text, ps[pi].text) >= 0.9){
        /* 上下文：这条后面的旁白要和 PS 里 want 之后的旁白对得上 */
        let narr = null;
        for (let k = i + 1; k < DATA.pc.length && k <= i + 4; k++){
          if (DATA.pc[k].kind === "nar" && DATA.pc[k].text){ narr = DATA.pc[k]; break; }
        }
        if (narr){
          for (let q = pi + 1; q < ps.length && q <= pi + 8; q++){
            if (!ps[q].text) continue;
            if (textScore(narr.text, ps[q].text) >= 0.9){
              fills.push([p.no, want, 1.0]);
              break;
            }
          }
        }
      }
    }
    cand++;
  }
  return fills;
}
/* 跳到上一个 / 下一个"断档（水蓝）"行。
   基准是**当前页面位置**（PC 那一列的滚动框垂直中线）：▼ 往中线**下方**找最近的一个，
   ▲ 往中线**上方**找最近的一个 —— 所以连点会顺着往下/往上走，手动滚到哪儿就从哪儿接着找。
   到两端就绕回另一端；落地那一行会闪一下橙框。 */
let lastSkipNo = -1;
function _rectOf(el){
  if (!el || typeof el.getBoundingClientRect !== "function") return null;
  try { return el.getBoundingClientRect(); } catch(e){ return null; }
}
function _scrollBox(el){
  if (el && typeof el.closest === "function"){
    try { return el.closest(".col"); } catch(e){}
  }
  return null;
}
function jumpSkip(dir){
  const bad = Array.from(skipRows(DATA.pc, ans, PC_DIV, DATA.scenes, DATA.ps)).sort((a, b) => a - b);
  if (!bad.length){
    const inf0 = document.getElementById("findinfo");
    if (inf0) inf0.textContent = "没有断档（水蓝）行";
    return;
  }
  /* 当前位置：PC 列滚动框的垂直中线（拿不到就退回"上次跳到的行"） */
  const box = _scrollBox(document.getElementById("pc-" + bad[0]));
  const br = _rectOf(box);
  const mid = br ? (br.top + br.height / 2)
                 : (window.innerHeight || 800) / 2;
  const pos = bad.map(n => {
    const r = _rectOf(document.getElementById("pc-" + n));
    return {n: n, top: r ? r.top : null, bot: r ? r.bottom : null};
  });
  const hasRect = pos.some(o => o.top !== null);
  let pick;
  if (hasRect){
    if (dir > 0){
      const below = pos.filter(o => o.top !== null && o.top > mid);
      pick = below.length ? below[0].n : undefined;
    } else {
      const above = pos.filter(o => o.bot !== null && o.bot < mid);
      pick = above.length ? above[above.length - 1].n : undefined;
    }
  } else if (dir > 0){                                  /* 打桩环境/取不到布局时的老逻辑 */
    pick = bad.find(n => n > lastSkipNo);
  } else {
    const less = bad.filter(n => n < lastSkipNo);
    pick = less.length ? less[less.length - 1] : undefined;
  }
  /* 这个方向没有了就停在这儿，**不绕回另一端**（用户要求：上下不循环） */
  if (pick === undefined){
    const inf1 = document.getElementById("findinfo");
    if (inf1) inf1.textContent = (dir > 0 ? "下面没有断档了" : "上面没有断档了")
                                 + "（共 " + bad.length + " 处）";
    return;
  }
  lastSkipNo = pick;
  const el = document.getElementById("pc-" + pick);
  if (el){
    el.scrollIntoView({ block: "center" });
    el.classList.add("hit");
    setTimeout(() => el.classList.remove("hit"), 1500);
  }
  const info = document.getElementById("findinfo");
  if (info) info.textContent = "断档 " + (bad.indexOf(pick) + 1) + " / " + bad.length + "（行 " + (pick + 1) + "）";
}
function commitFills(fills){  fills.forEach(([no, num]) => {
    ans[no] = String(num);
    const inp = document.getElementById("in-" + no);
    if (inp){ inp.value = String(num); inp.className = "weak"; }
  });
}
function applyAutoFill(flash){
  const all = [];
  let f = findGapFills();
  if (f.length){ commitFills(f); all.push(...f); }
  f = findContextFills();
  if (f.length){ commitFills(f); all.push(...f); }
  if (!all.length) return 0;
  if (flash){
    all.forEach(([no]) => {
      const inp = document.getElementById("in-" + no);
      if (!inp) return;
      inp.classList.add("flash");
      setTimeout(() => inp.classList.remove("flash"), 900);
    });
  }
  if (typeof console !== "undefined")
    all.forEach(([no, num, score]) => console.log("自动补齐 行" + (no + 1) + " → " + num + "（" + score.toFixed(2) + "）"));
  save();
  markSkip();
  const info = document.getElementById("findinfo");
  if (info) info.textContent = "自动补齐 " + all.length + " 条（黄框＝自动填的，请核对）";
  return all.length;
}
function render(){
  const psDiv = PS_DIV, pcDiv = PC_DIV;
  let h = "";
  DATA.ps.forEach((r, i) => {
    if (i in psDiv) {
      const s = DATA.scenes[psDiv[i]];
      h += '<tr class="div" id="dps-'+psDiv[i]+'" ondblclick="syncScroll('+psDiv[i]+')" title="双击：右边跳到同一场景"><td colspan="2">▼ ' + esc(s.title) + ' — ' + esc(s.pair) +
           '　<small>PS ' + esc(s.ps_title || '') + ' (rec ' + s.rec + ')</small>' +
           (s.tag ? '　<b class="tagbadge">编号 ' + s.tag + '*</b>' : '') + '</td></tr>';
    }
    const num = r.n ? '<span class="num pick" title="单击：填到刚才那个输入框" onclick="fillToActive(\'' + r.n + '\')">' + r.n + '</span>' : '<span class="num off">·</span>';
    h += '<tr class="' + (r.n ? 'fillable' : 'narr') + '" id="ps-' + r.rec + '"' +
         (r.n ? ' ondblclick="fillToActive(\'' + r.n + '\')" title="双击：填到刚才那个输入框"' : '') +
         '><td>' + num + '</td><td class="txt">' +
         (r.spk ? '<span class="spk">' + esc(r.spk) + '</span>' : '') + esc(r.text) + '</td></tr>';
  });
  document.getElementById("tb-ps").innerHTML = h;
  PSROWS = Array.prototype.slice.call(document.querySelectorAll('#tb-ps tr[id^="ps-"]'));
  NUMREC = {};
  DATA.ps.forEach(r => { if (r.n) NUMREC[r.n] = r.rec; });

  h = "";
  DATA.pc.forEach((p, i) => {
    if (i in pcDiv) {
      const s = DATA.scenes[pcDiv[i]];
      h += '<tr class="div" id="dpc-'+pcDiv[i]+'" ondblclick="syncScroll('+pcDiv[i]+')" title="双击：左边跳到同一场景"><td colspan="3">▼ ' + esc(s.title) + ' — ' + esc(s.pair) +
           '　<small>PS ' + esc(s.ps_title || '') + ' (rec ' + s.rec + ')</small>' +
           (s.tag ? '　<b class="tagbadge">编号 ' + s.tag + '*</b>' : '') +
           '　<button class="mini" onclick="event.stopPropagation();resetScene('+pcDiv[i]+')" title="把这一场的编号恢复成自动预填">恢复预填</button></td></tr>';
    }
    let cell;
    const isNar = p.kind === "nar";
    if (p.mapped) {
      const v = ans[p.no];
      const st = DATA.pre && DATA.pre[p.no];
      let cls = (p.state === "map") ? "mapped" : ((v === undefined || v === "") ? "" : (st && st[1] >= 0.9 ? "ok" : "weak"));
      if (v && /^[A-Z]/.test(v) && scTag(pcDiv[i]) && v[0] !== scTag(pcDiv[i])) cls += " xs";
      cell = '<input id="in-' + p.no + '" type="text" size="4" value="' + (v || '') + '" class="' + cls +
             '" data-tag="' + (scTag(pcDiv[i]) || '') + '" oninput="setv(' + p.no + ',this.value)"' +
             ' onfocus="hlPS(this.value,' + p.no + ');lastInputId=this.id" onblur="hlPS(\'\',\'\')">' +
             (st && v !== undefined && v !== "" ? ' <span class="sc">' + st[1].toFixed(2) + '</span>' : '');
    } else {
      cell = isNar ? '<span class="sc">（叙述）</span>'
                   : '<span class="vf">原生语音</span>' + (p.nvid ? ' <span class="sc">' + p.nvid + '</span>' : '');
    }
    const rowCls = isNar ? "narr" : (p.state === "native" ? "nativo" : (p.state === "map" ? "maprow" : ""));
    h += '<tr class="' + rowCls + '" id="pc-' + p.no + '" ondblclick="jumpPSRow(' + p.no + ')" title="双击：左栏跳到这一行填的编号"><td class="sc">' +
         (p.no + 1) + '</td><td class="txt">' + (p.spk ? '<span class="spk">' + esc(p.spk) + '</span>' : '') +
         esc(p.text.replace(/\n/g, "")) + '</td><td>' + cell + '</td></tr>';
  });
  document.getElementById("tb-pc").innerHTML = h;

  const sel = document.getElementById("sel");
  sel.innerHTML = DATA.scenes.map((s, i) =>
    '<option value="' + i + '">' + (i + 1) + '. ' + esc(s.title) + '　' + esc(s.pair) + '</option>').join("");
  markSkip();
}
function setv(no, v){
  v = (v || "").trim().toUpperCase();
  if (v === "") delete ans[no]; else ans[no] = v;
  const inp = document.getElementById("in-" + no);
  if (inp) {
    const tag = inp.dataset.tag || "";
    let cls = "";
    if (v !== "") {
      const st = DATA.pre && DATA.pre[no];
      cls = st && st[1] >= 0.9 ? "ok" : "weak";
      if (/^[A-Z]/.test(v) && tag && v[0] !== tag) cls += " xs";
    }
    inp.className = cls;
    if (document.activeElement === inp) hlPS(v, no);
  }
  save();
  markSkip();      /* 断档高亮要跟着输入实时更新 */
}
let lastInputId = null;
function fillToActive(num){
  if (!lastInputId) return;
  const inp = document.getElementById(lastInputId);
  if (!inp) return;
  inp.value = num;
  setv(parseInt(lastInputId.replace("in-", ""), 10), num);
  inp.focus();
  inp.select();
  inp.classList.add("flash");
  setTimeout(() => inp.classList.remove("flash"), 500);
  hlPS(num, parseInt(lastInputId.replace("in-", ""), 10));
}
function scTag(i){ const s = DATA.scenes[i]; return (s && s.tag) ? s.tag : ""; }
function jumpPSRow(no){
  const v = String(ans[no] || "").trim().toUpperCase();
  if (!v) return;
  const rec = NUMREC[v];
  if (rec === undefined) return;
  const el = document.getElementById("ps-" + rec);
  if (!el) return;
  document.querySelectorAll("tr.pshl").forEach(e => e.classList.remove("pshl"));
  el.classList.add("pshl");
  el.scrollIntoView({block: "center"});
  setTimeout(() => el.classList.remove("pshl"), 1800);
}
let NUMREC = {};
function hlPS(v, no){
  document.querySelectorAll("tr.pshl, tr.pcsel").forEach(e => e.classList.remove("pshl", "pcsel"));
  if (no !== undefined && no !== null && no !== "") {
    const pr = document.getElementById("pc-" + no);
    if (pr) pr.classList.add("pcsel");
  }
  v = (v || "").trim().toUpperCase();
  if (!v) return;
  const rec = NUMREC[v];
  if (rec === undefined) return;
  const el = document.getElementById("ps-" + rec);
  if (el) el.classList.add("pshl");
}
function resetScene(i){
  const sc = DATA.scenes[i];
  if (!sc) return;
  if (!confirm("把「" + sc.title + "」这一场的编号恢复成自动预填？")) return;
  for (let k = sc.pc_at; k < sc.pc_end && k < DATA.pc.length; k++) {
    const p = DATA.pc[k];
    if (!p.mapped) continue;
    delete ans[p.no];
    const d = DATA.pre[p.no];
    if (d) ans[p.no] = d[0];
  }
  save();
  for (let k = sc.pc_at; k < sc.pc_end && k < DATA.pc.length; k++) {
    const p = DATA.pc[k];
    if (!p.mapped) continue;
    const inp = document.getElementById("in-" + p.no);
    if (!inp) continue;
    const v = ans[p.no] || "";
    inp.value = v;
    const st = DATA.pre[p.no];
    let cls = (p.state === "map") ? "mapped" : (v === "" ? "" : (st && st[1] >= 0.9 ? "ok" : "weak"));
    if (v && /^[A-Z]/.test(v) && sc.tag && v[0] !== sc.tag) cls += " xs";
    inp.className = cls;
  }
}
function doFind(step){
  const q = (document.getElementById("find").value || "").trim();
  const info = document.getElementById("findinfo");
  if (q !== findQ) {
    findQ = q; findIdx = -1; findHits = [];
    document.querySelectorAll("tr.hit").forEach(e => e.classList.remove("hit"));
    if (q) DATA.ps.forEach((r, i) => { if ((r.text || "").indexOf(q) >= 0) findHits.push(i); });
    findHits.forEach(i => { if (PSROWS[i]) PSROWS[i].classList.add("hit"); });
    if (!findHits.length) { info.textContent = q ? "没找到" : ""; return; }
    findIdx = 0;
  } else {
    if (!findHits.length) { info.textContent = q ? "没找到" : ""; return; }
    findIdx = (findIdx + (step || 1)) % findHits.length;
  }
  const i = findHits[findIdx];
  const el = PSROWS[i];
  if (el) el.scrollIntoView({block: "center"});
  const r = DATA.ps[i];
  info.textContent = (findIdx + 1) + "/" + findHits.length + (r.n ? "　编号 " + r.n : "");
}
function syncScroll(i){
  i = parseInt(i, 10) || 0;
  curScene = i;
  document.querySelectorAll("tr.div.cur").forEach(e => e.classList.remove("cur"));
  ["dps-", "dpc-"].forEach(p => {
    const el = document.getElementById(p + i);
    if (el) { el.classList.add("cur"); el.scrollIntoView({block: "start"}); }
  });
  document.getElementById("sel").value = i;
}
function prog(){
  let done = 0, total = 0;
  DATA.pc.forEach(p => { if (p.mapped) { total++; if (ans[p.no]) done++; } });
  document.getElementById("prog").textContent = "进度 " + done + " / " + total;
}
function jump(i){
  i = parseInt(i, 10) || 0;
  curScene = i;
  document.querySelectorAll("tr.div.cur").forEach(e => e.classList.remove("cur"));
  ["dps-", "dpc-"].forEach(p => {
    const el = document.getElementById(p + i);
    if (el) { el.classList.add("cur"); el.scrollIntoView({block: "start"}); }
  });
  document.getElementById("sel").value = i;
}
function jumpNext(d){
  const n = DATA.scenes.length;
  let i = (curScene < 0 ? 0 : curScene + d);
  i = Math.max(0, Math.min(n - 1, i));
  jump(i);
}
function toggleOnly(){
  const on = document.getElementById("onlyTodo").checked;
  document.querySelectorAll("#tb-pc tr").forEach(tr => {
    if (!tr.id || tr.id.indexOf("pc-") !== 0) return;
    const inp = tr.querySelector("input");
    const hide = on && (!inp || inp.value !== "");
    tr.style.display = hide ? "none" : "";
  });
}
function clearAll(){
  if (confirm("清空本文件所有填写？")) { ans = {}; localStorage.removeItem(KEY); render(); prog(); }
}
function resetPre(){
  if (confirm("恢复成自动预填的值？")) { ans = {}; localStorage.removeItem(KEY); boot(); render(); prog(); }
}
function exportTSV(){
  const out = ["chapter\tscene\tpair\tpc_no\tpc_text\tps_num\tps_rec\tps_vid\tps_text\tscore\tspeaker"];
  let scene = "", pair = "";
  DATA.pc.forEach((p, i) => {
    if (i in PC_DIV) {
      const s = DATA.scenes[PC_DIV[i]];
      scene = s.title; pair = s.pair;
    }
    if (p.mapped) {
      const v = ans[p.no] || "";
      const ps = v ? DATA.ps.find(r => String(r.n) === String(v)) : null;
      const st = v && DATA.pre ? DATA.pre[p.no] : null;
      out.push([DATA.chapter, scene, pair, p.no + 1, p.text.replace(/\n/g, "⏎"), v, ps ? ps.rec : "",
                ps ? ps.vid : "", ps ? ps.text : "", st ? st[1] : "", p.spk || ""].join("\t"));
    }
  });
  const blob = new Blob([out.join("\n")], {type:"text/tab-separated-values;charset=utf-8"});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "scene_" + DATA.chapter + ".tsv";
  a.click();
}
document.addEventListener("keydown", e => {
  if (e.altKey && e.key === "ArrowDown") { e.preventDefault(); jumpNext(1); }
  if (e.altKey && e.key === "ArrowUp") { e.preventDefault(); jumpNext(-1); }
});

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

boot(); render(); prog();
/* 打开页面就先补一遍"只差 2"的空格（文本对得上才补）。之后可以用工具栏的按钮再跑。 */
applyAutoFill(0); prog();
(function(){
  const m = /#(\d+)/.exec(location.hash || "");
  if (m) setTimeout(() => syncScroll(parseInt(m[1], 10) - 1), 80);
})();
</script></body></html>"""


def write_tsv(ch, data):
    """对齐记录：一行一个 PC 台词/心理，带上目前配到的 PS 记录（rec + 语音 ID）。"""
    by_num = {r["n"]: r for r in data["ps"] if r["n"]}
    div = {s["pc_at"]: s for s in data["scenes"]}
    out = ["chapter\tscene\tpair\tpc_no\tpc_kind\tpc_speaker\tpc_text\tpc_state\tnative_vid"
           "\tps_num\tps_rec\tps_vid\tps_speaker\tps_text\tscore"]
    cur = ("", "")
    for i, p in enumerate(data["pc"]):
        if i in div:
            cur = (div[i]["title"], div[i]["pair"])
        if p["kind"] not in ("line", "psych"):
            continue
        pre = data["pre"].get(str(p["no"]))
        num = pre[0] if pre else None
        r = by_num.get(num) or {}
        out.append("\t".join(str(x).replace("\t", " ") for x in [
            ch, cur[0], cur[1], p["no"] + 1, p["kind"], p["spk"],
            p["text"].replace("\n", "⏎"),
            p.get("state", "native" if p.get("voiced") else "todo"), p.get("nvid", ""),
            num or "", r.get("rec", ""), r.get("vid", ""), r.get("spk", "") or "",
            (r.get("text") or "").replace("\n", "⏎"), pre[1] if pre else ""]))
    os.makedirs(os.path.join(A, "align"), exist_ok=True)
    open(os.path.join(A, "align", "%s.tsv" % ch), "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    return len(out) - 1


def gen(ch, data):
    # data["title"] 可选：只用来显示（例如序章的 "op" 想显示成 "序章 op"），
    # 不影响文件名、localStorage 键和导出文件名（那些都用 ch）。
    h = TPL.replace("__DATA__", json.dumps(data, ensure_ascii=False)).replace(
        "__TITLE__", htmllib.escape(data.get("title") or ch))
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, "%s.html" % ch)
    open(p, "w", encoding="utf-8", newline="\n").write(h)
    return p


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    tab = qb.ps_records()
    names = qb.ps_speakers(tab)
    answers = qb.load_answers()
    anchor = qb.load_anchor()
    mapkeys = qb.load_map_keys()

    by_ch = collections.defaultdict(list)
    for a in answers:
        key = (a["pair"], a["pc_index"])
        if key in anchor and a["ps_index"].isdigit() and int(a["ps_index"]) > 0:
            ch, rec = anchor[key]
            by_ch[ch].append(dict(a, chapter=ch, rec=rec))

    made = []
    for ch in sorted(by_ch):
        if only and ch != only:
            continue
        units = qb.pc_units(ch, names)
        meta = by_ch[ch]
        # 同一 rec 的多个场景合并成一个槽，交给 scene_windows 做内容聚类
        by_key = {(m["pair"], m["pc_index"]): m for m in meta}
        slots = collections.OrderedDict()
        for m in meta:
            slots.setdefault(m["rec"], []).append((m["pair"], m["pc_index"]))
        scenes_in = [(rec, metas) for rec, metas in sorted(slots.items())]
        infos = qb.scene_windows(ch, scenes_in, units, tab)
        scenes_meta = []
        for info in infos:
            for key in info["meta"]:
                m = by_key[key]
                scenes_meta.append({"rec": info["rec"], "pair": m["pair"],
                                    "pc_index": m["pc_index"], "pc_title": m["pc_title"],
                                    "ps_title": m.get("ps_title", ""),
                                    "ps_recs": info["matched_recs"] or [],
                                    "window": info["window"] or (0, 0)})
        data = build_chapter(ch, units, tab, scenes_meta, mapkeys)
        p = gen(ch, data)
        n_rows = write_tsv(ch, data)
        n_map = sum(1 for e in data["pc"] if e["mapped"])
        n_pre = len(data["pre"])
        made.append((ch, p, len(data["scenes"]), n_map, n_pre))
        print("写出 %s（%d 场景 / 待补 %d / 预填 %d / PS %d 行 / PC %d 行 / 对齐表 %d 行）"
              % (p, len(data["scenes"]), n_map, n_pre, len(data["ps"]), len(data["pc"]), n_rows))

    if len(made) > 1:
        rows = "\n".join(
            '<tr><td>%d</td><td><a href="%s.html">%s</a></td><td>%d</td><td>%d</td><td>%d</td></tr>'
            % (i + 1, htmllib.escape(ch), htmllib.escape(ch), n, nm, npre)
            for i, (ch, p, n, nm, npre) in enumerate(made))
        h = """<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>完整剧本问卷</title>
<style>body{font:14px/1.7 system-ui,"Microsoft YaHei",sans-serif;margin:24px;background:#f5f7fa}
table{border-collapse:collapse;background:#fff}th,td{border:1px solid #dde3ea;padding:6px 10px}
th{background:#f0f3f7}a{color:#2563eb}small{color:#666}</style></head><body>
<h1 style="font-size:17px">完整剧本台词配对 — 每章一个文件</h1>
<p><small>左右两栏都是整章全文；场景只在中间插分隔行。填完各自导出 TSV。</small></p>
<table><thead><tr><th>#</th><th>章</th><th>场景</th><th>待补台词</th><th>已预填</th></tr></thead>
<tbody>%s</tbody></table></body></html>""" % rows
        open(os.path.join(OUT, "index.html"), "w", encoding="utf-8", newline="\n").write(h)
        print("写出 index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())

