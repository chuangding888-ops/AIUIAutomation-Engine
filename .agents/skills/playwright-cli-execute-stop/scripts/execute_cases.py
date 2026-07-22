"""Windows 上确定性执行 AIUIAuto JSON 用例。

职责：
- 使用共享契约严格校验 JSON；
- 从 .env.ui-auto 安全加载环境变量，不打印变量值；
- 用参数数组而不是 shell 拼接执行 playwright-cli.cmd；
- 遇错即停，区分成功/失败/未执行/待人工；
- 失败时仍执行用例级和计划级 cleanup；
- captchaVision 截图后以退出码 3 暂停，供 Codex/人工识别后继续。

用法：
    python execute_cases.py <用例.json> [--result <结果.json>]
    python execute_cases.py <用例.json> --result <结果.json> --resume-after TC001:9
"""

from __future__ import annotations

import argparse
import ctypes
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


PASS = "成功"
FAIL = "失败"
NOT_RUN = "未执行"
WAITING = "待人工"
COMMAND_TIMEOUT_SECONDS = 180


def load_contract_module():
    contract_path = (
        Path(__file__).resolve().parents[2]
        / "playwright-cli-url-docs-to-json"
        / "scripts"
        / "case_contract.py"
    )
    spec = importlib.util.spec_from_file_location("aiuiauto_case_contract", contract_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载用例契约校验器：{contract_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CONTRACT = load_contract_module()


def load_env_file(path):
    values = {}
    env_path = Path(path)
    if not env_path.exists():
        return values
    for line_number, raw in enumerate(env_path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError(f"{env_path}:{line_number} 不是 KEY=VALUE 格式")
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            raise ValueError(f"{env_path}:{line_number} 环境变量名无效")
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        values[key] = value
    return values


def redact(text, secrets):
    result = str(text or "")
    for secret in sorted((x for x in secrets if x), key=len, reverse=True):
        result = result.replace(secret, "***")
    return result[-4000:]


def split_windows_commandline(command):
    if os.name != "nt":
        import shlex

        return shlex.split(command)
    argc = ctypes.c_int()
    command_line_to_argv = ctypes.windll.shell32.CommandLineToArgvW
    command_line_to_argv.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_int)]
    command_line_to_argv.restype = ctypes.POINTER(ctypes.c_wchar_p)
    argv = command_line_to_argv(command, ctypes.byref(argc))
    if not argv:
        raise OSError("CommandLineToArgvW 解析失败")
    try:
        return [argv[index] for index in range(argc.value)]
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(argv, ctypes.c_void_p))


def resolve_cli(value):
    candidate = shutil.which(value) if not Path(value).exists() else str(Path(value).resolve())
    if not candidate:
        raise FileNotFoundError(f"找不到 Playwright CLI：{value}")
    candidate_path = Path(candidate)
    if candidate_path.name.lower() == "playwright-cli.cmd":
        js_entry = candidate_path.parent / "node_modules" / "@playwright" / "cli" / "playwright-cli.js"
        node = shutil.which("node")
        if js_entry.exists() and node:
            return [node, str(js_entry)]
    return [str(candidate_path)]


def locator_code(locator):
    by = locator["by"]
    value = json.dumps(locator["value"], ensure_ascii=False)
    exact = "true" if locator.get("exact", False) else "false"
    if by == "role":
        role = json.dumps(locator["role"], ensure_ascii=False)
        return f"page.getByRole({role}, {{ name: {value}, exact: {exact} }})"
    if by == "label":
        return f"page.getByLabel({value}, {{ exact: {exact} }})"
    if by == "placeholder":
        return f"page.getByPlaceholder({value}, {{ exact: {exact} }})"
    if by == "testId":
        return f"page.getByTestId({value})"
    if by == "text":
        return f"page.getByText({value}, {{ exact: {exact} }})"
    return f"page.locator({value})"


def env_fill_args(step):
    spec = step["envFill"]
    env_name = spec["env"]
    target = locator_code(spec["locator"])
    submit = "await target.press('Enter');" if spec.get("submit", False) else ""
    code = (
        "async page => { "
        f"const value = process.env[{json.dumps(env_name)}]; "
        f"if (value === undefined || value === '') throw new Error('缺少环境变量 {env_name}'); "
        f"const target = {target}; await target.fill(value); {submit}"
        " }"
    )
    return ["run-code", code]


def command_args(step):
    parsed = split_windows_commandline(step["cmd"])
    if not parsed or Path(parsed[0]).name.lower() != "playwright-cli.cmd":
        raise ValueError("cmd 必须以 playwright-cli.cmd 开头")
    return parsed[1:]


