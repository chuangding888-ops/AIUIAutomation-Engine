---
name: playwright-cli-url-docs-to-json
description: 页面探索并生成结构化 JSON UI 自动化用例。当用户提供一个页面 URL（可选附带需求文档 / 功能测试用例），希望「探索页面 / 生成 UI 自动化用例 / 生成 playwright-cli 用例 / 把页面转成可执行 JSON 用例 / 规划回归用例」时，务必使用本技能。它用 playwright-cli 有头打开页面、逐屏采集无障碍快照（非视觉识别），基于 DOM 语义树把每一步落成 `{cmd, desc}`，产出可被 playwright-cli-execute-stop 执行的 JSON 用例文件。凡是涉及「页面 URL → 用例」「探索弹窗/下拉/多表单/CRUD 并生成用例」的诉求都应触发本技能，即使用户没有明确说「JSON」。
---

# 丰匠数科 - 页面探索 & 生成 JSON 用例（playwright-cli-url-docs-to-json）

这是 UI 自动化四技能流水线的第 1 环（探索 → 生成 → 评审 → 执行 → 自愈）。目标：**让 AI 基于语义树读懂页面，而不是靠截图猜页面**。你会用 `playwright-cli` 真实打开页面、逐屏采集无障碍快照，把「用户操作序列」翻译成结构化 JSON 用例，交给下游技能评审与执行。

> 本技能受团队规范 `项目规范/UI自动化测试指导规范文档.md` 约束——尤其其中的元素定位金字塔（§1.3.1）、断言三层模型（§1.3.4）、用例设计原则（§2.3.1）。与本技能描述冲突时，以规范为准。

底层浏览器操作全部由 **`playwright-cli` 技能**提供。开始探索前，完整读取 `.agents/skills/playwright-cli/SKILL.md` 及任务需要的 `references/`。当前项目仅支持 Windows，实际命令和生成 JSON 中的命令入口使用 `playwright-cli.cmd`。在当前 PowerShell UI 自动化会话首次调用 Playwright CLI 前，先设置 `$env:NO_UPDATE_NOTIFIER = "1"`；它只关闭启动时的联网版本检查，不写入 Windows 全局环境变量。

## 何时用、要什么输入

触发条件：用户给了一个**页面 URL**，想要生成 UI 自动化用例。

输入完整度决定生成质量，主动向用户确认：

1. **页面 URL**（必需）。
2. **需求文档 / PRD / 功能测试用例**（强烈建议）。有它才能覆盖等价类、边界值、异常路径；只有 URL 也能生成，但覆盖面和准确度会弱，需人工复核。
3. **登录态 / 受保护路由**：待测页面是否需要先登录？若需要，问清账号来源（见下方「凭据处理」），并优先复用已保存的 storage state。
4. **产物落盘位置**：写到 `case_files/<需求名>/用例/<slug>.json`（slug 见命名约定）；需求名未明确时先确认。

> 若用户只丢了一个 URL 且未提供文档，先生成，再明确告知：「本次仅凭 URL 生成，覆盖面有限，建议补充需求文档或转 Excel 评审后再执行」。

## 核心工作流

### 1. 启动有头会话并到达目标页

```powershell
playwright-cli.cmd open <baseUrl>/<entry> --headed
```

有头模式（`--headed`）是刻意的：便于人工旁观 AI 的探索过程、及时发现跑偏。若目标页受登录保护：

- 优先 `playwright-cli.cmd state-load <auth.json>` 复用已保存登录态，再 `goto` 目标路由。
- 若没有 auth.json，先走一遍登录流程，成功后 `playwright-cli.cmd state-save <auth.json>`，并保存到 `case_files/<需求名>/证据/敏感/`。
- 注意「未登录访问受保护页会被重定向到 /login」这类跳转，快照里能看到当前 `Page URL`，据此判断是否需要先登录。

### 2. 逐屏采集无障碍快照

**对页面和每一个「发生变化的界面」都采一次快照**——首屏、搜索结果、空数据态、新增弹窗、编辑表单、删除确认框，都是独立界面，都要快照。

```powershell
# 关键界面用具名快照落盘，锁定该屏的 ref（下游会引用文件名）
playwright-cli.cmd snapshot --filename=case_files/<需求名>/证据/snapshots/<slug>-ready.yaml
playwright-cli.cmd snapshot --filename=case_files/<需求名>/证据/snapshots/<slug>-add-modal.yaml
```

- 快照是 YAML 无障碍树，记录每个元素的 role / 可访问名 / ref（如 `e105`）。**基于它解析元素，不要截图识别**。
- 快照大时用 `playwright-cli.cmd find "新增房间"` 或 `find --regex` 定位，避免整树刷屏。
- 动态渲染时优先在 `run-code` 中等待具体元素或状态；只有无法表达可靠条件时才使用短暂 `waitForTimeout`，并在步骤说明中记录原因。

### 3. 探索补全分支

如果需求/用例覆盖不足，**主动探索页面元素补充**：点开「新增」弹窗采快照、输入无匹配关键词看空数据态、点删除看确认框。探索阶段默认只打开确认界面，不提交新增、修改或删除；只有确认是测试环境、测试数据且用户授权后，才执行会改变数据的动作。每探索一个分支就补一屏快照。

