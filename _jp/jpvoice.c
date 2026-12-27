/* JPVoice.dll - inject PS2 (full-voice) audio into the PC build of
 * 薔薇ノ木ニ薔薇ノ花咲ク 復刻版 by calling the game's own voice routines.
 *
 * Rationale: the PC build ships only ~7k of the ~15k recorded lines, but it
 * shares the 8-byte voice-ID namespace ("mn070040") with the PS2 build, and
 * cdvaw\<prefix>.vpk packs are looked up by the first two characters of the
 * ID, so a hand-made cdvaw\mn.vpk is accepted without touching the game.
 *
 * This DLL hooks three internal functions of Bara_re.exe (all __thiscall,
 * one dword argument, callee cleans; RVAs are relative to the image base):
 *
 *   0x029810  PlayVoice      (char *id)     - high-level "play this voice"
 *   0x0FF880  LoadVoicePack  (char *id)     - pack lookup, misses are visible
 *   0x030AF0  PlayChannel    (int channel)  - reads id from this+0x6ED8+ch*64
 *
 * Every intercepted call is logged to %TEMP%\JPVoice.log.  Hot keys replay a
 * voice through either path, so the audio can be heard in game right away:
 *
 *   F9  -> PlayVoice("id")        (default path)
 *   F8  -> PlayChannel on the last used channel (writes the id into the
 *          game's per-channel buffer first)
 *
 * Configuration lives in JPVoice.ini next to this DLL:
 *
 *   [voice]
 *   id=mn070040        ; voice replayed by the hot keys
 *   hotkey=120         ; F9 (VK code, decimal or 0x hex)
 *   hotkey2=119        ; F8
 *   verbose=1          ; log every intercepted call
 *   subst=0            ; 1 = replace '!' placeholder lines, in sequence order
 *   sequence=          ; comma separated ids, consumed by subst
 *   mixdump=0          ; 1 = 把我们语音播放窗口内的 44.1k 混音流整段 dump 到
 *                      ;     %TEMP%\JPVoice.mix\*.raw（排查"多出来的尾音"）
 *
 * Nothing in the game directory is modified; delete the DLL (and the added
 * cdvaw packs) to uninstall.
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <tlhelp32.h>
#include <math.h>
#include <mmsystem.h>
#include <stdlib.h>
#include <stdio.h>
#include <intrin.h>

#define DR_FLAC_NO_STDIO
#include "dr_flac.h"
/* Grey/white/red rose frames extracted from the game's 活動写真 table asset
   dwq\sys\ta_sigunaru1.dwq (frames 0, 1, 3, 29x31, premultiplied RGBA). */
#include "jpvoice_rose.inc"

/* ------------------------------------------------------------------ */
/* embedded sample (voice_mn070040.wav, PCM 48k mono 16 bit)           */
/* ------------------------------------------------------------------ */

#define IDR_WAVE1  101

/* ------------------------------------------------------------------ */
/* layout constants                                                    */
/* ------------------------------------------------------------------ */

#define RVA_PLAYVOICE  0x029810u
#define RVA_LOADPACK   0x0FF880u
#define RVA_PLAYCHAN   0x030AF0u
/* Ogg 读取的 64 字节固定截断：0x4ffd30 `sub edi,0x5c` 的 imm8（0x5c=92）。
   改成 0x1c(28) 后读量 = size-16-28 = Ogg 全长（截断 0，读满整条流）。
   size = 44(WAV 头) + Ogg 流长，故 size-44 = Ogg 流长（见 g_oggFix）。 */
#define RVA_OGGREAD    0x0FFD32u

/* 干净根修（route B）：把解码器 0x522d70 的 EOS 判断提前到"解包(pagein)之前"。
   读满 Ogg 后 EOS 页也会被读进页缓冲 [esi+0x1a0]，但在 pagein(0x525f20)/
   解包(0x5262e0) 之前就拦下 → EOS 页里的静音 padding 不会被解 → 长句不溢出、
   短句也解满 data。三个 patch 点：
   - 0x522da4 `jns +0x0D`(读页成功后跳 pagein) 改成 `jns 0x522d68`；
   - 0x522d68（函数入口前 8 字节 int3 padding）放 `jmp cave`；
   - 0x55bf38（15 字节 int3 padding）放 EOS 检查：test [ebx+5],4 / jne 结束 / jmp pagein。
   注：0x522da4 时刻 ebx 仍是页缓冲指针 [esi+0x1a0]（0x525d80 调用不破坏 ebx）。 */
#define RVA_DEC_JNS    0x122DA4u
#define RVA_DEC_STUB   0x122D68u
#define RVA_DEC_CAVE   0x15BF38u
#define RVA_DEC_END    0x122FD2u   /* 0x522fd2：EOS 结束处理入口 */
#define RVA_DEC_PAGEIN 0x122DB3u   /* 0x522db3：pagein(0x525f20) 入口 */

/* route B 补充（2026-12-13 方案 C）：pz 包有 199 条语音 data(=真实时长) <
   最后一个非 EOS 页 granule（granule 虚增了静音 padding）。已把这 199 条的
   WAV 头 data 字段改成 granule（离线改 pz.vpk，padding 实测全静音），所以
   读满 + EOS 提前后解码输出 = granule = data，不再越界，不用设 pcm_total。
   这里只剩：解码前 memset(dp,0,data)，让原生包（data=EOS granule>last_non）
   尾部未解出的部分保持静音（否则是复用缓冲里上一条 PCM 的残留 → 尾音）。
   0x4ffd4d `call 0x522a00` 前插 memset；新 data 在 [ebp-0x60]（fread(8) 读入
   的 WAV data chunk size，字节）。 */
#define RVA_ZERO_JMP   0x0FFD4Du   /* 0x4ffd4d：call 0x522a00 → jmp cave */
#define RVA_ZERO_CAVE  0x00BF74u   /* 0x40bf74：28 字节 int3 padding，清零 cave */

/* per-channel voice id buffer inside the game object */
#define OFF_CHANID     0x006ED8u
#define CHANID_STRIDE  0x40
#define CHAN_MAX       64

#define PATCH_LEN      6            /* whole instructions in every prologue */
#define ID_MAX         16           /* voice ids are 8 chars + NUL */

#define QCAP           4096
#define QLEN           128

/* ------------------------------------------------------------------ */
/* state                                                               */
/* ------------------------------------------------------------------ */

static HINSTANCE g_inst;
static HMODULE   g_exe;
static DWORD     g_t0;
static char      g_logPath[MAX_PATH];
static char      g_iniPath[MAX_PATH];

static void *g_trPV, *g_trLP, *g_trPC;      /* trampolines */
static BYTE *g_tgPV, *g_tgLP, *g_tgPC;      /* hooked entry points */

static volatile LONG g_audioMgr;            /* this of LoadVoicePack  */
static volatile LONG g_gameObj;             /* this of PlayVoice/PlayChannel */
static volatile LONG g_pvThis;              /* this seen at PlayVoice */
static volatile LONG g_lastCh = -1;         /* last channel PlayChannel saw */
static volatile LONG g_installed;           /* bitmask of live hooks */

static char g_cfgId[ID_MAX] = "mn070040";
static char g_cfgWav[MAX_PATH] = "";        /* optional external PCM wav */
static int  g_hot1 = VK_F9;                 /* play patched voice */
static int  g_hot2 = VK_F8;                 /* try the game's own engine */
static int  g_hot3 = VK_F7;                 /* stop */
static int  g_hot4 = VK_F6;                 /* dump sound-config object */
static int  g_verbose = 0;   /* 默认关：发布版不写日志；排错时 ini 里设 1 */
static int  g_subst = 0;
static int  g_native = 0;    /* 1 = 让引擎自己播 cdvaw\pz.vpk（原生通道） */
/* pvself=1（默认）：引擎侧要求播 pz*（现在唯一的来源是**履历里点 ♪**）时，
   不再进引擎的 PlayVoice，改成我们自己 waveOut 播（方案 B，见 JV_OnPlayVoice）。
   native=1 时这个开关不起作用（那条路本来就该让引擎播）。 */
static int  g_pvSelf = 1;
static int  g_f8mode = 2;   /* F8 走哪条：2=通道注入(CallPC) 1=PlayVoice(CallPV) 0=自己播 */
static int  g_btrace = 0;     /* ini btrace=N：从文本钩子打 N 份引擎调用栈（逆向用） */
static int  g_btraceN = 0;
static int  g_blId = 1;       /* blid=1：把 pzNNNNNN 写进引擎的履历 voice id 表 */
/* 環境設定 overlay 的两个开关（红=开，白=关）。它们只当运行时闸门用：
   g_bgmPolicy / g_recPlay 仍保持 1 以便随时切回来。界面点击会写回
   JPVoice.ini 的 newbgm= / newvoice=，下次启动保持上一次选择。 */
static volatile LONG g_newBgm = 1;   /* 0 = 不注入 PS BGM、不压 PC BGM 命令 */
static volatile LONG g_newVoice = 1; /* 0 = 不播补丁新增语音、不写履历 pz 音符 */
/* arm=N：原生播放时，除了写通道 id 槽，再照引擎自己 arm 一条语音的做法补记账。
   引擎的 arm（实测 25ms 采样，13 次原生语音完全一致）只写三样：
       [obj+0x6ED8+ch*40] = id 槽
       [obj+0x76D4+ch*4]  = 1        （帧回调 0x4318D0 每帧 dec；>0 时 0x42E1C0 会去播）
       [obj+0x6DCC]       = 这条语音的记录指针
   做成位掩码，方便二分出到底是哪一笔让「自動字幕送り」等我们的语音：
       arm=1 两笔都写 / arm=2 只写 0x6DCC / arm=4 只写 0x76D4
   默认 0：纯实验开关，不生效就设回 0，行为与以前完全一致。 */
static int  g_armVoice = 0;
/* autowait=1（默认）：原生播放时把引擎的"语音剩余毫秒"顶上去，
   让「自動字幕送り」也等我们的补丁语音。见 PzDurMs/AutoWaitBump 的注释。 */
static int  g_autoWait = 1;
/* 补丁语音放完之后，再等多久才自动翻到下一句（毫秒）。
   下标 0..4 = 「自動送り速度」最低..最高 5 档；ini 的 speedwait1..5 可改。
   默认 500 / 400 / 300 / 200 / 100（最快档 100ms，最慢档 500ms）。 */
static int  g_speedWait[5] = { 500, 400, 300, 200, 100 };
/* 补丁语音的"自动翻页等待"保持到什么时候（tick）。worker 每 40ms 把
   [场景对象+0x10810 / +0x1067C] 的剩余时间顶回"还剩多少"，
   因为实测引擎在某些帧会把它改回去，单次写不够稳。 */
static volatile LONG g_waitUntil;
static volatile LONG g_waitDur;
/* +0x10810 的独立倒计时：原生语音给它的是 时长 + autoMessageVoiceLastWait，
   与 +0x1067C 的 时长 + voiceLastWait[速度档] 不是同一个值。 */
static volatile LONG g_waitUntil2;
static volatile LONG g_waitDur2;
static volatile LONG g_voiceTick;   /* 上一条补丁语音开播的时刻（诊断"等了多久才翻页"） */
static volatile LONG g_curLineLen;  /* 最近一次 compose 出来的这一行有多少字节（cp932） */

/* ---- 硬件「写入」断点（纯调试用，默认关：bpoff=-1）-------------------------
   游戏是 32 位，我们的 Python 是 64 位，外部调试器没法附加（跨位数不支持），
   所以在进程内自己做：
     · AddVectoredExceptionHandler 收 EXCEPTION_SINGLE_STEP；
     · 给本进程所有线程设 DR0 = CGame+off、DR7 = 写断点(4 字节)。
   命中时打一行 `BP <n> eip=... rva=...`（EIP 是**触发写的那条指令的下一条**），
   并用 Dr6=0 清掉标志，否则会反复触发。
   用途：像 CGame+0x7360（实测在"引擎语音播完"那一刻 +1）这种字段，
   挂上去就能知道"播完"到底是哪段代码在写。 */
#define BP_RING 128
#define BP_MAX 4
static int       g_bpOff[BP_MAX];       /* 相对 CGame 的偏移；0 个 = 不开 */
static int       g_bpCnt;
static DWORD     g_bpExecRva[BP_MAX];   /* bpexec=RVA,...：在这些地址上挂**执行**断点 */
static int       g_bpExecCnt;
static int       g_bpKind[BP_MAX];      /* 0 = 数据读写(4 字节)，1 = 执行 */
static volatile LONG g_bpExecArmed;
static int       g_bpChain[2];          /* bpchain=off1,off2：抓到 esi 后接续盯 esi+off */
static int       g_bpChainN;
static volatile LONG g_bpArmed;
static DWORD_PTR g_bpAddr[BP_MAX];
static volatile LONG g_bpN;
static PVOID     g_bpVeh;
static DWORD     g_bpEip[BP_RING];
/* 引擎给它自己语音设的音量，按"语音ID前缀"记（ka/kn/mn/... 同一角色可能有多个前缀）。
   这样补上去的语音也能跟着「登場人物別音声」走：引擎刚为某角色设过的音量直接复用。 */
/* 语音 ID 前缀 -> 角色分组。来源：JPVoice.map 里 28,617 行"台词说话人 + ID 前缀"统计
   （kn 2660/ka 758 都是要；mn/mt 光伸；my/ma 真弓；h1/ho 抱月；a1/az あずさ；nz/nr 憲実；m1/mi 幹彦；h2/sh 繁）。
   **注意这套编号是我们自己的**（和 JPVoice.chara 表里的一致，用于"学到的分量"那张表）。
   引擎的角色号（= 设置页格子顺序）另见 CharaEngIdxOfPrefix()。 */
static const struct { char p[4]; int grp; } g_prefGrp[] = {
    {"ka", 0}, {"kn", 0},
    {"m1", 1}, {"mi", 1},
    {"az", 2}, {"a1", 2}, {"69", 2}, {"70", 2},
    {"ho", 3}, {"h1", 3}, {"h5", 3}, {"48", 3},
    {"sh", 4}, {"h2", 4},
    {"ma", 5}, {"my", 5},
    {"mt", 6}, {"mn", 6},
    {"nr", 7}, {"nz", 7}, {"35", 7},
};
static void SeedOneChara(void);
static void LoadSeedTable(void);
static int BlIdWrite(unsigned src, const char *vid, int chap, int rec);
static void BlIdBind(const char *why);
static int BlIdCheck(DWORD_PTR obj);          /* 定义在下面；BlLineOfSrc 先用它 */

/* 履历 ♪：本场景内"已经写过 id 槽"的 (章,条号)——同一句被折成两屏时只画一个 ♪。
   注意必须跟着**追忆对象**走：Ctrl 快进时也会被当成"整屏重刷"，那时写进的是当时那个
   对象的 id 表；等真正打开追忆，引擎会新建一个对象（id 表是新的），旧记录不作数。
   所以对象指针一变就清空。 */
#define BL_WD_MAX 512
/* 2026-12-17：去重键必须带**行号**。
   只在 "同一条记录的折行第二屏" 时跳过——那种情况下两个行号相邻。
   活动写真重放同一场景、或者履历页整体平移时，同一个 (章,条号) 会出现在
   一个很远的**新行号**上，而那个新槽是空的；如果只按 (章,条号) 去重，
   就会像用户报的那样：旧句全没 ♪，只有最新一句有。 */
#define BL_WD_NEAR 4
static int g_blWdC[BL_WD_MAX], g_blWdR[BL_WD_MAX], g_blWdIdx[BL_WD_MAX];
static int g_blWdN;
static DWORD_PTR g_blWdObj;
static volatile LONG g_blObj;              /* CCommonBackLog 实例（定义在下面） */

static void BlWdSync(void)
{
    if ((DWORD_PTR)g_blObj != g_blWdObj) {
        g_blWdObj = (DWORD_PTR)g_blObj;
        g_blWdN = 0;
    }
}

static int BlIdAlready(int chap, int rec, int idx)
{
    int i, d;
    BlWdSync();
    if (idx < 0) return 0;
    for (i = 0; i < g_blWdN; i++)
        if (g_blWdC[i] == chap && g_blWdR[i] == rec) {
            d = g_blWdIdx[i] - idx;
            if (d < 0) d = -d;
            return d <= BL_WD_NEAR;
        }
    return 0;
}

static void BlIdRemember(int chap, int rec, int idx)
{
    int i, d;
    BlWdSync();
    if (idx < 0) return;
    for (i = 0; i < g_blWdN; i++)
        if (g_blWdC[i] == chap && g_blWdR[i] == rec) {
            d = g_blWdIdx[i] - idx;
            if (d < 0) d = -d;
            if (d > BL_WD_NEAR) g_blWdIdx[i] = idx;   /* 新页/新行号：记住这一格 */
            return;
        }
    if (g_blWdN >= BL_WD_MAX) return;
    g_blWdC[g_blWdN] = chap;
    g_blWdR[g_blWdN] = rec;
    g_blWdIdx[g_blWdN] = idx;
    g_blWdN++;
}

static int GroupOfPrefix(const char *p)
{
    int i;
    if (!p || !p[0] || !p[1]) return -1;
    for (i = 0; i < (int)(sizeof(g_prefGrp) / sizeof(g_prefGrp[0])); i++)
        if (g_prefGrp[i].p[0] == p[0] && g_prefGrp[i].p[1] == p[1]) return g_prefGrp[i].grp;
    return -1;
}

#define CHARVOL_MAX 24
static struct { int grp; LONG vol; } g_charaVol[CHARVOL_MAX];
static int  g_charaVolN;
static char g_chanId[9];              /* 引擎最近一次播的完整语音 ID */
static char g_charaPath[MAX_PATH];     /* JPVoice.chara 路径 */
static char g_chanPrefix[4];        /* 引擎最近一次播的语音前缀 */
static volatile LONG g_chanTick;
static char g_pzOrigId[16];
/* 角色音量"预热"：启动后静默播一遍每个角色的一条原版语音（音量强制 -10000 听不到），
   从引擎那里读回它给该角色算的音量，记下"角色分量"（已扣掉音声滑条那部分）。 */
#define CHARA_MAX 16
static int  g_charaComp[CHARA_MAX];      /* 角色分量（1/100 dB） */
static int  g_charaCompOk[CHARA_MAX];
/* chseed=1 才会做"静默预热测量角色分量"。默认 **0**：
   实测这条路测不出东西 —— 我们自己 CallPC 播一条种子语音时，引擎并不会按角色重算音量
   （它给的是通道记录里的旧值/0），所以 comp 恒为 0，却会把"已测准"标记上，
   反而把 `g_charaVol`（观察引擎真实语音得到的表）挡住。角色音量改由后者提供。 */
static int  g_chSeed = 0;
static int  g_seedGrp = -1;
static void *g_seedBuf;
static volatile LONG g_seedTick;
static char g_seedIds[CHARA_MAX][9];
static int  g_collectChara = 1;          /* 1 = 继续从引擎播的原版语音里学习 */
static void *g_ourBuf;              /* 我们那个 pz 缓冲 */
static void *g_lastPzBuf;           /* 上一条 pz 语音用的静态缓冲（连点时先停掉它） */
/* 引擎上一次"播了一句原生语音"的时刻。补丁语音紧跟在同一行后面播时，
   用它来判断"这一行本来就有配音"，从而不再补一句（0105 第 2352 行）。 */
static volatile LONG g_engVoiceTick;
static DWORD g_ourBytes;            /* 它创建时声明的字节数（用来判断地址有没有被复用） */
static void *g_prevBuf;             /* 上一条我们播过的缓冲（换句时要停掉） */
/* 引擎自己的原生语音（22050 单声道）当前/最近用的 DirectSound 缓冲。
   补丁语音开播前要把它停掉，否则"上一句原生 + 下一句补丁"会叠音。
   只在 DS 缓冲钩子装上的时候才有值。 */
static void *g_nativeBuf;
static volatile LONG g_nativeBufTick;
static int   g_stopNative = 1;      /* ini stopnative=0 可关（默认开） */
/* ---- DirectSound 缓冲登记表（按"创建序号"识别，不能只看指针）---------------
   引擎会复用缓冲地址：44.1k 立体声混音流的缓冲释放后，我们自己的语音缓冲可能
   正好落在同一个地址，于是"按指针匹配"会把语音缓冲当成混音流
   （日志里 `MIX ... 380496: 0 0 0` 就是这么来的，采样还只有前 4096 个样本）。
   所以每个 CreateSoundBuffer 都记一条快照：创建序号 + 大小 + flags + 格式；
   同一地址再次创建时**就地覆盖**并拿一个新序号，Lock 时只认"该地址最近一次创建"。 */
#define BUFREG_MAX   64
#define BUFK_OTHER   0
#define BUFK_MIX     1          /* 引擎 44.1kHz 立体声混音流（软件混音的输出） */
#define BUFK_VOICE   2          /* 引擎自己的 22050 单声道语音缓冲 */
typedef struct {
    void  *buf;
    DWORD  seq;                 /* 创建序号，1 起单调递增 */
    DWORD  bytes;               /* dwBufferBytes 快照 */
    DWORD  flags;
    WORD   tag, ch, rate, bits;
    DWORD  born;                /* 创建时刻 */
    DWORD  locks;               /* 被 Lock 的次数 */
    int    kind;
} BUFREG;
static BUFREG g_reg[BUFREG_MAX];
static int    g_regN;
static DWORD  g_bufSeq;
static int    g_mixDump;            /* ini: mixdump=1 → 整段 dump 混音流 */
static DWORD  g_mixDumpBytes;       /* 已 dump 字节数，别把盘写满 */
static int    g_pzDump;             /* ini: pzdump=1 → 整段 dump 引擎填给我们的缓冲 */
static DWORD  g_pzDumpBytes;
/* ini: oggfix=1 → 干净根修（route B + 方案 C），三处一起生效：
   ① 0x4ffd30 读 Ogg 截断 64→0（读满整条流，见 RVA_OGGREAD）；
   ② 0x522d70 把 EOS 判断提前到解包(pagein)之前（见 RVA_DEC_*）；
   ③ 0x4ffd4d 解码前 memset 输出缓冲（原生包尾部保持静音，见 RVA_ZERO_*）。
   前提：pz.vpk 那 199 条 data<granule 已离线改成 data=granule（padding 实测全静音），
   所以读满 + EOS 提前后解码 = granule = data，不越界、不用设 pcm_total。
   **默认 0（关）**：实机"读满 + EOS 提前"本身还会在 chap105 rec345/347 附近
   0xc0000374/0xc0000005 崩溃（根因未定位，见交接 §6.15~§6.17），所以发布版
   走 0 = 引擎原样 64 截断 + PzStaleCut 兜底（已实机验证短句尾音干净、不误伤、不崩）。 */
static int    g_oggFix = 0;
#define MIXDUMP_LIMIT (256u * 1024u * 1024u)
#define MIX_WATCH_MS  6000          /* 我们开播之后观察多久 */
static volatile LONG g_watchTick;   /* 观察窗口起点（我们开播的时刻） */
static int   g_snapN;               /* 已经取过几个延时快照 */
static const DWORD g_snapAt[3] = { 300, 1000, 2000 };
typedef HRESULT (__stdcall *PFN_STOP_FWD)(void *);
typedef HRESULT (__stdcall *PFN_GETSTAT_FWD)(void *, DWORD *);
static void *OrigOf(void *self, int slot);
static BUFREG *RegFind(void *buf);          /* 见混音流观察一节 */
static void PzDump(const void *p, DWORD len);
static void PzChkScan(void);          /* §3.1 诊断：worker 里查 pz 缓冲有没有被改写 */
static void SnapshotOurBuffer(const char *suffix);
static volatile LONG g_ourTick;      /* 它是什么时候建的 */         /* 我们这次补的那句原本的语音 ID */


typedef USHORT (WINAPI *PFN_BT2)(ULONG, ULONG, PVOID *, PULONG);
static PFN_BT2 g_btFn;
typedef ULONG_PTR (WINAPI *PFN_TXC)(void);
static PFN_TXC g_txc;
/* JPShim.dll: the LPCSTR the engine handed to TextOutA for the glyph that is
   being delivered to us right now.  0 when the shim does not export it. */
typedef ULONG_PTR (WINAPI *PFN_TXP)(void);
static PFN_TXP g_txp;
static char g_seq[64][ID_MAX];
static int  g_seqN = 0;
static int  g_seqI = 0;

static HWAVEOUT g_hwo;
static WAVEHDR  g_hdr;
static BOOL     g_hdrPrep;
static CRITICAL_SECTION g_waveCs;            /* 保护 g_hwo/g_hdr/g_pcmBuf（主线程与 Worker 都会 Stop/Play） */
static BOOL g_waveCsOk;
static BYTE    *g_pcmBuf;                    /* buffer we own, or NULL */
static DWORD    g_playTick;                  /* 本块 waveOut 开播时刻（WAVSTOP 用） */
static DWORD    g_playLen;                   /* 本块字节数（0 = 还没播过） */
static DWORD    g_playRate;                  /* 本块实际采样率（vpk=48k / pak=24k） */
static char     g_dllDir[MAX_PATH];

static char g_q[QCAP][QLEN];
static volatile LONG g_qh, g_qt;
static CRITICAL_SECTION g_cs;
static BOOL g_csOk;

/* ------------------------------------------------------------------ */
/* tiny helpers                                                        */
/* ------------------------------------------------------------------ */

/* 引擎在少数入口上会塞非指针值当参数（实测 RVA 0x2FAD0 那次 a1=0x00000002，
   发生在"写真入手"那段），直接解引用就 AV。先粗筛地址范围，再用 SEH 兜底：
   钩子只是观察用的，宁可少记一行日志，也不能把游戏带下去。 */
static int PlausiblePtr(const void *p)
{
    SIZE_T v = (SIZE_T)p;
    return v >= 0x10000 && v < 0x7FFF0000;
}

static int SafeLen(const char *src, int cap, int scan)
{
    volatile int i = 0;

    if (!src || cap < 2 || scan < 1 || !PlausiblePtr(src)) return 0;
    __try {
        for (i = 0; i < cap - 1 && i < scan; i++)
            if (src[i] == 0) break;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return 0;
    }
    return i;
}

static void SafeCopy(char *dst, const char *src, int cap, int scan)
{
    int n;

    if (!dst || cap < 1) return;
    dst[0] = 0;
    n = SafeLen(src, cap, scan);
    if (n <= 0) return;
    __try {
        memcpy(dst, src, (size_t)n);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        dst[0] = 0;
        return;
    }
    dst[n] = 0;
}

static int SameBytes(const BYTE *a, const BYTE *b, int n)
{
    int i;
    for (i = 0; i < n; i++)
        if (a[i] != b[i]) return 0;
    return 1;
}

/* ------------------------------------------------------------------ */
/* log queue (filled from game threads, flushed from the worker)        */
/* ------------------------------------------------------------------ */

static void QLog(const char *kind, int arg, const char *id)
{
    LONG h;
    int n;
    char *s;

    if (!g_csOk) return;
    /* 发布版默认 verbose=0：一行日志都不写（连日志文件都不建）。
       排错时把 JPVoice.ini 的 verbose 改成 1 即可恢复全部记录。 */
    if (!g_verbose) return;
    EnterCriticalSection(&g_cs);
    h = g_qh;
    if ((ULONG)(h - g_qt) < QCAP) {
        s = g_q[h % QCAP];
        n = wsprintfA(s, "%lu\t%s\t%d\t", (unsigned long)(GetTickCount() - g_t0),
                      kind, arg);
        if (n < 0) n = 0;
        if (n > QLEN - 2) n = QLEN - 2;
        if (id) lstrcpynA(s + n, id, QLEN - n - 1);
        else s[n] = 0;
        g_qh = h + 1;
    }
    LeaveCriticalSection(&g_cs);
}

static void FlushLog(void)
{
    HANDLE h;
    if (!g_csOk || g_qh == g_qt) return;

    h = CreateFileA(g_logPath, FILE_APPEND_DATA,
                    FILE_SHARE_READ | FILE_SHARE_WRITE, NULL,
                    OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return;

    for (;;) {
        char buf[4096];
        DWORD used = 0;
        EnterCriticalSection(&g_cs);
        while (g_qt != g_qh && used + QLEN + 2 < sizeof(buf)) {
            const char *s = g_q[g_qt % QCAP];
            DWORD l = (DWORD)lstrlenA(s);
            memcpy(buf + used, s, l);
            used += l;
            buf[used++] = '\r';
            buf[used++] = '\n';
            g_qt++;
        }
        LeaveCriticalSection(&g_cs);
        if (used) {
            DWORD w = 0;
            WriteFile(h, buf, used, &w, NULL);
        }
        if (g_qt == g_qh) break;
    }
    CloseHandle(h);
}

/* ------------------------------------------------------------------ */
/* trampolines and the three entry stubs                                */
/* ------------------------------------------------------------------ */

/* the copied prologue runs, then we jump back past the patched bytes */
static void *MakeTramp(BYTE *target, int len)
{
    BYTE *mem = (BYTE *)VirtualAlloc(NULL, 64, MEM_COMMIT | MEM_RESERVE,
                                     PAGE_EXECUTE_READWRITE);
    if (!mem) return NULL;
    memcpy(mem, target, (size_t)len);
    mem[len] = 0xE9;
    *(INT32 *)(mem + len + 1) = (INT32)((target + len) - (mem + len + 5));
    FlushInstructionCache(GetCurrentProcess(), mem, (SIZE_T)(len + 5));
    return mem;
}

/* len 必须正好落在指令边界上：跳跃板会原样重放这 len 个字节，
   切在指令中间（比如 sub esp,160h 只抄了一半）就会让 ESP 被垃圾值减掉。 */
static int PatchEntryN(BYTE *target, void *stub, const BYTE *sig, int sigLen, int len)
{
    DWORD old = 0;
    BYTE *p;
    INT32 rel;
    int i;

    if (len < 5) len = 5;
    if (!SameBytes(target, sig, sigLen)) return 0;
    if (!VirtualProtect(target, (SIZE_T)len, PAGE_EXECUTE_READWRITE, &old))
        return 0;

    p = target;
    rel = (INT32)((BYTE *)stub - (p + 5));
    p[0] = 0xE9;
    *(INT32 *)(p + 1) = rel;
    for (i = 5; i < len; i++) p[i] = 0x90;

    VirtualProtect(target, (SIZE_T)len, old, &old);
    FlushInstructionCache(GetCurrentProcess(), target, (SIZE_T)len);
    return 1;
}

static int PatchEntry(BYTE *target, void *stub, const BYTE *sig, int sigLen)
{
    return PatchEntryN(target, stub, sig, sigLen, PATCH_LEN);
}

/* raw callers: they run the original prologue through the trampoline */
__declspec(naked) int __stdcall CallPV(void *self, const char *id)
{
    __asm {
        mov  ecx, dword ptr [esp+4]
        push dword ptr [esp+8]
        call dword ptr [g_trPV]
        ret  8
    }
}

__declspec(naked) int __stdcall CallLP(void *mgr, const char *id)
{
    __asm {
        mov  ecx, dword ptr [esp+4]
        push dword ptr [esp+8]
        call dword ptr [g_trLP]
        ret  8
    }
}

__declspec(naked) int __stdcall CallPC(void *obj, int ch)
{
    __asm {
        mov  ecx, dword ptr [esp+4]
        push dword ptr [esp+8]
        call dword ptr [g_trPC]
        ret  8
    }
}

/* C handlers (cdecl: two dword arguments) */
int __cdecl JV_OnPlayVoice(void *self, const char *id);
int __cdecl JV_OnLoadPack(void *mgr, const char *id);
int __cdecl JV_OnPlayChannel(void *obj, int ch);
static void StopWave(void);
static void StopPrevVoice(void);
static void StopNativeVoice(void);
static void BgmOnLine(int chap, int rec);
static void BgmQueueDrop(void);
/* 定义在下面（2797）：拦 pz* 的时候要用，先声明 */
static int PlayPakEntry(int entry, int *outSamples);
/* 直接从 cdvaw\pz.vpk 解 Ogg 原声（stb_vorbis）—— 不再经过 IMA 重打包 */
extern int stb_vorbis_decode_memory(const unsigned char *mem, int len,
                                    int *channels, int *sample_rate, short **output);
extern void free(void *p);
static int  g_oggPlay = 1;                  /* ini oggplay=1（默认）：直接解 pz.vpk 的 Ogg */
static int  g_flacPlay = 0;                 /* ini flacplay=1：优先解 pzflac.vpk 的无损 FLAC */
static int PlayEntryAudio(int entry, int *outSamples);
static int PlayVpkEntry(int entry, int *outSamples);
static int PlayFlacEntry(int entry, int *outSamples);
/* tentative 定义：真定义在 pak 那一节（约 2700 行），这里只是让 2359 那段的日志能引用 */
static int g_pakRate;
/* PlayVoice 钩子里记下的"调用者返回地址"：用来找**谁**要放这条 id（履历 ♪ 的逆向） */
static DWORD g_pvRet;

/* The stubs replace the whole function entry: they save the registers the
 * original prologue would have touched, call the handler (which performs the
 * real call through the trampoline) and then return to the game exactly like
 * the original function did - __thiscall cleans its own dword argument, so
 * every stub ends with "ret 4" and the original eax is handed back.
 *
 * cdecl pushes the LAST argument first: handler(ob, arg) needs "push arg"
 * then "push ob".  Getting this backwards hands the handler (id, this),
 * which then calls the original with a string pointer in ecx - that is the
 * 0x30B23 crash seen when PlayChannel first got invoked. */
__declspec(naked) void JV_HookPV(void)
{
    __asm {
        pushfd
        pushad
        mov  ecx, dword ptr [esp+36]      /* 调用者的返回地址（谁要求放这条 id） */
        mov  dword ptr [g_pvRet], ecx
        mov  eax, dword ptr [esp+24]      /* saved ecx  = self */
        mov  edx, dword ptr [esp+40]      /* stack arg  = id   */
        push edx
        push eax
        call JV_OnPlayVoice
        add  esp, 8
        mov  dword ptr [esp+28], eax      /* hand eax back through popad */
        popad
        popfd
        ret  4
    }
}

__declspec(naked) void JV_HookLP(void)
{
    __asm {
        pushfd
        pushad
        mov  eax, dword ptr [esp+24]
        mov  edx, dword ptr [esp+40]
        push edx
        push eax
        call JV_OnLoadPack
        add  esp, 8
        mov  dword ptr [esp+28], eax
        popad
        popfd
        ret  4
    }
}

/* ---- 观察钩子：引擎"每句台词"的正规入口 (RVA 0x2FAD0) ------------------
   只记录参数、不改行为：pushad 保存现场 → 打日志 → 直接跳进 trampoline 执行原码。
   目的：搞清楚它的 this / 两个栈参数到底是什么，才好让我们也走这条正规流程。 */
static void *g_tgVC, *g_trVC;
static const BYTE sigVC[12] = { 0x55, 0x8B, 0xEC, 0x83, 0xEC, 0x30, 0x53, 0x56, 0x57, 0x8B, 0x7D, 0x0C };
#define RVA_VOICECMD 0x2FAD0

static void __cdecl JV_OnVoiceCmd(void *self, void *a1, void *a2)
{
    char m[160];
    char t[160];
    volatile int ok;

    wsprintfA(m, "self=%p a1=%p a2=%p", self, a1, a2);
    QLog("VCMD", 0, m);
    if (PlausiblePtr(a1)) {
        ok = 0;
        __try {
            wsprintfA(t, "a1[0]=%X a1[1]=%X a1[2]=%X",
                      ((DWORD *)a1)[0], ((DWORD *)a1)[1], ((DWORD *)a1)[2]);
            ok = 1;
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            ok = 0;
        }
        if (ok) QLog("VCMD-A1", 0, t);
    }
    if (PlausiblePtr(a2)) {
        ok = 0;
        __try {
            wsprintfA(t, "a2[0]=%X a2[1]=%X", ((DWORD *)a2)[0], ((DWORD *)a2)[1]);
            ok = 1;
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            ok = 0;
        }
        if (ok) QLog("VCMD-A2", 0, t);
    }
}

static void *g_tgVC2, *g_trVC2;
static const BYTE sigVC2[12] = { 0x55, 0x8B, 0xEC, 0x81, 0xEC, 0x60, 0x01, 0x00, 0x00, 0xA1, 0x04, 0x40 };
#define RVA_VOICECMD2 0x30200

static void __cdecl JV_OnVoiceCmd2(void *self, void *a1, void *a2)
{
    char m[160];
    char t[160];
    volatile int ok;

    wsprintfA(m, "self=%p a1=%p a2=%p", self, a1, a2);
    QLog("VCMD2", 0, m);
    if (PlausiblePtr(a1)) {
        ok = 0;
        __try {
            wsprintfA(t, "a1[0]=%X a1[1]=%X a1[2]=%X",
                      ((DWORD *)a1)[0], ((DWORD *)a1)[1], ((DWORD *)a1)[2]);
            ok = 1;
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            ok = 0;
        }
        if (ok) QLog("VCMD2-A1", 0, t);
    }
    if (PlausiblePtr(a2)) {
        ok = 0;
        __try {
            wsprintfA(t, "a2[0]=%X a2[1]=%X", ((DWORD *)a2)[0], ((DWORD *)a2)[1]);
            ok = 1;
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            ok = 0;
        }
        if (ok) QLog("VCMD2-A2", 0, t);
    }
}

__declspec(naked) void JV_HookVC2(void)
{
    __asm {
        pushfd
        pushad
        mov  eax, dword ptr [esp+24]
        mov  edx, dword ptr [esp+40]
        mov  ebx, dword ptr [esp+44]
        push ebx
        push edx
        push eax
        call JV_OnVoiceCmd2
        add  esp, 12
        popad
        popfd
        jmp  dword ptr [g_trVC2]
    }
}

__declspec(naked) void JV_HookVC(void)
{
    __asm {
        pushfd
        pushad
        mov  eax, dword ptr [esp+24]
        mov  edx, dword ptr [esp+40]
        mov  ebx, dword ptr [esp+44]
        push ebx
        push edx
        push eax
        call JV_OnVoiceCmd
        add  esp, 12
        popad
        popfd
        jmp  dword ptr [g_trVC]
    }
}

__declspec(naked) void JV_HookPC(void)
{
    __asm {
        pushfd
        pushad
        mov  eax, dword ptr [esp+24]
        mov  edx, dword ptr [esp+40]
        push edx
        push eax
        call JV_OnPlayChannel
        add  esp, 8
        mov  dword ptr [esp+28], eax
        popad
        popfd
        ret  4
    }
}

/* ------------------------------------------------------------------ */
/* 记录号探针：把引擎手里的"原始台词"抓出来                            */
/*                                                                     */
/* 第一步实测的结论：TextOutA 拿到的是**合成之后的静态宽字符缓冲**     */
/* （RVA 0x2080D0，永远同一个地址），从它身上读不到"第几条记录"。      */
/*                                                                     */
/* 再往上一层就是文本合成函数 RVA 0x17420：它的第 5 个参数是"这一行   */
/* 要画的原始台词"（cp932，带 # 转义、带《◆名》这类占位）。那段文字    */
/* 放在一个**每格 128 字节的行表**里（窗口对象 +0x938 → [T] → +8 是     */
/* 格数、+0xC 是数据基址），于是                                       */
/*       格号 = (src - 数据基址) / 128                                 */
/* 是一个不随进程/加载地址变化的小整数，正好拿来当"脚本记录号"的候选。 */
/*                                                                     */
/* 两个钩子都只"记一笔就跳回原函数"（pushad → 记 → popad → jmp 到      */
/* trampoline），寄存器、栈、返回值一概不动。ini: recprobe=1 才装。     */
/* ------------------------------------------------------------------ */

#define RVA_MSGWIN   0x487A0     /* 消息窗口每帧布局：ecx = 窗口对象 */
#define RVA_COMPOSE  0x17420     /* 文本合成：arg5 = 原始台词指针 */
static const BYTE sigREGWIN[9]  = { 0x55, 0x8B, 0xEC, 0x83, 0xE4, 0xF8, 0x83, 0xEC, 0x3C };
static const BYTE sigRECCMP[12] = { 0x55, 0x8B, 0xEC, 0x83, 0xE4, 0xF8, 0x81, 0xEC, 0x74, 0x02, 0x00, 0x00 };

static void *g_tgREGWIN, *g_trREGWIN, *g_tgRECCMP, *g_trRECCMP;
static DWORD_PTR g_tblT, g_tblH, g_tblData;   /* 行表：对象 / 头 / 数据基址 */
static DWORD_PTR g_win;                       /* 最近一次进布局函数的窗口对象 */
static DWORD_PTR g_cmpSelf;                   /* 最近一次文本合成的 this */
static int   g_tblCount;
static int   g_lastWinPos = -1;
static int   g_lastCmpSrc;
static DWORD g_lastCmpTick;
/* 本次 compose 的 a4：履历（追憶）界面里它就是那一行画在屏幕上的基线 y，
   用来判断"一整页又从顶上开始重新画了"（见 RecProbe 里的履历说明） */
static int   g_cmpY;
/* 这一轮"突发重刷"是从什么时候开始的：履历（追憶）会一直重刷，正文里只是
   偶尔一两帧。只认持续 400ms 以上的重刷，正文里连点跳过时就不会误判成履历。 */
static DWORD g_burstTick;
/* 履历的 ♪ 按钮（实现见下面"履历回放"那一节，这里先声明给合成钩子用） */
static int  g_blBtn;
static int  g_recBurstSuppress;       /* 整屏重刷（履历/追憶）中：只认不播、不动游标 */
static int  g_recLineChap, g_recLineRec;   /* 最近一次"一句的开头"认成哪条（♪ 按钮用） */
static const char *VoiceOfRec(int chap, int rec);
static void BlBtnMark(unsigned src);
static void BlBtnAdd(int chap, int rec, int x, int y, const char *id);

/* ---- 履历 ♪ 的两份诊断（2026-12-13）----------------------------------------
   见 _analysis\交接_履历尾音与音符_待办.md §3。这里只加"记账"，**不改任何判据**：
     §3.1 尾音：ProbePlay 里无条件打出 self / g_chanId / g_ourBytes 等，先看清楚
              点 ♪ 时到底走的是哪条路、self 是不是我们记的那块缓冲；
     §3.2 没 ♪：BlIdWrite 的每个失败分支都留一条带行号的日志（BlIdMiss），
              BlNote/BlPageEnd 打出"本页 行号→rec"和"每行 id 槽的现状"。
   行号 = 引擎 voice id 表里的槽号 = (行文本地址 - 文本池)>>10，只有地址落在池里
   才算得出来（正文/菜单的合成地址都算不出来，返回 -1），所以先声明这个小工具。 */
static long BlLineOfSrc(unsigned src);
static void BlIdMiss(int why, long idx, unsigned src, const char *vid,
                     int chap, int rec, const char *note);
static volatile LONG g_blLineIdx;   /* 本次 compose 这一行的行号（-1 = 不是池里的地址） */

/* §3.1：上一块 pz 缓冲（定义在下面 ProbePlay 那节；JV_OnPlayVoice 里先用） */
static void *g_pzPrevBuf;
static DWORD g_pzPrevTick;
static DWORD g_pzPrevBytes;
/* §3.1 逆向：LoadVoicePack 后记下解码缓冲，worker 隔几十 ms 重读，看是不是异步填满 */
static BYTE *g_decBuf;
static DWORD g_decLen;
static DWORD g_decTick;
static int   g_decStep;
static void PzDecProbe(int step);
static void PzDecTick(void);
#define BLID_WHY_NOCFG     0        /* blid=0，整个功能关着 */
#define BLID_WHY_NOVID     1        /* recvoice 里没有这条（旁白/问卷没填到） */
#define BLID_WHY_DASH      2        /* recvoice 写的是 "-"：这一行明确不补音 */
#define BLID_WHY_BADSRC    3        /* src 不是可读指针 */
#define BLID_WHY_NOIDX     4        /* vid 不在 JPVoice.idx 里 */
#define BLID_WHY_NOPZ      5        /* idx 里有、但 cdvaw\pz.vtb 里没有这条录音 */
#define BLID_WHY_NOOBJ     6        /* 没绑上 CCommonBackLog（BlIdCheck 失败） */
#define BLID_WHY_UNREAD    7        /* 对象的 +0x1DC/+0x1E0 读不了 */
#define BLID_WHY_NOTPOOL   8        /* 行地址不在文本池里（不是"这一行"） */
#define BLID_WHY_RANGE     9        /* 算出来的行号越界 */
#define BLID_WHY_SLOTFAULT 10       /* 读写 id 槽时抛异常 */
#define BLID_WHY_NATIVE    11       /* 槽里已有原生 id → 原生优先，我们不抢 */

#define CMPHIST 8
/* 去重按 (指针, 内容哈希)：引擎会反复重用同一块行缓冲（每 1024 字节一格），
   以前只按指针去重，同一格里换了新台词也会被吞掉 —— 那正是 compose 流
   "一半的行根本没进来"的原因。现在指针相同但内容变了照样记。 */
static struct { unsigned src; unsigned h; DWORD t; } g_cmpH[CMPHIST];
static int g_cmpI;

static int CmpRecent(unsigned src, unsigned h, DWORD now)
{
    int i;
    for (i = 0; i < CMPHIST; i++)
        if (g_cmpH[i].src == src && g_cmpH[i].h == h &&
            (DWORD)(now - g_cmpH[i].t) < 5000)
            return 1;
    return 0;
}

/* 正文行去重改成“只吞连续的同一条重绘”：引擎同一行会周期性重合成，
   但一句相同的台词在中间隔了别的行再出现时（0102 rec408「…………」/rec500
   「…………」），它是**新的一行**，必须照常记 CMPTXT/REC2。以前拿 5 秒
   历史窗口按 (src,hash) 全吞，连新行也一起吞了。
   多行记录的重绘是 465、497、529 这样一组；这里以 465 为块头，块头重复就
   把整块（含续行）都当重绘吞掉。 */
static unsigned g_cmpBlkSrc, g_cmpBlkH;
static DWORD g_cmpBlkTick;
static int g_cmpBlkSup;
static unsigned g_cmpPartSrc[8], g_cmpPartH[8];
static DWORD g_cmpPartTick[8];
static int g_cmpPartN;
static unsigned g_cmpNameSrc, g_cmpNameH;
static DWORD g_cmpNameTick;
static int CmpRecentText(unsigned src, unsigned h, DWORD now, int a4)
{
    if (a4 == 415) {
        /* 名字牌只用极短窗口吞连续重绘；新的一句即使同名也会记下来 */
        if (g_cmpNameSrc == src && g_cmpNameH == h &&
            (DWORD)(now - g_cmpNameTick) < 250) {
            g_cmpNameTick = now;
            return 1;
        }
        g_cmpNameSrc = src;
        g_cmpNameH = h;
        g_cmpNameTick = now;
        return 0;
    }
    if (a4 == 465) {
        if (g_cmpBlkSrc == src && g_cmpBlkH == h &&
            (DWORD)(now - g_cmpBlkTick) < 5000) {
            DWORD age = (DWORD)(now - g_cmpBlkTick);
            g_cmpBlkTick = now;
            /* 同一时刻的第二次 465 常常是两层文字各合成一次，不是整块重绘；
               这时不能把续行也吞掉（否则长行只剩前 72 字节，rec35 长句会被截断）。 */
            if (age < 100)
                return 1;
            g_cmpBlkSup = 1;
            return 1;
        }
        g_cmpBlkSrc = src;
        g_cmpBlkH = h;
        g_cmpBlkTick = now;
        g_cmpBlkSup = 0;
        g_cmpPartN = 0;
        return 0;
    }
    /* 497/529 等续行：块头被吞（真正整块重绘）时不记；否则同一块每段只记一次，
       防止引擎两层各合成一次导致续行重复。 */
    if (g_cmpBlkSup) {
        g_cmpBlkTick = now;
        return 1;
    }
    {
        int i;
        for (i = 0; i < g_cmpPartN; i++)
            if (g_cmpPartSrc[i] == src && g_cmpPartH[i] == h &&
                (DWORD)(now - g_cmpPartTick[i]) < 5000) {
                g_cmpPartTick[i] = now;
                return 1;
            }
        if (g_cmpPartN < 8) {
            g_cmpPartSrc[g_cmpPartN] = src;
            g_cmpPartH[g_cmpPartN] = h;
            g_cmpPartTick[g_cmpPartN] = now;
            g_cmpPartN++;
        }
    }
    return 0;
}

/* 消息窗口每帧进来一次：把行表的基址/格数记下来，再记一下"当前翻到第几格" */
static void __cdecl JV_OnMsgWin(void *win)
{
    DWORD_PTR T = 0, H = 0, data = 0;
    int count = 0, pos = 0;
    volatile int ok = 0;

    if (!win || !PlausiblePtr(win)) return;
    __try {
        T = *(DWORD_PTR *)((BYTE *)win + 0x938);
        pos = *(int *)((BYTE *)win + 0x20C);
        H = T ? *(DWORD_PTR *)T : 0;
        if (H && PlausiblePtr((void *)H)) {
            count = *(int *)(H + 8);
            data = *(DWORD_PTR *)(H + 0xC);
        }
        ok = 1;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        ok = 0;
    }
    if (!ok) return;
    g_win = (DWORD_PTR)win;

    if (T != g_tblT || H != g_tblH) {
        char b[96];
        g_tblT = T; g_tblH = H; g_tblCount = count; g_tblData = data;
        wsprintfA(b, "t=%08X h=%08X count=%d data=%08X",
                  (unsigned)T, (unsigned)H, count, (unsigned)data);
        QLog("RECTBL", 0, b);
    }
    if (pos != g_lastWinPos) {
        char b[64];
        g_lastWinPos = pos;
        wsprintfA(b, "w=%08X", (unsigned)(DWORD_PTR)win);
        QLog("RECPOS", pos, b);
    }
}

/* 文本合成：arg5 = 原始台词。记指针、与上一行的差、算出来的格号、4 个整数参数 */
static void Cp932ToUtf8(const char *s, int len, char *out, int cap);   /* 在下面定义 */
static void RecProbe(const char *src);                                 /* 在下面定义 */
static unsigned Fnv1a(const unsigned char *p, int n);                  /* 在下面定义 */
static int g_chapterHint;                     /* spt 打开时记下的章号（在下面定义） */

/* 对白用的不是那张 128 字节的表：进 compose 之前引擎先把文本拷进 1024 字节的
   缓冲（实测 0x4827C558 / C958 / CD58，彼此差 1024），指针本身不再带记录信息。
   但那张 128 字节的行表还在内存里（base=0x47D90048 count=3668），
   而 1024 缓冲里的内容就是表里某一格的**逐字节拷贝**。
   所以在表里找一遍同样的字符串，就能反推出格号（记录号）。
   同一句在剧本里出现多次时会命中多格，这里把前三个都记下来。 */
static void MatchTable(unsigned src)
{
    int i, n = 0, a = -1, b = -1, c = -1;
    const char *sp = (const char *)src;
    volatile int ok = 0;
    char m[96];

    if (!g_tblData || g_tblCount <= 0) return;
    __try {
        for (i = 0; i < g_tblCount; i++) {
            const char *e = (const char *)(g_tblData + (DWORD_PTR)i * 128);
            if (!e[0]) continue;
            if (lstrcmpA(e, sp) == 0) {
                if (a < 0) a = i;
                else if (b < 0) b = i;
                else if (c < 0) c = i;
                n++;
            }
        }
        ok = 1;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        ok = 0;
    }
    if (!ok) return;
    wsprintfA(m, "n=%d a=%d b=%d c=%d src=%08X", n, a, b, c, src);
    QLog("RECMAT", a, m);
}

/* 备用线索：在窗口对象里扫指针，找 (src - 指针) 能被 128 / 1024 整除的基址候选 */
static void ScanBase(unsigned src, DWORD_PTR obj, const char *tag)
{
    static unsigned scanned[24];
    static int nScanned;
    int i, k = 0;
    char b[120];

    for (i = 0; i < 24; i++)
        if (scanned[i] == src) return;      /* 每个 src 只扫一次 */
    scanned[nScanned++ % 24] = src;

    if (!obj || !PlausiblePtr((void *)obj)) return;
    for (i = 0; i < 0x400 && k < 6; i++) {
        DWORD_PTR v = 0;
        volatile int ok = 0;
        __try {
            v = *(DWORD_PTR *)((BYTE *)obj + i * 4);
            ok = 1;
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            ok = 0;
        }
        if (!ok) break;
        if (!PlausiblePtr((void *)v)) continue;
        if (v > src) continue;
        {
            DWORD_PTR d = (DWORD_PTR)src - v;
            if (d == 0 || d >= 0x400000) continue;
            if ((d & 0x7F) != 0) continue;
            wsprintfA(b, "off=%03X base=%08X d=%d slot128=%d slot1024=%d",
                      i * 4, (unsigned)v, (int)d, (int)(d >> 7),
                      (d & 0x3FF) ? -1 : (int)(d >> 10));
            k++;
            QLog("RECBASE", (int)(d & 0x3FF), b);
        }
    }
}

static void __cdecl JV_OnCompose(void *self, unsigned src, int a1, int a2,
                                 int a3, int a4, unsigned ret)
{
    char b[120], txt[72];
    int slot = -1, tl;
    unsigned chash = 0;
    DWORD now = GetTickCount();

    if (!src || !PlausiblePtr((void *)src)) return;
    /* 内容哈希（最多 72 字节，和下面 SafeCopy 的上限一致） */
    tl = (int)lstrlenA((const char *)src);
    if (tl > (int)sizeof(txt) - 1) tl = (int)sizeof(txt) - 1;
    if (tl > 0) chash = Fnv1a((const unsigned char *)src, tl);
    if (a4 == 415 || a4 >= 465) {
        if (CmpRecentText(src, chash, now, a4)) return;   /* 只吞同一行的连续重绘 */
    } else {
        if (CmpRecent(src, chash, now)) return;
        g_cmpH[g_cmpI % CMPHIST].src = src;
        g_cmpH[g_cmpI % CMPHIST].h = chash;
        g_cmpH[g_cmpI % CMPHIST].t = now;
        g_cmpI++;
    }

    if (g_tblData && src >= g_tblData) {
        DWORD_PTR d = (DWORD_PTR)src - g_tblData;
        if ((d & 0x7F) == 0 && (int)(d >> 7) < g_tblCount) slot = (int)(d >> 7);
    }

    wsprintfA(b, "src=%08X d=%d ret=%X a1=%d a2=%d a3=%d a4=%d self=%08X",
              src, (int)(src - (unsigned)g_lastCmpSrc), ret, a1, a2, a3, a4,
              (unsigned)(DWORD_PTR)self);
    QLog("COMPOSE", slot, b);
    /* 正文/菜单两种合成都会更新；RECV 里两个对象都列出来，事后按日志分辨 */
    if (self && PlausiblePtr(self)) g_cmpSelf = (DWORD_PTR)self;
    g_lastCmpSrc = (int)src;
    g_lastCmpTick = now;

    SafeCopy(txt, (const char *)src, (int)sizeof(txt), (int)sizeof(txt));
    /* 上一轮我们自己插的 ♪：认台词之前先去掉了，不然后面每一轮都认不出来 */
    if ((unsigned char)txt[0] == 0x81 && (unsigned char)txt[1] == 0xF4)
        memmove(txt, txt + 2, lstrlenA(txt));           /* 连 NUL 一起前移 */
    if (txt[0]) {
        char u8[80];
        Cp932ToUtf8(txt, (int)lstrlenA(txt), u8, (int)sizeof(u8));
        QLog("CMPTXT", slot, u8);
        InterlockedExchange(&g_curLineLen, (LONG)lstrlenA(txt));
        /* 诊断：上一条补丁语音开播之后，隔了多久才推进到这一行。
           用来核对"自动翻页到底等了多少"（我们的 dur 写在 AUTOWAIT 里）。 */
        if (!g_recBurstSuppress && g_voiceTick) {
            DWORD adv = GetTickCount() - (DWORD)g_voiceTick;
            if (adv < 20000) {
                char vb[64];
                wsprintfA(vb, "dt=%u dur=%d", adv, (int)g_waitDur);
                QLog("ADV", 0, vb);
            }
        }
        g_cmpY = a4;                        /* 履历里 a4 = 这一行的基线 y */
        g_recLineChap = 0;                  /* 每次合成先清，认出"一句的开头"再置位 */
        g_recLineRec = 0;
        /* 诊断（§3.2）：这一行在履历 id 表里是第几格。写在 RecProbe 之前，
           这样 BlNote 记页、BlIdWrite 写槽、以及下面"认出来了但没 vid"的分支
           都能带上同一个行号。正文/菜单的行算不出来（-1），不影响任何判据。 */
        InterlockedExchange(&g_blLineIdx, (LONG)BlLineOfSrc(src));
        RecProbe(txt);                      /* B 方案：原文 → (章,条号) → 语音 */
        if (g_blBtn && g_newVoice && g_recBurstSuppress && g_recLineChap > 0) {
            const char *vid = VoiceOfRec(g_recLineChap, g_recLineRec);
            if (vid && !(vid[0] == '-' && vid[1] == 0)) {
                if (g_verbose > 1) {
                    char mb[96];
                    wsprintfA(mb, "a3=%d a4=%d chap=%d rec=%d txt=%s",
                              a3, a4, g_recLineChap, g_recLineRec, txt);
                    QLog("BL-MARK", g_recLineRec, mb);
                }
                BlBtnMark(src);
                /* 按钮框：以这一行文本的左上角为基准（a3/a4 就是合成用的那对坐标） */
                BlBtnAdd(g_recLineChap, g_recLineRec, a3, a4, vid);
            }
        }
        /* 履历页里"我们补过音"的行：把 pzNNNNNN 写进引擎的 voice id 表。
           写进去引擎就自己画原生 ♪、自己接点击、自己走 PlayVoice→LoadPack，
           我们不用再插字符、也不用自己轮询鼠标（blbtn 可以关掉）。 */
        if (g_blId && g_newVoice && g_recBurstSuppress && g_recLineChap > 0) {
            const char *vid2 = VoiceOfRec(g_recLineChap, g_recLineRec);
            if (vid2 && !(vid2[0] == '-' && vid2[1] == 0)) {
                /* 同一句被引擎折成两屏时，两屏的文本地址不同 → 会写进两个不同的
                   id 槽 → 履历里出现两个 ♪（点哪个都是同一句）。这里按 (章,条号)
                   做"本场景内只写一次"，槽位本来就是持久的，写完 ♪ 一直在。 */
                if (!BlIdAlready(g_recLineChap, g_recLineRec, (int)g_blLineIdx)) {
                    if (BlIdWrite(src, vid2, g_recLineChap, g_recLineRec))
                        BlIdRemember(g_recLineChap, g_recLineRec, (int)g_blLineIdx);
                }
            } else {
                /* §3.2 诊断：这一行**认出来了**，但 recvoice 里没有可写的 id
                   （旁白 / 问卷留空）。它当然不会有 ♪ —— 必须和"写失败"分开看，
                   否则一页没 ♪ 时永远分不清是没认出来还是没语音。 */
                BlIdMiss(vid2 ? BLID_WHY_DASH : BLID_WHY_NOVID, g_blLineIdx, src,
                         vid2 ? vid2 : "-", g_recLineChap, g_recLineRec,
                         vid2 ? "recvoice=-" : "no recvoice entry");
            }
        }
    }

    if (slot < 0) {
        char tag[8];
        MatchTable(src);                    /* 在 128 字节行表里按原文找格号 */
        wsprintfA(tag, "w%08X", src);       /* 每个 src 只扫一次 */
        ScanBase(src, g_win, tag);
    }
}

/* 对象差分：每吐出一行就比一次，只记"变了的 dword"。
   目的是找出"当前读到脚本第几条"的游标——它应该每行 +1。
   对白窗口和"场景列表"窗口不是一个对象，所以两个都差：
     WDIFF = 消息窗口布局函数抓到的对象（列表/菜单）
     SDIFF = 文本合成函数的 this（正文那条路） */
#define WSNAP_N 0x400
static DWORD g_wSnap[WSNAP_N], g_sSnap[WSNAP_N];
static int   g_wSnapOk, g_sSnapOk;

static void DiffObj(DWORD_PTR obj, DWORD *snap, int *okFlag, const char *tag)
{
    int i, k = 0;
    char b[96];

    if (!obj || !PlausiblePtr((void *)obj)) return;
    if (!*okFlag) {
        for (i = 0; i < WSNAP_N; i++) {
            volatile int ok = 0;
            DWORD v = 0;
            __try {
                v = *(DWORD *)((BYTE *)obj + i * 4);
                ok = 1;
            } __except (EXCEPTION_EXECUTE_HANDLER) {
                ok = 0;
            }
            snap[i] = ok ? v : 0;
        }
        *okFlag = 1;
        wsprintfA(b, "obj=%08X snapshot", (unsigned)obj);
        QLog(tag, -1, b);
        return;
    }
    for (i = 0; i < WSNAP_N && k < 24; i++) {
        volatile int ok = 0;
        DWORD v = 0;
        __try {
            v = *(DWORD *)((BYTE *)obj + i * 4);
            ok = 1;
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            ok = 0;
        }
        if (!ok) break;
        if (v == snap[i]) continue;
        wsprintfA(b, "off=%X old=%X new=%X", i * 4, snap[i], v);
        QLog(tag, (int)(v - snap[i]), b);
        snap[i] = v;
        k++;
    }
}

/* 记录号候选：文本合成对象 +0x194。实测它是"当前这条脚本记录"的编号
   （每吐一行 +1，跳过的行会有 +2），11025、11026 … 这样走。
   每行都记一次，方便事后逐行对答案，也方便两次开同一场景比对是否稳定。 */
static int RecId(void)
{
    int v = -1;
    if (!g_cmpSelf || !PlausiblePtr((void *)g_cmpSelf)) return -1;
    __try {
        v = *(int *)((BYTE *)g_cmpSelf + 0x194);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        v = -1;
    }
    return v;
}

/* 每行把两个候选对象里那几个可疑字段都记一次：
     w = 窗口对象（布局函数抓到的） +0x190 / +0x194 / +0x20C
     s = 文本合成的 this            +0x190 / +0x194 / +0x198
   哪一个是"当前第几条记录"，看日志里哪个每行 +1 就知道了。 */
static void RecVals(void)
{
    DWORD w0 = 0, w1 = 0, w2 = 0, s0 = 0, s1 = 0, s2 = 0;
    char b[128];

    if (g_win && PlausiblePtr((void *)g_win)) {
        __try {
            w0 = *(DWORD *)((BYTE *)g_win + 0x190);
            w1 = *(DWORD *)((BYTE *)g_win + 0x194);
            w2 = *(DWORD *)((BYTE *)g_win + 0x20C);
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            w0 = w1 = w2 = 0;
        }
    }
    if (g_cmpSelf && PlausiblePtr((void *)g_cmpSelf)) {
        __try {
            s0 = *(DWORD *)((BYTE *)g_cmpSelf + 0x190);
            s1 = *(DWORD *)((BYTE *)g_cmpSelf + 0x194);
            s2 = *(DWORD *)((BYTE *)g_cmpSelf + 0x198);
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            s0 = s1 = s2 = 0;
        }
    }
    wsprintfA(b, "w=%X,%X,%X s=%X,%X,%X wobj=%X sobj=%X",
              w0, w1, w2, s0, s1, s2,
              (unsigned)g_win, (unsigned)g_cmpSelf);
    QLog("RECV", 0, b);
}

static void WinDiff(void)
{
    RecVals();
    DiffObj(g_win, g_wSnap, &g_wSnapOk, "WDIFF");
    DiffObj(g_cmpSelf, g_sSnap, &g_sSnapOk, "SDIFF");
}

/* ---- 脚本 VM（.spt 字节码）------------------------------------------
   RVA 0x6EB20 是脚本虚拟机的执行函数：
       push ebp; mov ebp,esp; sub esp,420h
       mov esi, ecx              ; ecx = VM 对象
       [esi+0x910] = 当前指令下标 IP（dword 下标）
       [esi+0x908] = 指令数组；每条指令占 4 个 dword：
                     [IP]=派发偏移  [IP+1]=操作码(0x6666xxxx)
                     [IP+2]=子操作码(0x5556/0x2222/0x3333)  [IP+3]=操作数
   只在入口记一次（拿 VM 对象），之后每吐一行把 IP 和当前指令的
   操作码/子操作码/操作数记下来 —— 里面应该有一个是"第几条记录"。
   vmhook=1 才装。 */
#define RVA_VM 0x6EB20
static const BYTE sigVM[9] = { 0x55, 0x8B, 0xEC, 0x81, 0xEC, 0x20, 0x04, 0x00, 0x00 };
static void  *g_tgVM, *g_trVM;
static DWORD_PTR g_vm;
static int   g_curIp = -1;                   /* 最近一行的脚本 IP */
static int   g_curEnd = -1;                  /* [vm+0x90C]：脚本长度/4 = 哪一份 spt */

/* ---- (章, IP) → 语音 的查表（JPVoice.ipmap）----------------------------
   格式： chapter<TAB>ip<TAB>voice_id（# 开头是注释）
   只用来看：命中就打一条 IPLOOK，不参与播放决策。等日志核对无误了再让它上。 */
typedef struct { int end, ip; char id[9]; } IPENT;   /* end = 脚本长度/4，等于"哪一份 spt" */
static IPENT *g_ipMap;
static int    g_ipMapN;
static int    g_ipVoice = 0;                 /* ini ipvoice=1 才做查表观察 */
static char   g_ipMapPath[MAX_PATH];

static int IpCmp(const void *a, const void *b)
{
    const IPENT *x = (const IPENT *)a, *y = (const IPENT *)b;
    if (x->end != y->end) return x->end - y->end;
    return x->ip - y->ip;
}

/* ---- B 方案：(章, 条号) 查表 ------------------------------------------
   JPVoice.recs    章<TAB>条号<TAB>归一化文本   （由 spt 生成，38,000 条）
   JPVoice.recvoice 章<TAB>条号<TAB>语音ID       （由问卷答案 + recs 生成）
   运行时把 compose 得到的原文（cp932）归一化后算 FNV 哈希，到 recs 里二分，
   命中就拿到条号；再用 (章,条号) 到 recvoice 里查语音。
   只观察：recplay=1 才让结果参与播放，默认 0 只打 REC2 日志。

   键分两种（同一张表，按 h 排序；off 用来区分）：
     off = 0xFFFF  整条文本键（原文整条 == 记录整条）
     off = 0..     锚点窗键：记录文本里"第 off 个字起 16 个字"的窗口
   匹配时先试整条键；不中就试锚点窗——但**整段拼接文本都必须在同一条记录里**
   （头 16 字窗口 + 尾 16 字窗口落在同一行、且相对偏移对得上），
   所以"两条记录的开头各拼一半"这种误配进不来。三道闸：
     ① 命中多条不同记录 → 放弃
     ② 拼接文本不足 16 字 → 不查锚点窗
     ③ 前缀不再是固定 16 字，而是"整段拼接文本"（通常 20~30 字，最长 160） */
#define RECS_MAX 1100000
#define ANCHORCHARS 16      /* 锚点窗字数（闸②的下限，也是索引的窗宽） */
#define MAXTXTCHARS 160
#define OFF_FULL 0xFFFF
typedef struct { unsigned h; unsigned short chap, off; int rec; } RECENT2;
static RECENT2 *g_recs;
static int g_recsN;
typedef struct { int chap, rec; char id[9]; } RECV2;
static RECV2 *g_recVoice;
static int g_recVoiceN;
static int  g_recPlay;                       /* 0 = 只记日志 */
static char g_recsPath[MAX_PATH], g_recVoicePath[MAX_PATH];
static unsigned Fnv1a(const unsigned char *p, int n)
{
    unsigned h = 2166136261u;
    int i;
    for (i = 0; i < n; i++) {
        h ^= p[i];
        h *= 16777619u;
    }
    return h;
}

/* cp932 原文 → 归一化 UTF-8（去掉空白和 …/破折号）。
   同时把每个"字符"的字节偏移填进 off[]：off[0]=0，off[c]=第 c 个字之后的字节位置。
   realp 回填"真字"（假名/汉字/字母数字）的个数 —— 「」这种纯标点行靠它挡掉。
   返回字符数（off[n] 即归一化后的总字节数）。 */
static int NormSeg(const char *cp932, int len, unsigned char *out, int cap,
                   int *off, int maxChars, int *realp)
{
    WCHAR w[512];
    int n, i, k = 0, c = 0, real = 0;

    if (len <= 0) len = (int)lstrlenA(cp932);
    if (len > 800) len = 800;
    n = MultiByteToWideChar(932, 0, cp932, len, w, 512);
    if (n <= 0) return 0;
    off[0] = 0;
    for (i = 0; i < n && c < maxChars; i++) {
        WCHAR ch = w[i];
        if (ch == 0x20 || ch == 0x09 || ch == 0x0D || ch == 0x0A || ch == 0x3000 ||
            ch == 0x2026 || ch == 0x2015 || ch == 0x2014 || ch == 0x2010 || ch == 0xFF0D)
            continue;
        if (k + 4 > cap) break;
        if (ch < 0x80) {
            out[k++] = (unsigned char)ch;
        } else if (ch < 0x800) {
            out[k++] = (unsigned char)(0xC0 | (ch >> 6));
            out[k++] = (unsigned char)(0x80 | (ch & 0x3F));
        } else {
            out[k++] = (unsigned char)(0xE0 | (ch >> 12));
            out[k++] = (unsigned char)(0x80 | ((ch >> 6) & 0x3F));
            out[k++] = (unsigned char)(0x80 | (ch & 0x3F));
        }
        if ((ch >= '0' && ch <= '9') || (ch >= 'A' && ch <= 'Z') ||
            (ch >= 'a' && ch <= 'z') ||
            (ch >= 0x3040 && ch <= 0x30FF) ||        /* 假名 + 长音 */
            (ch >= 0x3400 && ch <= 0x9FFF) ||        /* 汉字 */
            (ch >= 0xFF10 && ch <= 0xFF19) ||        /* 全角数字 */
            (ch >= 0xFF21 && ch <= 0xFF3A) || (ch >= 0xFF41 && ch <= 0xFF5A))
            real++;
        c++;
        off[c] = k;
    }
    off[c] = k;
    if (realp) *realp = real;
    return c;
}

/* recs 文件里的文本已经是归一化 UTF-8 了，这里只算每个字的字节偏移 */
static int Utf8Offsets(const char *t, int *off, int maxChars)
{
    int i = 0, c = 0, n = (int)lstrlenA(t);

    off[0] = 0;
    while (i < n && c < maxChars) {
        int b = (unsigned char)t[i];
        int adv = b >= 0xF0 ? 4 : b >= 0xE0 ? 3 : b >= 0xC0 ? 2 : 1;
        i += adv;
        if (i > n) i = n;
        c++;
        off[c] = i;
    }
    return c;
}

static int RecHashCmp(const void *a, const void *b)
{
    const RECENT2 *x = (const RECENT2 *)a, *y = (const RECENT2 *)b;
    if (x->h < y->h) return -1;
    if (x->h > y->h) return 1;
    if (x->chap != y->chap) return (int)x->chap - (int)y->chap;
    if (x->rec != y->rec) return x->rec - y->rec;
    return (int)x->off - (int)y->off;
}

/* 给第 idx 条记录（已经写进 g_recs[idx]）补上锚点窗键 */
static void AddSegKeys(const char *t, int idx)
{
    int off[MAXTXTCHARS + 1];
    int n = Utf8Offsets(t, off, MAXTXTCHARS);
    int c;

    if (n < ANCHORCHARS) return;
    for (c = 0; c + ANCHORCHARS <= n && g_recsN < RECS_MAX; c++) {
        unsigned h = Fnv1a((const unsigned char *)t + off[c],
                           off[c + ANCHORCHARS] - off[c]);
        if (!h) continue;
        g_recs[g_recsN].h = h;
        g_recs[g_recsN].chap = g_recs[idx].chap;
        g_recs[g_recsN].rec = g_recs[idx].rec;
        g_recs[g_recsN].off = (unsigned short)c;
        g_recsN++;
    }
}

static void LoadRecs(void)
{
    HANDLE h;
    DWORD size, got = 0;
    char *buf, *p;

    if (!g_recsPath[0]) return;
    h = CreateFileA(g_recsPath, GENERIC_READ, FILE_SHARE_READ, NULL,
                    OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) { QLog("RECS", 0, "no file"); return; }
    size = GetFileSize(h, NULL);
    if (size == 0 || size == INVALID_FILE_SIZE || size > (16u << 20)) {
        CloseHandle(h);
        return;
    }
    buf = (char *)HeapAlloc(GetProcessHeap(), 0, size + 1);
    if (!buf) { CloseHandle(h); return; }
    ReadFile(h, buf, size, &got, NULL);
    CloseHandle(h);
    buf[got] = 0;
    g_recs = (RECENT2 *)HeapAlloc(GetProcessHeap(), 0, sizeof(RECENT2) * RECS_MAX);
    if (!g_recs) { HeapFree(GetProcessHeap(), 0, buf); return; }

    p = buf;
    while (p && *p && g_recsN < RECS_MAX) {
        char *nl = p, *t1, *t2, *t3;
        while (*nl && *nl != '\n' && *nl != '\r') nl++;
        if (*nl) { *nl = 0; nl++; }
        if (*p && *p != '#') {
            t1 = p; t2 = t1;
            while (*t2 && *t2 != '\t') t2++;
            if (*t2 == '\t') {
                *t2++ = 0;
                t3 = t2;
                while (*t3 && *t3 != '\t') t3++;
                if (*t3 == '\t') {
                    unsigned hh;
                    *t3++ = 0;
                    hh = Fnv1a((const unsigned char *)t3, (int)lstrlenA(t3));
                    if (hh) {
                        g_recs[g_recsN].h = hh;
                        g_recs[g_recsN].chap = (unsigned short)strtol(t1, NULL, 10);
                        g_recs[g_recsN].rec = (int)strtol(t2, NULL, 10);
                        g_recs[g_recsN].off = OFF_FULL;
                        g_recsN++;
                        /* 再给这条记录建"锚点窗"键：每个字起 16 个字的窗口。
                           运行时用拼接文本的**头 16 字**和**尾 16 字**两个窗口
                           一起验证（偏移要对得上），所以整段文本必须真的在同一条
                           记录里连续出现，只共享个开头是过不了的。 */
                        AddSegKeys((const char *)t3, g_recsN - 1);
                    }
                }
            }
        }
        p = nl;
    }
    HeapFree(GetProcessHeap(), 0, buf);
    qsort(g_recs, (size_t)g_recsN, sizeof(RECENT2), RecHashCmp);
    {
        char b[48];
        wsprintfA(b, "entries=%d", g_recsN);
        QLog("RECS", g_recsN, b);
    }
}

static void LoadRecVoice(void)
{
    HANDLE h;
    DWORD size, got = 0;
    char *buf, *p;

    if (!g_recVoicePath[0]) return;
    h = CreateFileA(g_recVoicePath, GENERIC_READ, FILE_SHARE_READ, NULL,
                    OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) { QLog("RECVOICE", 0, "no file"); return; }
    size = GetFileSize(h, NULL);
    if (size == 0 || size == INVALID_FILE_SIZE || size > (4u << 20)) {
        CloseHandle(h);
        return;
    }
    buf = (char *)HeapAlloc(GetProcessHeap(), 0, size + 1);
    if (!buf) { CloseHandle(h); return; }
    ReadFile(h, buf, size, &got, NULL);
    CloseHandle(h);
    buf[got] = 0;
    g_recVoice = (RECV2 *)HeapAlloc(GetProcessHeap(), 0, sizeof(RECV2) * 40000);
    if (!g_recVoice) { HeapFree(GetProcessHeap(), 0, buf); return; }

    p = buf;
    while (p && *p && g_recVoiceN < 40000) {
        char *nl = p, *t1, *t2, *t3;
        while (*nl && *nl != '\n' && *nl != '\r') nl++;
        if (*nl) { *nl = 0; nl++; }
        if (*p && *p != '#') {
            t1 = p; t2 = t1;
            while (*t2 && *t2 != '\t') t2++;
            if (*t2 == '\t') {
                *t2++ = 0;
                t3 = t2;
                while (*t3 && *t3 != '\t') t3++;
                if (*t3 == '\t') {
                    *t3++ = 0;
                    if (t3[0]) {
                        g_recVoice[g_recVoiceN].chap = (int)strtol(t1, NULL, 10);
                        g_recVoice[g_recVoiceN].rec = (int)strtol(t2, NULL, 10);
                        SafeCopy(g_recVoice[g_recVoiceN].id, t3, ID_MAX, ID_MAX);
                        g_recVoiceN++;
                    }
                }
            }
        }
        p = nl;
    }
    HeapFree(GetProcessHeap(), 0, buf);
    {
        char b[48];
        wsprintfA(b, "entries=%d", g_recVoiceN);
        QLog("RECVOICE", g_recVoiceN, b);
    }
}

static const char *VoiceOfRec(int chap, int rec);   /* 在下面定义 */
static int RecHasVoice(int chap, int rec) { return VoiceOfRec(chap, rec) != NULL; }

/* 每章"最近认出来的条号"——用来做**只能往后走**的约束。
   短句（「え？」「」「あ」）在一章里会重复十几次，光看文本分不出来；
   但脚本只会往前走，所以"本章里条号比上一条大的那一条"基本就是它。
   这样既不会把三分钟前的记录再播一遍，也能把「え？」认成 8 / 16 / 22。 */
/* One slot per chapter that has been visited.  The old limit was 8, while the
   game has 16 story chapters plus op; after the table filled, a new chapter's
   cursor was treated as -1.  A duplicate short line in that chapter could then
   pick the earliest record in the chapter (0407's 「…………」 -> rec0/nz150001). */
#define LAST_REC_MAX 64
static int g_lastRecChap[LAST_REC_MAX], g_lastRecVal[LAST_REC_MAX], g_lastRecN;

static int LastRecOf(int chap)
{
    int i;
    for (i = 0; i < g_lastRecN; i++)
        if (g_lastRecChap[i] == chap) return g_lastRecVal[i];
    return -1;
}

static void SetLastRec(int chap, int rec)
{
    int i;
    for (i = 0; i < g_lastRecN; i++)
        if (g_lastRecChap[i] == chap) { g_lastRecVal[i] = rec; return; }
    if (g_lastRecN < LAST_REC_MAX) {
        g_lastRecChap[g_lastRecN] = chap;
        g_lastRecVal[g_lastRecN] = rec;
        g_lastRecN++;
    }
}

/* 重新进一个场景 = 故事位置回到开头：把这一章的"最近条号"清掉 */
static void ClearLastRec(int chap)
{
    int i;
    for (i = 0; i < g_lastRecN; i++)
        if (g_lastRecChap[i] == chap) { g_lastRecVal[i] = -1; return; }
}

/* 在 h 的等值区间 [lo2,hi2] 里按 (chap,rec,off) 精确找 —— 区间一般只有几条 */
static int RecRangeOf(unsigned h, int *lo2, int *hi2)
{
    int lo = 0, hi = g_recsN - 1, found = -1;

    if (!g_recsN || !h) return 0;
    while (lo <= hi) {
        int mid = (lo + hi) / 2;
        if (g_recs[mid].h == h) { found = mid; break; }
        if (g_recs[mid].h < h) lo = mid + 1;
        else hi = mid - 1;
    }
    if (found < 0) return 0;
    *lo2 = found; *hi2 = found;
    while (*lo2 > 0 && g_recs[*lo2 - 1].h == h) (*lo2)--;
    while (*hi2 < g_recsN - 1 && g_recs[*hi2 + 1].h == h) (*hi2)++;
    return 1;
}

static int RecKeyExists(unsigned h, int chap, int rec, int off)
{
    int lo, hi, i;

    if (!RecRangeOf(h, &lo, &hi)) return 0;
    for (i = lo; i <= hi; i++)
        if (g_recs[i].chap == (unsigned short)chap && g_recs[i].rec == rec &&
            (int)g_recs[i].off == off)
            return 1;
    return 0;
}

/* 只看一个章里的候选。返回 1 = 选中，0 = 本章有条目但分不出来，-1 = 本章没有。
   exact=1 表示"全文精确档"：候选的文本完全一样，只是同一条台词在脚本里出现了
   两次（0107 的 2870/2901、2871/2902 就是宪実编走两遍），这种时候挑哪条播放的
   都是同一句话，所以本章多条又都不在游标前方时，退而取本章最靠前的一条，
   总比整句哑掉好。前缀档（exact=0）仍然严格放弃 —— 那里的候选文本并不相同。 */
static int RecPickIn(int cand[][2], int n, int pch, int exact, int *chap, int *rec)
{
    int i, npref = 0, best = -1, bestRec = 0, fwd = -1, fwdRec = 0, last;

    if (pch <= 0) return -1;
    last = LastRecOf(pch);
    for (i = 0; i < n; i++)
        if (cand[i][0] == pch) {
            npref++;
            if (best < 0 || cand[i][1] < bestRec) { best = i; bestRec = cand[i][1]; }
            if (last < 0 || cand[i][1] > last)
                if (fwd < 0 || cand[i][1] < fwdRec) { fwd = i; fwdRec = cand[i][1]; }
        }
    if (!npref) return -1;
    if (fwd >= 0) { *chap = cand[fwd][0]; *rec = cand[fwd][1]; return 1; }
    if (npref == 1 || exact) { *chap = cand[best][0]; *rec = cand[best][1]; return 1; }
    return 0;
}

/* 候选挑法：本章里"条号比上一条大"的里挑最小的一条（只能往后走）；
    本章只有一条就直接用；本章没有、全局只有一条（换章）就用；
    其余一律放弃（闸①）。
    prefer = 上一句认出来的章；hint = 这次打开的 spt 章号。
    prefer 只是"上一句在哪章认出来的"，换章之后它会过期（104 → 107 时整段
    旁白都被当成"本章没有"而哑掉），所以 prefer 章里查不到时要再试 hint 章。 */
static int RecPick(int cand[][2], int n, int prefer, int hint, int exact,
                   int *chap, int *rec)
{
    int r;

    r = RecPickIn(cand, n, prefer, exact, chap, rec);
    if (r > 0) return 1;
    if (r == 0) return 0;
    if (hint > 0 && hint != prefer) {
        r = RecPickIn(cand, n, hint, exact, chap, rec);
        if (r > 0) return 1;
        if (r == 0) return 0;
    }
    /* 章已确定时不允许“全局只有一条”的跨章兜底：
       305 的 あずさ「そうかな？」就因为这条兜底被认成了 102 的要 rec2350，
       az100207 被错挂到 0102 页面。 */
    if (prefer > 0 || hint > 0) return 0;
    if (n == 1) {
        *chap = cand[0][0]; *rec = cand[0][1];
        return 1;
    }
    return 0;
}

/* 一档：整条文本完全相同。
   同一句在多章/同一章的多条记录里都可能出现（「え？」在一章里就有十几条），
   交给 RecPick 按"只能往后走"去挑；分不出来就放弃。 */
static int RecFindFull(unsigned h, int prefer, int hint, int *chap, int *rec)
{
    int lo, hi, i, n = 0, m = 0, cand[96][2];

    if (!RecRangeOf(h, &lo, &hi)) return 0;
    /* 第一遍：**只收 prefer / hint 章的候选**。
       以前这里不分章、数组只有 32 格，"同文本在整章里几十上百条"的短句
       （「え？」在 0105 有 18 条、「…………」上百条）按哈希顺序取满 32 个，
       很可能一条本章的都轮不到 → npref=0 → RecPick 放弃 → 整句哑掉、
       履历里也没有 ♪。实机症状：0105 行 378 要「え？」。 */
    for (i = lo; i <= hi && n < 96; i++) {
        int j, dup = 0;
        if (g_recs[i].off != OFF_FULL) continue;
        if (g_recs[i].chap != (unsigned short)prefer &&
            g_recs[i].chap != (unsigned short)hint) continue;
        for (j = 0; j < n; j++)
            if (cand[j][0] == g_recs[i].chap && cand[j][1] == g_recs[i].rec) {
                dup = 1;
                break;
            }
        if (dup) continue;
        cand[n][0] = g_recs[i].chap;
        cand[n][1] = g_recs[i].rec;
        n++;
    }
    if (n) return RecPick(cand, n, prefer, hint, 1, chap, rec);
    /* 本章没有：只有章还完全不知道时才允许“全局唯一”兜底；
       已知章（prefer/hint）时绝不跨章乱认。 */
    if (prefer > 0 || hint > 0) return 0;
    /* 第二遍：本章没有 → 退回"全局只有一条就用"的老路 */
    for (i = lo; i <= hi && m < 96; i++) {
        int j, dup = 0;
        if (g_recs[i].off != OFF_FULL) continue;
        for (j = 0; j < m; j++)
            if (cand[j][0] == g_recs[i].chap && cand[j][1] == g_recs[i].rec) {
                dup = 1;
                break;
            }
        if (dup) continue;
        cand[m][0] = g_recs[i].chap;
        cand[m][1] = g_recs[i].rec;
        m++;
    }
    if (!m) return 0;
    return RecPick(cand, m, prefer, hint, 1, chap, rec);
}

/* 二档：整段拼接文本必须连续出现在同一条记录里。
   头 16 字窗口给出候选（记录里第 off 个字起），尾 16 字窗口要求落在同一条记录的
   off + (n-16) 处 —— 两条记录各拼一半的文本过不了这一关。
   拼接不足 16 字（闸②）直接不查。 */
static int RecFindSeg(const unsigned char *u8, const int *off, int n, int prefer,
                      int hint, int *chap, int *rec)
{
    unsigned h0, h1;
    int lo, hi, i, want, nc = 0, cand[32][2];

    if (n < ANCHORCHARS) return 0;
    want = n - ANCHORCHARS;
    h0 = Fnv1a(u8 + off[0], off[ANCHORCHARS] - off[0]);
    h1 = Fnv1a(u8 + off[want], off[n] - off[want]);
    if (!h0 || !h1) return 0;
    if (!RecRangeOf(h0, &lo, &hi)) return 0;
    for (i = lo; i <= hi && nc < 32; i++) {
        int off0 = (int)g_recs[i].off, j, dup = 0;
        int ch = g_recs[i].chap, rc = g_recs[i].rec;
        if (off0 == OFF_FULL) continue;
        for (j = 0; j < nc; j++)
            if (cand[j][0] == ch && cand[j][1] == rc) { dup = 1; break; }
        if (dup) continue;
        if (!RecKeyExists(h1, ch, rc, off0 + want)) continue;
        cand[nc][0] = ch;
        cand[nc][1] = rc;
        nc++;
    }
    if (!nc) return 0;
    return RecPick(cand, nc, prefer, hint, 0, chap, rec);
}

static const char *VoiceOfRec(int chap, int rec)
{
    int i;
    for (i = 0; i < g_recVoiceN; i++)
        if (g_recVoice[i].chap == chap && g_recVoice[i].rec == rec)
            return g_recVoice[i].id;
    return NULL;
}

/* 引擎把一条记录折成 1~3 行交给 compose，所以这里保留最近几段原文，
   拼成 3 段 / 2 段 / 1 段依次去认（**长优先**：拼得越长越不可能撞车）。
   认出来就直接按记录号播，同一条记录折出来的几行只播一次。 */
#define ACCN 3
static char g_acc[ACCN][256];
static int  g_recLastChap;
static int  g_recHit, g_recHitPlayed;
static int  g_recPlayNow;                 /* 这次的命中是"新的一条记录" → 该播 */
static int  g_playedChap = -1, g_playedRec = -1;   /* 上一次真的播过的记录 */
static int  g_lastHitChap, g_lastHitRec;  /* 最近一次认得的那条（重复 compose 用） */
static char g_recId[9];
static int  g_recChap, g_recRec;
static int  g_accN;
/* 共享字面量的台词第二次出现时，引擎可能只复用已画好的字形而**不再调
   TextOutA**（2026-12-17 实测：0105 rec 3185 要「…………」有 CMPTXT/REC2，
   但整屏没有 LINE，于是记录号通道的播放永远等不到触发点；履历里的 ♪ 却能
   因为 BlIdWrite 不走 LINE 而出现）。
   识别到新记录且查到语音时先挂在这里：正常的 LINE 路径会领取它并播放；
   若 200ms 内一直没有 LINE，由 worker 兜底播放（NativeVeto 仍然生效）。 */
static volatile LONG g_recPending;
static char g_recPendingId[9];
static char g_recPendingKey[256];
static DWORD g_recPendingTick;
static int  g_recPendingChap, g_recPendingRec;   /* 挂起的是哪条记录（续屏区分同条/新条） */

/* ---------------- 履历（追憶）界面里的补丁语音 ----------------
   履历界面不是一行一行地画，而是**每 40~50ms 把整页（十来行）从上到下重新
   compose 一遍**（实机日志：同一串 COMPOSE 以 47ms 周期无限重复）。RecProbe
   的突发检测（RECBURST）本来就把这种整屏重刷挡在门外：不播、不动游标。
   这里在突发期间多做一件事：把这轮认出来的 (章,条号) 按顺序攒起来，
   等下一轮从页面顶端重新开始（compose 的 y 变回小值）时，这一页就算画完了。

   **画完这一页要做什么，由 blplay 决定**（2026-12-12 起默认 0）：
     · 认条（记页）本身照做 —— ♪ 按钮和"写进引擎 voice id 表"都要靠它
       （g_recLineChap/g_recLineRec），和自动播无关；
     · `blplay=0`（默认）：**滚动不出声**。玩家在追憶里一行一行滚着看，
       不该每滚一格就响一句（用户报的就是这个）；想听就点行首那个 ♪。
     · `blplay=1`：恢复旧行为 —— 滚一格播刚滚出来的那一句。 */
#define BL_MINLINE 4          /* 一页至少认得出这么多条才算履历页（正文对话框最多 3 行） */
#define BL_MAXLINE 24
static int  g_blPlay = 0;     /* blplay=0（默认）：履历里**滚动不出声**，只认条给 ♪ 用；
                                 =1 恢复"滚一格播刚滚出来的那句" */
static int  g_blOpen = 0;     /* blopen=0：打开履历时不自动播（默认，实测太吵） */
static int  g_blCurN, g_blPrevN, g_blSeenN;
static int  g_blCurC[BL_MAXLINE], g_blCurR[BL_MAXLINE];
static int  g_blCurL[BL_MAXLINE];      /* 诊断（§3.2）：这一条对应履历 id 表的第几行（-1 = 不知道） */
/* 诊断（§3.2）：上一份打过的 "行号>条号" / "行号:状态" 文本。
   履历每 47ms 重画一整页，只有这两份**变了**才写日志（否则一秒几十行）。 */
static char g_blMapSig[192], g_blSlotSig[192];
static int  g_blPrevC[BL_MAXLINE], g_blPrevR[BL_MAXLINE];   /* 上一张"画好了"的页 */
static int  g_blSeenC[BL_MAXLINE], g_blSeenR[BL_MAXLINE];   /* 上一轮看到的页 */
static int  g_blLastChap = -1, g_blLastRec = -1;   /* 履历里上一次真播的那条 */
static int  g_blLastY;        /* 上一行 compose 的基线 y（判"这一轮从头开始了"） */
static DWORD g_blTick;        /* 最近一次履历 compose 的时刻（超时 = 已经退出履历） */
static DWORD g_blAliveTick;   /* 履历对象最近一次确认还活着的时刻（超时 = 已经离开履历） */
static int  BlNote(int chap, int rec);
static int  g_recLineChap, g_recLineRec;   /* 最近一次"一句的开头"认成哪条（♪ 按钮用） */

/* 这个"全文键"是不是最近认出的那几条记录自己的全文？
   （= 拼起来的文本就是那条记录，只是被引擎折成了两屏） */
static int RecIsLastFull(unsigned h, int *chap, int *rec)
{
    int i;

    if (!h) return 0;
    for (i = 0; i < g_lastRecN; i++) {
        if (g_lastRecVal[i] < 0) continue;
        if (RecKeyExists(h, g_lastRecChap[i], g_lastRecVal[i], OFF_FULL)) {
            *chap = g_lastRecChap[i];
            *rec = g_lastRecVal[i];
            return 1;
        }
    }
    return 0;
}

/* 折行前半截：拼起来的文本还不是整条，但已经是"最近认出的那条记录"的开头。
   必须先判这个，否则 3 屏长句的第二屏会按 16 字锚窗去认同文本的下一条记录
   （0107 的 1766/1810 是同文两份），导致第二屏误认成 1810、重播一遍、
   履历里多出一个 ♪。段键表里有每条记录的每个 16 字窗口，用头/尾两个
   窗口在"上一条记录"的 0 / n-16 偏移处同时命中即可确认是它的前缀。 */
static int RecIsLastPrefix(const unsigned char *u8, const int *off, int n,
                           int *chap, int *rec)
{
    int i, tail;
    unsigned h0, h1;

    if (n < ANCHORCHARS) return 0;
    tail = n - ANCHORCHARS;
    h0 = Fnv1a(u8 + off[0], off[ANCHORCHARS] - off[0]);
    h1 = Fnv1a(u8 + off[tail], off[n] - off[tail]);
    if (!h0 || !h1) return 0;
    for (i = 0; i < g_lastRecN; i++) {
        int c = g_lastRecChap[i], r = g_lastRecVal[i];
        if (r < 0) continue;
        if (!RecKeyExists(h0, c, r, 0)) continue;
        if (!RecKeyExists(h1, c, r, tail)) continue;
        *chap = c;
        *rec = r;
        return 1;
    }
    return 0;
}

static void RecProbe(const char *src)
{    char buf[900];
    unsigned char u8[1024];
    int off[MAXTXTCHARS + 1];
    int k, j, chap = 0, rec = 0, n, hit = 0, prefer;
    int hadPending = 0, hadPendingChap = 0, hadPendingRec = 0;

    if (!g_recsN || !src || !src[0]) return;
    /* 履历 / 追憶 会把整屏旧台词一次性重新 compose 一遍。
       那些行如果照样走匹配，就会把"本章最近条号"一路推到场景末尾（重放的
       那一段全在游标后面 → 整段哑掉：0106 追憶 重放 3263 起一段全静音）。
       所以这里自己做一次突发检测：正常推进时两次 compose 间隔是人的手速，
       整屏重刷是 100ms 内十几条。突发期间**不播、也不动游标**，
       并把游标退回突发开始前的状态。 */
    {
        static DWORD g_recT[8];
        static int   g_recI, g_recBurst;
        static int   g_snapChap[LAST_REC_MAX], g_snapVal[LAST_REC_MAX], g_snapN;
        static DWORD g_snapValid;
        DWORD now = GetTickCount();
        int i, recent = 0;

        for (i = 0; i < 8; i++)
            if (g_recT[i] && (DWORD)(now - g_recT[i]) < 300) recent++;
        g_recT[g_recI++ % 8] = now;
        if (recent == 0) {
            /* 安静的间隔 → 记一份游标快照，突发时退回这里 */
            g_snapN = g_lastRecN;
            for (i = 0; i < g_lastRecN && i < LAST_REC_MAX; i++) {
                g_snapChap[i] = g_lastRecChap[i];
                g_snapVal[i] = g_lastRecVal[i];
            }
            g_snapValid = now;
        }
        if (recent >= 4) {
            if (!g_recBurst) {
                int j2;
                g_recBurst = 1;
                g_burstTick = now;      /* 这一轮突发是什么时候开始的（履历回放要等它稳下来） */
                if (g_snapValid) {
                    g_lastRecN = g_snapN;
                    for (j2 = 0; j2 < g_snapN && j2 < LAST_REC_MAX; j2++) {
                        g_lastRecChap[j2] = g_snapChap[j2];
                        g_lastRecVal[j2] = g_snapVal[j2];
                    }
                }
                QLog("RECBURST", recent, src);
            }
        } else if (recent <= 2) {
            if (g_recBurst) {
                /* 突发结束：把突发期间推进的游标退回快照，正文照旧从"进追忆前那一条"往后走。
                   （突发期间游标是要前进的 —— 否则一页里好几条「…………」全被认成同一条，
                     只有一行拿得到 ♪。） */
                int j2;
                g_recBurst = 0;
                if (g_snapValid) {
                    g_lastRecN = g_snapN;
                    for (j2 = 0; j2 < g_snapN && j2 < LAST_REC_MAX; j2++) {
                        g_lastRecChap[j2] = g_snapChap[j2];
                        g_lastRecVal[j2] = g_snapVal[j2];
                    }
                }
            }
        }
        if (g_recBurst) {
            /* 突发里也认（日志口径不变），但不播、不动游标 */
            g_recBurstSuppress = 1;
        } else {
            g_recBurstSuppress = 0;
        }
    }
    /* 章偏好：认过一句就用那一章；一句都还没认过，就用 spt 打开时记下的章号。
       没有这一步，场景第一句只要是同章出现多次的句子，就会因为
       分不清是哪一章被放弃（0107 重放时第一句就撞上）。 */
    prefer = g_recLastChap ? g_recLastChap : g_chapterHint;
    /* 纯标点行（「」这种空引号）认不出记录，也不该拿去认：
       真字（假名/汉字/字母数字）一个都没有就直接跳过，也不进累积 */
    {
        unsigned char t8[1024];
        int toff[MAXTXTCHARS + 1], real = 0, nn, allow_short = 0;
        nn = NormSeg(src, 0, t8, (int)sizeof(t8), toff, MAXTXTCHARS, &real);
        /* 纯标点行：多数是「」这种空引号，认不出也不该认（以前会把整屏的
           「」都当成同一句反复播）。但「…………」这种**是有录音的**（问卷里
           也填了 ID），归一化之后它也是「」，所以这里改成按［原文长度］放行：
           UTF-8 下 >= 12 字节（= 4 个字）才允许拿去认。
           2026-12-26：短纯标点（「？」「！！」）如果正好是本章游标的下一
           条记录，也放行。这样有 PSP 目标的行不会被 gate 直接丢掉；若下一条
           记录没有目标，recvoice 的 "-" 仍会把它压成静音，不会退回 map。 */
        if (nn > 0 && real == 0 && lstrlenA(src) < 12) {
            int last = LastRecOf(prefer);
            if (prefer > 0 && last >= 0) {
                unsigned hh = Fnv1a(t8, toff[nn]);
                if (hh && RecKeyExists(hh, prefer, last + 1, OFF_FULL))
                    allow_short = 1;
            }
        }
        if (nn <= 0 || (real == 0 && lstrlenA(src) < 12 && !allow_short)) {
            if (lstrlenA(src) <= 26) {
                char b3[96];
                wsprintfA(b3, "SKIP-GATE len=%d nn=%d real=%d", lstrlenA(src), nn, real);
                QLog("SHORTDBG", 0, b3);
            }
            return;
        }
    }
    /* 同一行被重复 compose（引擎每 5 秒会重新合一次）：
       照样记一条 REC2（日志口径不变），但不再重识别、也不再重播 */
    if (g_accN > 0 && lstrcmpA(g_acc[(g_accN - 1) % ACCN], src) == 0) {
        if (g_lastHitChap > 0) {
            const char *vid = VoiceOfRec(g_lastHitChap, g_lastHitRec);
            char b[112];
            g_recHit = vid ? 1 : 0;
            if (vid) {
                g_recChap = g_lastHitChap;
                g_recRec = g_lastHitRec;
                SafeCopy(g_recId, vid, ID_MAX, ID_MAX);
            }
            g_recPlayNow = 0;
            wsprintfA(b, "chap=%d rec=%d vid=%s dup=1",
                      g_lastHitChap, g_lastHitRec, vid ? vid : "-");
            QLog("REC2", g_lastHitRec, b);
        }
        return;
    }

    /* 说话人的名字框是**单独一次 compose**，而且常常排在那句台词之后、
       画出来之前。以前这里无条件清状态，名字一来就把刚认出的台词冲掉，
       于是那行落到文本匹配、变成 NOMAP（0107 的「本当に」「……ええ、本当に」）。
       名字/标签（没有开引号、很短）只进累积，不清状态。 */
    {
        int isName = 1;
        int len = (int)lstrlenA(src);
        if (len > 18) isName = 0;
        if (strstr(src, "\x81\x75") || strstr(src, "\x81\x76") ||
            strstr(src, "\x81\x77") || strstr(src, "\x81\x78"))   /* 「 」 『 』 */
            isName = 0;
        if (!isName) {
            /* 记住"这轮有没有一个还没播出去的挂起语音"。同一条记录折成
               两屏时，第二屏会走到下面把它清掉；若第一屏因为复用字形
               没走到 TextOutA（没有领取），第二屏必须能把它接回来，
               否则这条语音就永远不播了。 */
            if (g_recPending) {
                hadPending = 1;
                hadPendingChap = g_recPendingChap;
                hadPendingRec = g_recPendingRec;
            }
            g_recHit = 0;                 /* 每次 compose 先清，命中再置位 */
            g_recHitPlayed = 0;
            g_recPlayNow = 0;
            InterlockedExchange(&g_recPending, 0);
        }
    }

    /* 「下一句就是它」定点：同文本的行（0105 的「…………」一章里十几条）光靠文本分不开，
       实测正文里也会认成前面那条（日志：行364「…………」认到 rec=349，放出来是别人的长句，
       等待也跟着变成 7 秒）。剧本是一行接一行推进的，所以先看"上一条认出的 + 1"：
         · 履历整屏重刷：用本页上一行的条号（g_blCurR）；
         · 正文推进：用本章游标（LastRecOf）。
       命中的前提是那个条号的文本和这一行完全一致，所以不会串位。 */
    {
        int exp = -1;
        if (g_recBurstSuppress && g_blCurN > 0) {
            exp = g_blCurR[g_blCurN - 1] + 1;
        } else if (prefer > 0) {
            int last = LastRecOf(prefer);
            if (last >= 0) exp = last + 1;
        }
        if (exp >= 0) {
            int n0 = NormSeg(src, 0, u8, (int)sizeof(u8), off, MAXTXTCHARS, NULL);
            if (n0 > 0 && RecKeyExists(Fnv1a(u8, off[n0]), prefer, exp, OFF_FULL)) {
                chap = prefer;
                rec = exp;
                hit = 1;
                k = 1;
                QLog("RECNEXT", rec, g_recBurstSuppress ? "next-of-page" : "next-of-line");
            }
        }
    }

    for (k = (hit ? 0 : ACCN); !hit && k >= 1; k--) {
        int base = g_accN - (k - 1);        /* 最早那一段的序号 */
        if (base < 0) continue;
        buf[0] = 0;
        for (j = 0; j < k - 1; j++) {
            const char *p = g_acc[(base + j) % ACCN];
            if (lstrlenA(buf) + lstrlenA(p) < (int)sizeof(buf) - 2)
                lstrcatA(buf, p);
        }
        if (lstrlenA(buf) + lstrlenA(src) < (int)sizeof(buf) - 2)
            lstrcatA(buf, src);
        n = NormSeg(buf, (int)lstrlenA(buf), u8, (int)sizeof(u8), off, MAXTXTCHARS, NULL);
        if (n <= 0) continue;
        /* k>=2：拼出来的如果正好是"刚才那条记录"自己的全文，说明这只是同一句
           折行的后半截，不是新的一句。必须先判这个 —— 否则 RecPick 会越过
           它去挑脚本里另一份同文本的拷贝（0106：「光伸が居た…」= 3265，
           「気付いて片手を上げる。」拼成全文后却跳到重复块的 3292，
           紧接着「やあ、メートヒェン」被带到 3364、「金子さん」被带到 208）。 */
        if (k >= 2 && RecIsLastFull(Fnv1a(u8, off[n]), &chap, &rec)) {
            hit = 2;
            break;
        }
        if (k >= 2 && RecIsLastPrefix(u8, off, n, &chap, &rec)) {
            hit = 2;
            break;
        }
        if (lstrlenA(src) <= 26) {          /* 短句诊断：每轮 k 都记 */
            int c3 = 0, r3 = 0, okf;
            unsigned hh3 = Fnv1a(u8, off[n]);
            char b4[160];
            okf = RecFindFull(hh3, prefer, g_chapterHint, &c3, &r3);
            wsprintfA(b4, "k=%d n=%d h=%08X full=%d chap=%d rec=%d pref=%d hint=%d",
                      k, n, hh3, okf, c3, r3, prefer, g_chapterHint);
            QLog("SHORTK", k, b4);
        }
        if (RecFindFull(Fnv1a(u8, off[n]), prefer, g_chapterHint, &chap, &rec)) {
            hit = 1;
            break;
        }
        if (RecFindSeg(u8, off, n, prefer, g_chapterHint, &chap, &rec)) {
            hit = 1;
            break;
        }
    }

    /* 2026-12-26：k>1 的说话人名/前一句 + 本行拼接，可能撞上本章更早的
       同名记录（例如 0507 的「……失礼します」被拼成旧 rec287，而当前
       rec385 只有 k=1 才命中）。只在正文里、k>1 命中却退回到本行游标
       之前时，尝试“本行独立文本”的向前候选；履历/追忆的整屏重刷不做。 */
    if (!g_recBurstSuppress && hit == 1 && k > 1 && prefer > 0 &&
        chap == prefer) {
        int last = LastRecOf(prefer);
        if (last >= 0 && rec <= last &&
            ((strstr(src, "\x81\x75") && strstr(src, "\x81\x76")) ||
             (strstr(src, "\x81\x77") && strstr(src, "\x81\x78")))) {
            unsigned char t8c[1024];
            int toffc[MAXTXTCHARS + 1], nnc, c2 = 0, r2 = 0;
            nnc = NormSeg(src, 0, t8c, (int)sizeof(t8c), toffc,
                          MAXTXTCHARS, NULL);
            if (nnc > 0 &&
                RecFindFull(Fnv1a(t8c, toffc[nnc]), prefer, g_chapterHint,
                            &c2, &r2) &&
                c2 == prefer && r2 > last) {
                chap = c2;
                rec = r2;
                hit = 1;
                k = 1;
                QLog("RECFIX", rec, "backward k>1 -> current line");
            }
        }
    }

    /* 短句诊断（2026-12-12）：实机里「え？」「…………」这种两三个真字的行
       从来不响、履历也没有 ♪。这里把"归一化结果 / 哈希 / 本章候选数"打出来，
       看看是哈希没命中、还是候选被章偏好挡掉。只在短行打，日志不会爆。 */
    if (lstrlenA(src) <= 26) {
        unsigned char t8b[256];
        int toffb[MAXTXTCHARS + 1];
        int nn2, real2 = 0, lo2 = 0, hi2 = 0, cnt2 = 0, i2;
        unsigned hh = 0;
        char b2[192];
        nn2 = NormSeg(src, 0, t8b, (int)sizeof(t8b), toffb, MAXTXTCHARS, &real2);
        if (nn2 > 0) hh = Fnv1a(t8b, toffb[nn2]);
        if (hh && RecRangeOf(hh, &lo2, &hi2)) {
            for (i2 = lo2; i2 <= hi2; i2++) {
                if (g_recs[i2].off != OFF_FULL) continue;
                if (prefer > 0 && g_recs[i2].chap == (unsigned short)prefer) cnt2++;
            }
        }
        wsprintfA(b2, "len=%d nn=%d real=%d h=%08X hit=%d pref=%d prefCand=%d burst=%d",
                  lstrlenA(src), nn2, real2, hh, hit, prefer, cnt2, g_recBurstSuppress);
        QLog("SHORTDBG", k, b2);
    }
    if (hit) {
        const char *vid = VoiceOfRec(chap, rec);
        char b[112];
        wsprintfA(b, "chap=%d rec=%d vid=%s k=%d",
                  chap, rec, vid ? vid : "-", k < 1 ? 1 : k > ACCN ? ACCN : k);
        QLog(g_recBurstSuppress ? "REC2B" : "REC2", rec, b);
        if (g_recBurstSuppress) {
            /* 整屏重刷：不播。但**游标要前进** —— 一页里可能有好几条同文本的行
               （「…………」在 0105 就有三四条），游标不动的话它们会被认成同一条，
               去重之后只有一行拿得到 ♪。突发结束时快照会回滚，正文不受影响。 */
            int isNew;
            g_recHit = 1;
            g_recPlayNow = 0;
            g_lastHitChap = 0;
            g_recLastChap = chap;      /* 章号记住：重复文本的短句要靠它才敢认 */
            SetLastRec(chap, rec);
            isNew = BlNote(chap, rec);
            /* ♪ 按钮只插在"这一条在这一轮第一次出现的那一行"（折行的第二屏不插）。
               以前这里还要求 hit==1，结果**正显示的那一句**经常走 hit==2（见下面），
               它就被漏掉了 —— 实机现象：履历页里最新那句没有 ♪。 */
            g_recLineChap = isNew ? chap : 0;
            g_recLineRec = isNew ? rec : 0;
            goto accpush;
        }
        /* hit==2：拼起来的文本 == 刚才那条记录的全文，就是同一句折行的后半屏。
           认领一下（别让文本匹配再去乱配），但不重播、不动游标。 */
        if (hit == 2) {
            g_recHit = 1;
            g_recPlayNow = 0;
            g_lastHitChap = chap;
            g_lastHitRec = rec;
            g_recLastChap = chap;
            QLog("RECCONT", rec, b);
            /* 履历里：这条路也要记页 —— **正显示的那一句**经常是 hit==2
               （它刚被剧情认领过，履历里再拼一遍正好等于那条记录的全文），
               不记的话它不仅没有 ♪，连页表里都缺这一条。
               真正的折行第二屏这时 isNew=0，不会重复插 ♪。 */
            if (g_recBurstSuppress) {
                int isNew = BlNote(chap, rec);
                g_recLineChap = isNew ? chap : 0;
                g_recLineRec = isNew ? rec : 0;
            } else if (hadPending && hadPendingChap == chap && hadPendingRec == rec) {
                /* 第一屏挂起、没走到 TextOutA；第二屏把挂起接回来。 */
                InterlockedExchange(&g_recPending, 1);
                g_recPlayNow = 1;
            }
            goto accpush;
        }
        g_lastHitChap = chap;
        g_lastHitRec = rec;
        g_recLastChap = chap;
        /* 新的正文行（不是履历整屏重刷、不是折行第二屏）：触发 BGM 事件入口
           同步和 PS cue 注入。这里在 compose 阶段，早于这一行真正画出；
           后续的 voice 逻辑照旧。 */
        if (!g_recBurstSuppress)
            BgmOnLine(chap, rec);
        SetLastRec(chap, rec);         /* 下一句只看这条之后的记录 */
        if (vid && vid[0] == '-' && vid[1] == 0) {
            /* recvoice 里写 "-" = 问卷明确"这行不播"：
               记录号认出来了，就**不放**，也不许退回文本匹配去乱配。
               否则像 0103 的「なに？」这种，问卷留空却会被 map 配到别处同一句。 */
            g_recHit = 1;
            g_recPlayNow = 0;
        } else if (vid) {
            g_recHit = 1;
            g_recChap = chap;
            g_recRec = rec;
            SafeCopy(g_recId, vid, ID_MAX, ID_MAX);
            if (chap != g_playedChap || rec != g_playedRec) {
                g_recPlayNow = 1;          /* 换了一条记录 → 播 */
                g_playedChap = chap;
                g_playedRec = rec;
                if (g_csOk) {
                    char fbk[256];
                    Cp932ToUtf8(src, (int)lstrlenA(src), fbk, (int)sizeof(fbk));
                    EnterCriticalSection(&g_cs);
                    lstrcpynA(g_recPendingId, vid, (int)sizeof(g_recPendingId));
                    lstrcpynA(g_recPendingKey, fbk, (int)sizeof(g_recPendingKey));
                    g_recPendingChap = chap;
                    g_recPendingRec = rec;
                    g_recPendingTick = GetTickCount();
                    InterlockedExchange(&g_recPending, 1);
                    LeaveCriticalSection(&g_cs);
                } else {
                    InterlockedExchange(&g_recPending, 0);
                }
            } else if (hadPending && hadPendingChap == chap && hadPendingRec == rec) {
                /* 同一句折成第二屏；第一屏没被 LINE 领取，这里接回来。 */
                InterlockedExchange(&g_recPending, 1);
                g_recPlayNow = 1;
            }
        }
    } else {
        g_lastHitChap = 0;
    }

accpush:
    lstrcpynA(g_acc[g_accN % ACCN], src, (int)sizeof(g_acc[0]));
    g_accN++;
}

/* 离线自测：把一份 cp932 文本（一行一段 compose 原文）喂给 RecProbe，
   看 (章,条号) 认得对不对。JpVoice_RecTest(path) 返回行数。 */
__declspec(dllexport) int JpVoice_RecTest(const char *path)
{
    HANDLE h;
    DWORD size, got = 0;
    char *buf, *p;
    int n = 0;

    if (!g_recsN) { QLog("RECTEST", 0, "recs not loaded"); return 0; }
    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL,
                    OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) { QLog("RECTEST", 0, "no file"); return 0; }
    size = GetFileSize(h, NULL);
    if (size == 0 || size == INVALID_FILE_SIZE || size > (4u << 20)) {
        CloseHandle(h);
        return 0;
    }
    buf = (char *)HeapAlloc(GetProcessHeap(), 0, size + 1);
    if (!buf) { CloseHandle(h); return 0; }
    ReadFile(h, buf, size, &got, NULL);
    CloseHandle(h);
    buf[got] = 0;

    p = buf;
    while (p && *p) {
        char *nl = p;
        while (*nl && *nl != '\n' && *nl != '\r') nl++;
        if (*nl) { *nl = 0; nl++; }
        if (*p) { RecProbe(p); n++; }
        p = nl;
    }
    HeapFree(GetProcessHeap(), 0, buf);
    {
        char b[48];
        wsprintfA(b, "lines=%d", n);
        QLog("RECTEST", n, b);
    }
    FlushLog();                     /* 进程马上就退，别等 worker 线程 */
    return n;
}
static void LoadIpMap(void)
{
    HANDLE h;
    DWORD size, got = 0;
    char *buf, *p;

    if (!g_ipVoice) return;
    h = CreateFileA(g_ipMapPath, GENERIC_READ, FILE_SHARE_READ, NULL,
                    OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) {
        QLog("IPMAP", 0, "no file");
        return;
    }
    size = GetFileSize(h, NULL);
    if (size == 0 || size == INVALID_FILE_SIZE || size > (4u << 20)) {
        CloseHandle(h);
        return;
    }
    buf = (char *)HeapAlloc(GetProcessHeap(), 0, size + 1);
    if (!buf) { CloseHandle(h); return; }
    ReadFile(h, buf, size, &got, NULL);
    CloseHandle(h);
    buf[got] = 0;

    g_ipMap = (IPENT *)HeapAlloc(GetProcessHeap(), 0,
                                 sizeof(IPENT) * (got / 8 + 16));
    if (!g_ipMap) { HeapFree(GetProcessHeap(), 0, buf); return; }

    p = buf;
    while (p && *p) {
        char *nl = p;
        while (*nl && *nl != '\n' && *nl != '\r') nl++;
        if (*nl) { *nl = 0; nl++; }
        if (*p && *p != '#') {
            char *t1 = p, *t2, *t3;
            t2 = t1;
            while (*t2 && *t2 != '\t') t2++;
            if (*t2 == '\t') {
                *t2++ = 0;
                t3 = t2;
                while (*t3 && *t3 != '\t') t3++;
                if (*t3 == '\t') {
                    *t3++ = 0;
                    if (g_ipMapN < (int)(got / 8 + 8) && t3[0]) {
                        g_ipMap[g_ipMapN].end = (int)strtol(t1, NULL, 10);
                        g_ipMap[g_ipMapN].ip = (int)strtol(t2, NULL, 10);
                        SafeCopy(g_ipMap[g_ipMapN].id, t3, ID_MAX, ID_MAX);
                        g_ipMapN++;
                    }
                }
            }
        }
        p = nl;
    }
    HeapFree(GetProcessHeap(), 0, buf);
    if (g_ipMapN > 1) qsort(g_ipMap, (size_t)g_ipMapN, sizeof(IPENT), IpCmp);
    {
        char b[64];
        wsprintfA(b, "entries=%d", g_ipMapN);
        QLog("IPMAP", g_ipMapN, b);
    }
}

/* 查表；命中返回语音 ID，否则 NULL */
static const char *LookupIp(int end, int ip)
{
    int lo = 0, hi;
    if (!g_ipMapN || end <= 0 || ip < 0) return NULL;
    hi = g_ipMapN - 1;
    while (lo <= hi) {
        int mid = (lo + hi) / 2;
        if (g_ipMap[mid].end == end && g_ipMap[mid].ip == ip)
            return g_ipMap[mid].id;
        if (g_ipMap[mid].end < end ||
            (g_ipMap[mid].end == end && g_ipMap[mid].ip < ip)) lo = mid + 1;
        else hi = mid - 1;
    }
    return NULL;
}

#define VMMAX 8
static DWORD_PTR g_vms[VMMAX];
static int g_vmCount;

static void __cdecl JV_OnVM(void *vm)
{
    int i;
    if (!vm || !PlausiblePtr(vm)) return;
    g_vm = (DWORD_PTR)vm;
    for (i = 0; i < g_vmCount; i++)
        if (g_vms[i] == (DWORD_PTR)vm) return;
    if (g_vmCount < VMMAX) {
        char b[48];
        g_vms[g_vmCount++] = (DWORD_PTR)vm;
        wsprintfA(b, "vm=%08X", (unsigned)(DWORD_PTR)vm);
        QLog("VMNEW", g_vmCount - 1, b);
    }
}

/* 每行记一次：IP + 当前指令的三个字段 + 脚本指纹 end */
static void VmState(void)
{
    DWORD ip = 0, tbl = 0, d1 = 0, d2 = 0, d3 = 0, base = 0;
    char b[128];

    if (!g_vm || !PlausiblePtr((void *)g_vm)) return;
    __try {
        ip = *(DWORD *)((BYTE *)g_vm + 0x910);
        tbl = *(DWORD *)((BYTE *)g_vm + 0x908);
        base = *(DWORD *)((BYTE *)g_vm + 0x918);
        if (PlausiblePtr((void *)tbl)) {
            const DWORD *p = (const DWORD *)(tbl + ip * 4);
            d1 = p[1];
            d2 = p[2];
            d3 = p[3];
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return;
    }
    g_curIp = (int)ip;
    g_curEnd = (int)*(DWORD *)((BYTE *)g_vm + 0x90C);
    /* 引擎取文本是 [操作数 + [vm+0x918]] 当下标，所以 idx 才是"第几条" */
    wsprintfA(b, "op=%X sub=%X arg=%X idx=%X end=%X base=%X tbl=%X",
              d1, d2, d3, d3 + base, *(DWORD *)((BYTE *)g_vm + 0x90C), base, (unsigned)tbl);
    QLog("VMIP", (int)ip, b);
}

/* 一行里把**所有见过的 VM** 的状态都记下来：进程里不止一个 VM（章节脚本一个、
   op.spt 之类的系统脚本又一个），只看"最后进过的那个"会拿到错的脚本。
   只有"正停在消息类指令上"（sub=3333001B/5556000E）的那个才用来查表。 */
static void VmStates(void)
{
    DWORD ip, tbl, d1, d2, d3, base;
    char b[128];
    int i;

    for (i = 0; i < g_vmCount; i++) {
        DWORD_PTR vm = g_vms[i];
        volatile int ok = 0;
        ip = tbl = d1 = d2 = d3 = base = 0;
        __try {
            ip = *(DWORD *)((BYTE *)vm + 0x910);
            tbl = *(DWORD *)((BYTE *)vm + 0x908);
            base = *(DWORD *)((BYTE *)vm + 0x918);
            if (PlausiblePtr((void *)tbl)) {
                const DWORD *p = (const DWORD *)(tbl + ip * 4);
                d1 = p[1];
                d2 = p[2];
                d3 = p[3];
            }
            ok = 1;
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            ok = 0;
        }
        if (!ok) continue;
        {
            /* 引擎取文本是两级下标（0x6F9A9 起）：
                 idx = 操作数 + [vm+0x918]
                 v   = [tbl + idx*4]          ← 第二级
                 ptr = tbl + v*4              ← CP932 文本就在这儿
               打出来就能和屏幕上这行对上：既能确认"这条消息来自哪个 VM"，
               也拿到了 msg=idx 这个"第几条"。 */
            char txt[40];
            DWORD idx = d3 + base, v2 = 0;
            volatile int ok2 = 0;
            __try {
                v2 = *(DWORD *)(tbl + idx * 4);
                ok2 = 1;
            } __except (EXCEPTION_EXECUTE_HANDLER) {
                ok2 = 0;
            }
            txt[0] = 0;
            if (ok2 && PlausiblePtr((void *)(tbl + v2 * 4)))
                SafeCopy(txt, (const char *)(tbl + v2 * 4), (int)sizeof(txt), 24);
            wsprintfA(b, "v=%d op=%X sub=%X end=%X msg=%X txt=%s",
                      i, d1, d2, *(DWORD *)((BYTE *)vm + 0x90C), idx, txt);
        }
        QLog("VMSTATE", (int)ip, b);
        if (d2 == 0x3333001B || d2 == 0x5556000E) {
            g_curIp = (int)ip;
            g_curEnd = (int)*(DWORD *)((BYTE *)vm + 0x90C);
            g_vm = vm;
        }
    }
}

/* ---- CGame 对象逐行扫描：找"当前第几条"的游标 -------------------------
   CGame 在全局 RVA 0x1AE554。每画一行就把整个对象（32KB）走一遍，
   统计"这个字段比上一行正好 +1"出现了多少次；连续出现 3 次就记一条 CMCAND。
   真正的游标会一直命中，噪声字段不会。 */
#define CG_N 0x2000
static DWORD          g_cgSnap[CG_N];
static unsigned short g_cgHit[CG_N];
static int            g_cgInit;
static DWORD_PTR      g_cgPtr;

static int Rd32(DWORD_PTR a, DWORD *out)
{
    volatile int ok = 0;
    __try {
        *out = *(DWORD *)a;
        ok = 1;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        ok = 0;
    }
    return ok;
}

static void CGameScan(void)
{
    DWORD_PTR cg;
    int i;
    char b[96];

    if (!g_exe || ImageSize(g_exe) <= 0x1AE554 + 4) return;
    cg = *(DWORD_PTR *)((BYTE *)g_exe + 0x1AE554);
    if (!cg || !PlausiblePtr((void *)cg)) return;
    if (cg != g_cgPtr) {
        g_cgPtr = cg;
        g_cgInit = 0;
        memset(g_cgSnap, 0, sizeof(g_cgSnap));
        memset(g_cgHit, 0, sizeof(g_cgHit));
        wsprintfA(b, "cg=%08X", (unsigned)cg);
        QLog("CGAME", 0, b);
    }

    for (i = 0; i < CG_N; i++) {
        DWORD v;
        if (!Rd32(cg + (DWORD_PTR)i * 4, &v)) {
            g_cgHit[i] = 0;
            continue;
        }
        if (!g_cgInit) {
            g_cgSnap[i] = v;
            continue;
        }
        if (v == g_cgSnap[i] + 1) {
            unsigned h = (unsigned)(g_cgHit[i] + 1);
            g_cgHit[i] = (unsigned short)(h > 60000 ? 60000 : h);
            if (h == 3 || h == 8 || h == 16 || h == 32 || (h % 64) == 0) {
                wsprintfA(b, "off=%X v=%u hits=%u", i * 4, v, h);
                QLog("CMCAND", (int)v, b);
            }
        }
        g_cgSnap[i] = v;
    }
    g_cgInit = 1;
}

__declspec(naked) void JV_HookVM(void)
{
    __asm {
        pushfd
        pushad
        mov  ebp, esp
        push dword ptr [ebp+24]           /* 保存下来的 ecx = VM 对象 */
        call JV_OnVM
        add  esp, 4
        popad
        popfd
        jmp  dword ptr [g_trVM]
    }
}

__declspec(naked) void JV_HookMsgWin(void)
{
    __asm {
        pushfd
        pushad
        mov  ebp, esp
        push dword ptr [ebp+24]           /* 保存下来的 ecx = 窗口对象 */
        call JV_OnMsgWin
        add  esp, 4
        popad
        popfd
        jmp  dword ptr [g_trREGWIN]
    }
}

__declspec(naked) void JV_HookCompose(void)
{
    __asm {
        pushfd
        pushad
        mov  ebp, esp
        push dword ptr [ebp+36]           /* 返回地址 = 调用点 */
        push dword ptr [ebp+52]           /* a4 */
        push dword ptr [ebp+48]           /* a3 */
        push dword ptr [ebp+44]           /* a2 */
        push dword ptr [ebp+40]           /* a1 */
        push dword ptr [ebp+56]           /* arg5 = 原始台词指针 */
        push dword ptr [ebp+24]           /* 保存下来的 ecx = this */
        call JV_OnCompose
        add  esp, 28
        popad
        popfd
        jmp  dword ptr [g_trRECCMP]
    }
}

/* ------------------------------------------------------------------ */
/* sequence substitution                                               */
/* ------------------------------------------------------------------ */

static int NextSeq(char *out)
{
    if (!g_subst || g_seqI >= g_seqN) return 0;
    SafeCopy(out, g_seq[g_seqI++], ID_MAX, ID_MAX);
    return out[0] != 0;
}

/* ------------------------------------------------------------------ */
/* handlers                                                            */
/* ------------------------------------------------------------------ */

/* "pz%06d" -> 条目号。引擎那边（NativePlay）就是用这个格式把条目号变 id 的，
   反过来解析它就能拿回 pak 的键。只认 pz + 纯数字。 */
static int PzEntryOfId(const char *id, int *out)
{
    const char *p;
    int v = 0, n = 0;

    if (!id) return 0;
    if ((id[0] != 'p' && id[0] != 'P') || (id[1] != 'z' && id[1] != 'Z')) return 0;
    for (p = id + 2; *p; p++) {
        if (*p < '0' || *p > '9') return 0;
        if (++n > 9) return 0;
        v = v * 10 + (*p - '0');
    }
    if (n == 0 || v <= 0) return 0;
    *out = v;
    return 1;
}

int __cdecl JV_OnPlayVoice(void *self, const char *id)
{
    char copy[32], repl[ID_MAX];
    SafeCopy(copy, id, (int)sizeof(copy), (int)sizeof(copy));

    g_pvThis = (LONG)(LONG_PTR)self;

    if (g_verbose) QLog("PV", (int)(INT_PTR)self, copy);
    /* id 指针本身：履历的 ♪ 会把"那一行的 id 槽指针"直接传进来，
       拿到这个地址就能反推记录表的基址/步长（静态逆向 0x498E15）。 */
    if (g_verbose) QLog("PVID", (int)(INT_PTR)id, copy);
    /* 调用者是引擎里哪一段（模块内 RVA）：点履历的 ♪ 时看这一行就知道谁在读 voice id */
    if (g_verbose && g_exe && g_pvRet) {
        char b[64];
        wsprintfA(b, "caller=%08X rva=%X", (unsigned)g_pvRet,
                  (unsigned)(g_pvRet - (DWORD)(DWORD_PTR)g_exe));
        QLog("PVRET", (int)(INT_PTR)self, b);
    }

    if ((copy[0] == '!' || copy[0] == 0) && NextSeq(repl)) {
        QLog("SUBST-PV", 0, repl);
        return CallPV(self, repl);
    }
    /* 履历里点原生 ♪（调用者 rva=98E2C）要播的正是我们写进 id 表的那条 pz：
       先把我们自己那条（blplay 自动翻页播的）停掉，否则两条会叠在一起响。 */
    if (g_exe && g_pvRet &&
        (unsigned)(g_pvRet - (DWORD)(DWORD_PTR)g_exe) == 0x98E2Cu) {
        StopPrevVoice();
        StopNativeVoice();
        StopWave();

        QLog("PV-BLCLICK", 0, copy);
        g_watchTick = (LONG)GetTickCount();
    }
    if (!g_newVoice &&
        (copy[0] == 'p' || copy[0] == 'P') &&
        (copy[1] == 'z' || copy[1] == 'Z')) {
        QLog("PV-OFF", 0, copy);
        return 1;
    }
    /* 方案 B：pz* 的播放请求（现阶段唯一的来源就是**履历里点 ♪**）不再交给引擎，
       改成我们自己 waveOut 播 —— UI 一行不改：引擎照旧画 ♪、照旧接点击，我们只把
       "真的去播"这一步换掉。
       为什么可以"不调原函数直接 return"：那个调用点
         00498E23  push edx            ; id 槽指针
         00498E24  mov  eax,[ecx]
         00498E26  call dword ptr [eax+0x104h]   ; PlayVoice
         00498E2C  pop  edi                       ; ★ 返回值根本没人用
       所以 eax 返回什么都行（这里就返回 1 = 已处理）。
       音量/静音/人物別音量走 ApplySelfGain（和正文自播同一套），换句先 StopWave，
       连点不会叠音。 */
    if (!g_native && g_pvSelf) {
        int pvEntry = 0;
        if (PzEntryOfId(copy, &pvEntry)) {
            int samples = 0;
            StopPrevVoice();
            StopNativeVoice();
            StopWave();                 /* 先停上一条（正文自播 / 上一次点 ♪） */
            SafeCopy(g_pzOrigId, copy, (int)sizeof(g_pzOrigId), (int)sizeof(g_pzOrigId));
            if (PlayEntryAudio(pvEntry, &samples)) {
                char b[96];
                wsprintfA(b, "n=%d rate=%d", samples, g_playRate ? (int)g_playRate : g_pakRate);
                QLog("PV-SELF", pvEntry, b);
                g_watchTick = (LONG)GetTickCount();
                InterlockedExchange(&g_voiceTick, (LONG)GetTickCount());
                return 1;               /* 已处理：不把请求转给引擎 */
            }
            /* 包里没有这一条（理论上不会）：退回引擎播，总比没声好 */
            QLog("PV-SELF-FALL", pvEntry, copy);
        }
    }
    return CallPV(self, id);
}

int __cdecl JV_OnLoadPack(void *mgr, const char *id)
{
    char copy[32];
    int r;

    SafeCopy(copy, id, (int)sizeof(copy), (int)sizeof(copy));
    g_audioMgr = (LONG)(LONG_PTR)mgr;

    r = CallLP(mgr, id);
    /* pz 包（我们自己那个 600+MB 的包）在引擎里是"按前缀懒加载"的，第一次调用
       经常直接返回 0 —— 于是用户点履历的 ♪ 第一下是静音（LOADMISS）。
       实测同一次会话里紧接着再调一次就成功，所以这里对 pz 前缀补一次重试。 */
    if (r == 0 && (copy[0] == 'p' || copy[0] == 'P') && (copy[1] == 'z' || copy[1] == 'Z')) {
        r = CallLP(mgr, id);
        QLog(r ? "LOAD-RETRY" : "LOAD-RETRY-FAIL", (int)(INT_PTR)mgr, copy);
    }
    if (g_verbose || r == 0) QLog(r ? "LOAD" : "LOADMISS", (int)(INT_PTR)mgr, copy);
    /* §3.1 逆向：记录解码缓冲，看它是不是异步被填满。
       现在对**所有**语音（含原生 mi/ka/...）都记，用来验证 OGGPATCH：pcmPos 应 = data/2。 */
    if (r) {
        __try {
            DWORD_PTR m = (DWORD_PTR)mgr;
            BYTE *dp = *(BYTE **)(m + 0xa8);
            DWORD dl = *(DWORD *)(m + 0xac);
            if (dp && dl >= 400 && dl <= 4u * 1024u * 1024u) {
                g_decBuf = dp; g_decLen = dl; g_decTick = GetTickCount(); g_decStep = 0;
                PzDecProbe(0);
            }
        } __except (EXCEPTION_EXECUTE_HANDLER) {
        }
    }
    return r;
}

int __cdecl JV_OnPlayChannel(void *obj, int ch)
{
    char idv[64], repl[ID_MAX];
    char *buf;

    g_gameObj = (LONG)(LONG_PTR)obj;

    if (ch < 0 || ch >= CHAN_MAX) {
        if (g_verbose) QLog("PC-OOR", ch, "");
        return CallPC(obj, ch);
    }

    buf = (char *)obj + OFF_CHANID + (SIZE_T)ch * CHANID_STRIDE;
    SafeCopy(idv, buf, (int)sizeof(idv), (int)sizeof(idv));

    if (g_verbose) QLog(idv[0] == '!' || idv[0] == 0 ? "PC-EMPTY" : "PC", ch, idv);
    if (idv[0] && idv[0] != '!') g_lastCh = ch;   /* 只认"真的在播语音"的通道 */
    if (idv[0] && idv[1]) {
        g_chanPrefix[0] = idv[0]; g_chanPrefix[1] = idv[1]; g_chanPrefix[2] = 0;
        lstrcpynA(g_chanId, idv, 9);
        g_chanTick = (LONG)GetTickCount();
    }
    /* 关键：引擎开始播"别人的"语音时，必须马上放弃我们那个缓冲标记 ——
       否则同一个地址被它复用后，我们会去改原版语音的音量（曾把淡出中的原版语音强拉回 0dB）。 */
    if (!(idv[0] == 'p' && idv[1] == 'z')) g_ourBuf = NULL;

    /* 引擎自己开始播一句原生语音 → 立刻把我们正在放的补丁语音停掉。
       不然两条音轨会叠在一起（0105 第 2352 行：原生 ka060041 和上一句补丁同时响）。
       我们自己的 pz 通道不算，那是补丁在走原生通道。 */
    if (idv[0] && idv[0] != '!' && !(idv[0] == 'p' && idv[1] == 'z')) {
        StopPrevVoice();
        StopWave();
        g_engVoiceTick = (LONG)GetTickCount();
        QLog("NATSTOP", ch, idv);
    }

    if ((idv[0] == '!' || idv[0] == 0) && NextSeq(repl)) {
        QLog("SUBST-PC", ch, repl);
        lstrcpynA(buf, repl, CHANID_STRIDE);
    }
    return CallPC(obj, ch);
}

/* ------------------------------------------------------------------ */
/* direct PCM playback (waveOut)                                       */
/*                                                                     */
/* The game mixes through DirectSound, so pushing a sample through its */
/* own voice handlers is fragile.  A patched line is played here with  */
/* waveOut instead: the game's mixer is untouched and the result is    */
/* audible no matter what the script engine does.                      */
/* ------------------------------------------------------------------ */

static BYTE *FindChunk(BYTE *base, DWORD size, const char *id, DWORD *outLen)
{
    DWORD off = 12;                       /* skip "RIFF" size "WAVE" */
    while (off + 8 <= size) {
        DWORD len = *(DWORD *)(base + off + 4);
        if (memcmp(base + off, id, 4) == 0) {
            *outLen = len;
            return base + off + 8;
        }
        off += 8 + len + (len & 1);
    }
    return NULL;
}

static void StopWave(void)
{
    if (g_waveCsOk) EnterCriticalSection(&g_waveCs);
    if (g_hwo) {
        int i;
        /* 「音声を続ける」验证用：StopWave 是"我们自己主动掐断"的唯一出口，
           把已经播了多久记下来 —— 于是"到底停没停"就有客观数据了（WAVSTOP）。
           played 接近 len 时应有的时长 = 播完了；明显短 = 被掐断。 */
        if (g_playLen) {
            char b[96];
            wsprintfA(b, "played=%ums done=%d len=%ub rate=%d",
                      (unsigned)(GetTickCount() - (DWORD)g_playTick),
                      (g_hdr.dwFlags & WHDR_DONE) ? 1 : 0,
                      (unsigned)g_playLen, g_playRate ? (int)g_playRate : g_pakRate);
            QLog("WAVSTOP", 0, b);
        }
        waveOutReset(g_hwo);
        if (g_hdrPrep) {
            /* unprepare only once the driver is really done with the header:
               unpreparing a buffer the mixer still owns, then freeing it, is a
               heap corruption (0xC0000374) on a fast line-to-line sequence.
               等 WHDR_DONE 最多 ~1s；还没 done 就**不** unprepare/close/ZeroMemory，
               把句柄留着（缓存也不释放），等下一次 Stop 再收，避免 use-after-free。 */
            for (i = 0; i < 500 && !(g_hdr.dwFlags & WHDR_DONE); i++) Sleep(2);
            if ((g_hdr.dwFlags & WHDR_DONE) &&
                waveOutUnprepareHeader(g_hwo, &g_hdr, sizeof(g_hdr)) == MMSYSERR_NOERROR)
                g_hdrPrep = FALSE;
        }
        if (!g_hdrPrep) {
            waveOutClose(g_hwo);
            g_hwo = NULL;
            ZeroMemory(&g_hdr, sizeof(g_hdr));
            g_playLen = 0;
        }
    }
    if (g_pcmBuf && !g_hdrPrep) {
        HeapFree(GetProcessHeap(), 0, g_pcmBuf);
        g_pcmBuf = NULL;
    }
    if (g_waveCsOk) LeaveCriticalSection(&g_waveCs);
}

/* data must stay valid until playback ends; owned=1 transfers it to us */
static int PlayPcm(BYTE *data, DWORD len, const WAVEFORMATEX *fmt,
                   int owned, const char *tag)
{
    MMRESULT mr;
    WAVEFORMATEX wfx;
    int ok = 0;

    if (!data || !len || !fmt || len < 64) {
        if (owned) HeapFree(GetProcessHeap(), 0, data);
        return 0;
    }
    if (g_waveCsOk) EnterCriticalSection(&g_waveCs);
    StopWave();
    if (g_hwo) {            /* 上一块还没真正 unprepare 完：这次先不播，别叠上去 */
        if (owned) HeapFree(GetProcessHeap(), 0, data);
        QLog("WAV-BUSY", 0, tag);
        goto out;
    }

    wfx = *fmt;
    wfx.cbSize = 0;
    mr = waveOutOpen(&g_hwo, WAVE_MAPPER, &wfx, 0, 0, CALLBACK_NULL);
    if (mr != MMSYSERR_NOERROR) {
        g_hwo = NULL;
        if (owned) HeapFree(GetProcessHeap(), 0, data);
        QLog("WAV-OPENFAIL", (int)mr, tag);
        goto out;
    }
    if (owned) g_pcmBuf = data;

    ZeroMemory(&g_hdr, sizeof(g_hdr));
    g_hdr.lpData = (LPSTR)data;
    g_hdr.dwBufferLength = len;
    if (waveOutPrepareHeader(g_hwo, &g_hdr, sizeof(g_hdr)) != MMSYSERR_NOERROR ||
        waveOutWrite(g_hwo, &g_hdr, sizeof(g_hdr)) != MMSYSERR_NOERROR) {
        StopWave();
        QLog("WAV-WRITEFAIL", 0, tag);
        goto out;
    }
    g_hdrPrep = TRUE;
    g_playTick = GetTickCount();
    g_playLen = len;
    g_playRate = wfx.nSamplesPerSec;
    {
        char b[96];
        wsprintfA(b, "%s %luhz %uch %lub", tag,
                  (unsigned long)wfx.nSamplesPerSec, wfx.nChannels,
                  (unsigned long)len);
        QLog("WAVPLAY", 0, b);
    }
    ok = 1;
out:
    if (g_waveCsOk) LeaveCriticalSection(&g_waveCs);
    return ok;
}

static int PlayWavBuffer(BYTE *base, DWORD size, int owned, const char *tag)
{
    DWORD fmtLen = 0, datLen = 0;
    BYTE *fmt = FindChunk(base, size, "fmt ", &fmtLen);
    BYTE *dat = FindChunk(base, size, "data", &datLen);
    int ok;

    if (!fmt || !dat || fmtLen < 16 || datLen == 0) {
        if (owned) HeapFree(GetProcessHeap(), 0, base);
        QLog("WAV-BAD", 0, tag);
        return 0;
    }
    /* "dat" points inside the file image, so the allocation itself must be the
       thing kept alive (and later freed) - never the chunk pointer */
    if (g_waveCsOk) EnterCriticalSection(&g_waveCs);
    ok = PlayPcm(dat, datLen, (const WAVEFORMATEX *)fmt, 0, tag);
    if (owned) {
        if (ok) g_pcmBuf = base;
        else HeapFree(GetProcessHeap(), 0, base);
    }
    if (g_waveCsOk) LeaveCriticalSection(&g_waveCs);
    return ok;
}

static int PlayEmbedded(void)
{
    HRSRC hr = FindResourceA(g_inst, MAKEINTRESOURCEA(IDR_WAVE1), RT_RCDATA);
    HGLOBAL hg;
    BYTE *p;
    DWORD n;

    if (!hr) { QLog("WAV-NORES", 0, ""); return 0; }
    hg = LoadResource(g_inst, hr);
    if (!hg) { QLog("WAV-NOLOAD", 0, ""); return 0; }
    p = (BYTE *)LockResource(hg);
    n = SizeofResource(g_inst, hr);
    if (!p || !n) { QLog("WAV-NOLOCK", 0, ""); return 0; }
    return PlayWavBuffer(p, n, 0, "embedded");
}

static int PlayFile(const char *path)
{
    HANDLE h;
    DWORD size = 0, got = 0;
    BYTE *data;

    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING,
                    FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return 0;
    size = GetFileSize(h, NULL);
    if (size == 0 || size == INVALID_FILE_SIZE || size > 64u * 1024u * 1024u) {
        CloseHandle(h);
        return 0;
    }
    data = (BYTE *)HeapAlloc(GetProcessHeap(), 0, size);
    if (!data) { CloseHandle(h); return 0; }
    if (!ReadFile(h, data, size, &got, NULL) || got != size) {
        HeapFree(GetProcessHeap(), 0, data);
        CloseHandle(h);
        return 0;
    }
    CloseHandle(h);
    return PlayWavBuffer(data, size, 1, "file");
}

/* ------------------------------------------------------------------ */
/* compact voice pack                                                  */
/*                                                                     */
/* The PS2 recordings as 48 kHz PCM WAV are ~6.3 GB - far too much to  */
/* hand out.  voices.pak keeps only the lines this patch actually needs */
/* (the PC gaps), downsampled to 24 kHz and stored as IMA ADPCM with a */
/* 2-tap predictor: ~340 MB, decoded here with no external codec.      */
/*                                                                     */
/*   "JPVPAK2\0" u32 ver u32 rate u32 order u32 n                       */
/*   u32 entry[n] u32 offset[n] u32 nbytes[n] <data>                   */
/* ------------------------------------------------------------------ */

#define PAK_MAGIC "JPVPAK2\0"
#define PAK_C1    0x7298
#define PAK_C2    (-0x3350)

static const int kStepTbl[89] = {
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45,
    50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230,
    253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963,
    1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327,
    3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487,
    12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767
};
static const signed char kIdxTbl[16] = {
    -1, -1, -1, -1, 2, 4, 6, 8, -1, -1, -1, -1, 2, 4, 6, 8
};

static char   g_pakPath[MAX_PATH];
static HANDLE g_pakFile = INVALID_HANDLE_VALUE;
static HANDLE g_pakMap;
static const BYTE *g_pak;
static DWORD  g_pakSize;
static int    g_pakN, g_pakRate = 24000, g_pakOrder = 2;

static int LoadPak(void)
{
    DWORD got = 0;
    char magic[8];
    const BYTE *q;
    DWORD ver;

    if (!g_pakPath[0]) return 0;
    g_pakFile = CreateFileA(g_pakPath, GENERIC_READ, FILE_SHARE_READ, NULL,
                            OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (g_pakFile == INVALID_HANDLE_VALUE) { QLog("PAK-NOFILE", 0, g_pakPath); return 0; }
    g_pakSize = GetFileSize(g_pakFile, NULL);
    if (g_pakSize < 24) { QLog("PAK-BAD", 0, "too small"); goto fail; }
    g_pakMap = CreateFileMappingA(g_pakFile, NULL, PAGE_READONLY, 0, 0, NULL);
    if (!g_pakMap) { QLog("PAK-MAPFAIL", 0, ""); goto fail; }
    g_pak = (const BYTE *)MapViewOfFile(g_pakMap, FILE_MAP_READ, 0, 0, 0);
    if (!g_pak) { QLog("PAK-VIEWFAIL", 0, ""); goto fail; }

    memcpy(magic, g_pak, 8);
    if (memcmp(magic, PAK_MAGIC, 8) != 0) { QLog("PAK-BAD", 0, "magic"); goto fail; }
    q = g_pak + 8;
    ver   = *(const DWORD *)q; q += 4;
    g_pakRate  = (int)*(const DWORD *)q; q += 4;
    g_pakOrder = (int)*(const DWORD *)q; q += 4;
    g_pakN     = (int)*(const DWORD *)q; q += 4;
    if (ver != 2 || g_pakRate <= 0 || g_pakN <= 0 ||
        (DWORD)(q - g_pak) + (DWORD)g_pakN * 12 > g_pakSize) {
        QLog("PAK-BAD", ver, "header");
        goto fail;
    }
    QLog("PAK-OK", g_pakN, g_pakPath);
    return g_pakN;
fail:
    if (g_pak) { UnmapViewOfFile(g_pak); g_pak = NULL; }
    if (g_pakMap) { CloseHandle(g_pakMap); g_pakMap = NULL; }
    if (g_pakFile != INVALID_HANDLE_VALUE) { CloseHandle(g_pakFile); g_pakFile = INVALID_HANDLE_VALUE; }
    return 0;
}

/* index of an AFS entry in the pack, or -1 */
static int PakFind(int entry)
{
    const BYTE *base = g_pak + 24;
    int lo = 0, hi = g_pakN - 1;

    while (lo <= hi) {
        int mid = (lo + hi) >> 1;
        int v = (int)((const DWORD *)base)[mid];
        if (v == entry) return mid;
        if (v < entry) lo = mid + 1; else hi = mid - 1;
    }
    return -1;
}

static int PakBlob(int i, const BYTE **src, DWORD *len)
{
    const BYTE *base = g_pak + 24;
    DWORD off, nb;

    if (i < 0 || i >= g_pakN) return 0;
    off = ((const DWORD *)base)[g_pakN + i];
    nb = ((const DWORD *)base)[g_pakN * 2 + i];
    if (off > g_pakSize || nb > g_pakSize || off + nb > g_pakSize) return 0;
    *src = g_pak + off;
    *len = nb;
    return 1;
}

/* IMA ADPCM 4-bit, optional 2-tap predictor; mirrors the pack builder exactly */
static int DecodeIma(const BYTE *src, DWORD len, int order, short *out, int maxOut)
{
    int pred = 0, idx = 0, h1 = 0, h2 = 0, o = 0;
    DWORD i;

    for (i = 0; i < len; i++) {
        int b = src[i], k;
        for (k = 0; k < 2; k++) {
            int nib = k ? (b & 15) : (b >> 4);
            int code = nib & 7, sign = nib & 8, step, vp, v;

            if (o >= maxOut) return o;
            if (order == 2) pred = (PAK_C1 * h1 + PAK_C2 * h2) >> 14;
            step = kStepTbl[idx];
            vp = step >> 3;
            if (code & 4) vp += step;
            if (code & 2) vp += step >> 1;
            if (code & 1) vp += step >> 2;
            v = sign ? pred - vp : pred + vp;
            if (v > 32767) v = 32767;
            else if (v < -32768) v = -32768;
            idx += kIdxTbl[nib];
            if (idx < 0) idx = 0; else if (idx > 88) idx = 88;
            h2 = h1;
            h1 = v;
            out[o++] = (short)v;
        }
    }
    return o;
}

static void PakWaveFormat(WAVEFORMATEX *wfx)
{
    ZeroMemory(wfx, sizeof(*wfx));
    wfx->wFormatTag = WAVE_FORMAT_PCM;
    wfx->nChannels = 1;
    wfx->nSamplesPerSec = (DWORD)g_pakRate;
    wfx->wBitsPerSample = 16;
    wfx->nBlockAlign = 2;
    wfx->nAvgBytesPerSec = (DWORD)g_pakRate * 2;
}

/* 自播（native=0）的音量：waveOut 没有"每块缓冲音量"，只能把引擎那套
   「音声滑条 / 静音 / 登場人物別音声」折算成增益乘到样本上。
   DesiredPzVol() 已经把这三样合成一个"百分之一分贝"值（-10000 = 静音）。 */
static void ApplySelfGain(short *pcm, int n)
{
    LONG db = DesiredPzVol();
    double g;
    int i;

    if (n <= 0) return;
    {
        char b[64];
        wsprintfA(b, "db=%d pct=%d muted=%d", (int)db, ReadVoicePct(),
                  ReadVoiceMuted());
        QLog("SELFPVOL", (int)(db / 100), b);
    }
    if (db <= -10000) { memset(pcm, 0, (size_t)n * sizeof(short)); return; }
    if (db == 0) return;
    g = pow(10.0, (double)db / 2000.0);
    for (i = 0; i < n; i++) {
        int v = (int)(pcm[i] * g);
        if (v > 32767) v = 32767;
        if (v < -32768) v = -32768;
        pcm[i] = (short)v;
    }
}

/* outSamples: 解出来的**真实样本数**（自播时拿它算"这一句要等多久"，
   见 SelfWaitBump）。传 NULL 就不要。 */
static int PlayPakEntry(int entry, int *outSamples)
{
    const BYTE *src;
    DWORD len;
    short *pcm;
    int n, i;
    WAVEFORMATEX wfx;

    if (outSamples) *outSamples = 0;

    i = PakFind(entry);
    if (i < 0) { QLog("PAK-MISS", entry, ""); return 0; }
    if (!PakBlob(i, &src, &len)) { QLog("PAK-RANGE", entry, ""); return 0; }

    pcm = (short *)HeapAlloc(GetProcessHeap(), 0, (size_t)len * 2 * sizeof(short));
    if (!pcm) { QLog("PAK-NOMEM", entry, ""); return 0; }
    n = DecodeIma(src, len, g_pakOrder, pcm, (int)(len * 2));
    if (n <= 0) { HeapFree(GetProcessHeap(), 0, pcm); return 0; }

    ApplySelfGain(pcm, n);      /* 音量 / 静音 / 人物个别音量 */
    PakWaveFormat(&wfx);
    if (outSamples) *outSamples = n;
    return PlayPcm((BYTE *)pcm, (DWORD)n * 2, &wfx, 1, "pak");
}

/* 直接从 cdvaw\pz.vpk 的条目解 Ogg（Vorbis）并播 —— 不经过 IMA 重打包，
   音质就是 pz.vpk 里那份 48k 原声。给 outSamples 回真实样本数（自动翻页要）。 */
static int PlayVpkEntry(int entry, int *outSamples)
{
    char path[MAX_PATH];
    HANDLE h;
    DWORD sz, got = 0, off = 0xFFFFFFFFu, i, n, end = 0, blen = 0, nxt;
    BYTE *vb = NULL;
    unsigned char *ogg = NULL;
    short *pcm = NULL, *own = NULL;
    int ch = 0, rate = 0, ns, ok = 0;
    WAVEFORMATEX wfx;

    if (outSamples) *outSamples = 0;
    if (!g_dllDir[0] || entry < 0) return 0;

    /* pz.vtb（12 字节一条：pzNNNNNN + u32 offset，偏移升序） */
    wsprintfA(path, "%s\\cdvaw\\pz.vtb", g_dllDir);
    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING,
                    FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return 0;
    sz = GetFileSize(h, NULL);
    if (sz == INVALID_FILE_SIZE || sz < 12 || sz > 8u * 1024 * 1024) {
        CloseHandle(h);
        return 0;
    }
    vb = (BYTE *)HeapAlloc(GetProcessHeap(), 0, sz);
    if (!vb) { CloseHandle(h); return 0; }
    if (!ReadFile(h, vb, sz, &got, NULL) || got != sz) {
        HeapFree(GetProcessHeap(), 0, vb);
        CloseHandle(h);
        return 0;
    }
    CloseHandle(h);

    n = sz / 12;
    for (i = 0; i < n; i++) {
        const BYTE *e = vb + (size_t)i * 12;
        int v = 0, k, good = 1;
        if (e[0] != 'p' || e[1] != 'z') continue;
        for (k = 2; k < 8; k++) {
            if (e[k] < '0' || e[k] > '9') { good = 0; break; }
            v = v * 10 + (e[k] - '0');
        }
        if (good && v == entry) {
            off = *(const DWORD *)(e + 8);
            if (i + 1 < n) end = *(const DWORD *)(vb + (size_t)(i + 1) * 12 + 8);
            break;
        }
    }
    HeapFree(GetProcessHeap(), 0, vb);
    if (off == 0xFFFFFFFFu) return 0;

    /* 读整条（条目开头是 44 字节 WAV 头，后面才是 Ogg 流；vtb.offset 指向 RIFF 头）。
       end 未知/越界就用文件尾封顶；传给 stb_vorbis 的必须是 Ogg 流本身（跳过 44 字节）。 */
    wsprintfA(path, "%s\\cdvaw\\pz.vpk", g_dllDir);
    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING,
                    FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return 0;
    sz = GetFileSize(h, NULL);
    if (sz == INVALID_FILE_SIZE || sz <= 0x40 + 44) { CloseHandle(h); return 0; }
    if (end <= off || end > sz - 0x40) end = sz - 0x40;
    if (end <= off + 44) { CloseHandle(h); return 0; }
    blen = end - off - 44;
    ogg = (unsigned char *)HeapAlloc(GetProcessHeap(), 0, blen);
    if (!ogg) { CloseHandle(h); return 0; }
    SetFilePointer(h, (LONG)(0x40 + off + 44), NULL, FILE_BEGIN);
    got = 0;
    if (!ReadFile(h, ogg, blen, &got, NULL) || got < 64) {
        HeapFree(GetProcessHeap(), 0, ogg);
        CloseHandle(h);
        return 0;
    }
    CloseHandle(h);

    ns = stb_vorbis_decode_memory(ogg, (int)got, &ch, &rate, &pcm);
    HeapFree(GetProcessHeap(), 0, ogg);
    if (ns <= 0 || !pcm || ch < 1 || rate < 8000) {
        if (pcm) free(pcm);
        return 0;
    }
    /* 转成我们自己堆上的 16-bit PCM（stb 用 CRT malloc，PlayPcm 用 HeapFree） */
    if (ch > 1) ns *= ch;                      /* 多声道：简单叠成一条 */
    own = (short *)HeapAlloc(GetProcessHeap(), 0, (size_t)ns / (ch > 1 ? ch : 1) * sizeof(short));
    if (!own) { free(pcm); return 0; }
    if (ch == 1) {
        memcpy(own, pcm, (size_t)ns * sizeof(short));
        ns = ns;
    } else {
        int t, c2, m = ns / ch, v;
        for (t = 0; t < m; t++) {
            v = 0;
            for (c2 = 0; c2 < ch; c2++) v += pcm[t * ch + c2];
            own[t] = (short)(v / ch);
        }
        ns = m;
    }
    free(pcm);
    ApplySelfGain(own, ns);
    ZeroMemory(&wfx, sizeof(wfx));
    wfx.wFormatTag = WAVE_FORMAT_PCM;
    wfx.nChannels = 1;
    wfx.wBitsPerSample = 16;
    wfx.nBlockAlign = 2;
    wfx.nSamplesPerSec = (DWORD)rate;
    wfx.nAvgBytesPerSec = (DWORD)rate * 2;
    if (outSamples) *outSamples = ns;
    ok = PlayPcm((BYTE *)own, (DWORD)ns * 2, &wfx, 1, "vpk");
    return ok;
}

/* 无损 FLAC 包（flacplay=1）：cdvaw\pzflac.vpk + pzflac.vtb，条目格式同样是
   44 字节 WAV 头 + 流；流换成标准 FLAC，由 dr_flac 直接解回 48k 单声道 PCM。
   与 Ogg 路径完全并列，文件/配置缺失就退回 Ogg，方便随时回滚。 */
static int PlayFlacEntry(int entry, int *outSamples)
{
    char path[MAX_PATH];
    HANDLE h;
    DWORD sz, got = 0, off = 0xFFFFFFFFu, i, n, end = 0, blen = 0;
    BYTE *vb = NULL, *fl = NULL;
    short *tmp = NULL, *own = NULL;
    drflac *df = NULL;
    drflac_uint64 frames, rd;
    unsigned ch = 0, rate = 0;
    int ns = 0;
    WAVEFORMATEX wfx;

    if (outSamples) *outSamples = 0;
    if (!g_dllDir[0] || entry < 0) return 0;

    wsprintfA(path, "%s\\cdvaw\\pzflac.vtb", g_dllDir);
    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING,
                    FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return 0;
    sz = GetFileSize(h, NULL);
    if (sz == INVALID_FILE_SIZE || sz < 12 || sz > 8u * 1024 * 1024) {
        CloseHandle(h);
        return 0;
    }
    vb = (BYTE *)HeapAlloc(GetProcessHeap(), 0, sz);
    if (!vb) { CloseHandle(h); return 0; }
    if (!ReadFile(h, vb, sz, &got, NULL) || got != sz) {
        HeapFree(GetProcessHeap(), 0, vb);
        CloseHandle(h);
        return 0;
    }
    CloseHandle(h);

    n = sz / 12;
    for (i = 0; i < n; i++) {
        const BYTE *e = vb + (size_t)i * 12;
        int v = 0, k, good = 1;
        if (e[0] != 'p' || e[1] != 'z') continue;
        for (k = 2; k < 8; k++) {
            if (e[k] < '0' || e[k] > '9') { good = 0; break; }
            v = v * 10 + (e[k] - '0');
        }
        if (good && v == entry) {
            off = *(const DWORD *)(e + 8);
            if (i + 1 < n) end = *(const DWORD *)(vb + (size_t)(i + 1) * 12 + 8);
            break;
        }
    }
    HeapFree(GetProcessHeap(), 0, vb);
    vb = NULL;
    if (off == 0xFFFFFFFFu) return 0;

    wsprintfA(path, "%s\\cdvaw\\pzflac.vpk", g_dllDir);
    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING,
                    FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return 0;
    sz = GetFileSize(h, NULL);
    if (sz == INVALID_FILE_SIZE || sz <= 0x40 + 44) { CloseHandle(h); return 0; }
    if (end <= off || end > sz - 0x40) end = sz - 0x40;
    if (end <= off + 44) { CloseHandle(h); return 0; }
    blen = end - off - 44;
    fl = (BYTE *)HeapAlloc(GetProcessHeap(), 0, blen);
    if (!fl) { CloseHandle(h); return 0; }
    SetFilePointer(h, (LONG)(0x40 + off + 44), NULL, FILE_BEGIN);
    got = 0;
    if (!ReadFile(h, fl, blen, &got, NULL) || got < 64) {
        HeapFree(GetProcessHeap(), 0, fl);
        CloseHandle(h);
        return 0;
    }
    CloseHandle(h);

    df = drflac_open_memory(fl, got, NULL);
    if (!df) { HeapFree(GetProcessHeap(), 0, fl); return 0; }
    ch = df->channels;
    rate = df->sampleRate;
    frames = df->totalPCMFrameCount;
    if (ch < 1 || ch > 8 || rate < 8000 || frames < 1 || frames > 100000000u) {
        drflac_close(df);
        HeapFree(GetProcessHeap(), 0, fl);
        return 0;
    }
    tmp = (short *)HeapAlloc(GetProcessHeap(), 0,
                             (size_t)frames * ch * sizeof(short));
    if (!tmp) {
        drflac_close(df);
        HeapFree(GetProcessHeap(), 0, fl);
        return 0;
    }
    rd = drflac_read_pcm_frames_s16(df, frames, tmp);
    drflac_close(df);
    HeapFree(GetProcessHeap(), 0, fl);
    if (rd != frames) { HeapFree(GetProcessHeap(), 0, tmp); return 0; }
    ns = (int)rd;

    if (ch == 1) {
        own = tmp;
    } else {
        int t, c2, m = ns;
        own = (short *)HeapAlloc(GetProcessHeap(), 0, (size_t)m * sizeof(short));
        if (!own) { HeapFree(GetProcessHeap(), 0, tmp); return 0; }
        for (t = 0; t < m; t++) {
            int v = 0;
            for (c2 = 0; c2 < (int)ch; c2++) v += tmp[t * (int)ch + c2];
            own[t] = (short)(v / (int)ch);
        }
        HeapFree(GetProcessHeap(), 0, tmp);
        tmp = NULL;
    }

    ApplySelfGain(own, ns);
    ZeroMemory(&wfx, sizeof(wfx));
    wfx.wFormatTag = WAVE_FORMAT_PCM;
    wfx.nChannels = 1;
    wfx.wBitsPerSample = 16;
    wfx.nBlockAlign = 2;
    wfx.nSamplesPerSec = (DWORD)rate;
    wfx.nAvgBytesPerSec = (DWORD)rate * 2;
    if (outSamples) *outSamples = ns;
    return PlayPcm((BYTE *)own, (DWORD)ns * 2, &wfx, 1, "flac");
}

/* 统一入口：优先无损 FLAC（flacplay=1），再解 pz.vpk（oggplay=1），最后 IMA 包 */
static int PlayEntryAudio(int entry, int *outSamples)
{
    if (g_flacPlay && PlayFlacEntry(entry, outSamples)) return 1;
    if (g_oggPlay && PlayVpkEntry(entry, outSamples)) return 1;
    return PlayPakEntry(entry, outSamples);
}

/* self test helper: dump one decoded entry as a 16-bit WAV */
__declspec(dllexport) int JpVoice_DumpPakEntry(int entry, const char *wavPath)
{
    const BYTE *src;
    DWORD len, w = 0;
    short *pcm;
    int n;
    HANDLE h;
    BYTE hdr[44];
    DWORD bytes, riff, data;

    if (!g_pak && !LoadPak()) return -1;
    if (PakFind(entry) < 0) return -2;
    if (!PakBlob(PakFind(entry), &src, &len)) return -3;
    pcm = (short *)HeapAlloc(GetProcessHeap(), 0, (size_t)len * 2 * sizeof(short));
    if (!pcm) return -4;
    n = DecodeIma(src, len, g_pakOrder, pcm, (int)(len * 2));
    bytes = (DWORD)n * 2;
    riff = 36 + bytes;
    data = bytes;
    memcpy(hdr, "RIFF", 4);
    memcpy(hdr + 4, &riff, 4);
    memcpy(hdr + 8, "WAVEfmt ", 8);
    hdr[16] = 16; hdr[17] = 0; hdr[18] = 0; hdr[19] = 0;
    hdr[20] = 1; hdr[21] = 0;
    hdr[22] = 1; hdr[23] = 0;
    memcpy(hdr + 24, &g_pakRate, 4);
    w = (DWORD)g_pakRate * 2;
    memcpy(hdr + 28, &w, 4);
    hdr[32] = 2; hdr[33] = 0;
    hdr[34] = 16; hdr[35] = 0;
    memcpy(hdr + 36, "data", 4);
    memcpy(hdr + 40, &data, 4);

    h = CreateFileA(wavPath, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) { HeapFree(GetProcessHeap(), 0, pcm); return -5; }
    WriteFile(h, hdr, 44, &w, NULL);
    WriteFile(h, pcm, bytes, &w, NULL);
    CloseHandle(h);
    HeapFree(GetProcessHeap(), 0, pcm);
    return n;
}

/* ------------------------------------------------------------------ */
/* drawn-text capture (registered into JPShim.dll)                     */
/*                                                                     */
/* The game draws its dialogue with TextOutA only, and JPShim already   */
/* intercepts it for the CP932 conversion.  JPShim exports a hook so    */
/* the same call can tell us what text is on screen - that is the key   */
/* to picking the right voice for the current line.                     */
/* ------------------------------------------------------------------ */

/* The game paints the message box every frame, one glyph per TextOutA call,
   so a "frame" is every glyph drawn inside one tick window.  Grouping them by
   y and sorting by x rebuilds the visible lines; comparing a frame with the
   previous one yields the lines that just appeared - exactly what we need to
   know which script line is being read right now. */

/* The game paints every glyph several times (outline/shadow passes a couple of
   pixels apart), and - as the glyph dump showed - it also draws the speaker
   name and the message body into two DIFFERENT device contexts while passing
   the same logical (0,0) to both.  Sorting by coordinates alone therefore
   interleaves "学生" with "「小使いさん…" and mangles the line.  Glyphs are
   kept per device context (per layer, in draw order) and every layer is laid
   out on its own. */

#define MAXG 640
#define MAXL 48
#define MAXLAY 8
#define LINEBUF 224

typedef struct {
    int  x, y;
    char s[8];
    DWORD_PTR p;                 /* the pointer the engine passed to TextOutA */
    int  n;                      /* how many bytes that call carried (1 glyph normally) */
} GLYPH;

static GLYPH g_cur[MAXLAY][MAXG];
static GLYPH g_pre[MAXLAY][MAXG];
static int   g_curN[MAXLAY], g_preN[MAXLAY];
/* a "layer" is a drawing target: the engine keeps one memory DC and swaps the
   selected bitmap (and font) for each text layer, so the bitmap/font/colour
   triple - not the DC handle - is what separates the speaker name from the
   message body */
static void *g_layBmp[MAXLAY], *g_layFont[MAXLAY];
static int   g_layColor[MAXLAY];
static int   g_layN;                     /* layers seen in the current frame */
static DWORD g_frameTick;
static CRITICAL_SECTION g_textCs;        /* glyph buffers: game thread vs worker */
static BOOL  g_textCsOk;
static char  g_emit[MAXL][LINEBUF];      /* lines already emitted this frame */

static int GlyphCmp(const void *va, const void *vb)
{
    const GLYPH *a = (const GLYPH *)va;
    const GLYPH *b = (const GLYPH *)vb;
    if (a->y != b->y) return a->y - b->y;
    if (a->x != b->x) return a->x - b->x;
    return 0;
}

static void Cp932ToUtf8(const char *s, int len, char *out, int cap)
{
    WCHAR w[256];
    int n, i, k = 0;

    out[0] = 0;
    if (len > 200) len = 200;
    n = MultiByteToWideChar(932, 0, s, len, w, 256);
    if (n <= 0) return;
    for (i = 0; i < n && k < cap - 4; i++) {
        WCHAR c = w[i];
        if (c == L'\r' || c == L'\n' || c == L'\t') { out[k++] = ' '; }
        else if (c < 0x80) { out[k++] = (char)c; }
        else if (c < 0x800) {
            out[k++] = (char)(0xC0 | (c >> 6));
            out[k++] = (char)(0x80 | (c & 0x3F));
        } else {
            out[k++] = (char)(0xE0 | (c >> 12));
            out[k++] = (char)(0x80 | ((c >> 6) & 0x3F));
            out[k++] = (char)(0x80 | (c & 0x3F));
        }
    }
    out[k] = 0;
}

static int GlyphXCmp(const void *va, const void *vb)
{
    const GLYPH *a = (const GLYPH *)va;
    const GLYPH *b = (const GLYPH *)vb;
    return a->x - b->x;
}

/* One "run" = one string the engine painted: group by y within a few pixels,
   order by x and drop the outline copies.  The engine paints every glyph 8
   times (x and y offsets of 0/2/4), so a text line shows up as several almost
   identical bands with 8 copies of each character. */
/* 指针/字节数的输出（只在打 TXTPTR 日志时用，可以为 NULL）：
   ps = 这一行第一个字的 TextOutA 指针，pe = 最后一个字的，glen = 第一个字收到的字节数。 */
typedef struct { DWORD_PTR ps, pe; int glen; } LINEPTR;

static int BuildRun(GLYPH *g, int n, char lines[][LINEBUF], int *ys,
                    LINEPTR *lp, int maxLines)
{
    int count = 0, i = 0;

    if (n > 1) qsort(g, (size_t)n, sizeof(GLYPH), GlyphCmp);
    while (i < n && count < maxLines) {
        int y0 = g[i].y;
        int end = i;
        int l = 0, j, lastx = -10000;
        char last[8];
        DWORD_PTR fp = g[i].p, ep = g[i].p;
        int flen = g[i].n;

        while (end < n && (g[end].y - y0) <= 3) end++;
        if (end - i > 1) qsort(g + i, (size_t)(end - i), sizeof(GLYPH), GlyphXCmp);

        lines[count][0] = 0;
        last[0] = 0;
        for (j = i; j < end; j++) {
            int dx = g[j].x - lastx;
            if (last[0] && lstrcmpA(g[j].s, last) == 0 && dx <= 14 && dx >= -14)
                continue;                       /* outline copy */
            if (l < LINEBUF - 8) {
                if (l == 0) { fp = g[j].p; flen = g[j].n; }
                ep = g[j].p;
                lstrcpynA(lines[count] + l, g[j].s, LINEBUF - l);
                l = lstrlenA(lines[count]);
            }
            lstrcpynA(last, g[j].s, (int)sizeof(last));
            lastx = g[j].x;
        }
        i = end;
        if (lstrlenA(lines[count]) > 0) {
            if (ys) ys[count] = y0;   /* 这一行画在哪条基线上（日志 LP 用） */
            if (lp) { lp[count].ps = fp; lp[count].pe = ep; lp[count].glen = flen; }
            count++;
        }
    }
    return count;
}

/* The speaker name and the message body are painted into the SAME bitmap at the
   SAME origin - the draw order shows "学生" then "「小使いさん…" with x restarting
   at 0.  A run therefore ends when x jumps back left: either a big jump (the
   next string starts further left) or a small one at a different character
   (each character is painted 8 times at x+0/2/4, so the same character never
   moves left; a different character moving left is a new string). */
static int BuildLines(GLYPH *g, int n, char lines[][LINEBUF], int *ys,
                      LINEPTR *lp, int maxLines)
{
    int start = 0, count = 0;

    while (start < n && count < maxLines) {
        int end = start + 1;
        while (end < n) {
            int dx = g[end].x - g[end - 1].x;
            if (dx < -20) break;
            if (dx < 0 && lstrcmpA(g[end].s, g[end - 1].s) != 0) break;
            end++;
        }
        count += BuildRun(g + start, end - start, lines + count,
                          ys ? ys + count : NULL,
                          lp ? lp + count : NULL,
                          maxLines - count);
        start = end;
    }
    return count;
}

/* a short run with no quote mark is the speaker name box, not a message line */
static int NameLike(const char *s)
{
    if (lstrlenA(s) > 9) return 0;
    if (strstr(s, "「") || strstr(s, "（") || strstr(s, "『")) return 0;
    return 1;
}

/* ------------------------------------------------------------------ */
/* text -> voice map                                                   */
/*                                                                     */
/* The PS2 chapter scripts (.vmc) were decoded offline: every constant  */
/* pool item is referenced exactly once by an address operand, so the   */
/* reference order in the code area is the script order, and each line  */
/* record carries one voice id beside its text.  JPVoice.map holds      */
/*   normalised-key <TAB> voice-id <TAB> play <TAB> file <TAB> rec       */
/* where "play" is 1 when the PC version does NOT voice that line yet.  */
/* JPVoice.idx maps voice id -> AFS entry number (the ps2_voices file). */
/* ------------------------------------------------------------------ */

typedef struct {
    char *key;
    int   klen;
    char  id[9];
    BYTE  play;
    short file;
    int   rec;
} MAPENT;

typedef struct { char id[9]; int idx; } IDXENT;

static int IdxCmp(const void *a, const void *b);

static MAPENT *g_map;
static int     g_mapN;
static char   *g_mapBuf;
static IDXENT *g_idx;
static int     g_idxN;

static char g_mapPath[MAX_PATH];
static char g_idxPath[MAX_PATH];
static char g_voiceDir[MAX_PATH];
static char g_voiceExt[16] = "ogg";
static int  g_autoVoice = 1;
static int  g_hooks;                    /* opt-in: the entry hooks are diagnostics only */
static int  g_probe;                    /* opt-in: log back traces of every waveOutWrite */
/* 1 = only match text, never touch the engine (no DS hooks, no chara seed,
   no native channel).  Used to bisect 'is the crash ours at all'. */
static int  g_safe;
/* -1 = auto (install when probe/native wants them); 0 = never; 1 = always.
   Lets us test 'DS hooks only, no playback' without a new build. */
static int  g_dshook = -1;
/* 三个入口钩子可以单独关（默认都开）：用来二分到底是哪一个把游戏弄崩的 */
static int  g_hookPV = 1, g_hookLP = 1, g_hookPC = 1;
/* 观察用的 VoiceCmd 钩子：默认关。它们对功能没有任何贡献，
   而且 0x30200 那个函数的前序指令刚好 9 字节，以前按 6 字节打补丁会切坏。 */
static int  g_vcprobe = 0;
/* ---- BGM event-policy override -------------------------------------
   bgm=1: load the compiled event-level BGM policy tables and override the
   PC script BGM handler.  The runtime keys are (chapter, script IP) for a
   PC BGM command and (chapter, old rec) for a line-triggered PS cue.  No
   activity-photo event ID is read at runtime. */
static int  g_bgmPolicy = 0;
static int  g_bgmDebug = 0;
static int  g_bgmConflictPs = 0;     /* 0 = unresolved/mixed passes PC */
static char g_bgmOverridePath[MAX_PATH];
static char g_bgmInjectPath[MAX_PATH];
static char g_bgmEntryPath[MAX_PATH];
static char g_bgmPcRemapPath[MAX_PATH];
static char g_bgmChapterPath[MAX_PATH];
static char g_bgmLinePath[MAX_PATH];
/* 1 = 装"记录号"探针（消息窗口 0x487A0 + 文本合成 0x17420），只记日志 */
static int  g_recProbe = 0;
/* 1 = 装脚本 VM 入口钩子（RVA 0x6EB20），只取 VM 对象、不为每行打 IP */
static int  g_vmHook = 0;
/* 1 = 每 2 秒把声音设置对象打一行出来（找字段用；平时关） */
static int  g_cfgWatch = 0;
/* -1 = 跟随游戏里的「音声を続ける」，0 = 永不自动停，1 = 总是每句停。
   ⚠ 2026-12-13 实测结论（别再重复挖）：界面那个「音声継続」勾选框的值**读不到**——
     · `snd+0x114` bit0 **不跟**勾选框变（本 build 不是它）；
     · `CGame[0..0x8000]`、`snd[0..0x2000]` 在勾选框翻转前后**逐字节无变化**；
     · exe 映像（全局变量）也没有 0↔1 翻转；
     · `continueVoice` 这个键名只在 exe 里当字符串存在，**代码里没有任何指针引用它**；
     · 它也不落盘（`config.fxf` / `sysfile3.sav` 都查过）。
   所以 `vstop=-1`（读 snd+0x114）**不代表界面里的那个勾**，只当实验开关留着；
   对外用 `vstop=0/1`。详见 `_analysis\交接_音声继续_没找到那个字段.md`。 */
static int  g_vstop = 0;
/* 1 = 把没配上的字幕追加到 游戏目录\JPVoice.unmatched.tsv（只增不减，排错用） */
static int  g_unmatched = 0;

/* ---- 履历（backlog）探针 ------------------------------------------
   blprobe=1 时整局都不发声（走 g_forcedDry），只记账：
     LINE  这一帧新吐出来的一行（原有）
     LP    同一行的图层/文字颜色/基线 y/字节长度 —— 和上面那条 LINE 一一对应
     FR    这一帧一共吐了几行（0 表示画面重画了但没有新文字）
   履历到底是"整屏重刷"还是"只刷选中行"，看 FR 的行数和 LP 的 y 就能定。
   平时 0：一个字节都不多写。 */
static int  g_blProbe = 0;
static DWORD g_blFrTick;                /* 上一次打 FR 心跳的时间 */
static int  g_blSeq;                    /* 本帧已经吐了几行（跨图层累计） */
/* backlog 突发检测（只在真播放模式下生效） */
#define BL_SLOTS 8
static DWORD g_blT[BL_SLOTS];
static int   g_blI;
static int   g_inBurst;
static DWORD g_burstTick;
static int   g_burstLines;
static int  g_minLen = 10;              /* bytes of key needed before playing */
static int  g_window = 80;              /* how far ahead a line may be */
static int  g_forcedDry;                /* self test: log instead of play */
static int  g_curFile = -1;
static int  g_curRec = -1;
static int  g_chapterHint;              /* chapter adopted from spt\NNNN.spt */
/* consecutive display lines that matched nothing: after a few in a row the
   matcher allows a long jump backwards to find its place again */
static int  g_missStreak;
static int  g_loose;         /* 模糊匹配(尾部锚定)，默认关：会误配折行半句 */
static char g_dryAcc[768];
static int  g_dryAccLen;
static char g_lastPlayId[9];
static DWORD g_lastPlayTick;
/* 上一条 TXTPTR 记到的指针，只用来在日志里算差值（d 列） */
static DWORD_PTR g_lastTxtPtr;

/* characters dropped before matching: the 2023 remake trimmed the dash family
   ("――") from lines, and one dash otherwise makes a whole line unmatchable.
   Brackets and ！？… are kept - 「先生」and 「先生！」are different recordings.
   Keep in sync with strip_punct() in _analysis/gen_map.py. */
static int IsStripped(int cp)
{
    switch (cp) {
    case 0x3000: case ' ': case '\t': case '\r': case '\n':
    case 0x2010: case 0x2014: case 0x2015: case 0xFF0D:
        return 1;
    }
    return 0;
}

/* 引擎画台词时会把「……」那一段吃掉 —— 不只是行首：脚本里的
   「ええ。……キッス、買いませんか？」在屏幕上就是「ええ。キッス、買いませんか？」。
   重制版自己也是有的句子留、有的句子删，所以两边谁多谁少都不固定。
   这里把 …/―/—/‐ 的连续段在**两边任意位置**都跳过再逐字节比，只要一侧真有段落
   就算"省略号无关的相等"。名字牌（要「…」）也照常参与比较，天然要求同一个人。 */
static int EllipEq(const char *a, int alen, const char *b, int blen, int *outHad,
                   int prefixOk)
{
    const unsigned char *pa = (const unsigned char *)a;
    const unsigned char *pb = (const unsigned char *)b;
    int i = 0, j = 0, had = 0;

    for (;;) {
        /* 跳过 a 侧的一段省略号/破折号 */
        while (i < alen) {
            int cp, len;
            if (pa[i] < 0x80) { cp = pa[i]; len = 1; }
            else if ((pa[i] & 0xE0) == 0xC0 && i + 1 < alen) {
                cp = ((pa[i] & 0x1F) << 6) | (pa[i + 1] & 0x3F); len = 2;
            } else if ((pa[i] & 0xF0) == 0xE0 && i + 2 < alen) {
                cp = ((pa[i] & 0x0F) << 12) | ((pa[i + 1] & 0x3F) << 6) |
                     (pa[i + 2] & 0x3F);
                len = 3;
            } else break;
            if (cp != 0x2026 && cp != 0x2015 && cp != 0x2014 && cp != 0x2010 &&
                cp != 0xFF0D) break;
            i += len;
            had = 1;
        }
        /* 跳过 b 侧的一段 */
        while (j < blen) {
            int cp, len;
            if (pb[j] < 0x80) { cp = pb[j]; len = 1; }
            else if ((pb[j] & 0xE0) == 0xC0 && j + 1 < blen) {
                cp = ((pb[j] & 0x1F) << 6) | (pb[j + 1] & 0x3F); len = 2;
            } else if ((pb[j] & 0xF0) == 0xE0 && j + 2 < blen) {
                cp = ((pb[j] & 0x0F) << 12) | ((pb[j + 1] & 0x3F) << 6) |
                     (pb[j + 2] & 0x3F);
                len = 3;
            } else break;
            if (cp != 0x2026 && cp != 0x2015 && cp != 0x2014 && cp != 0x2010 &&
                cp != 0xFF0D) break;
            j += len;
            had = 1;
        }
        if (i >= alen || j >= blen) break;
        if (pa[i] != pb[j]) { *outHad = had; return 0; }
        i++;
        j++;
    }
    *outHad = had;
    if (i >= alen && j >= blen) return 1;
    /* prefixOk: a display page that stops in the middle of the script line still
       has to reach it (the engine breaks a line at ⏎ and sends the halves) */
    return prefixOk && i >= alen && j < blen;
}

/* strip blanks and the punctuation above from a utf-8 string */
static int NormUtf8(const char *src, char *dst, int cap)
{
    const unsigned char *s = (const unsigned char *)src;
    int n = 0;

    while (*s && n < cap - 5) {
        int cp, len;

        if (s[0] < 0x80) { cp = s[0]; len = 1; }
        else if ((s[0] & 0xE0) == 0xC0 && s[1]) {
            cp = ((s[0] & 0x1F) << 6) | (s[1] & 0x3F); len = 2;
        } else if ((s[0] & 0xF0) == 0xE0 && s[1] && s[2]) {
            cp = ((s[0] & 0x0F) << 12) | ((s[1] & 0x3F) << 6) | (s[2] & 0x3F); len = 3;
        } else if (s[1] && s[2] && s[3]) {
            cp = ((s[0] & 0x07) << 18) | ((s[1] & 0x3F) << 12) |
                 ((s[2] & 0x3F) << 6) | (s[3] & 0x3F); len = 4;
        } else {
            break;
        }
        if (IsStripped(cp)) { s += len; continue; }
        memcpy(dst + n, s, (size_t)len);
        n += len;
        s += len;
    }
    dst[n] = 0;
    return n;
}

static int LoadIdx(void)
{
    HANDLE h;
    DWORD size, got = 0;
    char *buf, *p, *end;
    int cap = 32768;

    h = CreateFileA(g_idxPath, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                    NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) { QLog("IDX-NOFILE", 0, g_idxPath); return 0; }
    size = GetFileSize(h, NULL);
    if (size == 0 || size == INVALID_FILE_SIZE || size > 32u * 1024u * 1024u) {
        CloseHandle(h);
        QLog("IDX-BADSIZE", (int)size, "");
        return 0;
    }
    buf = (char *)HeapAlloc(GetProcessHeap(), 0, size + 2);
    if (!buf) { CloseHandle(h); return 0; }
    if (!ReadFile(h, buf, size, &got, NULL) || got != size) {
        HeapFree(GetProcessHeap(), 0, buf);
        CloseHandle(h);
        return 0;
    }
    CloseHandle(h);
    buf[got] = 0;

    g_idx = (IDXENT *)HeapAlloc(GetProcessHeap(), HEAP_ZERO_MEMORY, (size_t)cap * sizeof(IDXENT));
    if (!g_idx) { HeapFree(GetProcessHeap(), 0, buf); return 0; }
    g_idxN = 0;
    p = buf;
    end = buf + got;
    while (p < end && *p) {
        char *nl = p, *tab;
        while (nl < end && *nl != '\n' && *nl != '\r') nl++;
        if (nl > p) {
            char save = *nl;
            *nl = 0;
            tab = p;
            while (*tab && *tab != '\t') tab++;
            if (*tab == '\t' && g_idxN < cap) {
                *tab = 0;
                if (lstrlenA(p) <= 8) {
                    lstrcpynA(g_idx[g_idxN].id, p, 9);
                    g_idx[g_idxN].idx = (int)strtol(tab + 1, NULL, 10);
                    g_idxN++;
                }
            }
            *nl = save;
        }
        p = nl;
        while (p < end && (*p == '\n' || *p == '\r')) p++;
    }
    HeapFree(GetProcessHeap(), 0, buf);

    /* sort by id so LookupIdx can bisect (~15k entries) */
    if (g_idxN > 1) {
        qsort(g_idx, (size_t)g_idxN, sizeof(IDXENT), IdxCmp);
    }
    QLog("IDX-OK", g_idxN, g_idxPath);
    return g_idxN;
}

static int LookupIdx(const char *id)
{
    int lo = 0, hi = g_idxN - 1, mid, c;

    while (lo <= hi) {
        mid = (lo + hi) / 2;
        c = lstrcmpA(id, g_idx[mid].id);
        if (c == 0) return g_idx[mid].idx;
        if (c < 0) hi = mid - 1;
        else lo = mid + 1;
    }
    return -1;
}

static int LoadMap(void)
{
    HANDLE h;
    DWORD size, got = 0;
    char *buf, *p, *end;
    int cap = 262144;      /* 29k lines today, and the same line may repeat per scene */

    h = CreateFileA(g_mapPath, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                    NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) { QLog("MAP-NOFILE", 0, g_mapPath); return 0; }
    size = GetFileSize(h, NULL);
    if (size == 0 || size == INVALID_FILE_SIZE || size > 64u * 1024u * 1024u) {
        CloseHandle(h);
        QLog("MAP-BADSIZE", (int)size, "");
        return 0;
    }
    buf = (char *)HeapAlloc(GetProcessHeap(), 0, size + 2);
    if (!buf) { CloseHandle(h); return 0; }
    if (!ReadFile(h, buf, size, &got, NULL) || got != size) {
        HeapFree(GetProcessHeap(), 0, buf);
        CloseHandle(h);
        return 0;
    }
    CloseHandle(h);
    buf[got] = 0;
    g_mapBuf = buf;

    g_map = (MAPENT *)HeapAlloc(GetProcessHeap(), HEAP_ZERO_MEMORY,
                                (size_t)cap * sizeof(MAPENT));
    if (!g_map) return 0;
    g_mapN = 0;

    p = buf;
    end = buf + got;
    while (p < end && *p) {
        char *nl = p, *f[4], *q;
        int nf = 0;
        while (nl < end && *nl != '\n' && *nl != '\r') nl++;
        if (nl > p) {
            char save = *nl;
            *nl = 0;
            q = p;
            f[nf++] = p;
            while (*q && nf < 4) {
                if (*q == '\t') { *q = 0; f[nf++] = q + 1; }
                q++;
            }
            if (nf >= 2 && g_mapN < cap && f[0][0]) {
                MAPENT *e = &g_map[g_mapN];
                e->key = f[0];
                e->klen = (int)strlen(f[0]);
                lstrcpynA(e->id, f[1], 9);
                e->play = (nf >= 3) ? (BYTE)atoi(f[2]) : 1;
                e->file = (short)((nf >= 4) ? atoi(f[3]) : -1);
                if (nf >= 4) {
                    char *t = f[3];
                    while (*t && *t != '\t') t++;
                    e->rec = (*t == '\t') ? atoi(t + 1) : -1;
                } else e->rec = -1;
                /* id 为空的条目照收：那是问卷"留空 = 静音"的标记（play=2），
                   靠它做 (章, 键) 否决。 */
                if (e->id[0] || e->play == 2) g_mapN++;
            }
            *nl = save;
        }
        p = nl;
        while (p < end && (*p == '\n' || *p == '\r')) p++;
    }
    QLog("MAP-OK", g_mapN, g_mapPath);
    return g_mapN;
}

/* count matching entries; prefer ones just ahead of the current position */
static int IdxCmp(const void *a, const void *b)
{
    return lstrcmpA(((const IDXENT *)a)->id, ((const IDXENT *)b)->id);
}

/* mode 0: any entry (last resort)                                      */
/* mode 1: same chapter, only records after the cursor (the normal path) */
/* mode 2: same chapter, any record (recovers from a big jump)           */
/* exact 1: only keys of exactly this length - a short line must not match
   a longer line that merely starts with it (that is the "one line late"
   voice: 「なるほど」 picking 「……なるほど、それは土田君の力？……」) */
/* ---- 本章"明确静音"的键集合（map 第三列 = 2）---------------------------
   问卷里留空的行在 map 里记成 play=2。位置锚不可靠 —— 同名台词在剧本里出现
   多次时，匹配器的光标和问卷记的位置会分叉（实测漂到 341 / 2851 / 3001）。
   所以改成按 (章, 键) 否决：某文本在本章被标过静音，就不再允许任何有声条目
   配到它。代价：同章里该文本的其它合法出现也会静音 —— 有意的取舍，
   宁可少一句，也不要张冠李戴。 */
static unsigned __int64 *g_silHash;
static int g_silN;

static unsigned __int64 SilHash(int chapter, const char *s)
{
    unsigned __int64 h = 1469598103934665603ULL ^ (unsigned)(chapter + 1);
    while (s && *s) { h ^= (unsigned char)*s++; h *= 1099511628211ULL; }
    return h;
}

static int SilCmp(const void *a, const void *b)
{
    unsigned __int64 x = *(const unsigned __int64 *)a;
    unsigned __int64 y = *(const unsigned __int64 *)b;
    return (x < y) ? -1 : (x > y) ? 1 : 0;
}

static void SilentInit(void)
{
    int i, n = 0;
    if (g_silHash) return;
    g_silHash = (unsigned __int64 *)HeapAlloc(GetProcessHeap(), 0,
                                              sizeof(unsigned __int64) * (size_t)(g_mapN + 1));
    if (!g_silHash) return;
    for (i = 0; i < g_mapN; i++) {
        MAPENT *e = &g_map[i];
        if (e->play != 2 || e->file < 0) continue;
        g_silHash[n++] = SilHash(e->file, e->key);
    }
    if (n > 1) qsort(g_silHash, (size_t)n, sizeof(unsigned __int64), SilCmp);
    g_silN = n;
    QLog("SILENTSET", n, "chapter-key pairs");
}

static int IsSilent(int chapter, const char *key)
{
    unsigned __int64 h;
    int lo = 0, hi;
    if (chapter < 0 || !key || !key[0]) return 0;
    SilentInit();
    if (g_silN <= 0) return 0;
    h = SilHash(chapter, key);
    hi = g_silN - 1;
    while (lo <= hi) {
        int mid = (lo + hi) >> 1;
        if (g_silHash[mid] == h) return 1;
        if (g_silHash[mid] < h) lo = mid + 1; else hi = mid - 1;
    }
    return 0;
}

static int ScanCand(const char *cand, int clen, int mode, int ahead, int exact,
                    int allowWild, int *outEntry, int *outDistinct)
{    int i, distinct = 0, chosen = -1, chosenRec = 0x7fffffff;
    char ids[12][9];

    *outEntry = -1;
    *outDistinct = 0;
    for (i = 0; i < g_mapN; i++) {
        MAPENT *e = &g_map[i];
        /* entries from the extra PSP/PS2 scripts (special, syuki, op...) carry
           file = -1: they belong to no PC chapter, so they may match anywhere
           and their record numbers take part in no ordering */
        int wild = (e->file < 0);
        if (wild && !allowWild) continue;

        if (mode == 3) {
            /* loose pass: the key must *end* with the candidate.  The remake
               re-added words at the front (PC 「小使いさん、何か用？」 vs the
               recording's 「何か用？」), so the tail is what still agrees.
               Anchoring to the end keeps this from matching a random fragment. */
            if (!wild && e->file != g_curFile) continue;
            if (!wild && g_curRec >= 0 && e->rec < g_curRec - 40)
                continue;
            if (e->klen < clen) continue;
            if (memcmp(e->key + e->klen - clen, cand, (size_t)clen) != 0) continue;
        } else {
            if (e->klen < clen || memcmp(e->key, cand, (size_t)clen) != 0) continue;
            if (exact && e->klen != clen) continue;
            if (mode >= 1 && !wild) {
                if (e->file != g_curFile) continue;
            }
            if (mode == 1 && !wild) {
                if (e->rec <= g_curRec) continue;
                if (ahead > 0 && e->rec > g_curRec + ahead) continue;
            }
            /* mode 2 recovers from a jump, but only a short one: jumping back to
               a far earlier record with the same word is exactly the "voice from
               another scene" symptom (「なるほど」 matching rec 1033 mid-scene).
               A real save-load resets the cursor through the .spt hook. */
            if (mode == 2 && !wild && g_curRec >= 0 &&
                e->rec < g_curRec - 40)
                continue;
        }
        /* 否决：本章这个文本被问卷标过"留空" → 有声条目一律不许配它。
           不依赖位置，也不依赖窗口宽窄。 */
        if (!wild && e->play == 1 && IsSilent(e->file, e->key)) continue;
        if (distinct < 12) {
            int j, dup = 0;
            for (j = 0; j < distinct; j++)
                if (lstrcmpA(ids[j], e->id) == 0) { dup = 1; break; }
            if (!dup) lstrcpynA(ids[distinct++], e->id, 9);
        }
        /* a wildcard entry never wins against a chapter-local one */
        {
            int rec = wild ? 0x40000000 : e->rec;
            if (chosen < 0 || rec < chosenRec) { chosen = i; chosenRec = rec; }
        }
    }
    *outEntry = chosen;
    *outDistinct = distinct;
    return chosen >= 0;
}

/* Last-resort scan: compare ignoring the …/―/—/‐ runs on both sides.  Used only
   after every exact pass has failed, so a plain 「はっ」 still prefers its own key. */
static int ScanStripped(const char *cand, int clen, int mode, int ahead,
                        int allowWild, int prefixOk,
                        int *outEntry, int *outDistinct)
{
    int i, distinct = 0, chosen = -1, chosenRec = 0x7fffffff;
    char ids[12][9];

    *outEntry = -1;
    *outDistinct = 0;
    if (clen <= 0) return 0;

    for (i = 0; i < g_mapN; i++) {
        MAPENT *e = &g_map[i];
        int wild = (e->file < 0);
        int had = 0, rec;

        if (wild && !allowWild) continue;
        if (!EllipEq(cand, clen, e->key, e->klen, &had, prefixOk)) continue;
        if (!had) continue;                       /* 完全一样：精确匹配那一步已经管了 */

        if (!wild && mode >= 1) {
            if (e->file != g_curFile) continue;
            if (mode == 1) {
                if (e->rec <= g_curRec) continue;
                if (ahead > 0 && e->rec > g_curRec + ahead) continue;
            } else if (g_curRec >= 0 && e->rec < g_curRec) {
                /* never rewind: a stripped key exists in every scene, and pulling
                   the cursor back is what makes the *later* lines go silent */
                continue;
            }
        }
        if (distinct < 12) {
            int j, dup = 0;
            for (j = 0; j < distinct; j++)
                if (lstrcmpA(ids[j], e->id) == 0) { dup = 1; break; }
            if (!dup) lstrcpynA(ids[distinct++], e->id, 9);
        }
        rec = wild ? 0x40000000 : e->rec;
        if (chosen < 0 || rec < chosenRec) { chosen = i; chosenRec = rec; }
    }
    *outEntry = chosen;
    *outDistinct = distinct;
    return chosen >= 0;
}

static char g_pendPath[MAX_PATH];
static char g_pendId[9];
static volatile LONG g_pendSeq, g_pendDone;
static volatile LONG g_pendEntry = -1;   /* >=0: play from voices.pak */

static void *GameObj(void);              /* defined next to Replay() below */
static DWORD ImageSize(HMODULE m);       /* defined in the probe section below */

/* ---- 原生播放的音量跟随 ---------------------------------------------------
   引擎的音量是"播放前对该缓冲 SetVolume"实现的（脚本 voice 指令那条路径），
   我们塞通道槽 + PlayChannel 跳过了那一步，所以缓冲停在 0dB：既偏响，滑条也无效。
   这里记下引擎对它自己语音缓冲设过的音量（= 总音量 x 音声 x 角色修正的结果），
   等我们自己的缓冲建好时，用同一个值补一次 SetVolume。 */
#define VOICEBUF_MAX 48
static void *g_voiceBufs[VOICEBUF_MAX];
static int   g_voiceBufN;
static volatile LONG g_lastVoiceVol;
static int   g_lastVoiceVolOk;
static volatile LONG g_pzWanted;      /* NativePlay 打过的时间戳 */
static LONG  g_ourVol;
static LONG  g_pzVolIni;

/* 音声滑条百分比（60..100）。链路来自内存取证：
   CGame(RVA 0x1AE554) + 0x364 -> 声音设置对象 -> +0xF8 = 音声(%)
   （把「音声」拉到最左/最右各存一次整进程快照，diff 出唯一 100<->60 的字段） */
#define OFF_SNDCFG   0x364
#define OFF_VOICEVOL 0xF8

static int ReadVoicePct(void)
{
    BYTE *base = (BYTE *)g_exe;
    void *cg, *snd;
    int pct;

    if (!g_exe) return -1;
    if (ImageSize(g_exe) <= 0x1AE554 + 4) return -1;
    cg = *(void **)(base + 0x1AE554);
    if (!cg) return -1;
    __try {
        snd = *(void **)((BYTE *)cg + OFF_SNDCFG);
        if (!snd) return -1;
        pct = *(int *)((BYTE *)snd + OFF_VOICEVOL);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return -1;
    }
    if (pct < 0 || pct > 100) return -1;
    return pct;
}

/* 「自動送り速度」当前档位：0..4（最低..最高）。
   位置：CGame + 0x364 -> 设置对象 + 0x120（实测拖第二页的滑条只改这一格）。
   引擎的 5 档等待表也在场景对象里：voiceLastWaitAuto1..5 / noVoiceLastWaitAuto1..5。 */
#define OFF_AUTOSPEED 0x120

static int ReadAutoSpeedIdx(void)
{
    BYTE *base = (BYTE *)g_exe;
    void *cg, *snd;
    int v;

    if (!g_exe) return -1;
    if (ImageSize(g_exe) <= 0x1AE554 + 4) return -1;
    cg = *(void **)(base + 0x1AE554);
    if (!cg) return -1;
    __try {
        snd = *(void **)((BYTE *)cg + OFF_SNDCFG);
        if (!snd) return -1;
        v = *(int *)((BYTE *)snd + OFF_AUTOSPEED);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return -1;
    }
    if (v < 0 || v > 4) return -1;
    return v;
}

/* 音声静音 checkbox：同一对象 +0x108，1=开 0=静音（实测：点开变 0，取消回 1） */
#define OFF_VOICEMUTE 0x108

static int ReadVoiceMuted(void)
{
    BYTE *base = (BYTE *)g_exe;
    void *cg, *snd;
    int flag;

    if (!g_exe || ImageSize(g_exe) <= 0x1AE554 + 4) return 0;
    cg = *(void **)(base + 0x1AE554);
    if (!cg) return 0;
    __try {
        snd = *(void **)((BYTE *)cg + OFF_SNDCFG);
        if (!snd) return 0;
        flag = *(int *)((BYTE *)snd + OFF_VOICEMUTE);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return 0;
    }
    return flag == 0;          /* 0 = 静音 */
}

/* ---- 「登場人物個別音声」：直接读引擎里那 7/8 个值 ----------------------------
   位置（反汇编 + 现场实测，2026-12-12）：
       CGame = *(exe + 0x1AE554);   snd = *(CGame + 0x364);
       dword = *(DWORD *)(snd + 0x5D4 + (idx / 6) * 4);
       val   = (dword >> ((idx % 6) * 5)) & 0x1F;
       if (val & 0x10) val -= 0x20;                （5 位有符号）
   滑块范围 -10..10（config.fxf 的 charaVoiceVolumeMin/Max），0 = 正中间 = 原音量。

   引擎的最终百分比 = 音声% + val * *(int *)(CGame + 0x741C)（本机 = 2），再夹到 0..100：
       RVA 0x32F60（CGame 虚表 +0x264）：前缀 -> 角色号 -> snd 虚表 +0x48（= 0x1D850）
                                         -> 5 位取值 -> imul [CGame+0x741C]
       RVA 0x351A3：pct = 音声% + 上面那个值；clamp 0..100；call [通道虚表+0x14]
       RVA 0xF99C0：SetVolume((pct - 100) * 100)
   实测对齐：idx0（日向）= -10 时引擎给 ka 语音 -3100（-1100 + -2000）；
             idx5（金子）= 0 时 mt 仍是 -1100。所以 **1 个单位 = 2 个点 = dsvol 200**。

   角色号（idx）不是"我们自己的分组"：它是引擎 [CGame+0x3C] 那张组表的下标，
   组表内容（现场 dump）= [ka] [mi] [az] [ho,sh] [ma] [mt] [nr]，正好就是设置页
   那 7 条滑条的顺序（日向/月村/火浦/水川/木下/金子/土田；水川与木下共用第 4 格
   是因为 ho(抱月) 和 sh(繁) 在引擎里算同一格）。所以这里不写死对应关系，而是
   照抄引擎的换算链条「语音 ID 前两位 -> [CGame+0x3C0] 记录号 -> [CGame+0x3C] 组号」，
   引擎认哪个前缀、怎么合并，这边就一模一样，永不脱节。 */
#define OFF_CHARAVOL    0x5D4
#define OFF_CHARASCALE  0x741C
#define OFF_CHARPREFIX  0x3C0
#define OFF_CHARGROUP   0x3C
#define CHARA_READ_FAIL (-1000)

/* 读第 idx 个角色音量（-10..10）；读不到返回 CHARA_READ_FAIL */
static int ReadCharaVal(int idx)
{
    BYTE *base = (BYTE *)g_exe;
    void *cg, *snd;
    DWORD dw;
    int v;

    if (!g_exe || idx < 0 || idx > 71) return CHARA_READ_FAIL;
    if (ImageSize(g_exe) <= 0x1AE554 + 4) return CHARA_READ_FAIL;
    cg = *(void **)(base + 0x1AE554);
    if (!cg) return CHARA_READ_FAIL;
    __try {
        snd = *(void **)((BYTE *)cg + OFF_SNDCFG);
        if (!snd) return CHARA_READ_FAIL;
        dw = *(DWORD *)((BYTE *)snd + OFF_CHARAVOL + (idx / 6) * 4);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return CHARA_READ_FAIL;
    }
    v = (int)((dw >> ((idx % 6) * 5)) & 0x1F);
    if (v & 0x10) v -= 0x20;
    if (v < -16 || v > 15) return CHARA_READ_FAIL;
    return v;
}

/* 每单位对应几个百分点：[CGame+0x741C]，实测 2。读歪了退回 2。 */
static int ReadCharaScale(void)
{
    BYTE *base = (BYTE *)g_exe;
    void *cg;
    int s;

    if (!g_exe || ImageSize(g_exe) <= 0x1AE554 + 4) return 2;
    cg = *(void **)(base + 0x1AE554);
    if (!cg) return 2;
    __try { s = *(int *)((BYTE *)cg + OFF_CHARASCALE); }
    __except (EXCEPTION_EXECUTE_HANDLER) { return 2; }
    if (s < 0 || s > 8) return 2;
    return s;
}

/* 引擎角色号的前缀退路。引擎表里只有 8 个"主"前缀（no/ka/mi/az/ho/sh/ma/mt/nr），
   kn/m1/a1/69/70/h1/h5/my/mn/nz/35 这些"同一个人的另一种写法"它不认 —— 但对我们来说
   就是同一个人，所以这里补齐。编号 = 设置页格子顺序 = 引擎组表顺序（现场 dump 过）：
       0 日向 要(ka/kn)        1 月村 幹彦(mi/m1)      2 火浦 あずさ(az/a1/69/70)
       3 水川 抱月(ho/h1/h5/48) 与 繁(sh/h2) 共用第 4 格
       4 木下 真弓(ma/my)      5 金子 光伸(mt/mn)      6 土田 憲実(nr/nz/35)
   证据：现场 dump [CGame+0x3C] 组表 = [ka] [mi] [az] [ho,sh] [ma] [mt] [nr]；
   实测 日向=-10 时 ka 语音 -3100、金子=0 时 mt 语音 -1100；
   设置页 7 格（日向/月村/火浦/水川/木下/金子/土田）与该顺序一一对应。 */
static const struct { char p[4]; int idx; } g_engPrefGrp[] = {
    {"ka", 0}, {"kn", 0},
    {"m1", 1}, {"mi", 1},
    {"az", 2}, {"a1", 2}, {"69", 2}, {"70", 2},
    {"ho", 3}, {"h1", 3}, {"h5", 3}, {"48", 3},
    {"sh", 3}, {"h2", 3},
    {"ma", 4}, {"my", 4},
    {"mt", 5}, {"mn", 5},
    {"nr", 6}, {"nz", 6}, {"35", 6},
};

static int CharaEngIdxOfPrefix(const char *p)
{
    int i;
    if (!p || !p[0] || !p[1]) return -1;
    for (i = 0; i < (int)(sizeof(g_engPrefGrp) / sizeof(g_engPrefGrp[0])); i++)
        if (g_engPrefGrp[i].p[0] == p[0] && g_engPrefGrp[i].p[1] == p[1])
            return g_engPrefGrp[i].idx;
    return -1;
}

/* 语音 ID（前两位）-> 引擎的角色号 idx（= 设置页格子序号 = 位域下标）。
   完全照抄 RVA 0x32E40 + 0x459E60：     tab = *(void **)(CGame + 0x3C0)；tab+8 = 记录条数，tab+0xC = 记录基址（步长 0x100）
     记录头两字节 = 小写化的语音前缀；引擎从记录 1 起、循环变量每次 +2（记录号 +1）地找。
   命中后：组表 = *(void **)(CGame + 0x3C)；+0x234 开关、+0x1DC 数组、+0x1F0 条数；
   每个元素指向 [条数][成员...]，成员等于"记录号"时返回该元素的下标（引擎再 dec）。
   引擎表里没有的前缀（kn/m1/a1/69… 同角色的另一种写法）退回静态表 g_prefGrp。 */
static int CharaIdxOfPrefix(const char *id)
{
    BYTE *base = (BYTE *)g_exe;
    void *cg;
    int result = -1;

    if (!g_exe || !id || !id[0] || !id[1]) return -1;
    if (ImageSize(g_exe) > 0x1AE554 + 4) {
        cg = *(void **)(base + 0x1AE554);
        if (cg) {
            __try {
                void *tab = *(void **)((BYTE *)cg + OFF_CHARPREFIX);
                if (tab) {
                    int cnt = *(int *)((BYTE *)tab + 8);
                    BYTE *recs = *(BYTE **)((BYTE *)tab + 0xC);
                    if (recs && cnt > 2 && cnt < 4096) {
                        unsigned char a = (unsigned char)id[0] | 0x20;
                        unsigned char b = (unsigned char)id[1] | 0x20;
                        int step, recno;
                        for (step = 2; step < cnt; step += 2) {
                            BYTE *e = recs + ((DWORD)step / 2) * 0x100;
                            int hit = -1;
                            if (((e[0] | 0x20) != a) || ((e[1] | 0x20) != b)) continue;
                            recno = step / 2;
                            {
                                void *grp = *(void **)((BYTE *)cg + OFF_CHARGROUP);
                                if (grp && *(int *)((BYTE *)grp + 0x234)) {
                                    void **arr = *(void ***)((BYTE *)grp + 0x1DC);
                                    int n = *(int *)((BYTE *)grp + 0x1F0);
                                    if (arr && n > 0 && n < 64) {
                                        int g, j;
                                        for (g = 0; g < n && hit < 0; g++) {
                                            int *p = (int *)arr[g];
                                            int m;
                                            if (!p) continue;
                                            m = p[0];
                                            if (m <= 0 || m > 64) continue;
                                            for (j = 0; j < m; j++)
                                                if (p[1 + j] == recno) { hit = g; break; }
                                        }
                                    }
                                }
                            }
                            /* 组表里没找到时引擎回的是记录号本身，再 dec */
                            result = (hit >= 0) ? hit : recno - 1;
                            if (hit < 0 && recno <= 0) result = -1;
                            break;
                        }
                    }
                }
            } __except (EXCEPTION_EXECUTE_HANDLER) {
                result = -1;
            }
        }
    }
    if (result < 0) result = CharaEngIdxOfPrefix(id);
    return result;
}

/* 这条补丁语音该拿到的"角色分量"，单位是百分点（= val * scale），0 = 不加减。 */
static int CharaDeltaPct(const char *id, int *valOut, int *idxOut, int *scaleOut)
{
    int idx = CharaIdxOfPrefix(id);
    int val = (idx >= 0) ? ReadCharaVal(idx) : CHARA_READ_FAIL;
    int scale = ReadCharaScale();

    if (valOut) *valOut = val;      /* 读不到时保留 CHARA_READ_FAIL，让调用方退到学习表 */
    if (idxOut) *idxOut = idx;
    if (scaleOut) *scaleOut = scale;
    if (val == CHARA_READ_FAIL) return 0;
    return val * scale;
}

/* 「音声を続ける」：实测在声音配置对象 +0x114 的最低位。
   设置成「×」(每句停) 时该位为 1；「○」(继续) 时为 0。
   我们补的台词在剧本里没有 voice 指令，引擎不会替我们停上一句，
   所以这里自己读这个开关，交给 AutoLine 决定要不要停。 */
/* raw: 返回 +0x114 的原始值（-1 = 读不到）；按位判断见 StopOnAdvance */
static int SndCfgRaw114(void)
{
    BYTE *base = (BYTE *)g_exe;
    void *cg, *snd;
    int v;

    if (!base) return -1;
    __try {
        cg = *(void **)(base + 0x1AE554);
        if (!cg) return -1;
        snd = *(void **)((BYTE *)cg + OFF_SNDCFG);
        if (!snd) return -1;
        v = (int)*(DWORD *)((BYTE *)snd + 0x114);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return -1;
    }
    return v;
}

static int StopOnAdvance(void)
{
    int v;
    if (g_vstop >= 0) return g_vstop;
    v = SndCfgRaw114();
    if (v < 0) return 0;
    return (v & 1) ? 1 : 0;
}

/* 把「环境设置」里那个声音配置对象整片打出来。
   已知字段：+0xF8 = 音声(%)、+0x108 = 音声静音(1=开/0=静音)；
   其余（尤其是「音声を続ける」）靠前后两次 dump 对比找。 */
/* 只报告和上一次采样相比变了的 dword：CGame 前 0x800 字节 + 声音配置对象前 0x200。
   用来回答：界面上点一下，到底改了哪块内存。 */
#define CFG_MAIN_BYTES 0x2000
#define CFG_SND_BYTES  0x200
static DWORD g_cfgMainSnap[CFG_MAIN_BYTES / 4];
static DWORD g_cfgSndSnap[CFG_SND_BYTES / 4];
static int   g_cfgSnapOk;

static void CfgDiffSample(void)
{
    BYTE *base = (BYTE *)g_exe;
    void *cg, *snd = NULL;
    int i;
    char m[96], oldw[24];

    if (!base) return;
    __try {
        cg = *(void **)(base + 0x1AE554);
        if (!cg) return;
        snd = *(void **)((BYTE *)cg + OFF_SNDCFG);
        for (i = 0; i < CFG_MAIN_BYTES / 4; i++) {
            DWORD v = *(DWORD *)((BYTE *)cg + i * 4);
            /* 这两个字段每秒都在变（计时/动画），滤掉免得刷屏 */
            if (i * 4 == 0x270 || i * 4 == 0x2D8) { g_cfgMainSnap[i] = v; continue; }
            if (g_cfgSnapOk && v != g_cfgMainSnap[i]) {
                wsprintfA(oldw, "%d", (int)g_cfgMainSnap[i]);
                wsprintfA(m, "MAIN+0x%03X  %s -> %d", i * 4, oldw, (int)v);
                QLog("CFGDIFF", i * 4, m);
            }
            g_cfgMainSnap[i] = v;
        }
        if (snd) {
            for (i = 0; i < CFG_SND_BYTES / 4; i++) {
                DWORD v = *(DWORD *)((BYTE *)snd + i * 4);
                if (g_cfgSnapOk && v != g_cfgSndSnap[i]) {
                    wsprintfA(oldw, "%d", (int)g_cfgSndSnap[i]);
                    wsprintfA(m, "SND+0x%03X  %s -> %d", i * 4, oldw, (int)v);
                    QLog("CFGDIFF", 0x1000 + i * 4, m);
                }
                g_cfgSndSnap[i] = v;
            }
        }
        g_cfgSnapOk = 1;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        QLog("CFGDIFF", -1, "fault");
    }
}

/* 紧凑版：0xC0..0x13F 每 8 个 dword 一行（QLEN=128，一行塞不下 32 个） */
static void DumpSndCfgLine(void)
{
    BYTE *base = (BYTE *)g_exe;
    void *cg, *snd;
    int off, cnt = 0;
    char m[96];

    if (!base) return;
    __try {
        cg = *(void **)(base + 0x1AE554);
        if (!cg) { QLog("CFGW", -1, "no cgame"); return; }
        snd = *(void **)((BYTE *)cg + OFF_SNDCFG);
        if (!snd) { QLog("CFGW", -1, "no sndcfg"); return; }
        m[0] = 0;
        for (off = 0xC0; off < 0x140; off += 4) {
            char one[16];
            wsprintfA(one, "%s%X=%d", cnt ? "," : "", off,
                      (int)*(DWORD *)((BYTE *)snd + off));
            lstrcatA(m, one);
            cnt++;
            if (cnt == 8) {
                QLog("CFGW", off, m);
                m[0] = 0;
                cnt = 0;
            }
        }
        if (cnt) QLog("CFGW", off, m);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        QLog("CFGW", -2, "fault");
    }
}

static void DumpSndCfg(const char *tag)
{
    BYTE *base = (BYTE *)g_exe;
    void *cg, *snd;
    int off;

    if (!base) return;
    __try {
        cg = *(void **)(base + 0x1AE554);
        if (!cg) return;
        snd = *(void **)((BYTE *)cg + OFF_SNDCFG);
        if (!snd) { QLog(tag, -1, "no sndcfg"); return; }
        for (off = 0xC0; off < 0x140; off += 4) {
            DWORD v = *(DWORD *)((BYTE *)snd + off);
            char m[64];
            wsprintfA(m, "off=0x%03X v=0x%08X d=%d", off, v, (int)v);
            QLog(tag, off, m);
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        QLog(tag, -2, "fault");
    }
}

/* 百分比 -> DirectSound 音量（1/100 dB）。实测引擎就是线性 dB：
   音声 60% 时它给自己的语音缓冲设 -4000（-40dB），即 (pct-100)*100。 */
static LONG PctToDsVol(int pct)
{
    LONG v;
    if (pct >= 100) return 0;
    if (pct < 0) return 0;
    v = (LONG)(pct - 100) * 100;
    if (v < -10000) v = -10000;
    return v;
}

static int IsVoiceBuf(void *self)
{
    int i;
    for (i = 0; i < g_voiceBufN; i++)
        if (g_voiceBufs[i] == self) return 1;
    return 0;
}

/* Native playback: hand the ID to the engine exactly like the script voice
   command does, so the engine loads cdvaw\pz.vpk, owns the DirectSound buffer,
   and the volume/mixer settings apply.  Returns 1 when the engine took it. */
/* 换句时必须把上一句的语音停掉：引擎自己那条 PlayChannel 只管通道上的缓冲，
   而早期播的那条如果还在跑，用户就会听到"上一句的后半截接着响"。 */
static void StopPrevVoice(void)
{
    void *b = g_prevBuf;
    PFN_STOP_FWD st;
    if (!b) return;
    st = (PFN_STOP_FWD)OrigOf(b, 18);
    if (st) {
        st(b);
        QLog("PVOICE-STOP", 0, "");
    }
    g_prevBuf = NULL;
}

/* 停掉引擎自己正在播的原生语音（22050 单声道 DirectSound 缓冲）。
   只在补丁语音要开播时调用；原生→原生的换句仍由引擎自己管。 */
static void StopNativeVoice(void)
{
    void *b = g_nativeBuf;
    PFN_STOP_FWD st;
    BUFREG *r;
    DWORD s0 = 0, s1 = 0;

    if (!g_stopNative || !b) return;
    r = RegFind(b);
    if (!r || r->kind != BUFK_VOICE) {
        g_nativeBuf = NULL;
        return;
    }
    st = (PFN_STOP_FWD)OrigOf(b, 18);
    if (st) {
        __try {
            void **bvt = *(void ***)b;
            PFN_GETSTAT_FWD gs = (bvt && bvt[9]) ? (PFN_GETSTAT_FWD)bvt[9] : NULL;
            if (gs) gs(b, &s0);
            st(b);
            if (gs) gs(b, &s1);
            {
                char dbg[96];
                wsprintfA(dbg, "ptr=%p before=%lX after=%lX", b,
                          (unsigned long)s0, (unsigned long)s1);
                QLog("NATSTOP-PREV", 0, dbg);
            }
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            QLog("NATSTOP-FAULT", 0, "");
        }
    }
    g_nativeBuf = NULL;
}

/* 往引擎的通道槽里写 pzNNNNNN 之后，把原来的内容记下来，过一会儿再放回去。
   槽位是引擎的"请求字段"，PlayChannel 会立刻把 id 拷走并加载语音包；
   如果长期留着我们写的字符串，万一那块内存还有别的用途（活动写真重放、
   章节切换时 CGame 被复用/重建），就会变成野指针。 */
#define SLOT_BAK_MAX 48
static struct {
    char *slot;
    char  old[CHANID_STRIDE];
    char  put[CHANID_STRIDE];
    DWORD tick;
} g_slotBak[4];
static int g_slotBakN;

static void RestoreSlot(int force)
{
    DWORD now = GetTickCount();
    int i;

    for (i = 0; i < g_slotBakN; i++) {
        if (!g_slotBak[i].slot) continue;
        if (!force && (now - g_slotBak[i].tick) < 300) continue;
        __try {
            /* 只有内容还是我们写的那串才还原（引擎可能已经改写过槽位） */
            if (lstrcmpA(g_slotBak[i].slot, g_slotBak[i].put) == 0) {
                memcpy(g_slotBak[i].slot, g_slotBak[i].old, CHANID_STRIDE);
                QLog("SLOT-RESTORE", (int)(now - g_slotBak[i].tick), g_slotBak[i].put);
            }
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            /* 槽位所在对象已经没了：直接忘掉 */
        }
        g_slotBak[i].slot = NULL;
    }
    g_slotBakN = 0;
}

/* ---- 让「自動字幕送り」也等我们的语音（autowait=1，默认开）-------------------
   实测机制（硬件断点 rva=0x8C143 + 静态确认）：
       mov ecx,[edi+0x10]          ; edi = CGame+0x34 指的那个对象（场景/消息管理器）
       mov eax,[ecx+0x7494]        ; 每帧的毫秒增量
       sub [edi+0x10810], eax      ; ★ 语音剩余毫秒 -= 增量（每帧）
   减到 <=0 才继续，所以自动翻页的间隔 = max(文字延时, 语音剩余 + 1.7s)。
   引擎自己的语音由脚本语音指令把时长写进 CGame+0x2D4，再被拷进 [obj+0x10810]；
   我们的补丁语音不经过那条路，所以这里**开播时自己把剩余时间顶上去**。 */
static int PzDurMs(int entry)
{
    char path[MAX_PATH], *buf;
    HANDLE h;
    DWORD got = 0, sz, off = 0xFFFFFFFFu, i, n;
    BYTE hdr[0x80];
    int ms = 0;

    if (!g_dllDir[0] || entry < 0) return 0;
    wsprintfA(path, "%s\\cdvaw\\pz.vtb", g_dllDir);
    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                    NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return 0;
    sz = GetFileSize(h, NULL);
    if (sz == INVALID_FILE_SIZE || sz < 12 || sz > 8u * 1024 * 1024) {
        CloseHandle(h);
        return 0;
    }
    buf = (char *)HeapAlloc(GetProcessHeap(), 0, sz);
    if (!buf) { CloseHandle(h); return 0; }
    if (ReadFile(h, buf, sz, &got, NULL) && got == sz) {
        n = sz / 12;
        for (i = 0; i < n; i++) {
            const BYTE *e = (const BYTE *)buf + (size_t)i * 12;
            int v = 0, k, ok = 1;
            if (e[0] != 'p' || e[1] != 'z') continue;
            for (k = 2; k < 8; k++) {
                if (e[k] < '0' || e[k] > '9') { ok = 0; break; }
                v = v * 10 + (e[k] - '0');
            }
            if (ok && v == entry) { off = *(DWORD *)(e + 8); break; }
        }
    }
    HeapFree(GetProcessHeap(), 0, buf);
    CloseHandle(h);
    if (off == 0xFFFFFFFFu) return 0;

    wsprintfA(path, "%s\\cdvaw\\pz.vpk", g_dllDir);
    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                    NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return 0;
    SetFilePointer(h, (LONG)(0x40 + off), NULL, FILE_BEGIN);
    if (ReadFile(h, hdr, sizeof(hdr), &got, NULL) && got >= 0x40) {
        DWORD rate = *(DWORD *)(hdr + 24);
        DWORD dsz = *(DWORD *)(hdr + 40);
        if (rate) ms = (int)((double)dsz / 2.0 / (double)rate * 1000.0);
    }
    CloseHandle(h);
    return ms;
}

/* 场景/消息管理器对象：CGame+0x34（实测它 +0x10 指回 CGame） */
static void *SceneObj(void *cg)
{
    void *so = NULL;

    if (!cg) return NULL;
    __try {
        so = *(void **)((BYTE *)cg + 0x34);
        if (so && *(void **)((BYTE *)so + 0x10) != cg) so = NULL;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        so = NULL;
    }
    return so;
}

/* 引擎给原生语音的两份倒计时（反汇编 0x48DDE0 起）：
     +0x1067C = 语音时长 + voiceLastWait[当前字幕表示速度档]
     +0x10810 = 语音时长 + autoMessageVoiceLastWait（默认 500）
   补丁语音行只读「自動送り速度」当前档位（0..4），然后加本配置里的等待毫秒
   （speedwait1..5，默认 500/400/300/200/100）；原生行保持引擎原样，不改
   useAutoModeWait。 */
static int AutoVoiceWaitMs(void *cg)
{
    int idx;

    (void)cg;
    if (!g_autoWait) return 0;
    idx = ReadAutoSpeedIdx();
    if (idx < 0) idx = 2;              /* 读不到按中间档，避免乱等 */
    return g_speedWait[idx];
}

static int AutoVoiceMsgMs(void *cg)
{
    void *so = SceneObj(cg);
    int v = 500;

    if (!so) return v;
    __try {
        v = (int)*(DWORD *)((BYTE *)so + 0x10798);   /* autoMessageVoiceLastWait */
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        v = 500;
    }
    if (v < 0 || v > 60000) v = 500;
    return v;
}

/* 把两个"语音剩余毫秒"倒计时分别设成 dur1（+0x1067C）/ dur2（+0x10810）。
   引擎每帧从这两个值里 sub；原来是"至少推到 dur"，现在按原生口径直接赋值，
   跟着「自動送り速度」的 5 档表走。 */
static int AutoWaitBump2(void *cg, int dur1, int dur2)
{
    void *so;
    int old = -1;

    if (!g_autoWait || dur1 <= 0 || dur2 <= 0) return -1;
    so = SceneObj(cg);
    if (!so) return -1;
    __try {
        DWORD *rem = (DWORD *)((BYTE *)so + 0x10810);
        DWORD *len = (DWORD *)((BYTE *)so + 0x1067C);
        old = (int)*rem;
        *len = (DWORD)dur1;
        *rem = (DWORD)dur2;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return -1;
    }
    return old;
}

/* 自播（native=0）也要让「自動字幕送り」等这一条。
   时长用真实样本数；等待余量不再固定 950ms，而是：
     1067C = 语音时长 + voiceLastWaitAuto[自動送り速度档]（5 档 3000/1000/500/300/100）
     10810 = 语音时长 + autoMessageVoiceLastWait（游戏默认 500）
   和原生语音行完全同一个口径。 */
static void SelfWaitBump(int samples)
{
    void *obj;
    int dur, dur1, dur2, old, rate;

    if (!g_autoWait || samples <= 0) return;
    /* 必须用**本块实际播放的采样率**：vpk Ogg 是 48000，24000 是旧 IMA 包
       的采样率；以前拿 g_pakRate 算 48k 的句子，时长被算成两倍，语音放完
       还要干等同样的长度（实机感觉'话讲完等 6 秒'）。 */
    rate = (int)g_playRate;
    if (rate <= 0) rate = g_pakRate;
    if (rate <= 0) return;
    dur = (int)(((__int64)samples * 1000) / (__int64)rate);
    if (dur <= 0) return;
    obj = GameObj();                 /* 拿不到也照样写 g_waitUntil：worker 每 40ms 会用 */
    dur1 = dur + AutoVoiceWaitMs(obj);
    dur2 = dur + AutoVoiceMsgMs(obj);
    old = AutoWaitBump2(obj, dur1, dur2);
    {
        char b[128];
        DWORD now = GetTickCount();
        InterlockedExchange(&g_waitDur, (LONG)dur1);
        InterlockedExchange(&g_waitUntil, (LONG)now + (LONG)dur1);
        InterlockedExchange(&g_waitDur2, (LONG)dur2);
        InterlockedExchange(&g_waitUntil2, (LONG)now + (LONG)dur2);
        wsprintfA(b, "dur1=%d dur2=%d old=%d n=%d rate=%d", dur1, dur2, old,
                  samples, rate);
        QLog("SELFWAIT", 0, b);
        InterlockedExchange(&g_voiceTick, (LONG)now);
    }
}

static int NativePlay(int entry)
{
    void *obj;

    if (g_safe) return 0;
    obj = GameObj();
    char pz[16];
    char *slot;
    int ch;

    if (!obj) {
        char dbg[96];
        void *cg = g_exe ? *(void **)((BYTE *)g_exe + 0x1AE554) : NULL;
        wsprintfA(dbg, "exe=%p cg=%p vt=%p want=%p", (void *)g_exe,
                  cg, cg ? *(void **)cg : NULL,
                  (void *)((BYTE *)g_exe + 0x168CF0));
        QLog("NATIVE-NOTHIS", 2, dbg);
        return 0;
    }
    /* 原生播放要借用被拦下来的那个函数的 trampoline：钩子没装上（hooks=0 或者
       入口特征对不上）时它是空的，直接 call 就会跳到地址 0 */
    if (!g_trPC) {
        QLog("NATIVE-NOTR", 0, "");
        return 0;
    }
    wsprintfA(pz, "pz%06d", entry);
    ch = (g_lastCh >= 0 && g_lastCh < CHAN_MAX) ? g_lastCh : 0;
    slot = (char *)obj + OFF_CHANID + (SIZE_T)ch * CHANID_STRIDE;
    /* obj 是从游戏内存里取的，理论上可能已经是陈旧指针：写槽位和调引擎
       都套 SEH，宁可这一句退回 pak 播放，也不把进程带走 */
    __try {
        if (g_slotBakN < 4) {
            int k = g_slotBakN++;
            g_slotBak[k].slot = slot;
            memcpy(g_slotBak[k].old, slot, CHANID_STRIDE);
            lstrcpynA(g_slotBak[k].put, pz, CHANID_STRIDE);
            g_slotBak[k].tick = GetTickCount();
        }
        lstrcpynA(slot, pz, CHANID_STRIDE);
        /* arm=1：把引擎 arm 一条语音时的那两笔记账也补上（见 g_armVoice 的注释）。
           实测引擎的 arm 只写三样：id 槽、[+0x76D4+ch*4]=1、[+0x6DCC]=记录指针。 */
        if (g_armVoice) {
            volatile int armOk = 0;
            __try {
                if (g_armVoice & 4)
                    *(DWORD *)((BYTE *)obj + 0x76D4 + (SIZE_T)ch * 4) = 2;
                if (g_armVoice & 2)
                    *(DWORD_PTR *)((BYTE *)obj + 0x6DCC) = (DWORD_PTR)slot;
                armOk = 1;
            } __except (EXCEPTION_EXECUTE_HANDLER) {
                armOk = 0;
            }
            QLog(armOk ? "ARM" : "ARM-FAULT", g_armVoice, pz);
        }
        QLog("NATIVE-PLAY", ch, pz);
        /* 让「自動字幕送り」也等这一条（见 AutoWaitBump 的注释）。
           先写一次，然后交给 worker 每 40ms 保着，直到这条语音该结束。 */
        if (g_autoWait) {
            int dur = PzDurMs(entry);
            if (dur > 0) {
                int dur1 = dur + AutoVoiceWaitMs(obj);
                int dur2 = dur + AutoVoiceMsgMs(obj);
                int old = AutoWaitBump2(obj, dur1, dur2);
                char b[96];
                DWORD now = GetTickCount();
                InterlockedExchange(&g_waitDur, (LONG)dur1);
                InterlockedExchange(&g_waitUntil, (LONG)now + (LONG)dur1);
                InterlockedExchange(&g_waitDur2, (LONG)dur2);
                InterlockedExchange(&g_waitUntil2, (LONG)now + (LONG)dur2);
                wsprintfA(b, "dur1=%d dur2=%d old=%d", dur1, dur2, old);
                QLog("AUTOWAIT", ch, b);
                InterlockedExchange(&g_voiceTick, (LONG)now);
            }
        }
        g_pzWanted = (LONG)GetTickCount();
        g_watchTick = (LONG)GetTickCount();
        g_snapN = 0;
        CallPC(obj, ch);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        QLog("NATIVE-FAULT", ch, pz);
        return 0;
    }
    return 1;
}

static void PlayMapped(const char *id, int file, int rec)
{
    char path[MAX_PATH];
    int k;

    lstrcpynA(g_lastPlayId, id, 9);
    g_lastPlayTick = GetTickCount();
    if (file >= 0) { g_curFile = file; g_curRec = rec; }

    /* 新语音开关关闭时仍然照常认句、推进游标，只是不出声；这样中途切回
       开启时匹配位置不会乱。 */
    if (!g_newVoice) { QLog("AV-OFF", 0, id); return; }

    k = LookupIdx(id);
    if (k < 0) { QLog("AV-NOIDX", 0, id); return; }
    wsprintfA(path, "%s\\%05d.%s", g_voiceDir, k, g_voiceExt);
    if (g_forcedDry) { QLog("AV-DRY", k, id); return; }

    /* the caller runs on the game's drawing thread: hand the disk read and the
       waveOut call to the worker so a line never stalls a frame */
    EnterCriticalSection(&g_cs);
    /* 原生通道/直接 Ogg 自播都要把"条目号"传给 worker —— 以前这里只看 g_pakN，
       发布版 pak 留空、native=0 时就会掉进"逐文件 00000.ogg"分支；而 oggplay=1
       的正文自播（PlayEntryAudio→PlayVpkEntry）必须靠这个条目号才会被调用，
       结果只有履历点 ♪ 能响、正文全部没声。 */
    if (g_pakN || g_native || g_oggPlay) {
        g_pendPath[0] = 0;
        InterlockedExchange(&g_pendEntry, (LONG)k);
    } else {
        lstrcpynA(g_pendPath, path, MAX_PATH);
        InterlockedExchange(&g_pendEntry, -1);
    }
    lstrcpynA(g_pendId, id, 9);
    LeaveCriticalSection(&g_cs);
    InterlockedIncrement(&g_pendSeq);
    QLog("AV-PLAY", k, id);
}

/* ------------------------------------------------------------------ */
/* 履历 voice id 表：把补丁语音做成"引擎眼里的一等公民"                */
/*                                                                     */
/* 实机钉死（2026-12-11，过程见 _analysis/履历原生通道.md §7）：        */
/*   [CCommonBackLog+0x1E0] = id 表基址，char[16]/行，首字节 0 = 没语音 */
/*   [CCommonBackLog+0x1DC] = 同索引的文本池，步长 0x400                */
/*   合成钩子拿到的 src 就落在那个文本池里 → 行号 = (src-文本池)>>10    */
/*   行号是**绝对行号**（不是"页内第几行"）；画 ♪ / 点 ♪ 的那段        */
/*   （0x498B80）用 index = [obj+0x1F4]-3+ebx 从 id 表里取槽           */
/*                                                                     */
/* 所以：认出一行 = 拿到它的文本地址 = 知道该写哪个 id 槽。写进去之后   */
/* 引擎自己画 ♪、自己接点击、自己 PlayVoice→LoadPack 播放，音量/混音/   */
/* 人物音量/自动模式全都不用我们管。                                    */
/* ------------------------------------------------------------------ */
#define RVA_BL_VT     0x189460u     /* CCommonBackLog vftable 的 RVA */
#define OFF_BL_TXT    0x1DC         /* 文本池指针 */
#define OFF_BL_ID     0x1E0         /* id 表指针 */
#define BL_TXT_STRIDE 0x400u
#define BL_ID_STRIDE  16

static int    g_blIdWant;              /* (g_blId 定义在文件头，合成钩子要用) */
/* g_blObj 已在文件头声明（BlIdAlready 要用） */
static volatile LONG g_blWantBind;     /* 合成钩子发现"进了履历"，让 worker 去绑 */
static volatile LONG g_pzHeat;         /* pz 包预热：0 该预热，1 已预热，-1 放弃 */
static DWORD  g_pzHeatTick;            /* 上次预热时刻（过一阵再补一次保险） */
static char   g_pzHeatId[16];          /* 用第一次真写进去的那个 id 去预热 */
static int    g_blIdWrites;            /* 累计写了几格 */
static int    g_blIdNat;               /* 原生 id 让路了几次（日志上限） */

/* 日志节流：同一格同一个 id 3 秒内只记一条（履历每 47ms 重画一轮） */
#define BLID_MEMO 64
static struct { LONG idx; char pz[9]; DWORD t; } g_blIdMemo[BLID_MEMO];
static int g_blIdMemoI;

/* 找 CCommonBackLog 实例：扫进程内存里"第一个 dword == vftable"的对象。
   约几十毫秒，所以只在 worker 线程里做，绝不在合成钩子里卡帧。
   命中 dword 后还要过 BlIdCheck（+0x1DC/+0x1E0 得是能读的指针）——
   代码段里恰好等于 vftable 的假命中就是靠这一步筛掉的。 */
static DWORD_PTR BlFindObj(int *nraw)
{
    BYTE *exe = (BYTE *)g_exe;
    DWORD_PTR want, a = 0x10000, hit = 0;
    int raw = 0;
    MEMORY_BASIC_INFORMATION mbi;

    if (nraw) *nraw = 0;
    if (!exe) return 0;
    want = (DWORD_PTR)exe + RVA_BL_VT;
    while (a < 0x7FFF0000) {
        if (!VirtualQuery((LPCVOID)a, &mbi, sizeof(mbi))) break;
        if (mbi.RegionSize == 0) break;
        if (mbi.State == MEM_COMMIT &&
            !(mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) &&
            (mbi.Protect & (PAGE_READWRITE | PAGE_WRITECOPY |
                            PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY))) {
            DWORD_PTR p = (DWORD_PTR)mbi.BaseAddress;
            DWORD_PTR end = p + mbi.RegionSize;
            for (; p + 4 <= end; p += 4) {
                volatile DWORD_PTR v = 0;
                __try {
                    v = *(DWORD_PTR *)p;
                } __except (EXCEPTION_EXECUTE_HANDLER) {
                    break;
                }
                if (v == want) {
                    raw++;
                    if (BlIdCheck(p)) { hit = p; break; }
                }
            }
            if (hit) break;
        }
        a = (DWORD_PTR)mbi.BaseAddress + mbi.RegionSize;
    }
    if (nraw) *nraw = raw;
    return hit;
}

/* 绑定是否还有效：vftable 对，且 +0x1DC/+0x1E0 都是四字节对齐的可读指针 */
static int BlIdCheck(DWORD_PTR obj)
{
    DWORD_PTR t = 0, i = 0;

    if (!obj || !PlausiblePtr((void *)obj)) return 0;
    __try {
        if (*(DWORD_PTR *)obj != (DWORD_PTR)((BYTE *)g_exe + RVA_BL_VT)) return 0;
        t = *(DWORD_PTR *)((BYTE *)obj + OFF_BL_TXT);
        i = *(DWORD_PTR *)((BYTE *)obj + OFF_BL_ID);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return 0;
    }
    if (!PlausiblePtr((void *)t) || !PlausiblePtr((void *)i)) return 0;
    if (((t | i) & 3) != 0) return 0;
    return 1;
}

/* 诊断（§3.2）：这行文本的地址落在履历文本池的哪一格 → 行号。
   不是池里的地址（正文/菜单的合成缓冲）返回 -1。BlIdWrite 内部有同样的判断，
   这里单独做一份，是为了让"还没走到 BlIdWrite"的分支也能带上行号。 */
static long BlLineOfSrc(unsigned src)
{
    DWORD_PTR obj = (DWORD_PTR)g_blObj, txt = 0, d = (DWORD_PTR)src;

    if (!obj || !BlIdCheck(obj)) return -1;
    __try {
        txt = *(DWORD_PTR *)((BYTE *)obj + OFF_BL_TXT);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return -1;
    }
    if (d < txt || ((d - txt) & (BL_TXT_STRIDE - 1)) != 0) return -1;
    return (long)((d - txt) >> 10);
}

/* ---------- pz.vtb：确认"我们真有这条录音" ----------------------------
   包是离线打的（_analysis/mkpzvpk.py，条目号 = JPVoice.idx 的值）。
   map/recvoice 一变，包就可能过期；过期时引擎按 id 查不到条目，
   表现是"点 ♪ 还在放上一条的声音"（实机踩过：序章 314/315/316 全缺）。
   所以写 id 之前先核对 pz.vtb —— 宁可这一行不画 ♪，也不留一颗点不响的。 */
static BYTE g_pzHave[0x4000 / 8];      /* AFS 条目号 0..0x3FFF 位图 */
static int  g_pzHaveOk;                /* 1 = 读到过 pz.vtb */
static int  g_pzHaveSkip;              /* 因为"包里没有"跳过的行数（日志用） */

static int PzHave(int e)
{
    if (e < 0 || e >= 0x4000) return 0;
    return (g_pzHave[e >> 3] >> (e & 7)) & 1;
}

static void LoadPzVtb(void)
{
    char path[MAX_PATH], b[64];
    HANDLE h;
    DWORD got = 0, sz, n;
    BYTE *buf;
    int i;

    if (g_pzHaveOk || !g_dllDir[0]) return;
    wsprintfA(path, "%s\\cdvaw\\pz.vtb", g_dllDir);
    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                    NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) { QLog("BLID-NOVTB", 0, path); return; }
    sz = GetFileSize(h, NULL);
    if (sz == INVALID_FILE_SIZE || sz < 12 || sz > 8u * 1024 * 1024) {
        CloseHandle(h);
        QLog("BLID-NOVTB", (int)sz, "bad size");
        return;
    }
    buf = (BYTE *)HeapAlloc(GetProcessHeap(), 0, sz);
    if (!buf) { CloseHandle(h); return; }
    if (!ReadFile(h, buf, sz, &got, NULL) || got != sz) {
        HeapFree(GetProcessHeap(), 0, buf);
        CloseHandle(h);
        return;
    }
    CloseHandle(h);
    n = sz / 12;                                  /* 每条 = id[8] + u32 offset */
    for (i = 0; i < (int)n; i++) {
        BYTE *e = buf + (size_t)i * 12;
        int v = 0, k;
        if (e[0] != 'p' || e[1] != 'z') continue;
        for (k = 2; k < 8; k++) {
            if (e[k] < '0' || e[k] > '9') { v = -1; break; }
            v = v * 10 + (e[k] - '0');
        }
        if (v >= 0 && v < 0x4000) g_pzHave[v >> 3] |= (BYTE)(1u << (v & 7));
    }
    HeapFree(GetProcessHeap(), 0, buf);
    g_pzHaveOk = 1;
    /* 顺手挑一条"包里确实有"的 id 当预热目标：native=1 时正文第一条补丁语音
       在履历之前就要播，pz 包那时还没加载过 → 先让 worker 去加载一遍。 */
    {
        int e;
        for (e = 0; e < 0x4000; e++)
            if (PzHave(e)) { wsprintfA(g_pzHeatId, "pz%06d", e); break; }
    }
    wsprintfA(b, "entries=%d heat=%s", (int)n, g_pzHeatId[0] ? g_pzHeatId : "-");
    QLog("BLID-VTB", 0, b);
}

static void BlIdBind(const char *why)
{
    DWORD_PTR obj;
    int raw = 0;
    char b[112];

    obj = (DWORD_PTR)g_blObj;
    if (obj && BlIdCheck(obj)) return;
    g_blObj = 0;
    obj = BlFindObj(&raw);
    if (!obj || !BlIdCheck(obj)) {
        wsprintfA(b, "why=%s raw=%d hit=%08X", why ? why : "", raw, (unsigned)obj);
        QLog("BLID-NOBJ", -1, b);
        return;
    }
    g_blObj = (LONG)obj;
    g_blIdMemoI = 0;
    g_blIdNat = 0;
    __try {
        wsprintfA(b, "obj=%08X txt=%08X idtab=%08X anchor=%d why=%s", (unsigned)obj,
                  *(unsigned *)((BYTE *)obj + OFF_BL_TXT),
                  *(unsigned *)((BYTE *)obj + OFF_BL_ID),
                  (int)*(DWORD *)((BYTE *)obj + 0x1F4), why ? why : "");
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        wsprintfA(b, "obj=%08X (fields unreadable)", (unsigned)obj);
    }
    QLog("BLID-OBJ", -1, b);
}

static void BlIdLog(LONG idx, const char *pz, int chap, int rec, const char *how)
{
    DWORD now = GetTickCount();
    int i;
    char b[112];

    for (i = 0; i < BLID_MEMO; i++) {
        if (g_blIdMemo[i].idx == idx && lstrcmpA(g_blIdMemo[i].pz, pz) == 0) {
            if ((DWORD)(now - g_blIdMemo[i].t) < 3000) return;
            g_blIdMemo[i].t = now;
            break;
        }
    }
    if (i == BLID_MEMO) {
        int k = g_blIdMemoI++ % BLID_MEMO;
        g_blIdMemo[k].idx = idx;
        lstrcpynA(g_blIdMemo[k].pz, pz, 9);
        g_blIdMemo[k].t = now;
    }
    if (chap > 0)
        wsprintfA(b, "line=%d %s chap=%d rec=%d %s", (int)idx, pz, chap, rec,
                  how ? how : "");
    else
        wsprintfA(b, "line=%d %s %s", (int)idx, pz, how ? how : "");
    QLog("BLID-W", (int)idx, b);
}

/* §3.2 诊断：BlIdWrite 每个"没写成"的分支都留一条带行号的日志。
   为什么要节流：履历每 47ms 重画一轮，而写失败**故意不记入去重表**（要下次再试），
   所以同一个失败一秒能来 20 次。按 (原因, 行号, 行地址) 记 3 秒 —— 一页最多几条，
   正好够看出"这一页为什么没有 ♪"，又不会把日志刷满。
   三种成因对应的日志：
     ① 这页的行没被认出来 → BL-MAP 里缺那一行 / BLID-MISS why=no-vid
     ② 认出来了但写失败   → BLID-MISS why=no-blobj/not-pool/not-in-pz/...
     ③ 写成功但引擎没画   → BLID-W 有 write，但随后的 BL-SLOT 显示 E/N/! */
#define BLMISS_MEMO 24
static struct { int why; LONG idx; DWORD_PTR src; DWORD t; } g_blMiss[BLMISS_MEMO];
static int g_blMissI;

static const char *const g_blMissName[] = {
    "blid-off", "no-vid", "vid=-", "bad-src", "no-idx", "not-in-pz",
    "no-blobj", "unreadable", "not-pool", "idx-range", "slot-fault", "native-keep"
};

static void BlIdMiss(int why, long idx, unsigned src, const char *vid,
                     int chap, int rec, const char *note)
{
    DWORD now = GetTickCount();
    const char *nm;
    char b[176];
    int i;

    if (why < 0 || why > 11) why = 11;
    nm = g_blMissName[why];
    for (i = 0; i < BLMISS_MEMO; i++) {
        if (g_blMiss[i].why == why && g_blMiss[i].idx == (LONG)idx &&
            g_blMiss[i].src == (DWORD_PTR)src) {
            if ((DWORD)(now - g_blMiss[i].t) < 3000) return;
            g_blMiss[i].t = now;
            break;
        }
    }
    if (i == BLMISS_MEMO) {
        int k = g_blMissI++ % BLMISS_MEMO;
        g_blMiss[k].why = why;
        g_blMiss[k].idx = (LONG)idx;
        g_blMiss[k].src = (DWORD_PTR)src;
        g_blMiss[k].t = now;
    }
    if (chap > 0)
        wsprintfA(b, "line=%d why=%s src=%08X vid=%s chap=%d rec=%d %s",
                  (int)idx, nm, (unsigned)src, vid && vid[0] ? vid : "-",
                  chap, rec, note ? note : "");
    else
        wsprintfA(b, "line=%d why=%s src=%08X vid=%s %s",
                  (int)idx, nm, (unsigned)src, vid && vid[0] ? vid : "-",
                  note ? note : "");
    QLog("BLID-MISS", (int)idx, b);
}

/* 把"这一行"（文本地址 = src）的 id 槽写成 pzNNNNNN。
   只在格子空着的时候写；引擎自己填了原生 id 就一律不抢。
   返回值：1 = 这个槽现在确实写着我们的 id（可以记成"已画 ♪"）；
           0 = 没写成（表没绑好 / 不是这行的地址 / 包里有 / 原生优先）——下次还要再试。 */
static int BlIdWrite(unsigned src, const char *vid, int chap, int rec)
{
    char pz[16];
    char old[16];
    char nat[9];
    DWORD_PTR obj, txt, idt, d;
    LONG idx;
    char *slot;
    int k;

    if (!g_blId) {
        BlIdMiss(BLID_WHY_NOCFG, -1, src, vid, chap, rec, "blid=0");
        return 0;
    }
    if (!g_newVoice) return 0;
    if (!vid || !vid[0]) {
        BlIdMiss(BLID_WHY_NOVID, -1, src, vid, chap, rec, "");
        return 0;
    }
    if (vid[0] == '-' && vid[1] == 0) {                /* 问卷写 "-" = 这行不补 */
        BlIdMiss(BLID_WHY_DASH, -1, src, vid, chap, rec, "");
        return 0;
    }
    if (!PlausiblePtr((void *)(SIZE_T)src)) {
        BlIdMiss(BLID_WHY_BADSRC, -1, src, vid, chap, rec, "");
        return 0;
    }

    k = LookupIdx(vid);
    if (k < 0) {
        BlIdMiss(BLID_WHY_NOIDX, g_blLineIdx, src, vid, chap, rec,
                 "not in JPVoice.idx");
        return 0;
    }
    wsprintfA(pz, "pz%06d", k);

    /* 包里没有这条录音 → 写了也是"点 ♪ 放上一条"，宁可不写（也不画 ♪） */
    LoadPzVtb();
    if (g_pzHaveOk && !PzHave(k)) {
        g_pzHaveSkip++;
        BlIdMiss(BLID_WHY_NOPZ, g_blLineIdx, src, pz, chap, rec,
                 "not in cdvaw\\pz.vtb");
        return 0;
    }

    obj = (DWORD_PTR)g_blObj;
    if (!obj || !BlIdCheck(obj)) {
        g_blObj = 0;
        InterlockedExchange(&g_blWantBind, 1);         /* 让 worker 去扫实例 */
        BlIdMiss(BLID_WHY_NOOBJ, g_blLineIdx, src, vid, chap, rec,
                 "g_blObj null/stale; worker will rebind");
        return 0;
    }
    __try {
        txt = *(DWORD_PTR *)((BYTE *)obj + OFF_BL_TXT);
        idt = *(DWORD_PTR *)((BYTE *)obj + OFF_BL_ID);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        g_blObj = 0;
        InterlockedExchange(&g_blWantBind, 1);
        BlIdMiss(BLID_WHY_UNREAD, g_blLineIdx, src, vid, chap, rec,
                 "obj+1DC/+1E0 unreadable");
        return 0;
    }
    d = (DWORD_PTR)src;
    if (d < txt || ((d - txt) & (BL_TXT_STRIDE - 1)) != 0) {  /* 不是这行文本的地址 */
        char nb[64];
        wsprintfA(nb, "txt=%08X %s%u", (unsigned)txt,
                  d < txt ? "below-pool by " : "misaligned ",
                  (unsigned)(d < txt ? txt - d : (d - txt) & (BL_TXT_STRIDE - 1)));
        BlIdMiss(BLID_WHY_NOTPOOL, g_blLineIdx, src, vid, chap, rec, nb);
        return 0;
    }
    idx = (LONG)((d - txt) >> 10);
    if (idx < 0 || idx > 0x8000) {
        BlIdMiss(BLID_WHY_RANGE, idx, src, vid, chap, rec, "line index out of range");
        return 0;
    }
    InterlockedExchange(&g_blLineIdx, idx);            /* 诊断：后面的日志用得上 */

    slot = (char *)(idt + (DWORD_PTR)idx * BL_ID_STRIDE);
    __try {
        memcpy(old, slot, BL_ID_STRIDE);
        if (old[0] && memcmp(old, pz, 8) == 0) return 1;    /* 已经是我们要的 */
        if (old[0]) {                                       /* 原生 id：原生优先 */
            memcpy(nat, old, 8);
            nat[8] = 0;
            if (g_blIdNat < 6) {
                g_blIdNat++;
                BlIdLog(idx, nat, 0, 0, "(native, keep)");
            }
            /* §3.2：这也是一种"这行没有我们的 ♪"，但它是**正常**的（原生配音优先） */
            BlIdMiss(BLID_WHY_NATIVE, idx, src, nat, chap, rec, "native id kept");
            return 1;                                       /* 引擎自己会画 ♪，别重试 */
        }
        memset(slot, 0, BL_ID_STRIDE);
        lstrcpynA(slot, pz, BL_ID_STRIDE);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        g_blObj = 0;
        InterlockedExchange(&g_blWantBind, 1);
        BlIdMiss(BLID_WHY_SLOTFAULT, idx, src, vid, chap, rec,
                 "fault touching id slot");
        return 0;
    }
    g_blIdWrites++;
    /* 第一次写、或者离上次预热超过 30 秒 → 让 worker 再让引擎加载一遍 pz 包。
       不预热的话第一次点原生 ♪ 会是 LOADMISS（静音），见 履历原生通道.md §3。
       native=0（自播）时 ♪ 的 pz* 请求由 JV_OnPlayVoice 自己播，不需要预加载；
       而且从 Worker 线程调引擎 LoadVoicePack 会和主线程的加载撞车（堆损坏 0xC0000374）。 */
    if (g_native && (g_pzHeat == 0 || (DWORD)(GetTickCount() - g_pzHeatTick) > 30000)) {
        lstrcpynA(g_pzHeatId, pz, (int)sizeof(g_pzHeatId));
        if (g_pzHeat > 0) InterlockedExchange(&g_pzHeat, 0);
    }
    BlIdLog(idx, pz, chap, rec, "write");
    return 1;
}

/* ------------------------------------------------------------------ */
/* 履历（追憶）界面的回放：机制说明见 RecProbe 上面那段                */
/* ------------------------------------------------------------------ */

/* ---------- 履历里的 ♪ 按钮（"点它就重放这一句"） ----------
   引擎只给"脚本里有 voice 指令"的行画 ♪（那是 PC 原生配音），我们补的行没有，
   所以自己补一个：
     · 画：在引擎合成用的那块文本缓冲里**行首插一个 ♪**（cp932 81 F4）。合成钩子
       在引擎读文本之前调用，插进去引擎就会照这段文本画 —— ♪ 正好落在说话人名字
       左边。插之前先看行首有没有 ♪，插过就不再插（同一行每 47ms 会重新合成一次）。
     · 点：后台线程 10ms 轮询左键，落到那一行的 ♪ 框里就播这一条的补丁语音。
   开关：ini 的 blbtn=1（默认开，设 0 就只剩自动翻页播、没有 ♪ 按钮）。 */
#define BLMARK "\x81\xF4"          /* cp932 的 ♪ */
#define BLMARKLEN 2
#define BLBTN_KEEP 32
typedef struct { int chap, rec, x, y; char id[9]; DWORD t; } BLBTNX;
static int   g_blBtn = 0;          /* blbtn=0：默认关。blid=1 之后引擎自己画原生 ♪，
                                      这条路只在"想自己画/自己接点击"时当回退方案用 */
static BLBTNX g_blBtnX[BLBTN_KEEP];
static int   g_blBtnN, g_blBtnI;
static int   g_mouseWas;

static void BlBtnAdd(int chap, int rec, int x, int y, const char *id)
{
    BLBTNX *e;
    int i;

    if (!g_blBtn || !id || !id[0]) return;
    for (i = 0; i < g_blBtnN && i < BLBTN_KEEP; i++) {          /* 同一行只留一条 */
        int k = (g_blBtnI - 1 - i + BLBTN_KEEP * 2) % BLBTN_KEEP;
        if (g_blBtnX[k].chap == chap && g_blBtnX[k].rec == rec &&
            g_blBtnX[k].x == x) {
            g_blBtnX[k].y = y;
            g_blBtnX[k].t = GetTickCount();
            return;
        }
    }
    e = &g_blBtnX[g_blBtnI % BLBTN_KEEP];
    e->chap = chap;
    e->rec = rec;
    e->x = x;
    e->y = y;
    e->t = GetTickCount();
    lstrcpynA(e->id, id, (int)sizeof(e->id));
    g_blBtnI++;
    if (g_blBtnN < BLBTN_KEEP) g_blBtnN++;
}

/* 行首插 ♪（点完之后引擎马上就拿这段文本去画） */
static void BlBtnMark(unsigned src)
{
    char *p = (char *)src;
    int len;

    if (!g_blBtn || !p || !PlausiblePtr(p)) return;
    __try {
        if ((unsigned char)p[0] == 0x81 && (unsigned char)p[1] == 0xF4) return;   /* 插过了 */
        len = lstrlenA(p);
        if (len <= 0 || len > 200) return;
        memmove(p + BLMARKLEN, p, (size_t)len + 1);
        p[0] = (char)0x81;
        p[1] = (char)0xF4;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
}

/* 鼠标左键落到某个 ♪ 框里 → 播那一条 */
static void BlBtnClick(int sx, int sy)
{
    HWND h;
    POINT pt;
    DWORD now = GetTickCount();
    int i;

    if (!g_blBtn || !g_blBtnN) return;
    h = FindWindowA("Baranokinibaranohanasaku_reclass", NULL);
    if (!h) h = GetForegroundWindow();
    if (!h) return;
    pt.x = sx;
    pt.y = sy;
    if (!ScreenToClient(h, &pt)) return;
    for (i = 0; i < g_blBtnN; i++) {
        BLBTNX *e = &g_blBtnX[i];
        if (!e->id[0]) continue;
        if ((DWORD)(now - e->t) > 800) continue;          /* 早就滚出屏幕了 */
        /* ♪ 就在这一行文本的最左边：坐标是实机量出来的 ——
           合成坐标 a3/a4 → 客户区文本左上角 ≈ (a3+14, a4+11)，行高 24px。
           框比字形略大一点（上下各放几像素），免得非得点在笔画上。 */
        if (pt.x >= e->x + 2 && pt.x <= e->x + 40 &&
            pt.y >= e->y - 2 && pt.y <= e->y + 26) {
            char b[96];
            wsprintfA(b, "chap=%d rec=%d vid=%s at=%d,%d", e->chap, e->rec, e->id,
                      (int)pt.x, (int)pt.y);
            QLog("BL-CLICK", e->rec, b);
            PlayMapped(e->id, -1, -1);
            return;
        }
    }
}

static DWORD WINAPI BlBtnThread(LPVOID param)
{
    (void)param;
    for (;;) {
        int down = (GetAsyncKeyState(VK_LBUTTON) & 0x8000) ? 1 : 0;
        if (down && !g_mouseWas) {
            POINT pt;
            if (GetCursorPos(&pt)) BlBtnClick((int)pt.x, (int)pt.y);
        }
        g_mouseWas = down;
        Sleep(10);
    }
    return 0;
}

static void BlPlayOne(int chap, int rec)
{
    const char *vid = VoiceOfRec(chap, rec);
    char b[112];

    if (!vid) {
        wsprintfA(b, "chap=%d rec=%d novoice", chap, rec);
        QLog("BL-NOV", rec, b);
        return;
    }
    if (vid[0] == '-' && vid[1] == 0) {
        /* recvoice 里写 "-" = 问卷明确"这行不补音"，别再去 map 里乱配 */
        wsprintfA(b, "chap=%d rec=%d vid=-", chap, rec);
        QLog("BL-SKIP", rec, b);
        return;
    }
    /* 刚在剧情里播过同一条（打开履历第一页最常撞到）→ 不重播 */
    if ((chap == g_blLastChap && rec == g_blLastRec) ||
        (chap == g_playedChap && rec == g_playedRec)) {
        wsprintfA(b, "chap=%d rec=%d vid=%s same", chap, rec, vid);
        QLog("BL-SAME", rec, b);
        return;
    }
    wsprintfA(b, "chap=%d rec=%d vid=%s", chap, rec, vid);
    QLog("BL-PLAY", rec, b);
    g_blLastChap = chap;
    g_blLastRec = rec;
    PlayMapped(vid, -1, -1);
}

/* 一页合成完一轮 → 挑"刚滚出来的那一条"播。按**画出来的位置**挑，不按条号：
   履历是自上而下一行一行 compose 的，最后一笔就是屏幕最下面那一行。
     · 刚打开履历（没有基准页）：播最下面（最新）那句；
     · 往上翻：新露出来的是**顶上**那句（第 0 条）→ 播它；
     · 往下翻：新露出来的是**底下**那句（最后一条）→ 播它；
     · 一页没变（滚到头了）：什么都不播。
   另外，只有连续两轮画出来的页一模一样才算"这页画好了"：刚进履历的第一轮
   常常少认一条（突发检测要攒够 4 次 compose 才起来），拿它当基准会白白多播一句。 */
static int BlCurEqSeen(void)
{
    int i;

    if (g_blCurN != g_blSeenN) return 0;
    for (i = 0; i < g_blCurN; i++)
        if (g_blCurC[i] != g_blSeenC[i] || g_blCurR[i] != g_blSeenR[i]) return 0;
    return 1;
}

static void BlPageEnd(void)
{
    int i, j, newn = 0, pick = -1, first = -1, last = -1;
    char b[220];
    int off = 0;

    if (g_blCurN < BL_MINLINE) { g_blPrevN = 0; g_blSeenN = 0; return; }
    /* 这一页还算不上稳定（和上一轮看到的不一样）→ 先记下来，等下一轮 */
    if (!BlCurEqSeen()) {
        g_blSeenN = g_blCurN;
        for (i = 0; i < g_blCurN; i++) { g_blSeenC[i] = g_blCurC[i]; g_blSeenR[i] = g_blCurR[i]; }
        return;
    }

    if (g_blPrevN == 0) {
        /* 刚打开履历：**不自动播**（实测这样很吵——玩家只是往上滚看一眼，
           不该再响一遍刚才那句）。要打开就播，把 ini 的 blopen 设成 1。
           这一页只作为"基准页"，之后滚一格的差异才算数。 */
        pick = g_blOpen ? (g_blCurN - 1) : -1;
    } else {
        for (i = 0; i < g_blCurN; i++) {
            for (j = 0; j < g_blPrevN; j++)
                if (g_blPrevC[j] == g_blCurC[i] && g_blPrevR[j] == g_blCurR[i]) break;
            if (j < g_blPrevN) continue;               /* 上一页就有 */
            newn++;
            if (first < 0) first = i;
            last = i;
        }
        /* 顶上冒出来 = 往上翻；否则就是底下冒出来 = 往下翻 */
        if (newn > 0) pick = (first == 0) ? first : last;
    }

    off = wsprintfA(b, "n=%d prev=%d new=%d pick=%d cur:", g_blCurN, g_blPrevN, newn, pick);
    for (i = 0; i < g_blCurN && off < (int)sizeof(b) - 8; i++)
        off += wsprintfA(b + off, " %d", g_blCurR[i]);

    /* 只在这一页真有"要播的那一条"时写日志：履历每 47ms 重画一轮，
       每轮都写就等于每秒 20 行垃圾，实机日志没法看 */
    if (pick >= 0) {
        /* 条号离页里其它条目太远 = 这句认到别处的重复文本上去了
           （0106 实机：页里第 4 行「…」被认成 189，其实该是 109）。
           判据用**到页里同章其它条号的最小距离**，不是紧邻那一条 ——
           紧邻那条自己就可能正是认错的，会把旁边合法的 110 一起判死。 */
        int best = 9999;
        for (i = 0; i < g_blCurN; i++) {
            int d;
            if (i == pick || g_blCurC[i] != g_blCurC[pick]) continue;
            d = g_blCurR[pick] - g_blCurR[i];
            if (d < 0) d = -d;
            if (d < best) best = d;
        }
        if (best > 20) {
            QLog("BL-OUT", g_blCurR[pick], b);
        } else if (!g_blPlay) {
            /* blplay=0（默认）：只认条（给 ♪ 用），**滚动不出声**。
               玩家在追憶里一行一行滚着看，不该每滚一格就响一句。
               想听就点行首那个 ♪（引擎自己画的那个，blid=1）。 */
            QLog("BL-QUIET", g_blCurR[pick], b);
        } else {
            QLog("BL-PAGE", g_blCurN, b);
            BlPlayOne(g_blCurC[pick], g_blCurR[pick]);
        }
    }

    /* §3.2 诊断（2026-12-13）：这一页的两张表 ——
         BL-MAP   本页 "行号>条号" 列表（行号 = 引擎 voice id 表的槽号，
                  算不出行号的行写 -1：那行的文本地址不在履历文本池里，
                  也就是"认条认到了别处"）；
         BL-SLOT  每一行在 id 表里的**现状**：
                  O = 写着我们的 pz / N = 别的 id / E = 空 /
                  X = 这行本来就没语音 / ? = 没绑上对象 / * = 行号算不出来。
       一页没 ♪ 时，看这两行就能分清三种成因：
        ① 表里根本没有这一行（认条问题）→ BL-MAP 缺行；
        ② 认出来了但没写成 → BLID-MISS（带 why）；
        ③ 写成功但引擎没画（槽被行表复用覆盖）→ BLID-W 有 write，这里却是 E/N。
       **只在内容/状态变了的时候打**：履历每 47ms 重画一整页，不打点就会一秒几十行。 */
    {
        char map[192], slot[192];
        int om = 0, os = 0, k3;

        for (k3 = 0; k3 < g_blCurN && om < (int)sizeof(map) - 16; k3++)
            om += wsprintfA(map + om, "%s%d>%d", k3 ? " " : "",
                            g_blCurL[k3], g_blCurR[k3]);
        if (om == 0) map[0] = 0;
        for (k3 = 0; k3 < g_blCurN && os < (int)sizeof(slot) - 16; k3++) {
            int ln = g_blCurL[k3];
            char st = '?';

            if (ln < 0) {
                st = '*';
            } else if (!g_blObj || !BlIdCheck((DWORD_PTR)g_blObj)) {
                st = '?';
            } else {
                const char *vid = VoiceOfRec(g_blCurC[k3], g_blCurR[k3]);
                int ent = -1;
                DWORD_PTR idt = 0;
                if (vid && !(vid[0] == '-' && vid[1] == 0)) ent = LookupIdx(vid);
                __try {
                    idt = *(DWORD_PTR *)((BYTE *)g_blObj + OFF_BL_ID);
                    if (idt) {
                        const char *sl = (const char *)(idt + (DWORD_PTR)ln * BL_ID_STRIDE);
                        char pz2[16];
                        if (!sl[0]) st = 'E';
                        else if (ent >= 0) {
                            wsprintfA(pz2, "pz%06d", ent);
                            st = memcmp(sl, pz2, 8) == 0 ? 'O' : 'N';
                        } else st = 'X';
                    }
                } __except (EXCEPTION_EXECUTE_HANDLER) {
                    st = '!';
                }
            }
            os += wsprintfA(slot + os, "%s%d:%c", k3 ? " " : "", ln, st);
        }
        if (os == 0) slot[0] = 0;
        if (strcmp(map, g_blMapSig)) {
            lstrcpynA(g_blMapSig, map, (int)sizeof(g_blMapSig));
            QLog("BL-MAP", g_blCurN, map);
        }
        if (strcmp(slot, g_blSlotSig)) {
            lstrcpynA(g_blSlotSig, slot, (int)sizeof(g_blSlotSig));
            QLog("BL-SLOT", g_blCurN, slot);
        }
    }

    g_blPrevN = g_blCurN;
    for (i = 0; i < g_blCurN; i++) { g_blPrevC[i] = g_blCurC[i]; g_blPrevR[i] = g_blCurR[i]; }
}

/* 履历里每认出一条（突发期间）就记一笔 */
static int BlNote(int chap, int rec)
{
    int i;
    DWORD now;

    if (!g_recPlay || !g_recsN) return;
    /* 注意：这里**不**看 g_blPlay。认条（页表）除了"决定自动播哪一条"，
       还负责给 ♪ 按钮/引擎的 voice id 表提供 (章,条号)（见 g_recLineChap），
       所以就算 blplay=0（滚动不出声）也必须照常记页。 */
    now = GetTickCount();
    /* 只认"一直在重刷"的情况（履历界面是每 47ms 一页、停不下来）；
       正文里连点跳过造成的两三帧突发（<400ms）不算履历，页表一律清空 */
    if (!g_burstTick || (DWORD)(now - g_burstTick) < 400) {
        g_blCurN = 0;
        g_blPrevN = 0;
        g_blSeenN = 0;
        g_blLastY = 0;
        return 0;
    }
    /* 0.6 秒没有履历 compose = 已经退出履历，页表作废（下次进来重新算"刚打开"） */
    if (g_blTick && (DWORD)(now - g_blTick) > 600) {
        g_blCurN = 0;
        g_blPrevN = 0;
        g_blSeenN = 0;
        g_blLastY = 0;
    }
    g_blTick = now;
    g_blAliveTick = now;          /* 履历还在（下面 AutoLine 用它挡"滚动时擅自放音"） */
    /* y 变小 = 又从页面顶端开始画这一页了，上一页已经画完 */
    if (g_blCurN > 0 && g_cmpY < g_blLastY) {
        BlPageEnd();
        g_blCurN = 0;
    }
    g_blLastY = g_cmpY;
    for (i = 0; i < g_blCurN; i++)
        if (g_blCurC[i] == chap && g_blCurR[i] == rec) return 0;   /* 这一轮已经见过 */
    if (g_blCurN < BL_MAXLINE) {
        g_blCurC[g_blCurN] = chap;
        g_blCurR[g_blCurN] = rec;
        g_blCurL[g_blCurN] = (int)g_blLineIdx;     /* §3.2 诊断：这一行的行号 */
        g_blCurN++;
        return 1;                                  /* 这一轮第一次见到这一条 */
    }
    return 0;
}

/* worker side of PlayMapped */
static void PumpPlay(void)
{
    char path[MAX_PATH], id[9];
    LONG seq = g_pendSeq, entry;

    if (seq == g_pendDone) return;
    EnterCriticalSection(&g_cs);
    lstrcpynA(path, g_pendPath, MAX_PATH);
    lstrcpynA(id, g_pendId, 9);
    entry = g_pendEntry;
    LeaveCriticalSection(&g_cs);
    g_pendDone = seq;
    if (!g_newVoice) {
        QLog("AV-OFF", (int)entry, id);
        return;
    }
    if (entry >= 0) {
        SafeCopy(g_pzOrigId, id, (int)sizeof(g_pzOrigId), (int)sizeof(g_pzOrigId));
        StopNativeVoice();             /* 上一句若是原生语音，先停掉再播补丁这句 */
        if (g_native) StopPrevVoice();
        if (g_native && NativePlay((int)entry)) return;
        /* 自播：PakPlay 解出完整 PCM 自己 waveOut 播；拿回来的样本数交给
           AutoWaitBump 顶住自动翻页（dur 用真实长度，不用 WAV 头的 data） */
        {
            int samples = 0;
            if (!PlayEntryAudio((int)entry, &samples)) QLog("AV-NOFILE", (int)entry, id);
            else SelfWaitBump(samples);
        }
    } else if (!PlayFile(path)) {
        QLog("AV-NOFILE", 0, id);
    }
}

/* take the map entry as the current line: play it, or just move the cursor
   when the PC version already has a voice for it */
/* 最近一次被判成 PC 原生有语音的那一行（归一化 key）：
   同一行被画两遍时，第二次可能匹配到带说话人前缀的另一个 key，
   那个 key 在 map 里没有 play=0 标记 → 会补一句，和原生语音叠在一起
   （0105 第 2352 行：「き、木下さん……？」先 AV-PC，第二次命中
   要「き、木下さん？」就播了 kn060134）。 */
static char   g_nativeKey[256];
static DWORD  g_nativeTick;

/* 把 key 里"可有可无"的字符去掉，用来判断两个 key 是不是同一句话：
   … ― — ‐ 　 空格，以及说话人前缀（第一个「之前的部分）。
   map 里的 key 来自两条流水线，归一化口径不一样（有的保留 …、有的去掉），
   所以这里再统一一次。 */
static int StripKey(const char *s, char *out, int cap)
{
    int n = 0;
    const unsigned char *p = (const unsigned char *)s;

    if (!s) { if (cap > 0) out[0] = 0; return 0; }
    /* 说话人前缀：跳过第一个「之前的内容（3 字节的「是 E3 80 8C） */
    {
        const unsigned char *q = p;
        while (q[0]) {
            if (q[0] == 0xE3 && q[1] == 0x80 && q[2] == 0x8C) { p = q; break; }
            q++;
        }
    }
    while (*p && n < cap - 1) {
        if (p[0] == 0xE2 && p[1] == 0x80) {          /* … ― — ‐ */
            unsigned char c = p[2];
            if (c == 0xA6 || c == 0x95 || c == 0x94 || c == 0x90) { p += 3; continue; }
        }
        if (p[0] == 0xE3 && p[1] == 0x80 && p[2] == 0x80) { p += 3; continue; }  /* 全角空格 */
        if (p[0] == 0x20 || p[0] == 0x09) { p++; continue; }
        out[n++] = (char)*p++;
    }
    out[n] = 0;
    return n;
}

/* 两个 key 是不是同一句话（去噪之后互相包含） */
static int KeySameLine(const char *a, const char *b)
{
    char x[512], y[512];
    int la, lb, ln;

    la = StripKey(a, x, (int)sizeof(x));
    lb = StripKey(b, y, (int)sizeof(y));
    if (la < 2 || lb < 2) return 0;
    /* 去噪后完全一样 → 肯定是同一句 */
    if (la == lb && !strcmp(x, y)) return 1;
    /* 否则只允许"长句里折了一段"这种包含关系；短句（<18 字节）不允许包含，
       否则「はい」会把后面的「はい、そうです」一起吞掉 */
    ln = la < lb ? la : lb;
    if (ln < 18) return 0;
    return strstr(x, y) != NULL || strstr(y, x) != NULL;
}

/* 这一行该不该被"原生语音"压住（返回 1 = 不许补音）。
   两条判据：
   ① 引擎刚刚（300ms 内）自己播了一句原生语音 → 就是当前这一行的语音；
   ② 这一行刚被 map 判成 play=0（PC 原生），且文本是同一句（去说话人前缀/省略号
      之后相同）→ 只是 key 写法不同造成的漏拦（0105 2352：
      「き、木下さん……？」= 原生，要「き、木下さん？」= 同一句）。 */
static int NativeVeto(const char *key)
{
    DWORD now = GetTickCount();

    if (g_engVoiceTick && (DWORD)((LONG)now - g_engVoiceTick) < 300) return 1;
    if (g_nativeKey[0] && (DWORD)(now - g_nativeTick) < 3000 &&
        KeySameLine(key, g_nativeKey)) return 1;
    return 0;
}

/* 认出了记录、也查到了语音，但引擎复用字形没再调 TextOutA —— 200ms 后兜底播。
   （正常 LINE 路径会在约 100ms 内领取 g_recPending；不会重复播。） */
static void RecPlayFallback(void)
{
    char id[ID_MAX], key[256];
    int rec;
    DWORD tick;

    if (!g_csOk) return;
    EnterCriticalSection(&g_cs);
    tick = g_recPendingTick;
    if (!g_recPending || !g_recPlayNow || g_recHitPlayed ||
        g_recBurstSuppress || !g_recPendingId[0] ||
        (DWORD)(GetTickCount() - tick) < 200) {
        LeaveCriticalSection(&g_cs);
        return;
    }
    lstrcpynA(id, g_recPendingId, (int)sizeof(id));
    lstrcpynA(key, g_recPendingKey, (int)sizeof(key));
    rec = g_recRec;
    InterlockedExchange(&g_recPending, 0);
    g_recHitPlayed = 1;
    LeaveCriticalSection(&g_cs);

    if (NativeVeto(key)) {
        QLog("NATGUARD-REC", rec, key);
    } else {
        PlayMapped(id, -1, -1);
    }
}

static void AcceptMap(int entry)
{
    MAPENT *e = &g_map[entry];

    /* 履历界面一次刷出整屏时：只记录命中，不播放、不动光标
       （否则正文的"下一条记录"位置会被履历的行打乱） */
    /* 问卷明确留空的行（map 第三列 = 2）：消费掉这一行、什么都不播，
       也不允许再向别的条目兜底 —— 这样"留空即静音"才是保证。 */
    if (e->play == 2) {
        QLog("SILENT", e->rec, e->key);
        g_missStreak = 0;
        g_dryAccLen = 0;
        g_dryAcc[0] = 0;
        /* 注意：**不要**更新 g_curFile/g_curRec。
           play=2 的行是"问卷留空 = 静音"，它没有真实记录号（map 里那一列是
           每章一个占位值，如 104→3001）。一旦把它写进游标，本章后面所有
           条目都会被"rec 必须大于游标"的窗口挡掉 → 整章都在 NOMAP。
           （0104 的「やあ、要君」就是这么丢的：前面吃了 160 多条 SILENT。） */
        return;
    }

    if (g_inBurst) {
        QLog("SELQ", e->rec, e->key);
        return;
    }

    /* trace: which record did this display line pick, and by which key */
    QLog("SEL", e->rec, e->key);
    g_missStreak = 0;
    /* 这一句已经认领完毕，累积缓冲清空：否则下一屏会拼上"上一句 + 本句"，
       白白浪费一次匹配（折行台词的后半屏就是这么被判死的） */
    g_dryAccLen = 0;
    g_dryAcc[0] = 0;
    if (e->play) {
        /* 这一行刚被判定成"PC 原生有语音"（1.5 秒内、key 互相包含）→ 绝不补音。
           同一句常有两个 key（带说话人前缀 / 不带），原生标记只在其中一个上。 */
        if (NativeVeto(e->key)) {
            QLog("NATGUARD", e->rec, e->key);
        } else {
            PlayMapped(e->id, e->file, e->rec);
        }
    }
    else {
        if (e->file >= 0) { g_curFile = e->file; g_curRec = e->rec; }
        QLog("AV-PC", 0, e->id);
        /* 记住"这一行是原生的"，同一行的另一个 key 不许再补 */
        lstrcpynA(g_nativeKey, e->key, (int)sizeof(g_nativeKey));
        g_nativeTick = GetTickCount();
    }
}

/* Every display line that matches nothing is appended here, so the gaps can be
   reviewed later and turned into manual mappings.  It lives next to the DLL so
   it survives between runs; _analysis/make_review.py turns it into a readable
   list with candidate voices. */
static void LogUnmatched(const char *text)
{
    char path[MAX_PATH];
    char line[LINEBUF + 64];
    HANDLE h;
    DWORD w = 0;
    int n;

    if (!g_dllDir[0] || !text || !text[0]) return;
    if (!g_unmatched) return;   /* 默认关：别往游戏目录里堆几十 MB 的台词原文 */
    wsprintfA(path, "%s\\JPVoice.unmatched.tsv", g_dllDir);
    h = CreateFileA(path, FILE_APPEND_DATA, FILE_SHARE_READ, NULL, OPEN_ALWAYS,
                    FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return;
    n = wsprintfA(line, "%d\t%d\t%s\r\n", g_curFile, g_curRec, text);
    if (n > 0) WriteFile(h, line, (DWORD)n, &w, NULL);
    CloseHandle(h);
}

/* the engine re-creates its layers per frame, so the same display line can
   arrive twice in a row; feeding it twice would move the cursor and could play
   the same voice again */
static char  g_lastLine[LINEBUF];
static DWORD g_lastLineTick;

/* one complete on-screen display line (utf-8, cp932 converted) */
static void AutoLine(const char *line)
{
    char n[LINEBUF];
    char cand[768];
    int nl, clen, entry = -1, distinct = 0, ahead;
    DWORD now;

    nl = NormUtf8(line, n, (int)sizeof(n));
    if (nl < 2) return;
    /* 上次写进通道槽的 pz id，过一会儿就还回去（见 RestoreSlot） */
    RestoreSlot(0);

    now = GetTickCount();
    if (g_lastLine[0] && lstrcmpA(n, g_lastLine) == 0 && (now - g_lastLineTick) < 800)
        return;

    /* ---- backlog 突发检测（只在真播放模式跑）--------------------------
       400ms 内来 5 行以上 = 履历界面一次刷出整屏。burst 期间只记 SELQ：
       不播放、也不动光标，免得把正文的记录位置冲乱。
       探针模式（blprobe=1）下不启用：那时整局本来就不发声，让匹配器
       照常跑完，日志才反映真实行为。 */
    if (!g_blProbe) {
        int i, recent = 0;
        for (i = 0; i < BL_SLOTS; i++)
            if (g_blT[i] && (now - g_blT[i]) < 400) recent++;
        g_blT[g_blI++ % BL_SLOTS] = now;
        if (!g_inBurst && recent >= 4) {
            g_inBurst = 1;
            g_burstTick = now;
            g_burstLines = 0;
            QLog("BURST-START", recent, n);
        }
        if (g_inBurst) {
            if ((now - g_burstTick) > 2500) {
                g_inBurst = 0;
                QLog("BURST-END", g_burstLines, "");
            } else {
                QLog("BL", ++g_burstLines, n);
            }
        }
    }
    /* 「音声を続ける」= × 时，出现新的一句就把我们上一句停掉（和原版行为一致）。
       我们的补丁台词在剧本里没有 voice 指令，引擎不会替我们停。 */
    {
        int raw = SndCfgRaw114();
        int stop = StopOnAdvance();
        if (g_cfgWatch) {
            char vm[64];
            wsprintfA(vm, "raw=%d bit=%d prev=%s stop=%d", raw, raw & 1,
                      g_prevBuf ? "y" : "n", stop);
            QLog("VSTOPCHK", raw, vm);
        }
        if (stop && (g_prevBuf || g_hwo)) {
            StopPrevVoice();
            StopWave();          /* 自播（native=0）时上一条在我们的 waveOut 上 */
            QLog("VSTOP", 0, "advance");
        }
    }
    lstrcpynA(g_lastLine, n, LINEBUF);
    g_lastLineTick = now;

    /* 履历（追憶）界面开着时，**绝不走"正文播放"这条路**。
       以前只靠下面的突发检测判断履历，一页一页慢慢滚时检测不到（一页 6 行、
       间隔远大于 400ms），于是滚一下就把整屏里匹配到的那句播出来了 ——
       实机症状："滚动履历会擅自放音"。这里用"履历对象还活着"(BlIdCheck)
       加上"最近 1.5 秒内还在记页"(g_blAliveTick) 双重判据，不靠手速。 */
    if (g_blObj && (DWORD)(now - g_blAliveTick) < 1500 && BlIdCheck((DWORD_PTR)g_blObj)) {
        QLog("SELQ", 0, n);
        return;
    }

    clen = g_dryAccLen + nl;
    if (clen < (int)sizeof(cand) - 1) {
        memcpy(cand, g_dryAcc, (size_t)g_dryAccLen);
        memcpy(cand + g_dryAccLen, n, (size_t)nl + 1);
    } else {
        lstrcpynA(cand, n, (int)sizeof(cand));
        clen = nl;
        g_dryAccLen = 0;
    }

    if (clen >= g_minLen) {
        /* 1) the line that follows the previous match in the same chapter;
              a short window first, then the whole chapter */
        for (ahead = 8; ahead <= g_window; ahead *= 10) {
            int d = 0;
            if (ScanCand(cand, clen, 1, ahead, 1, 0, &entry, &d) && d == 1) {
                memcpy(g_dryAcc, cand, (size_t)clen + 1);
                g_dryAccLen = clen;
                AcceptMap(entry);
                return;
            }
            /* 引擎把句子中间的「……」也吃了：一条可能拆成两屏的台词，
               拼接后和 map key 只差这几个点，精确比较永远失败 */
            if (ScanStripped(cand, clen, 1, ahead, 0, 1, &entry, &d) && d == 1) {
                memcpy(g_dryAcc, cand, (size_t)clen + 1);
                g_dryAccLen = clen;
                QLog("ELLIP", ahead, cand);
                AcceptMap(entry);
                return;
            }
            if (!ScanCand(cand, clen, 1, ahead, 0, 0, &entry, &distinct)) continue;
            if (distinct == 1) {
                memcpy(g_dryAcc, cand, (size_t)clen + 1);
                g_dryAccLen = clen;
                AcceptMap(entry);
                return;
            }
            /* ambiguous inside the chapter: remember and keep reading */
            memcpy(g_dryAcc, cand, (size_t)clen + 1);
            g_dryAccLen = clen;
            QLog("AV-AMBIG", ahead, "");
            return;
        }
    }

    /* 2) no continuation: this display line starts a new script line */
    memcpy(g_dryAcc, n, (size_t)nl + 1);
    g_dryAccLen = nl;
    if (nl < g_minLen) return;

    for (ahead = 8; ahead <= g_window; ahead *= 10) {
        int d = 0;
        if (ScanCand(n, nl, 1, ahead, 1, 0, &entry, &d) && d == 1) { AcceptMap(entry); return; }
        if (ScanStripped(n, nl, 1, ahead, 0, 1, &entry, &d) && d == 1) {
            QLog("ELLIP", ahead, n);
            AcceptMap(entry);
            return;
        }
        if (!ScanCand(n, nl, 1, ahead, 0, 0, &entry, &distinct)) continue;
        if (distinct == 1) { AcceptMap(entry); return; }
        break;
    }

    /* 2b) the same line without its speaker-name prefix: the map keys the body
           as 「…」 and the name is drawn in its own box, so 「学生「何か用？」」
           must also reach the key 「何か用？」 */
    {
        const char *q = strstr(n, "「");
        if (q && q > n && (q - n) <= 18) {
            int ql = nl - (int)(q - n);
            if (ql >= g_minLen) {
                for (ahead = 8; ahead <= g_window; ahead *= 10) {
                    int d = 0;
                    if (ScanCand(q, ql, 1, ahead, 1, 0, &entry, &d) && d == 1) {
                        AcceptMap(entry);
                        return;
                    }
                    if (!ScanCand(q, ql, 1, ahead, 0, 0, &entry, &distinct)) continue;
                    if (distinct == 1) { AcceptMap(entry); return; }
                    break;
                }
            }
        }
    }

    /* 3) nothing nearby.  When the chapter is known, stay inside it and accept
          only a short backstep - a long jump backwards lands in another scene
          (that is how 「なるほど」 pulled rec 1033 into a scene at rec 3235).
          The global fallback is only for the case where we have no chapter. */
    if (g_curFile >= 0) {
        int d = 0;
        if (ScanCand(n, nl, 2, 0, 1, 0, &entry, &d) && d == 1) { AcceptMap(entry); return; }
        if (ScanCand(n, nl, 2, 0, 0, 0, &entry, &distinct) && distinct == 1) {
            AcceptMap(entry);
            return;
        }
        /* 3a) the engine eats the leading 「……」 run when it draws the line
               (「……はっ」 comes out as 「…はっ」 or 「はっ」) */
        for (ahead = 8; ahead <= g_window; ahead *= 10) {
            int d = 0;
            if (ScanStripped(n, nl, 1, ahead, 0, 0, &entry, &d) && d == 1) {
                QLog("ELLIP", ahead, n);
                AcceptMap(entry);
                return;
            }
        }
        {
            const char *q = strstr(n, "「");
            if (q && q > n && (q - n) <= 18) {
                int ql = nl - (int)(q - n);
                for (ahead = 8; ql >= g_minLen && ahead <= g_window; ahead *= 10) {
                    int d = 0;
                    if (ScanStripped(q, ql, 1, ahead, 0, 0, &entry, &d) && d == 1) {
                        QLog("ELLIP", ahead, q);
                        AcceptMap(entry);
                        return;
                    }
                }
            }
        }
        if (ScanStripped(n, nl, 2, 0, 0, 0, &entry, &distinct) && distinct == 1) {
            QLog("ELLIP-ANY", 0, n);
            AcceptMap(entry);
            return;
        }
        /* 3b) the extra PSP/PS2 scripts (special, syuki, op...) belong to no PC
               chapter, so they only get a say once this chapter has nothing -
               and only on an exact-length key, otherwise a common line like
               「…………」 would steal the chapter's own match */
        if (ScanCand(n, nl, 2, 0, 1, 1, &entry, &d) && d == 1) { AcceptMap(entry); return; }
        /* 4) the remake put back words the PS2/PSP release had trimmed
              (PC shows 「小使いさん、何か用？」, the recording is 「何か用？」), so
              drop a short leading piece and require the rest to be the *tail*
              of a key, with a unique id.  Whole utf-8 characters only, and the
              remainder must still be at least 5 characters. */
        for (d = 3; g_loose && d <= 24 && d + 15 <= nl; d++) {
            const char *p = n + d;
            int pl = nl - d;

            if ((((unsigned char)*p) & 0xC0) == 0x80) continue;   /* mid character */
            if (ScanCand(p, pl, 3, 0, 0, 0, &entry, &distinct) && distinct == 1) {
                QLog("LOOSE", d, p);
                AcceptMap(entry);
                return;
            }
        }
        g_missStreak++;
        QLog("NOMAP", 0, n);
        LogUnmatched(n);
        return;
    }
    {
        int d = 0;
        if (ScanCand(n, nl, 0, 0, 1, 0, &entry, &d) && d == 1) { AcceptMap(entry); return; }
    }
    if (ScanCand(n, nl, 0, 0, 0, 0, &entry, &distinct) && distinct == 1) { AcceptMap(entry); return; }
    {
        const char *q = strstr(n, "「");
        if (q && (q - n) <= 18) {
            int ql = nl - (int)(q - n);
            if (ql >= g_minLen &&
                ScanStripped(q, ql, 0, 0, 1, 0, &entry, &distinct) && distinct == 1) {
                QLog("ELLIP-ANY", 0, q);
                AcceptMap(entry);
                return;
            }
        }
    }
    if (ScanStripped(n, nl, 0, 0, 0, 0, &entry, &distinct) && distinct == 1) {
        QLog("ELLIP-ANY", 0, n);
        AcceptMap(entry);
        return;
    }

    /* nothing anywhere: the PC script has lines the PS2 data never had (the
       remake added dialogue), so these have no recording at all */
    g_missStreak++;
    QLog("NOMAP", 0, n);
    LogUnmatched(n);
}

/* feed a text file through the matcher (self test; play=0 only logs) */
__declspec(dllexport) int JpVoice_SelfTest(const char *path, int play)
{
    HANDLE h;
    DWORD size, got = 0;
    char *buf, *p, *end;
    int n = 0;

    if (!g_mapN) LoadMap();
    if (!g_idxN) LoadIdx();
    if (!g_mapN) return -1;

    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING,
                    FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) { QLog("SELF-NOFILE", 0, path); return -2; }
    size = GetFileSize(h, NULL);
    buf = (char *)HeapAlloc(GetProcessHeap(), 0, size + 2);
    if (!buf) { CloseHandle(h); return -3; }
    ReadFile(h, buf, size, &got, NULL);
    CloseHandle(h);
    buf[got] = 0;

    g_forcedDry = play ? 0 : 1;
    g_curFile = g_chapterHint ? g_chapterHint : -1;
    g_curRec = -1;
    g_dryAccLen = 0;
    p = buf;
    end = buf + got;
    while (p < end && *p) {
        char *nl = p;
        while (nl < end && *nl != '\n') nl++;
        {
            char save = *nl;
            *nl = 0;
            if (*p) { QLog("SELF", n, p); AutoLine(p); n++; if (play) { FlushLog(); PumpPlay(); } }
            *nl = save;
        }
        p = nl;
        if (p < end && *p == '\n') p++;
    }
    g_forcedDry = 0;
    HeapFree(GetProcessHeap(), 0, buf);
    FlushLog();
    QLog("SELF-DONE", n, path);
    return n;
}

/* diagnostics: dump the raw glyph stream of the first N frames (ini: glyphs=N).
   The screen text is rebuilt from glyph positions, so when a captured line looks
   wrong this is the only way to see what the game actually drew. */
static int g_glyphFrames;
static int g_frameNo;

static void DumpGlyphs(void)
{
    int i, L;
    char b[96];

    QLog("GFRAME", g_frameNo, "");
    for (L = 0; L < g_layN; L++) {
        for (i = 0; i < g_curN[L]; i++) {
            wsprintfA(b, "%d,%d,%d,%s", L, g_cur[L][i].x, g_cur[L][i].y, g_cur[L][i].s);
            QLog("G", g_frameNo, b);
        }
    }
    g_frameNo++;
    g_glyphFrames--;
}

static void EmitFrame(void)
{
    static char cur[MAXL][LINEBUF], pre[MAXL][LINEBUF];
    static int  curY[MAXL], preY[MAXL];
    static LINEPTR curP[MAXL], preP[MAXL];
    static int  frames;
    int L, frameLines = 0;

    if (g_layN <= 0) return;
    if ((++frames % 50) == 0) QLog("FRAMES", frames, "");
    if (g_glyphFrames > 0) DumpGlyphs();
    g_blSeq = 0;

    for (L = 0; L < g_layN; L++) {
        int cn, pn, i, j, emitted = 0;

        if (g_curN[L] <= 0) continue;
        cn = BuildLines(g_cur[L], g_curN[L], cur, curY, curP, MAXL);
        pn = BuildLines(g_pre[L], g_preN[L], pre, preY, preP, MAXL);

        /* skip the speaker-name run in front of the message body */
        {
            int k0 = 0;
            while (cn - k0 >= 2 && NameLike(cur[k0])) k0++;
            if (k0 > 0) {
                memmove(cur, cur + k0, sizeof(cur[0]) * (size_t)(cn - k0));
                memmove(curY, curY + k0, sizeof(curY[0]) * (size_t)(cn - k0));
                memmove(curP, curP + k0, sizeof(curP[0]) * (size_t)(cn - k0));
                cn -= k0;
            }
        }

        for (i = 0; i < cn; i++) {
            int seen = 0;
            if (lstrlenA(cur[i]) < 3) continue;
            for (j = 0; j < pn; j++)
                if (lstrcmpA(cur[i], pre[j]) == 0) { seen = 1; break; }
            for (j = 0; !seen && j < emitted; j++)
                if (lstrcmpA(cur[i], g_emit[j]) == 0) seen = 1;
            if (seen) continue;
            if (emitted < MAXL) lstrcpynA(g_emit[emitted++], cur[i], LINEBUF);
            QLog("LINE", L, cur[i]);
            if (g_recProbe) { WinDiff(); CGameScan(); }
            if (g_vmHook) {
                VmStates();
                if (g_ipVoice && g_curIp >= 0) {
                    const char *mid = LookupIp(g_curEnd, g_curIp);
                    if (mid) {
                        QLog("IPLOOK", 1, mid);
                    } else {
                        char ib[64];
                        wsprintfA(ib, "end=%d ip=%d", g_curEnd, g_curIp);
                        QLog("IPLOOK", 0, ib);
                    }
                }
            }
            /* 和上面那条 LINE 并排：引擎自己给这一行用的字符串在哪儿。
               p/e = 首字/末字的 TextOutA 指针，cb = 首字那次调用的字节数，
               d = 与上一条 TXTPTR 的差。只看不判，匹配器完全不读它。 */
            {
                char b[128];
                DWORD_PTR pd = g_lastTxtPtr ? (curP[i].ps - g_lastTxtPtr) : 0;
                wsprintfA(b, "L=%d y=%d n=%d p=%08X e=%08X cb=%d",
                          L, curY[i], lstrlenA(cur[i]),
                          (unsigned)curP[i].ps, (unsigned)curP[i].pe,
                          curP[i].glen);
                QLog("TXTPTR", (int)pd, b);
                g_lastTxtPtr = curP[i].ps;
            }
            if (g_blProbe) {
                /* 和上面那条 LINE 一一对应：图层 / 文字颜色 / 基线 / 字节数 */
                char b[96];
                wsprintfA(b, "L=%d c=%d y=%d len=%d",
                          L, g_layColor[L], curY[i], lstrlenA(cur[i]));
                QLog("LP", g_blSeq, b);
            }
            g_blSeq++;
            frameLines++;
            if (g_recPlay && g_recHit) {
                /* 记录认出来了：按记录号播，一条记录折出来的几行只播一次，
                   同一条记录被重复 compose 也不再重播 */
                if (g_recPlayNow && !g_recHitPlayed) {
                    /* 记录号通道播的时候**不要**动 map 的游标：
                       它的"条号"来自 recs（PC 剧本记录号，动辄 2600+），
                       而 map 里的 rec 是 PS 剧本记录号（同一场景才 1000 上下）。
                       两种编号混在一起，游标一写就把本章后面的 map 匹配全挡死。 */
                    /* 先领取挂起的记录号播放；worker 的 200ms 兜底可能已经抢到。 */
                    if (InterlockedCompareExchange(&g_recPending, 0, 1) == 1) {
                        /* 原生盾：这一句刚刚被 PC 原生语音认领过（map 通道 play=0），
                           记录号通道不许再补一句 —— 问卷填了也压不过原生语音。 */
                        if (NativeVeto(cur[i])) {
                            QLog("NATGUARD-REC", g_recRec, cur[i]);
                        } else {
                            PlayMapped(g_recId, -1, -1);
                        }
                    }
                    g_recHitPlayed = 1;
                }
            } else if (g_autoVoice) {
                AutoLine(cur[i]);
            }
        }

        memcpy(g_pre[L], g_cur[L], sizeof(GLYPH) * (size_t)g_curN[L]);
        g_preN[L] = g_curN[L];
        g_curN[L] = 0;
    }
    if (g_blProbe) {
        DWORD now = GetTickCount();
        /* 一行都没吐也要留个心跳（250ms 一次），这样"翻了页但文字没变"
           这种情况在日志里是 FR 0，不会被误当成"没进履历" */
        if (frameLines || (DWORD)(now - g_blFrTick) >= 250) {
            char b[48];
            wsprintfA(b, "layers=%d", g_layN);
            QLog("FR", frameLines, b);
            g_blFrTick = now;
        }
    }
    g_layN = 0;
}

/* find (or open) the layer slot for this drawing target; layers are numbered in
   the order they are first drawn in a frame, not by handle, because the engine
   may recreate its bitmaps every frame */
static int LayerOf(void *bmp, void *font, int color)
{
    int L;

    for (L = 0; L < g_layN; L++)
        if (g_layBmp[L] == bmp && g_layFont[L] == font && g_layColor[L] == color)
            return L;
    if (g_layN >= MAXLAY) return MAXLAY - 1;
    g_layBmp[g_layN] = bmp;
    g_layFont[g_layN] = font;
    g_layColor[g_layN] = color;
    g_curN[g_layN] = 0;
    return g_layN++;
}

/* does this glyph start a new painted string? (same rule as BuildLines) */
static int StartsNewRun(int L, int x, const char *s)
{
    int n = g_curN[L];

    if (n <= 0) return 0;
    if (x < g_cur[L][n - 1].x - 20) return 1;
    if (x < g_cur[L][n - 1].x && lstrcmpA(s, g_cur[L][n - 1].s) != 0) return 1;
    return 0;
}

static void __cdecl JV_OnText(void *bmp, void *font, int color,
                              int x, int y, const char *s, int len)
{
    DWORD now;
    char u8[64];
    int L;
    DWORD_PTR tp;

    if (!s) return;
    /* 必须在最前面取：JPShim 只在这次 TextOutA 调用期间保证它有效 */
    tp = g_txp ? (DWORD_PTR)g_txp() : 0;
    if (len <= 0) len = (int)lstrlenA(s);
    if (len <= 0) return;

    /* btrace=N: log N engine call stacks from the text hook, so the RE side can
       see which function draws a line (= who also decides "this line has a
       voice" and appends it to the back log). */
    if (g_btrace && g_btraceN < g_btrace && g_btFn) {
        void *fr[24];
        char buf[400];
        int k = 0, off = 0;
        USHORT n = g_btFn(1, 24, fr, NULL), i;
        g_btraceN++;
        buf[0] = 0;
        /* absolute addresses + the module base, so the RE side can tell exe
           frames from shim/ntdll ones no matter how the caller was reached */
        off = wsprintfA(buf, "b=%X ", (unsigned)(DWORD_PTR)g_exe);
        for (i = 0; i < n && off < (int)sizeof(buf) - 12; i++) {
            off += wsprintfA(buf + off, "%X ", (unsigned)(DWORD_PTR)fr[i]);
            k++;
        }
        QLog("BT", k, buf);
        if (g_txc) {
            DWORD_PTR rva = (DWORD_PTR)g_txc() - (DWORD_PTR)g_exe;
            QLog("TXC", (int)rva, "");
        }
    }

    EnterCriticalSection(&g_textCs);

    now = GetTickCount();
    if (g_frameTick && (now - g_frameTick) > 30) EmitFrame();
    g_frameTick = now;

    Cp932ToUtf8(s, len, u8, (int)sizeof(u8));
    if (!u8[0]) { LeaveCriticalSection(&g_textCs); return; }

    L = LayerOf(bmp, font, color);

    /* The 30 ms rule above only fires when the engine pauses between paints.
       In a scene it repaints at 60 fps (16 ms apart), so nothing would ever be
       flushed and the buffer would fill up and silently drop everything.  Cut
       at a *run boundary* instead - a new string always starts further left -
       as soon as the layer holds roughly one paint's worth of glyphs. */
    if (g_curN[L] >= 200 && StartsNewRun(L, x, u8)) {
        EmitFrame();
        L = LayerOf(bmp, font, color);
    }
    if (g_curN[L] < MAXG) {
        g_cur[L][g_curN[L]].x = x;
        g_cur[L][g_curN[L]].y = y;
        g_cur[L][g_curN[L]].p = tp;
        g_cur[L][g_curN[L]].n = len;
        lstrcpynA(g_cur[L][g_curN[L]].s, u8, (int)sizeof(g_cur[0][0].s));
        g_curN[L]++;
    }
    LeaveCriticalSection(&g_textCs);
}

/* The engine only repaints when something changes, so waiting for the next
   glyph means a line is handed over when the NEXT line starts drawing - that is
   the "voice comes one line late" symptom.  The worker flushes a quiet buffer
   on its own, which needs the lock. */
static void FlushIfQuiet(void)
{
    DWORD now = GetTickCount();

    if (!g_textCsOk || !g_frameTick) return;
    EnterCriticalSection(&g_textCs);
    if (g_layN > 0 && (now - g_frameTick) > 80) EmitFrame();
    LeaveCriticalSection(&g_textCs);
}

/* the game opens spt\0105.spt: that is exactly the chapter the map is keyed
   by, so adopt it before the first line arrives */
static void __cdecl JV_OnScript(int chapter)
{
    if (chapter <= 0) return;
    BgmQueueDrop();
    g_chapterHint = chapter;
    /* 换章 = 上一场的东西全作废：CGame 可能被重建，通道槽、我们播过的缓冲、
       预热用的缓冲都可能已经不是同一块内存。这里一律丢掉，别再拿去用。
       （活动写真里"重放上一章的场面"正是最容易踩到这一点的路径） */
    if (g_curFile != chapter) {
        RestoreSlot(1);
        g_prevBuf = NULL;
        g_nativeBuf = NULL;
        g_ourBuf = NULL;
        g_seedBuf = NULL;
        g_seedGrp = -1;
        g_gameObj = 0;
    }
    /* called from inside the game's CreateFileA hook: no lock here, the values
       are plain ints and a torn read would only cost one line */
    if (g_curFile != chapter) {
        g_curFile = chapter;
        g_curRec = -1;
        g_dryAccLen = 0;
        g_dryAcc[0] = 0;
    }
    /* 打开 spt = 进了一个场景，故事位置从头开始。
       不只看"章变了没"：活动写真里重放同一个场景时章号不变，
       但条号必须回到开头 —— 否则"只能往前走"的约束会把这一场
       所有更早的记录全拒掉（0107 第 2903 行就是这么没的）。 */
    g_curFile = chapter;
    g_curRec = -1;
    ClearLastRec(chapter);
    g_blWdN = 0;                 /* 新场景：履历 ♪ 的"已写过"集合清空 */
    /* 新脚本 = 新场景：上一场"最后播过的记录"这层去重必须作废。
       否则保存的点正好就是同一句时，重进/读档后会被 "chap==played &&
       rec==played" 当成续屏而不播（本次活动写真里重放同一场也是同一个
       现象，只是那条路径没有触发 OnScript，另见 BUG 记录）。 */
    g_playedChap = -1;
    g_playedRec = -1;
    g_recHit = 0;
    g_recHitPlayed = 0;
    g_recPlayNow = 0;
    InterlockedExchange(&g_recPending, 0);
    /* 换脚本 = 换章：「上一句认出来的章」也要跟着换。否则刚进新场景时还会
       先拿上一章去认 —— 序章伪章 1000 里的「…………」和正文里的一模一样，
       不切的话正文那句会被配到序章的那条录音上。 */
    g_recLastChap = chapter;
    g_dryAccLen = 0;
    g_dryAcc[0] = 0;
    QLog("CHAP", chapter, "");
    if (g_verbose) {
        char st[128];
        wsprintfA(st, "obj=%p prev=%p our=%p seed=%p ch=%d",
                  (void *)(INT_PTR)g_gameObj, g_prevBuf, g_ourBuf, g_seedBuf, g_lastCh);
        QLog("CHAP-STATE", chapter, st);
    }
}

/* used by the offline self test (JVTest -c <chapter>) */
__declspec(dllexport) void JpVoice_SetChapter(int chapter)
{
    JV_OnScript(chapter);
}

static void RegisterTextSink(void)
{
    typedef void (__cdecl *SETSINK)(void *);
    SETSINK setter;
    HMODULE shim = GetModuleHandleW(L"JPShim.dll");

    if (!shim) { QLog("TEXT-NOSHIM", 0, ""); return; }
    setter = (SETSINK)GetProcAddress(shim, "JpShim_SetTextSink");
    if (!setter) { QLog("TEXT-NOEXPORT", 0, ""); return; }
    setter((void *)JV_OnText);
    QLog("TEXT-OK", 0, "");

    /* 记录号方案的第一步：拿到引擎原始字符串指针（只记录，不参与决策） */
    {
        typedef ULONG_PTR (WINAPI *GETPTR)(void);
        GETPTR getp = (GETPTR)GetProcAddress(shim, "JpShim_TextPtr");
        g_txp = (PFN_TXP)getp;
        QLog("TEXT-PTR", g_txp ? 1 : 0,
             g_txp ? "JpShim_TextPtr ok; TXTPTR logged with every LINE"
                   : "JpShim_TextPtr MISSING - rebuild JPShim.dll");
    }

    setter = (SETSINK)GetProcAddress(shim, "JpShim_SetScriptSink");
    if (setter) { setter((void *)JV_OnScript); QLog("SCRIPT-OK", 0, ""); }
    else QLog("SCRIPT-NOEXPORT", 0, "");

    /* the game may have opened its .spt before this DLL was injected */
    {
        typedef int (__cdecl *GETSCRIPT)(void);
        GETSCRIPT get = (GETSCRIPT)GetProcAddress(shim, "JpShim_GetLastScript");
        if (get) {
            int ch = get();
            if (ch > 0) JV_OnScript(ch);
        }
    }
}

/* ------------------------------------------------------------------ */
/* hot key replay                                                      */
/* ------------------------------------------------------------------ */

/* mode 0: play the patched PCM ourselves (always works)
   mode 1: ask the game's own engine to play it (needs a captured object) */

/* The engine keeps its CGame instance in a global: file VA 0x5AE554
   (RVA 0x1AE554), written right next to the vtable store in the constructor
   (`mov [0x5AE554], eax ; mov [eax], 0x568cf0`).  Reading it makes the
   native path work even in chapters where no line ever calls PlayChannel --
   e.g. 0109 / "夜歩く・弐", where the hook never fires and g_gameObj stays 0. */
static void *GameObj(void)
{
    void *obj = (void *)(INT_PTR)g_gameObj;
    void **slot;
    BYTE *base = (BYTE *)g_exe;
    DWORD img = ImageSize(g_exe);

    if (!g_exe) return NULL;
    if (img <= 0x1AE554 + 4) return NULL;

    /* 缓存的对象每次都要验一遍虚表：换章/回标题/进活动写真时 CGame 会被重建，
       旧指针指向的内存可能已经被别的对象复用 —— 往里写 9 个字节就是随机崩溃。 */
    if (obj) {
        __try {
            if (*(void **)obj == (void *)(base + 0x168CF0)) return obj;
        } __except (EXCEPTION_EXECUTE_HANDLER) {
        }
        QLog("OBJ-STALE", (int)(INT_PTR)obj, "");
        g_gameObj = 0;
        obj = NULL;
    }

    slot = (void **)(base + 0x1AE554);
    __try {
        obj = *slot;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return NULL;
    }
    if (!obj) return NULL;
    __try {
        /* sanity: the first dword of a live CGame is its vtable (RVA 0x168CF0) */
        if (*(void **)obj != (void *)(base + 0x168CF0)) return NULL;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return NULL;
    }
    g_gameObj = (LONG)(LONG_PTR)obj;
    return obj;
}

/* ------------------------------------------------------------------ */
/* BGM event policy runtime                                            */
/*                                                                     */
/* The PC script BGM command ultimately goes through the high-level    */
/* handler at RVA 0x30EE0.  We hook that entry, so suppressing a PC    */
/* command also skips the engine's own BGM bookkeeping.  PS cues are   */
/* replayed by calling the same handler with the PC argument layout:   */
/*   track 1..30 -> argc=2, argv={track, 0}                            */
/*   stop         -> argc=1, argv={-1}                                 */
/* No activity-photo event ID is read.  Runtime keys are               */
/*   PC command: (chapter, script IP)                                  */
/*   line cue  : (chapter, old JPVoice.recs rec)                       */
/* ------------------------------------------------------------------ */
#define RVA_BGMCMD       0x30EE0u
#define BGM_OV_MAX       2048
#define BGM_INJ_MAX      2048
#define BGM_ENTRY_MAX    1024
#define BGM_REMAP_MAX    1024
#define BGM_CH_MAX       64
#define BGM_LINE_MAX     131072
#define BGMQ_MAX         32

#define BGM_OV_PASS      0
#define BGM_OV_SUPPRESS  1
#define BGM_OV_CONFLICT  2

#define BGM_INJ_INJECT   1
#define BGM_INJ_SKIP     2
#define BGM_INJ_CONFLICT 3
#define BGM_INJ_OTHER    4

#define BGM_ENTRY_SYNC_PS 1
#define BGM_ENTRY_SYNC_PC 2
#define BGM_ENTRY_SKIP    3
#define BGM_ENTRY_CONFLICT 4
#define BGM_ENTRY_UNRESOLVED 5
/* 同一 rec 是别的事件中途台词时，只有本场第一句才允许同步 */
#define BGM_ENTRY_SYNC_PS_FRESH 6
#define BGM_ENTRY_SYNC_PC_FRESH 7

typedef struct { int chapter, ip, action; } BGM_OV;
typedef struct { int chapter, rec, cmd, mode, track, action; } BGM_INJ;
typedef struct { int chapter, rec, action, track; } BGM_ENTRY;
typedef struct { int chapter, ip, track; } BGM_REMAP;
typedef struct { int end, chapter; } BGM_CH;
typedef struct { int chapter, rec, policy; } BGM_LINE;
typedef struct { int argc; int argv[4]; int chapter, ip; } BGMQ;

static BGM_OV    *g_bgmOv;
static int        g_bgmOvN;
static BGM_INJ   *g_bgmInj;
static int        g_bgmInjN;
static BGM_ENTRY *g_bgmEntry;
static int        g_bgmEntryN;
static BGM_REMAP *g_bgmRemap;
static int        g_bgmRemapN;
static BGM_CH    *g_bgmCh;
static int        g_bgmChN;
static BGM_LINE  *g_bgmLines;
static int        g_bgmLinesN;
static void      *g_tgBgmCmd, *g_trBgmCmd;
static int        g_bgmGuard;
static BGMQ       g_bgmQ[BGMQ_MAX];
static int        g_bgmQN;
static DWORD      g_bgmQTick;
static CRITICAL_SECTION g_bgmCs;
static int        g_bgmCsOk;

static void *BgmReadFile(const char *path, DWORD *outSize)
{
    HANDLE h;
    DWORD size, got = 0;
    char *buf;

    if (outSize) *outSize = 0;
    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                    NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return NULL;
    size = GetFileSize(h, NULL);
    if (size == 0 || size == INVALID_FILE_SIZE || size > (4u << 20)) {
        CloseHandle(h);
        return NULL;
    }
    buf = (char *)HeapAlloc(GetProcessHeap(), 0, size + 1);
    if (!buf) { CloseHandle(h); return NULL; }
    if (!ReadFile(h, buf, size, &got, NULL)) {
        HeapFree(GetProcessHeap(), 0, buf);
        CloseHandle(h);
        return NULL;
    }
    buf[got] = 0;
    CloseHandle(h);
    if (outSize) *outSize = got;
    return buf;
}

static int BgmSplit(char *line, char **cols, int max)
{
    int n = 0;
    char *p = line;

    while (n < max) {
        char *t;
        cols[n++] = p;
        t = p;
        while (*t && *t != '\t' && *t != '\r' && *t != '\n') t++;
        if (*t) {
            char c = *t;
            *t = 0;
            if (c == '\t') { p = t + 1; continue; }
        }
        break;
    }
    return n;
}

static char *BgmNextLine(char **pp)
{
    char *p = *pp;
    char *line;
    if (!p) return NULL;
    while (*p == '\r' || *p == '\n') p++;
    if (!*p) { *pp = p; return NULL; }
    line = p;
    while (*p && *p != '\r' && *p != '\n') p++;
    if (*p) { *p = 0; p++; }
    *pp = p;
    return line;
}

static int BgmLoadChapters(void)
{
    DWORD n = 0, i;
    char *buf = BgmReadFile(g_bgmChapterPath, &n);
    char *p, *line;
    if (!buf) return 0;
    g_bgmCh = (BGM_CH *)HeapAlloc(GetProcessHeap(), 0, sizeof(BGM_CH) * BGM_CH_MAX);
    if (!g_bgmCh) { HeapFree(GetProcessHeap(), 0, buf); return 0; }
    g_bgmChN = 0;
    p = buf;
    while ((line = BgmNextLine(&p)) != NULL) {
        char *c[8];
        int k;
        if (line[0] == '#' || line[0] == ';' || !line[0]) continue;
        k = BgmSplit(line, c, 8);
        if (k < 2 || strcmp(c[0], "end") == 0) continue;
        if (g_bgmChN >= BGM_CH_MAX) break;
        g_bgmCh[g_bgmChN].end = (int)strtol(c[0], NULL, 10);
        g_bgmCh[g_bgmChN].chapter = (int)strtol(c[1], NULL, 10);
        g_bgmChN++;
    }
    HeapFree(GetProcessHeap(), 0, buf);
    for (i = 0; i < (DWORD)g_bgmChN; i++) {
        if (!g_bgmCh[i].chapter) return 0;
    }
    return g_bgmChN > 0;
}

static int BgmLoadOverride(void)
{
    DWORD n = 0;
    char *buf = BgmReadFile(g_bgmOverridePath, &n);
    char *p, *line;
    if (!buf) return 0;
    g_bgmOv = (BGM_OV *)HeapAlloc(GetProcessHeap(), 0, sizeof(BGM_OV) * BGM_OV_MAX);
    if (!g_bgmOv) { HeapFree(GetProcessHeap(), 0, buf); return 0; }
    g_bgmOvN = 0;
    p = buf;
    while ((line = BgmNextLine(&p)) != NULL) {
        char *c[8];
        int k, act;
        if (line[0] == '#' || line[0] == ';' || !line[0]) continue;
        k = BgmSplit(line, c, 8);
        if (k < 3 || strcmp(c[0], "chapter") == 0) continue;
        act = BGM_OV_PASS;
        if (strcmp(c[2], "SUPPRESS_PC") == 0) act = BGM_OV_SUPPRESS;
        else if (strcmp(c[2], "CONFLICT") == 0) act = BGM_OV_CONFLICT;
        if (g_bgmOvN >= BGM_OV_MAX) break;
        g_bgmOv[g_bgmOvN].chapter = (int)strtol(c[0], NULL, 10);
        g_bgmOv[g_bgmOvN].ip = (int)strtol(c[1], NULL, 10);
        g_bgmOv[g_bgmOvN].action = act;
        g_bgmOvN++;
    }
    HeapFree(GetProcessHeap(), 0, buf);
    return g_bgmOvN > 0;
}

static int BgmLoadPcRemap(void)
{
    DWORD n = 0;
    char *buf = BgmReadFile(g_bgmPcRemapPath, &n);
    char *p, *line;
    g_bgmRemapN = 0;
    if (!buf) return 1;                 /* optional table */
    g_bgmRemap = (BGM_REMAP *)HeapAlloc(GetProcessHeap(), 0,
                                        sizeof(BGM_REMAP) * BGM_REMAP_MAX);
    if (!g_bgmRemap) { HeapFree(GetProcessHeap(), 0, buf); return 0; }
    p = buf;
    while ((line = BgmNextLine(&p)) != NULL) {
        char *c[8];
        int k;
        if (line[0] == '#' || line[0] == ';' || !line[0]) continue;
        k = BgmSplit(line, c, 8);
        if (k < 3 || strcmp(c[0], "chapter") == 0) continue;
        if (g_bgmRemapN >= BGM_REMAP_MAX) break;
        g_bgmRemap[g_bgmRemapN].chapter = (int)strtol(c[0], NULL, 10);
        g_bgmRemap[g_bgmRemapN].ip = (int)strtol(c[1], NULL, 10);
        g_bgmRemap[g_bgmRemapN].track = (int)strtol(c[2], NULL, 10);
        g_bgmRemapN++;
    }
    HeapFree(GetProcessHeap(), 0, buf);
    return 1;
}

static int BgmLoadInject(void)
{
    DWORD n = 0;
    char *buf = BgmReadFile(g_bgmInjectPath, &n);
    char *p, *line;
    if (!buf) return 0;
    g_bgmInj = (BGM_INJ *)HeapAlloc(GetProcessHeap(), 0, sizeof(BGM_INJ) * BGM_INJ_MAX);
    if (!g_bgmInj) { HeapFree(GetProcessHeap(), 0, buf); return 0; }
    g_bgmInjN = 0;
    p = buf;
    while ((line = BgmNextLine(&p)) != NULL) {
        char *c[12];
        int k, act;
        if (line[0] == '#' || line[0] == ';' || !line[0]) continue;
        k = BgmSplit(line, c, 12);
        if (k < 6 || strcmp(c[0], "chapter") == 0) continue;
        act = BGM_INJ_OTHER;
        if (strcmp(c[5], "INJECT_PS") == 0) act = BGM_INJ_INJECT;
        else if (strcmp(c[5], "SKIP_PS_PC_ONLY") == 0) act = BGM_INJ_SKIP;
        else if (strcmp(c[5], "CONFLICT") == 0) act = BGM_INJ_CONFLICT;
        if (g_bgmInjN >= BGM_INJ_MAX) break;
        g_bgmInj[g_bgmInjN].chapter = (int)strtol(c[0], NULL, 10);
        g_bgmInj[g_bgmInjN].rec = (int)strtol(c[1], NULL, 10);
        g_bgmInj[g_bgmInjN].cmd = (int)strtol(c[2], NULL, 10);
        g_bgmInj[g_bgmInjN].mode = (int)strtol(c[3], NULL, 10);
        g_bgmInj[g_bgmInjN].track = (int)strtol(c[4], NULL, 10);
        g_bgmInj[g_bgmInjN].action = act;
        g_bgmInjN++;
    }
    HeapFree(GetProcessHeap(), 0, buf);
    return g_bgmInjN > 0;
}

static int BgmLoadEntry(void)
{
    DWORD n = 0;
    char *buf = BgmReadFile(g_bgmEntryPath, &n);
    char *p, *line;
    if (!buf) return 0;
    g_bgmEntry = (BGM_ENTRY *)HeapAlloc(GetProcessHeap(), 0, sizeof(BGM_ENTRY) * BGM_ENTRY_MAX);
    if (!g_bgmEntry) { HeapFree(GetProcessHeap(), 0, buf); return 0; }
    g_bgmEntryN = 0;
    p = buf;
    while ((line = BgmNextLine(&p)) != NULL) {
        char *c[10];
        int k, act;
        if (line[0] == '#' || line[0] == ';' || !line[0]) continue;
        k = BgmSplit(line, c, 10);
        if (k < 4 || strcmp(c[0], "chapter") == 0) continue;
        act = BGM_ENTRY_UNRESOLVED;
        if (strcmp(c[2], "SYNC_PS") == 0) act = BGM_ENTRY_SYNC_PS;
        else if (strcmp(c[2], "SYNC_PC") == 0) act = BGM_ENTRY_SYNC_PC;
        else if (strcmp(c[2], "SYNC_PS_FRESH") == 0) act = BGM_ENTRY_SYNC_PS_FRESH;
        else if (strcmp(c[2], "SYNC_PC_FRESH") == 0) act = BGM_ENTRY_SYNC_PC_FRESH;
        else if (strcmp(c[2], "SKIP_PC_ENTRY") == 0) act = BGM_ENTRY_SKIP;
        else if (strcmp(c[2], "CONFLICT") == 0) act = BGM_ENTRY_CONFLICT;
        if (g_bgmEntryN >= BGM_ENTRY_MAX) break;
        g_bgmEntry[g_bgmEntryN].chapter = (int)strtol(c[0], NULL, 10);
        g_bgmEntry[g_bgmEntryN].rec = (int)strtol(c[1], NULL, 10);
        g_bgmEntry[g_bgmEntryN].action = act;
        g_bgmEntry[g_bgmEntryN].track = (int)strtol(c[3], NULL, 10);
        g_bgmEntryN++;
    }
    HeapFree(GetProcessHeap(), 0, buf);
    return g_bgmEntryN > 0;
}

static int BgmLoadLine(void)
{
    DWORD n = 0;
    char *buf = BgmReadFile(g_bgmLinePath, &n);
    char *p, *line;
    if (!buf) return 0;
    g_bgmLines = (BGM_LINE *)HeapAlloc(GetProcessHeap(), 0,
                                       sizeof(BGM_LINE) * BGM_LINE_MAX);
    if (!g_bgmLines) { HeapFree(GetProcessHeap(), 0, buf); return 0; }
    g_bgmLinesN = 0;
    p = buf;
    while ((line = BgmNextLine(&p)) != NULL) {
        char *c[8];
        int k, pol;
        if (line[0] == '#' || line[0] == ';' || !line[0]) continue;
        k = BgmSplit(line, c, 8);
        if (k < 3 || strcmp(c[0], "chapter") == 0) continue;
        pol = 0;
        if (strcmp(c[2], "common") == 0) pol = 1;
        else if (strcmp(c[2], "pc_only") == 0) pol = 2;
        else if (strcmp(c[2], "mixed") == 0) pol = 3;
        if (g_bgmLinesN >= BGM_LINE_MAX) break;
        g_bgmLines[g_bgmLinesN].chapter = (int)strtol(c[0], NULL, 10);
        g_bgmLines[g_bgmLinesN].rec = (int)strtol(c[1], NULL, 10);
        g_bgmLines[g_bgmLinesN].policy = pol;
        g_bgmLinesN++;
    }
    HeapFree(GetProcessHeap(), 0, buf);
    return g_bgmLinesN > 0;
}

static int BgmLinePolicy(int chap, int rec)
{
    int lo = 0, hi = g_bgmLinesN - 1;
    while (lo <= hi) {
        int mid = (lo + hi) / 2;
        if (g_bgmLines[mid].chapter == chap &&
            g_bgmLines[mid].rec == rec)
            return g_bgmLines[mid].policy;
        if (g_bgmLines[mid].chapter < chap ||
            (g_bgmLines[mid].chapter == chap &&
             g_bgmLines[mid].rec < rec))
            lo = mid + 1;
        else
            hi = mid - 1;
    }
    return 0;
}

static void LoadBgmPolicy(void)
{
    int ok = 1;
    char b[256];

    if (!g_bgmPolicy) return;
    if (!g_recPlay) {
        QLog("BGMCFG", 0, "recplay=0; BGM event policy disabled");
        g_bgmPolicy = 0;
        return;
    }
    if (!BgmLoadChapters()) { ok = 0; QLog("BGMCFG", 0, "chapters load failed"); }
    if (!BgmLoadOverride()) { ok = 0; QLog("BGMCFG", 1, "override load failed"); }
    if (!BgmLoadPcRemap())  { ok = 0; QLog("BGMCFG", 5, "pc remap load failed"); }
    if (!BgmLoadInject())   { ok = 0; QLog("BGMCFG", 2, "inject load failed"); }
    if (!BgmLoadEntry())    { ok = 0; QLog("BGMCFG", 3, "entry load failed"); }
    if (!BgmLoadLine())     { ok = 0; QLog("BGMCFG", 4, "line policy load failed"); }
    if (!ok) {
        g_bgmPolicy = 0;
        QLog("BGMCFG", 0, "disabled (load error)");
        return;
    }
    wsprintfA(b, "ov=%d remap=%d inj=%d entry=%d chapters=%d lines=%d",
              g_bgmOvN, g_bgmRemapN, g_bgmInjN, g_bgmEntryN,
              g_bgmChN, g_bgmLinesN);
    QLog("BGMPOLICY", 1, b);
}

static int BgmChapterForEnd(int end)
{
    int i;
    for (i = 0; i < g_bgmChN; i++)
        if (g_bgmCh[i].end == end) return g_bgmCh[i].chapter;
    return 0;
}

static int BgmReadVm(DWORD_PTR vm, DWORD *op, DWORD *sub, int *ip, int *end)
{
    DWORD t, i, b, d1, d2;
    int ok = 0;
    if (!vm || !PlausiblePtr((void *)vm)) return 0;
    __try {
        i = *(DWORD *)((BYTE *)vm + 0x910);
        t = *(DWORD *)((BYTE *)vm + 0x908);
        b = *(DWORD *)((BYTE *)vm + 0x90C);
        if (!PlausiblePtr((void *)(DWORD_PTR)t)) return 0;
        {
            const DWORD *p = (const DWORD *)((DWORD_PTR)t + (DWORD_PTR)i * 4);
            d1 = p[1];
            d2 = p[2];
        }
        if (op) *op = d1;
        if (sub) *sub = d2;
        if (ip) *ip = (int)i;
        if (end) *end = (int)b;
        ok = 1;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        ok = 0;
    }
    return ok;
}

static int BgmFindVmIp(int *chapOut, int *ip4Out)
{
    int i, ip = -1, end = 0;
    DWORD op = 0, sub = 0;
    int found = 0;

    for (i = 0; i < g_vmCount; i++) {
        if (BgmReadVm(g_vms[i], &op, &sub, &ip, &end) &&
            op == 0x66660007u && sub == 0x33330007u) {
            found = 1;
            break;
        }
    }
    if (!found && g_vm) {
        if (BgmReadVm((DWORD_PTR)g_vm, &op, &sub, &ip, &end) &&
            op == 0x66660007u && sub == 0x33330007u)
            found = 1;
    }
    if (!found) return 0;
    *ip4Out = ip * 4;
    *chapOut = BgmChapterForEnd(end);
    if (!*chapOut && g_curFile > 0) *chapOut = g_curFile;
    return *chapOut > 0;
}

static int BgmFindOverride(int chap, int ip)
{
    int i;
    for (i = 0; i < g_bgmOvN; i++)
        if (g_bgmOv[i].chapter == chap && g_bgmOv[i].ip == ip)
            return g_bgmOv[i].action;
    return -1;
}

static int BgmFindPcRemap(int chap, int ip)
{
    int i;
    for (i = 0; i < g_bgmRemapN; i++)
        if (g_bgmRemap[i].chapter == chap && g_bgmRemap[i].ip == ip)
            return g_bgmRemap[i].track;
    return 0;
}

static int BgmCurrentTrack(void *cg)
{
    int tr = -99;
    if (!cg) return tr;
    __try {
        tr = *(int *)((BYTE *)cg + 0x6DB4);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        tr = -99;
    }
    return tr;
}

/* Call the original high-level handler through its trampoline. */
__declspec(naked) void __stdcall BgmCallOriginal(void *self, int argc, int *argv)
{
    __asm {
        mov  ecx, dword ptr [esp+4]
        push dword ptr [esp+12]      /* argv */
        push dword ptr [esp+12]      /* argc (after the first push) */
        call dword ptr [g_trBgmCmd]
        ret  12
    }
}

static void BgmApplyTrack(void *cg, int track)
{
    int argv[2];
    if (!cg || !g_trBgmCmd) return;
    if (track > 0) {
        argv[0] = track;
        argv[1] = 0;
        BgmCallOriginal(cg, 2, argv);
    } else {
        argv[0] = -1;
        BgmCallOriginal(cg, 1, argv);
    }
}

static void BgmApplyPsCue(void *cg, int mode, int track)
{
    int argv[2];
    if (!cg || !g_trBgmCmd) return;
    if (mode == 0 && track > 0) {
        argv[0] = track;
        argv[1] = 0;
        BgmCallOriginal(cg, 2, argv);
    } else if (mode == 2 || mode == 1) {
        /* mode 1 is the rare PS fade command; the PC engine's stop with the
           default fade is the closest equivalent. */
        argv[0] = -1;
        BgmCallOriginal(cg, 1, argv);
    }
}

static void BgmQueueDrop(void)
{
    if (!g_bgmCsOk) return;
    EnterCriticalSection(&g_bgmCs);
    g_bgmQN = 0;
    LeaveCriticalSection(&g_bgmCs);
}

static void BgmQueuePush(void *self, int argc, int *argv, int chap, int ip)
{
    int i, n;
    if (!g_bgmCsOk || !self || argc <= 0) return;
    EnterCriticalSection(&g_bgmCs);
    if (g_bgmQN >= BGMQ_MAX) {
        LeaveCriticalSection(&g_bgmCs);
        BgmCallOriginal(self, argc, argv);
        return;
    }
    n = argc;
    if (n > 4) n = 4;
    g_bgmQ[g_bgmQN].argc = n;
    for (i = 0; i < n; i++) g_bgmQ[g_bgmQN].argv[i] = argv[i];
    g_bgmQ[g_bgmQN].chapter = chap;
    g_bgmQ[g_bgmQN].ip = ip;
    g_bgmQN++;
    g_bgmQTick = GetTickCount();
    LeaveCriticalSection(&g_bgmCs);
}

static int BgmQueueTake(BGMQ *out, int max)
{
    int n;
    if (!g_bgmCsOk) return 0;
    EnterCriticalSection(&g_bgmCs);
    n = g_bgmQN;
    if (n > max) n = max;
    if (n) memcpy(out, g_bgmQ, sizeof(BGMQ) * (size_t)n);
    if (n == g_bgmQN) g_bgmQN = 0;
    else {
        memmove(g_bgmQ, g_bgmQ + n, sizeof(BGMQ) * (size_t)(g_bgmQN - n));
        g_bgmQN -= n;
    }
    LeaveCriticalSection(&g_bgmCs);
    return n;
}

/* If no dialogue line arrives, do not lose a queued BGM forever.  The caller
   runs on the worker thread, so do not touch the game object while holding
   the queue lock. */
static void BgmFlushStale(void)
{
    BGMQ tmp[BGMQ_MAX];
    int n, i, chap, ip, act;
    void *cg;
    DWORD now;

    if (!g_bgmCsOk || !g_bgmPolicy || !g_newBgm || !g_trBgmCmd) return;
    now = GetTickCount();
    if (!g_bgmQN) return;
    if ((DWORD)(now - g_bgmQTick) < 1500) return;
    n = BgmQueueTake(tmp, BGMQ_MAX);
    if (!n) return;
    cg = GameObj();
    if (!cg) return;
    for (i = 0; i < n; i++) {
        chap = tmp[i].chapter;
        ip = tmp[i].ip;
        act = BgmFindOverride(chap, ip);
        if (act == BGM_OV_SUPPRESS ||
            (act == BGM_OV_CONFLICT && g_bgmConflictPs)) {
            QLog("BGMQ", 0, "stale drop");
            continue;
        }
        BgmCallOriginal(cg, tmp[i].argc, tmp[i].argv);
        QLog("BGMQ", 1, "stale pass");
    }
}

static void BgmOnLine(int chap, int rec)
{
    void *cg;
    int i, cur;
    int pol, nq, applied = 0, dropped = 0;
    BGMQ qtmp[BGMQ_MAX];
    char b[256];

    if (!g_bgmPolicy || !g_newBgm || !g_trBgmCmd || chap <= 0 || rec < 0) return;
    cg = GameObj();
    if (!cg) return;

    /* Resolve PC BGM commands queued since the previous shown line.  A BGM
       command is attributed to the event of the line it precedes; this is
       the same next-line rule as the offline alignment. */
    pol = BgmLinePolicy(chap, rec);
    nq = BgmQueueTake(qtmp, BGMQ_MAX);
    for (i = 0; i < nq; i++) {
        if (pol == 1 || (pol == 3 && g_bgmConflictPs)) {
            dropped++;
            continue;
        }
        /* pc_only / no-event / default-pass for mixed */
        BgmCallOriginal(cg, qtmp[i].argc, qtmp[i].argv);
        applied++;
    }
    if (g_bgmDebug && (nq || pol)) {
        wsprintfA(b, "ch=%d rec=%d policy=%d queued=%d applied=%d dropped=%d",
                  chap, rec, pol, nq, applied, dropped);
        QLog("BGMQ", nq ? 1 : 0, b);
    }

    /* ENTRY_SYNC for the event whose first line is this rec. */
    for (i = 0; i < g_bgmEntryN; i++) {
        BGM_ENTRY *e = &g_bgmEntry[i];
        if (e->chapter != chap || e->rec != rec) continue;
        if (e->action == BGM_ENTRY_SYNC_PS || e->action == BGM_ENTRY_SYNC_PC ||
            e->action == BGM_ENTRY_SYNC_PS_FRESH ||
            e->action == BGM_ENTRY_SYNC_PC_FRESH) {
            int want = e->track;
            int freshOnly = (e->action == BGM_ENTRY_SYNC_PS_FRESH ||
                             e->action == BGM_ENTRY_SYNC_PC_FRESH);
            if (freshOnly && LastRecOf(chap) >= 0) {
                if (g_bgmDebug) {
                    wsprintfA(b, "ch=%d rec=%d fresh-only skipped (prev=%d)",
                              chap, rec, LastRecOf(chap));
                    QLog("BGMENTRY", 0, b);
                }
                continue;
            }
            if ((e->action == BGM_ENTRY_SYNC_PC ||
                 e->action == BGM_ENTRY_SYNC_PC_FRESH) && applied > 0) {
                if (g_bgmDebug) {
                    wsprintfA(b, "ch=%d rec=%d pc sync skipped (pc bgm applied)",
                              chap, rec);
                    QLog("BGMENTRY", 0, b);
                }
                continue;
            }
            cur = BgmCurrentTrack(cg);
            if ((want > 0 && cur == want - 1) ||
                (want == 0 && cur == -1)) {
                if (g_bgmDebug) {
                    wsprintfA(b, "ch=%d rec=%d want=%d cur=%d already",
                              chap, rec, want, cur);
                    QLog("BGMENTRY", 0, b);
                }
            } else {
                BgmApplyTrack(cg, want);
                if (g_bgmDebug) {
                    wsprintfA(b, "ch=%d rec=%d want=%d cur=%d apply",
                              chap, rec, want, cur);
                    QLog("BGMENTRY", 1, b);
                }
            }
        } else if (g_bgmDebug) {
            wsprintfA(b, "ch=%d rec=%d action=%d", chap, rec, e->action);
            QLog("BGMENTRY", 0, b);
        }
    }

    /* Injected PS cues anchored to this line. */
    for (i = 0; i < g_bgmInjN; i++) {
        BGM_INJ *q = &g_bgmInj[i];
        if (q->chapter != chap || q->rec != rec) continue;
        if (q->action == BGM_INJ_INJECT) {
            BgmApplyPsCue(cg, q->mode, q->track);
            if (g_bgmDebug) {
                wsprintfA(b, "ch=%d rec=%d cmd=%d mode=%d track=%d",
                          chap, rec, q->cmd, q->mode, q->track);
                QLog("BGMINJ", 1, b);
            }
        } else if (q->action == BGM_INJ_CONFLICT && g_bgmDebug) {
            wsprintfA(b, "ch=%d rec=%d cmd=%d conflict", chap, rec, q->cmd);
            QLog("BGMINJ", 0, b);
        }
    }
}

int __cdecl JV_OnBgmCmd(void *self, int argc, int *argv)
{
    int ch = 0, ip4 = 0, act = -1;
    char b[256];
    int a0 = 0, a1 = 0;
    int queued = 0;
    int remap = 0;
    int remapArgv[4];
    int *pushArgv = argv;

    if (g_bgmPolicy && g_newBgm && !g_bgmGuard) {
        if (BgmFindVmIp(&ch, &ip4)) {
            int j, n;
            act = BgmFindOverride(ch, ip4);
            remap = BgmFindPcRemap(ch, ip4);
            if (remap > 0 && argv && argc > 0 && argv[0] > 0) {
                n = argc > 4 ? 4 : argc;
                for (j = 0; j < n; j++) remapArgv[j] = argv[j];
                remapArgv[0] = remap;
                pushArgv = remapArgv;
            } else {
                remap = 0;
            }
        }
        if (g_bgmCsOk) {
            BgmQueuePush(self, argc, pushArgv, ch, ip4);
            queued = 1;
        }
    }
    if (g_bgmDebug) {
        __try {
            if (argv && argc > 0) a0 = argv[0];
            if (argv && argc > 1) a1 = argv[1];
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            a0 = a1 = 0;
        }
        wsprintfA(b, "ch=%d ip=%d act=%d argc=%d a0=%d a1=%d queued=%d remap=%d",
                  ch, ip4, act, argc, a0, a1, queued, remap);
        QLog("BGMCALL", queued, b);
    }
    if (queued) return 1;

    if (g_bgmGuard) {
        BgmCallOriginal(self, argc, argv);
        return 1;
    }
    g_bgmGuard++;
    BgmCallOriginal(self, argc, argv);
    g_bgmGuard--;
    return 1;
}

__declspec(naked) void JV_HookBgmCmd(void)
{
    __asm {
        pushfd
        pushad
        mov  eax, dword ptr [esp+24]      /* saved ecx = CGame */
        mov  edx, dword ptr [esp+40]      /* argc */
        mov  ecx, dword ptr [esp+44]      /* argv */
        push ecx
        push edx
        push eax
        call JV_OnBgmCmd
        add  esp, 12
        mov  dword ptr [esp+28], eax
        popad
        popfd
        ret  8
    }
}

static void InstallBgmHooks(void)
{
    BYTE *base = (BYTE *)g_exe;
    DWORD img = ImageSize(g_exe);
    static const BYTE sigBgm[12] = {
        0x55, 0x8B, 0xEC, 0x83, 0xEC, 0x20,
        0x53, 0x8B, 0x5D, 0x08, 0xC7, 0x45
    };
    char b[128];

    if (!g_bgmPolicy) return;
    if (!base || img < RVA_BGMCMD + 16) {
        QLog("BGMHOOK", 0, "not the game image");
        g_bgmPolicy = 0;
        return;
    }

    /* The BGM override needs the script VM to identify the current command. */
    if (!g_trVM) {
        if (RVA_VM + 16 < img && SameBytes(base + RVA_VM, sigVM, 9)) {
            g_tgVM = base + RVA_VM;
            g_trVM = MakeTramp(g_tgVM, 9);
            if (g_trVM && PatchEntryN(g_tgVM, (void *)JV_HookVM, sigVM, 9, 9)) {
                QLog("VMHOOK", 1, "script VM entry (BGM)");
            } else {
                QLog("BGMHOOK", 0, "VM hook failed");
                g_bgmPolicy = 0;
                return;
            }
        } else {
            QLog("BGMHOOK", 0, "VM signature mismatch");
            g_bgmPolicy = 0;
            return;
        }
    }

    if (!g_trBgmCmd) {
        g_tgBgmCmd = base + RVA_BGMCMD;
        if (!SameBytes(g_tgBgmCmd, sigBgm, 12)) {
            QLog("BGMHOOK", 0, "BGM signature mismatch");
            g_bgmPolicy = 0;
            return;
        }
        g_trBgmCmd = MakeTramp(g_tgBgmCmd, 6);
        if (!g_trBgmCmd ||
            !PatchEntryN(g_tgBgmCmd, (void *)JV_HookBgmCmd, sigBgm, 12, 6)) {
            QLog("BGMHOOK", 0, "BGM hook failed");
            g_bgmPolicy = 0;
            return;
        }
    }
    wsprintfA(b, "ov=%d inj=%d entry=%d vm=%p bgm=%p",
              g_bgmOvN, g_bgmInjN, g_bgmEntryN,
              (void *)g_trVM, (void *)g_trBgmCmd);
    QLog("BGMHOOK", 1, b);
}

static void Replay(const char *id, int viaChannel)
{
    char copy[ID_MAX];
    SafeCopy(copy, id, ID_MAX, ID_MAX);

    if (!g_newVoice) {
        QLog("VOICE-OFF", 0, copy);
        return;
    }
    if (viaChannel == 2) {
        /* the engine's own channel path: put the id into the channel slot and
           let PlayChannel pick it up, so the game registers "this line has a
           voice" (back log note button included) */
        void *obj = GameObj();
        char *slot;
        int ch = (g_lastCh >= 0 && g_lastCh < CHAN_MAX) ? g_lastCh : 0;

        if (!obj) {
            QLog("NATIVE-NOTHIS", 2, copy);
            return;
        }
        if (ch >= CHAN_MAX) ch = CHAN_MAX - 1;
        if (!g_trPC) { QLog("NATIVE-NOTR", 0, copy); return; }
        slot = (char *)obj + OFF_CHANID + (SIZE_T)ch * CHANID_STRIDE;
        StopPrevVoice();
        StopNativeVoice();
        lstrcpynA(slot, copy, CHANID_STRIDE);
        QLog("NATIVE-PC", ch, copy);
        SafeCopy(g_pzOrigId, copy, (int)sizeof(g_pzOrigId), (int)sizeof(g_pzOrigId));
        g_pzWanted = (LONG)GetTickCount();
        g_watchTick = (LONG)GetTickCount();
        CallPC(obj, ch);
        return;
    }

    if (viaChannel) {
        void *self = (void *)(INT_PTR)g_pvThis;
        if (!self) self = (void *)(INT_PTR)g_gameObj;
        if (!self) {
            QLog("NATIVE-NOTHIS", 0, copy);
            return;
        }
        if (!g_trPV) { QLog("NATIVE-NOTR", 0, copy); return; }
        QLog("NATIVE-PV", (int)(INT_PTR)self, copy);
        CallPV(self, copy);
        return;
    }

    if (!copy[0]) {
        QLog("REPLAY-NOID", 0, "");
        return;
    }
    /* prefer the real PS2 recording from the voice directory; the embedded
       sample is only a fallback for machines without the extracted set */
    if (g_idxN && g_voiceDir[0]) {
        int k = LookupIdx(copy);
        if (k >= 0) {
            char path[MAX_PATH];
            wsprintfA(path, "%s\\%05d.%s", g_voiceDir, k, g_voiceExt);
            if (PlayFile(path)) { QLog("REPLAY-AFS", k, copy); return; }
        }
    }
    if (g_cfgWav[0] && PlayFile(g_cfgWav)) return;
    if (!PlayEmbedded()) QLog("WAV-FAIL", 0, copy);
}

/* ---- 硬件写入断点：VEH + 给全进程线程设 DR -------------------------------- */
/* DR7 的编码：Lk = bit 2k；RWk（bit 16+4k）01=只写 11=读写；LENk=11(4字节) 在 bit 18+4k */
static DWORD BpDr7(void)
{
    DWORD dr7 = 0;
    int k;
    for (k = 0; k < g_bpCnt && k < BP_MAX; k++) {
        dr7 |= (1u << (2 * k));                      /* Lk = 1 */
        if (g_bpKind[k] == 1) continue;              /* 执行断点：RW=00 LEN=00 */
        dr7 |= (3u << (16 + 4 * k)) | (3u << (18 + 4 * k));
    }
    return dr7;
}

static LONG CALLBACK JV_OnBp(EXCEPTION_POINTERS *ep)
{
    CONTEXT *c;
    DWORD hit;
    int k;
    LONG i;
    DWORD base;

    if (!g_bpArmed || !ep || !ep->ExceptionRecord) return EXCEPTION_CONTINUE_SEARCH;
    if (ep->ExceptionRecord->ExceptionCode != EXCEPTION_SINGLE_STEP)
        return EXCEPTION_CONTINUE_SEARCH;
    c = ep->ContextRecord;
    if (!c) return EXCEPTION_CONTINUE_SEARCH;
    hit = (DWORD)c->Dr6 & 0xF;                 /* DR0..DR3 */
    if (!hit) return EXCEPTION_CONTINUE_SEARCH;
    for (k = 0; k < BP_MAX; k++)
        if (hit & (1u << k)) break;
    if (k >= BP_MAX) return EXCEPTION_CONTINUE_SEARCH;

    i = InterlockedIncrement(&g_bpN);
    base = (DWORD)(DWORD_PTR)g_exe;
    if (i <= BP_RING) g_bpEip[(i - 1) & (BP_RING - 1)] = c->Eip;
    if (g_bpKind[k] == 1) {
        /* 执行断点：EIP 就是被盯的那条指令，[esp] = 调用者的返回地址，
           [esp+4] = 第一个栈参数（对我们关心的是"百分比"）。 */
        static DWORD seenRet[16];
        static int nseen;
        DWORD ret = 0, arg0 = 0;
        int j, dup = 0;
        __try {
            ret = ((const DWORD *)(DWORD_PTR)c->Esp)[0];
            arg0 = ((const DWORD *)(DWORD_PTR)c->Esp)[1];
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            ret = 0;
            arg0 = 0;
        }
        for (j = 0; j < nseen; j++) if (seenRet[j] == ret) dup = 1;
        if (!dup && nseen < 16) {
            char b[160];
            seenRet[nseen++] = ret;
            wsprintfA(b, "hit=%X ret=%X arg0=%d (seen=%d)",
                      (unsigned)(c->Eip - base), (unsigned)(ret ? ret - base : 0),
                      (int)arg0, nseen);
            QLog("BPEXEC", (int)i, b);
        }
        c->Dr0 = g_bpAddr[0];
        c->Dr1 = g_bpAddr[1];
        c->Dr2 = g_bpAddr[2];
        c->Dr3 = g_bpAddr[3];
        c->Dr6 = 0;
        c->Dr7 = BpDr7();
        return EXCEPTION_CONTINUE_EXECUTION;
    }
    if (i <= 120) {
        /* 命中的常常是 memcpy 内部的存储指令，光看 EIP 只知道"在搬字节"。
           所以顺手把栈上落在模块代码段里的返回地址也打出来（最多 3 个），
           那就是真正的调用者。 */
        char b[200];
        char sb[80];
        const DWORD *st = (const DWORD *)(DWORD_PTR)c->Esp;
        DWORD lim = base + (g_exe ? ImageSize((HMODULE)g_exe) : 0);
        int j, n = 0;

        sb[0] = 0;
        if (g_exe && lim > base) {
            __try {
                for (j = 0; j < 32 && n < 3; j++) {
                    DWORD v = st[j];
                    if (v >= base && v < lim) {
                        char one[32];
                        wsprintfA(one, "%scaller%x", n ? "," : "", (unsigned)(v - base));
                        lstrcatA(sb, one);
                        n++;
                    }
                }
            } __except (EXCEPTION_EXECUTE_HANDLER) {
                sb[0] = 0;
            }
        }
        wsprintfA(b, "slot=%d off=%X eip=%08X rva=%X ecx=%X esi=%X edi=%X %s", k, g_bpOff[k],
                  (unsigned)c->Eip, (unsigned)(c->Eip - base),
                  (unsigned)c->Ecx, (unsigned)c->Esi, (unsigned)c->Edi, sb);
        QLog("BP", (int)i, b);
    }
    /* 关键：**在同一个 context 里把 DR 重新装好**。实测异常返回后 DR 会被清掉，
       只清 Dr6 的话第一次命中之后就再也不会触发了。 */
    /* bpchain：在"取语音时长"的 getter（RVA 0x1116 = mov eax,[ecx+2d4];ret）命中时，
       它的 esi 就是那个"把时长存到 +0x1067C/+0x10810"的对象；自动把 slot2/3 改成
       盯 esi+off1 / esi+off2，这样重启后地址变了也能自己接上。 */
    if (g_bpChainN > 0 && (DWORD)(c->Eip - base) == 0x1116u && c->Esi) {
        int k2 = g_bpCnt;
        if (k2 + g_bpChainN <= BP_MAX) {
            int j;
            for (j = 0; j < g_bpChainN && j < 2; j++) {
                g_bpAddr[k2 + j] = (DWORD_PTR)c->Esi + (DWORD_PTR)g_bpChain[j];
                if (k2 + j == 2) c->Dr2 = g_bpAddr[k2 + j];
                if (k2 + j == 3) c->Dr3 = g_bpAddr[k2 + j];
            }
            g_bpCnt = k2 + g_bpChainN;
            c->Dr7 = BpDr7();
            QLog("BP-CHAIN", g_bpCnt, "chained");
        }
    }
    c->Dr0 = g_bpAddr[0];
    c->Dr1 = g_bpAddr[1];
    c->Dr2 = g_bpAddr[2];
    c->Dr3 = g_bpAddr[3];
    c->Dr6 = 0;
    c->Dr7 = BpDr7();
    return EXCEPTION_CONTINUE_EXECUTION;
}

/* 每 ~500ms 给所有线程刷一次 DR（新开的线程也要设） */
static void BpRefresh(void)
{
    HANDLE snap;
    THREADENTRY32 te;
    DWORD pid = GetCurrentProcessId();
    DWORD me = GetCurrentThreadId();
    DWORD dr7 = BpDr7();
    int k;

    snap = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
    if (snap == INVALID_HANDLE_VALUE) return;
    te.dwSize = sizeof(te);
    if (Thread32First(snap, &te)) {
        do {
            HANDLE th;
            CONTEXT c;
            if (te.th32OwnerProcessID != pid) continue;
            if (te.th32ThreadID == me) continue;
            th = OpenThread(THREAD_GET_CONTEXT | THREAD_SET_CONTEXT | THREAD_SUSPEND_RESUME,
                            FALSE, te.th32ThreadID);
            if (!th) continue;
            SuspendThread(th);
            ZeroMemory(&c, sizeof(c));
            c.ContextFlags = CONTEXT_DEBUG_REGISTERS;
            if (GetThreadContext(th, &c)) {
                c.Dr0 = g_bpAddr[0];
                c.Dr1 = g_bpAddr[1];
                c.Dr2 = g_bpAddr[2];
                c.Dr3 = g_bpAddr[3];
                c.Dr6 = 0;
                c.Dr7 = dr7;
                SetThreadContext(th, &c);
            }
            ResumeThread(th);
            CloseHandle(th);
        } while (Thread32Next(snap, &te));
    }
    CloseHandle(snap);
}

static DWORD WINAPI Worker(LPVOID param){
    BYTE was1 = 0, was2 = 0, was3 = 0, was4 = 0;
    int voicePrev = g_newVoice ? 1 : 0;
    (void)param;

    for (;;) {
        BYTE now1, now2, now3, now4;
        int voiceNow = g_newVoice ? 1 : 0;
        FlushLog();
        FlushIfQuiet();
        if (voicePrev && !voiceNow) {
            /* switched off in 環境設定: stop only the patch-added voice;
               engine/original PC voices are left alone. */
            StopWave();
            StopPrevVoice();
            QLog("VOICEGATE", 0, "off");
        }
        voicePrev = voiceNow;
        BgmFlushStale();
        {
            static DWORD t0;
            static int started;
            DWORD nowt = GetTickCount();
            if (!t0) t0 = nowt;
            static DWORD tAll;
            if (!started && nowt - t0 > 4000) { started = 1; t0 = nowt; tAll = nowt; }
            if (started) {
                /* 只在"没在放剧本"的时候预热（标题/菜单），不会打断台词语音 */
                if (g_curFile < 0 && nowt - tAll > 9000) {
                    int gi;
                    for (gi = 0; gi < CHARA_MAX; gi++) g_charaCompOk[gi] = 0;
                    tAll = nowt;
                    t0 = nowt;
                }
                if (g_curFile < 0 && nowt - t0 > 700) {
                    /* 角色音量预热只服务于"我们自己播放时的音量补偿"，native=0 时永远用不到，
       而且它会往引擎通道槽里写东西 —— 关掉原生通道就一并不做。 */
    if (!g_safe && g_native && g_chSeed) SeedOneChara();
                    t0 = nowt;
                }
            }
            if (g_seedGrp >= 0 && nowt - (DWORD)g_seedTick > 1500) { g_seedGrp = -1; g_seedBuf = NULL; }
        }
        /* 履历 id 表：合成钩子发现"进了履历"就在这里扫一次实例（扫内存要几十毫秒，
           放在 worker 里做才不卡帧）。绑过一次就一直有效，失效了再扫。 */
        if (g_blId && g_blWantBind && !g_safe) {
            InterlockedExchange(&g_blWantBind, 0);
            BlIdBind("open");
        }
        else if (g_blObj && !BlIdCheck((DWORD_PTR)g_blObj)) {
            g_blObj = 0;
        }
        /* pz 包预热：点原生 ♪ 走 PlayVoice→LoadPack，这一局若还没加载过 pz 包
           第一次是 LOADMISS（静音）。所以第一次把 id 写进表的时候，就用那个
           真 id 让引擎先加载一遍（同一个 id 一定在包里）。 */
        if (g_native && g_pzHeat == 0 && g_pzHeatId[0]) {
            if (g_audioMgr && g_trLP) {
                InterlockedExchange(&g_pzHeat, 1);
                g_pzHeatTick = GetTickCount();
                CallLP((void *)(DWORD_PTR)g_audioMgr, g_pzHeatId);
                QLog("PZHEAT", 0, g_pzHeatId);
            } else if ((DWORD)(GetTickCount() - g_t0) > 60000) {
                InterlockedExchange(&g_pzHeat, -1);      /* 拿不到音频管理器，放弃 */
                QLog("PZHEAT", -1, "no audio mgr / no trampoline");
            }
        }
        /* 补丁语音期间一直保着两个"语音剩余毫秒"；只改这两个倒计时，
           不动 useAutoModeWait —— 原生/无语音行仍按引擎原来的等待表走。 */
        if (g_autoWait) {
            void *cg2 = GameObj();
            void *so = cg2 ? SceneObj(cg2) : NULL;
            if (so && (g_waitUntil || g_waitUntil2)) {
                DWORD noww = GetTickCount();
                LONG left1 = (LONG)(g_waitUntil - (LONG)noww);
                LONG left2 = (LONG)(g_waitUntil2 - (LONG)noww);
                __try {
                    DWORD *rem = (DWORD *)((BYTE *)so + 0x10810);
                    DWORD *len = (DWORD *)((BYTE *)so + 0x1067C);
                    if (left1 <= 0) InterlockedExchange(&g_waitUntil, 0);
                    else *len = (DWORD)left1;
                    if (left2 <= 0) InterlockedExchange(&g_waitUntil2, 0);
                    else *rem = (DWORD)left2;
                } __except (EXCEPTION_EXECUTE_HANDLER) {
                }
            }
        }
        /* 硬件写断点（调试用）：CGame 一换就重算地址，并定期刷新所有线程的 DR。
           注意：执行断点（bpexec）会占用同一组 DR 槽，两者互斥 ——
           否则这段会每轮把 bpexec 的地址改回 CGame+off。 */
        if (g_bpCnt > 0 && g_bpExecCnt == 0 && !g_safe) {
            static DWORD tBp;
            DWORD nb = GetTickCount();
            void *cg = GameObj();
            if (cg) {
                DWORD_PTR want = (DWORD_PTR)cg + (DWORD_PTR)g_bpOff[0];
                if (want != g_bpAddr[0]) {
                    int k;
                    InterlockedExchange(&g_bpArmed, 0);
                    for (k = 0; k < BP_MAX; k++)
                        g_bpAddr[k] = (k < g_bpCnt)
                                      ? (DWORD_PTR)cg + (DWORD_PTR)g_bpOff[k] : 0;
                    if (!g_bpVeh) g_bpVeh = AddVectoredExceptionHandler(1, JV_OnBp);
                    InterlockedExchange(&g_bpN, 0);
                    InterlockedExchange(&g_bpArmed, 1);
                    {
                        char b[96];
                        wsprintfA(b, "n=%d a0=%08X a1=%08X a2=%08X a3=%08X",
                                  g_bpCnt, (unsigned)g_bpAddr[0], (unsigned)g_bpAddr[1],
                                  (unsigned)g_bpAddr[2], (unsigned)g_bpAddr[3]);
                        QLog("BP-ARM", 0, b);
                    }
                }
                if (!tBp || nb - tBp >= 500) { tBp = nb; BpRefresh(); }
            }
        }
        /* 硬件**执行**断点（bpexec=）：不需要 CGame，装一次就够 */
        if (g_bpExecCnt > 0 && !g_safe) {
            static DWORD tBpE;
            DWORD nb = GetTickCount();
            if (!g_bpExecArmed && g_exe) {
                int k;
                InterlockedExchange(&g_bpArmed, 0);
                for (k = 0; k < g_bpExecCnt && k < BP_MAX; k++) {
                    g_bpAddr[k] = (DWORD_PTR)g_exe + (DWORD_PTR)g_bpExecRva[k];
                    g_bpKind[k] = 1;
                }
                g_bpCnt = g_bpExecCnt;
                if (!g_bpVeh) g_bpVeh = AddVectoredExceptionHandler(1, JV_OnBp);
                InterlockedExchange(&g_bpN, 0);
                InterlockedExchange(&g_bpArmed, 1);
                InterlockedExchange(&g_bpExecArmed, 1);
                {
                    char b[128];
                    wsprintfA(b, "n=%d a0=%08X a1=%08X a2=%08X a3=%08X",
                              g_bpExecCnt, (unsigned)g_bpAddr[0], (unsigned)g_bpAddr[1],
                              (unsigned)g_bpAddr[2], (unsigned)g_bpAddr[3]);
                    QLog("BP-ARM-EXEC", 0, b);
                }
            }
            if (!tBpE || nb - tBpE >= 500) { tBpE = nb; BpRefresh(); }
        }
        now1 = (BYTE)(GetAsyncKeyState(g_hot1) >> 15);
        now2 = (BYTE)(GetAsyncKeyState(g_hot2) >> 15);
        now3 = (BYTE)(GetAsyncKeyState(g_hot3) >> 15);
        now4 = (BYTE)(GetAsyncKeyState(g_hot4) >> 15);
        if (now1 && !was1) Replay(g_cfgId, 0);
        if (now2 && !was2) Replay(g_cfgId, g_f8mode);
        if (now3 && !was3) { StopWave(); QLog("STOP", 0, ""); }
        if (now4 && !was4) { DumpSndCfg("CFGDMP"); QLog("CFGDMP", -3, "done (F6)"); }
        if (g_cfgWatch) {
            static DWORD tW;
            DWORD nw = GetTickCount();
            if (!tW || nw - tW >= 1000) { tW = nw; CfgDiffSample(); }
        }
        PumpPlay();
        RecPlayFallback();
        PzChkScan();          /* §3.1 诊断：点 ♪ 之后这块缓冲有没有被改写 */
        PzDecTick();          /* §3.1 逆向：解码缓冲是否异步填满 */

        if (g_ourBuf && g_pzDump && g_snapN < 3) {
            DWORD el = GetTickCount() - (DWORD)g_ourTick;
            if (el >= g_snapAt[g_snapN]) {
                char sfx[16];
                wsprintfA(sfx, "_t%lu", (unsigned long)g_snapAt[g_snapN]);
                SnapshotOurBuffer(sfx);
                g_snapN++;
            }
        }
        was1 = now1;
        was2 = now2;
        was3 = now3;
        was4 = now4;
        Sleep(40);
    }
    return 0;
}

/* ------------------------------------------------------------------ */
/* configuration                                                       */
/* ------------------------------------------------------------------ */

static int TrimCmp(const char *a, const char *b)
{
    while (*a == ' ' || *a == '\t') a++;
    while (*b) {
        char ca = *a, cb = *b;
        if (ca >= 'A' && ca <= 'Z') ca = (char)(ca - 'A' + 'a');
        if (cb >= 'A' && cb <= 'Z') cb = (char)(cb - 'A' + 'a');
        if (ca != cb) return 0;
        a++;
        b++;
    }
    /* the whole key has to match: "idx=" must not be taken for "id=" */
    while (*a == ' ' || *a == '\t') a++;
    return *a == 0;
}

static char *TrimLeft(char *s)
{
    while (*s == ' ' || *s == '\t') s++;
    return s;
}

static void CopyTrimmed(char *dst, int cap, const char *src)
{
    int n;
    while (*src == ' ' || *src == '\t') src++;
    n = (int)lstrlenA(src);
    while (n > 0) {
        char c = src[n - 1];
        if (c == ' ' || c == '\t' || c == '\r' || c == '\n') n--;
        else break;
    }
    if (n > cap - 1) n = cap - 1;
    memcpy(dst, src, (size_t)n);
    dst[n] = 0;
}

static void ParseSequence(const char *s)
{
    g_seqN = 0;
    g_seqI = 0;
    while (*s && g_seqN < 64) {
        char tmp[ID_MAX];
        int n = 0;
        while (*s == ' ' || *s == '\t' || *s == ',') s++;
        while (*s && *s != ',' && *s != ' ' && *s != '\t' && *s != '\r' && *s != '\n') {
            if (n < ID_MAX - 1) tmp[n++] = *s;
            s++;
        }
        tmp[n] = 0;
        if (n) {
            int i;
            int dup = 0;
            for (i = 0; i < g_seqN; i++)
                if (lstrcmpiA(g_seq[i], tmp) == 0) dup = 1;
            if (!dup) lstrcpynA(g_seq[g_seqN++], tmp, ID_MAX);
        }
    }
}

static void ResolveRel(char *p, int cap)
{
    char full[MAX_PATH];

    if (!p[0]) return;
    if (p[0] == '\\' || (p[0] && p[1] == ':')) return;
    lstrcpynA(full, g_dllDir, MAX_PATH - 2);
    lstrcatA(full, "\\");
    if ((int)(lstrlenA(full) + lstrlenA(p)) >= cap - 2) return;
    lstrcatA(full, p);
    lstrcpynA(p, full, cap);
}

static void ReadConfig(void)
{
    HANDLE h;
    DWORD size = 0, got = 0;
    char *data;

    h = CreateFileA(g_iniPath, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                    NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return;

    size = GetFileSize(h, NULL);
    if (size == 0 || size == INVALID_FILE_SIZE || size > 65536) {
        CloseHandle(h);
        return;
    }
    data = (char *)HeapAlloc(GetProcessHeap(), 0, size + 1);
    if (!data) {
        CloseHandle(h);
        return;
    }
    if (ReadFile(h, data, size, &got, NULL)) {
        char *line, *next;
        data[got] = 0;
        line = data;
        while (line && *line) {
            char key[64], val[512];
            char *eq;
            next = line;
            while (*next && *next != '\r' && *next != '\n') next++;
            if (*next) { *next = 0; next++; }
            if (*next == '\n') next++;

            line = TrimLeft(line);
            if (*line == ';' || *line == '#' || *line == '[') { line = next; continue; }
            eq = line;
            while (*eq && *eq != '=') eq++;
            if (*eq != '=') { line = next; continue; }
            {
                int n = (int)(eq - line);
                while (n > 0 && (line[n - 1] == ' ' || line[n - 1] == '\t')) n--;
                if (n > (int)sizeof(key) - 1) n = (int)sizeof(key) - 1;
                memcpy(key, line, (size_t)n);
                key[n] = 0;
            }
            CopyTrimmed(val, (int)sizeof(val), eq + 1);

            if (TrimCmp(key, "id"))             SafeCopy(g_cfgId, val, ID_MAX, ID_MAX);
            else if (TrimCmp(key, "wav"))        SafeCopy(g_cfgWav, val, MAX_PATH, MAX_PATH);
            else if (TrimCmp(key, "map"))        SafeCopy(g_mapPath, val, MAX_PATH, MAX_PATH);
            else if (TrimCmp(key, "idx"))        SafeCopy(g_idxPath, val, MAX_PATH, MAX_PATH);
            else if (TrimCmp(key, "voicedir"))   SafeCopy(g_voiceDir, val, MAX_PATH, MAX_PATH);
            else if (TrimCmp(key, "voiceext"))   SafeCopy(g_voiceExt, val, 16, 16);
            else if (TrimCmp(key, "pak"))        SafeCopy(g_pakPath, val, MAX_PATH, MAX_PATH);
    else if (TrimCmp(key, "oggplay"))    g_oggPlay = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "flacplay"))   g_flacPlay = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "autovoice"))  g_autoVoice = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "hooks"))      g_hooks = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "probe"))      g_probe = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "safe"))       { g_safe = (int)strtol(val, NULL, 0); if (g_safe) g_native = 0; }
    else if (TrimCmp(key, "dshook"))     g_dshook = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "stopnative")) g_stopNative = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "hookpv"))     g_hookPV = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "hooklp"))     g_hookLP = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "hookpc"))     g_hookPC = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "vcprobe"))    g_vcprobe = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "recprobe"))   g_recProbe = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "vmhook"))     g_vmHook = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "bgm"))        g_bgmPolicy = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "bgmdebug"))   g_bgmDebug = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "bgmconflict")) g_bgmConflictPs = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "newbgm"))     g_newBgm = (LONG)strtol(val, NULL, 0);
    else if (TrimCmp(key, "newvoice"))   g_newVoice = (LONG)strtol(val, NULL, 0);
    else if (TrimCmp(key, "bgm_override")) SafeCopy(g_bgmOverridePath, val, MAX_PATH, MAX_PATH);
    else if (TrimCmp(key, "bgm_inject"))   SafeCopy(g_bgmInjectPath, val, MAX_PATH, MAX_PATH);
    else if (TrimCmp(key, "bgm_entry"))    SafeCopy(g_bgmEntryPath, val, MAX_PATH, MAX_PATH);
    else if (TrimCmp(key, "bgm_pcremap"))  SafeCopy(g_bgmPcRemapPath, val, MAX_PATH, MAX_PATH);
    else if (TrimCmp(key, "bgm_chapters")) SafeCopy(g_bgmChapterPath, val, MAX_PATH, MAX_PATH);
    else if (TrimCmp(key, "bgm_line"))     SafeCopy(g_bgmLinePath, val, MAX_PATH, MAX_PATH);
    /* (章, IP) 查表观察：ipvoice=1 时读 ipmap= 指定的文件（默认 JPVoice.ipmap） */
    else if (TrimCmp(key, "ipvoice"))    g_ipVoice = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "ipmap"))      SafeCopy(g_ipMapPath, val, MAX_PATH, MAX_PATH);
    else if (TrimCmp(key, "recs"))       SafeCopy(g_recsPath, val, MAX_PATH, MAX_PATH);
    else if (TrimCmp(key, "recvoice"))   SafeCopy(g_recVoicePath, val, MAX_PATH, MAX_PATH);
    else if (TrimCmp(key, "recplay"))    g_recPlay = (int)strtol(val, NULL, 0);
    /* 履历（追憶）界面里回放补丁语音：滚轮每滚一格，播刚滚出来的那一句 */
    else if (TrimCmp(key, "blplay"))     g_blPlay = (int)strtol(val, NULL, 0);
    /* 履历里的 ♪ 按钮：点它就重放那一句（画法是往合成文本行首插一个 ♪） */
    else if (TrimCmp(key, "blbtn"))      g_blBtn = (int)strtol(val, NULL, 0);
    /* 履历的 voice id 表：把 pzNNNNNN 写成引擎认的 id（原生 ♪ / 原生播放） */
    else if (TrimCmp(key, "blid"))       g_blId = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "cfgwatch"))   g_cfgWatch = (int)strtol(val, NULL, 0);
    /* pvself=1（默认）：引擎侧要求播 pz*（履历里点 ♪）时改成我们自己 waveOut 播；
       native=1 时不用管它 */
    else if (TrimCmp(key, "pvself"))     g_pvSelf = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "vstop"))      g_vstop = (int)strtol(val, NULL, 0);
    /* chseed=1：用"静默预热"去测角色音量分量（默认 0，见 g_chSeed 注释） */
    else if (TrimCmp(key, "chseed"))     g_chSeed = (int)strtol(val, NULL, 0);
    /* arm=1：原生播放时补上"引擎 arm 语音"的那两笔记账（实验开关，见文件头注释） */
    else if (TrimCmp(key, "arm"))        g_armVoice = (int)strtol(val, NULL, 0);
    /* autowait=1（默认）：把引擎的"语音剩余毫秒"顶上我们的语音时长，
       让「自動字幕送り」也等补丁语音；设 0 回到旧行为 */
    else if (TrimCmp(key, "autowait"))   g_autoWait = (int)strtol(val, NULL, 0);
    /* speedwait1..5：自動送り速度 最低..最高 五档，语音放完后再等多少毫秒 */
    else if (TrimCmp(key, "speedwait1")) { int v=(int)strtol(val,NULL,0); if(v>=0&&v<=60000) g_speedWait[0]=v; }
    else if (TrimCmp(key, "speedwait2")) { int v=(int)strtol(val,NULL,0); if(v>=0&&v<=60000) g_speedWait[1]=v; }
    else if (TrimCmp(key, "speedwait3")) { int v=(int)strtol(val,NULL,0); if(v>=0&&v<=60000) g_speedWait[2]=v; }
    else if (TrimCmp(key, "speedwait4")) { int v=(int)strtol(val,NULL,0); if(v>=0&&v<=60000) g_speedWait[3]=v; }
    else if (TrimCmp(key, "speedwait5")) { int v=(int)strtol(val,NULL,0); if(v>=0&&v<=60000) g_speedWait[4]=v; }
    /* bpchain=0x1067C,0x10810：抓到"取时长"那一枪的 esi 之后，接续盯 esi+这两个偏移 */
    else if (TrimCmp(key, "bpchain")) {
        const char *q = val;
        g_bpChainN = 0;
        while (*q && g_bpChainN < 2) {
            g_bpChain[g_bpChainN++] = (int)strtol(q, NULL, 0);
            while (*q && *q != ',') q++;
            if (*q == ',') q++;
        }
    }
    /* bpoff=0x6ED8,0x76E4：在 CGame+off 上挂硬件写断点（最多 4 个，调试用） */
    else if (TrimCmp(key, "bpoff")) {        const char *q = val;
        g_bpCnt = 0;
        while (*q && g_bpCnt < BP_MAX) {
            g_bpOff[g_bpCnt++] = (int)strtol(q, NULL, 0);
            while (*q && *q != ',') q++;
            if (*q == ',') q++;
        }
    }
    /* bpexec=0xF99C0[,0x2F100]：在 exe+RVA 上挂**执行**硬件断点，命中时记
       调用者的返回地址和第一个栈参数（调试用，默认关） */
    else if (TrimCmp(key, "bpexec")) {
        const char *q = val;
        g_bpExecCnt = 0;
        while (*q && g_bpExecCnt < BP_MAX) {
            g_bpExecRva[g_bpExecCnt++] = (DWORD)strtol(q, NULL, 0);
            while (*q && *q != ',') q++;
            if (*q == ',') q++;
        }
    }
            else if (TrimCmp(key, "glyphs"))     g_glyphFrames = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "loose"))      g_loose = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "minlen"))     g_minLen = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "window"))     g_window = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "hotkey2"))    g_hot2 = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "hotkey3"))    g_hot3 = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "hotkey4"))    g_hot4 = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "hotkey"))     g_hot1 = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "verbose"))    g_verbose = (int)strtol(val, NULL, 0);
    else if (TrimCmp(key, "unmatched"))  g_unmatched = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "blprobe"))    g_blProbe = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "subst"))      g_subst = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "native"))     g_native = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "btrace"))     g_btrace = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "f8mode"))     g_f8mode = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "pzvol"))      g_pzVolIni = (LONG)strtol(val, NULL, 0);
            else if (TrimCmp(key, "mixdump"))    g_mixDump = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "pzdump"))     g_pzDump = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "oggfix"))     g_oggFix = (int)strtol(val, NULL, 0);
            else if (TrimCmp(key, "chara"))      SafeCopy(g_charaPath, val, MAX_PATH, MAX_PATH);
            else if (TrimCmp(key, "sequence"))   ParseSequence(val);

            line = next;
        }
    }
    HeapFree(GetProcessHeap(), 0, data);
    CloseHandle(h);

    /* relative paths are resolved against the DLL directory */
    ResolveRel(g_cfgWav, MAX_PATH);
    ResolveRel(g_mapPath, MAX_PATH);
    ResolveRel(g_idxPath, MAX_PATH);
    ResolveRel(g_voiceDir, MAX_PATH);
    ResolveRel(g_pakPath, MAX_PATH);
    if (!g_ipMapPath[0]) lstrcpynA(g_ipMapPath, "JPVoice.ipmap", MAX_PATH);
    ResolveRel(g_ipMapPath, MAX_PATH);
    /* B 方案的两张表：剧本整句表 / (章,条号)→语音 */
    if (!g_recsPath[0]) lstrcpynA(g_recsPath, "JPVoice.recs", MAX_PATH);
    ResolveRel(g_recsPath, MAX_PATH);
    if (!g_recVoicePath[0]) lstrcpynA(g_recVoicePath, "JPVoice.recvoice", MAX_PATH);
    ResolveRel(g_recVoicePath, MAX_PATH);

    if (!g_bgmOverridePath[0])
        lstrcpynA(g_bgmOverridePath, "_analysis\\bgm_runtime_override.tsv", MAX_PATH);
    if (!g_bgmInjectPath[0])
        lstrcpynA(g_bgmInjectPath, "_analysis\\bgm_runtime_inject.tsv", MAX_PATH);
    if (!g_bgmEntryPath[0])
        lstrcpynA(g_bgmEntryPath, "_analysis\\bgm_runtime_entry.tsv", MAX_PATH);
    if (!g_bgmPcRemapPath[0])
        lstrcpynA(g_bgmPcRemapPath, "_analysis\\bgm_runtime_pc_remap.tsv", MAX_PATH);
    if (!g_bgmChapterPath[0])
        lstrcpynA(g_bgmChapterPath, "_analysis\\bgm_runtime_chapters.tsv", MAX_PATH);
    if (!g_bgmLinePath[0])
        lstrcpynA(g_bgmLinePath, "_analysis\\bgm_runtime_linepolicy.tsv", MAX_PATH);
    ResolveRel(g_bgmOverridePath, MAX_PATH);
    ResolveRel(g_bgmInjectPath, MAX_PATH);
    ResolveRel(g_bgmEntryPath, MAX_PATH);
    ResolveRel(g_bgmPcRemapPath, MAX_PATH);
    ResolveRel(g_bgmChapterPath, MAX_PATH);
    ResolveRel(g_bgmLinePath, MAX_PATH);

    /* 履历探针：整局都不发声，只把每行怎么画的记下来 */
    if (g_blProbe) g_forcedDry = 1;
}

/* ------------------------------------------------------------------ */
/* 環境設定 overlay: two clickable rose icons                          */
/*                                                                     */
/* They sit in the title-menu settings screen, right of the 音楽 / 音声 */
/* labels.  Each icon is a layered per-pixel-alpha window owned by     */
/* the game window: it stays above the game even when the game is not  */
/* the active window, while other windows can cover it normally.  A    */
/* small hidden host window owns the poll timer.  The screen is        */
/* detected from CGame: mode 0x0C (= settings) and page +0x219C == 1.   */
/* The rose is red when enabled, white when off.  Moving the mouse into */
/* it shows grey; a click immediately shows the new red/white state     */
/* until the mouse leaves and enters again.                             */
/* ------------------------------------------------------------------ */
#define UI_OVERLAY_CLASS "JPVoiceSettingsOverlay"
#define UI_BASE_W        800
#define UI_BASE_H        600
#define UI_CIR_BGM_X     165
#define UI_CIR_BGM_Y     209
#define UI_CIR_VOICE_X   165
#define UI_CIR_VOICE_Y   270
#define UI_CIR_BASE_SIZE 20

typedef struct {
    HWND hwnd;
    HDC hdc;
    HBITMAP hbm;
    HGDIOBJ oldbmp;
    void *bits;
    int size;
    int state;
    int shown;
    int dirty;
    int lastX, lastY;
    int hover;
    int inside;
    volatile LONG *flag;
} UI_CIRCLE;

static UI_CIRCLE g_uiBgm, g_uiVoice;
static HWND g_uiHost;

static int UiSettingsOpen(void)
{
    BYTE *base;
    void *cg;
    int open = 0;

    if (!g_exe) return 0;
    base = (BYTE *)g_exe;
    if (ImageSize(g_exe) <= 0x1AE554 + 4) return 0;
    cg = *(void **)(base + 0x1AE554);
    if (!cg) return 0;
    __try {
        if (*(void **)cg == (void *)(base + 0x168CF0) &&
            *(int *)((BYTE *)cg + 0x270) == 0x0C)
            open = *(BYTE *)((BYTE *)cg + 0x219C) == 1;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        open = 0;
    }
    return open;
}

static int UiIniKeyEq(const BYTE *s, int len, const char *key)
{
    int i;
    int klen = lstrlenA(key);

    while (len > 0) {
        BYTE c = s[len - 1];
        if (c == ' ' || c == '\t') len--;
        else break;
    }
    if (len != klen) return 0;
    for (i = 0; i < len; i++) {
        char a = (char)s[i];
        char b = key[i];
        if (a >= 'A' && a <= 'Z') a = (char)(a - 'A' + 'a');
        if (b >= 'A' && b <= 'Z') b = (char)(b - 'A' + 'a');
        if (a != b) return 0;
    }
    return 1;
}

/* Persist one UI toggle by replacing the single value digit in JPVoice.ini.
   The file is UTF-8 (with Chinese comments), so rewrite only that digit and
   preserve every other byte/line ending.  Missing/empty keys are appended. */
static void UiSaveToggle(const char *key, int value)
{
    HANDLE h;
    DWORD size = 0, got = 0, wrote = 0, pos;
    BYTE *buf = NULL;
    LONG found = -1;
    int needAppend = 0;
    char digit, line[64];
    int n;

    if (!g_iniPath[0] || !key) return;
    h = CreateFileA(g_iniPath, GENERIC_READ | GENERIC_WRITE,
                    FILE_SHARE_READ | FILE_SHARE_WRITE, NULL,
                    OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) {
        QLog("UISAVE-FAIL", 0, key);
        return;
    }
    size = GetFileSize(h, NULL);
    if (size == INVALID_FILE_SIZE || size > 1024u * 1024u) {
        CloseHandle(h);
        return;
    }
    buf = (BYTE *)HeapAlloc(GetProcessHeap(), 0, (size_t)size + 2);
    if (!buf) { CloseHandle(h); return; }
    if (size > 0 && (!ReadFile(h, buf, size, &got, NULL) || got != size)) {
        HeapFree(GetProcessHeap(), 0, buf);
        CloseHandle(h);
        return;
    }
    buf[size] = 0;
    pos = 0;
    while (pos < size) {
        DWORD lineStart = pos;
        DWORD lineEnd;
        DWORD i;
        long eq = -1;

        while (lineStart < size && (buf[lineStart] == ' ' || buf[lineStart] == '\t'))
            lineStart++;
        lineEnd = lineStart;
        while (lineEnd < size && buf[lineEnd] != '\r' && buf[lineEnd] != '\n')
            lineEnd++;
        for (i = lineStart; i < lineEnd; i++) {
            if (buf[i] == '=') { eq = (long)i; break; }
        }
        if (eq >= 0 && UiIniKeyEq(buf + lineStart, (int)(eq - (long)lineStart), key)) {
            DWORD v = (DWORD)eq + 1;
            while (v < lineEnd && (buf[v] == ' ' || buf[v] == '\t')) v++;
            if (v < lineEnd) {
                found = (LONG)v;
                needAppend = 0;
            } else {
                found = -1;
                needAppend = 1;
            }
        }
        pos = lineEnd;
        if (pos < size && buf[pos] == '\r') pos++;
        if (pos < size && buf[pos] == '\n') pos++;
    }
    if (found >= 0 && !needAppend) {
        digit = value ? '1' : '0';
        SetFilePointer(h, found, NULL, FILE_BEGIN);
        if (!WriteFile(h, &digit, 1, &wrote, NULL) || wrote != 1)
            QLog("UISAVE-FAIL", 1, key);
        else
            QLog("UISAVE", value, key);
    } else {
        n = wsprintfA(line, "%s=%d\n", key, value ? 1 : 0);
        SetFilePointer(h, 0, NULL, FILE_END);
        if (size > 0 && buf[size - 1] != '\n' && buf[size - 1] != '\r')
            WriteFile(h, "\n", 1, &wrote, NULL);
        if (!WriteFile(h, line, (DWORD)n, &wrote, NULL) || wrote != (DWORD)n)
            QLog("UISAVE-FAIL", 2, key);
        else
            QLog("UISAVE", value, key);
    }
    HeapFree(GetProcessHeap(), 0, buf);
    CloseHandle(h);
}

static void UiRenderRose(BYTE *bits, int size, int visual)
{
    const unsigned char *src = (visual == 2) ? g_roseGrayRGBA :
                               (visual == 1 ? g_roseRedRGBA : g_roseWhiteRGBA);
    int dh, dw, ox, oy, x, y;

    memset(bits, 0, (size_t)size * (size_t)size * 4);
    dh = (int)(size * 0.95 + 0.5);
    if (dh < 4) dh = 4;
    if (dh > size) dh = size;
    dw = (dh * ROSE_IMG_W + ROSE_IMG_H / 2) / ROSE_IMG_H;
    if (dw < 4) dw = 4;
    if (dw > size) dw = size;
    ox = (size - dw) / 2;
    oy = (size - dh) / 2;

    for (y = 0; y < dh; y++) {
        double sy = ((double)y + 0.5) * (double)ROSE_IMG_H / (double)dh - 0.5;
        int y0 = (int)floor(sy);
        int y1 = y0 + 1;
        double fy = sy - (double)y0;

        if (y0 < 0) { y0 = 0; y1 = 0; fy = 0.0; }
        if (y1 >= ROSE_IMG_H) y1 = ROSE_IMG_H - 1;
        if (y0 >= ROSE_IMG_H) { y0 = ROSE_IMG_H - 1; y1 = y0; }

        for (x = 0; x < dw; x++) {
            double sx = ((double)x + 0.5) * (double)ROSE_IMG_W / (double)dw - 0.5;
            int x0 = (int)floor(sx);
            int x1 = x0 + 1;
            double fx = sx - (double)x0;
            const unsigned char *p00, *p10, *p01, *p11;
            double w00, w10, w01, w11, r, g, b, a;
            BYTE *dst;

            if (x0 < 0) { x0 = 0; x1 = 0; fx = 0.0; }
            if (x1 >= ROSE_IMG_W) x1 = ROSE_IMG_W - 1;
            if (x0 >= ROSE_IMG_W) { x0 = ROSE_IMG_W - 1; x1 = x0; }

            p00 = src + ((size_t)y0 * ROSE_IMG_W + (size_t)x0) * 4;
            p10 = src + ((size_t)y0 * ROSE_IMG_W + (size_t)x1) * 4;
            p01 = src + ((size_t)y1 * ROSE_IMG_W + (size_t)x0) * 4;
            p11 = src + ((size_t)y1 * ROSE_IMG_W + (size_t)x1) * 4;
            w00 = (1.0 - fx) * (1.0 - fy);
            w10 = fx * (1.0 - fy);
            w01 = (1.0 - fx) * fy;
            w11 = fx * fy;
            r = p00[0] * w00 + p10[0] * w10 + p01[0] * w01 + p11[0] * w11;
            g = p00[1] * w00 + p10[1] * w10 + p01[1] * w01 + p11[1] * w11;
            b = p00[2] * w00 + p10[2] * w10 + p01[2] * w01 + p11[2] * w11;
            a = p00[3] * w00 + p10[3] * w10 + p01[3] * w01 + p11[3] * w11;

            dst = bits + ((size_t)(oy + y) * (size_t)size + (size_t)(ox + x)) * 4;
            dst[0] = (BYTE)(b + 0.5);
            dst[1] = (BYTE)(g + 0.5);
            dst[2] = (BYTE)(r + 0.5);
            dst[3] = (BYTE)(a + 0.5);
        }
    }
}

static int UiMakeBitmap(UI_CIRCLE *c, int size, int visual)
{
    BITMAPINFO bi;
    HBITMAP hbm;
    void *bits;

    if (!c || !c->hdc) return 0;
    if (size < 8) size = 8;
    if (size > 80) size = 80;
    memset(&bi, 0, sizeof(bi));
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth = size;
    bi.bmiHeader.biHeight = -size;
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 32;
    bi.bmiHeader.biCompression = BI_RGB;
    bits = NULL;
    hbm = CreateDIBSection(c->hdc, &bi, DIB_RGB_COLORS, &bits, NULL, 0);
    if (!hbm || !bits) {
        if (hbm) DeleteObject(hbm);
        return 0;
    }
    UiRenderRose((BYTE *)bits, size, visual);
    if (c->hbm) {
        SelectObject(c->hdc, c->oldbmp);
        DeleteObject(c->hbm);
    }
    c->hbm = hbm;
    c->oldbmp = SelectObject(c->hdc, hbm);
    c->bits = bits;
    c->size = size;
    c->state = visual;
    c->dirty = 1;
    return 1;
}

static void UiUpdateCircle(UI_CIRCLE *c, int cx, int cy, int size, int visible)
{
    int visual, x, y;
    POINT dst, src;
    SIZE sz;
    BLENDFUNCTION bf;
    HDC screen;

    if (!c) return;
    if (c->hwnd && !IsWindow(c->hwnd)) {
        c->hwnd = NULL;
        c->shown = 0;
    }
    if (!c->hwnd) return;
    if (!visible) {
        if (c->shown) {
            ShowWindow(c->hwnd, SW_HIDE);
            c->shown = 0;
        }
        return;
    }
    visual = c->hover ? 2 : ((c->flag && *c->flag) ? 1 : 0);
    if (c->size != size || c->state != visual || !c->hbm) {
        if (!UiMakeBitmap(c, size, visual)) return;
    }
    x = cx - size / 2;
    y = cy - size / 2;
    if (!c->shown || c->lastX != x || c->lastY != y || c->dirty) {
        dst.x = x; dst.y = y; src.x = 0; src.y = 0;
        sz.cx = size; sz.cy = size;
        bf.BlendOp = AC_SRC_OVER;
        bf.BlendFlags = 0;
        bf.SourceConstantAlpha = 255;
        bf.AlphaFormat = AC_SRC_ALPHA;
        screen = GetDC(NULL);
        if (screen) {
            BOOL ok = UpdateLayeredWindow(c->hwnd, screen, &dst, &sz,
                                          c->hdc, &src, 0, &bf, ULW_ALPHA);
            ReleaseDC(NULL, screen);
            if (ok) {
                c->lastX = x;
                c->lastY = y;
                c->dirty = 0;
            }
        }
        if (!c->shown) {
            ShowWindow(c->hwnd, SW_SHOWNOACTIVATE);
            c->shown = 1;
        }
    }
}

static HWND UiCreateCircle(HWND owner)
{
    return CreateWindowExA(WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
                           UI_OVERLAY_CLASS, "", WS_POPUP, 0, 0, 20, 20,
                           owner, NULL, g_inst, NULL);
}

static void UiReviveCircle(UI_CIRCLE *c, HWND owner)
{
    if (!c) return;
    if (c->hwnd && IsWindow(c->hwnd)) return;
    c->hwnd = UiCreateCircle(owner);
    if (!c->hwnd) return;
    c->shown = 0;
    c->dirty = 1;
    c->state = -1;
    c->size = 0;
    c->lastX = -1;
    c->lastY = -1;
    c->hover = 0;
    c->inside = 0;
}

static int UiCursorIn(int cx, int cy, int size)
{
    POINT pt;
    int x0, y0;

    if (!GetCursorPos(&pt)) return 0;
    x0 = cx - size / 2;
    y0 = cy - size / 2;
    return pt.x >= x0 && pt.x < x0 + size &&
           pt.y >= y0 && pt.y < y0 + size;
}

static void UiTick(void)
{
    HWND game;
    RECT rc;
    POINT org;
    DWORD gpid = 0;
    int cw, ch, size, bgmCx, bgmCy, voiceCx, voiceCy, visible = 0;
    int nowInside;
    double sx, sy, s;

    game = FindWindowA("Baranokinibaranohanasaku_reclass", NULL);
    if (game) GetWindowThreadProcessId(game, &gpid);
    if (game && (gpid != GetCurrentProcessId() || !IsWindow(game)))
        game = NULL;

    if (game) {
        UiReviveCircle(&g_uiBgm, game);
        UiReviveCircle(&g_uiVoice, game);
        if (UiSettingsOpen() && !IsIconic(game) && IsWindowVisible(game)) {
            if (GetClientRect(game, &rc)) {
                cw = rc.right - rc.left;
                ch = rc.bottom - rc.top;
                org.x = 0; org.y = 0;
                if (cw >= 320 && ch >= 240 && ClientToScreen(game, &org)) {
                    sx = (double)cw / (double)UI_BASE_W;
                    sy = (double)ch / (double)UI_BASE_H;
                    s = sx < sy ? sx : sy;
                    size = (int)(UI_CIR_BASE_SIZE * s + 0.5);
                    if (size < 12) size = 12;
                    if (size > 80) size = 80;
                    bgmCx = (int)((double)org.x + UI_CIR_BGM_X * sx + 0.5);
                    bgmCy = (int)((double)org.y + UI_CIR_BGM_Y * sy + 0.5);
                    voiceCx = (int)((double)org.x + UI_CIR_VOICE_X * sx + 0.5);
                    voiceCy = (int)((double)org.y + UI_CIR_VOICE_Y * sy + 0.5);
                    nowInside = UiCursorIn(bgmCx, bgmCy, size);
                    if (nowInside) {
                        if (!g_uiBgm.inside) g_uiBgm.hover = 1;
                    } else {
                        g_uiBgm.hover = 0;
                    }
                    g_uiBgm.inside = nowInside;
                    nowInside = UiCursorIn(voiceCx, voiceCy, size);
                    if (nowInside) {
                        if (!g_uiVoice.inside) g_uiVoice.hover = 1;
                    } else {
                        g_uiVoice.hover = 0;
                    }
                    g_uiVoice.inside = nowInside;
                    visible = 1;
                    UiUpdateCircle(&g_uiBgm, bgmCx, bgmCy, size, 1);
                    UiUpdateCircle(&g_uiVoice, voiceCx, voiceCy, size, 1);
                }
            }
        }
    }
    if (!visible) {
        g_uiBgm.hover = 0;
        g_uiBgm.inside = 0;
        g_uiVoice.hover = 0;
        g_uiVoice.inside = 0;
        UiUpdateCircle(&g_uiBgm, 0, 0, 0, 0);
        UiUpdateCircle(&g_uiVoice, 0, 0, 0, 0);
    }
}

static void UiToggle(UI_CIRCLE *c)
{
    LONG nv;
    const char *key;

    if (c == &g_uiBgm) {
        nv = g_newBgm ? 0 : 1;
        InterlockedExchange(&g_newBgm, nv);
        if (!nv) BgmQueueDrop();
        key = "newbgm";
        QLog("UIBGM", (int)nv, "toggle");
    } else {
        nv = g_newVoice ? 0 : 1;
        InterlockedExchange(&g_newVoice, nv);
        key = "newvoice";
        QLog("UIVOICE", (int)nv, "toggle");
    }
    c->hover = 0;
    c->inside = 1;
    c->dirty = 1;
    UiTick();
    UiSaveToggle(key, (int)nv);
}

static LRESULT CALLBACK UiWndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    (void)lp;
    switch (msg) {
    case WM_TIMER:
        if (wp == 1) UiTick();
        return 0;
    case WM_MOUSEACTIVATE:
        return MA_NOACTIVATE;
    case WM_SETCURSOR:
        SetCursor(LoadCursor(NULL, IDC_HAND));
        return TRUE;
    case WM_LBUTTONDOWN:
        if (hwnd == g_uiBgm.hwnd) UiToggle(&g_uiBgm);
        else if (hwnd == g_uiVoice.hwnd) UiToggle(&g_uiVoice);
        return 0;
    case WM_DESTROY:
        if (hwnd == g_uiHost) PostQuitMessage(0);
        return 0;
    default:
        break;
    }
    return DefWindowProcA(hwnd, msg, wp, lp);
}

static DWORD WINAPI UiThread(LPVOID param)
{
    WNDCLASSEXA wc;
    HINSTANCE hi = g_inst ? g_inst : GetModuleHandleA(NULL);
    MSG msg;

    (void)param;
    ZeroMemory(&wc, sizeof(wc));
    wc.cbSize = sizeof(wc);
    wc.lpfnWndProc = UiWndProc;
    wc.hInstance = hi;
    wc.lpszClassName = UI_OVERLAY_CLASS;
    RegisterClassExA(&wc);

    /* Invisible host for the poll timer; the rose windows are created in
       UiTick and owned by the game window so they survive with the game. */
    g_uiHost = CreateWindowExA(WS_EX_TOOLWINDOW, UI_OVERLAY_CLASS, "", WS_POPUP,
                               0, 0, 0, 0, NULL, NULL, hi, NULL);
    g_uiBgm.flag = &g_newBgm;
    g_uiVoice.flag = &g_newVoice;
    g_uiBgm.hdc = CreateCompatibleDC(NULL);
    g_uiVoice.hdc = CreateCompatibleDC(NULL);
    if (!g_uiHost || !g_uiBgm.hdc || !g_uiVoice.hdc) {
        if (g_uiHost) DestroyWindow(g_uiHost);
        if (g_uiBgm.hdc) DeleteDC(g_uiBgm.hdc);
        if (g_uiVoice.hdc) DeleteDC(g_uiVoice.hdc);
        return 0;
    }
    SetTimer(g_uiHost, 1, 33, NULL);
    QLog("UIINIT", 0, "settings overlay");
    UiTick();
    while (GetMessageA(&msg, NULL, 0, 0) > 0) {
        TranslateMessage(&msg);
        DispatchMessageA(&msg);
    }
    return 0;
}

/* ------------------------------------------------------------------ */
/* init                                                                */
/* ------------------------------------------------------------------ */

static void BuildPaths(void)
{
    char self[MAX_PATH];
    char *p;
    DWORD n = GetTempPathA(MAX_PATH, g_logPath);
    if (n == 0 || n >= MAX_PATH - 20) lstrcpynA(g_logPath, ".", MAX_PATH);
    lstrcatA(g_logPath, "JPVoice.log");

    g_iniPath[0] = 0;
    g_dllDir[0] = 0;
    self[0] = 0;
    if (GetModuleFileNameA(g_inst, self, MAX_PATH)) {
        p = self;
        while (*p) p++;
        while (p > self && p[-1] != '\\' && p[-1] != '/') p--;
        *p = 0;
        lstrcpynA(g_dllDir, self, MAX_PATH);
        lstrcpynA(g_iniPath, self, MAX_PATH - 16);
        lstrcatA(g_iniPath, "JPVoice.ini");
    }
    if (!g_mapPath[0]) lstrcpynA(g_mapPath, "JPVoice.map", MAX_PATH);
    if (!g_idxPath[0]) lstrcpynA(g_idxPath, "JPVoice.idx", MAX_PATH);
    if (!g_voiceDir[0]) lstrcpynA(g_voiceDir, "_analysis\\ps2_voices", MAX_PATH);
    if (!g_pakPath[0]) lstrcpynA(g_pakPath, "voices.pak", MAX_PATH);
}

static DWORD ImageSize(HMODULE m)
{
    BYTE *b = (BYTE *)m;
    IMAGE_DOS_HEADER *dos;
    IMAGE_NT_HEADERS *nt;

    if (!b) return 0;
    dos = (IMAGE_DOS_HEADER *)b;
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) return 0;
    if (dos->e_lfanew <= 0 || dos->e_lfanew > 0x1000) return 0;
    nt = (IMAGE_NT_HEADERS *)(b + dos->e_lfanew);
    if (nt->Signature != IMAGE_NT_SIGNATURE) return 0;
    return nt->OptionalHeader.SizeOfImage;
}

/* ------------------------------------------------------------------ */
/* probe: who calls waveOutWrite (the engine's real audio path)        */
/* ------------------------------------------------------------------ */

typedef UINT (WINAPI *PFN_WOW)(HWAVEOUT, LPWAVEHDR, UINT);
typedef USHORT (WINAPI *PFN_BT)(ULONG, ULONG, PVOID *, PULONG);
static PFN_WOW g_wowReal;
static PFN_BT  g_bt;
static int     g_probeN;

static UINT WINAPI ProbeWOW(HWAVEOUT h, LPWAVEHDR hdr, UINT sz)
{
    if (g_probe && g_bt && g_probeN < 600) {
        void *fr[20];
        USHORT n = g_bt(2, 20, fr, NULL), i;
        char buf[400];
        int len = 0, k = 0;

        buf[0] = 0;
        g_probeN++;
        for (i = 0; i < n && len < 330; i++) {
            DWORD_PTR a = (DWORD_PTR)fr[i];
            DWORD_PTR rva = a - (DWORD_PTR)g_exe;
            if (a > (DWORD_PTR)g_exe && rva < 0x180000) {
                len += wsprintfA(buf + len, "%X ", (unsigned)rva);
                k++;
            }
        }
        if (k) QLog("WOW", (int)(hdr ? (int)hdr->dwBufferLength : 0), buf);
    }
    return g_wowReal(h, hdr, sz);
}

static void InstallProbe(void)
{
    BYTE *base = (BYTE *)g_exe;
    IMAGE_DOS_HEADER *dos;
    IMAGE_NT_HEADERS *nt;
    IMAGE_IMPORT_DESCRIPTOR *imp;
    HMODULE ntdll;

    if (!g_probe || !base) return;
    dos = (IMAGE_DOS_HEADER *)base;
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) return;
    nt = (IMAGE_NT_HEADERS *)(base + dos->e_lfanew);

    ntdll = GetModuleHandleA("ntdll.dll");
    if (ntdll) g_bt = (PFN_BT)GetProcAddress(ntdll, "RtlCaptureStackBackTrace");
    QLog("PROBE", 5, g_bt ? "backtrace-ok" : "backtrace-missing");

    imp = (IMAGE_IMPORT_DESCRIPTOR *)(base +
        nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT].VirtualAddress);
    while (imp->Name) {
        const char *mod = (const char *)(base + imp->Name);
        if (lstrcmpiA(mod, "WINMM.dll") == 0) {
            IMAGE_THUNK_DATA *ft = (IMAGE_THUNK_DATA *)(base + imp->FirstThunk);
            IMAGE_THUNK_DATA *on = imp->OriginalFirstThunk ?
                (IMAGE_THUNK_DATA *)(base + imp->OriginalFirstThunk) : NULL;
            for (; ft->u1.Function; ft++, on = on ? on + 1 : NULL) {
                const char *fname;
                DWORD old;
                if (!on || (on->u1.Ordinal & IMAGE_ORDINAL_FLAG)) continue;
                fname = (const char *)(base + on->u1.AddressOfData + 2);
                if (lstrcmpiA(fname, "waveOutWrite") != 0) continue;
                g_wowReal = (PFN_WOW)ft->u1.Function;
                if (!g_wowReal) break;
                if (VirtualProtect(ft, sizeof(*ft), PAGE_READWRITE, &old)) {
                    ft->u1.Function = (ULONG_PTR)ProbeWOW;
                    VirtualProtect(ft, sizeof(*ft), old, &old);
                    QLog("PROBE", 1, "waveOutWrite");
                }
                break;
            }
        }
        imp++;
    }
}

/* ------------------------------------------------------------------ */
/* probe: DirectSound is what the engine actually plays through        */
/* ------------------------------------------------------------------ */

typedef HRESULT (WINAPI *PFN_DSC8)(const GUID *, void **, void *);
typedef HRESULT (__stdcall *PFN_CSB)(void *, const void *, void **, void *);
typedef HRESULT (__stdcall *PFN_PLAY)(void *, DWORD, DWORD, DWORD);
typedef HRESULT (__stdcall *PFN_STOP)(void *);
typedef HRESULT (__stdcall *PFN_SETPOS)(void *, DWORD);
typedef HRESULT (__stdcall *PFN_SETLONG)(void *, LONG);
typedef HRESULT (__stdcall *PFN_LOCK)(void *, DWORD, DWORD, void **, DWORD *, void **, DWORD *, DWORD);
typedef HRESULT (__stdcall *PFN_UNLOCK)(void *, void *, DWORD, void *, DWORD);

static PFN_DSC8 g_realDSC8;
static PFN_CSB  g_realCSB;
static void    *g_vt[8];
static void    *g_orig[8][32];
static int      g_vtN;

static void ProbeStack(const char *kind, int arg)
{
    void *fr[20];
    char buf[400];
    int len = 0, k = 0, i;
    USHORT n;

    if (!g_probe || !g_bt || g_probeN >= 800) return;
    n = g_bt(2, 20, fr, NULL);
    buf[0] = 0;
    g_probeN++;
    for (i = 0; i < (int)n && len < 330; i++) {
        DWORD_PTR a = (DWORD_PTR)fr[i];
        DWORD_PTR rva = a - (DWORD_PTR)g_exe;
        if (a > (DWORD_PTR)g_exe && rva < 0x180000) {
            len += wsprintfA(buf + len, "%X ", (unsigned)rva);
            k++;
        }
    }
    if (k) QLog(kind, arg, buf);
}

/* the wrappers are shared by every buffer vtable we patched, so the original
 * entry has to be looked up by the object's own vtable pointer */
static void *OrigOf(void *self, int slot)
{
    void **vt;
    int i;

    if (!self) return NULL;
    vt = *(void ***)self;
    for (i = 0; i < g_vtN && i < 8; i++)
        if (g_vt[i] == (void *)vt) return g_orig[i][slot];
    return NULL;
}

/* §3.1 诊断（2026-12-13）：连点两个 ♪ 时新句尾巴带着上一句的残留。
   前两版修法（PZTAIL2 清尾巴 / PZSTOP-PREV 停上一条）都卡在同一个判断上
   —— `g_ourBytes > 0 && g_chanId == "pz…"` —— 实机一次都没触发，说明
   "追忆里点 ♪" 的播放很可能**不走我们以为的那条路**（不经过 JV_OnPlayChannel，
   所以 g_chanId 是别的值，g_ourBuf/g_ourBytes 也没被这一次置上）。
   所以这里**不设任何条件**，把每次 Play 的三个关键值原样打出来：
     self      = 这次 Play 的缓冲地址（和我们记的 g_ourBuf 对不对得上）
     reg       = RegFind(self) 的 bytes/kind（引擎这次给这块缓冲声明了多大）
     chan      = g_chanId：引擎最近一次 PlayChannel 报的语音 ID
     ourB/ourBuf/lastCh/pz = 我们这边记的"我们那块缓冲"和要播的条目
   同一个缓冲 150ms 内重复 Play（混音流每帧都会）只记一条，免得刷满日志；
   连点两个 ♪ 是两次不同的缓冲（地址不同）→ 两次都会记。 */
#define PZPLAY_MEMO 8
static struct { void *self; DWORD t; } g_pzPlayMemo[PZPLAY_MEMO];
static int g_pzPlayMemoI;
/* §3.1 诊断：上一条 pz 缓冲（只为判断"新句开播那一刻，上一条是不是还在响"） */
static void *g_pzPrevBuf;
static DWORD g_pzPrevTick;
static DWORD g_pzPrevBytes;

/* pz 语音的格式特征：48kHz 单声道 16bit（引擎自己的语音是 22050 单声道）。
   注意"追忆里点 ♪"这条路**不经过** g_pzWanted，所以 g_ourBuf/g_ourBytes
   在这里永远是"上一条原生播放"的旧值 —— 判"这块是不是我们的"只能看格式。 */
static int IsPzFmt(BUFREG *r)
{
    return r && r->ch == 1 && r->rate == 48000;
}

/* 尾部取样：最后 50ms 的 RMS + "从末尾往前第一个有声音的样本"离末尾多少毫秒。
   拿它和离线解出来的同一条 Ogg 对照，就能判断尾巴里是不是上一条的残留：
   同一条录音的真尾巴是静音、而这里量出声音 → 就是残留。 */
/* §3.1 尾音修复（2026-12-13 深夜，最终版）：识别并清掉"引擎写进来的上一条残留"。
   实测链条（全是实机量的）：
     · 哨兵法证明引擎**把整块缓冲都写了**（PZTRIM wrote=77696 trimmed=0）；
     · 可它写进去的内容里有上一条的旧 PCM —— 连点 ♪ 时上一条还在响，引擎的解码
       缓冲还没被新的一条刷完，就把旧的也拷进来了（PZBUF 量到「…………」那块
       缓冲末尾 50ms 的 rms 是 2446，而这条录音的真尾巴是 0）；
     · 录音里那段残留跟**上一条同偏移**的样本逐样本相等（相关 0.99），
       而且只在"上一条没放完就点"时出现（放完再点，同一块缓冲 rms50=0）。
   所以：每次 pz 语音开播时，把"上一条的内容"留一份；下一次开播时从**末尾往前**
   按 10ms 块比较，**同偏移逐样本相等**的连续块就是引擎没刷新的残留 → 清零。
   两条不同台词的 PCM 在同样偏移上逐样本相等是极小概率事件，所以误伤基本不可能；
   为保险起见，只有连续 ≥2 块（20ms）对上都一样才动手。 */
static short *g_pcmHist[16];      /* 最近 16 条已播 PCM 的原始内容（诊断/比对残留） */
static DWORD  g_pcmHistN[16];
static int    g_pcmHistI;

static void PzStaleCut(void *p1, DWORD l1, DWORD bytes)
{
    /* 2026-12-13 调强（用户要求："不要截没尾音的句子"）：
       残留 = 共享解码缓冲**末尾的一段**旧 PCM，逐字节 == 某条已播缓冲在同偏移的内容。
       上一版"遍历全部命中、取最早边界"会误伤：短句中间的静音段和别的静音句同偏移
       逐字节相等（都是 0），被当成残留 → 把真实语音也切了（"结束生硬"）。
       改成**从末尾往前找连续相等**：只有"从缓冲末尾一路往前、连续 ≥20ms 都逐字节
       等于某条历史"的才当残留（残留本来就是末尾的一段）；中间静音段的偶然相等
       不在末尾，天然不算。历史 4→16 条，让「…………」这种残留来自更早句的能命中。
       同一条连点两次时从末尾往前全相等（起点 0），cut_at 必须 > 0 保护。 */
    static const DWORD BLK = 48;        /* 1ms 块 @48k 单声道 */
    static const DWORD RUN_NEED = 20;   /* 连续 20ms 才动手 */
    short *s = (short *)p1;
    short *raw;
    DWORD n, cutAt = 0, hits = 0;
    int h;
    char b[176];

    if (!s || l1 < BLK * 4) return;
    n = l1 / 2;
    if (bytes < l1) n = bytes / 2;

    raw = (short *)HeapAlloc(GetProcessHeap(), 0, (SIZE_T)n * 2);
    if (!raw) return;
    memcpy(raw, s, n * 2);

    for (h = 0; h < 16; h++) {
        short *ref = g_pcmHist[h];
        DWORD refN = g_pcmHistN[h];
        DWORD run = 0, start;
        long j;
        /* 残留来源一定是"比当前句更早、且覆盖了当前句缓冲"的那条（长度 >= n）。
           历史比当前句短时，同偏移位置它根本没写过 → 跳过，否则会拿"历史前 refN"
           去和"当前句前 refN"比，把当前句中间静音段误当残留、整句只剩开头。 */
        if (!ref || refN < n) continue;
        /* 从末尾往前：找连续相等的块；残留起点 = 第一个不等块的下一块 */
        j = (long)(n - BLK);
        while (j >= 0) {
            if (memcmp(s + j, ref + j, BLK * 2) == 0) {
                run++;
                j -= (long)BLK;
            } else {
                break;
            }
        }
        if (run >= RUN_NEED) {
            /* 阶段2：在第一个不等块内逐样本精确定位残留起点（granule 不一定 48 对齐）。
               j = 第一个不等块的起点，[j..j+BLK-1] 里 [granule..j+BLK-1] 才是残留
               （逐样本 == 历史），[j..granule-1] 是真语音。从块尾往前逐样本找第一个
               不等，granule = 它 +1。逐样本 == 极小概率，精度到样本，不"生硬/留杂音"。 */
            long k = j + (long)BLK - 1;
            if (k < 0) k = 0;
            while (k >= 0 && s[k] == ref[k]) k--;
            start = (DWORD)(k + 1);
            hits += run;
            if (start > cutAt) cutAt = start;   /* 取最靠末尾（最保守，不切过头） */
        }
    }

    if (cutAt > 0 && cutAt * 2 < l1) {
        DWORD cut = l1 - cutAt * 2;
        DWORD q, k;
        double acc;
        int preRms, postRms;
        q = cutAt > 2400 ? cutAt - 2400 : 0;
        acc = 0;
        for (k = q; k < cutAt; k++) { double v = s[k]; acc += v * v; }
        preRms = (cutAt > q) ? (int)sqrt(acc / (cutAt - q)) : -1;
        ZeroMemory((BYTE *)p1 + cutAt * 2, cut);
        q = n > 2400 ? n - 2400 : 0;
        acc = 0;
        for (k = q; k < n; k++) { double v = s[k]; acc += v * v; }
        postRms = (n > q) ? (int)sqrt(acc / (n - q)) : -1;
        wsprintfA(b, "bytes=%lu cut_at=%lu cut=%lu blocks=%lu pre50=%d post50=%d",
                  (unsigned long)bytes, (unsigned long)(cutAt * 2),
                  (unsigned long)cut, (unsigned long)hits, preRms, postRms);
        QLog("PZCUT", (int)cut, b);
    } else {
        wsprintfA(b, "bytes=%lu no-cut blocks=%lu", (unsigned long)bytes, (unsigned long)hits);
        QLog("PZCUT-SCAN", (int)hits, b);
    }

    /* 这条（原始）压进历史，供下一条比对 */
    h = g_pcmHistI;
    if (g_pcmHist[h]) HeapFree(GetProcessHeap(), 0, g_pcmHist[h]);
    g_pcmHist[h] = raw;
    g_pcmHistN[h] = n;
    g_pcmHistI = (h + 1) & 15;
}

static void PzTailOf(void *self, BUFREG *r, int *rmsOut, int *lastOut, const BYTE **endOut,
                     const BYTE **baseOut)
{
    PFN_LOCK lk;
    PFN_UNLOCK ul;
    void **vt;
    void *p1 = NULL, *p2 = NULL;
    DWORD l1 = 0, l2 = 0, total, ns, i, start;
    BYTE *b;
    double acc = 0;
    int k = 0, last = -1;

    *rmsOut = -1;
    *lastOut = -1;
    if (endOut) *endOut = NULL;
    if (baseOut) *baseOut = NULL;
    if (!self || !r) return;
    total = r->bytes;
    if (total < 4) return;
    lk = (PFN_LOCK)OrigOf(self, 11);
    vt = *(void ***)self;
    ul = (vt && vt[19]) ? (PFN_UNLOCK)vt[19] : NULL;
    if (!lk || !ul) return;
    if (FAILED(lk(self, 0, total, &p1, &l1, &p2, &l2, 0))) return;
    /* 回绕时后半段（p2/l2）才是结尾 */
    if (p2 && l2) { b = (BYTE *)p2; ns = l2 / 2; }
    else { b = (BYTE *)p1; ns = l1 / 2; }
    if (b && ns >= 2) {
        /* 最后 50ms（48kHz 单声道 = 48 样本/ms）的 RMS */
        i = ns;
        start = ns > 2400 ? ns - 2400 : 0;
        for (; i > start; i--) {
            short v = (short)(b[(i - 1) * 2] | (b[(i - 1) * 2 + 1] << 8));
            acc += (double)v * v;
            k++;
        }
        if (k) *rmsOut = (int)sqrt(acc / k);
        /* 从末尾往前第一个"有声音"(|v|>200)的样本离末尾多少毫秒（-1 = 整段静音）。
           只看最后 2 秒，够判断尾巴了。 */
        i = ns;
        start = ns > 96000 ? ns - 96000 : 0;
        for (; i > start; i--) {
            short v = (short)(b[(i - 1) * 2] | (b[(i - 1) * 2 + 1] << 8));
            if (v > 200 || v < -200) { last = (int)((ns - (i - 1)) / 48); break; }
        }
        *lastOut = last;
        if (endOut) *endOut = b + ns * 2;      /* 缓冲末尾（用来读"末尾之后"） */
        if (baseOut) *baseOut = b;             /* 缓冲起始（用来比"内存有没有被回收复用"） */
        /* §3.1 尾音修复（2026-12-13，最终）：把"与上一条同偏移、相关>0.97"的尾部
           残留清成静音。只对 pz 格式缓冲做；正文的 PZZERO/PZZERO2 照样先清，这里兜底。 */
        PzStaleCut(b, ns * 2, r->bytes);
    }
    ul(self, p1, l1, p2, l2);
    /* pzdump=1：把这块缓冲整段落盘，离线跟包里那条录音逐字节比 ——
       尾巴里多出来的样本就是"上一任主人"的 PCM（残留），一模一样就是干净的。 */
    if (g_pzDump && b && ns >= 2) PzDump(b, ns * 2);
}

/* 缓冲**末尾之后**那几毫秒是什么？（诊断 §3.1）
   DirectSound 会回收上一条语音的显存/堆：新缓冲比上一条短时，末尾之外
   还留着上一条的 PCM。引擎如果按"上一条的长度"继续往播放，听起来就是
   "新句尾部带上上一句"。这里只读（不改），越界读用 SEH 兜住。 */
static int PzPastRms(const void *p, DWORD len)
{
    const short *s = (const short *)p;
    DWORD n = len / 2, i;
    double acc = 0;
    int k = 0;

    if (!p || n == 0) return -1;
    __try {
        for (i = 0; i < n; i++) {
            short v = s[i];
            acc += (double)v * v;
            k++;
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return -2;
    }
    if (!k) return -1;
    return (int)sqrt(acc / k);
}

/* §3.1 诊断（2026-12-13 夜）：点 ♪ 之后**盯着那块缓冲**——
   播放过程中引擎会不会又往里面写东西？
   用户实机描述：新句尾巴里是"上一条里固定的某一小段"（比较靠前、不是开头），
   换一条上一句，残留就是那一条的同一段 → 很像"播放时又被写进了一段旧 PCM"。
   做法：Play 的那一刻把整块拷一份，之后在 100/300/600/1000/1500/2100/2800 ms
   各锁一次逐字节比，把"变了多少、第一处/最后一处在哪个偏移"记进日志。
   只读 + SEH：缓冲可能已经被引擎释放，绝不让它把进程带走。 */
#define PZCHK_N 7
static void  *g_pzChkBuf;
static BYTE  *g_pzChkCopy;
static DWORD  g_pzChkBytes;
static DWORD  g_pzChkTick;
static int    g_pzChkStep;
static const DWORD g_pzChkAt[PZCHK_N] = { 100, 300, 600, 1000, 1500, 2100, 2800 };

static void PzChkArm(void *self, BUFREG *r)
{
    PFN_LOCK lk;
    PFN_UNLOCK ul;
    void **vt;
    void *p1 = NULL, *p2 = NULL;
    DWORD l1 = 0, l2 = 0;
    BYTE *cp;

    if (g_pzChkCopy) { HeapFree(GetProcessHeap(), 0, g_pzChkCopy); g_pzChkCopy = NULL; }
    g_pzChkBuf = NULL;
    g_pzChkBytes = 0;
    if (!self || !r || r->bytes < 4 || r->bytes > 4u * 1024u * 1024u) return;
    cp = (BYTE *)HeapAlloc(GetProcessHeap(), 0, r->bytes);
    if (!cp) return;
    __try {
        lk = (PFN_LOCK)OrigOf(self, 11);
        vt = *(void ***)self;
        ul = (vt && vt[19]) ? (PFN_UNLOCK)vt[19] : NULL;
        if (!lk || !ul) { HeapFree(GetProcessHeap(), 0, cp); return; }
        if (FAILED(lk(self, 0, r->bytes, &p1, &l1, &p2, &l2, 0))) {
            HeapFree(GetProcessHeap(), 0, cp);
            return;
        }
        if (p1 && l1) memcpy(cp, p1, l1);
        if (p2 && l2 && l1 + l2 <= r->bytes) memcpy(cp + l1, p2, l2);
        ul(self, p1, l1, p2, l2);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        HeapFree(GetProcessHeap(), 0, cp);
        return;
    }
    g_pzChkCopy = cp;
    g_pzChkBuf = self;
    g_pzChkBytes = r->bytes;
    g_pzChkTick = GetTickCount();
    g_pzChkStep = 0;
}

static void PzChkScan(void)
{
    PFN_LOCK lk;
    PFN_UNLOCK ul;
    void **vt;
    void *p1 = NULL, *p2 = NULL;
    DWORD l1 = 0, l2 = 0, i, n, off, blocks, first, last, at;
    char b[160];

    if (!g_pzChkBuf || !g_pzChkCopy || !g_pzChkBytes) return;
    if (g_pzChkStep >= PZCHK_N) return;
    at = g_pzChkAt[g_pzChkStep];
    if ((DWORD)(GetTickCount() - g_pzChkTick) < at) return;
    g_pzChkStep++;
    __try {
        lk = (PFN_LOCK)OrigOf(g_pzChkBuf, 11);
        vt = *(void ***)g_pzChkBuf;
        ul = (vt && vt[19]) ? (PFN_UNLOCK)vt[19] : NULL;
        if (!lk || !ul) return;
        if (FAILED(lk(g_pzChkBuf, 0, g_pzChkBytes, &p1, &l1, &p2, &l2, 0))) return;
        blocks = 0; first = 0; last = 0;
        for (i = 0; i < 2; i++) {
            BYTE *cur = i ? (BYTE *)p2 : (BYTE *)p1;
            DWORD len = i ? l2 : l1;
            DWORD base = i ? l1 : 0;
            if (!cur || !len) continue;
            for (off = 0; off + base < g_pzChkBytes && off < len; off += 4096) {
                n = len - off;
                if (n > 4096) n = 4096;
                if (base + off + n > g_pzChkBytes) n = g_pzChkBytes - base - off;
                if (memcmp(g_pzChkCopy + base + off, cur + off, n) != 0) {
                    blocks++;
                    if (!first) first = base + off;
                    last = base + off + n;
                }
            }
        }
        ul(g_pzChkBuf, p1, l1, p2, l2);
        wsprintfA(b, "seq=%lu t=%lu of %lu bytes=%lu changed_blocks=%lu first=%lu last=%lu",
                  (unsigned long)(RegFind(g_pzChkBuf) ? RegFind(g_pzChkBuf)->seq : 0UL),
                  (unsigned long)at, (unsigned long)(GetTickCount() - g_pzChkTick),
                  (unsigned long)g_pzChkBytes, (unsigned long)blocks,
                  (unsigned long)first, (unsigned long)last);
        QLog("PZCHK", (int)at, b);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        QLog("PZCHK-FAULT", (int)at, "buffer gone");
        g_pzChkBuf = NULL;
    }
}

/* §3.1 逆向：读解码缓冲 g_decBuf 的头/尾能量（看是否被异步填满）。
   现在再读全局解码器对象 [0x60e590] 的 pcm_total(+0x214)/pcm_position(+0x218)，
   用来定位"解码只写一半"的节流到底在哪：pcm_total 就是解码上限（== 最后读到的
   Ogg 页 granule），pcm_position 是已解码样本数。若 pcm_total < data 说明 Ogg 流
   被截断；若 pcm_total>=data 但 pcm_position<data 说明解码循环提前退。 */
static void PzDecProbe(int step)
{
    if (!g_decBuf || !g_decLen) return;
    __try {
        DWORD n = g_decLen / 2, i;
        double ah = 0, at = 0;
        int kh = 0, kt = 0;
        short *s = (short *)g_decBuf;
        DWORD pt = 0, pp = 0;
        DWORD_PTR dec = *(DWORD_PTR *)0x60e590;
        if (dec && PlausiblePtr((void *)dec)) {
            pt = *(DWORD *)(dec + 0x214);
            pp = *(DWORD *)(dec + 0x218);
        }
        for (i = 0; i < 480 && i < n; i++) { short v = s[i]; ah += (double)v * v; kh++; }
        for (i = (n > 2400 ? n - 2400 : 0); i < n; i++) { short v = s[i]; at += (double)v * v; kt++; }
        char b[160];
        wsprintfA(b, "step=%d head=%d tail=%d data=%u pcmTotal=%u pcmPos=%u", step,
                  kh ? (int)sqrt(ah / kh) : -1, kt ? (int)sqrt(at / kt) : -1,
                  (unsigned)(n * 2), (unsigned)pt, (unsigned)pp);
        QLog("PKDEC", (int)(GetTickCount() - g_decTick), b);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
}

static void PzDecTick(void)
{
    static const DWORD at[3] = { 150, 450, 900 };
    if (!g_decBuf || g_decStep >= 3) return;
    if ((DWORD)(GetTickCount() - g_decTick) >= at[g_decStep]) {
        PzDecProbe(g_decStep + 1);
        g_decStep++;
    }
}

static void PzPlayTrace(void *self)
{
    DWORD now = GetTickCount();
    BUFREG *r;
    char b[176];
    int i;

    for (i = 0; i < PZPLAY_MEMO; i++) {
        if (g_pzPlayMemo[i].self == self) {
            if ((DWORD)(now - g_pzPlayMemo[i].t) < 150) return;
            g_pzPlayMemo[i].t = now;
            break;
        }
    }
    if (i == PZPLAY_MEMO) {
        int k = g_pzPlayMemoI++ % PZPLAY_MEMO;
        g_pzPlayMemo[k].self = self;
        g_pzPlayMemo[k].t = now;
    }
    r = RegFind(self);
    if (r)
        wsprintfA(b, "self=%p reg=%lu/%d seq=%lu chan=%s ourB=%lu ourBuf=%p lastCh=%d pz=%s",
                  self, (unsigned long)r->bytes, r->kind, (unsigned long)r->seq,
                  g_chanId[0] ? g_chanId : "-", (unsigned long)g_ourBytes,
                  g_ourBuf, (int)g_lastCh,
                  g_pzOrigId[0] ? g_pzOrigId : "-");
    else
        wsprintfA(b, "self=%p reg=UNREG chan=%s ourB=%lu ourBuf=%p lastCh=%d pz=%s",
                  self, g_chanId[0] ? g_chanId : "-", (unsigned long)g_ourBytes,
                  g_ourBuf, (int)g_lastCh,
                  g_pzOrigId[0] ? g_pzOrigId : "-");
    QLog("PZPLAY", 0, b);

    /* 只对 pz 格式的缓冲再补一条"内容+上一条还在不在响"：
       ① 尾部 rms50/lastns 里还有声音，而这条录音的真尾巴是静音 → 缓冲里有残留；
       ② prev/age/left 里 left > 0 → 新句开播时上一条按长度算还没放完（可能叠着）。 */
    if (IsPzFmt(r)) {
        int rms = -1, last = -1, past = -1, pastn = -1;
        const BYTE *endp = NULL, *basep = NULL;
        PzTailOf(self, r, &rms, &last, &endp, &basep);
        if (endp) {                       /* 末尾之后 10ms / 100ms 的 RMS */
            past = PzPastRms(endp, 960);
            pastn = PzPastRms(endp + 38400, 960);
        }
        if (g_pzPrevBuf) {
            long left = (long)(g_pzPrevBytes / 96) - (long)(now - g_pzPrevTick);
            wsprintfA(b, "seq=%lu bytes=%lu ptr=%p rms50=%d lastns=%d past50=%d "
                         "past+400ms=%d prev=%p age=%lu left=%ld",
                      (unsigned long)r->seq, (unsigned long)r->bytes, (const void *)basep,
                      rms, last, past, pastn, g_pzPrevBuf,
                      (unsigned long)(now - g_pzPrevTick), left);
        } else {
            wsprintfA(b, "seq=%lu bytes=%lu ptr=%p rms50=%d lastns=%d past50=%d past+400ms=%d prev=-",
                      (unsigned long)r->seq, (unsigned long)r->bytes, (const void *)basep,
                      rms, last, past, pastn);
        }
        QLog("PZBUF", (int)r->bytes, b);
        PzChkArm(self, r);            /* §3.1 诊断：播完之后盯着它有没有被改写 */
        g_pzPrevBuf = self;
        g_pzPrevTick = now;
        g_pzPrevBytes = r->bytes;
    }
}

static HRESULT __stdcall ProbePlay(void *self, DWORD a, DWORD b, DWORD c)
{
    PFN_PLAY f = (PFN_PLAY)OrigOf(self, 12);
    ProbeStack("DSPLAY", (int)a);
    PzPlayTrace(self);      /* §3.1 诊断：无条件（见上面的注释） */
    /* 引擎自己开始播原生语音：记住这块 22050 单声道缓冲，补丁语音开播时用
       StopNativeVoice() 把它停掉（否则原生→补丁会叠在一起响）。 */
    if (g_stopNative) {
        BUFREG *rv = RegFind(self);
        if (rv && rv->kind == BUFK_VOICE) {
            g_nativeBuf = self;
            g_nativeBufTick = (LONG)GetTickCount();
            {
                char nb[64];
                wsprintfA(nb, "ptr=%p seq=%lu", self, (unsigned long)rv->seq);
                QLog("NVPLAY", 0, nb);
            }
        }
    }
    /* 尾音清洗（2026-12-12 晚）：引擎会**复用**同一条语音缓冲。
       上一次播放留下的 PCM 在缓冲的尾部，这次只写了 g_ourBytes 这么长，
       多出来的那段还是上一条的声音 —— 实机症状：履历里连点两个 ♪，
       新那一句的尾巴里会带上一句的一小段。
       在"引擎已经填完数据、马上要播"的这一刻，把我们数据之后的部分清零。
       注意只能在 Play 这一刻做（LoadPack 时缓冲还没建；Lock 里读到的是空）。 */
    if (g_ourBytes > 0 && g_chanId[0] == 'p' && g_chanId[1] == 'z') {
        /* 新的一条 pz 语音要播了：如果**上一条**还是另一块静态缓冲、而且还在响，
           先把上一条停掉 —— 否则它会继续混进新这一句的尾巴里
           （实机现象：连点 ♪ 时新句尾巴带上上一句）。 */
        if (g_lastPzBuf && g_lastPzBuf != self) {
            PFN_STOP sprev = (PFN_STOP)OrigOf(g_lastPzBuf, 18);
            if (sprev) {
                sprev(g_lastPzBuf);
                QLog("PZSTOP-PREV", 0, "stopped previous pz buffer");
            }
        }
        g_lastPzBuf = self;
        PFN_LOCK lk2 = (PFN_LOCK)OrigOf(self, 11);
        void **bvt2 = *(void ***)self;
        PFN_UNLOCK ul2 = (bvt2 && bvt2[19]) ? (PFN_UNLOCK)bvt2[19] : NULL;
        BUFREG *rg = RegFind(self);
        DWORD total = (rg && rg->bytes) ? rg->bytes : 0;
        if (lk2 && ul2 && total > g_ourBytes) {
            void *q1 = NULL, *q2 = NULL;
            DWORD l1 = 0, l2 = 0;
            if (SUCCEEDED(lk2(self, 0, total, &q1, &l1, &q2, &l2, 0))) {
                DWORD wiped = 0;
                if (q1 && l1 > g_ourBytes) {
                    ZeroMemory((BYTE *)q1 + g_ourBytes, l1 - g_ourBytes);
                    wiped += l1 - g_ourBytes;
                } else if (q1 && l1 && l2 && q2) {
                    ZeroMemory(q2, l2);
                    wiped += l2;
                }
                ul2(self, q1, l1, q2, l2);
                if (wiped) QLog("PZTAIL2", (int)wiped, "wiped tail before play");
            }
        }
    }
    /* 关键：引擎是 Lock 返回之后才把 PCM 写进缓冲的，所以在 Lock 里读到的永远是空。
       真正的内容只能在 Play 的这一刻拿 —— 这时引擎已经填完了。
       自己 Lock 一次读出来再 Unlock，静态缓冲上这么做是安全的。 */
    if (self == g_ourBuf && g_pzDump) {
        PFN_LOCK lk = (PFN_LOCK)OrigOf(self, 11);
        void **bvt = *(void ***)self;
        PFN_UNLOCK ul = (bvt && bvt[19]) ? (PFN_UNLOCK)bvt[19] : NULL;
        BUFREG *r = RegFind(self);
        DWORD bytes = (r && r->bytes) ? r->bytes : 0;
        void *p1 = NULL, *p2 = NULL;
        DWORD l1 = 0, l2 = 0;
        if (lk && bytes) {
            if (SUCCEEDED(lk(self, 0, bytes, &p1, &l1, &p2, &l2, 0))) {
                if (p1 && l1) PzDump(p1, l1);
                if (p2 && l2) PzDump(p2, l2);
                if (ul) ul(self, p1, l1, p2, l2);
            }
        }
    }
    /* 观察窗口里"谁被 Play 了"：混音流里找不到尾音时，就看还有哪条静态缓冲在响 */
    if (g_watchTick && (GetTickCount() - (DWORD)g_watchTick) < MIX_WATCH_MS) {
        BUFREG *r = RegFind(self);
        char mp[160];
        if (r) {
            wsprintfA(mp, "seq=%lu kind=%d bytes=%lu ch=%u rate=%u flags=%lX r1=%lu",
                      (unsigned long)r->seq, r->kind, (unsigned long)r->bytes,
                      (unsigned)r->ch, (unsigned)r->rate, (unsigned long)r->flags,
                      (unsigned long)a);
        } else {
            wsprintfA(mp, "UNREG addr=%p r1=%lu", self, (unsigned long)a);
        }
        QLog("DSPLAYREG", (int)(GetTickCount() - (DWORD)g_watchTick), mp);
    }
    if (!f) return (HRESULT)0x80004005L;
    return f(self, a, b, c);
}

/* §3.1 尾音修复（2026-12-13）：把"刚被引擎停掉"的那条 pz 语音整块清零。
   实机证据（PZBUF）：连点 ♪ 时引擎**确实**先 Stop 上一条（PZSTOP since_play=1406），
   然后把它的显存/堆回收给新缓冲；可新缓冲往往比上一条短，被回收的那截内存里
   还是上一条的 PCM —— 实测新缓冲末尾之外 10ms 的 RMS 是 1741（我们自己的尾巴
   只有 13）。引擎按比 `data` 更长的时间取样时，听起来就是"新句尾部带上上一句"。
   所以在这一刻（引擎刚 Stop 完、缓冲还归它、引擎正阻塞在我们这个钩子里）把整块
   写成静音：回收出去的旧内存就是安静，多放出来的那截也安静。
   只认 pz 格式（48kHz 单声道 16bit）—— 引擎自己的语音是 22050，混音流是 44.1k 立体声。 */
static void PzWipeStopped(void *self)
{
    BUFREG *r = RegFind(self);
    PFN_LOCK lk;
    PFN_UNLOCK ul;
    void **vt;
    void *p1 = NULL, *p2 = NULL;
    DWORD l1 = 0, l2 = 0, wiped = 0, total;

    if (!self || !IsPzFmt(r)) return;
    total = r->bytes;
    if (total < 4 || total > 8u * 1024u * 1024u) return;
    lk = (PFN_LOCK)OrigOf(self, 11);
    vt = *(void ***)self;
    ul = (vt && vt[19]) ? (PFN_UNLOCK)vt[19] : NULL;
    if (!lk || !ul) return;
    if (FAILED(lk(self, 0, total, &p1, &l1, &p2, &l2, 0))) return;
    if (p1 && l1) { ZeroMemory(p1, l1); wiped += l1; }
    if (p2 && l2) { ZeroMemory(p2, l2); wiped += l2; }
    ul(self, p1, l1, p2, l2);
    if (wiped) {
        char b[112];
        wsprintfA(b, "seq=%lu wiped=%lu ptr=%p", (unsigned long)r->seq,
                  (unsigned long)wiped, p1);
        QLog("PZWIPE", (int)wiped, b);
    }
}

static HRESULT __stdcall ProbeStop(void *self)
{
    PFN_STOP f = (PFN_STOP)OrigOf(self, 18);
    ProbeStack("DSSTOP", 0);
    /* §3.1 诊断：谁被停了？连点两个 ♪ 时，如果引擎在开新句前把上一条停掉，
       这里就会出现一条 —— 那样"残留"就只可能来自缓冲内容，而不是两条叠着。 */
    {
        BUFREG *r = RegFind(self);
        if (IsPzFmt(r) && g_pzPrevBuf == self) {
            char sb[128];
            wsprintfA(sb, "self=%p seq=%lu bytes=%lu since_play=%lu",
                      self, (unsigned long)r->seq, (unsigned long)r->bytes,
                      (unsigned long)(GetTickCount() - g_pzPrevTick));
            QLog("PZSTOP", 0, sb);
        }
    }
    if (g_watchTick && (GetTickCount() - (DWORD)g_watchTick) < MIX_WATCH_MS) {
        BUFREG *r = RegFind(self);
        char ms[128];
        if (r)
            wsprintfA(ms, "seq=%lu kind=%d bytes=%lu ch=%u rate=%u",
                      (unsigned long)r->seq, r->kind, (unsigned long)r->bytes,
                      (unsigned)r->ch, (unsigned)r->rate);
        else
            wsprintfA(ms, "UNREG addr=%p", self);
        QLog("DSTOPREG", (int)(GetTickCount() - (DWORD)g_watchTick), ms);
    }
    if (!f) return (HRESULT)0x80004005L;
    /* 引擎停掉我们那块缓冲后就别再碰它了：延时快照是后台线程做的，
       拿一个已回收的指针去解引用会直接崩（实机踩过：
       _SnapshotOurBuffer+0x35 / 0xc0000005）。 */
    if (self == g_ourBuf) g_ourBuf = NULL;
    if (self == g_nativeBuf) g_nativeBuf = NULL;
    if (self == g_pzChkBuf) g_pzChkBuf = NULL;   /* §3.1：停掉后别再碰它（否则可能打到野指针） */
    /* 2026-12-13 深夜：**停掉时清零（PzWipeStopped）已撤** —— 它对所有 pz 缓冲生效，
       连正常剧情那条路也动，实测会让本来干净的句子冒出尾音。 */
    return f(self);
}

/* Unlock 时缓冲里才是引擎真正写好的 PCM（Lock 里读到的是还没填的空缓冲）。
   把 Lock 返回的指针记下来，Unlock 时如果对得上就把整段落盘。 */
static void *g_pzLockP1;
static DWORD g_pzLockL1;
static const char *g_pzSuffix = "";        /* 延时快照用：文件名后缀 */

/* §3.1 修法三（2026-12-13 深夜）：哨兵法。
   实机已经证明：点 ♪ 时**光是建缓冲时清零不够** —— 引擎随后自己又往缓冲里写了
   旧 PCM（PZBUF 量到「…………」那块缓冲末尾 50ms 的 rms 是 2446，而我们那条录音
   的真尾巴是 0；录音里那个片段跟**上一条**的相关 0.99）。
   所以建缓冲时先填 0x0001 哨兵（-90dB，几乎听不见）；引擎 Unlock 之后，
   从尾部往前数还剩多少哨兵 → 就知道它**实际写了多少字节**；
   没写到的部分当场清成 0，旧 PCM 就再也不可能被放出来。
   日志 `PZTRIM bytes=… wrote=… trimmed=…` 直接给出这个边界（也顺便验证猜测）。 */
static void *g_pzSentBuf;
static DWORD g_pzSentBytes;

static void PzTrimArm(void *buf, DWORD bytes)
{
    g_pzSentBuf = buf;
    g_pzSentBytes = bytes;
}

static void PzTrimSentinel(void *self, void *p1, DWORD l1, void *p2, DWORD l2)
{
    short *s;
    DWORD n, i, wrote, trimmed = 0;
    char b[160];

    if (!self || self != g_pzSentBuf) return;
    g_pzSentBuf = NULL;
    if (!p1 || l1 < 4) return;
    s = (short *)p1;
    n = l1 / 2;
    i = n;
    while (i > 0 && s[i - 1] == 1) i--;
    wrote = i;
    if (wrote < n) {
        trimmed = (n - wrote) * 2;
        ZeroMemory((BYTE *)p1 + wrote * 2, trimmed);
    }
    wsprintfA(b, "bytes=%lu lock=%lu wrote=%lu trimmed=%lu p2=%lu",
              (unsigned long)g_pzSentBytes, (unsigned long)l1,
              (unsigned long)(wrote * 2), (unsigned long)trimmed,
              (unsigned long)(p2 ? l2 : 0));
    QLog("PZTRIM", (int)trimmed, b);
    if (p2 && l2 >= 4) {           /* 回绕的第二段：同样处理 */
        DWORD n2 = l2 / 2, i2 = n2, t2;
        short *s2 = (short *)p2;
        while (i2 > 0 && s2[i2 - 1] == 1) i2--;
        t2 = (n2 - i2) * 2;
        if (t2) {
            ZeroMemory((BYTE *)p2 + i2 * 2, t2);
            wsprintfA(b, "wrap wrote=%lu trimmed=%lu", (unsigned long)(i2 * 2), (unsigned long)t2);
            QLog("PZTRIM2", (int)t2, b);
        }
    }
}

static HRESULT __stdcall ProbeUnlock(void *self, void *p1, DWORD l1, void *p2, DWORD l2)
{
    PFN_UNLOCK f = (PFN_UNLOCK)OrigOf(self, 19);
    HRESULT hr;

    if (!f) return (HRESULT)0x80004005L;
    hr = f(self, p1, l1, p2, l2);
    PzTrimSentinel(self, p1, l1, p2, l2);
    if (self == g_ourBuf && g_pzDump && p1 && l1 && p1 == g_pzLockP1) {
        PzDump(p1, l1);
        if (p2 && l2) PzDump(p2, l2);
        g_pzLockP1 = NULL;
        g_pzLockL1 = 0;
    }
    return hr;
}

static HRESULT __stdcall ProbeSetPos(void *self, DWORD p)
{
    PFN_SETPOS f = (PFN_SETPOS)OrigOf(self, 13);
    ProbeStack("DSPOS", (int)p);
    if (!f) return (HRESULT)0x80004005L;
    return f(self, p);
}

/* 离线表 JPVoice.chara（语音ID -> 角色分组），由 _analysis/gen_chara.py 从剧本生成 */
static struct { char id[9]; int grp; } *g_charaTab;
static int   g_charaCount;

static void LoadCharaTable(void)
{
    char path[MAX_PATH];
    FILE *f;
    int cap = 0;
    char line[128];

    if (g_charaPath[0] == '\\' || (g_charaPath[0] && g_charaPath[1] == ':'))
        lstrcpynA(path, g_charaPath, MAX_PATH);
    else
        wsprintfA(path, "%s\\%s", g_dllDir, g_charaPath[0] ? g_charaPath : "JPVoice.chara");
    f = fopen(path, "rb");
    if (!f) { QLog("CHARA-NOFILE", 0, path); return; }
    while (fgets(line, sizeof(line), f)) {
        char *tab, *end;
        int grp;
        if (line[0] == '#' || line[0] == '\r' || line[0] == '\n') continue;
        tab = strchr(line, '\t');
        if (!tab) continue;
        *tab = 0;
        if (lstrlenA(line) < 4) continue;
        grp = (int)strtol(tab + 1, &end, 10);
        if (g_charaCount >= cap) {
            int ncap = cap ? cap * 2 : 8192;
            void *nb = HeapAlloc(GetProcessHeap(), 0, (SIZE_T)ncap * sizeof(*g_charaTab));
            if (!nb) break;
            if (g_charaTab) {
                memcpy(nb, g_charaTab, (SIZE_T)g_charaCount * sizeof(*g_charaTab));
                HeapFree(GetProcessHeap(), 0, g_charaTab);
            }
            g_charaTab = nb;
            cap = ncap;
        }
        lstrcpynA(g_charaTab[g_charaCount].id, line, 9);
        g_charaTab[g_charaCount].grp = grp;
        g_charaCount++;
    }
    fclose(f);
    QLog("CHARA-OK", g_charaCount, path);
}

static void LoadSeedTable(void)
{
    char path[MAX_PATH], line[96];
    FILE *f;
    int g;
    wsprintfA(path, "%s\\JPVoice.seed", g_dllDir);
    f = fopen(path, "rb");
    if (!f) { QLog("SEED-NOFILE", 0, path); return; }
    while (fgets(line, sizeof(line), f)) {
        char *tab;
        if (line[0] == '#' || line[0] == '\r' || line[0] == '\n') continue;
        tab = strchr(line, '\t');
        if (!tab) continue;
        g = (int)strtol(line, NULL, 10);
        if (g < 0 || g >= CHARA_MAX) continue;
        tab++;
        while (*tab == ' ' || *tab == '\t') tab++;
        lstrcpynA(g_seedIds[g], tab, 9);
    }
    fclose(f);
    QLog("SEED-OK", 0, path);
}

static int GroupOfId(const char *id)
{
    int lo = 0, hi = g_charaCount - 1;
    if (!id || !id[0]) return -1;
    while (lo <= hi) {
        int mid = (lo + hi) / 2;
        int c = lstrcmpA(id, g_charaTab[mid].id);
        if (c == 0) return g_charaTab[mid].grp;
        if (c < 0) hi = mid - 1; else lo = mid + 1;
    }
    return GroupOfPrefix(id);
}

static LONG DesiredPzVol(void)
{
    int pct, i, grp, cidx, cval, cscale, pct2;
    LONG vol, d;
    int have;

    if (g_pzVolIni) return g_pzVolIni;
    if (ReadVoiceMuted()) return -10000;

    pct = ReadVoicePct();
    if (pct < 0) pct = 100;
    vol = PctToDsVol(pct);

    /* 「登場人物別音声」：**每次现读**引擎里那个 5 位值，算式和引擎一字不差
       （pct = 音声% + val*scale，夹到 0..100），所以玩家拖完滑条，下一句立刻跟着变，
       拖回中间立刻恢复 —— 不存在"等某句原版语音才刷新"的窗口。
       读不到（前缀不认 / 链路断了）才退回下面那张"观察引擎学到的分量"表。 */
    {
        int dpct = CharaDeltaPct(g_pzOrigId, &cval, &cidx, &cscale);
        if (cidx >= 0 && cval != CHARA_READ_FAIL) {
            pct2 = pct + dpct;
            if (pct2 < 0) pct2 = 0;
            if (pct2 > 100) pct2 = 100;
            vol = PctToDsVol(pct2);
            if (g_verbose) {
                char m4[96];
                wsprintfA(m4, "id=%.8s idx=%d val=%d x%d pct=%d->%d dsvol=%d",
                          g_pzOrigId, cidx, cval, cscale, pct, pct2, (int)vol);
                QLog("PZVOLCHARA", (int)vol, m4);
            }
            return vol;
        }
    }

    /* 退路：观察引擎自己播语音学到的分量（表里存的是 delta，加到**当前**滑条值上）。
       只在直读失败时用 —— 它只能"等某角色说过话"才更新，做不到立刻反应。 */
    grp = GroupOfId(g_pzOrigId);
    if (grp >= 0) {
        d = 0;
        have = 0;
        if (grp < CHARA_MAX && g_charaCompOk[grp]) {
            d = g_charaComp[grp];
            have = 1;
        } else {
            for (i = 0; i < g_charaVolN; i++)
                if (g_charaVol[i].grp == grp) { d = g_charaVol[i].vol; have = 1; break; }
        }
        if (have) {
            vol += d;
            if (vol < -10000) vol = -10000;
            if (g_verbose) {
                char m4[96];
                wsprintfA(m4, "id=%.8s grp=%d delta=%d base=%d (直读不可用)",
                          g_pzOrigId, grp, (int)d, (int)PctToDsVol(pct));
                QLog("PZVOLCHARA2", (int)vol, m4);
            }
        }
    }
    return vol;
}

/* 逐个角色静默"预热"：把该角色一条原版语音写进通道 0 让引擎播，
   音量在 SetVolume 钩子里被截成 -10000（听不到），同时把引擎算出的角色分量记下来。 */
static void SeedOneChara(void)
{
    int g;
    void *obj;
    char *slot;

    for (g = 0; g < CHARA_MAX; g++) {
        if (!g_seedIds[g][0] || g_charaCompOk[g]) continue;
        obj = GameObj();
        if (!obj) return;
        slot = (char *)obj + OFF_CHANID;          /* 通道 0 */
        lstrcpynA(slot, g_seedIds[g], CHANID_STRIDE);
        g_seedBuf = NULL;
        g_seedGrp = g;
        g_seedTick = (LONG)GetTickCount();
        QLog("CHARASEED-START", g, g_seedIds[g]);
        if (g_trPC) CallPC(obj, 0);
        return;
    }
}

/* 「这段音量是谁算的」：SetVolume 是引擎**间接**调进来的，钩子里的返回地址
   就是引擎那段代码的调用点。用来定位"引擎给原生语音算角色分量"的那段代码
   （拿到 RVA 之后反汇编，就能看出它从哪儿读那 8 个角色音量）。
   每种调用点只记一次，最多 16 个，避免刷屏。 */
static void LogSetVolCaller(void *self, LONG v)
{
    static DWORD seen[16];
    static int nseen;
    void *ra;
    DWORD rva;
    int i;

    if (!g_verbose || !g_exe) return;
    ra = _ReturnAddress();
    rva = (DWORD)((BYTE *)ra - (BYTE *)g_exe);
    if (rva >= 0x180000) return;
    for (i = 0; i < nseen; i++) if (seen[i] == rva) return;
    if (nseen >= 16) return;
    seen[nseen++] = rva;
    {
        char b[72];
        wsprintfA(b, "v=%d buf=%p seen=%d", (int)v, self, nseen);
        QLog("DSVOLRA", (int)rva, b);
    }
}

static HRESULT __stdcall ProbeSetVol(void *self, LONG v)
{
    PFN_SETLONG f = (PFN_SETLONG)OrigOf(self, 15);
    ProbeStack("DSVOL", (int)v);
    LogSetVolCaller(self, v);
    if (g_chSeed && g_seedGrp >= 0 && g_seedBuf && self == g_seedBuf) {
        int pct = ReadVoicePct();
        int comp = (int)v - (int)PctToDsVol(pct);
        char m5[80];
        if (g_seedGrp < CHARA_MAX) {
            g_charaComp[g_seedGrp] = comp;
            g_charaCompOk[g_seedGrp] = 1;
        }
        wsprintfA(m5, "grp=%d pct=%d asked=%d comp=%d", g_seedGrp, pct, (int)v, comp);
        QLog("CHARASEED", comp, m5);
        v = -10000;                 /* 预热语音自己不要出声 */
        g_seedGrp = -1;
        g_seedBuf = NULL;
    }
    if (g_ourBuf && (GetTickCount() - (DWORD)g_ourTick) > 4000) g_ourBuf = NULL;
    if (g_ourBuf && self == g_ourBuf) {
        LONG want = DesiredPzVol();
        /* 诊断：把引擎给**我们这条 pz 缓冲**的原始值记下来，和"我们自己算的"并排。
           用途：判断引擎到底会不会给 pz 语音算角色分量（它给原生语音算）。
           engine == 音声滑条值 → 引擎没算角色；engine 比音声小 → 引擎算了角色。 */
        if (g_verbose && v != 0) {
            char m6[80];
            wsprintfA(m6, "engine=%d ours=%d base=%d id=%.8s",
                      (int)v, (int)want, (int)PctToDsVol(ReadVoicePct() >= 0 ? ReadVoicePct() : 100),
                      g_pzOrigId);
            QLog("PZVOLASK", (int)v, m6);
        }
        if (v != want) {
            char m3[96];
            wsprintfA(m3, "engine-asked=%d -> forced=%d", (int)v, (int)want);
            QLog("PZVOLFIX", (int)want, m3);
            v = want;
        }
    }
    if (IsVoiceBuf(self)) {
        g_lastVoiceVol = v; g_lastVoiceVolOk = 1;
        /* 「登場人物別音声」**校验用**观察（不再是主数据源 —— 现在直接读引擎那 8 个值）。
           引擎给**它自己那条**语音设的音量里含角色分量，这里把引擎实测的 delta 和
           "按位域算出来的 delta"并排打出来（CHARA-CHK），两边必须相等；
           顺便把观测表更新一下，作为"直读不可用"时的退路。
           跳过 -10000（静音/预热）——那种值不含角色信息。 */
        if (v != -10000 && g_chanPrefix[0] &&
            (GetTickCount() - (DWORD)g_chanTick) < 400) {
            int pct2 = ReadVoicePct();
            int grp = g_chanId[0] ? GroupOfId(g_chanId) : GroupOfPrefix(g_chanPrefix), i, found = 0;
            if (pct2 >= 0 && grp >= 0) {
                LONG base2 = PctToDsVol(pct2);
                LONG delta = (LONG)v - base2;
                if (delta > 2000) delta = 2000;        /* 正增益夹一下，别放大引擎的怪值 */
                if (delta < -9900) delta = -9900;
                for (i = 0; i < g_charaVolN; i++)
                    if (g_charaVol[i].grp == grp) { g_charaVol[i].vol = delta; found = 1; break; }
                if (!found && g_charaVolN < CHARVOL_MAX) {
                    g_charaVol[g_charaVolN].grp = grp;
                    g_charaVol[g_charaVolN].vol = delta;
                    g_charaVolN++;
                }
                if (g_verbose) {
                    int cval = 0, cidx = -1, cscale = 2;
                    int dpct = CharaDeltaPct(g_chanId[0] ? g_chanId : g_chanPrefix,
                                             &cval, &cidx, &cscale);
                    char mc[120];
                    wsprintfA(mc, "id=%.8s grp=%d engine=%d base=%d delta=%d",
                              g_chanId, grp, (int)v, (int)base2, (int)delta);
                    QLog("CHARAVOL", found ? 1 : 2, mc);
                    /* 位域推算 vs 引擎实测：相等才说明「直接读」这条路是对的 */
                    if (cidx >= 0) {
                        char mcc[120];
                        wsprintfA(mcc, "id=%.8s idx=%d val=%d x%d => %d (engine %d)%s",
                                  g_chanId, cidx, cval, cscale, dpct * 100, (int)delta,
                                  (dpct * 100 == (int)delta) ? "" : "  <<< MISMATCH");
                        QLog("CHARA-CHK", dpct * 100, mcc);
                    }
                    (void)dpct;
                }
            }
        }
        if (g_verbose) {
            char mv[64];
            wsprintfA(mv, "buf=%p pct=%d", self, ReadVoicePct());
            QLog("VOICEVOL", (int)v, mv);
        }
    }
    if (!f) return (HRESULT)0x80004005L;
    return f(self, v);
}

/* ---------- 混音流观察的辅助 ---------------------------------------------- */

/* 该地址"最近一次创建"的那条登记（地址被复用后 seq 会变新） */
static BUFREG *RegFind(void *buf)
{
    int i;
    BUFREG *best = NULL;

    if (!buf) return NULL;
    for (i = 0; i < g_regN; i++) {
        if (g_reg[i].buf != buf) continue;
        if (!best || g_reg[i].seq > best->seq) best = &g_reg[i];
    }
    return best;
}

/* 新建缓冲时登记；同一地址就地改写（= 地址复用），返回新的创建序号 */
static DWORD RegAdd(void *buf, const DWORD *d, const WORD *fmt)
{
    BUFREG *r;
    int i, slot = -1;
    DWORD seq;

    if (!buf) return 0;
    seq = ++g_bufSeq;
    for (i = 0; i < g_regN; i++)
        if (g_reg[i].buf == buf) { slot = i; break; }
    if (slot < 0) {
        if (g_regN < BUFREG_MAX) slot = g_regN++;
        else {                                          /* 满了：挤掉最老的一条 */
            slot = 0;
            for (i = 1; i < g_regN; i++)
                if (g_reg[i].seq < g_reg[slot].seq) slot = i;
        }
    }
    r = &g_reg[slot];
    r->buf   = buf;
    r->seq   = seq;
    r->bytes = d ? d[2] : 0;
    r->flags = d ? d[1] : 0;
    r->tag   = fmt ? fmt[0] : 0;
    r->ch    = fmt ? fmt[1] : 0;
    r->rate  = fmt ? fmt[2] : 0;
    r->bits  = fmt ? fmt[7] : 0;
    r->born  = GetTickCount();
    r->locks = 0;
    r->kind  = (fmt && fmt[1] == 2 && fmt[2] == 44100) ? BUFK_MIX
             : (fmt && fmt[1] == 1 && fmt[2] == 22050) ? BUFK_VOICE
             : BUFK_OTHER;
    return seq;
}

/* 整段的 RMS / 峰值（16bit 采样），不是抽几块估的 */
static int PcmRms(const void *p, DWORD len)
{
    const short *s = (const short *)p;
    DWORD i, k;

    if (!p || len < 2) return -1;
    k = len / 2;
    {
        double acc = 0;
        for (i = 0; i < k; i++) { double v = (double)s[i]; acc += v * v; }
        return (int)sqrt(acc / k);
    }
}

static int PcmPeak(const void *p, DWORD len)
{
    const short *s = (const short *)p;
    DWORD i, k;
    int pk = 0;

    if (!p || len < 2) return -1;
    k = len / 2;
    for (i = 0; i < k; i++) {
        int v = s[i];
        if (v < 0) v = -v;
        if (v > pk) pk = v;
    }
    return pk;
}

/* 把锁到的这一段原样写文件：%TEMP%\JPVoice.mix\<ms>_s<seq>_o<off>_n<len>.raw
   文件名自带时刻/序号/偏移，离线脚本按名字排序即可还原时间线。
   44.1kHz 立体声 16bit（s16le 交织），无文件头。 */
static void MixDump(DWORD seq, DWORD off, const void *p, DWORD len)
{
    char dir[MAX_PATH], path[MAX_PATH];
    HANDLE h;
    DWORD w = 0, n;

    if (!g_mixDump || !p || len == 0) return;
    if (g_mixDumpBytes >= MIXDUMP_LIMIT) return;
    if (len > MIXDUMP_LIMIT - g_mixDumpBytes) len = MIXDUMP_LIMIT - g_mixDumpBytes;

    lstrcpynA(dir, g_logPath, MAX_PATH);
    n = (DWORD)lstrlenA(dir);
    while (n > 0 && dir[n - 1] != '\\' && dir[n - 1] != '/') n--;
    dir[n] = 0;
    lstrcatA(dir, "JPVoice.mix");
    CreateDirectoryA(dir, NULL);

    wsprintfA(path, "%s\\%lu_s%lu_o%lu_n%lu.raw", dir,
              (unsigned long)(GetTickCount() - g_t0),
              (unsigned long)seq, (unsigned long)off, (unsigned long)len);
    h = CreateFileA(path, GENERIC_WRITE, FILE_SHARE_READ, NULL, CREATE_ALWAYS,
                    FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return;
    if (WriteFile(h, p, len, &w, NULL)) g_mixDumpBytes += w;
    CloseHandle(h);
}

/* 引擎填给我们的那块缓冲，整段落盘：%TEMP%\JPVoice.mix\pz_<ms>_n<len>.raw
   （s16le，采样率见日志里的 DSREG rate=）。跟包里那条录音逐字节比对，
   就能判断"多出来的声音"是不是引擎填进我们缓冲里的残留。 */
static void PzDump(const void *p, DWORD len)
{
    char dir[MAX_PATH], path[MAX_PATH];
    HANDLE h;
    DWORD w = 0, n;

    if (!g_pzDump || !p || len == 0) return;
    if (g_pzDumpBytes >= MIXDUMP_LIMIT) return;
    if (len > MIXDUMP_LIMIT - g_pzDumpBytes) len = MIXDUMP_LIMIT - g_pzDumpBytes;

    lstrcpynA(dir, g_logPath, MAX_PATH);
    n = (DWORD)lstrlenA(dir);
    while (n > 0 && dir[n - 1] != '\\' && dir[n - 1] != '/') n--;
    dir[n] = 0;
    lstrcatA(dir, "JPVoice.mix");
    CreateDirectoryA(dir, NULL);

    wsprintfA(path, "%s\\pz_%lu%s_n%lu.raw", dir,
              (unsigned long)(GetTickCount() - g_t0), g_pzSuffix, (unsigned long)len);
    h = CreateFileA(path, GENERIC_WRITE, FILE_SHARE_READ, NULL, CREATE_ALWAYS,
                    FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return;
    if (WriteFile(h, p, len, &w, NULL)) g_pzDumpBytes += w;
    CloseHandle(h);
    QLog("PZDUMP", (int)len, path);
}

/* 播放后再过一会儿重新读一次这块缓冲：如果引擎是"先写一段、后面用缓存指针接着写"，
   延时快照就能看到尾巴上最终是什么；如果一直是上一条的残留，那就是真的没写。 */
static void SnapshotOurBuffer(const char *suffix)
{
    PFN_LOCK lk;
    void **bvt;
    PFN_UNLOCK ul;
    BUFREG *r;
    DWORD bytes;
    void *p1 = NULL, *p2 = NULL;
    DWORD l1 = 0, l2 = 0;

    if (!g_pzDump || !g_ourBuf) return;
    /* 先问登记表，再去解引用：地址可能已经被引擎回收/复用。
       登记表里最新一条的字节数必须还是我们那次看到的，否则不碰。 */
    r = RegFind(g_ourBuf);
    if (!r || !r->bytes || r->bytes != (DWORD)g_ourBytes) { g_ourBuf = NULL; return; }
    bytes = r->bytes;
    lk = (PFN_LOCK)OrigOf(g_ourBuf, 11);
    if (!lk) return;
    bvt = *(void ***)g_ourBuf;
    ul = (bvt && bvt[19]) ? (PFN_UNLOCK)bvt[19] : NULL;

    if (SUCCEEDED(lk(g_ourBuf, 0, bytes, &p1, &l1, &p2, &l2, 0))) {
        g_pzSuffix = suffix;
        if (p1 && l1) PzDump(p1, l1);
        if (p2 && l2) PzDump(p2, l2);
        g_pzSuffix = "";
        if (ul) ul(g_ourBuf, p1, l1, p2, l2);
    }
}

static HRESULT __stdcall ProbeLockM(void *self, DWORD o, DWORD n, void **p1, DWORD *l1,
                                    void **p2, DWORD *l2, DWORD fl)
{
    PFN_LOCK f = (PFN_LOCK)OrigOf(self, 11);
    HRESULT hr;
    ProbeStack("DSLOCK", (int)n);
    if (!f) return (HRESULT)0x80004005L;
    hr = f(self, o, n, p1, l1, p2, l2, fl);
    {
        /* 混音流按"该地址最近一次创建"的快照识别：地址被复用后 kind 会变成
           voice/other，就不会再把我们的语音缓冲误判成混音流。 */
        BUFREG *r = RegFind(self);
        if (r && r->kind == BUFK_MIX && g_watchTick &&
            (GetTickCount() - (DWORD)g_watchTick) < MIX_WATCH_MS) {
            void *q1 = (p1 && *p1) ? *p1 : NULL;
            void *q2 = (p2 && *p2) ? *p2 : NULL;
            DWORD n1 = (q1 && l1) ? *l1 : 0;
            DWORD n2 = (q2 && l2) ? *l2 : 0;
            if (n1 || n2) {
                char mm[256];
                r->locks++;
                wsprintfA(mm,
                    "seq=%lu bytes=%lu lock=%lu+%lu off=%lu rms=%d/%d peak=%d/%d locks=%lu dump=%s",
                    (unsigned long)r->seq, (unsigned long)r->bytes,
                    (unsigned long)n1, (unsigned long)n2, (unsigned long)o,
                    PcmRms(q1, n1), PcmRms(q2, n2), PcmPeak(q1, n1), PcmPeak(q2, n2),
                    (unsigned long)r->locks, g_mixDump ? "on" : "off");
                QLog("MIX", (int)(GetTickCount() - (DWORD)g_watchTick), mm);
                /* 整段落盘（不是抽 16 块包络）：一次 Lock 通常就是一整秒 */
                MixDump(r->seq, o, q1, n1);
                MixDump(r->seq, o + n1, q2, n2);
            }
        }
    }
    {
        /* 盲区排查：除了我们自己的缓冲和 44.1k 混音流，还有没有别的东西在持续 Lock？
           引擎要是自己把声音软件混进某条缓冲，Play 钩子看不到它，只有 Lock 能看见。
           每 500ms 最多记一条。 */
        static DWORD lastTick;
        DWORD nowt = GetTickCount();
        BUFREG *r2 = RegFind(self);
        if (self != g_ourBuf && (!r2 || r2->kind != BUFK_MIX) &&
            (nowt - lastTick) > 500 && p1 && *p1 && l1 && *l1) {
            char mz[176];
            lastTick = nowt;
            wsprintfA(mz, "seq=%lu kind=%d bytes=%lu ch=%u rate=%u n=%lu rms=%d",
                      r2 ? (unsigned long)r2->seq : 0UL,
                      r2 ? r2->kind : -1,
                      r2 ? (unsigned long)r2->bytes : 0UL,
                      r2 ? (unsigned)r2->ch : 0,
                      r2 ? (unsigned)r2->rate : 0,
                      (unsigned long)*l1, PcmRms(*p1, *l1));
            QLog("DSLOCKREG", (int)(nowt - g_t0), mz);
        }
    }
    if (self == g_ourBuf && p1 && *p1 && l1 && *l1) {
        /* 记下引擎拿到的那块内存：Unlock 时再读一次才是真正填好的 PCM */
        g_pzLockP1 = *p1;
        g_pzLockL1 = *l1;
        /* 诊断：看引擎填完之后，缓冲里"我们数据之后"还有没有残留音频 */
        BYTE *b = (BYTE *)*p1;
        DWORD ln = *l1, i, k = 0;
        double acc = 0;
        DWORD start = ln > 4096 ? ln - 4096 : 0;
        for (i = start; i + 1 < ln; i += 2) {
            short v = (short)(b[i] | (b[i + 1] << 8));
            acc += (double)v * v;
            k++;
        }
        if (k) {
            char m6[128];
            int rms = (int)sqrt(acc / k);
            int rms2 = -1;
            /* 二次缓冲（p2/l2）也量一下：DirectSound 常在回绕时锁两段，
               只量第一段会漏掉真正在末尾播放的那部分 */
            if (p2 && *p2 && l2 && *l2) {
                BYTE *b2 = (BYTE *)*p2;
                DWORD ln2 = *l2, j, k2 = 0;
                double acc2 = 0;
                DWORD st2 = ln2 > 4096 ? ln2 - 4096 : 0;
                for (j = st2; j + 1 < ln2; j += 2) {
                    short v = (short)(b2[j] | (b2[j + 1] << 8));
                    acc2 += (double)v * v;
                    k2++;
                }
                if (k2) rms2 = (int)sqrt(acc2 / k2);
            }
            wsprintfA(m6, "locked=%u(+%u) tailrms=%d tailrms2=%d", (unsigned)ln,
                      (unsigned)((l2 && *l2) ? *l2 : 0), rms, rms2);
            QLog("PZTAIL", rms, m6);
        }
    }
    if (self == g_ourBuf) {
        /* 引擎填完数据后再设一次：它内部缓存了 SetVolume 指针，
           建缓冲时设的值可能被它随后的调用盖掉 */
        PFN_SETLONG sv = (PFN_SETLONG)OrigOf(self, 15);
        if (sv) {
            LONG vol = g_pzVolIni ? g_pzVolIni : g_ourVol;
            char m2[96];
            sv(self, vol);
            wsprintfA(m2, "lock-reapply vol=%d", (int)vol);
            QLog("PZVOLLOCK", (int)vol, m2);
        }
    }
    return hr;
}

static void PatchBufferVtable(void *buf)
{
    void **vt;
    DWORD old;
    int i, k;
    static const int slots[6] = { 11, 12, 13, 15, 18, 19 };
    void *repl[6];
    char msg[96];

    if (!buf) return;
    vt = *(void ***)buf;
    if (!vt || !vt[12]) return;
    for (i = 0; i < g_vtN && i < 8; i++)
        if (g_vt[i] == (void *)vt) return;              /* already patched */
    if (g_vtN >= 8) return;

    repl[0] = (void *)ProbeLockM;
    repl[1] = (void *)ProbePlay;
    repl[2] = (void *)ProbeSetPos;
    repl[3] = (void *)ProbeSetVol;
    repl[4] = (void *)ProbeStop;
    repl[5] = (void *)ProbeUnlock;

    if (!VirtualProtect(vt, 32 * sizeof(void *), PAGE_READWRITE, &old)) return;
    g_vt[g_vtN] = (void *)vt;
    for (k = 0; k < 6; k++) {
        g_orig[g_vtN][slots[k]] = vt[slots[k]];
        vt[slots[k]] = repl[k];
    }
    VirtualProtect(vt, 32 * sizeof(void *), old, &old);
    g_vtN++;

    wsprintfA(msg, "vtable %p slots Lock/Play/SetPos/SetVol/Stop/Unlock", (void *)vt);
    QLog("PROBE", 2, msg);
}

static HRESULT __stdcall ProbeCSB(void *self, const void *desc, void **buf, void *outer)
{
    HRESULT hr;
    PFN_CSB f = g_realCSB;

    if (!f) return (HRESULT)0x80004005L;
    hr = f(self, desc, buf, outer);
    if (SUCCEEDED(hr) && buf && *buf) {
        const DWORD *d = (const DWORD *)desc;           /* dwSize,dwFlags,dwBufferBytes,dwReserved */
        const WORD *fmt = (const WORD *)*(const void **)((const BYTE *)desc + 16);
        char msg[128];
        if (fmt)
            wsprintfA(msg, "bytes=%u flags=%X tag=%u ch=%u rate=%u bits=%u",
                      (unsigned)d[2], (unsigned)d[1],
                      (unsigned)fmt[0], (unsigned)fmt[1], (unsigned)fmt[2], (unsigned)fmt[7]);
        else
            wsprintfA(msg, "bytes=%u flags=%X fmt=null", (unsigned)d[2], (unsigned)d[1]);
        if (g_probe) QLog("DSBUF", (int)(INT_PTR)*buf, msg);
        if (g_seedGrp >= 0 && (GetTickCount() - (DWORD)g_seedTick) < 800) g_seedBuf = *buf;
        PatchBufferVtable(*buf);
        {
            /* 登记"这一时刻这个地址上是什么缓冲"—— 地址复用后序号会变，
               Lock 时按最新那条判断就不会误判。 */
            DWORD seq = RegAdd(*buf, d, fmt);
            const char *kn = "other";
            char m8[128];
            if (fmt && fmt[1] == 2 && fmt[2] == 44100) kn = "mix";
            else if (fmt && fmt[1] == 1 && fmt[2] == 22050) kn = "voice";
            wsprintfA(m8, "seq=%lu addr=%p kind=%s bytes=%u ch=%u rate=%u",
                      (unsigned long)seq, *buf, kn, (unsigned)d[2],
                      (unsigned)(fmt ? fmt[1] : 0), (unsigned)(fmt ? fmt[2] : 0));
            if (g_verbose) QLog("DSREG", (int)seq, m8);
        }
        if (fmt && fmt[1] == 1 && fmt[2] == 22050 && g_voiceBufN < VOICEBUF_MAX)
            g_voiceBufs[g_voiceBufN++] = *buf;          /* 引擎自己的语音缓冲 */
        if (fmt && fmt[1] == 1 && g_pzWanted &&
            (GetTickCount() - (DWORD)g_pzWanted) < 800) {
            LONG vol = DesiredPzVol();
            if (g_verbose) {
                char mv[72];
                wsprintfA(mv, "pct=%d dsvol=%d id=%.8s", ReadVoicePct(), (int)vol, g_pzOrigId);
                QLog("PZVOLPCT", (int)vol, mv);
            }
            PFN_SETLONG sv = (PFN_SETLONG)OrigOf(*buf, 15);
            if (sv) {
                char m2[128];
                HRESULT hr2;
                LONG back = -12345;
                void **bvt = *(void ***)*buf;
                PFN_SETLONG gv = (bvt && bvt[6]) ? (PFN_SETLONG)bvt[6] : NULL;   /* 6=GetVolume */
                wsprintfA(m2, "bytes=%u vol=%d", (unsigned)d[2], (int)vol);
                QLog("PZVOL", (int)vol, m2);
                g_ourVol = vol;
                hr2 = sv(*buf, vol);
                if (gv) gv(*buf, (LONG)(INT_PTR)&back);   /* GetVolume(LPLONG) */
                wsprintfA(m2, "set hr=%X readback=%d buf=%p", (unsigned)hr2, (int)back, *buf);
                QLog("PZVOLCHK", (int)back, m2);
                g_ourBuf = *buf;      /* 记住：等引擎填完数据后（Lock）再设一次 */
                g_ourBytes = d[2];
                g_prevBuf = *buf;
                g_ourTick = (LONG)GetTickCount();

                /* ---- 尾音修复 ----------------------------------------------------
                   引擎只把它解码出来的样本写进缓冲，写不满的部分就留着这块内存
                   上一任主人的 PCM（实测：尾巴上逐样本等于上一条语音的同一段，
                   听起来就是"另一个角色的声音"）。缓冲此刻刚建好、还没播放，
                   先整块清零，残留就变成静音了。 */
                {
                    PFN_LOCK lk0 = (PFN_LOCK)OrigOf(*buf, 11);
                    void **bvt0 = *(void ***)*buf;
                    PFN_UNLOCK ul0 = (bvt0 && bvt0[19]) ? (PFN_UNLOCK)bvt0[19] : NULL;
                    void *q1 = NULL, *q2 = NULL;
                    DWORD m1 = 0, m2b = 0;
                    if (lk0 && ul0 && SUCCEEDED(lk0(*buf, 0, d[2], &q1, &m1, &q2, &m2b, 0))) {
                        if (q1 && m1) ZeroMemory(q1, m1);
                        if (q2 && m2b) ZeroMemory(q2, m2b);
                        ul0(*buf, q1, m1, q2, m2b);
                        QLog("PZZERO", (int)d[2], "wiped stale tail");
                    }
                }
            }
            g_pzWanted = 0;
        } else if (fmt && fmt[1] == 1 && fmt[2] == 48000 && d[2] >= 4) {
            /* §3.1 修法二（2026-12-13 深夜）：**追忆里点 ♪ 这条路不经过 g_pzWanted**，
               所以以前从来没清过。实机证据（录下真实输出 + PZBUF）：
               点「…………」时引擎没有把这块 76,696 字节的缓冲写满 —— 末尾 50ms 的
               rms 是 **2446**，而我们那条录音的真尾巴是 **0**；多出来的那截正是
               DirectSound 回收时留下的旧 PCM（录音里对上一条的相关 0.99，
               位置是上一条的 0.5~0.7 秒 = 用户说的"比较靠前的一小段重复"）。
               原生通道一直靠上面那个 PZZERO 挡着（所以正文里从来没这毛病），
               这里对 pz 格式（48kHz 单声道、引擎自己的语音是 22.05k）补一份。 */
            PFN_LOCK lk0 = (PFN_LOCK)OrigOf(*buf, 11);
            void **bvt0 = *(void ***)*buf;
            PFN_UNLOCK ul0 = (bvt0 && bvt0[19]) ? (PFN_UNLOCK)bvt0[19] : NULL;
            void *q1 = NULL, *q2 = NULL;
            DWORD m1 = 0, m2b = 0;
            if (lk0 && ul0 && SUCCEEDED(lk0(*buf, 0, d[2], &q1, &m1, &q2, &m2b, 0))) {
                if (q1 && m1) ZeroMemory(q1, m1);
                if (q2 && m2b) ZeroMemory(q2, m2b);
                ul0(*buf, q1, m1, q2, m2b);
                QLog("PZZERO2", (int)d[2], "wiped at create (backlog note path)");
            }
        }
    }
    return hr;
}

static void PatchDsVtable(void *ds)
{
    void **vt;
    DWORD old;

    if (!ds) return;
    vt = *(void ***)ds;
    if (!vt || !vt[3]) return;
    if (vt[3] == (void *)ProbeCSB) return;
    if (!VirtualProtect(&vt[3], sizeof(void *), PAGE_READWRITE, &old)) return;
    g_realCSB = (PFN_CSB)vt[3];
    vt[3] = (void *)ProbeCSB;
    VirtualProtect(&vt[3], sizeof(void *), old, &old);
    if (g_probe) QLog("PROBE", 3, "IDirectSound::CreateSoundBuffer");
}

static HRESULT WINAPI ProbeDSC8(const GUID *guid, void **ds, void *outer)
{
    HRESULT hr = g_realDSC8(guid, ds, outer);
    if (SUCCEEDED(hr) && ds && *ds) PatchDsVtable(*ds);
    return hr;
}

static void InstallDsProbe(void)
{
    BYTE *base = (BYTE *)g_exe;
    IMAGE_DOS_HEADER *dos;
    IMAGE_NT_HEADERS *nt;
    IMAGE_IMPORT_DESCRIPTOR *imp;

    if (g_safe) { QLog("SAFE", 0, "ds hooks skipped"); return; }
    if (g_dshook == 0) { QLog("DSHOOK", 0, "off"); return; }
    if (g_dshook < 0 && !g_probe && !g_native && !g_stopNative) return;
    if (!base) return;
    dos = (IMAGE_DOS_HEADER *)base;
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) return;
    nt = (IMAGE_NT_HEADERS *)(base + dos->e_lfanew);

    imp = (IMAGE_IMPORT_DESCRIPTOR *)(base +
        nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT].VirtualAddress);
    while (imp->Name) {
        const char *mod = (const char *)(base + imp->Name);
        if (lstrcmpiA(mod, "DSOUND.dll") == 0) {
            IMAGE_THUNK_DATA *ft = (IMAGE_THUNK_DATA *)(base + imp->FirstThunk);
            IMAGE_THUNK_DATA *on = imp->OriginalFirstThunk ?
                (IMAGE_THUNK_DATA *)(base + imp->OriginalFirstThunk) : NULL;
            for (; ft->u1.Function; ft++, on = on ? on + 1 : NULL) {
                DWORD old;
                /* DSOUND.dll ordinal 11 == DirectSoundCreate8 */
                if (!on || !(on->u1.Ordinal & IMAGE_ORDINAL_FLAG)) continue;
                if ((on->u1.Ordinal & 0xFFFF) != 11) continue;
                g_realDSC8 = (PFN_DSC8)ft->u1.Function;
                if (!g_realDSC8) break;
                if (VirtualProtect(ft, sizeof(*ft), PAGE_READWRITE, &old)) {
                    ft->u1.Function = (ULONG_PTR)ProbeDSC8;
                    VirtualProtect(ft, sizeof(*ft), old, &old);
                    QLog("PROBE", 4, "DirectSoundCreate8");
                }
                break;
            }
        }
        imp++;
    }
}

/* 根治①（route B）：把引擎 0x4ffb40 读 Ogg 的固定 64 字节截断改成 0（读满整条流）。
   只改一个 imm8；配合 PatchDecEos 把 EOS 页在 pagein 前拦下，故读满也不会解出
   EOS 页的 padding。字节级自证：0x4ffd30 `sub edi,0x5c`(83 ef 5c) → `sub edi,0x1c`。 */
static void PatchOggRead(void)
{
    BYTE *base = (BYTE *)g_exe;
    BYTE *p;
    DWORD old;

    if (!g_oggFix) { QLog("OGGPATCH", 0, "disabled (oggfix=0)"); return; }
    if (!base || RVA_OGGREAD + 4 >= ImageSize(g_exe)) return;
    p = base + RVA_OGGREAD;
    if (p[0] != 0x5c || p[-1] != 0xef || p[-2] != 0x83) {
        QLog("OGGPATCH", 0, "unexpected bytes (no patch)");
        return;
    }
    if (!VirtualProtect(p, 1, PAGE_EXECUTE_READWRITE, &old)) return;
    p[0] = 0x1c;                       /* sub edi,0x5c -> sub edi,0x1c：截断 64→0 */
    VirtualProtect(p, 1, old, &old);
    FlushInstructionCache(GetCurrentProcess(), p, 1);
    QLog("OGGPATCH", 1, "Ogg read truncation 64->0 (EOS gated in decoder)");
}

/* 根治②（route B）：把 0x522d70 解码器的 EOS 判断从"解完一页之后"(0x522f5d)
   提前到"读页成功之后、pagein 之前"。这样读满 Ogg 时 EOS 页虽被读进页缓冲，
   但不会 pagein/解包 → EOS 页的静音 padding 不被解 → 长句不溢出、短句解满。
   ebx 此刻仍是页缓冲指针 [esi+0x1a0]（0x522d8a lea ebx,[esi+0x1a0] 设置，
   0x525d80 调用不破坏 ebx）。cave 里：
     test byte ptr [ebx+5],4   ; 页头 flags bit2 = EOS
     jne 0x522fd2              ; EOS → 直接结束处理
     jmp 0x522db3              ; 非 EOS → pagein */
static void PatchDecEos(void)
{
    static const BYTE sigStub[8]  = { 0xCC,0xCC,0xCC,0xCC,0xCC,0xCC,0xCC,0xCC };
    static const BYTE sigCave[15] = { 0xCC,0xCC,0xCC,0xCC,0xCC,0xCC,0xCC,0xCC,
                                      0xCC,0xCC,0xCC,0xCC,0xCC,0xCC,0xCC };
    BYTE *base = (BYTE *)g_exe;
    BYTE *jns, *stub, *cave;
    DWORD old;

    if (!g_oggFix) { QLog("DECEOS", 0, "disabled (oggfix=0)"); return; }
    if (!base || RVA_DEC_CAVE + 15 >= ImageSize(g_exe)) return;

    jns  = base + RVA_DEC_JNS;
    stub = base + RVA_DEC_STUB;
    cave = base + RVA_DEC_CAVE;

    if (jns[0] != 0x79 || jns[1] != 0x0D) { QLog("DECEOS", 0, "jns mismatch (no patch)"); return; }
    if (!SameBytes(stub, sigStub, 8))      { QLog("DECEOS", 0, "stub mismatch (no patch)"); return; }
    if (!SameBytes(cave, sigCave, 15))     { QLog("DECEOS", 0, "cave mismatch (no patch)"); return; }

    /* 1) 0x522da4: `jns +0x0D` → `jns 0x522d68`（rel8 = -0x3E = 0xC2） */
    if (!VirtualProtect(jns, 2, PAGE_EXECUTE_READWRITE, &old)) return;
    jns[1] = 0xC2;
    VirtualProtect(jns, 2, old, &old);
    FlushInstructionCache(GetCurrentProcess(), jns, 2);

    /* 2) 0x522d68: `jmp cave`（5 字节近跳，其余保持 int3） */
    if (!VirtualProtect(stub, 5, PAGE_EXECUTE_READWRITE, &old)) return;
    stub[0] = 0xE9;
    *(INT32 *)(stub + 1) = (INT32)(cave - (stub + 5));
    VirtualProtect(stub, 5, old, &old);
    FlushInstructionCache(GetCurrentProcess(), stub, 5);

    /* 3) cave: test [ebx+5],4 ; jne 0x522fd2 ; jmp 0x522db3 */
    if (!VirtualProtect(cave, 15, PAGE_EXECUTE_READWRITE, &old)) return;
    cave[0] = 0xF6; cave[1] = 0x43; cave[2] = 0x05; cave[3] = 0x04;
    cave[4] = 0x0F; cave[5] = 0x85;
    *(INT32 *)(cave + 6) = (INT32)((base + RVA_DEC_END) - (cave + 10));
    cave[10] = 0xE9;
    *(INT32 *)(cave + 11) = (INT32)((base + RVA_DEC_PAGEIN) - (cave + 15));
    VirtualProtect(cave, 15, old, &old);
    FlushInstructionCache(GetCurrentProcess(), cave, 15);

    QLog("DECEOS", 1, "EOS check moved before pagein");
}

/* route B 补充（方案 C）：解码前 memset(dp,0,data) 清零。
   pz.vpk 那 199 条 data<granule 已在离线改成 data=granule（padding 实测静音），
   所以读满 + EOS 提前后解码 = granule = data，不越界，不用设 pcm_total、不用加大缓冲。
   这里 memset 只为原生包（data=EOS granule>last_non）尾部未解出的部分保持静音。
   cave 放 0x40bf74（28 字节 int3），rel32 固定（RVA 相对，不受 ASLR 影响）。 */
static void PatchDecZero(void)
{
    static const BYTE sigJmp[5]  = { 0xE8,0xAE,0x2C,0x02,0x00 }; /* call 0x522a00 */
    static const BYTE sigCave[25] = { 0xCC,0xCC,0xCC,0xCC,0xCC,0xCC,0xCC,0xCC,0xCC,
                                      0xCC,0xCC,0xCC,0xCC,0xCC,0xCC,0xCC,0xCC,0xCC,
                                      0xCC,0xCC,0xCC,0xCC,0xCC,0xCC,0xCC };
    static const BYTE caveCode[25] = {
        0x8B,0x45,0xA0,                              /* mov eax,[ebp-0x60] = data_size */
        0x50,                                        /* push eax */
        0x6A,0x00,                                   /* push 0 */
        0x51,                                        /* push ecx = dp */
        0xE8,0xA0,0x0F,0x12,0x00,                    /* call 0x52cf20 (memset) */
        0x83,0xC4,0x0C,                              /* add esp,0xc */
        0xE8,0x78,0x6A,0x11,0x00,                    /* call 0x522a00 (decode) */
        0xE9,0xC5,0x3D,0x0F,0x00,                    /* jmp 0x4ffd52 */
    };
    BYTE *base = (BYTE *)g_exe;
    BYTE *jmp, *cave;
    DWORD old;

    if (!g_oggFix) { QLog("DECZERO", 0, "disabled (oggfix=0)"); return; }
    if (!base || RVA_ZERO_CAVE + 26 >= ImageSize(g_exe)) return;
    jmp  = base + RVA_ZERO_JMP;
    cave = base + RVA_ZERO_CAVE;

    if (!SameBytes(jmp, sigJmp, 5))       { QLog("DECZERO", 0, "call mismatch (no patch)"); return; }
    if (!SameBytes(cave, sigCave, 25))    { QLog("DECZERO", 0, "cave mismatch (no patch)"); return; }

    if (!VirtualProtect(cave, 25, PAGE_EXECUTE_READWRITE, &old)) return;
    memcpy(cave, caveCode, 25);
    VirtualProtect(cave, 25, old, &old);
    FlushInstructionCache(GetCurrentProcess(), cave, 25);

    if (!VirtualProtect(jmp, 5, PAGE_EXECUTE_READWRITE, &old)) return;
    jmp[0] = 0xE9;
    *(INT32 *)(jmp + 1) = (INT32)(cave - (jmp + 5));
    VirtualProtect(jmp, 5, old, &old);
    FlushInstructionCache(GetCurrentProcess(), jmp, 5);

    QLog("DECZERO", 1, "pre-decode memset (data=granule in pz.vpk)");
}

static void InstallHooks(void)
{
    static const BYTE sigPV[12] = { 0x55,0x8B,0xEC,0x57,0x8B,0xF9,0x83,0xBF,0x3C,0x74,0x00,0x00 };
    static const BYTE sigLP[12] = { 0x55,0x8B,0xEC,0x83,0xE4,0xF8,0x81,0xEC,0x3C,0x02,0x00,0x00 };
    static const BYTE sigPC[12] = { 0x55,0x8B,0xEC,0x83,0xE4,0xF8,0x81,0xEC,0x2C,0x01,0x00,0x00 };
    BYTE *base = (BYTE *)g_exe;
    DWORD img = ImageSize(g_exe);
    LONG mask = 0;

    /* the three entry hooks only observe; nothing in the patch needs them, and
       a wrong guess about one of those functions takes the game down, so they
       stay off unless JPVoice.ini asks for them (hooks=1) */
    if (!g_hooks) {
        QLog("HOOKS", 0, "disabled (hooks=0)");
        return;
    }

    /* never touch an address outside the main module: the host process of the
       offline self test has none of these RVAs, and reading past the image faults */
    if (img == 0 || RVA_PLAYVOICE + 16 >= img || RVA_LOADPACK + 16 >= img ||
        RVA_PLAYCHAN + 16 >= img) {
        QLog("HOOKS", 0, "not the game image");
        return;
    }

    g_tgPV = base + RVA_PLAYVOICE;
    g_tgLP = base + RVA_LOADPACK;
    g_tgPC = base + RVA_PLAYCHAN;

    if (!SameBytes(g_tgPV, sigPV, 12)) {
        QLog("MISMATCH", RVA_PLAYVOICE, "PlayVoice");
        g_tgPV = NULL;
    }
    if (!SameBytes(g_tgLP, sigLP, 12)) {
        QLog("MISMATCH", RVA_LOADPACK, "LoadVoicePack");
        g_tgLP = NULL;
    }
    if (!SameBytes(g_tgPC, sigPC, 12)) {
        QLog("MISMATCH", RVA_PLAYCHAN, "PlayChannel");
        g_tgPC = NULL;
    }

    if (g_tgPV) {
        g_trPV = MakeTramp(g_tgPV, PATCH_LEN);
        if (g_trPV && g_hookPV && PatchEntry(g_tgPV, (void *)JV_HookPV, sigPV, 12)) mask |= 1;
    }
    if (g_tgLP) {
        g_trLP = MakeTramp(g_tgLP, PATCH_LEN);
        if (g_trLP && g_hookLP && PatchEntry(g_tgLP, (void *)JV_HookLP, sigLP, 12)) mask |= 2;
    }
    if (g_tgPC) {
        g_trPC = MakeTramp(g_tgPC, PATCH_LEN);
        if (g_trPC && g_hookPC && PatchEntry(g_tgPC, (void *)JV_HookPC, sigPC, 12)) mask |= 4;
    }
    if (g_vcprobe && RVA_VOICECMD2 + 16 < img) {
        g_tgVC2 = base + RVA_VOICECMD2;
        if (SameBytes(g_tgVC2, sigVC2, 12)) {
            /* push ebp; mov ebp,esp; sub esp,160h = 9 字节，必须整条抄走 */
            g_trVC2 = MakeTramp(g_tgVC2, 9);
            if (g_trVC2 && PatchEntryN(g_tgVC2, (void *)JV_HookVC2, sigVC2, 12, 9)) mask |= 16;
        } else {
            QLog("MISMATCH", RVA_VOICECMD2, "VoiceCmd2");
        }
    }
    if (g_vcprobe && RVA_VOICECMD + 16 < img) {
        g_tgVC = base + RVA_VOICECMD;
        if (SameBytes(g_tgVC, sigVC, 12)) {
            g_trVC = MakeTramp(g_tgVC, PATCH_LEN);
            if (g_trVC && PatchEntry(g_tgVC, (void *)JV_HookVC, sigVC, 12)) mask |= 8;
        } else {
            QLog("MISMATCH", RVA_VOICECMD, "VoiceCmd");
        }
    }

    /* 记录号：都按 6 字节打补丁（两个前序的前 6 字节正好是指令边界）。
       发布版要的是"按记录号播放"，它只需要**文本合成**这一个钩子，
       所以 recplay=1 就装；消息窗口那个只有探针用（recprobe=1）。 */
    if (g_recProbe || g_recPlay) {
        if (g_recProbe) {
            g_tgREGWIN = base + RVA_MSGWIN;
            if (RVA_MSGWIN + 16 < img && SameBytes(g_tgREGWIN, sigREGWIN, 9)) {
                g_trREGWIN = MakeTramp(g_tgREGWIN, 6);
                if (g_trREGWIN &&
                    PatchEntryN(g_tgREGWIN, (void *)JV_HookMsgWin, sigREGWIN, 9, 6)) mask |= 32;
            } else {
                QLog("MISMATCH", RVA_MSGWIN, "MsgWin");
            }
        }
        g_tgRECCMP = base + RVA_COMPOSE;
        if (RVA_COMPOSE + 16 < img && SameBytes(g_tgRECCMP, sigRECCMP, 12)) {
            g_trRECCMP = MakeTramp(g_tgRECCMP, 6);
            if (g_trRECCMP &&
                PatchEntryN(g_tgRECCMP, (void *)JV_HookCompose, sigRECCMP, 12, 6)) mask |= 64;
        } else {
            QLog("MISMATCH", RVA_COMPOSE, "Compose");
        }
        QLog("RECHOOK", (mask >> 5) & 3, "win/compose hooks (0=none,1=win,3=both)");
    }

    /* 脚本 VM 入口：拿 VM 对象（每行再读 IP，不用热钩子） */
    if (g_vmHook) {
        g_tgVM = base + RVA_VM;
        if (RVA_VM + 16 < img && SameBytes(g_tgVM, sigVM, 9)) {
            g_trVM = MakeTramp(g_tgVM, 9);      /* 前 9 字节正好是三条整指令 */
            if (g_trVM && PatchEntryN(g_tgVM, (void *)JV_HookVM, sigVM, 9, 9)) mask |= 128;
        } else {
            QLog("MISMATCH", RVA_VM, "ScriptVM");
        }
        QLog("VMHOOK", (mask & 128) ? 1 : 0, "script VM entry");
    }

    g_installed = mask;
    QLog("HOOKS", (int)mask, base == (BYTE *)0x400000 ? "base=0x400000" : "base=relocated");

    PatchOggRead();   /* 根治尾音①：Ogg 读截断 64->0（读满） */
    PatchDecEos();    /* 根治尾音②：EOS 判断提前到 pagein 之前 */
    PatchDecZero();   /* 根治尾音③：加大缓冲 + 解码前清零（防越界/原生残留） */

    if (!(mask & 1)) QLog("ERR", 1, "PlayVoice hook failed");
    if (!(mask & 2)) QLog("ERR", 2, "LoadVoicePack hook failed");
    if (!(mask & 4)) QLog("ERR", 4, "PlayChannel hook failed");
}

static void InitOnce(void)
{
    HANDLE h;

    g_t0 = GetTickCount();
    InitializeCriticalSection(&g_cs);
    g_csOk = TRUE;
    InitializeCriticalSection(&g_waveCs);
    g_waveCsOk = TRUE;
    InitializeCriticalSection(&g_textCs);
    g_textCsOk = TRUE;
    InitializeCriticalSection(&g_bgmCs);
    g_bgmCsOk = 1;

    BuildPaths();

    ReadConfig();

    /* 只有 verbose=1 才建日志文件：发布版连空日志都不留 */
    if (g_verbose) {
        h = CreateFileA(g_logPath, GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE,
                        NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
        if (h != INVALID_HANDLE_VALUE) {
            static const char head[] =
                "# JPVoice.log - one line per event: ms<TAB>kind<TAB>arg<TAB>id\r\n"
                "# PV=PlayVoice PC=PlayChannel(real id) PC-EMPTY=placeholder channel\r\n"
                "# LOAD=voice pack hit LOADMISS=missing SUBST=substituted REPLAY=hot key\r\n";
            DWORD w = 0;
            WriteFile(h, head, (DWORD)(sizeof(head) - 1), &w, NULL);
            CloseHandle(h);
        }
    }

    QLog("INIT", 0, g_iniPath[0] ? g_iniPath : "(no ini)");
    /* 探针开着就直接说一声：不然一旦 ini 没读到，实机那一趟就白测了 */
    if (g_blProbe) QLog("BLPROBE", 1, "no audio; log LINE/LP/FR only");
    if (g_recPlay && g_blPlay) QLog("BLPLAY", 1, "backlog scroll-replay ON (blplay=1)");
    else if (g_recPlay) QLog("BLPLAY", 0, "backlog scroll-replay off (blplay=0); click the note to play");
    if (g_blId) QLog("BLID", 1, "engine voice-id writer on (blid=1)");
    {
        char b[300];
        wsprintfA(b, "id=%s wav=%s hotkey=%d hotkey2=%d hotkey3=%d verbose=%d subst=%d seq=%d native=%d mixdump=%d pzdump=%d",
                  g_cfgId, g_cfgWav[0] ? g_cfgWav : "(embedded)",
                  g_hot1, g_hot2, g_hot3, g_verbose, g_subst, g_seqN, g_native, g_mixDump, g_pzDump);
        QLog("CFG", 0, b);
    }
    FlushLog();
    if (g_autoVoice) {
        QLog("STEP", 1, "loadmap");
        FlushLog();
        LoadMap();
        QLog("STEP", 2, "loadidx");
        FlushLog();
        LoadIdx();
        QLog("STEP", 3, "loadpak");
        FlushLog();
        LoadPak();
        LoadIpMap();
        LoadRecs();
        LoadRecVoice();
        QLog("STEP", 4, "done");
        FlushLog();
        {
            char b[MAX_PATH * 2];
            wsprintfA(b, "voice=%s ext=%s minlen=%d window=%d pak=%s",
                      g_voiceDir, g_voiceExt, g_minLen, g_window,
                      g_pakN ? g_pakPath : "(none)");
            QLog("AV-CFG", g_mapN, b);
        }
    }

    LoadBgmPolicy();

    /* 包内容表 + 预热目标：正文第一条补丁语音可能早于履历，必须提前把 pz 包加载进来
       （native=1 时尤其重要，否则第一条是 LOADMISS 静音） */
    LoadPzVtb();

    g_exe = GetModuleHandleW(NULL);
    if (g_exe) {
        /* 记录主模块范围：TXTPTR 的指针是模块内(脚本缓冲)、堆还是栈，
           判读时靠这一行来分类 */
        char b[96];
        wsprintfA(b, "base=%08X size=%X",
                  (unsigned)(DWORD_PTR)g_exe, (unsigned)ImageSize(g_exe));
        QLog("MOD", 0, b);
    }
    LoadCharaTable();
    LoadSeedTable();
    {
        HMODULE nt = GetModuleHandleA("ntdll.dll");
        HMODULE sh = GetModuleHandleW(L"JPShim.dll");
        if (nt) g_btFn = (PFN_BT2)GetProcAddress(nt, "RtlCaptureStackBackTrace");
        if (sh) g_txc = (PFN_TXC)GetProcAddress(sh, "JpShim_TextCaller");
    }
    if (!g_exe) {
        QLog("ERR", 0, "no main module");
        return;
    }
    InstallHooks();
    InstallBgmHooks();
    InstallProbe();
    InstallDsProbe();
    RegisterTextSink();
    FlushLog();

    CloseHandle(CreateThread(NULL, 0, Worker, NULL, 0, NULL));
    /* 履历 ♪ 按钮的点击检测：10ms 轮询左键（worker 那 40ms 会漏掉快按） */
    CloseHandle(CreateThread(NULL, 0, BlBtnThread, NULL, 0, NULL));
    /* 環境設定 的两个开关蔷薇（只对真正的游戏映像启用） */
    if (ImageSize(g_exe) > 0x1AE554 + 4)
        CloseHandle(CreateThread(NULL, 0, UiThread, NULL, 0, NULL));
}

BOOL WINAPI DllMain(HINSTANCE inst, DWORD reason, LPVOID reserved)
{
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        g_inst = inst;
        DisableThreadLibraryCalls(inst);
        InitOnce();
    }
    return TRUE;
}
