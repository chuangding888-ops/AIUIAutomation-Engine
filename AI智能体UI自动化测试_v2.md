---
文档名称: AI 智能体 UI 自动化测试 — 架构全景分析
版本: v2.0
日期: 2026-07-21
定位: 项目架构总览、设计思路、使用说明、FAQ 四合一的"看懂项目"文档
读者: 初次接手项目的 AI 智能体 / 开发者 / 项目经理
---

# AIUIAuto-Engine 架构全景分析

## 一、一句话概括

> **输入一个后台页面 URL，输出一套可复用、可自愈、带录屏和报告的 JSON 自动化用例 — "探索 → 生成 → 评审 → 执行 → 自愈"五步一条龙。**
>
> 本质：把手工回归测试的劳动，用 AI (Codex + Playwright CLI + 无障碍语义树) 替代掉 80%，但**人是主驾、AI 是副驾**，生成和自愈结果必须经过人工 review。

---

## 二、项目背景与设计目的

### 2.1 要解决什么痛点

| 痛点 | 传统做法 | 本项目的解法 |
| --- | --- | --- |
| 每次发版手工回归耗时 | 人肉点界面 | AI 按 JSON 用例自动执行，录屏留证 |
| UI 一改，定位就挂（脆弱性） | 手改 Selenium/Cypress 脚本 | 基于语义树定位（role + name），自愈时自动重定位 |
| 测试用例设计与执行脱节 | 需求 → 手工写用例 → 手工执行 | URL → AI 探索页面 → 自动生成 JSON 用例 → 一键执行 |
| 非技术人员看不懂自动化用例 | JSON / 代码只有开发能读 | 一键转 Excel 评审表，产品/业务都可以看 |
| 失败原因难排查 | 截图残缺，日志难读 | 全程录屏 + 失败截图 + 无障碍快照 + run report |

### 2.2 为什么选"无障碍语义树"而不是"视觉识别"

- **截图坐标**随窗口尺寸、缩放比例、字体差异而变化，一套定位换台设备就可能挂。
- **CSS class**（如 `css-1k7p3qa`）是构建产物，每次发版可能变。
- **无障碍语义树**（ARIA role / label / accessible-name）由浏览器直接暴露，与用户真实感知一致，跨版本稳定性最高。

**优先级既定**：`getByRole` + 名称 > `getByLabel` / `getByText` > `getByTestId` > CSS/XPath（仅兜底）。

### 2.3 为什么选 Codex + Playwright CLI 这个组合

| 维度 | 为什么 |
| --- | --- |
| **Codex 作为智能体平台** | 支持自定义 Agent + Skill 分层架构；可编排多步骤流程；支持 Windows |
| **Playwright CLI** | 官方提供的命令行浏览器操控工具，直接暴露无障碍快照；比 Playwright Python 库更适合 AI 命令行驱动 |
| **JSON 作为数据协议** | 结构化、机器可读、人类也能看懂；便于不同 Skill 之间传递；适合 Excel 转换 |
| **有头模式** | 刻意保留 `--headed`，让操作过程对人可见，方便中途发现跑偏 |

---

## 三、整体分层架构

```
                    ┌─────────────────────────┐
                    │  用户 (你, 少爷)          │
                    │  "帮我把这个页面自动化测起来" │
                    └────────────┬────────────┘
                                 │
              ┌──────────────────▼──────────────────┐
              │         Codex (AI 智能体)            │
              │   读取 AGENTS.md → 识别 Agent/Skill  │
              └──────────────────┬──────────────────┘
                                 │
        ┌────────────────────────┼────────────────────────┐
        │                        │                        │
        ▼                        ▼                        ▼
┌──────────────┐      ┌────────────────────┐      ┌──────────────┐
│   AGENTS.md  │      │  .codex/agents/    │      │ .agents/     │
│  项目级规则   │      │  ui-automation-    │      │ skills/      │
│  每次都读     │      │  pipeline.toml     │      │ (8个Skill)   │
│  (长期约束)   │      │  (流程调度器)       │      │ (可复用能力)  │
└──────────────┘      └────────────────────┘      └──────────────┘
        │                        │                        │
        └────────────────────────┼────────────────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  项目规范/               │
                    │  UI自动化测试指导规范文档.md│
                    │  (上位法 — 最高优先级)     │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  case_files/<需求名>/    │
                    │  ├── 用例/              │
                    │  ├── 报告/              │
                    │  └── 证据/              │
                    │  (所有产物落盘)          │
                    └─────────────────────────┘
```

