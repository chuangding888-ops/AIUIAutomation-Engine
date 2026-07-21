"""AIUIAuto JSON 用例契约校验器（纯标准库）。

用法：
    python case_contract.py <用例.json>

同时供下游 Excel 转换器和执行器导入。JSON 使用 utf-8-sig 读取，
兼容 Windows PowerShell 5.1 常见的 UTF-8 BOM。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse


CASE_ID_RE = re.compile(r"^TC\d{3}$")
ENV_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
PLACEHOLDER_RE = re.compile(r"<[A-Z][A-Z0-9_]*>")
STEP_KINDS = ("cmd", "envFill", "captchaVision")
LOCATOR_KINDS = {"role", "label", "placeholder", "testId", "text", "selector"}


def load_json(path: str | Path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _nonempty_string(value):
    return isinstance(value, str) and bool(value.strip())


def _validate_relative_evidence_path(value, location, errors):
    if not _nonempty_string(value):
        errors.append(f"{location} 必须是非空字符串")
        return
    normalized = value.replace("\\", "/")
    p = PurePosixPath(normalized)
    if p.is_absolute() or re.match(r"^[A-Za-z]:", normalized):
        errors.append(f"{location} 禁止使用绝对路径")
    if ".." in p.parts:
        errors.append(f"{location} 禁止包含 ..")
    if not normalized.startswith("case_files/"):
        errors.append(f"{location} 必须归档到 case_files/")


def _validate_locator(locator, location, errors, warnings):
    if not isinstance(locator, dict):
        errors.append(f"{location} 必须是对象")
        return
    allowed = {"by", "value", "role", "exact"}
    extra = set(locator) - allowed
    if extra:
        errors.append(f"{location} 含未知字段：{', '.join(sorted(extra))}")
    by = locator.get("by")
    if by not in LOCATOR_KINDS:
        errors.append(f"{location}.by 必须是 {', '.join(sorted(LOCATOR_KINDS))} 之一")
    if not _nonempty_string(locator.get("value")):
        errors.append(f"{location}.value 必须是非空字符串")
    if by == "role" and not _nonempty_string(locator.get("role")):
        errors.append(f"{location}.role 在 by=role 时必填")
    if "exact" in locator and not isinstance(locator["exact"], bool):
        errors.append(f"{location}.exact 必须是布尔值")
    if by == "selector":
        warnings.append(f"{location} 使用 selector 兜底，请人工复核可访问性定位")


def _validate_step(step, location, errors, warnings):
    if not isinstance(step, dict):
        errors.append(f"{location} 必须是对象")
        return
    allowed = {"desc", *STEP_KINDS}
    extra = set(step) - allowed
    if extra:
        errors.append(f"{location} 含未知字段：{', '.join(sorted(extra))}")
    if not _nonempty_string(step.get("desc")):
        errors.append(f"{location}.desc 必须是非空字符串")
    present = [kind for kind in STEP_KINDS if kind in step]
    if len(present) != 1:
        errors.append(f"{location} 必须且只能包含 cmd、envFill、captchaVision 中的一种")
        return

    kind = present[0]
    if kind == "cmd":
        cmd = step["cmd"]
        if not _nonempty_string(cmd):
            errors.append(f"{location}.cmd 必须是非空字符串")
            return
        if not re.match(r"^playwright-cli\.cmd(?:\s|$)", cmd):
            errors.append(f"{location}.cmd 必须以 playwright-cli.cmd 开头")
        if any(token in cmd for token in ("\r", "\n", "|")):
            errors.append(f"{location}.cmd 禁止换行和管道")
        if PLACEHOLDER_RE.search(cmd):
            errors.append(f"{location}.cmd 禁止凭据占位符，请改用 envFill")
        filename_match = re.search(r'--filename(?:=|\s+)(?:"([^"]+)"|(\S+))', cmd)
        if filename_match:
            _validate_relative_evidence_path(
                filename_match.group(1) or filename_match.group(2),
                f"{location}.cmd --filename",
                errors,
            )
        artifact_match = re.match(
            r"^playwright-cli\.cmd\s+(?:-s=\S+\s+)?"
            r"(state-save|state-load|video-start)\s+(?:\"([^\"]+)\"|(\S+))",
            cmd,
        )
        if artifact_match:
            _validate_relative_evidence_path(
                artifact_match.group(2) or artifact_match.group(3),
                f"{location}.cmd {artifact_match.group(1)}",
                errors,
            )
        return

    if kind == "envFill":
        env_fill = step["envFill"]
        if not isinstance(env_fill, dict):
            errors.append(f"{location}.envFill 必须是对象")
            return
        extra = set(env_fill) - {"locator", "env", "submit"}
        if extra:
            errors.append(f"{location}.envFill 含未知字段：{', '.join(sorted(extra))}")
        env_name = env_fill.get("env")
        if not isinstance(env_name, str) or not ENV_NAME_RE.fullmatch(env_name):
            errors.append(f"{location}.envFill.env 必须是大写环境变量名")
        if "submit" in env_fill and not isinstance(env_fill["submit"], bool):
            errors.append(f"{location}.envFill.submit 必须是布尔值")
        _validate_locator(env_fill.get("locator"), f"{location}.envFill.locator", errors, warnings)
        return

    captcha = step["captchaVision"]
    if not isinstance(captcha, dict):
        errors.append(f"{location}.captchaVision 必须是对象")
        return
    extra = set(captcha) - {"screenshotRef", "screenshotFilename", "fillRef", "humanFallback"}
    if extra:
        errors.append(f"{location}.captchaVision 含未知字段：{', '.join(sorted(extra))}")
    for field in ("screenshotRef", "fillRef"):
        if not _nonempty_string(captcha.get(field)):
            errors.append(f"{location}.captchaVision.{field} 必须是非空字符串")
    _validate_relative_evidence_path(
        captcha.get("screenshotFilename"),
        f"{location}.captchaVision.screenshotFilename",
        errors,
    )
    if "humanFallback" in captcha and not isinstance(captcha["humanFallback"], bool):
        errors.append(f"{location}.captchaVision.humanFallback 必须是布尔值")


def _validate_steps(
    steps,
    location,
    errors,
    warnings,
    *,
    require_nonempty=False,
    allow_captcha=True,
):
    if not isinstance(steps, list):
        errors.append(f"{location} 必须是数组")
        return
    if require_nonempty and not steps:
        errors.append(f"{location} 至少包含一步")
    for index, step in enumerate(steps, 1):
        _validate_step(step, f"{location}[{index}]", errors, warnings)
        if not allow_captcha and isinstance(step, dict) and "captchaVision" in step:
            errors.append(f"{location}[{index}] 不允许 captchaVision；验证码只能放在用例 steps 中")


def _detect_dependency_cycles(dep_map, errors):
    visiting = set()
    visited = set()

    def visit(case_id, trail):
        if case_id in visiting:
            errors.append(f"用例依赖形成循环：{' -> '.join(trail + [case_id])}")
            return
        if case_id in visited:
            return
        visiting.add(case_id)
        for dep in dep_map.get(case_id, []):
            visit(dep, trail + [case_id])
        visiting.remove(case_id)
        visited.add(case_id)

    for case_id in dep_map:
        visit(case_id, [])


def validate_plan(data):
    """返回 (errors, warnings)。不修改输入。"""
    errors = []
    warnings = []
    if not isinstance(data, dict):
        return ["顶层必须是对象"], warnings

    allowed = {"baseUrl", "notes", "setup", "cleanup", "cases"}
    extra = set(data) - allowed
    if extra:
        errors.append(f"顶层含未知字段：{', '.join(sorted(extra))}")

    base_url = data.get("baseUrl")
    if not _nonempty_string(base_url):
        errors.append("baseUrl 必须是非空字符串")
    else:
        parsed = urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            errors.append("baseUrl 必须是有效的 http/https 地址")
    if not _nonempty_string(data.get("notes")):
        errors.append("notes 必须是非空字符串")

    if "setup" in data:
        _validate_steps(data["setup"], "setup", errors, warnings, allow_captcha=False)
    if "cleanup" in data:
        _validate_steps(data["cleanup"], "cleanup", errors, warnings, allow_captcha=False)

    cases = data.get("cases")
    if not isinstance(cases, list) or not cases:
        errors.append("cases 必须是至少包含一条用例的数组")
        return errors, warnings

    ids = []
    dep_map = {}
    for index, case in enumerate(cases, 1):
        location = f"cases[{index}]"
        if not isinstance(case, dict):
            errors.append(f"{location} 必须是对象")
            continue
        extra = set(case) - {"id", "name", "dependsOn", "steps", "cleanup"}
        if extra:
            errors.append(f"{location} 含未知字段：{', '.join(sorted(extra))}")
        case_id = case.get("id")
        if not isinstance(case_id, str) or not CASE_ID_RE.fullmatch(case_id):
            errors.append(f"{location}.id 必须符合 TC + 三位数字")
        else:
            ids.append(case_id)
        if not _nonempty_string(case.get("name")):
            errors.append(f"{location}.name 必须是非空字符串")
        depends = case.get("dependsOn", [])
        if not isinstance(depends, list) or any(not isinstance(x, str) for x in depends):
            errors.append(f"{location}.dependsOn 必须是字符串数组")
            depends = []
        if len(depends) != len(set(depends)):
            errors.append(f"{location}.dependsOn 不得重复")
        if isinstance(case_id, str):
            dep_map[case_id] = depends
        _validate_steps(case.get("steps"), f"{location}.steps", errors, warnings, require_nonempty=True)
        if "cleanup" in case:
            _validate_steps(
                case["cleanup"],
                f"{location}.cleanup",
                errors,
                warnings,
                allow_captcha=False,
            )

    if len(ids) != len(set(ids)):
        errors.append("用例 ID 必须全局唯一")
    id_set = set(ids)
    id_order = {case_id: index for index, case_id in enumerate(ids)}
    for case_id, depends in dep_map.items():
        for dep in depends:
            if dep == case_id:
                errors.append(f"{case_id} 不得依赖自身")
            elif dep not in id_set:
                errors.append(f"{case_id} 依赖不存在的用例 {dep}")
            elif id_order.get(dep, -1) >= id_order.get(case_id, -1):
                errors.append(f"{case_id} 依赖的 {dep} 必须排在当前用例之前")
    _detect_dependency_cycles(dep_map, errors)
    return errors, warnings


def assert_valid_plan(data):
    errors, warnings = validate_plan(data)
    if errors:
        raise ValueError("\n".join(errors))
    return warnings


def main():
    parser = argparse.ArgumentParser(description="校验 AIUIAuto JSON 用例契约")
    parser.add_argument("input", help="JSON 用例文件")
    args = parser.parse_args()
    try:
        data = load_json(args.input)
        errors, warnings = validate_plan(data)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"读取失败：{exc}", file=sys.stderr)
        return 1
    for warning in warnings:
        print(f"警告：{warning}")
    if errors:
        for error in errors:
            print(f"错误：{error}", file=sys.stderr)
        return 1
    print(f"校验通过：{args.input}（用例 {len(data['cases'])} 条）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
