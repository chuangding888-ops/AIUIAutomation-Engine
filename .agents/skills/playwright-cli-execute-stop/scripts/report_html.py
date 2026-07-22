"""把一次执行的结果 JSON 渲染成自包含的 HTML 报告。

用法:
    python report_html.py <run-result.json> [输出.html]

run-result.json 结构见 references/run-report.md「HTML 报告」小节。
非敏感截图可在体积上限内嵌；录屏必须显式传入 --embed-video。
"""
import argparse
import base64
import html
import json
import mimetypes
import sys
from pathlib import Path


PASS_RESULTS = {"成功", "通过", "pass", "passed", "ok", "✅"}
FAIL_RESULTS = {"失败", "fail", "failed", "error", "❌"}
NOT_RUN_RESULTS = {"未执行", "not-run", "not_run", "skipped", "blocked"}
WAIT_RESULTS = {"待人工", "等待人工", "paused", "waiting"}
ALLOWED_RESULTS = PASS_RESULTS | FAIL_RESULTS | NOT_RUN_RESULTS | WAIT_RESULTS


def normalize_result(result):
    return str(result).strip().lower()


def resolve_media_path(path, base_dir):
    p = Path(path)
    if not p.is_absolute() and not p.exists():
        p = base_dir / p
    return p


def is_sensitive_path(path):
    lowered = {part.lower() for part in path.parts}
    return "敏感" in path.parts or ".env.ui-auto" in lowered


def data_uri(path, base_dir, max_bytes):
    p = resolve_media_path(path, base_dir)
    if not p.exists() or not p.is_file() or is_sensitive_path(p):
        return None, "文件不存在或属于敏感目录"
    if p.stat().st_size > max_bytes:
        return None, f"文件超过内嵌上限 {max_bytes // (1024 * 1024)} MB"
    mime = mimetypes.guess_type(str(p))[0] or "application/octet-stream"
    b64 = base64.b64encode(p.read_bytes()).decode()
    return f"data:{mime};base64,{b64}", None


def esc(s):
    return html.escape(str(s if s is not None else ""))


def badge(result):
    normalized = normalize_result(result)
    if normalized in {x.lower() for x in PASS_RESULTS}:
        color, bg = "#137333", "#e6f4ea"
    elif normalized in {x.lower() for x in FAIL_RESULTS}:
        color, bg = "#c5221f", "#fce8e6"
    elif normalized in {x.lower() for x in WAIT_RESULTS}:
        color, bg = "#b06000", "#fef7e0"
    else:
        color, bg = "#5f6368", "#f1f3f4"
    return f'<span style="color:{color};background:{bg};padding:2px 10px;border-radius:12px;font-size:13px;font-weight:600;">{esc(result)}</span>'


CSS = """
:root{--fg:#202124;--muted:#5f6368;--line:#e0e0e0;--bg:#f8f9fa;--accent:#1a73e8}
*{box-sizing:border-box}
body{margin:0;font-family:-apple-system,'PingFang SC','Microsoft YaHei',Segoe UI,sans-serif;color:var(--fg);background:var(--bg);line-height:1.6}
.wrap{max-width:980px;margin:0 auto;padding:32px 20px 80px}
h1{font-size:26px;margin:0 0 4px}
h2{font-size:19px;margin:32px 0 12px;padding-bottom:6px;border-bottom:2px solid var(--line)}
.meta{background:#fff;border:1px solid var(--line);border-radius:10px;padding:16px 20px;margin-top:16px}
.meta div{margin:3px 0;font-size:14px;color:var(--muted)}
.meta code{background:var(--bg);padding:1px 6px;border-radius:4px;color:var(--fg);word-break:break-all}
.summary{display:flex;gap:14px;flex-wrap:wrap;margin-top:16px}
.card{background:#fff;border:1px solid var(--line);border-radius:10px;padding:14px 20px;min-width:120px;text-align:center}
.card .n{font-size:28px;font-weight:700}
.card .l{font-size:12px;color:var(--muted);margin-top:2px}
.case{background:#fff;border:1px solid var(--line);border-radius:10px;margin:14px 0;overflow:hidden}
.case>summary{cursor:pointer;padding:14px 20px;font-size:16px;font-weight:600;display:flex;align-items:center;gap:12px;list-style:none}
.case>summary::-webkit-details-marker{display:none}
.case .body{padding:0 20px 18px;border-top:1px solid var(--line)}
table{width:100%;border-collapse:collapse;margin:12px 0;font-size:14px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{background:var(--bg);font-weight:600;color:var(--muted)}
td.idx{width:44px;color:var(--muted)}
.shots{display:flex;gap:16px;flex-wrap:wrap;margin-top:12px}
.shot{flex:1 1 300px}
.shot img{width:100%;border:1px solid var(--line);border-radius:8px;cursor:zoom-in}
.shot .cap{font-size:12px;color:var(--muted);margin-top:4px}
video{width:100%;border:1px solid var(--line);border-radius:8px;background:#000;margin-top:8px}
.note{background:#fef7e0;border:1px solid #feefc3;border-radius:8px;padding:12px 16px;margin:12px 0;font-size:14px}
.fail{background:#fce8e6;border:1px solid #f5c6c2}
.foot{text-align:center;color:var(--muted);font-size:13px;margin-top:36px}
a.dl{color:var(--accent);text-decoration:none}
"""


