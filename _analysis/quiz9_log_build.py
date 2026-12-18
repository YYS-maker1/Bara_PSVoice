# -*- coding: utf-8 -*-
r"""quiz9_log_build.py — quiz9（按実機ログの活動写真分段版）。

PC 側は「rec で並べ直す」のをやめ、活動写真 16 组的各场景切片を
**活动写真リストの順**に並べ、各场景の内部は **ログに表示された順** にそのまま行にする。
各活动写真条目が 1 つのセクション（标题+注记、例如「夜歩く壱（分岐前他）」）。
同じ台詞が複数の活动写真に現れれば、それぞれのセクションに 1 行ずつ出る。
PS 側は quiz6 の PS 整章をそのまま。

出力:
  _analysis/quiz9/<章>.html, op.html, index.html
  _analysis/quiz9/prefill.tsv
  _analysis/quiz9_all_obs/scene_lines.tsv
"""
import bisect
import collections
import csv
import glob
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
A = os.path.join(ROOT, "_analysis")
Q6 = os.path.join(A, "quiz6")
OUT = os.path.join(A, "quiz9")
OBS = os.path.join(A, "quiz9_all_obs")
SC = os.path.join(OBS, "scenes")
SCENE_LIST = os.path.join(OBS, "scene_list.json")
FULLLOG = os.path.join(OBS, "JPVoice_full.log")
PROLOGUE_LOG = os.path.join(OBS, "JPVoice_prologue.log")
LEDGER = os.path.join(OBS, "scene_lines.tsv")
ANSWER_DIR = os.path.join(ROOT, "_answer", "quiz9")

sys.path.insert(0, A)
import quiz9_all_build_lines as BL   # noqa: E402
import quiz9_all_build as QB         # noqa: E402

GROUP_OF_CHAP = QB.GROUP_OF_CHAP
OP_FIRST = QB.OP_FIRST
SCORE_LABEL = QB.SCORE_LABEL


def load_groups():
    d = json.load(open(SCENE_LIST, encoding="utf-8"))
    return {g["gid"]: g for g in d["groups"]}


def title_note(sc):
    t = (sc.get("title") or "").strip()
    n = (sc.get("note") or "").strip()
    return t + ("（%s）" % n if n else "")


def moved_to_0102(sc):
    """0103–0107 活动写真里的 BADEND / 最終対決 段落（REC2 章=102）要挪到 0102 页。"""
    t = (sc.get("title") or "")
    return t.startswith("ＢＡＤＥＮＤ") or t.startswith("最終対決")


VOICE_BLANK_TITLE_RE = re.compile(r"^[^\s（(]+陵辱[^\s（(]+使用")


def blank_voice_scene(title):
    """用户规则：标题里带「X陵辱X使用」的活动写真，默认不预填、不加语音。

    只清掉自动预填；以后人工在页面/答案导出里填的编号仍然正常覆盖。
    """
    return bool(VOICE_BLANK_TITLE_RE.match((title or "").strip()))


GLINES = BL.load_glyph_lines(FULLLOG) if os.path.exists(FULLLOG) else []
TIMELINE = BL.load_chap_timeline(FULLLOG) if os.path.exists(FULLLOG) else []
GLINES_OP = BL.load_glyph_lines(PROLOGUE_LOG) if os.path.exists(PROLOGUE_LOG) else []


