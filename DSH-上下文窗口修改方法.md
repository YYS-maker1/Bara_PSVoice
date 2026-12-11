# DSH（DeepSeek Harness）修改上下文窗口方法

> 环境：本机 DSH Desktop 0.2.0-rc.2 / Windows / profile = `desktop` / 模型路由 = `deepseek-official`。
>
> 结论先行：上下文窗口不是"单次对话"的开关，而是**模型目录里每个模型的容量**（`models[].contextWindow`）。改的是 DSH 自己的容量记账与压缩阈值，**下一次模型请求生效**，不需要重启。

---

## 1. 这个数字从哪来

- 它属于 provider（提供方）配置，字段是 `models: [{ id, name, contextWindow, maxTokens, ... }]`。
- 某个模型条目没写 `contextWindow` 时，回退到该 provider 的 `defaultContextWindow`。
- DeepSeek 适配器内置默认：`DEFAULT_CONTEXT_WINDOW = 1_000_000`、`DEFAULT_MAX_TOKENS = 256_000`。
- 会话每次请求会把当前解析到的窗口记进会话日志的 `request/context`，**只有值变化时才新记一条**。
- 界面输入框下方的环形占用指示器 = `contextPressure` 投影，即"已用 / `contextWindow`"。

## 2. 三种改法

### 2.1 GUI（推荐，有校验）

设置（Settings）→ 模型 / 提供方 → DeepSeek 卡片 → 展开「自定义设置」→ 模型目录 → 每行的「上下文窗口」列。

- 支持 `2M` / `256K` / 纯数字：`M` 按 `×1,000,000`、`K` 按 `×1,000` 存储。填 `2M` 即存 `2000000`。
- 保存后对后续请求生效，无需重启。
- 留空则使用该适配器的默认值（DeepSeek 为 1,000,000）。

### 2.2 直接改 profile 补丁（等价于 GUI 写的那份文件）

文件：`%USERPROFILE%\.dsh\profiles\<profile>\cordis.patch.yml`（本机为 `profiles\desktop\`）。

按 **id** 覆盖已有行。行 id 来自 dsh-base 补丁层：

| 路由 | 行 id | 插件 |
|---|---|---|
| API key 鉴权（`deepseek-official`） | `llm-deepseek` | `@deepseek-ai/dsh-llm-deepseek-api-key` |
| 账号鉴权（`deepseek-account`） | `llm-deepseek-account` | `@deepseek-ai/dsh-llm-deepseek-account` |

示例（把两个模型都改成 2,000,000）：

```yaml
- id: llm-deepseek
  config:
    models:
      - id: deepseek-flash
        name: DeepSeek-V41-Flash
        contextWindow: 2000000
        inputModalities: [text, image]
        systemPromptUpdate: in-history
        toolUpdate: addition-only
      - id: deepseek-v4-pro
        name: DeepSeek-V4-Pro
        contextWindow: 2000000
