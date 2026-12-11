import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = r"D:\Cyc Rose\Bara_re\发布\v1.1.1\安装说明.md"
s = open(p, encoding="utf-8").read()

s = s.replace("语音补丁 v1.1.0", "语音补丁 v1.1.1")

# 在配置文件一节后追加日志说明
anchor = "> **为什么 `vstop` 不推荐设成 `-1`**"
add = """### 关于日志

发布版默认**不写任何日志**：

```ini
verbose=0      ; 0 = 不写日志（默认）；1 = 写 %TEMP%\\JPVoice.log
unmatched=0    ; 0 = 不写未匹配清单（默认）；1 = 写 游戏目录\\JPVoice.unmatched.tsv
```

出问题需要排查时，把这两个改成 `1` 再复现一次，然后把
`%TEMP%\\JPVoice.log`（必要时加上 `JPVoice.unmatched.tsv`）发给作者。
**平时保持 0 就好**——`unmatched=1` 会往游戏目录里持续追加台词原文，只增不减。

"""
i = s.find(anchor)
assert i > 0, "anchor not found"
s = s[:i] + add + s[i:]

open(p, "w", encoding="utf-8", newline="\n").write(s)
print("ok")