def recover_orphan_nameplates(blocks, events):
    """补回引擎省略 CMPTXT 465 的重复台词行。

    0305 等场景里连续两句正文完全相同（如 あずさ「…………」→ 真弓「…………」）时，
    引擎只发 CMPTXT 415 换名字牌，正文不再发 465；旧解析会把这句丢掉。
    这里把离任何正文行都 >120ms 的 415 当作独立显示行，正文沿用上一块，
    并把该行自己的 PC 原生语音事件重新归属到新块（不能留在下一句旁白上）。
    """
    if not blocks:
        return blocks
    starts = [b["t0"] for b in blocks]
    tt = sorted((tl, i) for i, b in enumerate(blocks) for tl in b["tlines"])
    ttimes = [x[0] for x in tt]
    orphans = []
    for (t, kind, a4, payload) in events:
        if kind != "CMPTXT" or a4 != "415" or not payload.strip():
            continue
        name = payload.strip()
        j = bisect.bisect_left(ttimes, t)
        if ((j < len(ttimes) and ttimes[j] - t <= 120) or
                (j > 0 and t - ttimes[j - 1] <= 120)):
            continue
        k = bisect.bisect_right(starts, t) - 1
        if k < 0 or k >= len(blocks):
            continue
        text = blocks[k].get("text", "")
        if text.lstrip()[:1] not in ("「", "『", "（", "("):
            continue
        orphans.append((t, name, text))
    if not orphans:
        return blocks

    orphan_keys = {(t, name) for t, name, _ in orphans}
    for b in blocks:
        if not b.get("spk"):
            continue
        kept = [x for x in b["spk"] if (x[0], x[1]) not in orphan_keys]
        if len(kept) != len(b["spk"]):
            b["spk"] = kept
            if kept:
                b["speaker"] = min(kept, key=lambda x: abs(x[0] - b["tlines"][-1]))[1]
            else:
                b["speaker"] = ""
            if b.get("text", "").lstrip()[:1] not in ("「", "『", "（", "("):
                b["speaker"] = ""

    new_blocks = []
    for t, name, text in orphans:
        new_blocks.append({
            "t0": t, "parts": [text], "tlines": [t], "labs": [],
            "rec": None, "text": text, "spk": [(t, name)], "speaker": name,
            "pc": [], "av": [], "recovered_orphan": True,
        })
    out = sorted(blocks + new_blocks, key=lambda b: b["t0"])

    # PC 事件重新按“下一个显示块”归属，让缺失行的原生语音回到它自己身上。
    for b in out:
        b["pc"] = []
    starts2 = [b["t0"] for b in out]
    for (t, kind, a4, payload) in events:
        if kind == "PC" and payload.strip():
            j = bisect.bisect_left(starts2, t)
            if j < len(starts2) and starts2[j] - t <= 3000:
                out[j]["pc"].append((t, payload.strip()))
    return out


def blocks_for_file(f, is_op=False):
    """切片 → 显示块（日志顺序）。文本补全规则沿用 quiz9_all_build_lines 的同一套。"""
    blocks = BL.parse_slice(f)
    if not blocks:
        return blocks
    events = BL.read_events(f)
    blocks = recover_orphan_nameplates(blocks, events)
    if is_op:
        gl = GLINES_OP
    else:
        gl = GLINES if BL.slice_in_timeline(blocks, TIMELINE) else []
    if gl:
        blocks = BL.enrich_glyph_text(blocks, events, gl)
    for b in blocks:
        if b.get("rec"):
            q = BL.q6_row(*b["rec"])
            if q:
                qtxt = BL.nl(q.get("text"))
                bt = BL.nl(b.get("text", ""))
                if qtxt.startswith(bt) and len(qtxt) > len(bt):
                    b["text"] = qtxt
    return blocks


def row_from_block(b, chap):
    text = b.get("text", "")
    kind = QB.kind_of(text)
    pcv = ""
    if b.get("pc"):
        cnt = collections.Counter(v for _, v in b["pc"] if v)
        if cnt:
            pcv = cnt.most_common(1)[0][0]
    av = ""
    if b.get("av"):
        cnt = collections.Counter(v for _, v in b["av"] if v)
        if cnt:
            av = cnt.most_common(1)[0][0]
    spk = b.get("speaker", "") or ""
    if kind == "nar":
        spk = ""
    native = bool(pcv)
    mapped = kind in ("line", "psych") and not native
    row = {"no": 0, "spk": spk, "text": text, "kind": kind,
           "state": "native" if native else "todo",
           "nvid": pcv, "mps": "", "native": native,
           "voiced": native, "mapped": mapped}
    if b.get("recovered_orphan"):
        row["recov"] = True
    rec = ""
    if b.get("rec") and b["rec"][0] == chap:
        rec = str(b["rec"][1])
    meta = {"rec": rec, "chap": chap, "kind": kind, "avdry": av}
    return row, meta


