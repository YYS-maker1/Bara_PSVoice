"""把 DSH session jsonl 转成可读的 markdown 聊天记录。"""
import json, sys, datetime, re

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
SRC = r"D:\Cyc Rose\Bara_re\_analysis\sess_a.jsonl"
OUT = r"D:\Cyc Rose\Bara_re\对话记录.md"

def ts(ms):
    return datetime.datetime.fromtimestamp(ms / 1000).strftime('%Y-%m-%d %H:%M:%S')

def clip(s, n):
    s = s.replace('\r\n', '\n').strip()
    if len(s) <= n:
        return s
    return s[:n].rstrip() + f"\n…（共 {len(s)} 字符，已截断）"

def text_of(content, kinds=('text',)):
    out = []
    for c in content or []:
        if c.get('type') in kinds and c.get('text'):
            out.append(c['text'])
    return "\n".join(out).strip()

lines = []
lines.append("# 对话记录 · 薔薇ノ木 復刻版 转区与语音移植\n")
lines.append("> 由 DSH session `session-01f7a9f7` 导出（时间顺序），")
lines.append("> 保留用户/助手消息全文，工具调用与输出做了截断。\n")
lines.append("## 目录\n")
turns = []
events = []
for raw in open(SRC, encoding='utf-8'):
    raw = raw.strip()
    if not raw:
        continue
    try:
        o = json.loads(raw)
    except Exception:
        continue
    events.append(o)

# 收集每轮的用户消息作为标题
for o in events:
    if o['type'] == 'turn/start':
        turns.append(o['data']['turn'])

body = []
cur_turn = None
first_user_of_turn = {}

for o in events:
    t = o['type']
    d = o.get('data', {})
    if t == 'turn/start':
        cur_turn = d.get('turn')
        body.append(f"\n---\n\n# 第 {cur_turn} 轮\n")
    elif t == 'user/message':
        txt = text_of(d.get('content'))
        if not txt:
            continue
        src = (d.get('source') or {}).get('kind', '')
        if src not in ('user', 'user-approval') or txt.startswith('Current runtime context') or '<available_skills>' in txt or txt.startswith('The approval policy changed'):
            continue
        label = '用户' if src in ('user', 'user-approval') else f'用户（{src}）'
        body.append(f"\n### 👤 {label}\n\n```text\n{txt}\n```\n")
        first_user_of_turn.setdefault(cur_turn, txt.splitlines()[0][:40])
    elif t == 'assistant/message':
        msg = d.get('message', {})
        txt = text_of(msg.get('content'), ('text',))
        if txt:
            body.append(f"\n**🤖 助手**\n\n{txt}\n")
    elif t == 'tool/call':
        name = d.get('name', '?')
        try:
            args = json.loads(d.get('arguments') or '{}')
        except Exception:
            args = {}
        desc = args.get('description') or ''
        cmd = args.get('command') or args.get('file_path') or args.get('path') or ''
        if isinstance(cmd, str) and cmd:
            snippet = cmd.replace('\n', ' ')[:220]
            body.append(f"\n<sub>🔧 `{name}` {('· ' + desc) if desc else ''}</sub>\n\n"
                        f"<sub>`{snippet}`</sub>\n")
        else:
            body.append(f"\n<sub>🔧 `{name}` {desc}</sub>\n")
    elif t == 'tool/result':
        msg = d.get('message', {})
        txt = text_of(msg.get('content'))
        if txt:
            body.append(f"\n<details><summary>工具输出（{len(txt)} 字符）</summary>\n\n"
                        f"```\n{clip(txt, 600)}\n```\n\n</details>\n")

lines.extend(body)
toc = []
for tn, first in sorted(first_user_of_turn.items(), key=lambda x: (x[0] is None, x[0])):
    toc.append(f"- 第 {tn} 轮：{first}")
out = "\n".join(lines).replace('__TOC__', "\n".join(toc))
open(OUT, 'w', encoding='utf-8').write(out)
print("写入", OUT, len(out), "字符")
print("轮数:", len(turns))
