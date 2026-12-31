# -*- coding: utf-8 -*-
"""功能 D：立即沟通（投递/打招呼）浏览器自动化 —— 默认演练，--yes 才真实点击

用法：
  python scripts/pw_apply.py --job-id <encryptJobId>            # 演练：仅检测按钮状态与是否已沟通
  python scripts/pw_apply.py --job-id <encryptJobId> --yes      # 真实点击「立即沟通」（发送招呼语）

说明：
- 依赖 patchright + 本机 Chrome（见 pw_common.py）；先确保 boss_cookie.txt 有效。
- 真实写操作：点击后 Boss 会创建会话并发送默认招呼语（实测 2026-12-30）。
- 成功/真实点击后写 out-dir：apply_audit.md（追加）与 apply_ledger.json（幂等台账）。
- 已沟通过的岗位（按钮为「继续沟通」）不会重复点击。
"""
import argparse
import datetime
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def append_audit(out_dir, line):
    os.makedirs(out_dir, exist_ok=True)
    p = os.path.join(out_dir, "apply_audit.md")
    header = "| 时间 | 岗位ID | 动作 | 结果 | 备注 |\n|---|---|---|---|---|\n"
    if not os.path.exists(p):
        with open(p, "w", encoding="utf-8") as f:
            f.write(header)
    with open(p, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def save_ledger(out_dir, job_id, result, extra=None):
    os.makedirs(out_dir, exist_ok=True)
    p = os.path.join(out_dir, "apply_ledger.json")
    try:
        data = json.load(open(p, encoding="utf-8"))
    except Exception:
        data = []
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    rec = {"job_id": job_id, "job_key": job_id, "day": datetime.date.today().isoformat(),
           "at": now, "greeted_at": now, "action": "immediate_chat", "result": result}
    if extra:
        rec.update(extra)
    data.append(rec)
    json.dump(data, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser(description="Boss 立即沟通（投递/打招呼）— 默认演练，--yes 才真实点击")
    ap.add_argument("--job-id", required=True, help="encryptJobId（岗位详情页 /job_detail/<id>.html）")
    ap.add_argument("--cookie-file", default="boss_cookie.txt", help="cookie 文件（3 行格式）")
    ap.add_argument("--profile-dir", default="./boss_browser_profile", help="Chrome 持久 profile 目录")
    ap.add_argument("--out-dir", default=None, help="审计/台账输出目录（默认 ./boss_insight_YYYYMMDD/data）")
    ap.add_argument("--yes", action="store_true", help="真实点击「立即沟通」（不传=演练，不点击）")
    args = ap.parse_args()

    if not re.match(r"^[A-Za-z0-9_\-]+$", args.job_id):
        ap.error("--job-id 格式不合法（应为 encryptJobId：仅字母数字、下划线、横线）")
    if not args.out_dir:
        args.out_dir = os.path.join(".", f"boss_insight_{datetime.date.today():%Y%m%d}", "data")

    from pw_common import browser_context

    url = f"https://www.zhipin.com/job_detail/{args.job_id}.html"
    captured = {"requests": [], "responses": []}
    with browser_context(args.profile_dir, args.cookie_file) as ctx:
        page = ctx.new_page()
        page.on("request", lambda r: captured["requests"].append({"method": r.method, "url": r.url[:400]})
                if "friend/add" in r.url or "continuechat" in r.url else None)
        page.on("response", lambda r: captured["responses"].append({
            "status": r.status, "url": r.url[:200], "body": _safe_body(r)
        }) if ("friend/add" in r.url or "continuechat" in r.url) else None)
        print(f"打开岗位详情：{url}", flush=True)
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
        except Exception as e:
            print(f"!! 打开失败：{e}", flush=True)
            return 1
        page.wait_for_timeout(4500)
        print("title:", page.title(), flush=True)

        btn_now = page.get_by_text("立即沟通", exact=True)
        n_now = btn_now.count()
        has_continue = page.get_by_text("继续沟通", exact=True).count() > 0
        print(f"按钮检测：立即沟通×{n_now} | 继续沟通={has_continue}", flush=True)

        if n_now == 0:
            if has_continue:
                print("已沟通过（按钮为「继续沟通」）—— 不重复投递。", flush=True)
                return 0
            print("!! 未找到「立即沟通」按钮（页面结构可能变化，或岗位已下线）", flush=True)
            return 1

        if not args.yes:
            print("演练模式：发现可投递，未点击。加 --yes 才会真实点击「立即沟通」（会发送招呼语）。", flush=True)
            return 0

        print("真实点击「立即沟通」...", flush=True)
        btn_now.first.click()
        page.wait_for_timeout(4500)
        after_txt = page.evaluate("() => document.body ? document.body.innerText : ''")
        became_continue = "继续沟通" in after_txt
        code = None
        greeting = ""
        for r in captured["responses"]:
            if "friend/add" in r["url"]:
                try:
                    data = json.loads(r["body"])
                    code = data.get("code")
                    greeting = ((data.get("zpData") or {}).get("greeting") or "")[:60]
                    if code not in (0, None):
                        print(f"!! friend/add 返回 code={code} msg={data.get('message')}", flush=True)
                except Exception:
                    pass
        print(f"结果：按钮变「继续沟通」={became_continue} | friend/add code={code}", flush=True)
        if greeting:
            print("默认招呼语：", greeting, flush=True)

        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        ok = became_continue or code == 0
        append_audit(args.out_dir, f"| {now} | {args.job_id} | 立即沟通 | {'成功' if ok else '未确认'} | code={code} |")
        save_ledger(args.out_dir, args.job_id, "success" if ok else "unknown")
        print(f"已写入 {os.path.join(args.out_dir, 'apply_audit.md')} / apply_ledger.json", flush=True)
        return 0 if ok else 1


def _safe_body(resp):
    try:
        return resp.text()[:4000]  # friend/add 响应含 greeting/securityId，需完整才能解析
    except Exception:
        return ""


if __name__ == "__main__":
    sys.exit(main())
