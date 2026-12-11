import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = r"D:\Cyc Rose\Bara_re\_jp\jpvoice.c"
s = open(p, encoding="utf-8", newline="").read()


def sub(a, b):
    global s
    if a not in s:
        print("MISS:", a[:60])
        return
    s = s.replace(a, b, 1)


# 1) PatchEntry 支持可变长度（写 E9 rel32 + NOP 补齐）
sub(
    "static int PatchEntry(BYTE *target, void *stub, const BYTE *sig, int sigLen)\n"
    "{\n"
    "    DWORD old = 0;\n"
    "    BYTE *p;\n"
    "    INT32 rel;\n"
    "\n"
    "    if (!SameBytes(target, sig, sigLen)) return 0;\n"
    "    if (!VirtualProtect(target, PATCH_LEN, PAGE_EXECUTE_READWRITE, &old))\n"
    "        return 0;\n"
    "\n"
    "    p = target;\n"
    "    rel = (INT32)((BYTE *)stub - (p + 5));\n"
    "    p[0] = 0xE9;\n"
    "    *(INT32 *)(p + 1) = rel;\n"
    "    p[5] = 0x90;\n"
    "\n"
    "    VirtualProtect(target, PATCH_LEN, old, &old);\n"
    "    FlushInstructionCache(GetCurrentProcess(), target, PATCH_LEN);\n"
    "    return 1;\n"
    "}",
    "/* len 必须正好落在指令边界上：跳跃板会原样重放这 len 个字节，\n"
    "   切在指令中间（比如 sub esp,160h 只抄了一半）就会让 ESP 被垃圾值减掉。 */\n"
    "static int PatchEntryN(BYTE *target, void *stub, const BYTE *sig, int sigLen, int len)\n"
    "{\n"
    "    DWORD old = 0;\n"
    "    BYTE *p;\n"
    "    INT32 rel;\n"
    "    int i;\n"
    "\n"
    "    if (len < 5) len = 5;\n"
    "    if (!SameBytes(target, sig, sigLen)) return 0;\n"
    "    if (!VirtualProtect(target, (SIZE_T)len, PAGE_EXECUTE_READWRITE, &old))\n"
    "        return 0;\n"
    "\n"
    "    p = target;\n"
    "    rel = (INT32)((BYTE *)stub - (p + 5));\n"
    "    p[0] = 0xE9;\n"
    "    *(INT32 *)(p + 1) = rel;\n"
    "    for (i = 5; i < len; i++) p[i] = 0x90;\n"
    "\n"
    "    VirtualProtect(target, (SIZE_T)len, old, &old);\n"
    "    FlushInstructionCache(GetCurrentProcess(), target, (SIZE_T)len);\n"
    "    return 1;\n"
    "}\n"
    "\n"
    "static int PatchEntry(BYTE *target, void *stub, const BYTE *sig, int sigLen)\n"
    "{\n"
    "    return PatchEntryN(target, stub, sig, sigLen, PATCH_LEN);\n"
    "}",
)

# 2) 诊断钩子默认不装（它们只是观察用，装错一次就能把进程带走）
sub(
    "static int  g_hookPV = 1, g_hookLP = 1, g_hookPC = 1;",
    "static int  g_hookPV = 1, g_hookLP = 1, g_hookPC = 1;\n"
    "/* 观察用的 VoiceCmd 钩子：默认关。它们对功能没有任何贡献，\n"
    "   而且 0x30200 那个函数的前序指令刚好 9 字节，以前按 6 字节打补丁会切坏。 */\n"
    "static int  g_vcprobe = 0;",
)

sub(
    'else if (TrimCmp(key, "hookpc"))     g_hookPC = (int)strtol(val, NULL, 0);',
    'else if (TrimCmp(key, "hookpc"))     g_hookPC = (int)strtol(val, NULL, 0);\n'
    '    else if (TrimCmp(key, "vcprobe"))    g_vcprobe = (int)strtol(val, NULL, 0);',
)

sub(
    "    if (RVA_VOICECMD2 + 16 < img) {\n"
    "        g_tgVC2 = base + RVA_VOICECMD2;\n"
    "        if (SameBytes(g_tgVC2, sigVC2, 12)) {\n"
    "            g_trVC2 = MakeTramp(g_tgVC2, PATCH_LEN);\n"
    "            if (g_trVC2 && PatchEntry(g_tgVC2, (void *)JV_HookVC2, sigVC2, 12)) mask |= 16;",
    "    if (g_vcprobe && RVA_VOICECMD2 + 16 < img) {\n"
    "        g_tgVC2 = base + RVA_VOICECMD2;\n"
    "        if (SameBytes(g_tgVC2, sigVC2, 12)) {\n"
    "            /* push ebp; mov ebp,esp; sub esp,160h = 9 字节，必须整条抄走 */\n"
    "            g_trVC2 = MakeTramp(g_tgVC2, 9);\n"
    "            if (g_trVC2 && PatchEntryN(g_tgVC2, (void *)JV_HookVC2, sigVC2, 12, 9)) mask |= 16;",
)

sub(
    "    if (RVA_VOICECMD + 16 < img) {\n"
    "        g_tgVC = base + RVA_VOICECMD;",
    "    if (g_vcprobe && RVA_VOICECMD + 16 < img) {\n"
    "        g_tgVC = base + RVA_VOICECMD;",
)

open(p, "w", encoding="utf-8", newline="").write(s)
print("done")