def build_chapter(ch, groups):
    lb = QB.label(ch)
    ps = QB.load_q6(lb)["ps"]
    scenes = []
    if ch == 1000:
        blocks = blocks_for_file(os.path.join(SC, "op_0001.tsv"), True)
        rows, metas = [], []
        r0 = {"no": 0, "spk": OP_FIRST[3], "text": OP_FIRST[4],
              "kind": QB.kind_of(OP_FIRST[4]), "state": "todo",
              "nvid": "", "mps": "", "native": False, "voiced": False,
              "mapped": True}
        m0 = {"rec": OP_FIRST[1], "chap": ch, "kind": r0["kind"],
              "avdry": OP_FIRST[6]}
        rows.append(r0)
        metas.append(m0)
        for b in blocks:
            r, m = row_from_block(b, ch)
            rows.append(r)
            metas.append(m)
        scenes.append({"idx": 0, "title": "序章（实机观测）", "pair": "序章",
                       "rows": rows, "metas": metas, "tag": "op_0001"})
        group_name = "序章"
    else:
        gid = GROUP_OF_CHAP[ch]
        group = groups[gid]
        group_name = group.get("name") or ""

        def add_group_scene(grp, sc):
            f = os.path.join(SC, "g%02d_s%03d.tsv" % (grp["gid"], sc["idx"]))
            blocks = blocks_for_file(f)
            rows, metas = [], []
            for b in blocks:
                r, m = row_from_block(b, ch)
                rows.append(r)
                metas.append(m)
            scenes.append({"idx": sc["idx"], "title": title_note(sc),
                           "pair": grp.get("name") or "", "rows": rows, "metas": metas,
                           "tag": "g%02d_s%03d" % (grp["gid"], sc["idx"])})

        for sc in sorted(group["scenes"], key=lambda s: s["idx"]):
            # 103–107 的「ＢＡＤＥＮＤ（XX編）」「最終対決（XX編）」实际是 chapter 102 的剧本
            # （REC2 chap=102），从各自那一章拿掉，统一挪到 0102 页（见下方 ch==102 的追加）。
            if (ch != 102 and gid in (1, 2, 3, 4, 5) and moved_to_0102(sc)):
                continue
            add_group_scene(group, sc)

        if ch == 102:
            # 0103–0107 五组里的 ＢＡＤＥＮＤ（XX編）和 最終対決（XX編）都挪到 0102 页，
            # 按源章顺序 103→107、组内活动写真顺序追加在 0102 原有场景之后；
            # PS 侧仍是 quiz6 0102。
            for g2 in (1, 2, 3, 4, 5):
                grp = groups[g2]
                for sc in sorted(grp["scenes"], key=lambda s: s["idx"]):
                    if moved_to_0102(sc):
                        add_group_scene(grp, sc)
    return {"lb": lb, "ch": ch, "ps": ps, "scenes": scenes,
            "group": group_name}


def fill_speakers(chapters):
    """和旧的 lines 构建器一样：用实机语音 id 前缀学说话人，补没抓到 415 的台词行。"""
    pref = collections.defaultdict(collections.Counter)
    for cab in chapters.values():
        for sc in cab["scenes"]:
            for r, m in zip(sc["rows"], sc["metas"]):
                if not r["spk"]:
                    continue
                v = r["nvid"] or m.get("avdry") or ""
                if len(v) >= 2:
                    pref[v[:2]][r["spk"]] += 1
    vmap = {}
    for p, c in pref.items():
        tot = sum(c.values())
        if tot >= 5 and c.most_common(1)[0][1] / tot >= 0.85:
            vmap[p] = c.most_common(1)[0][0]
    n = 0
    for cab in chapters.values():
        for sc in cab["scenes"]:
            for r, m in zip(sc["rows"], sc["metas"]):
                if r["spk"] or m["kind"] == "nar":
                    continue
                if r["text"].lstrip()[:1] not in ("「", "『", "（", "("):
                    continue
                v = r["nvid"] or m.get("avdry") or ""
                if len(v) >= 2 and v[:2] in vmap:
                    r["spk"] = vmap[v[:2]]
                    n += 1
    return n, vmap


