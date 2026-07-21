"""把 playwright-cli JSON 用例转成便于评审的 Excel。

用法：
    python json_to_excel.py <输入.json> [输出.xlsx]

输入结构：见 playwright-cli-url-docs-to-json/references/test-case.schema.json。
输出：两个 sheet —— 「计划摘要」「用例列表」。
"""
import json
import importlib.util
import re
import sys
from pathlib import Path

try:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
except ImportError as exc:
    raise SystemExit("缺少 openpyxl，无法生成 Excel；请先由用户确认后安装该依赖。") from exc

HEADER_FILL = PatternFill("solid", start_color="1F4E78")
HEADER_FONT = Font(bold=True, color="FFFFFF")
UNSURE_FILL = PatternFill("solid", start_color="FFF2CC")
WRAP_TOP = Alignment(wrap_text=True, vertical="top")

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


def classify(steps):
    """返回 (是否不确定, 原因列表)。命中需要人工重点复核的信号即标注。"""
    reasons = []
    for st in steps:
        if "captchaVision" in st:
            reasons.append("含验证码识别步骤")
            continue
        if "envFill" in st:
            reasons.append(f"需要环境变量 {st['envFill'].get('env', '')}")
            continue
        cmd = st.get("cmd", "")
        # 纯 CSS/XPath 兜底定位（排除语义定位 getByRole/getByLabel/... 与 ref eNN）
        if re.search(r'"(/{1,2}|#|\.[a-zA-Z]|css=|xpath=)', cmd) and "getBy" not in cmd:
            reasons.append("使用 CSS/XPath 兜底定位")
    # 去重保序
    seen, uniq = set(), []
    for r in reasons:
        if r not in seen:
            seen.add(r)
            uniq.append(r)
    return (len(uniq) > 0), uniq


def step_detail(steps):
    lines = []
    for i, st in enumerate(steps, 1):
        desc = st.get("desc", "")
        if "captchaVision" in st:
            cv = st["captchaVision"]
            action = f"[验证码] 截图 {cv.get('screenshotRef','')} → 识别 → 填入 {cv.get('fillRef','')}"
        elif "envFill" in st:
            ef = st["envFill"]
            locator = ef.get("locator", {})
            action = (
                f"[安全凭据] 从环境变量 {ef.get('env','')} 读取 → "
                f"填入 {locator.get('by','')}:{locator.get('value','')}"
            )
        else:
            action = st.get("cmd", "")
        lines.append(f"{i}. {desc}  →  {action}")
    return "\n".join(lines)


def build(data, out_path):
    CONTRACT.assert_valid_plan(data)
    cases = data.get("cases", [])
    wb = Workbook()

    # Sheet 1 计划摘要
    s1 = wb.active
    s1.title = "计划摘要"
    case_steps = sum(len(c.get("steps", [])) for c in cases)
    setup_steps = data.get("setup", [])
    plan_cleanup_steps = data.get("cleanup", [])
    case_cleanup_steps = sum(len(c.get("cleanup", [])) for c in cases)
    total_steps = case_steps + case_cleanup_steps + len(setup_steps) + len(plan_cleanup_steps)
    unsure_count = sum(
        1
        for c in cases
        if classify(c.get("steps", []) + c.get("cleanup", []))[0]
    )
    rows = [
        ("字段", "值"),
        ("baseUrl", data.get("baseUrl", "")),
        ("notes", data.get("notes", "")),
        ("用例总数", len(cases)),
        ("用例步骤总数", case_steps),
        ("用例 cleanup 步骤总数", case_cleanup_steps),
        ("计划 setup 步骤数", len(setup_steps)),
        ("计划 cleanup 步骤数", len(plan_cleanup_steps)),
        ("计划 setup 明细", step_detail(setup_steps)),
        ("计划 cleanup 明细", step_detail(plan_cleanup_steps)),
        ("被标注不确定的用例数", unsure_count),
        ("说明", "本表由 playwright-cli-json-case-to-excel 生成，仅用于评审；执行以 JSON 为准。"),
    ]
    for r in rows:
        s1.append(r)
    for cell in s1[1]:
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
    s1.column_dimensions["A"].width = 24
    s1.column_dimensions["B"].width = 90
    for row in s1.iter_rows(min_row=2):
        row[1].alignment = WRAP_TOP

    # Sheet 2 用例列表
    s2 = wb.create_sheet("用例列表")
    headers = [
        "用例ID",
        "用例名称",
        "步骤数",
        "清理步骤数",
        "不确定",
        "不确定说明",
        "步骤明细",
        "清理步骤明细",
    ]
    s2.append(headers)
    for cell in s2[1]:
        cell.fill, cell.font, cell.alignment = HEADER_FILL, HEADER_FONT, Alignment(horizontal="center")

    for c in cases:
        steps = c.get("steps", [])
        cleanup = c.get("cleanup", [])
        unsure, reasons = classify(steps + cleanup)
        s2.append([
            c.get("id", ""),
            c.get("name", ""),
            len(steps),
            len(cleanup),
            "是" if unsure else "否",
            "；".join(reasons),
            step_detail(steps),
            step_detail(cleanup),
        ])
        if unsure:
            for cell in s2[s2.max_row]:
                cell.fill = UNSURE_FILL

    widths = [12, 30, 8, 10, 8, 26, 90, 70]
    for i, w in enumerate(widths, 1):
        s2.column_dimensions[get_column_letter(i)].width = w
    for row in s2.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = WRAP_TOP

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    return len(cases), total_steps, unsure_count


def main():
    if len(sys.argv) < 2:
        print("用法: python json_to_excel.py <输入.json> [输出.xlsx]", file=sys.stderr)
        sys.exit(1)
    in_path = Path(sys.argv[1])
    out_path = Path(sys.argv[2]) if len(sys.argv) > 2 else in_path.with_suffix(".xlsx")
    try:
        data = json.loads(in_path.read_text(encoding="utf-8-sig"))
        n, steps, unsure = build(data, out_path)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"转换失败：{exc}", file=sys.stderr)
        return 1
    print(f"已生成 {out_path}")
    print(f"用例数={n} 总步骤数={steps} 不确定用例数={unsure}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
