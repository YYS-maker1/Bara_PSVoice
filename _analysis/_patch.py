import re
p=r"D:\Cyc Rose\Bara_re\_analysis\scene_quiz.py"
s=open(p,encoding="utf-8").read()
s=s.replace('ps2 = parse(os.path.join(A, "scenevoice_ps2.txt"))',
            'ps2 = parse(os.path.join(A, "scenevoice_ps2.txt"), "utf-8")')
s=s.replace('psp = parse(os.path.join(A, "scenevoice_psp.txt"))',
            'psp = parse(os.path.join(A, "scenevoice_psp.txt"), "utf-8")')
open(p,"w",encoding="utf-8",newline="\n").write(s)
print("patched")
