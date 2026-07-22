# 丰匠数科 软件测试 UI 自动化指导规范文档

| 项目 | 信息 |
| --- | --- |
| 文档名称 | 《丰匠数科 软件测试 UI 自动化指导规范文档》 |
| 版本 | v1.0.0 |
| 发布日期 | 2026-05-19 |
| 编写团队 | 丰匠数科：测试组-丁闯 |

---

## 总目录

- [第一部分 基础入门篇](#第一部分-基础入门篇)
  - [1.1 UI 自动化测试概述](#11-ui-自动化测试概述)
  - [1.2 环境搭建与工具选择](#12-环境搭建与工具选择)
  - [1.3 核心概念与基础操作](#13-核心概念与基础操作)
  - [1.4 第一个自动化脚本实战](#14-第一个自动化脚本实战)
- [第二部分 进阶实战篇](#第二部分-进阶实战篇)
  - [2.1 测试框架设计基础](#21-测试框架设计基础)
  - [2.2 复杂场景处理](#22-复杂场景处理)
  - [2.3 自动化测试用例设计](#23-自动化测试用例设计)
  - [2.4 持续集成与持续测试](#24-持续集成与持续测试)
- [第三部分 高级提升篇](#第三部分-高级提升篇)
  - [3.1 高级框架设计](#31-高级框架设计)
  - [3.2 性能与稳定性优化](#32-性能与稳定性优化)
  - [3.3 自动化测试维护](#33-自动化测试维护)
- [第四部分 AI 专项篇](#第四部分-ai-专项篇)
  - [4.1 AI 在 UI 自动化中的应用全景](#41-ai-在-ui-自动化测试中的应用全景)
  - [4.3 大语言模型在自动化测试中的应用](#43-大语言模型在自动化测试中的应用)
- [全文小结与下一步](#全文小结与下一步)

---

# 第一部分 基础入门篇

> 本部分面向**零基础初学者**与**初级测试工程师**，目标是用最短路径让读者搭建好环境、理解核心概念、独立完成第一个 AI 辅助的 UI 自动化脚本。所有代码示例以 **Playwright + Python** 为主，必要时辅以 TypeScript。

## 1.1 UI 自动化测试概述

### 1.1.3 适用场景（入门级）

| 适用 | 不适用 |
| --- | --- |
| 核心业务主流程回归 | 频繁变动的早期原型 |
| 多浏览器兼容验证 | 纯算法/接口逻辑校验（用单测/接口测试） |
| 关键发布前冒烟 | 一次性的临时验证 |

## 1.2 环境搭建与工具选择

# 1. 检查 Python 3.10+
python --version

# 2. 创建虚拟环境
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. 安装 Playwright 与 pytest 插件
python -m pip install playwright pytest-playwright

# 4. 一键安装浏览器内核
python -m playwright install chromium

# 5. 验证
python -m playwright codegen https://playwright.dev
```

TypeScript 版本（前端团队可选）：

```powershell
npm.cmd init playwright@latest
npx.cmd playwright test
```

# 1. 配置代理环境变量
$env:HTTPS_PROXY = "http://proxy.corp:8080"
$env:HTTP_PROXY = "http://proxy.corp:8080"
# 2. 切换至国内/公司镜像
$env:PLAYWRIGHT_DOWNLOAD_HOST = "https://playwright.azureedge.net"
# 3. 重新安装
python -m playwright install chromium
```

## 1.3 核心概念与基础操作

### 1.3.1 元素定位最佳实践（入门级）

**优先级金字塔**（自上而下推荐）：

1. **角色 + 名称**：`page.get_by_role("button", name="登录")` —— 最稳，贴近用户视角。
2. **业务标签**：`page.get_by_label("用户名")` / `get_by_placeholder` / `get_by_text`。
3. **测试 ID**：`page.get_by_test_id("login-submit")`，需研发协作埋点。
4. CSS / XPath：仅作兜底，禁止依赖自动生成的 `nth-child`、深层路径。

**为什么用语义优先**：CSS class、id 经常是构建产物（如 `css-1k7p3qa`），版本变动就失效；而 `role` 和 `label` 来自浏览器无障碍树，对应用户实际感知，跨改版稳定性最高，同时能间接验证可访问性合规。

**反模式（务必避免）**：

```python
# 反例 1：依赖构建哈希
page.locator("button.css-7x9z1q-PrimaryButton")
# 反例 2：脆弱的绝对 XPath
page.locator("/html/body/div[2]/div[3]/form/button[1]")
# 反例 3：使用兄弟节点 nth-child
page.locator("form > div:nth-child(4) > button")
```

### 1.3.3 常用 API 速查（入门级）

```python
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    page = browser.new_page()
    page.goto("https://example.com/login")

    # 输入
    page.get_by_label("用户名").fill("alice")
    page.get_by_label("密码").fill("Passw0rd!")

    # 点击
    page.get_by_role("button", name="登录").click()

    # 等待 + 断言（推荐 expect，内置自动重试）
    expect(page.get_by_text("欢迎回来")).to_be_visible()

    # 截图
    page.screenshot(path="home.png", full_page=True)
    browser.close()
```

### 1.3.4 断言（入门级）

Playwright 的 `expect` 提供**自动等待**与**重试**，避免显式 `sleep`：

```python
expect(page).to_have_url("**/dashboard")
expect(page.get_by_role("heading")).to_have_text("我的工作台")
expect(page.get_by_test_id("cart-count")).to_have_text("3")
```

**断言三层模型**：

1. **路由层**：URL、Title——验证页面跳转正确。
2. **元素层**：可见性、文本、属性、数量——验证页面渲染正确。
3. **数据层**：表格行数、列表项内容、接口响应——验证业务数据正确。

> 写断言时优先选**对用户可见的属性**，少用元素内部状态（如 disabled 类名）；可见即真实，是 UI 自动化的核心准则。

# 登录按钮：忽略空格差异，使用语义角色
page.get_by_role("button", name="登 录")
# 记住我：通过 label 文本定位关联的 checkbox
page.get_by_label("记住我")
# 解释：class 名 btn-primary-xx 是构建产物哈希，每次发布会变，
# 而 role/label 来源于无障碍语义，跨改版稳定性显著更高。
```

## 1.4 第一个自动化脚本实战

### 1.4.1 从手动用例到自动化脚本（入门级）

**手动用例（示例）**：

> **TC-001 登录主流程**
> 1. 打开 `https://example.com/login`
> 2. 输入用户名 `alice`、密码 `Passw0rd!`
> 3. 点击「登录」
> 4. 断言：跳转 `/dashboard`，页面出现「欢迎回来, alice」

**转化要点**：将"步骤动词"映射到 Playwright API，将"预期"映射到 `expect` 断言。

**通用映射表**：

| 手动用例描述 | Playwright API |
| --- | --- |
| 打开页面 | `page.goto(url)` |
| 输入文本 | `locator.fill(text)` |
| 点击按钮/链接 | `locator.click()` |
| 选择下拉 | `locator.select_option(value)` |
| 勾选/取消 | `locator.check()` / `.uncheck()` |
| 验证跳转 | `expect(page).to_have_url(...)` |
| 验证可见 | `expect(locator).to_be_visible()` |
| 验证文本 | `expect(locator).to_have_text(...)` |

# tests/test_login.py
import pytest
from playwright.sync_api import Page, expect

@pytest.mark.smoke
def test_login_success(page: Page):
    page.goto("https://example.com/login")
    page.get_by_label("用户名").fill("alice")
    page.get_by_label("密码").fill("Passw0rd!")
    page.get_by_role("button", name="登录").click()

    expect(page).to_have_url("**/dashboard")
    expect(page.get_by_text("欢迎回来, alice")).to_be_visible()
```

```python
# conftest.py：失败自动截图
import pytest

@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    if rep.when == "call" and rep.failed:
        page = item.funcargs.get("page")
        if page:
            page.screenshot(path=f"artifacts/{item.name}.png", full_page=True)
```

**运行命令**：

```powershell
python -m pytest tests/test_login.py --headed --browser chromium `
  --html=report.html --self-contained-html
```

# 第二部分 进阶实战篇

> 受众：已掌握基础语法、能跑通单个脚本的初级测试工程师。
> 难度标注：**入门级**（必会）/ **进阶级**（项目中常用）/ **专家级**（架构级）。

## 2.1 测试框架设计基础

脚本写得多了，复制粘贴会爆炸。框架的目的不是炫技，而是让「定位变了改一处」「数据变了不改代码」「新人能照着写」。一个合格的初级工程师在第二年应当具备「拿到新项目，3 天内搭出可运行的框架雏形」的能力。本节按「POM → 数据驱动 → 关键字驱动 → AI 辅助」由浅入深展开。

### 2.1.1 Page Object Model（POM）详解 —— 进阶级

POM 是 UI 自动化最经典也最有效的设计模式。它的核心思想：**把一个页面抽象为一个类**，元素定位、业务动作、断言辅助都放在类里，测试用例只调方法、不写定位符。当 UI 改版时（比如按钮文本「登录」改成「立即登录」），只需修改对应 Page 类一处，所有引用它的用例零修改。

**POM 的三条设计纪律**：

1. **Page 只关心"页面能做什么"，不关心"业务想验证什么"**：测试断言尽量写在测试用例中，Page 内只放页面状态自检（例如 `is_loaded()`）。
2. **方法返回下一个页面对象**：表达页面跳转关系，如 `login()` 成功后返回 `DashboardPage`，便于链式调用。
3. **不在 Page 里写 sleep**：等待逻辑用 Playwright 内置自动等待或显式 `wait_for`。

**推荐工程目录**：

```
project/
├── pages/        # 页面对象（封装元素 + 动作）
├── components/   # 公共组件（顶栏、侧边栏、表格、弹窗）
├── tests/        # 测试用例（只关心业务流）
├── data/         # 测试数据（CSV/Excel/JSON）
├── utils/        # 通用工具（等待、截图、配置、通知）
└── conftest.py   # Pytest fixture
```

```python
# pages/login_page.py
from playwright.sync_api import Page

class LoginPage:
    URL = "https://example.com/login"

    def __init__(self, page: Page):
        self.page = page
        self.username = page.locator("#username")
        self.password = page.locator("#password")
        self.submit = page.get_by_role("button", name="登录")
        self.error_msg = page.locator(".error-tip")

    def open(self):
        self.page.goto(self.URL)
        return self

    def login(self, user: str, pwd: str):
        self.username.fill(user)
        self.password.fill(pwd)
        self.submit.click()
        return self
```

```python
# tests/test_login.py
def test_login_success(page):
    LoginPage(page).open().login("admin", "123456")
    assert page.url.endswith("/dashboard")
```

**常见问题与解决方案**

1. **Page 类过大**：单页超过 300 行时，按业务区拆分（如 `HeaderComponent`、`SideMenuComponent`）。
2. **断言写在 Page 里还是 Test 里**：业务断言写测试里，UI 自检（如「按钮可见」）可封装为 `Page.expect_loaded()`。
3. **元素定位频繁失效**：优先 `get_by_role` / `get_by_label`，避免长 XPath。

**AI 应用示例 —— 一键生成 POM 类**

> **提示词**：「以下是某登录页 HTML 片段，请基于 Playwright Python 同步 API 生成 POM 类 `LoginPage`，包含 `open / login / get_error` 方法，定位优先使用 `get_by_role` 与 `get_by_label`，附中文注释。HTML：……」

> **输出片段**：
> ```python
> class LoginPage:
>     def __init__(self, page):
>         self.page = page
>         self.user_input = page.get_by_label("用户名")
>         self.pwd_input  = page.get_by_label("密码")
>         self.login_btn  = page.get_by_role("button", name="登录")
>     ...
> ```

### 2.1.2 数据驱动测试 —— 进阶级

同一段流程跑不同数据，**用例代码一份、数据多份**。这一招能让一个登录用例瞬间覆盖 20 种边界场景。Pytest 中推荐用 `@pytest.mark.parametrize`，数据可来自代码常量、CSV、Excel、YAML 或工厂方法。

```python
import pytest, csv

def load_csv(path):
    with open(path, encoding="utf-8") as f:
        return [tuple(row) for row in csv.reader(f)][1:]

@pytest.mark.parametrize("user,pwd,expect", load_csv("data/login.csv"))
def test_login(page, user, pwd, expect):
    LoginPage(page).open().login(user, pwd)
    if expect == "ok":
        assert "/dashboard" in page.url
    else:
        assert LoginPage(page).error_msg.is_visible()
```

Excel 用 `openpyxl` 读取，造假数据用第三方库 `Faker`（支持中文姓名、手机号、身份证、地址等几十种类型，极适合注册/下单流程的随机化测试）：

```python
from faker import Faker
fake = Faker("zh_CN")
print(fake.name(), fake.phone_number(), fake.email())
```

**常见问题与解决方案**

1. **数据耦合导致用例相互影响**：每条用例独立账号，或在 `fixture` 里用 API 预置/清理数据。
2. **CSV 中文乱码**：统一 `utf-8-sig` 编码保存。
3. **数据量大执行慢**：用 `pytest-xdist` 并行（`-n auto`）。

**AI 应用示例 —— AI 生成测试数据**

> **提示词**：「为登录场景生成 10 条参数化测试数据，覆盖：正常登录、空用户名、空密码、超长字符、SQL 注入、特殊字符、错误密码、未注册账号。输出 CSV，列：username,password,expect。」

> **输出片段**：
> ```
> username,password,expect
> admin,123456,ok
> ,123456,empty_user
> admin,,empty_pwd
> ' OR 1=1 --,x,invalid
> ```

## 2.2 复杂场景处理

真实业务远不止「打开页面 + 点击按钮」。本节挑选 4 类初级工程师最常踩坑的复杂场景，给出 Playwright 的标准解法。原则始终一致：**少写 sleep，多用条件等待；优先用框架原语，少自己造轮子**。

### 2.2.1 弹窗 / iframe / 多窗口 —— 进阶级

```python
# JS 原生弹窗:先注册监听，再触发
page.once("dialog", lambda d: d.accept())
page.get_by_role("button", name="删除").click()

# iframe：先取 frame，再操作
frame = page.frame_locator("#pay-iframe")
frame.locator("#card-no").fill("6222000000000000")

# 多窗口：用 expect_popup 捕获
with page.expect_popup() as popup_info:
    page.get_by_text("打开新页").click()
new_page = popup_info.value
new_page.wait_for_load_state()
```

**常见问题与解决方案**

1. **iframe 内元素找不到**：确认 frame 已加载，再调用 `frame_locator`，不要用 page 直接定位。
2. **dialog 监听失效**：监听必须在触发点击**之前**注册。
3. **新窗口未完全加载就操作**：调用 `new_page.wait_for_load_state("networkidle")`。

### 2.2.2 文件上传与下载 —— 入门级

```python
# 上传
page.get_by_label("选择文件").set_input_files("data/avatar.png")

# 下载
with page.expect_download() as dl:
    page.get_by_text("导出报表").click()
dl.value.save_as("downloads/report.xlsx")
```

**常见问题与解决方案**

1. **隐藏的 `<input type=file>` 上传失败**：直接 `set_input_files`，无需点击触发框。
2. **下载弹出系统对话框**：Playwright 默认拦截，无需额外配置。
3. **拖拽上传**：用 `page.dispatch_event("drop", ...)` 或注入 `DataTransfer`。

### 2.2.3 动态元素与异步加载 —— 进阶级

现代 Web 应用大量使用 Vue/React 异步渲染，元素「写在 DOM 里」与「肉眼可见、可点击」之间往往隔着几百毫秒。固定 `time.sleep(3)` 会让用例既慢又脆——快了点不到、慢了浪费时间。核心原则：**不要用固定 `sleep`，要用条件等待**。Playwright 大部分动作已自带自动等待（默认 30 秒可见 + 可交互），只有少量场景需要显式等待。

```python
# 等元素可见
page.locator(".list-item").first.wait_for(state="visible", timeout=10000)
# 等接口返回
with page.expect_response("**/api/orders") as resp:
    page.get_by_text("查询").click()
assert resp.value.status == 200
```

## 2.3 自动化测试用例设计

### 2.3.1 设计原则 —— 入门级

不是所有手工用例都值得自动化，盲目铺量只会让回归套件越跑越久、维护越来越苦。掌握以下五条原则，能让你在评审会上说服 leader「为什么这条用例**不**做自动化」：

- **ROI 优先**：高频回归、人工成本高的流程优先自动化；一次性需求、UI 频繁改版的探索性场景不做。
- **稳定性优先**：能 API 验证的不放 UI；能 mock 的不依赖三方；底层校验下沉到接口层。
- **优先级分层**：P0 冒烟（登录、下单核心链路）每次提交跑；P1 回归每日跑；P2 全量周末跑。
- **单一职责**：一个用例只验证一件事，便于定位失败原因，避免「一个 setUp 错全套挂」。
- **可独立运行**：禁止用例间依赖执行顺序；用 fixture 做数据隔离，每条用例可单独 rerun。

**常见问题与解决方案**

1. **用例越加越多、跑越来越慢**：定期淘汰失效用例，分级执行。
2. **失败定位困难**：失败自动截图 + 录像 + trace（Playwright `--tracing on`）。
3. **环境数据脏**：测试前后用 API 重置数据，或用独立租户。

## 2.4 持续集成与持续测试

「跑得通」只是起点，「自动跑、有人看、出问题立刻通知」才是闭环。本节给出最常见的两套 CI 方案（GitHub Actions / Jenkins）的可直接复制模板。

# .github/workflows/ui-test.yml
name: UI Auto Test
on:
  push:
    branches: [main, develop]
  schedule:
    - cron: '0 2 * * *'   # 每天凌晨 2 点
  workflow_dispatch:

jobs:
  e2e:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.11' }
      - name: Install
        run: |
          pip install -r requirements.txt
          playwright install --with-deps chromium
      - name: Run tests
        run: pytest -n auto --alluredir=report/allure-results
      - name: Upload report
        if: always()
        uses: actions/upload-artifact@v4
        with: { name: allure-report, path: report/ }
```

# utils/notify.py 飞书机器人
import requests, os
def feishu(text):
    requests.post(os.environ["FEISHU_WEBHOOK"],
                  json={"msg_type": "text", "content": {"text": text}})
```

在 `conftest.py` 的 `pytest_sessionfinish` 钩子里汇总通过率、失败数、报告地址，一键推送钉钉/飞书/邮件。推荐为不同分支配置不同 webhook：主干失败推到核心群、特性分支失败仅推给提交人，避免**通知疲劳**导致大家不再看群。

> **小结**：本篇围绕「框架—场景—用例—CI」四条主线，让自动化从「能跑」走向「跑得稳、跑得多、跑得快」。AI 在每一环都能提速：生成 POM、造数据、设计用例、写 pipeline，但**人工 review 是底线**。下一篇《高级提升篇》将进入性能、可视化对比、自愈框架等深水区。

---

# 第三部分 高级提升篇

> 受众：中高级测试开发工程师、测试架构师、技术负责人。
> 难度标注：**入门级**（架构层基础概念）/ **进阶级**（项目级落地常用）/ **专家级**（架构师/平台级）。
> 阅读建议：本篇假设读者已经掌握 POM、数据驱动、CI 集成等进阶能力，聚焦「**让框架活得更久、跑得更快、维护成本更低**」。

## 3.1 高级框架设计

进阶阶段我们把「页面」抽象成 POM 就够用了；到了平台级、跨业务线规模，框架必须能承载 **多业务、多端、多团队、多年迭代**。设计的核心不再是「能跑通」，而是「**改动隔离**」与「**能力复用**」。

### 3.1.1 分层架构：用例层 / 业务层 / 操作层 / 驱动层 —— 进阶级

四层结构是大型 UI 自动化项目的事实标准。每一层只对下一层依赖，向上层暴露稳定接口，任何一层替换不影响其它层：

| 层级 | 职责 | 典型产物 |
|---|---|---|
| 用例层（Test） | 编排业务流、断言业务结果 | `test_*.py`、BDD `.feature` |
| 业务层（Service / Flow） | 多页面组合的端到端业务动作 | `checkout_flow.py`、`onboarding_service.py` |
| 操作层（Page / Component） | 单页面 / 单组件的元素与原子动作 | `LoginPage`、`HeaderComponent` |
| 驱动层（Driver / Core） | 浏览器/设备启动、等待、截图、日志、配置 | `BrowserFactory`、`WaitUtils`、`ConfigLoader` |

```python
# 业务层示例：跨多个页面，封装一次完整下单
class CheckoutFlow:
    def __init__(self, page):
        self.login = LoginPage(page)
        self.product = ProductPage(page)
        self.cart = CartPage(page)
        self.pay = PaymentPage(page)

    def buy(self, sku: str, user: dict, card: dict) -> str:
        self.login.open().login(user["name"], user["pwd"])
        self.product.search(sku).add_to_cart()
        self.cart.open().checkout()
        return self.pay.pay_with(card).get_order_id()

# 用例层：只关心业务语义，不关心点哪个按钮
def test_checkout_with_credit_card(page, user, card):
    order_id = CheckoutFlow(page).buy("SKU-001", user, card)
    assert order_id.startswith("ORD")
```

**常见问题与解决方案**

1. **业务层与操作层职责混淆**：判断准则是「是否跨页面」。跨 ≥2 个页面或包含业务校验的，归业务层。
2. **驱动层耦合具体框架**：将 `page` / `driver` 包装为统一抽象 `UIContext`，便于未来从 Selenium 切到 Playwright。
3. **分层带来调用冗长**：用 `__call__` 或 fluent API 串联，例如 `flow.login().search().pay()`，并约定一行不超过 3 个链式调用。

**AI 应用示例 —— 自动生成业务层骨架**

> **提示词**：「我现在已有 `LoginPage`、`ProductPage`、`CartPage`、`PaymentPage` 四个 POM，请基于 Playwright Python 生成 `CheckoutFlow` 业务层类，方法包含 `buy(sku, user, card) -> order_id`，要求：① 每一步加 logger.info 日志；② 任意一步异常时截图保存到 `artifacts/<timestamp>.png`；③ 输出可直接运行的代码。」

> **输出片段**：
> ```python
> class CheckoutFlow:
>     def __init__(self, page):
>         self.page = page
>         self.logger = logging.getLogger(self.__class__.__name__)
>         ...
>     def buy(self, sku, user, card):
>         try:
>             self.logger.info(f"step1 login as {user['name']}")
>             LoginPage(self.page).open().login(user["name"], user["pwd"])
>             ...
>         except Exception:
>             self.page.screenshot(path=f"artifacts/{int(time.time())}.png")
>             raise
> ```

# 失败钩子注册
class FailureHandler:
    hooks = []
    @classmethod
    def register(cls, fn): cls.hooks.append(fn); return fn

@FailureHandler.register
def attach_screenshot(item, exc): item.user_properties.append(("screenshot", capture()))
```

**常见问题与解决方案**

1. **插件互相依赖导致顺序混乱**：用 `tryfirst / trylast` 显式声明优先级，避免隐式。
2. **配置切环境频繁出错**：将「环境矩阵」从代码移到 CI 变量，本地用 `.env` 覆盖。
3. **插件版本漂移**：在 `requirements.txt` 中锁定主版本，通过 `pip-compile` 生成 lock 文件。

## 3.2 性能与稳定性优化

UI 自动化的两大顽疾：**慢** 与 **抖**。优化前先量化，再下手。建议每条用例打点（启动、首屏、关键步骤），用 `pytest --durations=20` 找出 Top 慢用例。

### 3.2.1 脚本执行速度优化 —— 进阶级

三大杠杆：**等待方式**、**网络**、**追踪开销**。

```python
# 1) 智能等待替代 sleep
page.locator(".price").wait_for(state="visible")  # 替代 time.sleep(2)

# 2) 网络 mock：与前端不相关的接口直接拦截，省 70% 等待
page.route("**/api/recommend/**", lambda r: r.fulfill(status=200, json=[]))
page.route("**/analytics/**", lambda r: r.abort())

# 3) 关闭 trace/视频（仅在调试时开启）
context = browser.new_context(record_video_dir=None)
# CI 中关闭 trace
# 仅失败时开启：用 pytest-playwright 的 --tracing=retain-on-failure
```

其它技巧：① 复用浏览器上下文（`storage_state` 跳过登录）；② headless 模式比 headed 快 30%+；③ 静态资源（图片/字体）按需 abort；④ 用 `expect(...).to_have_count()` 替代轮询。

**常见问题与解决方案**

1. **登录占了 30% 时间**：用 API 登录拿 cookie，`context.add_cookies()` 注入。
2. **mock 后线上回归漏 bug**：mock 仅用于「非被测域」流量，业务接口走真实。
3. **trace 文件巨大**：CI 中只对失败用例保留，成功用例归档前删除。

**AI 应用示例 —— 性能审计**

> **提示词**：「下面是 pytest-playwright 一次执行的 trace.json 摘要（已脱敏），请定位耗时 Top3 的操作类型并给出可执行优化建议（含 API 名称），按收益排序输出表格。」

> **输出片段**：
> ```
> | 排名 | 操作 | 累计耗时 | 建议 |
> | 1 | networkidle 等待 | 42s | 改 domcontentloaded，避免长尾埋点拖累 |
> | 2 | 静态图片加载 | 18s | route 拦截 *.png/*.jpg，命中 abort |
> ```

### 3.2.2 元素定位稳定性：多策略容错 —— 进阶级

定位失败 ≠ 元素不存在，可能是渲染慢、属性变了、被遮挡。引入「**多策略 + 自动回退**」可以显著降低抖动。

```python
class SmartLocator:
    def __init__(self, page, *strategies):
        self.page = page
        self.strategies = strategies   # ("role:button:登录", "label:登录", "css:#login")

    def find(self, timeout=5000):
        last_err = None
        for s in self.strategies:
            try:
                loc = self._build(s)
                loc.wait_for(state="visible", timeout=timeout)
                return loc
            except Exception as e:
                last_err = e
        raise last_err
```

**常见问题与解决方案**

1. **多策略掩盖真实问题**：每次回退命中要打 warning 日志，并周度复盘前端是否真改了。
2. **shadow DOM 定位失败**：Playwright 默认穿透 shadow，Selenium 需 `execute_script` 走 JS。
3. **同一文案多元素命中**：增加 `nth` 或父容器 scope，禁止裸 `get_by_text`。

### 3.2.3 并行执行与分布式 —— 进阶级

并行是「线性时间 → 对数时间」的关键。两条主流路线：

- **Playwright workers**：天然支持，`pytest -n 8 --dist=loadfile`，按文件分发避免同文件 fixture 冲突。
- **Selenium Grid 4 / Moon / Selenoid**：容器化节点池，配合 K8s 实现按需扩容，每个节点起一个独立浏览器。

```yaml
# selenium-grid docker-compose.yml 节选
services:
  hub:
    image: selenium/hub:4.20
  chrome:
    image: selenium/node-chromium:4.20
    shm_size: 2gb
    environment:
      - SE_NODE_MAX_SESSIONS=4
      - SE_EVENT_BUS_HOST=hub
    deploy: { replicas: 5 }
```

**常见问题与解决方案**

1. **并行下数据冲突**：每个 worker 用独立账号池或唯一前缀（uuid）造数据。
2. **资源不足导致随机失败**：监控容器 `shm_size`、CPU 使用率，节点设置 `MAX_SESSIONS` 上限。
3. **同一 worker 上下文污染**：fixture 用 `scope="function"` + `new_context()` 隔离 cookie。

### 3.2.4 AI 智能失败重试与自愈 —— 专家级

传统 retry 是「失败原样再跑一次」，AI 自愈尝试「**理解失败原因，修改脚本/定位后再跑**」。代表方案：

- **Healenium**（开源，Selenium 生态）：本地 DB 记录每次定位的 DOM 快照，失败时用相似度算法在新 DOM 中找最像的元素并替换。
- **TestRigor / Mabl**：商业 SaaS，自然语言用例 + 云端模型，运行期跟踪页面变更并自动修订脚本。
- **自研 LLM 自愈**：失败时把「报错栈 + 当前 DOM 片段 + 原定位」喂给 LLM，要求输出新的稳定定位，再灰度生效。

```python
def self_heal(page, original_selector, error):
    dom = page.locator("body").inner_html()[:8000]
    prompt = f"原定位 {original_selector} 失效，错误：{error}。基于以下 DOM 找一个更稳定的 Playwright 定位（优先 role/label），只返回一行表达式：\n{dom}"
    new_sel = call_llm(prompt).strip()
    if validate(page, new_sel):
        record_patch(original_selector, new_sel)   # 后续 PR 中合入
        return page.locator(new_sel)
    raise error
```

**常见问题与解决方案**

1. **自愈把错的元素当对的，掩盖 bug**：自愈结果必须经「断言校验 + 二次截图人工 review」才合入。
2. **LLM 输出不稳定**：温度调 0，给定 schema（如 `{"selector":"..."}`）+ 输出校验。
3. **修改未回写仓库**：把每次自愈结果写到 `patches/` 目录，定时生成 PR，保留人工把关。

---

## 3.3 自动化测试维护

行业数据：UI 自动化用例 **1 年衰减率约 30%~50%**。如果没有维护机制，2 年后用例库一半在「假绿」或「假红」。

### 3.3.1 维护痛点全景 —— 入门级（认知必备）

| 痛点 | 现象 | 根因 |
|---|---|---|
| 定位失效 | 元素 id 变、class 变、xpath 变 | 前端重构、组件库升级 |
| 业务流变更 | 多了一步弹窗、字段顺序换了 | 产品迭代、A/B 实验 |
| 数据漂移 | 测试账号被人占用、库被清 | 数据生命周期无管理 |
| 用例膨胀 | 同一场景多份用例，互相打架 | 缺少用例评审与归档 |
| 噪声告警 | 偶发失败被忽视，真问题被淹没 | 失败分类与归因缺失 |

### 3.3.2 AI 驱动维护 —— 专家级

落地路径分三步：**感知 → 决策 → 执行**。

1. **感知**：每次 CI 运行存档 DOM 快照、视觉截图、网络流量，建立基线。
2. **决策**：失败时对比基线，区分「环境波动 / 真实 bug / 脚本陈旧」，AI 给出标签。
3. **执行**：标签为「脚本陈旧」的，自动生成 patch PR；「真实 bug」的，自动建 Jira 工单并附复现链接。

```python
# 失败分类的 Prompt 模板（节选）
SYSTEM = "你是测试结果归因助手，输入是失败堆栈+DOM diff+网络日志，输出 JSON：{label, reason, suggestion}"
LABELS = ["env_flaky", "real_bug", "stale_script", "data_issue"]
```

**常见问题与解决方案**

1. **基线本身就脏**：基线必须来自「已稳定 N 次」的运行，新接入用例 7 天内不参与基线对比。
2. **误判率高**：先在影子模式跑 2 周，与人工标注对齐 ≥ 85% 再上自动 PR。
3. **AI 成本失控**：仅失败用例触发 LLM，且 DOM 做摘要（结构哈希 + 关键差异）后再喂。

### 3.3.3 AI 检测页面变化并更新脚本（Visual Diff + LLM Patch）—— 专家级

视觉对比（pixelmatch / Applitools）告诉你「**哪里变了**」，LLM 告诉你「**脚本怎么改**」。流程：

```
基线截图 ──┐
当前截图 ──┤── diff mask ──> 标注区域(x,y,w,h)
             │
             └── 定位映射 ──> 受影响的脚本/PageObject ──> LLM 生成 patch ──> 自动 PR
```

**AI 应用示例 —— 视觉差异驱动脚本修复**

> **提示词**：「以下是 PageObject 文件 `login_page.py` 全文 + 视觉 diff 报告（变更区域：登录按钮文案 `登录` → `立即登录`，位置近似 `get_by_role('button')`）。请输出 unified diff 格式补丁，仅修改必要行，保留缩进与注释。」

> **输出片段**：
> ```diff
> -        self.submit = page.get_by_role("button", name="登录")
> +        self.submit = page.get_by_role("button", name="立即登录")
> ```

**常见问题与解决方案**

1. **样式抖动导致 diff 噪声**：忽略字体反锯齿差异、设置阈值 ≥ 0.1。
2. **AI 修改了不该改的行**：使用「最小 diff」prompt + AST 校验，限定只改 locator。
3. **多语言切换误报**：基线按 locale 分目录管理，禁止跨 locale 比对。

### 3.3.4 用例生命周期管理 —— 进阶级

把用例当产品来管：**创建—评审—稳定—衰退—废弃**。建议在用例上挂元数据：

```python
@pytest.mark.suite("regression")
@pytest.mark.owner("wufq")
@pytest.mark.created("2025-03-01")
@pytest.mark.last_stable("2026-04-12")
def test_export_report(page): ...
```

配合 dashboard 自动识别：连续 30 天未触发 / 连续失败 >5 次 / 等价覆盖率 > 80% 的用例，进入「待合并/待废弃」队列。

**常见问题与解决方案**

1. **没人愿意删用例**：用「保留分支 + 归档目录」代替删除，30 天无回滚则物理删。
2. **owner 离职导致用例无人认领**：每月扫一次，按 git blame 自动重新分配。
3. **合并用例丢覆盖**：合并前用 coverage 工具比对前后接口/组件覆盖差集。

---

## 3.4 跨平台与跨浏览器

UI 自动化进入「**一份用例，多端运行**」阶段，关注点从「能跑」转向「**跑得一致**」。

# Playwright on BrowserStack
caps = {
    "browser": "edge", "browser_version": "latest",
    "os": "Windows", "os_version": "11",
    "name": "checkout_e2e", "build": "ci-1234",
    "browserstack.username": os.getenv("BS_USER"),
    "browserstack.accessKey": os.getenv("BS_KEY")
}
ws = f"wss://cdp.browserstack.com/playwright?caps={json.dumps(caps)}"
browser = playwright.chromium.connect(ws)
```

**常见问题与解决方案**

1. **本地通过云端失败**：多为字体/分辨率/时区差异，CI 锁定 `viewport / locale / tz`。
2. **云端日志/视频拉取慢**：失败时只下载 trace，截图走 S3 直链。
3. **并发上限被打满**：按 suite 分级，冒烟用本地，全量回归走云端。

# pywinauto 示例：打开记事本，输入并保存
from pywinauto.application import Application
app = Application(backend="uia").start("notepad.exe")
edit = app.window(title_re=".*记事本").child_window(control_type="Edit")
edit.type_keys("hello UI automation", with_spaces=True)
app.window(title_re=".*记事本").menu_select("文件->保存")
```

**常见问题与解决方案**

1. **元素无 AutomationId**：用 `control_type + 父级路径` 组合，或借助 Inspect.exe 重新标注。
2. **多屏分辨率影响坐标**：禁用「按坐标点击」，统一通过控件 API。
3. **应用启动慢**：用 `wait("ready", timeout=30)` 而非 `time.sleep`，并预热常驻进程。

# 第四部分 AI 专项篇

> 受众：全员必学｜难度：入门 → 进阶 → 专家｜定位：UI 自动化测试与 AI 能力深度融合的实战手册

随着大语言模型（LLM）与多模态视觉模型的成熟，UI 自动化测试正从「写脚本、跑回归」的传统模式，迈入「描述意图、AI 生成与自愈」的新范式。本篇聚焦 AI 在 UI 自动化中的全流程落地方法、工具选型、提示词工程与未来演进，要求全员掌握「入门级」内容，鼓励团队骨干进阶到「专家级」实战。

## 4.1 AI 在 UI 自动化测试中的应用全景

**【入门级】** AI 在 UI 自动化测试中至少覆盖以下 7 大场景：测试用例生成、脚本生成、元素智能定位、用例自愈、结果分析、缺陷归因、用例维护。每个场景的核心价值都是「降低人力成本」与「提升用例稳定性」。

## 4.3 大语言模型在自动化测试中的应用

# 全文小结

> **从能跑通一个脚本，到建立可度量、可演进的工程体系，再到用 AI 把维护本身也自动化——这是一条贯穿初学者到测试负责人的完整成长路径。**

---

> **丰匠数科：测试组-丁闯**
>
> 首版发布日期：2026-07-22 · 版本号：v1.0.0

