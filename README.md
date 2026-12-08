# 薔薇ノ木ニ薔薇ノ花咲ク 復刻版 · PS2/PSP 语音补全补丁

给 2023 年 PC 复刻版补上 PS2（2006）/ PSP（2010）版本里存在、但复刻版没配的语音。
运行时按**屏幕文本**匹配剧本里的语音 ID，用 waveOut 播放，**不改动游戏任何原文件**。

> 本仓库只放代码、脚本和文档。游戏本体、语音数据、构建产物都在 `.gitignore` 里，
> 用下面的命令可以重新生成。

## 当前状态（阶段性里程碑）

| 项 | 值 |
|---|---|
| 章节覆盖 | 17 章，40,178 条脚本记录 |
| 有语音的行 | 14,434（PS2/PSP 脚本配对 14,319 条）|
| PC 缺口（可补） | **9,998 行 / 9,359 个唯一语音 / 8.82 小时** |
| 播放命中率 | 全章离线验证 **召回 97.2% / 精确 99.6%** |
| 语音包 | `voices.pak` 9,292 条，24kHz IMA ADPCM，约 363MB |

## 目录

```
_jp/                 注入模块源码（C）
  jpvoice.c          JPVoice.dll：屏幕文本抓取 + 文本→语音匹配 + waveOut 播放
  shim.c             JPShim.dll：CP932 转区 + TextOutA/文件钩子
  launcher.c         StartJP.exe：转区启动 + 注入
  jvtest.c/packdump.c 离线自检工具
  build.cmd          一键编译（需要 VS 32 位工具链 + vcvars32.bat）

_analysis/           逆向与数据处理脚本（Python）
  vmc_decode.py      .vmc 指令流解码（15 个 opcode，定长参数）
  vmc_pairs.py       PS2 脚本 → (行号, 语音ID, 台词)
  psp_extract2.py    PSP afs01.afs → 28 个 .vmc（gzip 解包）
  psp_pairs.py       PSP 脚本 → 配对
  build_map.py/gen_map.py  生成 JPVoice.map / JPVoice.idx
  mkvoicepack.py     语音打包（降采样 + IMA ADPCM + 二阶预测器）
  eval_chapters.py   全章离线验证（召回/精确）
  makevoicepack.py   见 mkvoicepack.py

PROGRESS.md          状态总览
_analysis/PROGRESS.md 完整技术记录（追加 1~14）
```

## 重新构建

```bat
:: 1) 编译 DLL 与工具（输出到 _jp\out）
_jp\build.cmd

:: 2) 脚本 → 地图（需要用 PS2 AFS01 抽出的 _analysis/vmc/*.vmc.bin）
python _analysis\vmc_pairs.py      :: → vmc_pairs.tsv
python _analysis\build_map.py      :: → jpvoice_map.tsv
python _analysis\gen_map.py        :: → JPVoice.map / JPVoice.idx

:: 3) 语音包（需要 _analysis\ps2_voices\*.ogg 即 AFS02 解出的 PCM）
python _analysis\mkvoicepack.py build      :: → _dist\voices.pak

:: 4) 验证
python _analysis\eval_chapters.py          :: 全章召回/精确
```

## 运行

把 `_dist` 里的 `StartJP.exe / JPShim.dll / JPVoice.dll / JPVoice.ini / JPVoice.map /
JPVoice.idx / voices.pak` 放进游戏目录，用 `StartJP.exe` 启动。
日志在 `%TEMP%\JPVoice.log`（`AV-PLAY` 命中、`AV-PC` PC 本来就有、`NOMAP` 无对应录音）。

## 已知限制

- 复刻版新增的台词（PS2/PSP 都没有）无录音，日志记 `NOMAP`。
- PC 把部分敏感词加回去了（`「小使いさん、何か用？」` vs 语音 `「何か用？」`），
  需要"加词兜底"匹配；已实现但默认关（`loose=0`），因为它会把折行的半句误配。
- 目前新语音不能像原版那样从 back log（台词左侧音符按钮）回放，正在处理。
