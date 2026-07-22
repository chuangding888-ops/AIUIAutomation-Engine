---
name: playwright-cli-execute-stop
description: 执行 playwright-cli 的 JSON UI 自动化用例——按顺序逐条驱动浏览器，遇错即停、录屏留证、失败自愈重试，并产出 Run report。当用户拿着一个 JSON 用例文件（如 login-http-localhost-3000.json、room-crud-testcases.json）说「执行用例 / 跑一下这个用例 / 运行 UI 自动化 / 回归一遍 / 执行并录屏截图 / 按 JSON 跑」时，务必使用本技能。它有头打开网页，按 cmd 顺序一条条执行：顺利时不啰嗦，失败时暂停、输出失败原因与修复建议；ref 失效时自动重新采集快照、修正定位、更新 JSON 后重试；全程录屏截图。凡是「执行/运行 JSON UI 用例」的诉求都应触发本技能。
---

# 丰匠数科 - 执行 JSON 用例（遇错即停 + 自愈 + 录屏）playwright-cli-execute-stop

这是 UI 自动化四技能流水线的第 3/4 环（执行 + 自愈）。你会读取 JSON 用例，用 `playwright-cli` 有头打开网页，**按 `cmd` 顺序一条条执行**。核心行为准则：**顺利即静默，失败即暂停**——执行顺利时不逐条汇报（避免刷屏），一旦某步失败就停下、讲清原因、给出建议或触发自愈。

> 本技能受团队规范 `项目规范/UI自动化测试指导规范文档.md` 约束——尤其「带脑子的重试/自愈治理」（§2.2.4 / §3.2.4 / §3.3.2，真实 Bug 不得用重试掩盖、自愈须留痕可回溯）、断言三层模型（§1.3.4）、失败留证（§1.4.3）。与本技能描述冲突时，以规范为准。

底层命令由 **`playwright-cli` 技能**提供。执行前完整读取 `.agents/skills/playwright-cli/SKILL.md` 及任务需要的 `references/`。当前项目仅支持 Windows，JSON `cmd` 使用 `playwright-cli.cmd`。首次调用前设置 `$env:NO_UPDATE_NOTIFIER = "1"`；它只关闭启动联网检查，不写入 Windows 全局环境变量。

## 输入

- 一个通过上游 `case_contract.py` 校验的 JSON 用例文件；结构见 `playwright-cli-url-docs-to-json/references/json-schema.md`。
- 仓库根 `.env.ui-auto` 中保存 `envFill` 声明的本机环境变量。执行器只传递变量，不打印变量值。

## 执行前准备

1. **严格校验**：
   ```powershell
   python .agents/skills/playwright-cli-execute-stop/scripts/execute_cases.py <用例.json> --validate-only
   ```
2. **检查环境变量名**：只确认键是否存在，不输出值；缺失则停下询问用户。
3. **确认清理策略**：创建/修改数据的用例必须有用例级 `cleanup`，浏览器关闭等放顶层 `cleanup`。
4. **生成 runId**：`<slug>-<UTC时间戳>`，产物归档到 `case_files/<需求名>/`。

## 主执行循环

普通用例必须交给确定性执行器，不再由 AI 把字符串逐条拼给 shell：

```powershell
python .agents/skills/playwright-cli-execute-stop/scripts/execute_cases.py <用例.json>
```

执行器负责：

1. 用参数数组调用 CLI，拒绝管道和非法命令入口。
2. 将 `envFill` 转换为读取进程环境变量的 `run-code`，命令行与日志不出现凭据明文。
3. 执行顶层 `setup`、用例步骤、用例 `cleanup` 和顶层 `cleanup`。
4. 遇错即停，将剩余用例标为“未执行”，写出 `<runId>-result.json`。
5. 区分“成功 / 失败 / 未执行 / 待人工”，不把未执行统计为失败。
6. 对 `captchaVision` 截图后以退出码 3 暂停，不关闭浏览器会话，等待 Codex或人工处理。

执行顺利时不逐条播报；失败时读取结果文件与最新快照，进入下方失败分类。不得绕过执行器直接替换凭据占位符。

需要额外留证时，关键截图落盘：
```powershell
playwright-cli.cmd screenshot --filename=case_files/<需求名>/证据/capture/<runId>-<TCxxx>.png
```

## 失败处理：先判类型，再决定自愈还是上报

失败不是一律重试。先判断属于哪类（可结合失败截图 + 当前快照 + 报错栈）：

- **元素未渲染完 / 时序**：增加等待后重试（`waitFor` 或适度 `waitForTimeout`）。
- **定位失效（ref 变了 / 属性变了）**：进入**自愈**流程（见下）。
- **真实业务 Bug**（断言实际不满足、功能确实坏了）：**不要自愈掩盖**，立即停并上报——这是自动化的价值所在。