def build_chapter_data(cab):
    lb = cab["lb"]
    ps = cab["ps"]
    pc, metas, scene_of_no = [], [], []
    scenes_meta = []
    pre = {}
    stat = collections.Counter()
    why = {}
    ledger_rows = []
    for sc in cab["scenes"]:
        start = len(pc)
        for r, m in zip(sc["rows"], sc["metas"]):
            r["no"] = len(pc)
            pc.append(r)
            metas.append(m)
            scene_of_no.append(sc["title"])
        end = len(pc)
        scenes_meta.append({"title": sc["title"], "pair": sc["pair"],
                            "ps_title": "", "rec": "",
                            "ps_at": None, "ps_end": None,
                            "pc_at": start, "pc_end": end})
        local_pc = [dict(r, no=i) for i, r in enumerate(sc["rows"])]
        local_meta = [dict(m) for m in sc["metas"]]
        p_pre, p_stat, p_why = QB.build_pre(ps, local_pc, local_meta, lb)
        if blank_voice_scene(sc["title"]):
            for kk in list(p_pre):
                p_pre.pop(kk)
                p_why[int(kk)] = "blank_scene"
        for k, v in p_pre.items():
            pre[str(start + int(k))] = v
        for kk, vv in p_stat.items():
            stat[kk] += vv
        for kk, vv in p_why.items():
            why[start + int(kk)] = vv
        for i, (r, m) in enumerate(zip(sc["rows"], sc["metas"])):
            ledger_rows.append((cab["ch"], sc["idx"], sc["title"], sc["pair"],
                                start + i + 1, m["rec"], r["spk"], r["text"],
                                r["nvid"], m.get("avdry", "")))
    ps_entry = {"title": "整章", "pair": "同 quiz6", "ps_title": "quiz6",
                "rec": 0, "ps_at": 0, "ps_end": len(ps),
                "pc_at": 0, "pc_end": 0}
    scenes = [ps_entry] + scenes_meta
    data = {"chapter": lb, "group": cab["group"], "ps": ps, "pc": pc,
            "scenes": scenes, "pre": pre}
    return data, stat, why, scene_of_no, ledger_rows


