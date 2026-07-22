# AGENTS.md

面向 Codex 的项目级工程指南。Codex 开始任何任务前都应先读取本文件；更完整的 UI 自动化要求见 `项目规范/UI自动化测试指导规范文档.md`。

## 项目定位

**丰匠数科 fjsk-delivery-test-agent-ui-automation-engine** 是一套基于 **Codex + Playwright CLI + 无障碍语义树 + Skills** 的 Web UI 自动化流水线。

标准链路：**探索 → 生成 JSON 用例 → Excel 评审（可选）→ 执行 → 自愈与报告**。

核心原则：

- 让 AI 基于 DOM 无障碍语义树理解页面，不靠截图猜元素。
- 人是主驾，AI 是副驾；生成用例和自愈改动必须可供人工复核。
- 定位失效可以自愈，真实业务 Bug 必须如实上报，不能用重试掩盖。

## 当前运行环境

- 智能体平台：仅支持 **OpenAI Codex**。
- 主要操作系统：**Windows**。
- 默认终端：PowerShell。
- PowerShell 若阻止 npm 全局命令的 `.ps1` 入口，优先使用对应 `.cmd`，不要自动放宽系统执行策略。
- 文档和命令默认使用 Windows 写法；核心 Python 脚本、JSON 用例和 Playwright 操作不应依赖 macOS/Linux 专属命令。

常用检查命令：

```powershell
node --version
python --version
npm.cmd --version
npx.cmd --version
playwright-cli.cmd --version
codex.cmd --version
```

## Codex 入口与 Skills

完整 UI 自动化使用 `.codex/agents/ui-automation-pipeline.toml` 定义的 `ui-automation-pipeline` 自定义智能体，或在主任务中按相同工作流执行。

项目 Skills 位于 `.agents/skills/`：

| Skill | 作用 | 触发场景 |
| --- | --- | --- |
| `playwright-cli` | 浏览器操作底座 | 任何页面探索、执行或自愈 |
| `playwright-cli-url-docs-to-json` | 页面探索并生成 JSON 用例 | URL → 用例 |
| `playwright-cli-json-case-to-excel` | JSON 转 Excel 评审表 | 用例评审 |
| `playwright-cli-execute-stop` | 执行、遇错即停、录屏、自愈和报告 | 执行 JSON 用例 |

使用 Skill 时，必须先完整读取对应的 `SKILL.md`。`playwright-cli` 是其余三个 UI 自动化 Skill 的底层能力，不是独立的第 4 个业务步骤。

## 产物归档

一个需求一个目录，全部产物收敛到：

```text
case_files/<需求名>/
├── 用例/
├── 报告/
└── 证据/
    ├── capture/
    ├── snapshots/
    ├── captcha/
    └── 敏感/
```

- `<需求名>` 优先使用用户称呼；未提供时根据被测模块拟定简短中文名并确认一次。
- 同名目录已存在时，覆盖前必须列出差异并取得确认。
- 不把产物散落到 `docs/` 或 `artifacts/`。
- slug：`<模块>-<协议>-<host>-<port>`。
- runId：`<slug>-<UTC时间戳>`。
- 用例 ID：`TC` + 三位序号。

## UI 自动化铁律

1. 元素定位优先级：`getByRole` + 名称 > `getByLabel` / `getByText` > `getByTestId` > CSS/XPath 兜底。禁止哈希类名、绝对 XPath 和 `nth-child`。
2. 断言覆盖路由层、用户可见元素层和必要的数据层；优先断言用户可见结果。
3. 优先等待具体条件或元素，避免固定 `sleep`。
4. 只有元素未渲染或定位失效时才允许自愈；真实 Bug 立即停止并报告。
5. 自愈必须记录原定位、新定位、原因和验证结果，并回写可复用用例。
6. 不替用户宣布“测试通过”；提供证据和结果，由用户评审。

## 凭据与敏感数据

- 账号密码仅放在仓库根 `.env.ui-auto`；JSON 使用 `envFill` 声明环境变量名，禁止把明文或尖括号占位符拼进 `cmd`。
- 不在回复、日志、报告或命令输出中展示凭据值。
- 登录态、Cookie、localStorage 等文件必须放在 `证据/敏感/`，不得进入 Git 或对外分享。
- 不绕过真实验证码、短信验证或线上风控。
- `.gitignore` 中的敏感文件规则不得随意删除。

## Windows 命令约定

- Python 使用 `python`，不默认使用 `python3`。
- npm/npx 使用 `npm.cmd`、`npx.cmd`。
- Playwright CLI 在当前 Windows 环境优先使用 playwright-cli.cmd。
- 在当前 PowerShell UI 自动化会话首次调用 Playwright CLI 前，先设置 `$env:NO_UPDATE_NOTIFIER = "1"`。它只关闭启动时的联网版本检查，不关闭浏览器测试或手动升级；用于减少网络波动触发的 CLI 退出异常，不写入 Windows 全局环境变量。
- 环境变量使用 PowerShell `$env:NAME = "value"` 语法。
- 在中文 Windows 上运行读取 UTF-8 文档的 Python 校验脚本时，使用 `python -X utf8` 或仅在当前会话设置 `$env:PYTHONUTF8 = "1"`，不修改系统全局编码。
- 打开文件使用 `Start-Process`，文本检索优先使用 `rg` 或 PowerShell `Select-String`。
- 不使用 `chmod`、`source`、`export`、`awk`、macOS `open`、`/private/tmp` 等 Unix 专属写法。
- 安装或升级依赖前先说明影响并取得确认。

契约、执行与报告脚本：

```powershell
python .agents/skills/playwright-cli-url-docs-to-json/scripts/case_contract.py <输入.json>
python .agents/skills/playwright-cli-json-case-to-excel/scripts/json_to_excel.py <输入.json> [输出.xlsx]
python .agents/skills/playwright-cli-execute-stop/scripts/execute_cases.py <输入.json>
python .agents/skills/playwright-cli-execute-stop/scripts/report_html.py <结果.json> [输出.html]
```

- 用例生成后必须通过契约校验。
- 创建或修改测试数据的用例必须提供 cleanup，并默认可独立运行。
- 执行结果区分成功、失败、未执行、待人工。
- HTML 报告分享前必须脱敏；录屏默认不内嵌。

## 行为约定

- 全程中文沟通，称呼用户为“少爷”，先给结论再解释。
- 用户没有编程经验；术语要顺手解释对用户的影响。
- 常规任务自主推进；目标 URL、需求名或关键业务范围不明确时再询问。
- 删除、覆盖重要文件，批量移动或重命名，大范围修改，安装依赖或执行不可逆操作前，先说明原因和影响。
- 不自动执行 `git commit` 或 `git push`。
- 发现项目规范、技术限制或实际环境冲突时，直接指出并提供可执行替代方案。