### 4. 把操作翻译成 JSON 用例

每一步是一个对象，`cmd` 是可直接执行的 `playwright-cli.cmd` 命令，`desc` 是中文意图说明。完整结构、字段语义、验证码步骤、断言写法见 **[references/json-schema.md](references/json-schema.md)**；机器可读约束见 **[references/test-case.schema.json](references/test-case.schema.json)**。生成后必须执行：

```powershell
python .agents/skills/playwright-cli-url-docs-to-json/scripts/case_contract.py <用例.json>
```

校验失败时不得交给 Excel 或执行技能。骨架：

```json
{
  "baseUrl": "http://localhost:3000",
  "notes": "房间管理 CRUD 回归，覆盖列表/搜索/新增/编辑/删除及空数据负例",
  "setup": [
    { "cmd": "playwright-cli.cmd open http://localhost:3000/login --headed", "desc": "启动有头浏览器会话" }
  ],
  "cleanup": [
    { "cmd": "playwright-cli.cmd close", "desc": "无论成功或失败都关闭浏览器" }
  ],
  "cases": [
    {
      "id": "TC001",
      "name": "房间列表首屏与 URL 校验",
      "steps": [
        { "cmd": "playwright-cli.cmd goto http://localhost:3000/rooms", "desc": "进入房间管理页，期望 pathname 为 /rooms" },
        { "cmd": "playwright-cli.cmd run-code \"async page => { await page.getByRole('table').waitFor(); }\"", "desc": "等待房间列表表格可见" },
        { "cmd": "playwright-cli.cmd snapshot --filename=case_files/房间管理/证据/snapshots/rooms-http-localhost-3000-ready.yaml", "desc": "保存房间列表首屏快照" }
      ]
    }
  ]
}
```

## 元素定位纪律（生成 cmd 时遵守）

定位优先级金字塔，自上而下，命中即止——这直接决定用例的抗改版能力：

1. **角色 + 名称**：`getByRole('button', { name: '登录' })` —— 最稳，来自无障碍树。
2. **业务标签**：`getByLabel('用户名')` / `getByPlaceholder(...)` / `getByText(...)`。
3. **测试 ID**：`getByTestId('submit-btn')`（需研发埋点，视为稳定契约）。
4. **快照 ref**（如 `e105`）：探索期直接可用，但 **ref 是会随页面变化的临时句柄**——落成回归用例时，能替换成语义定位就替换，减少后续自愈频率。
5. CSS / XPath：仅兜底，禁止 `nth-child`、深层绝对路径、构建产物哈希类名（如 `css-1k7p3qa`）。

> 若某元素只能靠 CSS 命中，说明它缺无障碍语义——这是产品的可访问性缺陷，值得在 notes 里记一笔，而不是当成理所当然。

## 凭据处理（安全底线）

**禁止把真实账号密码或 `<PASSWORD>` 占位符拼进 `cmd`**。凭据填写必须使用结构化 `envFill`，执行器从 `.env.ui-auto` 读取环境变量，并通过子进程环境传递，不打印实际值：

```json
{
  "envFill": {
    "locator": { "by": "label", "value": "用户名" },
    "env": "ADMIN_USERNAME"
  },
  "desc": "安全填入管理员用户名"
},
{
  "envFill": {
    "locator": { "by": "label", "value": "密码" },
    "env": "ADMIN_PASSWORD",
    "submit": true
  },
  "desc": "安全填入管理员密码并提交"
}
```

环境变量名使用大写下划线（`ADMIN_USERNAME`、`ADMIN_PASSWORD`），并在 `notes` 中列出。切勿绕过线上风控或真实短信/风控通道。

## 用例隔离与清理

- 每条用例应能独立运行；需要前置状态时写入顶层 `setup` 或用例自身步骤。
- 只有确有业务依赖时才使用 `dependsOn`，且被依赖用例必须排在当前用例之前；不得依靠上一条用例偶然留下的页面状态。
- 创建或修改测试数据的用例必须提供用例级 `cleanup`；执行器即使遇错也会尝试清理。
- 全局浏览器关闭、录屏停止等动作写入顶层 `cleanup`。
- `captchaVision` 只放在用例 `steps`；`setup` 和各级 `cleanup` 只使用 `cmd` / `envFill`，确保可恢复、可清理。
- 测试数据使用本次运行唯一标识，避免与真实数据或并发任务冲突。

## 命名约定

- slug = `<模块>-<协议>-<host>-<port>`，如 `rooms-http-localhost-3000`。
- 计划文件：`case_files/<需求名>/用例/<slug>.json`。
- 快照产物：`case_files/<需求名>/证据/snapshots/<slug>-<屏名>.yaml`。
- 用例 ID：`TC` + 三位序号（TC001、TC002…），全局唯一、顺序即执行顺序。

## 收尾

1. 将 JSON 计划文件写入约定目录。
2. 简述覆盖了哪些用例（正常流 / 边界 / 异常负例）、需要哪些环境变量、下一步建议（转 Excel 评审 or 直接执行）。
3. `playwright-cli.cmd close` 关闭浏览器。

## 完整示例

登录 + CRUD 的完整用例样例见 **[assets/example-plan.json](assets/example-plan.json)**，可作为生成时的结构参照。