```

要点：

- 补丁按 id 覆盖的是**整个 `config`**，不是深合并；没写的字段回落到 schema 默认值。
- 一旦显式给出 `models`，会**整体替换**内置模型目录——想保留的模型要全部列出。
- `defaultContextWindow` 只对"没写 `contextWindow` 的条目"兜底，不能替代逐模型的 `contextWindow`。
- DeepSeek 目录的字段名是 `inputModalities`（pi-ai 适配器用的是 `input`，别混用）。
- 写入会被文件监听捕获并热重载；下一次模型请求即用新值。
- 改前确认运行中的 profile 名（环境变量 `DSH_PROFILE`），并先备份该文件。

### 2.3 全局 home 补丁（覆盖所有 profile，慎用）

文件：`%USERPROFILE%\.dsh\cordis.patch.yml`，格式相同。

- 它叠加在每个 profile 自己的补丁层之后，优先级更高，对所有 profile 生效。
- 副作用：以后在设置页改同一行时，会被这份全局补丁压住，容易产生"改了没反应"的困惑。除非要在多个 profile 间统一，否则优先用 2.1 / 2.2。

## 3. 怎么验证真的生效

1. **界面**：输入框下方的环形占用指示器；悬停可看"已用 / 窗口"。
2. **会话投影**：`%USERPROFILE%\.dsh\storages\session_projcache\sessions\session-<id>.json`，搜 `"contextWindow"`（`contextPressure` 行）。
3. **会话事件**：`%USERPROFILE%\.dsh\sessions\<workspace>\session-<id>\session.v4.jsonl.zstd`。该文件是多帧 zstd，解压后找：

   ```
   {"type":"request/context", ..., "data":{"provider":"deepseek-official","model":"deepseek-flash","contextWindow":2000000, ...}}
   ```

   出现新的一条且值变了，就说明路由已经按新值解析。

   解压脚本（Node ≥ 22，内置 zstd，按帧拼接）：

   ```js
   const fs = require("fs"), zlib = require("zlib");
   const buf = fs.readFileSync(process.argv[2]);
   const magic = Buffer.from([0x28, 0xb5, 0x2f, 0xfd]);
   const offs = []; let i = buf.indexOf(magic);
   while (i !== -1) { offs.push(i); i = buf.indexOf(magic, i + 4); }
   const out = offs.map((o, k) =>
     zlib.zstdDecompressSync(buf.subarray(o, k + 1 < offs.length ? offs[k + 1] : buf.length)));
   console.log(Buffer.concat(out).toString("utf8"));
   ```

## 4. 重要限制：记账 ≠ 模型记忆

- `contextWindow` 只决定 **DSH 侧的容量记账、占用百分比和压缩触发点**，不会提升模型服务端的真实上限（官方目录标称 1,000,000）。
- 自动压缩触发点：`floor(min(W × 0.8, W − O − B))`
  - `W` = 上下文窗口，`O` = 单次请求输出上限（默认 256,000），`B` = 余量 65,536。
  - 1M → 约 800,000 触发压缩。
  - 2M → 约 1,600,000 触发压缩，**已超过标称真实上限**：真正把历史堆到 1M 以上时，请求可能被上游拒绝。
  - 5M → 约 4,000,000 触发压缩（`min(5M×0.8, 5M−256,000−65,536)` = 4,000,000），
    离真实上限更远；同理，历史一旦超过约 1M，上游就可能拒绝，靠溢出恢复压一次再重试。
- 压缩后逐字保留的近期历史预算 = `(W − O) × 16%`。
- 请求超过真实上限时，DSH 会走溢出恢复（`maxOverflowRetries`，默认 1）：压缩后重试一次。
- 想要"大窗口但不撞溢出"：保留较大的 `contextWindow`，同时提前压缩。

  **注意：不能写 `- id: compaction-basic`。** profile 补丁按 id 命中**顶层行**；
  会话实际用的那个 `compaction-basic` 嵌套在 `preset-standard` 声明的
  `config.plugins[compaction].config` 里，顶层那条（dsh-base 的 host 行）不是
  会话的压缩服务。嵌套行改不到，只能**覆盖整个 preset 声明**：把官方
  `presets/standard.patch.yml` 的 `plugins` 列表完整抄下来（19 个插件），只在
  `compaction-basic` 上加 `config`。

  ```yaml
  - id: preset-standard
    name: '@deepseek-ai/dsh-agent-preset'
    config:
      id: standard
      order: 1
      plugins:
        # …官方 19 个插件原样抄…
        - id: compaction
          name: cordis:group
          group: true
          isolate:
            compaction: true
            toolResultPruner: true
          config:
            - id: compaction-basic
              name: '@deepseek-ai/dsh-compaction-basic'
              config:
                thresholdRatio: 0.18    # 5M × 0.18 = 900K 开始压
                retainTokens: 200000    # 必须 < 阈值；默认 (5M−256K)×16% ≈ 759K 会贴着阈值
            - id: command-compact
              name: '@deepseek-ai/dsh-command-compact'
            - id: tool-result-pruner
              name: '@deepseek-ai/dsh-compaction-tool-result-pruner'
              config:
                thresholdChars: 8192
                headChars: 4096
                tailChars: 1024
  ```

  代价与注意：

  - `config` 是整体替换，抄漏插件等于删插件；DSH 升级后官方 preset 的增删不会
    自动带过来，要重新同步这份拷贝。
  - 只对**新会话**生效——已存在的会话保留它启动时的插件版本。
  - 官方字段：`thresholdRatio`（默认 0.8）、`headroomTokens`（65536）、
    `retainRatio`（0.16，与 `retainTokens` 互斥）、`retainTokens`、
    `modelPolicies`、`maxTokens`、`compactionRetries`、`maxOverflowRetries`、`auto`。
  - 回滚：删掉 `preset-standard` 整行，回落官方 0.8 阈值（5M 下即 4,000,000）。

## 5. 回滚与排错

- **回滚**：把 `contextWindow` 改回 `1000000`，或还原改动前的备份文件；下一次请求生效。
- **改完没生效**：
  1. 确认改的是运行中的 profile（`DSH_PROFILE`）；
  2. 确认行 id 与当前激活的适配器一致（API key 路由用 `llm-deepseek`，账号路由用 `llm-deepseek-account`）；
  3. 检查 YAML 缩进与语法（列表项 `- id:` 顶格，子字段缩进两格）；
  4. 仍不生效则重启应用（配置在启动时组合，热重载失败时以重启为准）。

## 6. 本机实例记录

- 需求：把本对话的窗口从 1,000,000 提到 2,000,000。
- 改动文件：`C:\Users\Cecil\.dsh\profiles\desktop\cordis.patch.yml`（改前备份为 `cordis.patch.yml.bak-2026-12-08`）。
- 验证结果：会话事件出现 `"contextWindow": 2000000` 的 `request/context`；投影 `contextPressure.contextWindow` 同步为 `2000000`，无需重启。

### 记录二（当前状态）：1,000,000 → 5,000,000

- 补丁文件里 `llm-deepseek` 一行的两个模型（`deepseek-flash` / `deepseek-v4-pro`）都写成
  `contextWindow: 5000000`；这里没有叠加 `defaultContextWindow`，逐模型显式给值。
- 验证（本机，无需重启）：
  1. 会话事件 `request/context` → `{"provider":"deepseek-official","model":"deepseek-flash","contextWindow":5000000}`
     （解压 `%USERPROFILE%\.dsh\sessions\<workspace>\session-<id>\session.v4.jsonl.zstd` 后按 §3 的脚本找）；
  2. 投影 `session_projcache\sessions\session-<id>.json` 里 `contextPressure.contextWindow` = `5000000`。
- 已知副作用：默认压缩触发点随之抬到 4,000,000（见 §4），而真实上限仍是 1,000,000 级别。
  想让"5M 记账 + 900K 就压"同时成立，见记录三（**不是**写 `- id: compaction-basic`）。
- 回滚：把两个 `5000000` 改回 `1000000`（或删掉整个 `llm-deepseek` 行，回落适配器默认 1,000,000），下一次请求生效。

### 记录三：5M 记账 + 900K 提前压缩（2026-12-08 晚）

- 需求：5M 记账保留，但压缩点别落在 4M（那已越过上游真实上限），改成 900K。
- 改动文件：`C:\Users\Cecil\.dsh\profiles\desktop\cordis.patch.yml`
  （改前备份 `cordis.patch.yml.bak-2026-12-08-5m`）。
  - `llm-deepseek`：两个模型 `contextWindow: 5000000`（记录二已就位）。
  - 新增 `preset-standard` 覆盖块：19 个插件原样抄官方 `presets/standard.patch.yml`，
    只有 `compaction-basic` 多了
    `thresholdRatio: 0.18` + `retainTokens: 200000`（即 `min(5M×0.18, 5M−256K−65,536)` = 900,000）。
- 验证（本会话实测，无需重启）：
  - 解压本会话 `session.v4.jsonl.zstd`（282 帧）后第一条上下文事件：
    `{"type":"request/context",...,"data":{"provider":"deepseek-official","model":"deepseek-flash","contextWindow":5000000,...}}`
    —— 请求侧确实按 5M 解析。
  - 覆盖块本身用 js-yaml（允许 `!!js`）解析通过：顶层 6 行，`preset-standard` 下 19 个插件，
    `compaction` 的 3 个子行与官方一致，只有 `compaction-basic` 带 config。
- 生效范围：**新会话**。已存在的会话沿用启动时的插件版本，所以本会话仍是 4M 触发点。
- 回滚：删掉 `preset-standard` 整块（保留前面 5 行），回落官方 0.8 阈值。
- 维护提醒：DSH 升级后对比 `presets/standard.patch.yml`（在 `app.asar` 内，
  `dsh/node_modules/@deepseek-ai/dsh-web-app/presets/standard.patch.yml`），
  官方加了插件就要同步进这份拷贝，否则新插件在本 profile 里不会挂载。


