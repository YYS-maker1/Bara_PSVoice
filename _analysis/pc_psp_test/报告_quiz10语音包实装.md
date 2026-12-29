# quiz10 语音包实装报告

> **v1.4.4 说明（2026-12-29）**：本报告记录 v1.4.0 前的补包过程；第 5 节的“尚未发版”是当时状态，
> 后续 v1.4.0–v1.4.4 已随包发布。补包后仍有一处既有缺口：`nr180015`（AFS 条目 `13543`）
> 不在 `pzflac.vtb` 中，Ogg 包有；该条同时因 `native_key` 冲突被 `JPVoice.recvoice` 写为 `-`，
> 不属于可播目标，若其他路径调用则由 Ogg 回退。

日期：2026-12-27 08:45（安装时间 08:45:26）

## 1. 实装前状态

quiz10 的映射与运行库已经在游戏根目录，且与 482 场验证时一致：

| 文件 | 状态 |
|---|---|
| `JPVoice.dll` | SHA-256 `723A6AF94740D2AD09388F030BDC54A812D718C60CF67A3E5D164C42130B0E30` |
| `JPVoice.map` | 54,846 行，SHA-256 `8AE229BEBF87980E883C282879F345B57BE60FD3866D464CDC7F2F4E8A4553D6` |
| `JPVoice.recvoice` | 22,389 行，SHA-256 `CFCB5A4F595FB9F32245A6983ECC0D8E4A11E4D5213DF19724E0FC32CD2E3149` |
| `JPVoice.idx` | 15,193 条，SHA-256 `5690FFF419DEB9E6A3783884E9C6531F476DFD0EAA1F8194893AAF1AD7936D3D` |
| `JPVoice.chara` | 已覆盖 21 个新语音 ID |

但 `cdvaw\pz.vpk`（Ogg）和 `cdvaw\pzflac.vpk`（FLAC）还是 12/18、12/19 的旧包，
缺少 quiz10 新用到的语音条目：

- 需要的 AFS 条目：**9,572**（`JPVoice.map(play=1)` ∪ `JPVoice.recvoice`，经 `JPVoice.idx`）
- Ogg 旧包：10,083 条，缺 **7** 条
- FLAC 旧包：9,553 条，缺 **21** 条
- Ogg 缺的 7 条：`pz002698`、`pz004157`、`pz011541`、`pz012046`、
  `pz013544`、`pz013555`、`pz013586`

也就是说，全量 482 场验证时，映射/原生策略结论有效，但这 21 条实际音频
在新语音包里还没有补齐；其中 Ogg/FLAC 都缺的 7 条在实机 Audio-PLAY 时可能
只有 `AV-PLAY` 日志而无声音，另 14 条只能靠 Ogg 回退。

## 2. 本次动作

使用 `_analysis/install_quiz10_voicepack.py`（系统 Python 3.13 + numpy + soundfile）：

1. 读取当前 `JPVoice.map`、`JPVoice.recvoice`、`JPVoice.idx` 计算需要的 AFS 条目；
2. 按与 `mkpzvpk.py` / `mkpzflac.py` 完全相同的编码参数（48 kHz、-5.3 dB、
   尾部 200 ms），只编码缺失条目；
3. 保留两个旧包所有既有条目原始字节，仅插入缺失条目，并按 `pz` ID 升序、
   offset 升序重写 `.vpk` / `.vtb`；