def gen_page(lb, data, group_name):
    src = open(os.path.join(Q6, lb + ".html"), encoding="utf-8").read()
    m = re.search(r"const DATA\s*=\s*", src)
    _, end = json.JSONDecoder().raw_decode(src[m.end():])
    js = json.dumps(data, ensure_ascii=False)
    s = src[:m.end()] + js + src[m.end() + end:]

    s = s.replace('const KEY = "quiz6:" + DATA.chapter;',
                  'const KEY = "quiz9log:" + DATA.chapter;')
    s = s.replace('a.download = "scene6_" + DATA.chapter + ".tsv";',
                  'a.download = "scene9_" + DATA.chapter + ".tsv";')

    # 标题：加上本章对应的活动写真/配对标题
    disp = "序章 op" if lb == "op" else lb
    if lb == "op":
        h1 = "%s — 完整剧本台词配对（左 PS 同 quiz6 / 右 PC 实机日志）" % disp
        ttl = "%s — 完整剧本台词配对（quiz9）" % disp
    else:
        h1 = ("%s（%s）— 完整剧本台词配对（左 PS 同 quiz6 / 右 PC 活动写真实机日志）"
              % (disp, group_name))
        ttl = "%s %s — 完整剧本台词配对（quiz9）" % (disp, group_name)
    s = re.sub(r"<h1>.*?</h1>", lambda _m: "<h1>%s</h1>" % h1, s, count=1, flags=re.S)
    s = re.sub(r"<title>.*?</title>", lambda _m: "<title>%s</title>" % ttl, s,
               count=1, flags=re.S)

    # 页脚改成对分段版的说明
    foot = ('<div class="foot">左栏=quiz6 的 PS 整章（编号=有语音）；右栏=实机日志按活动写真分段'
            '（每段标题=活动写真标题+注记，段内按实际显示顺序；同一句在多个活动写真出现会各出现一次）。'
            '灰色=旁白，绿=PC 原生有语音，黄框=补丁已配待你核对，白框=待填，'
            '<b>水蓝=同一活动写真段内编号断档</b>。'
            '<b>双击场景标题</b>左右同步跳转；<span class="kbd">Alt+↑/↓</span> 换场景。'
            '本版 localStorage 命名空间为 quiz9log（旧 quiz9 填写不会自动带过来）。</div>')
    s = re.sub(r'<div class="foot">.*?</div>', lambda _m: foot, s, count=1, flags=re.S)

    # ---- 模板 JS：PS 整章 + PC 活动写真分段 ----
    old = "  PC_DIV[s.pc_at] = i;"
    assert old in s
    s = s.replace(old, "  if (s.pc_at !== null && s.pc_at !== undefined && s.pc_end > s.pc_at) PC_DIV[s.pc_at] = i;")

    old = "'　<small>PS ' + esc(s.ps_title || '') + ' (rec ' + s.rec + ')</small>' +"
    assert old in s
    s = s.replace(old, "'' +")

    old = """  sel.innerHTML = DATA.scenes.map((s, i) =>
    '<option value="' + i + '">' + (i + 1) + '. ' + esc(s.title) + '　' + esc(s.pair) + '</option>').join("");"""
    new = """  sel.innerHTML = DATA.scenes.map((s, i) =>
    (s.pc_end > s.pc_at)
      ? '<option value="' + i + '">' + i + '. ' + esc(s.title) + '　' + esc(s.pair) + '</option>'
      : '<option value="' + i + '">PS 整章（同 quiz6）</option>').join("");"""
    assert old in s
    s = s.replace(old, new)

    old = """  for (let i = 0; i < pc.length; i++){
    const p = pc[i];"""
    new = """  for (let i = 0; i < pc.length; i++){
    if (i in pcDiv) { prev = null; ptag = null; }
    const p = pc[i];"""
    assert old in s
    s = s.replace(old, new)

    # ---- 左上角下拉框跟随 PC 侧滚动位置 ----
    old = "const PS_DIV = {}, PC_DIV = {};"
    assert old in s
    s = s.replace(old, "const PS_DIV = {}, PC_DIV = {};\nlet PC_VIEW_ROWS = [], PC_SCENE_DIVS = [], PC_SCROLL_RAF = 0;")

    old = """  document.getElementById("tb-pc").innerHTML = h;

  const sel = document.getElementById("sel");"""
    new = """  document.getElementById("tb-pc").innerHTML = h;
  PC_VIEW_ROWS = Array.from(document.querySelectorAll('#tb-pc tr[id^="pc-"]'));
  PC_SCENE_DIVS = Array.from(document.querySelectorAll('#tb-pc tr.div[id^="dpc-"]'));

  const sel = document.getElementById("sel");"""
    assert old in s
    s = s.replace(old, new)

    old = """  markSkip();
}
function setv(no, v){"""
    new = """  markSkip();
  syncSelToScroll();
}
function setv(no, v){"""
    assert old in s
    s = s.replace(old, new)

    # 每个 PC 活动写真段标题右侧：恢复预填 + 清空本段
    old = """           '　<button class="mini" onclick="event.stopPropagation();resetScene('+pcDiv[i]+')" title="把这一场的编号恢复成自动预填">恢复预填</button></td></tr>';"""
    new = """           '　<button class="mini" onclick="event.stopPropagation();resetScene('+pcDiv[i]+')" title="把这一场的编号恢复成自动预填">恢复预填</button>' +
           ' <button class="mini" onclick="event.stopPropagation();clearScene('+pcDiv[i]+')" title="清空这一场里填写的所有数字">清空本段</button></td></tr>';"""
    assert old in s
    s = s.replace(old, new)

    old = "function doFind(step){"
    new = """function clearScene(i){
  const sc = DATA.scenes[i];
  if (!sc) return;
  if (!confirm("清空「" + sc.title + "」这一场里填写的所有数字？（其它段不受影响）")) return;
  for (let k = sc.pc_at; k < sc.pc_end && k < DATA.pc.length; k++) {
    const p = DATA.pc[k];
    delete ans[p.no];
    const inp = document.getElementById("in-" + p.no);
    if (!inp) continue;
    inp.value = "";
    inp.className = (p.state === "map") ? "mapped" : "";
  }
  save();
  markSkip();
  prog();
}
function doFind(step){"""
    assert old in s
    s = s.replace(old, new, 1)

    old = """function jumpNext(d){
  const n = DATA.scenes.length;
  let i = (curScene < 0 ? 0 : curScene + d);
  i = Math.max(0, Math.min(n - 1, i));
  jump(i);
}"""
    new = old + """

/* ---- PC 侧滚到哪，左上角下拉框就跟到哪（按最近经过的活动写真段/文本输入框） ---- */
function pcSceneForNo(no){
  for (let i = 1; i < DATA.scenes.length; i++){
    const sc = DATA.scenes[i];
    if (sc.pc_end > sc.pc_at && sc.pc_at <= no && no < sc.pc_end) return i;
  }
  return null;
}
function pcSceneFromScroll(){
  const col = document.querySelector(".col.right");
  if (!col) return null;
  const th = col.querySelector("thead");
  const thr = col.getBoundingClientRect().top + (th ? th.getBoundingClientRect().height : 0) + 2;
  // 最后一个在视口上边界之上（或正压线）的活动写真的文本输入框
  let lastInputNo = null;
  for (let i = 0; i < PC_VIEW_ROWS.length; i++){
    const tr = PC_VIEW_ROWS[i];
    if (!tr.offsetParent) continue;
    const rc = tr.getBoundingClientRect();
    if (rc.top > thr) break;
    if (tr.querySelector("input")) lastInputNo = parseInt(tr.id.slice(3), 10);
  }
  const inputScene = (lastInputNo !== null) ? pcSceneForNo(lastInputNo) : null;
  // 如果已经滚过一个更新（更靠下）的活动写真段标题，段标题也算数
  let divScene = null;
  for (let i = 0; i < PC_SCENE_DIVS.length; i++){
    const d = PC_SCENE_DIVS[i];
    if (!d.offsetParent) continue;
    if (d.getBoundingClientRect().top <= thr){
      const v = parseInt(d.id.slice(4), 10);
      if (!isNaN(v)) divScene = v;
    } else break;
  }
  if (divScene !== null){
    if (inputScene === null) return divScene;
    return Math.max(divScene, inputScene);
  }
  if (inputScene !== null) return inputScene;
  // 最上面还没滚过任何段标题/输入框（例如刚打开页面 scrollTop=0）：取第一个可见的 PC 段
  for (let i = 0; i < PC_SCENE_DIVS.length; i++){
    const d = PC_SCENE_DIVS[i];
    if (d.offsetParent){
      const v = parseInt(d.id.slice(4), 10);
      if (!isNaN(v)) return v;
    }
  }
  return null;
}
function syncSelToScroll(){
  const sel = document.getElementById("sel");
  const si = pcSceneFromScroll();
  if (sel && si !== null && si !== undefined){
    if (String(sel.value) !== String(si)) sel.value = String(si);
    curScene = si;
  }
}
function initPcScrollSync(){
  const col = document.querySelector(".col.right");
  if (!col || col._pcScrollWired) return;
  col._pcScrollWired = true;
  col.addEventListener("scroll", function(){
    if (PC_SCROLL_RAF) return;
    PC_SCROLL_RAF = requestAnimationFrame(function(){
      PC_SCROLL_RAF = 0;
      syncSelToScroll();
    });
  }, {passive:true});
  syncSelToScroll();
}"""
    assert old in s
    s = s.replace(old, new)

    old = "boot(); render(); prog();"
    assert old in s
    s = s.replace(old, "boot(); render(); prog(); initPcScrollSync();")

    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, lb + ".html")
    open(out, "w", encoding="utf-8", newline="\n").write(s)
    return out


