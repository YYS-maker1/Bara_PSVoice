
## 追加 2（对齐尝试结果：**不可靠，暂不采用**）

用「说话人 vs ID 前缀 + 字数 vs 时长」做单调 DP 对齐（align_dp.py）：

- 0106 结果：文本↔时长相关 r=0.413，dur = 1.24 + 0.105*chars`n- 前缀→说话人映射**学成了退化解**（ka→光伸 103/103、mn→光伸 23/48），说明
  DP 会用「任意映射」来凑时长，缺乏外部约束 → 这套启发式不可信，**不要用来生成正式映射**
- 结论：**必须拿到真正的配对信号**（解出 .vmc 指令流，或找到一张现成的 文本↔ID 表）

已知别的路都不行：
- 池内顺序配对：已证伪（编号 80% 递增但有乱序、簇跨场景）
- 等量簇 1:1：已证伪（1.8~57 字/秒）
- 时长/字数 DP：r=0.41，退化

→ 下一步只能**逆向 PS2 ELF（SLPM_663.90）里的 .vmc 解释器**，或继续用 .lst 的 label 地址 + WORDCOUNT 硬约束解 opcode→argc 表。

## 追加 3：PS2 ELF 逆向的第一步（已开始，可继续）

SLPM_663.90（1,611,128 字节）ELF32 结构已读：

- 只有一个 PT_LOAD：off=0x1000 va=0x100000 filesz=0x188280 memsz=0x1A892C flags=RWX`n- 换算：VA = fileoff - 0x1000 + 0x100000（va2off 反之）
- 里面确实有脚本加载用的字符串（说明解释器就在这个 ELF 里）：
  - mc\\sys.vmc @file 0x1285A0 / VA **0x2275A0**
  - mc\\op.vmc  @file 0x1285B0 / VA **0x2275B0**
  - .lst @VA 0x287E70、.vtb @VA 0x22D2B8、fs01 @VA 0x22DED0
- ⚠️ **没有直接 LE32 指针引用**（0 处）→ PS2 用 lui/addiu 拼地址，
  要按 MIPS 指令对搜（lui rX,hi + ddiu rX,rX,lo，hi=(va+0x8000)>>16，lo=va&0xFFFF 带符号）

### 下一步具体动作
1. 写 lui/addiu 配对扫描，找出引用 0x2275A0/0x2275B0 的代码位置 = .vmc 加载函数
2. 装 capstone（pip install capstone，走代理）或自写 20 条常用 MIPS 指令解码
3. 反向追到解释器主循环 → 确认 opcode 表 → 解全部 .vmc
4. 生成 (台词, ID) 表 → jpvoice.map`n
（另一条并行路：mc\\sys.vmc/op.vmc 是系统脚本，比章节脚本小得多，
 可以先在它们上面验证解释器行为。）