---

## 四、五大组件逐个拆解

### 4.1 AGENTS.md — 项目级"宪法"

**是什么**：仓库根目录的 `.md` 文件，Codex 每个任务启动时都会读取。

**为什么存在**：
- Codex 没有"跨会话记忆"，AGENTS.md 充当每轮对话的前置上下文。
- 它定义的是**长期不变的项目约束**，不随具体任务变化。

**放了什么**：
- 项目定位（Codex + Playwright CLI + 语义树 + Skills 的标准链路）
- 当前运行环境（Windows / PowerShell）
- 产物归档规范（`case_files/<需求名>/` 三区目录）
- UI 自动化铁律（定位优先级、断言模型、自愈纪律）
- 凭据安全（`.env.ui-auto`、`envFill`、敏感数据处理）
- Windows 命令约定（`.cmd` 优先、编码设置）
- 行为约定（中文沟通、称呼"少爷"、自动推进 vs 主动询问的分寸）

**和其他文件的关系**：
- 它是 **Codex 的第一入口**，先读 AGENTS.md，再按需加载 Agent 和 Skill。
- 当 AGENTS.md 与其他配置冲突时，以 AGENTS.md 为准（AGENTS.md 是更上位的约束）。

### 4.2 .codex/agents/ui-automation-pipeline.toml — 流程总调度器

**是什么**：一个自定义 Codex Agent 的配置文件。

**为什么存在**：
- AGENTS.md 定义了"规矩"，但没说"一步一步怎么做"。
- 这个 Agent 是**会干活的副驾**，用户告诉它"把某页面自动化测起来"，它就按四环节串起来干活。

**核心逻辑**：
1. **前置检查**：先读规范文档 → 检查 Windows 环境 → 加载 `playwright-cli` 底座手册 → 确定归档目录。
2. **环节 0**：加载 `playwright-cli` 技能 — 这是贯穿全程的底层浏览器驱动力。
3. **环节 ①**：调 `playwright-cli-url-docs-to-json`，有头打开页面、逐屏采集快照、生成 JSON 用例，运行 `case_contract.py` 校验。
4. **环节 ②**：调 `playwright-cli-json-case-to-excel`，JSON 转 Excel 评审表，交给用户 review。
5. **环节 ③④**：调 `playwright-cli-execute-stop`，执行用例 → 遇错即停 → 区分失败类型 → 自愈或上报 → 出 Run report。

**和 Skills 的关系**：
- Agent 是"总调度"，Skill 是"专业工人"。Agent 负责任务序列和环节衔接，Skill 负责每个环节的具体执行。
- `playwright-cli` 是底座（底层浏览器操控能力），不是和另外三个并列的第 4 步，而是贯穿全程。
- Agent 在调用 Skill 时，会显式传递文件路径，让下游清晰知道产物落哪。

### 4.3 .agents/skills/ — 八个可复用的"专业能力模块"

Skills 位于 `.agents/skills/`，每个 Skill 是一个独立目录，核心是 `SKILL.md`。

每个 Skill 的结构：
```text
.agents/skills/<skill名>/
├── SKILL.md             # Skill 的核心指令
├── scripts/             # 可执行的 Python 脚本
├── references/          # 补充参考资料
├── assets/              # 模板文件
└── agents/              # Skill 内部的子 Agent
```

#### 4.3.1 底座 Skill：`playwright-cli`

**角色**：浏览器操控的核心发动机，**不是独立的业务步骤**。