def run_process(cli, args, env, secrets):
    try:
        completed = subprocess.run(
            [*cli, *args],
            cwd=Path.cwd(),
            env=env,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            shell=False,
            timeout=COMMAND_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as exc:
        detail = redact(
            "\n".join(str(x or "") for x in (exc.stdout, exc.stderr)),
            secrets,
        )
        return 124, f"命令超过 {COMMAND_TIMEOUT_SECONDS} 秒已停止。{detail}"
    detail = redact("\n".join(x for x in (completed.stdout, completed.stderr) if x), secrets)
    return completed.returncode, detail


def execute_step(step, cli, env, secrets):
    if "cmd" in step:
        returncode, detail = run_process(cli, command_args(step), env, secrets)
        return (PASS if returncode == 0 else FAIL), detail
    if "envFill" in step:
        env_name = step["envFill"]["env"]
        if not env.get(env_name):
            return FAIL, f"缺少环境变量 {env_name}"
        returncode, detail = run_process(cli, env_fill_args(step), env, secrets)
        return (PASS if returncode == 0 else FAIL), detail

    captcha = step["captchaVision"]
    screenshot_path = Path(captcha["screenshotFilename"])
    screenshot_path.parent.mkdir(parents=True, exist_ok=True)
    args = ["screenshot", captcha["screenshotRef"], "--filename", str(screenshot_path)]
    returncode, detail = run_process(cli, args, env, secrets)
    if returncode != 0:
        return FAIL, detail
    if not screenshot_path.exists() or screenshot_path.stat().st_size == 0:
        return FAIL, f"验证码截图未落盘或为空：{screenshot_path}"
    return WAITING, f"验证码已截图：{screenshot_path}；需识别后填入 {captcha['fillRef']}"


def default_result_path(plan_path, run_id):
    plan_path = plan_path.resolve()
    if plan_path.parent.name == "用例":
        return plan_path.parent.parent / "报告" / f"{run_id}-result.json"
    return plan_path.with_name(f"{run_id}-result.json")


def create_result(plan, plan_path, run_id):
    date_part = ""
    if run_id:
        ts_match = re.search(r"(\\d{8})T\\d{6}Z$", run_id)
        if ts_match:
            raw_date = ts_match.group(1)
            date_part = f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:8]}"
    return {
        "title": f"{plan_path.stem} UI 自动化执行报告",
        "meta": {
            "plan": str(plan_path),
            "runId": run_id,
            "被测地址": plan["baseUrl"],
            "测试场景": plan.get("notes", plan_path.stem),
            "日期": date_part,
        },
        "cases": [
            {
                "id": case["id"],
                "name": case["name"],
                "result": NOT_RUN,
                "steps": [{"desc": step["desc"], "result": NOT_RUN} for step in case["steps"]],
            }
            for case in plan["cases"]
        ],
        "captcha_note": "",
        "issues": [],
        "screenshots": [],
        "video": "",
        "footer": "",
    }