def load_answer_files():
    """读 _answer/quiz9/*.tsv（页面导出的答案）；同一章有多个时取最新 mtime 的。"""
    latest = {}
    for f in sorted(glob.glob(os.path.join(ANSWER_DIR, "*.tsv"))):
        try:
            with open(f, encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh, delimiter="\t"))
        except Exception as e:
            print("answer skip", f, e)
            continue
        if not rows or "chapter" not in rows[0]:
            continue
        ch = (rows[0].get("chapter") or "").strip()
        if not ch:
            continue
        mt = os.path.getmtime(f)
        if ch not in latest or mt > latest[ch][0]:
            latest[ch] = (mt, f, rows)
    out = {}
    for ch, (mt, f, rows) in sorted(latest.items()):
        out[ch] = rows
        print("answer override: %s <- %s (%d rows)" % (ch, os.path.basename(f), len(rows)))
    return out


def apply_answer_overrides(lb, data, why, rows):
    """把 _answer/quiz9 里填好的 ps_num 覆盖进 DATA.pre（空白则清掉该行预填）。

    按「scene + pc_text」的顺序对齐（不用 pc_no）：因为 0103–0107 的 BADEND 段被挪走后，
    0103–0106 剩余部分的 pc_no 会前移；0102 末尾又会新增 BADEND 段。
    当前页面里多出来的段（0102 新增）没有答案行 → 保留自动预填；答案里多出来的行
    （被挪走的 BADEND 段）跳过。
    """
    if not rows:
        return
    pc = data["pc"]
    ps_by_n = {str(r.get("n")): r for r in data["ps"] if r.get("n") is not None}
    scene_of = [None] * len(pc)
    for sc in data["scenes"][1:]:
        for k in range(sc["pc_at"], sc["pc_end"]):
            if k < len(scene_of):
                scene_of[k] = sc["title"]
    # 本次补回的缺失行如果不在旧答案导出里（按场景行数判断），就不消耗答案行，
    # 让旧导出其余行继续对齐；重新导出的答案若已包含补回行，则照常覆盖。
    ans_by_scene = collections.Counter((r.get("scene") or "") for r in rows)
    skip_recov = set()
    for sc in data["scenes"][1:]:
        title = sc["title"]
        idxs = [k for k in range(sc["pc_at"], sc["pc_end"])
                if k < len(pc) and pc[k].get("mapped")]
        cur = len(idxs)
        legacy = sum(1 for k in idxs if not pc[k].get("recov"))
        an = ans_by_scene.get(title, 0)
        if cur > legacy and an == legacy:
            skip_recov.update(k for k in idxs if pc[k].get("recov"))
    n_set = n_blank = n_removed = n_skip = 0
    ai = 0
    for i, p in enumerate(pc):
        if not p.get("mapped") or i in skip_recov:
            continue
        st = scene_of[i] or ""
        while ai < len(rows):
            r = rows[ai]
            if (r.get("scene") or "") == st and (r.get("pc_text") or "") == p.get("text"):
                break
            ai += 1
        if ai >= len(rows):
            # 答案文件已经用完：当前行多半是 0102 新追加的 BADEND 段，保留自动预填
            continue
        r = rows[ai]
        ai += 1
        psn = (r.get("ps_num") or "").strip()
        if psn:
            if psn not in ps_by_n:
                n_skip += 1
                continue
            scv = (r.get("score") or "").strip()
            try:
                score = float(scv) if scv else 1.0
            except Exception:
                score = 1.0
            try:
                psint = int(psn)
            except Exception:
                psint = psn
            data["pre"][str(i)] = [psint, score]
            n_set += 1
        else:
            if str(i) in data["pre"]:
                del data["pre"][str(i)]
                why[i] = "user_blank"
                n_removed += 1
            n_blank += 1
    print("  answers %-5s set %d blank %d removed_pre %d skipped %d leftover_answers %d"
          % (lb, n_set, n_blank, n_removed, n_skip, len(rows) - ai))


