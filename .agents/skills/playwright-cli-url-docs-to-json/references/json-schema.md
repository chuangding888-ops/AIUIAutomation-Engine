# JSON 用例文件结构（Schema）

下游技能 `playwright-cli-json-case-to-excel`（评审）与 `playwright-cli-execute-stop`（执行）都严格依赖这个结构。机器可读 Schema 为 [test-case.schema.json](test-case.schema.json)，生成后必须运行 `scripts/case_contract.py` 校验。

## 顶层结构

```jsonc
{
  "baseUrl": "http://localhost:3000",   // 必需。被测站点根地址
  "notes": "一句话描述本计划覆盖范围，并列出需要的环境变量",  // 必需。给人看的说明
  "setup": [ /* 可选。整个计划开始前执行；只允许 cmd/envFill */ ],
  "cleanup": [ /* 可选。成功或失败后均尽力执行；只允许 cmd/envFill */ ],
  "cases": [ /* 用例数组，见下 */ ]      // 必需。至少一条
}
```

## 用例对象（cases[i]）

```jsonc
{
  "id": "TC001",                 // 必需。TC + 三位序号，全局唯一，顺序即执行顺序
  "name": "房间列表首屏与 URL 校验",  // 必需。中文用例名，会出现在 Excel 与 Run report
  "dependsOn": [],                // 可选。只能依赖排在当前用例之前的 ID
  "steps": [ /* 步骤数组 */ ],    // 必需。至少一步
  "cleanup": [ /* 可选。该用例成功或失败后均尽力执行 */ ]
}
```

## 步骤对象（steps[j]）—— 三种形态

### 形态 A：普通命令步骤（绝大多数）

```jsonc
{
  "cmd": "playwright-cli.cmd click \"getByRole('button', { name: '新增房间' })\"",
  "desc": "点击新增房间，打开新增弹窗"
}
```

- `cmd`：必需。**一条可直接在 Windows PowerShell 执行的 `playwright-cli.cmd` 命令**。命令语法以 `playwright-cli` 技能为准。命令里的双引号在 JSON 中转义为 `\"`。
- `desc`：必需。中文意图说明。执行顺利时不打印，失败或自愈时用来向人解释、并辅助 AI 理解「这一步本意是什么」。

### 形态 B：验证码识别步骤（captchaVision）

用于基础图形验证码：截取验证码图片 → AI 视觉识别 → 填入。复杂验证码会暂停等待人工。

```jsonc
{
  "captchaVision": {
    "screenshotRef": "e40",                                  // 验证码图片元素的 ref 或定位器
    "screenshotFilename": "case_files/登录测试/证据/captcha/login-captcha.png",  // 截图落盘路径
    "fillRef": "e42",                                        // 识别结果要填入的输入框 ref 或定位器
    "humanFallback": true                                    // 识别置信度低/复杂验证码时，是否暂停等人工。默认 true
  },
  "desc": "识别登录验证码并填入，复杂验证码暂停等待人工处理"
}
```

执行技能对该步骤的处理：`screenshot <screenshotRef> --filename=<screenshotFilename>` → 读图识别字符 → `fill <fillRef> "<识别值>"`。识别不可靠且 `humanFallback` 为 true 时，暂停并提示人工输入。

验证码步骤只包含 `captchaVision` 与 `desc`，不得同时放入 `cmd` 或 `envFill`。

### 形态 C：安全环境变量填写（envFill）

账号、密码和其他敏感值不得拼进命令字符串，使用：

```json
{
  "envFill": {
    "locator": {
      "by": "role",
      "role": "textbox",
      "value": "账号"
    },
    "env": "ADMIN_USERNAME",
    "submit": false
  },
  "desc": "从本机环境变量安全填入账号"
}
```

- `locator.by`：`role`、`label`、`placeholder`、`testId`、`text`、`selector`。
- `by=role` 时必须同时提供 `role`；`selector` 仅作兜底并触发人工复核警告。
- `env`：大写环境变量名。执行器从 `.env.ui-auto` 读取，通过进程环境传递，不输出真实值。
- `submit`：可选，填入后是否按 Enter，默认 false。

> 一个步骤对象必须且只能包含 `cmd`、`envFill`、`captchaVision` 中的一种。
> `captchaVision` 只能出现在用例的 `steps`；顶层 `setup`、顶层 `cleanup` 和用例 `cleanup` 只允许 `cmd` / `envFill`，以保证暂停恢复和清理行为确定。

## 断言怎么写

playwright-cli 无独立断言命令，断言通过 `run-code` / `eval` + 快照校验表达：

```jsonc
// URL 断言
{ "cmd": "playwright-cli.cmd run-code \"async page => { if (!page.url().includes('/rooms')) throw new Error('未跳转到 /rooms，当前 ' + page.url()); }\"", "desc": "断言已进入房间管理页" },

// 文本存在断言（借助 find，返回空即失败）
{ "cmd": "playwright-cli.cmd run-code \"async page => { await page.getByText('欢迎回来').waitFor({ timeout: 8000 }); }\"", "desc": "断言登录成功，出现欢迎文案" },

// 列表数量 / 负例：无匹配时应出现「暂无数据」
{ "cmd": "playwright-cli.cmd run-code \"async page => { await page.getByText('暂无数据').waitFor({ timeout: 5000 }); }\"", "desc": "断言无匹配房间号时展示空数据（负例）" }
```

`run-code` 内抛异常即视为该步失败——这是让执行技能「遇错即停」的关键。断言优先选**对用户可见的属性**（文本、URL、可见性），少依赖内部状态类名。

## 稳定性小抄（生成 cmd 时融入）

- **不要裸 `sleep` 思维**：能等具体元素就等元素（`waitFor`），实在需要固定等待才用 `waitForTimeout`，并在 `desc` 说明原因。
- **弹窗遮罩**：本地 `webpack-dev-server` 的 overlay 可能挡住点击（`iframe … intercepts pointer events`）。必要时在点击前 `run-code "async page => { await page.locator('#webpack-dev-server-client-overlay').evaluate(el => el.remove()).catch(()=>{}); }"` 清除遮罩。
- **原生弹窗**：`dialog-accept` / `dialog-dismiss` 要在触发点击的步骤之前或紧随其后安排，参考 playwright-cli 技能的 dialog 用法。
- **多屏 ref 不复用**：每换一屏先重新 `snapshot`，不要跨屏沿用旧 ref。

## 命名与环境变量

- 计划文件名 = slug = `<模块>-<协议>-<host>-<port>`，例：`rooms-http-localhost-3000`。
- 凭据使用 `envFill` + `ADMIN_USERNAME`、`ADMIN_PASSWORD` 等环境变量名；禁止在 `cmd` 中放入明文或尖括号占位符。

## 独立性与清理

- 用例默认应能独立执行，不依赖前一条用例残留的筛选、弹窗或测试数据。
- 创建数据的用例在同一用例内完成验证，并在 `cleanup` 删除测试数据。
- 浏览器关闭、录屏停止等计划级动作放在顶层 `cleanup`。
- `dependsOn` 只表达真实业务依赖，并且被依赖用例必须排在当前用例之前；依赖未成功时，执行器将该用例标为“未执行”。
