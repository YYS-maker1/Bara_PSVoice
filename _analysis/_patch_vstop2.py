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


# StopOnAdvance 改成也能报告原始值
sub(
    "static int StopOnAdvance(void)\n{\n"
    "    BYTE *base = (BYTE *)g_exe;\n"
    "    void *cg, *snd;\n"
    "    int v;\n"
    "\n"
    "    if (g_vstop >= 0) return g_vstop;\n"
    "    if (!base) return 0;\n"
    "    __try {\n"
    "        cg = *(void **)(base + 0x1AE554);\n"
    "        if (!cg) return 0;\n"
    "        snd = *(void **)((BYTE *)cg + OFF_SNDCFG);\n"
    "        if (!snd) return 0;\n"
    "        v = (int)*(DWORD *)((BYTE *)snd + 0x114);\n"
    "    } __except (EXCEPTION_EXECUTE_HANDLER) {\n"
    "        return 0;\n"
    "    }\n"
    "    return (v & 1) ? 1 : 0;\n"
    "}",
    "/* raw: 返回 +0x114 的原始值（-1 = 读不到）；按位判断见 StopOnAdvance */\n"
    "static int SndCfgRaw114(void)\n"
    "{\n"
    "    BYTE *base = (BYTE *)g_exe;\n"
    "    void *cg, *snd;\n"
    "    int v;\n"
    "\n"
    "    if (!base) return -1;\n"
    "    __try {\n"
    "        cg = *(void **)(base + 0x1AE554);\n"
    "        if (!cg) return -1;\n"
    "        snd = *(void **)((BYTE *)cg + OFF_SNDCFG);\n"
    "        if (!snd) return -1;\n"
    "        v = (int)*(DWORD *)((BYTE *)snd + 0x114);\n"
    "    } __except (EXCEPTION_EXECUTE_HANDLER) {\n"
    "        return -1;\n"
    "    }\n"
    "    return v;\n"
    "}\n"
    "\n"
    "static int StopOnAdvance(void)\n"
    "{\n"
    "    int v;\n"
    "    if (g_vstop >= 0) return g_vstop;\n"
    "    v = SndCfgRaw114();\n"
    "    if (v < 0) return 0;\n"
    "    return (v & 1) ? 1 : 0;\n"
    "}",
)

# AutoLine 里加诊断
sub(
    "    if (g_prevBuf && StopOnAdvance()) {\n"
    "        StopPrevVoice();\n"
    "        QLog(\"VSTOP\", 0, \"advance\");\n"
    "    }",
    "    {\n"
    "        int raw = SndCfgRaw114();\n"
    "        int stop = StopOnAdvance();\n"
    "        char vm[64];\n"
    "        wsprintfA(vm, \"raw=%d bit=%d prev=%s stop=%d\", raw, raw & 1,\n"
    "                  g_prevBuf ? \"y\" : \"n\", stop);\n"
    "        QLog(\"VSTOPCHK\", raw, vm);\n"
    "        if (g_prevBuf && stop) {\n"
    "            StopPrevVoice();\n"
    "            QLog(\"VSTOP\", 0, \"advance\");\n"
    "        }\n"
    "    }",
)

open(p, "w", encoding="utf-8", newline="").write(s)
print("done")
