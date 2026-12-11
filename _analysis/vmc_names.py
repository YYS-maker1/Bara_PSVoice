import sys, re, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B=open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin","rb").read()
words=struct.unpack("<I",B[:4])[0]
code=B[4:4+words*4]
pat=re.compile(rb'(?:sc|ev|ed|sm|kn|mn|ka|mt)[0-9]{6}')
hits=[(m.start(),m.group().decode()) for m in pat.finditer(code)]
print("代码区内 label 名样式命中:",len(hits))
print("前 20:",hits[:20])
# 也看 ASCII 串密度
asc=re.findall(rb'[ -~]{6,}', code)
print("代码区 ASCII 串(>=6):",len(asc),"样例:",[a[:16] for a in asc[:12]])