def write_result(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp_path.replace(path)


def parse_position(value, plan):
    match = re.fullmatch(r"(TC\d{3}):(\d+)", value or "")
    if not match:
        raise ValueError("位置必须使用 TC001:9 格式，步骤序号从 1 开始")
    case_id, step_text = match.groups()
    case_index = next((i for i, case in enumerate(plan["cases"]) if case["id"] == case_id), None)
    if case_index is None:
        raise ValueError(f"不存在用例 {case_id}")
    step_index = int(step_text) - 1
    if not 0 <= step_index < len(plan["cases"][case_index]["steps"]):
        raise ValueError(f"{case_id} 不存在第 {step_text} 步")
    return case_index, step_index


def run_cleanup(steps, label, cli, env, secrets, issues):
    ok = True
    for step in steps or []:
        status, detail = execute_step(step, cli, env, secrets)
        if status != PASS:
            ok = False
            issues.append(f"{label}失败：{step['desc']}；{detail}")
    return ok


def close_all_sessions(cli, env):
    """关闭所有残留浏览器会话（best-effort），为新执行清场。"""
    try:
        completed = subprocess.run(
            [*cli, "close-all"],
            cwd=Path.cwd(),
            env=env,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            shell=False,
            timeout=30,
        )
        return completed.returncode == 0
    except Exception:
        return False


def main():
    parser = argparse.ArgumentParser(description="安全、确定性执行 playwright-cli JSON 用例")
    parser.add_argument("input", help="JSON 用例文件")
    parser.add_argument("--env-file", default=".env.ui-auto", help="本机环境变量文件")
    parser.add_argument("--result", help="结果 JSON 路径")
    parser.add_argument("--cli", default="playwright-cli.cmd", help="Playwright CLI 入口或测试替身")
    parser.add_argument("--validate-only", action="store_true", help="只校验，不启动浏览器")
    parser.add_argument(
        "--resume-after",
        help="验证码已由 Codex/人工填入后，从指定步骤之后继续，例如 TC001:9",
    )
    args = parser.parse_args()

    plan_path = Path(args.input)
    try:
        plan = CONTRACT.load_json(plan_path)
        warnings = CONTRACT.assert_valid_plan(plan)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"用例校验失败：{exc}", file=sys.stderr)
        return 2
    for warning in warnings:
        print(f"警告：{warning}")
    if args.validate_only:
        print(f"校验通过：{len(plan['cases'])} 条用例")
        return 0

    env = os.environ.copy()
    try:
        loaded_env = load_env_file(args.env_file)
        env.update(loaded_env)
        env.setdefault("NO_UPDATE_NOTIFIER", "1")
        cli = resolve_cli(args.cli)
    except (OSError, ValueError) as exc:
        print(f"执行环境错误：{exc}", file=sys.stderr)
        return 2
    non_secret_keys = {"NO_UPDATE_NOTIFIER", "PYTHONUTF8"}
    secrets = [value for key, value in loaded_env.items() if key not in non_secret_keys]

    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{plan_path.stem}-{now}"
    result_path = Path(args.result) if args.result else default_result_path(plan_path, run_id)
    if args.resume_after:
        if not result_path.exists():
            print("--resume-after 必须配合已存在的 --result 文件", file=sys.stderr)
            return 2
        result = json.loads(result_path.read_text(encoding="utf-8-sig"))
        start_case, completed_step = parse_position(args.resume_after, plan)
        result["cases"][start_case]["steps"][completed_step]["result"] = PASS
        result["cases"][start_case]["result"] = NOT_RUN
        result["captcha_note"] = "验证码步骤已由 Codex或人工处理后继续执行。"
        start_step = completed_step + 1
    else:
        result = create_result(plan, plan_path, run_id)
        start_case, start_step = 0, 0
        if close_all_sessions(cli, env):
            print("已清理残留浏览器会话", file=sys.stderr)
        setup_ok = run_cleanup(plan.get("setup"), "计划 setup", cli, env, secrets, result["issues"])
        if not setup_ok:
            result["cases"][0]["result"] = FAIL
            result["cases"][0]["fail_reason"] = "计划 setup 失败"
            run_cleanup(plan.get("cleanup"), "计划 cleanup", cli, env, secrets, result["issues"])
            result["footer"] = "执行结束：计划 setup 失败，未进入用例。"
            write_result(result_path, result)
            print(f"计划 setup 失败；结果：{result_path}", file=sys.stderr)
            return 1

    case_status = {case["id"]: result["cases"][i]["result"] for i, case in enumerate(plan["cases"])}
    dependency_blocked = False
    for case_index in range(start_case, len(plan["cases"])):
        case = plan["cases"][case_index]
        case_result = result["cases"][case_index]
        missing = [dep for dep in case.get("dependsOn", []) if case_status.get(dep) != PASS]
        if missing:
            result["issues"].append(f"{case['id']} 因依赖未成功而未执行：{', '.join(missing)}")
            dependency_blocked = True
            continue
        first_step = start_step if case_index == start_case else 0
        failed = False
        for step_index in range(first_step, len(case["steps"])):
            step = case["steps"][step_index]
            status, detail = execute_step(step, cli, env, secrets)
            step_result = case_result["steps"][step_index]
            step_result["result"] = status
            if detail:
                step_result["detail"] = detail
            write_result(result_path, result)
            if status == WAITING:
                case_result["result"] = WAITING
                result["captcha_note"] = detail
                result["footer"] = f"执行暂停：{case['id']} 第 {step_index + 1} 步等待人工处理。"
                write_result(result_path, result)
                print(detail)
                print(
                    "处理并填入验证码后继续："
                    f"python {Path(__file__)} {plan_path} --result {result_path} "
                    f"--resume-after {case['id']}:{step_index + 1}"
                )
                return 3
            if status == FAIL:
                failed = True
                case_result["result"] = FAIL
                case_result["fail_reason"] = detail or f"第 {step_index + 1} 步失败"
                break

        cleanup_ok = run_cleanup(
            case.get("cleanup"),
            f"{case['id']} cleanup",
            cli,
            env,
            secrets,
            result["issues"],
        )
        if not cleanup_ok:
            failed = True
            case_result["result"] = FAIL
            case_result.setdefault("fail_reason", "用例 cleanup 失败")
        if failed:
            case_status[case["id"]] = FAIL
            run_cleanup(plan.get("cleanup"), "计划 cleanup", cli, env, secrets, result["issues"])
            result["footer"] = f"执行结束：因 {case['id']} 失败已停止，剩余用例未执行。"
            write_result(result_path, result)
            print(f"{case['id']} 失败，已停止；结果：{result_path}", file=sys.stderr)
            return 1
        case_result["result"] = PASS
        case_status[case["id"]] = PASS
        start_step = 0
        write_result(result_path, result)

    cleanup_ok = run_cleanup(plan.get("cleanup"), "计划 cleanup", cli, env, secrets, result["issues"])
    if dependency_blocked:
        result["footer"] = "执行结束：存在依赖未满足的用例，状态保留为未执行。"
    else:
        result["footer"] = "执行结束：已全部完成。" if cleanup_ok else "执行结束：用例完成，但计划 cleanup 失败。"
    write_result(result_path, result)
    print(f"执行完成；结果：{result_path}")
    return 0 if cleanup_ok and not dependency_blocked else 1


if __name__ == "__main__":
    raise SystemExit(main())