4. 关闭游戏后备份旧包并替换 `cdvaw\` 下四个文件。

新包：

| 包 | 旧条数 | 新增 | 新条数 | 旧字节 | 新字节 | 新 vpk SHA-256 |
|---|---:|---:|---:|---:|---:|---|
| `cdvaw\pz.vpk` | 10,083 | 7 | 10,090 | 705,709,255 | 705,882,243 | `1729A57C6262F6B924B0E22CC63EB27B20DFFA4334FF988C6470035A9CBDEF07` |
| `cdvaw\pzflac.vpk` | 9,553 | 21 | 9,574 | 1,225,738,220 | 1,226,423,673 | `AB8DF7877ACCE20DA1D27A93E9C584566865A18FB0E36BFDCDF0DD3CFE8E84AF9` |

配套 `.vtb`：

- `cdvaw\pz.vtb` SHA-256 `D74403A2B09C87425BAC030E4B0B5B987C524A8F523BE2D19E189D02045A04F6`
- `cdvaw\pzflac.vtb` SHA-256 `39694CFC3ACC1EB744CA2C1721B8F7CD268055E1EB33010B5E1E8C1F9CDAB9AE`

旧包备份（2026-12-27 08:45:26）：

- `cdvaw\pz.vpk.bak-quiz10-20261227-084526`
- `cdvaw\pz.vtb.bak-quiz10-20261227-084526`
- `cdvaw\pzflac.vpk.bak-quiz10-20261227-084526`
- `cdvaw\pzflac.vtb.bak-quiz10-20261227-084526`

## 3. 验证

- 安装后需要的 9,572 个 AFS 条目在 Ogg 包中 **9572/9572**、在 FLAC 包中
  **9572/9572**，均无缺项；
- 旧包中所有 10,083 / 9,553 条既有条目在重排后逐条字节一致；
- 21 条新增条目在两个包中均可被 `soundfile` 解码；两包各解码
  **1,231,980 帧**，无空条目/坏条目；
- `JPVoice.idx` 未改，`JPVoice.chara` 已包含 21 个新 ID（无需改）；
- 游戏已关闭；`JPVoice.ini` 保持发布档 `verbose=0`、非只读；
- 没有重跑 482 场全量（映射/原生结论不受包补全影响）；本次验证的是
  “新包能解码且覆盖全部需要的条目”。实机听感建议启动后重点听
  4:21、7:3、9:3、9:4、16:1 这几场（包含原 Ogg/FLAC 都缺的 7 条语音）。

## 4. 21 个新语音 ID

| 语音 ID | AFS 条目 | Ogg 旧包缺 | FLAC 旧包缺 |
|---|---|---|---|
| az110076 | pz002698 | 是 | 是 |
| ho030010 | pz004089 | 否 | 是 |
| ho050019 | pz004157 | 是 | 是 |
| ka050189 | pz005157 | 否 | 是 |
| ka051003 | pz005176 | 否 | 是 |
| ka081010 | pz005458 | 否 | 是 |
| ma030025 | pz009297 | 否 | 是 |
| ma060066 | pz009355 | 否 | 是 |
| ma130002 | pz009573 | 否 | 是 |
| ma170181 | pz009837 | 否 | 是 |
| ma171003 | pz009852 | 否 | 是 |
| mt070126 | pz011541 | 是 | 是 |
| mt070187 | pz011579 | 否 | 是 |
| mt180076 | pz012026 | 否 | 是 |
| mt180126 | pz012046 | 是 | 是 |
| nr180016 | pz013544 | 是 | 是 |
| nr180030 | pz013555 | 是 | 是 |
| nr180043 | pz013564 | 否 | 是 |
| nr180075 | pz013586 | 是 | 是 |
| nr180163 | pz013626 | 否 | 是 |
| nr181001 | pz013669 | 否 | 是 |

## 5. 尚未做的发版事项

本次只做了游戏根目录实装，没有 bump 版本号，也没有重做 Release zip。
根目录 `JPVoice.sha256` 仍是 v1.3.11 的发布校验文件，里面的
`JPVoice.dll` / `JPVoice.map` / `JPVoice.recvoice` / `pz*` 哈希已经是旧值；
如果要把 quiz10 作为新版本发布，需要按 `_analysis\发版流程.md` 重新生成
`VERSION.md`、`安装说明.md`、新的 `JPVoice.sha256`、发布目录和 zip。