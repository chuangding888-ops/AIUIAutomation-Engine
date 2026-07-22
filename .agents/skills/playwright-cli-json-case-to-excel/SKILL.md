---
name: playwright-cli-json-case-to-excel
description: 把 playwright-cli 的 JSON UI 自动化用例转成便于团队评审的 Excel（.xlsx）。当用户拿着一个 JSON 用例文件（如 login-http-localhost-3000.json、room-crud-testcases.json）说「转成 Excel / 生成用例评审表 / 把用例给业务/产品看 / 评审 AI 规划的步骤是否合理 / JSON 用例可视化」时，务必使用本技能。它读取 {baseUrl, notes, cases[]} 结构，输出含「计划摘要」和「用例列表」两个 sheet 的 Excel，标注每条用例的步骤数与「不确定」项供人工复核。执行前的评审环节应触发本技能。
---

# 丰匠数科 - JSON 用例转 Excel 评审表（playwright-cli-json-case-to-excel）

这是 UI 自动化四技能流水线的第 2 环（评审，可选）。JSON 适合给 AI 执行，Excel 适合给人看——本技能把 JSON 用例转成结构化 Excel，让业务/产品/测试同学快速确认「AI 规划的步骤是否合理、覆盖是否到位」，评审通过再交给执行技能。

> 本技能受团队规范 `项目规范/UI自动化测试指导规范文档.md` 约束——评审关注点对齐其用例设计原则（§2.3.1）与「AI 是副驾、产出须人工 review」（§2.3.3）。与本技能描述冲突时，以规范为准。

> 对 AI 执行而言 JSON 更合适；Excel 只是评审载体，**不改变 JSON 本身**，评审意见由人回写到 JSON 或反馈给生成技能。本技能不启动 Playwright CLI，因此不设置浏览器相关环境变量。

## 输入

- 一个通过 `playwright-cli-url-docs-to-json/scripts/case_contract.py` 校验的 JSON 用例文件。完整结构见上游技能的 `references/json-schema.md` 和 `references/test-case.schema.json`。

## 工作流

直接调用打包脚本完成转换，无需手写 openpyxl 代码——脚本已处理三种步骤形态（`cmd` / `envFill` / `captchaVision`）、步骤计数、「不确定」标注与样式：

```powershell
python .agents/skills/playwright-cli-json-case-to-excel/scripts/json_to_excel.py <输入.json> [输出.xlsx]
```

- 脚本会先执行严格契约校验；空计划、重复 ID、非法命令、混用步骤类型会直接失败。
- 使用 `utf-8-sig` 读取 JSON，兼容 Windows PowerShell 5.1 生成的 UTF-8 BOM。
- 不传输出路径时，默认与输入同目录、同名 `.xlsx`（如 `case_files/房间管理/用例/rooms-http-localhost-3000.json` → 同目录 `.xlsx`）。
- 脚本用 `openpyxl` 生成；缺少依赖时会明确停止，不会自动安装。安装或升级必须先取得用户确认。
- 脚本会打印生成结果摘要（用例数、总步骤数、被标「不确定」的用例数）。

转换后：向用户说明产物路径、用例条数，并提示「请评审『用例列表』sheet，重点看被标注为『不确定』的用例；确认无误后用 `playwright-cli-execute-stop` 执行」。

## Excel 结构（脚本产出）

**Sheet 1「计划摘要」**：`baseUrl`、`notes`、用例总数、步骤总数、生成时间占位说明。

**Sheet 2「用例列表」**：每行一条用例，列为——

| 列 | 含义 |
| --- | --- |
| 用例ID | 如 TC001 |
| 用例名称 | 中文用例名 |
| 步骤数 | 该用例 steps 数量 |
| 清理步骤数 | 该用例 cleanup 数量 |
| 不确定 | 是/否。步骤里出现 captchaVision、envFill 环境变量或纯 CSS/XPath 兜底定位时标「是」，提示重点复核 |
| 不确定说明 | 命中的具体原因（如「含验证码识别步骤」「需要环境变量 ADMIN_USERNAME」「使用 CSS 兜底定位」） |
| 步骤明细 | 逐步 `序号. desc  →  cmd` 拼接，便于人一眼看懂每步做什么 |
| 清理步骤明细 | 失败时仍应执行的数据清理与状态恢复动作 |

「不确定」列是评审重点：它把最可能需要人把关的用例顶到眼前，符合「AI 是副驾不是主驾」的原则。

## 说明

脚本逻辑清晰、可直接读，若 JSON 结构有扩展字段需体现在 Excel，改 `scripts/json_to_excel.py` 即可。
