import re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p=r"D:\Cyc Rose\Bara_re\对话记录.md"
txt=open(p,encoding="utf-8").read()
# 提取每轮的第一条用户消息
toc=[]
parts=re.split(r'(?m)^# 第 (\d+) 轮$', txt)
# parts: [head, num, body, num, body, ...]
for i in range(1,len(parts),2):
    num=parts[i]; body=parts[i+1]
    m=re.search(r'### 👤 用户\s*\n\s*```text\n(.+?)\n```', body, re.S)
    first = m.group(1).strip().replace('\n',' ')[:46] if m else '(无)'
    toc.append(f"- [第 {num} 轮](#第-{num}-轮)：{first}")
toc_md="\n".join(toc)
txt=txt.replace("## 目录\n", "## 目录\n\n"+toc_md+"\n", 1)
open(p,"w",encoding="utf-8").write(txt)
print("TOC 条数:", len(toc))
print(toc_md[:600])
