p=r"D:\Cyc Rose\Bara_re\_analysis\场景对齐_交接.md"
s=open(p,encoding="utf-8").read()
old="> 大方向：把 PC 复刻版里\"缺配音\"的台词，逐条对齐到 PS2/PSP 的语音记录上，最终产出新的 `JPVoice.map`。"
new=old+"""
>
> 📌 **找不到剧本先看 `_analysis/剧本定位方法.md`**：三个版本的完整剧本已经解好并落盘
> （PS2 `vmc_pairs.tsv` 40,179 行 / PSP `psp_pairs.tsv` 47,000 行 / PC `scene_text\\pc\\*.txt`），
> 那份文件写了怎么解、解出来长什么样、以及怎么验证完整性。"""
assert old in s
open(p,"w",encoding="utf-8",newline="\n").write(s.replace(old,new,1))
print("ok")
