# AIUIAuto-Engine

> 面向 Windows 的 Codex UI 自动化测试流水线：输入页面 URL 和可选需求文档，生成可执行 JSON 用例、Excel 评审表、执行报告与证据，并支持受控自愈。

## 项目信息

| 项目 | 内容 |
| --- | --- |
| 智能体平台 | OpenAI Codex |
| 主要系统 | Windows 10/11 |
| 默认终端 | PowerShell |
| 浏览器底座 | Playwright CLI |
| 页面理解 | DOM 无障碍语义树 |
| 标准流程 | 探索 → JSON 用例 → Excel 评审 → 执行 → 自愈与报告 |

本项目只维护 Codex 入口。

## 核心原则

- 基于 role、label、可见文本等语义定位元素，不依赖截图猜测。
- 优先等待具体元素或条件，不使用固定长时间等待掩盖问题。
- 定位失效可以自愈；真实业务 Bug 必须立即停止并报告。
- AI 生成的用例和自愈改动必须可供人工评审。
- 凭据、Cookie 和登录状态不得写入用例、报告或 Git。

## 项目结构

```text
AIUIAuto-Engine/
├── AGENTS.md
├── README.md
├── AI智能体UI自动化测试.md
├── .gitignore
├── .env.ui-auto
├── 项目规范/
│   └── UI自动化测试指导规范文档.md
├── .agents/
│   └── skills/
│       ├── playwright-cli/
│       ├── playwright-cli-url-docs-to-json/
│       ├── playwright-cli-json-case-to-excel/
│       ├── playwright-cli-execute-stop/
│       ├── docx/
│       ├── pdf/
│       ├── pptx/
│       └── xlsx/
├── .codex/
│   └── agents/
│       └── ui-automation-pipeline.toml
└── case_files/
    └── <需求名>/
        ├── 用例/
        ├── 报告/
        └── 证据/
            ├── capture/
            ├── snapshots/
            ├── captcha/
            └── 敏感/
```

## Codex 如何读取项目

- `AGENTS.md`：每个任务都适用的长期项目约束。
- `.agents/skills/<名称>/SKILL.md`：可复用的专业工作流。
- `.codex/agents/ui-automation-pipeline.toml`：完整 UI 自动化的总调度智能体。
- `项目规范/UI自动化测试指导规范文档.md`：详细测试规范和判定依据。

## Windows 环境准备

### 必需软件

| 软件 | 建议 |
| --- | --- |
| Windows | Windows 10 或 11 |
| Codex | Codex 桌面 App 或 Codex CLI |
| Node.js | 18 或更高版本 |
| Python | 3.10 或更高版本 |
| Playwright CLI | `@playwright/cli` |
| Chromium | Playwright 管理的浏览器内核 |
| openpyxl | Excel 评审表生成依赖，安装前需用户确认 |

### 检查当前环境

在项目根目录的 PowerShell 中运行：

```powershell
node --version
python --version
npm.cmd --version
npx.cmd --version
playwright-cli.cmd --version
codex.cmd --version
```

当前 Windows 如果阻止 `.ps1`，使用 `.cmd` 即可。不要为了省事把 PowerShell 执行策略永久改成完全不受限。

### 安装 Playwright CLI

安装或升级依赖会改变本机环境，应先确认再执行：

```powershell
npm.cmd install -g @playwright/cli
npx.cmd playwright install chromium
```

## 凭据配置

测试账号只允许保存在项目根目录 `.env.ui-auto`：

```dotenv
ADMIN_USERNAME=
ADMIN_PASSWORD=
```

JSON 用例使用 `envFill`，只声明环境变量名：

```json
{
  "envFill": {
    "locator": { "by": "label", "value": "用户名" },
    "env": "ADMIN_USERNAME"
  },
  "desc": "安全填入用户名"
}
```

不要把真实值或 `<ADMIN_PASSWORD>` 之类的尖括号占位符拼进 `cmd`。

登录状态必须放在：

```text
case_files/<需求名>/证据/敏感/
```

该目录和 `.env.ui-auto` 已通过 `.gitignore` 排除。不要将其压缩、上传或随报告分享。