自愈细节、判定与回写规则见 **[references/self-heal.md](references/self-heal.md)**。自愈的骨架是：

1. 对当前页面**重新采集无障碍快照**（`snapshot` / `find`）。
2. 结合该步 `desc` 的**意图**，在新快照里找语义等价的元素，生成更稳的定位（优先 role/label）。
3. **就地更新 JSON 用例**的该步 `cmd`，使回归可复用。
4. 用新定位**重试**该步。
5. 自愈成功 → 在报告里记一笔「已自愈」；仍失败或判为真实 Bug → 停并上报。

> 自愈是「带脑子的重试」，但**不能把错的元素当对的**。自愈后必须靠该步/后续断言校验通过才算数；每次自愈都要在报告里留痕，便于人复盘前端是否真改了。

## 验证码处理（captchaVision 步骤）

1. 执行器自动截图并返回退出码 3，结果状态记为“待人工”。
2. 使用 Codex本地图片查看能力读取 `screenshotFilename`；仅处理明确授权的测试环境基础图形验证码。
3. 识别可靠时用 `playwright-cli.cmd fill <fillRef> "<识别值>"` 填入；复杂验证码或置信度低时暂停等待用户。
4. 填入后使用执行器输出的命令继续：
   ```powershell
   python .agents/skills/playwright-cli-execute-stop/scripts/execute_cases.py <用例.json> --result <结果.json> --resume-after TC001:9
   ```
5. 不得绕过真实短信、滑块、点选验证码或线上风控。
6. 用户决定不继续时，执行顶层 cleanup（至少 `playwright-cli.cmd close`）并把本次状态保留为“待人工/已中止”。

## 收尾：录屏停止 + Run report

1. 录屏停止和浏览器关闭应写入顶层 `cleanup`，由执行器在成功或失败后统一执行。
   > 注意：部分 `playwright-cli` 版本（如 0.1.17）的 `video-start`/`video-stop` 在「先 open 再 start」模式下只产出 0 字节占位文件、不落盘。若发现录屏为 0 字节，改用底座手册推荐的 `run-code` + `page.screencast.start({path})` / `page.screencast.stop()` 方式录制（见 `playwright-cli` 技能 `references/video-recording.md`）。这属工具/环境问题，非元素定位失效，按排障处理、不套用自愈，并在报告 issues 里留痕。
2. 生成 **Run report**，两种格式都产出：
   - **Markdown**（`<runId>-run-report.md`）：格式见 **[references/run-report.md](references/run-report.md)**；机器可读结果约束见 **[references/run-result.schema.json](references/run-result.schema.json)**。
   - **HTML**（`<runId>-run-report.html`）：截图可在体积上限内嵌；录屏默认不内嵌。先检查截图、录屏和页面数据是否含账号、手机号、客户数据等敏感信息，再调脚本渲染：
     ```powershell
     python .agents/skills/playwright-cli-execute-stop/scripts/report_html.py <runId>-result.json <runId>-run-report.html
     ```
     脚本无第三方依赖，兼容 UTF-8 BOM，拒绝内嵌 `证据/敏感/` 下的文件。只有人工确认安全且体积可控时才加 `--embed-video`。
   报告要点（两种格式共用）：
   - 头部：`plan`（JSON 路径）、`runId`。
   - 「用例」区：逐条列 `**TCxxx**（用例名）：成功/失败/未执行/待人工`。
   - 有失败时，为失败用例附「用例 / 原因 / 修复」小节：原因讲清根因（如「空提交触发校验后，dev-server-overlay 仍挡在页面上方，导致取消点击超时」），修复给出已做的动作与如何重跑（「已在 TCxxx 末步 run-code 内于点击前增加移除遮罩；可从 TCxxx 重跑或整计划重跑」）。
   - 尾部明确写全部完成、失败停止或等待人工，不把“未执行”写成失败。
   - **所有报告末尾必须包含版权信息（HTML 红色加粗）：丰匠数科：测试组-丁闯**
3. 产物清单告知用户：录屏 `.webm`、关键截图 `.png`、报告路径（md + html）、被自愈/更新过的用例。

## 产物落盘约定

统一按「一个需求一个目录」归档到 `case_files/<需求名>/`：

- 录屏：`case_files/<需求名>/证据/capture/<runId>.webm`
- 截图：`case_files/<需求名>/证据/capture/<runId>-<TCxxx>.png`
- 验证码图：`case_files/<需求名>/证据/captcha/<name>.png`
- 快照：归档 `case_files/<需求名>/证据/snapshots/`
- 登录态：归档 `case_files/<需求名>/证据/敏感/<...>-auth.json`
- 报告（md + html + result.json）：`case_files/<需求名>/报告/`
- 凭据 `.env.ui-auto` 例外：始终留仓库根，不进归档目录（避免随需求目录外发）。