def validate_result_data(data):
    if not isinstance(data, dict):
        raise ValueError("结果文件顶层必须是对象")
    allowed_top = {
        "title",
        "meta",
        "cases",
        "captcha_note",
        "issues",
        "screenshots",
        "video",
        "footer",
    }
    extra_top = set(data) - allowed_top
    if extra_top:
        raise ValueError(f"结果文件含未知字段：{', '.join(sorted(extra_top))}")
    if not str(data.get("title", "")).strip():
        raise ValueError("结果文件 title 必填")
    if not isinstance(data.get("meta"), dict):
        raise ValueError("结果文件 meta 必须是对象")
    if any(not isinstance(value, (str, int, float, bool)) for value in data["meta"].values()):
        raise ValueError("结果文件 meta 的值只能是字符串、数字或布尔值")
    if "footer" not in data or not isinstance(data["footer"], str):
        raise ValueError("结果文件 footer 必须是字符串")
    if not isinstance(data.get("captcha_note", ""), str):
        raise ValueError("captcha_note 必须是字符串")
    if not isinstance(data.get("video", ""), str):
        raise ValueError("video 必须是字符串")
    cases = data.get("cases")
    if not isinstance(cases, list):
        raise ValueError("结果文件 cases 必须是数组")
    for index, case in enumerate(cases, 1):
        if not isinstance(case, dict):
            raise ValueError(f"cases[{index}] 必须是对象")
        extra_case = set(case) - {
            "id",
            "name",
            "result",
            "steps",
            "fail_reason",
            "fail_fix",
            "heal",
        }
        if extra_case:
            raise ValueError(f"cases[{index}] 含未知字段：{', '.join(sorted(extra_case))}")
        for field in ("id", "name", "result"):
            if not str(case.get(field, "")).strip():
                raise ValueError(f"cases[{index}].{field} 必填")
        if normalize_result(case["result"]) not in {x.lower() for x in ALLOWED_RESULTS}:
            raise ValueError(f"cases[{index}].result 状态不受支持：{case['result']}")
        if not isinstance(case.get("steps", []), list):
            raise ValueError(f"cases[{index}].steps 必须是数组")
        for step_index, step in enumerate(case.get("steps", []), 1):
            if not isinstance(step, dict) or not str(step.get("desc", "")).strip():
                raise ValueError(f"cases[{index}].steps[{step_index}] 缺少 desc")
            extra_step = set(step) - {"desc", "result", "detail"}
            if extra_step:
                raise ValueError(
                    f"cases[{index}].steps[{step_index}] 含未知字段："
                    f"{', '.join(sorted(extra_step))}"
                )
            if normalize_result(step.get("result", "")) not in {x.lower() for x in ALLOWED_RESULTS}:
                raise ValueError(f"cases[{index}].steps[{step_index}].result 缺失或不受支持")
    if not isinstance(data.get("issues", []), list) or any(
        not isinstance(item, str) for item in data.get("issues", [])
    ):
        raise ValueError("issues 必须是字符串数组")
    screenshots = data.get("screenshots", [])
    if not isinstance(screenshots, list):
        raise ValueError("screenshots 必须是数组")
    for index, shot in enumerate(screenshots, 1):
        if not isinstance(shot, dict) or set(shot) - {"path", "caption"}:
            raise ValueError(f"screenshots[{index}] 结构无效")
        if not str(shot.get("path", "")).strip():
            raise ValueError(f"screenshots[{index}].path 必填")