## Skills

| Skill | 功能 |
| --- | --- |
| `playwright-cli` | 浏览器操作命令手册 |
| `playwright-cli-url-docs-to-json` | 探索页面并生成 JSON 用例 |
| `playwright-cli-json-case-to-excel` | 将 JSON 转为 Excel 评审表 |
| `playwright-cli-execute-stop` | 执行用例、遇错即停、自愈、录屏和报告 |

完整流水线可直接告诉 Codex：

```text
请使用 ui-automation-pipeline 对 <URL> 做 UI 自动化。
需求名为「<需求名>」，先生成 JSON 和 Excel 供我评审，确认后再执行。
```

只有 URL、没有需求文档时也可以探索，但覆盖范围有限，执行前建议人工评审。

## 单独执行某个环节

### 只生成 JSON 用例

```text
请使用 playwright-cli-url-docs-to-json 探索 <URL>，
需求名为「<需求名>」，把用例写入 case_files/<需求名>/用例/。
```

### 转 Excel 评审

```text
请使用 playwright-cli-json-case-to-excel，
把 case_files/<需求名>/用例/<文件>.json 转成同目录 Excel 评审表。
```

### 执行已有用例

```text
请使用 playwright-cli-execute-stop 执行
case_files/<需求名>/用例/<文件>.json，遇错即停并保留录屏和报告。
```

## 手动校验、执行和生成报告

```powershell
python .agents/skills/playwright-cli-url-docs-to-json/scripts/case_contract.py <输入.json>
python .agents/skills/playwright-cli-json-case-to-excel/scripts/json_to_excel.py <输入.json> [输出.xlsx]
python .agents/skills/playwright-cli-execute-stop/scripts/execute_cases.py <输入.json>
python .agents/skills/playwright-cli-execute-stop/scripts/report_html.py <结果.json> [输出.html]
```

## 产物规则

```text
case_files/<需求名>/
├── 用例/      JSON 与 Excel
├── 报告/      Markdown、HTML、result.json
└── 证据/
    ├── capture/    录屏和关键截图，分享前必须脱敏
    ├── snapshots/  无障碍快照
    ├── captcha/    验证码截图
    └── 敏感/       登录状态，禁止分享
```

- 同名需求目录已存在时，覆盖前必须确认。
- 不把产物写入 `docs/` 或 `artifacts/`。
- HTML 报告可能内嵌截图和录屏，分享前仍需检查是否包含敏感业务数据。

## 常见问题

| 现象 | 处理 |
| --- | --- |
| PowerShell 提示禁止运行 `.ps1` | 使用 `npm.cmd`、`npx.cmd`、`playwright-cli.cmd`、`codex.cmd` |
| 找不到 Playwright CLI | 检查 npm 全局安装目录和 PATH；安装前先确认 |
| 没有 Chromium | 使用 `npx.cmd playwright install chromium` |
| 录屏为 0 字节 | 按 Skill 指引改用 `page.screencast.start/stop`，并在报告中记录环境问题 |
| 元素偶尔找不到 | 先等待具体元素；定位变化时重采快照并按语义自愈 |
| 有复杂验证码 | 暂停等待人工，不绕过风控 |
| 登录态失效 | 重新登录后保存到 `证据/敏感/` |

## 参考

- [AGENTS.md](AGENTS.md)
- [项目规范](项目规范/UI自动化测试指导规范文档.md)
- [完整使用说明](AI智能体UI自动化测试.md)
- [流水线智能体](.codex/agents/ui-automation-pipeline.toml)
- [Playwright CLI Skill](.agents/skills/playwright-cli/SKILL.md)
- [探索生成 Skill](.agents/skills/playwright-cli-url-docs-to-json/SKILL.md)
- [Excel 评审 Skill](.agents/skills/playwright-cli-json-case-to-excel/SKILL.md)
- [执行自愈 Skill](.agents/skills/playwright-cli-execute-stop/SKILL.md)
- [OpenAI Codex 文档](https://developers.openai.com/codex/)
- [Playwright 文档](https://playwright.dev/)