**本质**：Playwright CLI 的完整命令手册翻译成了 SKILL.md 格式。所有 `playwright-cli.cmd` 命令的正确语法都在这里：open / goto / click / fill / snapshot / find / screenshot / close / tab-* / state-* / cookie-* / route / run-code / tracing-* / video-* 等。

**何时加载**：任何需要调用 Playwright CLI 前（环节①③④），必须先完整读取。

#### 4.3.2 业务 Skill 一：`playwright-cli-url-docs-to-json`（探索→生成）

**角色**：链路第 1 环。"页面 URL → JSON 用例"的起点。

**核心工作流**：有头打开页面 → 判断登录 → 逐屏采集快照 → 翻译为 JSON 步骤 → `case_contract.py` 校验 → 输出到 `case_files/<需求名>/用例/<slug>.json`。

**设计要点**：
- AI 用**快照**理解页面，不用截图猜。
- 探索期可用 ref，回归用例必须替换为语义定位。
- 凭据走 `envFill`，不入 cmd。
- 覆盖正常/边界/负面用例，数据变更用例默认带 cleanup。

#### 4.3.3 业务 Skill 二：`playwright-cli-json-case-to-excel`（评审）

**角色**：链路第 2 环（可选但推荐）。"JSON → Excel"。

**核心逻辑**：`json_to_excel.py` 转换，输出"计划摘要"+"用例列表"两个 Sheet，自动标记"不确定"项。纯 Python，不依赖 Playwright CLI。

#### 4.3.4 业务 Skill 三：`playwright-cli-execute-stop`（执行+自愈）

**角色**：链路第 3、4 环。"JSON → 有头执行 → 遇错即停 → 自愈/上报 → Run report"。

**核心流程**：`execute_cases.py` 确定性执行 → 成功继续 / 失败分类 → 定位失效自愈 → 真实Bug上报 → 产出 md+html 报告。

**灵魂设计**：区分"脆弱的自动化"和"真实的 Bug" — 前者自愈留痕，后者停止上报。这是整套方案区别于"粗暴重试"的核心差别。

#### 4.3.5 辅助 Skills：docx, pdf, pptx, xlsx

文档生成辅助能力，非流水线核心，但可用于报告格式转换。

---

### 4.4 项目规范文档 — "上位法"

一份 1500+ 行的完整 UI 自动化测试指南（v1.0.0），由六个专业分组编写。六大部分：基础入门 → 进阶实战 → 高级提升 → AI 专项 → 团队规范 → 附录。

**核心定位**：当规范文档与 AGENTS.md / SKILL.md / Agent 描述冲突时，**以规范文档为准**。项目中的"自愈逻辑"、"定位金字塔"、"断言三层模型"、"AI 是副驾"等核心原则，源头都在这里。

### 4.5 case_files/ — 产物归档

**一个需求一个目录**：
```
case_files/<需求名>/
├── 用例/          # <slug>.json + .xlsx
├── 报告/          # <runId>-run-report.{md,html} + -result.json
└── 证据/
    ├── capture/   # .webm + .png
    ├── snapshots/ # .yaml
    ├── captcha/   # .png
    └── 敏感/       # auth.json（不入Git）
```

---

## 五、完整数据流

```
用户请求 → Codex 读 AGENTS.md → 加载规范 → 激活 Agent
  ├─ [环节0] 加载 playwright-cli 底座
  ├─ [环节①] 探索页面 → 生成 JSON → 契约校验
  ├─ [环节②] JSON → Excel 评审（人工确认）
  └─ [环节③④] 执行用例 → 遇错即停 → 自愈/上报 → Run report
```

---

## 六、设计思想总结

### 6.1 六层分离

