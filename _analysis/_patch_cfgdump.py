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


# 1) 第四个热键 F6：把"声音设置对象"整片打出来，用来找「音声を続ける」的字段
sub(
    "static int  g_hot3 = VK_F7;                 /* stop */",
    "static int  g_hot3 = VK_F7;                 /* stop */\n"
    "static int  g_hot4 = VK_F6;                 /* dump sound-config object */",
)

sub(
    'else if (TrimCmp(key, "hotkey3"))     g_hot3 = (int)strtol(val, NULL, 0);',
    'else if (TrimCmp(key, "hotkey3"))     g_hot3 = (int)strtol(val, NULL, 0);\n'
    '    else if (TrimCmp(key, "hotkey4"))     g_hot4 = (int)strtol(val, NULL, 0);',
)

# 2) dump 函数（放在 ReadVoiceMuted 之后、音量相关区域）
sub(
    "/* 百分比 -> DirectSound 音量（1/100 dB）。实测引擎就是线性 dB：",
    "/* 把「环境设置」里那个声音配置对象整片打出来。\n"
    "   已知字段：+0xF8 = 音声(%)、+0x108 = 音声静音(1=开/0=静音)；\n"
    "   其余（尤其是「音声を続ける」）靠前后两次 dump 对比找。 */\n"
    "static void DumpSndCfg(const char *tag)\n"
    "{\n"
    "    BYTE *base = (BYTE *)g_exe;\n"
    "    void *cg, *snd;\n"
    "    int off;\n"
    "\n"
    "    if (!base) return;\n"
    "    __try {\n"
    "        cg = *(void **)(base + 0x1AE554);\n"
    "        if (!cg) return;\n"
    "        snd = *(void **)((BYTE *)cg + OFF_SNDCFG);\n"
    "        if (!snd) { QLog(tag, -1, \"no sndcfg\"); return; }\n"
    "        for (off = 0xC0; off < 0x140; off += 4) {\n"
    "            DWORD v = *(DWORD *)((BYTE *)snd + off);\n"
    "            char m[64];\n"
    "            wsprintfA(m, \"off=0x%03X v=0x%08X d=%d\", off, v, (int)v);\n"
    "            QLog(tag, off, m);\n"
    "        }\n"
    "    } __except (EXCEPTION_EXECUTE_HANDLER) {\n"
    "        QLog(tag, -2, \"fault\");\n"
    "    }\n"
    "}\n"
    "\n"
    "/* 百分比 -> DirectSound 音量（1/100 dB）。实测引擎就是线性 dB：",
)

# 3) 热键循环里加 F6
sub(
    "        now3 = (BYTE)(GetAsyncKeyState(g_hot3) >> 15);",
    "        now3 = (BYTE)(GetAsyncKeyState(g_hot3) >> 15);\n"
    "        now4 = (BYTE)(GetAsyncKeyState(g_hot4) >> 15);",
)

sub(
    '        if (now3 && !was3) { StopWave(); QLog("STOP", 0, ""); }',
    '        if (now3 && !was3) { StopWave(); QLog("STOP", 0, ""); }\n'
    '        if (now4 && !was4) { DumpSndCfg("CFGDMP"); QLog("CFGDMP", -3, "done (F6)"); }',
)

sub(
    "        was3 = now3;\n        Sleep(40);",
    "        was3 = now3;\n        was4 = now4;\n        Sleep(40);",
)

# 4) 循环里声明 now4/was4
sub(
    "        now1 = (BYTE)(GetAsyncKeyState(g_hot1) >> 15);",
    "        now1 = (BYTE)(GetAsyncKeyState(g_hot1) >> 15);",
)

open(p, "w", encoding="utf-8", newline="").write(s)
print("done")
