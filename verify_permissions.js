const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

var BASE_URL = 'http://10.0.2.204:63114';
var EVIDENCE_DIR = path.join(__dirname, 'case_files', '合同支付权限验证', '证据');
var CAPTURE_DIR = path.join(EVIDENCE_DIR, 'capture');

var ACCOUNTS = [
  { name: 'AI_Test01', password: 'Fjsk@2026', label: '全权限' },
  { name: 'AI_Test02', password: 'Fjsk@2026', label: '部分权限' },
  { name: 'AI_Test03', password: 'Fjsk@2026', label: '仅查看' },
];

function ensureDir(dir) {
  if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
}

async function doLogin(page, account) {
  console.log('  [1] 打开登录页面...');
  await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 20000 });
  await page.waitForTimeout(2000);

  // 找到用户名输入框
  var usernameInput = page.locator('input[type="text"]').first();
  await usernameInput.waitFor({ timeout: 10000 });
  await usernameInput.click();
  await usernameInput.fill('');
  await usernameInput.fill(account.name);
  console.log('  [2] 已填写用户名: ' + account.name);

  // 找到密码输入框
  var passwordInput = page.locator('input[type="password"]').first();
  await passwordInput.waitFor({ timeout: 5000 });
  await passwordInput.click();
  await passwordInput.fill('');
  await passwordInput.fill(account.password);
  console.log('  [3] 已填写密码');

  await page.screenshot({ path: path.join(CAPTURE_DIR, account.name + '_01_填好凭据.png') });

  // 尝试多种方式点击登录
  var loginClicked = false;
  try {
    var loginBtn = page.locator('button').filter({ hasText: /登录|提交|login/i }).first();
    await loginBtn.click({ timeout: 5000 });
    loginClicked = true;
    console.log('  [4] 点击登录按钮');
  } catch (e) {
    console.log('  button登录失败，尝试input[type=submit]');
    try {
      await page.locator('input[type="submit"]').first().click({ timeout: 3000 });
      loginClicked = true;
    } catch (e2) {
      console.log('  尝试按Enter键提交');
      await passwordInput.press('Enter');
      loginClicked = true;
    }
  }

  await page.waitForTimeout(3000);
  var currentUrl = page.url();
  console.log('  登录后URL: ' + currentUrl);

  await page.screenshot({ path: path.join(CAPTURE_DIR, account.name + '_02_登录后.png') });
  return currentUrl;
}

async function checkDashboard(page, account) {
  var bodyText = await page.locator('body').innerText().catch(function() { return ''; });
  var lines = bodyText.split('\n').filter(function(l) { return l.trim(); });
  console.log('  页面可见菜单项: ' + lines.slice(0, 15).join(' | '));

  // 查找合同管理
  var hasContractMgmt = bodyText.includes('合同管理');
  var hasContractPay = bodyText.includes('合同支付');
  var hasContractPayOld = bodyText.includes('合同支付(旧)') || bodyText.includes('合同支付（旧）');

  console.log('  合同管理: ' + (hasContractMgmt ? '可见' : '不可见'));
  console.log('  合同支付: ' + (hasContractPay ? '可见' : '不可见'));
  console.log('  合同支付(旧): ' + (hasContractPayOld ? '可见' : '不可见'));

  // 如果有合同管理，尝试点击展开
  if (hasContractMgmt && !hasContractPay) {
    console.log('  尝试点击合同管理展开子菜单...');
    try {
      var mgmtLink = page.locator('li, div, span, a').filter({ hasText: '合同管理' }).first();
      await mgmtLink.click({ timeout: 3000 });
      await page.waitForTimeout(1500);
      var expandedText = await page.locator('body').innerText().catch(function() { return ''; });
      var lines2 = expandedText.split('\n').filter(function(l) { return l.trim(); });
      console.log('  展开后可见: ' + lines2.slice(0, 20).join(' | '));

      hasContractPay = expandedText.includes('合同支付');
      hasContractPayOld = expandedText.includes('合同支付(旧)') || expandedText.includes('合同支付（旧）');
      console.log('  展开后 合同支付: ' + (hasContractPay ? '可见' : '不可见'));
      console.log('  展开后 合同支付(旧): ' + (hasContractPayOld ? '可见' : '不可见'));
    } catch (e) {
      console.log('  点击合同管理失败: ' + e.message);
    }
  }

  // 截图
  await page.screenshot({ path: path.join(CAPTURE_DIR, account.name + '_03_合同管理区.png'), fullPage: true });

  // 找出特定按钮
  var allBtns = page.locator('button, a');
  var btnCount = await allBtns.count();
  var visibleBtns = [];
  for (var i = 0; i < Math.min(btnCount, 40); i++) {
    var btn = allBtns.nth(i);
    if (await btn.isVisible().catch(function() { return false; })) {
      var t = await btn.innerText().catch(function() { return ''; });
      if (t.trim()) visibleBtns.push(t.trim().replace(/\s+/g, ' '));
    }
  }
  console.log('  可见按钮(' + visibleBtns.length + '): ' + visibleBtns.join(' | '));

  return {
    hasContractMgmt: hasContractMgmt,
    hasContractPay: hasContractPay,
    hasContractPayOld: hasContractPayOld,
    visibleButtons: visibleBtns,
  };
}