| 层 | 负责 | 载体 |
| --- | --- | --- |
| 规则层 | 长期不变约束 | AGENTS.md |
| 调度层 | 任务编排 | `.codex/agents/*.toml` |
| 能力层 | 可复用模块 | `.agents/skills/*/SKILL.md` |
| 标准层 | 技术规范 | 项目规范/*.md |
| 数据层 | 输入输出定义 | JSON Schema |
| 产物层 | 文件归档 | case_files/ |

### 6.2 六大核心原则

1. **语义优于像素**：无障碍语义树 > 截图识别
2. **人类最终决策**：AI 生成 → 人评审 → 才执行；自愈 → 留痕 → 人回溯
3. **失败区分对待**：定位问题自愈，Bug 上报（不掩盖）
4. **确定性执行**：每条用例可独立运行，数据变更带 cleanup
5. **安全零容忍**：凭据仅走 envFill，不入 cmd、不入 Git
6. **全程可追溯**：每步快照、每次截图、每轮录屏、每条自愈记录

### 6.3 vs 传统方案

| 维度 | 传统 | 本项目 |
| --- | --- | --- |
| 用例编写 | 人手写代码 | AI 生成 JSON |
| 定位方式 | CSS/XPath 易碎 | 语义定位 抗改版 |
| 维护方式 | 手工改脚本 | AI 自愈+回写+留痕 |
| 评审方式 | 代码 Review | Excel 评审表 |
| 报告方式 | 终端日志 | md+html Run report |

---

## 七、常见问题 FAQ

### Q1：为什么不直接用 Playwright Python 库？
Playwright CLI 提供"快照+ref+find"的交互模式天然适合 AI 逐条执行。JSON 层把"探索"和"执行"解耦了，还方便转 Excel。

### Q2：ref 为什么不能直接写进回归用例？
ref 是 `snapshot` 的临时序号，关浏览器就变。落到 JSON 必须替换为语义定位（`getByRole` 等）。

### Q3：AGENTS.md 和 README.md 都必须保留吗？
**是的，两者都要**。AGENTS.md 是给 **AI 读**的项目约束（机器指令），README.md 是给**人类读**的项目介绍。读者不同，缺一不可。

### Q4：.env.ui-auto.example 和 .env.ui-auto 区别，都要吗？
`.env.ui-auto` 是本机存真实凭据的（不入 Git）。`.env.ui-auto.example` 是 Git 共享的模板（只有变量名没有值）。**两者都要**：example 入 Git 告知变量名，.env.ui-auto 存值不入 Git。

### Q5：skills/、hooks/、agents/ 为什么是空的？
实际的 Skills 在 `.agents/skills/`，Agent 在 `.codex/agents/`。空的顶级目录是早期规划遗迹或未来预留，当前不依赖它们。

---

## 八、文件职责对照

| 文件 | 职责 | 读者 |
| --- | --- | --- |
| `AGENTS.md` | 长期约束 | **Codex AI** |
| `README.md` | 项目介绍 | **人类** |
| `AI智能体UI自动化测试.md` | 架构全景分析 | **AI + 人类** |
| `.codex/agents/ui-automation-pipeline.toml` | 流程调度器 | **Codex AI** |
| `.agents/skills/playwright-cli/SKILL.md` | 浏览器命令手册 | **Codex AI** |
| `.agents/skills/playwright-cli-url-docs-to-json/SKILL.md` | 探索生成指令 | **Codex AI** |
| `.agents/skills/playwright-cli-json-case-to-excel/SKILL.md` | Excel 评审指令 | **Codex AI** |
| `.agents/skills/playwright-cli-execute-stop/SKILL.md` | 执行自愈指令 | **Codex AI** |
| `项目规范/UI自动化测试指导规范文档.md` | 技术规范（上位法） | **Codex AI + 人类** |
| `.env.ui-auto.example` | 凭据模板 | **人类** |
| `.env.ui-auto` | 真实凭据 | **运行时** |
| `case_files/` | 产物归档 | **人类** |
| `.gitignore` | Git 排除 | **Git** |

---

> **最后一句**：这套系统的灵魂不在于用了什么工具，而在于"AI 是副驾、人是主驾"以及"区分定位失效和真实 Bug"这两个判断。工具可以换，这两个原则是骨架。