def render(data, out_path, *, base_dir=None, embed_video=False, max_embed_bytes=10 * 1024 * 1024):
    validate_result_data(data)
    base_dir = Path(base_dir or ".").resolve()
    cases = data.get("cases", [])
    total = len(cases)
    normalized = [normalize_result(c.get("result")) for c in cases]
    pass_values = {x.lower() for x in PASS_RESULTS}
    fail_values = {x.lower() for x in FAIL_RESULTS}
    not_run_values = {x.lower() for x in NOT_RUN_RESULTS}
    wait_values = {x.lower() for x in WAIT_RESULTS}
    passed = sum(1 for value in normalized if value in pass_values)
    failed = sum(1 for value in normalized if value in fail_values)
    not_run = sum(1 for value in normalized if value in not_run_values)
    waiting = sum(1 for value in normalized if value in wait_values)
    media_issues = []

    # 录屏
    video_html = ""
    v = data.get("video")
    if v and embed_video:
        uri, reason = data_uri(v, base_dir, max_embed_bytes)
        if uri:
            video_html = f'<h2>录屏</h2><video controls src="{uri}"></video>'
        else:
            media_issues.append(f"录屏未内嵌：{reason}（{v}）")
    elif v:
        media_issues.append(f"录屏默认不内嵌，请在确认无敏感信息和体积可控后使用 --embed-video：{v}")

    # 截图
    shots_html = ""
    shots = data.get("screenshots", [])
    if shots:
        cards = []
        for s in shots:
            uri, reason = data_uri(s.get("path", ""), base_dir, max_embed_bytes)
            if uri:
                cards.append(f'<div class="shot"><img src="{uri}" alt="{esc(s.get("caption"))}"><div class="cap">{esc(s.get("caption"))}</div></div>')
            else:
                media_issues.append(f"截图未内嵌：{reason}（{s.get('path', '')}）")
        if cards:
            shots_html = '<h2>关键截图</h2><div class="shots">' + "".join(cards) + "</div>"

    # 用例卡片
    cases_html = []
    for c in cases:
        rows = "".join(
            f'<tr><td class="idx">{i+1}</td><td>{esc(st.get("desc"))}</td><td>{badge(st.get("result"))}</td></tr>'
            for i, st in enumerate(c.get("steps", []))
        )
        fail_note = ""
        if c.get("fail_reason"):
            fail_note = f'<div class="note fail"><b>失败原因：</b>{esc(c["fail_reason"])}<br><b>修复建议：</b>{esc(c.get("fail_fix",""))}</div>'
        heal_note = ""
        if c.get("heal"):
            heal_note = f'<div class="note"><b>自愈留痕：</b>{esc(c["heal"])}</div>'
        cases_html.append(f'''<details class="case" open>
  <summary>{esc(c.get("id"))} · {esc(c.get("name"))} {badge(c.get("result"))}</summary>
  <div class="body">{fail_note}{heal_note}
    <table><thead><tr><th>#</th><th>步骤</th><th>结果</th></tr></thead><tbody>{rows}</tbody></table>
  </div>
</details>''')

    meta_rows = "".join(f'<div><b>{esc(k)}：</b><code>{esc(val)}</code></div>' for k, val in data.get("meta", {}).items())

    extra = ""
    if data.get("captcha_note"):
        extra += f'<h2>验证码处理</h2><div class="note">{esc(data["captcha_note"])}</div>'
    issues = list(data.get("issues", [])) + media_issues
    if issues:
        extra += '<h2>执行中问题与处置</h2>' + "".join(f'<div class="note">{esc(x)}</div>' for x in issues)

    doc = f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(data.get("title","UI 自动化执行报告"))}</title><style>{CSS}</style></head><body>
<div class="wrap">
  <h1>{esc(data.get("title","UI 自动化执行报告"))}</h1>
  <div class="meta">{meta_rows}</div>
  <div class="summary">
    <div class="card"><div class="n">{total}</div><div class="l">用例总数</div></div>
    <div class="card"><div class="n" style="color:#137333">{passed}</div><div class="l">成功</div></div>
    <div class="card"><div class="n" style="color:#c5221f">{failed}</div><div class="l">失败</div></div>
    <div class="card"><div class="n" style="color:#5f6368">{not_run}</div><div class="l">未执行</div></div>
    <div class="card"><div class="n" style="color:#b06000">{waiting}</div><div class="l">待人工</div></div>
  </div>
  <h2>用例结果</h2>
  {"".join(cases_html)}
  {extra}
  {shots_html}
  {video_html}
  <div class="foot">{esc(data.get("footer",""))}</div>
  <div class="copyright" style="color:red;font-weight:bold;text-align:center;margin-top:16px;font-size:14px;">丰匠数科：测试组-丁闯</div>
</div></body></html>'''

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(doc, encoding="utf-8")
    return total, passed, failed, not_run, waiting


def main():
    parser = argparse.ArgumentParser(description="把 UI 自动化结果渲染成安全的自包含 HTML")
    parser.add_argument("input", help="run-result.json")
    parser.add_argument("output", nargs="?", help="输出 HTML")
    parser.add_argument(
        "--embed-video",
        action="store_true",
        help="确认录屏不含敏感信息后显式内嵌；默认只在报告中记录路径",
    )
    parser.add_argument(
        "--max-embed-mb",
        type=int,
        default=10,
        help="单个截图或录屏的最大内嵌体积，默认 10 MB",
    )
    args = parser.parse_args()
    in_path = Path(args.input)
    out_path = Path(args.output) if args.output else in_path.with_suffix(".html")
    try:
        data = json.loads(in_path.read_text(encoding="utf-8-sig"))
        total, passed, failed, not_run, waiting = render(
            data,
            out_path,
            # 优先兼容项目根相对路径；当前目录找不到时，再按结果文件所在目录解析。
            base_dir=in_path.resolve().parent,
            embed_video=args.embed_video,
            max_embed_bytes=max(1, args.max_embed_mb) * 1024 * 1024,
        )
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"报告生成失败：{exc}", file=sys.stderr)
        return 1
    print(f"已生成 {out_path}")
    print(f"用例数={total} 成功={passed} 失败={failed} 未执行={not_run} 待人工={waiting}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