def pre_counts(pre):
    c = collections.Counter()
    for v in pre.values():
        sc = float(v[1])
        if sc >= 0.95:
            c["A"] += 1
        elif sc >= 0.85:
            c["B"] += 1
        elif sc >= 0.75:
            c["Bweak"] += 1
        elif sc >= 0.65:
            c["Cnear"] += 1
        elif sc >= 0.55:
            c["Cgap"] += 1
        else:
            c["Aweak"] += 1
    return c


def main():
    groups = load_groups()
    ch_order = [1000] + sorted(GROUP_OF_CHAP)
    chapters = {}
    for ch in ch_order:
        chapters[ch] = build_chapter(ch, groups)
    n_fill, vmap = fill_speakers(chapters)
    print("speaker prefix filled", n_fill, vmap)
    answers = load_answer_files()

    made = []
    report = ["chapter\tscene\tpc_no\trec\tkind\tspeaker\ttext\tps_num\tscore\tstatus"]
    ledger = ["chap\tscene_idx\tscene_title\tpair\tpc_no\trec\tspeaker\ttext\tpc_vid\tavdry_vid"]
    for ch in ch_order:
        cab = chapters[ch]
        lb = cab["lb"]
        data, stat, why, scene_of_no, ledger_rows = build_chapter_data(cab)
        apply_answer_overrides(lb, data, why, answers.get(lb))
        pc = data["pc"]
        n_nat = sum(1 for p in pc if p["state"] == "native")
        n_map = sum(1 for p in pc if p["mapped"])
        n_pre = len(data["pre"])
        n_forced = sum(1 for i, p in enumerate(pc)
                       if p["mapped"] and str(i) not in data["pre"]
                       and why.get(i) == "blank_scene")
        fstat = pre_counts(data["pre"])
        n_a = fstat["A"]
        n_b = fstat["B"] + fstat["Bweak"]
        n_c = fstat["Cnear"] + fstat["Cgap"]
        n_w = fstat["Aweak"]
        print("%-5s scenes %3d | PC %5d | 原生 %5d | 要填 %5d | 预填 %5d = 唯一1.0 %4d + 多处 %4d + 补配 %3d + 弱0.5 %3d | 留空 %4d (未决 %3d / 无同内容 %4d / 指定空 %3d) | 锚点 %5d"
              % (lb, len(cab["scenes"]), len(pc), n_nat, n_map, n_pre, n_a, n_b, n_c, n_w,
                 n_map - n_pre, stat["unresolved"], stat["miss"], n_forced, stat["anchors"]))
        made.append((lb, len(cab["scenes"]), len(pc), n_nat, n_map, n_pre, n_a, n_b, n_c, n_w))

        # report：所有要填行（含预填状态），带 scene 和 rec
        idx = 0
        for sc in cab["scenes"]:
            for p, m in zip(sc["rows"], sc["metas"]):
                if p["mapped"]:
                    v = data["pre"].get(str(idx))
                    if v:
                        psn, score = str(v[0]), "%.2f" % v[1]
                        stt = SCORE_LABEL.get(v[1], "?")
                    else:
                        psn, score = "", ""
                        stt = why.get(idx, "miss")
                    report.append("\t".join([
                        lb, sc["title"], str(idx + 1), m["rec"], p["kind"], p["spk"],
                        p["text"].replace("\t", " ").replace("\n", " "), psn, score, stt]))
                idx += 1
        for row in ledger_rows:
            ledger.append("\t".join([str(row[0]), str(row[1]), row[2], row[3],
                                     str(row[4]), str(row[5]), row[6],
                                     row[7].replace("\t", " "), row[8], row[9]]))
        gen_page(lb, data, cab["group"])
    open(os.path.join(OUT, "prefill.tsv"), "w", encoding="utf-8", newline="\n").write("\n".join(report) + "\n")
    open(LEDGER, "w", encoding="utf-8", newline="\n").write("\n".join(ledger) + "\n")

    rows_html = "\n".join(
        '<tr><td>%d</td><td><a href="%s.html" target="_blank" rel="noopener">%s</a></td>'
        '<td>%d</td><td>%d</td><td>%d</td><td>%d</td><td>%d</td><td>%d</td><td>%d</td><td>%d</td></tr>'
        % (i + 1, lb, ("序章 op" if lb == "op" else lb), nsc, npc, nnat, nmap, npre,
           na, nb, nc)
        for i, (lb, nsc, npc, nnat, nmap, npre, na, nb, nc, nw) in enumerate(made))
    h = """<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>问卷 quiz9（实机日志版）</title>
<style>body{font:14px/1.7 system-ui,"Microsoft YaHei",sans-serif;margin:24px;background:#f5f7fa}
table{border-collapse:collapse;background:#fff}th,td{border:1px solid #dde3ea;padding:6px 10px}
th{background:#f0f3f7}a{color:#2563eb}small{color:#666}.note{background:#fff8e1;border:1px solid #f0d78c;padding:8px 12px;border-radius:6px}</style></head><body>
<h1 style="font-size:17px">问卷 quiz9（实机日志版）— PC 侧按活动写真分段/实际显示顺序，PS 侧同 quiz6</h1>
<p class="note"><b>右栏（PC）完全来自实机日志</b>：每个正章只用它自己那组活动写真；按活动写真列表顺序分成若干段，
每段标题=活动写真标题+注记（如「夜歩く壱（分岐前他）」），段内按日志实际显示顺序列出每一句
（不再按 REC2 条号重排/合并；同一句在多个活动写真出现，各段各出现一次）。<br>
<b>绿底「原生语音」</b>=引擎真播了（<code>PC</code> id，不用填）；<b>要填</b>=没播原生语音（输入框）；
旁白显示「叙述」；没有条号的额外块照样列出。<br>
<b>左栏（PS）原样复制 quiz6</b>（编号、文本、说话人、rec 都不变；整章一个 PS 段）。<br>
<b>自动预填</b>=引号内容+前后上下文，同一活动写真段内计算（规则同 quiz8/quiz9）；
逐行明细在 <code>prefill.tsv</code>。导出文件名 <code>scene9_&lt;章&gt;.tsv</code>，
新增了 scene 列（活动写真标题）。<br>
本版 localStorage 命名空间为 <code>quiz9log:</code>，旧 quiz9 的本地填写不会带过来。</p>
<table><thead><tr><th>#</th><th>章</th><th>活动写真数</th><th>PC 行</th><th>原生语音</th><th>要填</th><th>预填</th><th>唯一1.0</th><th>多处0.9/0.8</th><th>补配0.7/0.6</th></tr></thead>
<tbody>%s</tbody></table></body></html>""" % rows_html
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8", newline="\n").write(h)
    print("写出 %d 个页面 → %s" % (len(made), OUT))


if __name__ == "__main__":
    main()