async function main() {
  ensureDir(CAPTURE_DIR);
  console.log('=== 合同支付权限验证 ===');
  console.log('平台: ' + BASE_URL);

  var results = [];

  // 使用一个浏览器实例，每个账户用独立的 context
  var browser = await chromium.launch({ channel: 'chrome', headless: true });
  console.log('浏览器已启动');

  for (var ai = 0; ai < ACCOUNTS.length; ai++) {
    var account = ACCOUNTS[ai];
    console.log('\n========== ' + account.name + ' (' + account.label + ') ==========');

    var context = await browser.newContext({
      viewport: { width: 1920, height: 1080 },
      ignoreHTTPSErrors: true,
    });
    var page = await context.newPage();

    try {
      var loginUrl = await doLogin(page, account);
      var loggedIn = loginUrl.includes('dashboard') || loginUrl.includes('home') || loginUrl.includes('index');

      if (!loggedIn) {
        // 检查是否有错误提示
        var errorText = await page.locator('body').innerText().catch(function() { return ''; });
        console.log('  [WARN] 登录可能失败，页面内容: ' + errorText.substring(0, 200));
      }

      var dashResult = { hasContractMgmt: false, hasContractPay: false, hasContractPayOld: false, visibleButtons: [] };
      if (loggedIn) {
        console.log('  [OK] 登录成功，检查仪表盘...');
        dashResult = await checkDashboard(page, account);
      }

      results.push({
        account: account.name,
        label: account.label,
        loggedIn: loggedIn,
        contractMgmt: dashResult.hasContractMgmt,
        contractPay: dashResult.hasContractPay,
        contractPayOld: dashResult.hasContractPayOld,
        visibleButtons: dashResult.visibleButtons,
      });
    } catch (e) {
      console.error('  异常: ' + e.message);
      await page.screenshot({ path: path.join(CAPTURE_DIR, account.name + '_ERROR.png') }).catch(function() {});
      results.push({
        account: account.name, label: account.label,
        loggedIn: false, contractMgmt: false, contractPay: false, contractPayOld: false,
        error: e.message,
      });
    } finally {
      await page.close();
      await context.close();
    }
  }

  await browser.close();
  console.log('\n浏览器已关闭');

  // 汇总
  console.log('\n========== 验证结果汇总 ==========');
  console.log('账户          | 权限   | 登录 | 合同管理 | 合同支付 | 合同支付(旧)');
  console.log('-------------|--------|------|---------|---------|------------');
  for (var ri = 0; ri < results.length; ri++) {
    var r = results[ri];
    console.log(
      r.account.padEnd(13) + ' | ' +
      r.label.padEnd(6) + ' | ' +
      (r.loggedIn ? 'OK  ' : 'FAIL') + ' | ' +
      (r.contractMgmt ? '有   ' : '无   ') + ' | ' +
      (r.contractPay ? '有   ' : '无   ') + ' | ' +
      (r.contractPayOld ? '有' : '无')
    );
  }

  var resultPath = path.join(__dirname, 'case_files', '合同支付权限验证', '报告', 'verify-result.json');
  fs.writeFileSync(resultPath, JSON.stringify(results, null, 2), 'utf-8');
  console.log('\n结果: ' + resultPath);
}

main().catch(function(e) { console.error('FATAL: ' + e.message); process.exit(1); });
