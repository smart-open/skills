# -*- coding: utf-8 -*-
"""boss-job-market-insight 环境自检（doctor）

检查项：Python/Node 运行时、cookie 文件与 __zp_stoken__、技能脚本与参考文件、可选依赖。
用法：
  python scripts/doctor.py
  python scripts/doctor.py --json
  python scripts/doctor.py --cookie-file ./boss_cookie.txt
退出码：0 = 全部通过（warning 不计为失败）；1 = 有 error。
仅依赖 Python 标准库。
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.path.dirname(HERE)


def run_cmd(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        return (r.stdout or r.stderr or "").strip()
    except Exception as e:
        return f"<error: {e}>"


def main():
    ap = argparse.ArgumentParser(description="boss-job-market-insight 环境自检")
    ap.add_argument("--cookie-file", default="boss_cookie.txt", help="cookie 文件路径（默认当前目录 boss_cookie.txt）")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    checks = []

    def add(name, ok, detail, level="error"):
        checks.append({"name": name, "ok": bool(ok), "detail": detail,
                       "level": "info" if ok else level})

    # 1) Python
    py_ver = sys.version_info
    add("python", py_ver >= (3, 7), f"Python {platform.python_version()}（需要 >=3.7）")

    # 2) Node（可选：无 Python 时用 collect.js）
    node = shutil.which("node")
    if node:
        out = run_cmd(["node", "--version"])
        add("node", True, f"{out}（可选，Node >=18 可运行 collect.js）")
    else:
        add("node", False, "未检测到 node（仅在使用 collect.js 时需要，Python 可用则忽略）", level="warning")

    # 3) cookie 文件
    cpath = args.cookie_file
    if os.path.exists(cpath):
        try:
            # 保留空行（与 load_cookie 一致：第 2 行为 zp_token 占位时可以是空行）；utf-8-sig 兼容 Windows BOM
            lines = [l.strip() for l in open(cpath, encoding="utf-8-sig").read().splitlines()]
            cookie = lines[0] if lines else ""
            has_stoken = "__zp_stoken__" in cookie
            has_token = len(lines) > 1 and bool(lines[1])
            add("cookie_file", True, f"存在：{cpath}（{len(lines)} 行）")
            add("cookie_stoken", has_stoken,
                "cookie 含 __zp_stoken__" if has_stoken else "cookie 缺少 __zp_stoken__ —— 搜索接口不可用，请按 SKILL.md 重新导出")
            add("cookie_zp_token", has_token,
                "zp_token 已提供" if has_token else "zp_token 为空（建议补上，部分接口校验）", level="warning")
        except Exception as e:
            add("cookie_file", False, f"读取失败：{e}")
    else:
        add("cookie_file", False, f"未找到 {cpath} —— 功能 A/B/D/E 需要（功能 C 可无 cookie 降级）")

    # 4) 技能文件完整性
    required = [
        "SKILL.md",
        "references/market-analysis.md", "references/job-recommendation.md",
        "references/resume-review.md", "references/auto-apply.md", "references/auto-reply.md",
        "references/interview-prep.md", "references/profile-and-assets.md",
        "references/resume-optimization-rules.md",
        "references/baseline-keywords.json",
        "scripts/collect.py", "scripts/collect.js", "scripts/chat_watch.py", "scripts/doctor.py",
        "scripts/pw_common.py", "scripts/pw_apply.py", "scripts/pw_chat_send.py",
    ]
    missing = [r for r in required if not os.path.exists(os.path.join(SKILL_ROOT, r))]
    add("skill_files", not missing, f"缺失：{missing}" if missing else f"{len(required)} 个核心文件齐全")

    # 5) 可选依赖
    for mod, usage in [("markdown", "md→HTML 转换"), ("pypdf", "PDF 校验"),
                       ("matplotlib", "PNG 图表（可降级 SVG）"),
                       ("patchright", "写操作浏览器自动化（可选，pip install patchright）")]:
        try:
            __import__(mod)
            add(f"dep:{mod}", True, f"{mod} 可用（{usage}）")
        except Exception:
            add(f"dep:{mod}", False, f"{mod} 未安装（{usage}，可降级）", level="warning")

    # 6) 浏览器（PDF 打印用，可选）
    edge_candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        shutil.which("google-chrome") or "", shutil.which("chromium") or "",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]
    edge = next((p for p in edge_candidates if p and os.path.exists(p)), None)
    if edge:
        add("browser", True, f"可用（PDF 打印）：{edge}")
    else:
        add("browser", False, "未检测到 Edge/Chrome（PDF 可选；降级为自包含 HTML）", level="warning")

    errors = [c for c in checks if not c["ok"] and c["level"] == "error"]
    warnings = [c for c in checks if not c["ok"] and c["level"] == "warning"]

    if args.json:
        print(json.dumps({"ok": not errors, "checks": checks}, ensure_ascii=False, indent=1))
    else:
        print(f"== boss-job-market-insight doctor ==  Python {platform.python_version()}")
        for c in checks:
            mark = "OK " if c["ok"] else ("WARN" if c["level"] == "warning" else "ERR ")
            print(f"[{mark}] {c['name']}: {c['detail']}")
        print(f"结果：{'通过' if not errors else '有错误'}（errors={len(errors)}, warnings={len(warnings)}）")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
