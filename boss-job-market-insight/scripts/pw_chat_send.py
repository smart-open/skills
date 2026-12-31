# -*- coding: utf-8 -*-
"""功能 E：发送聊天消息（浏览器自动化）—— 默认演练，--send 才发送

用法：
  python scripts/pw_chat_send.py --to 华为 --msg "您好..."          # 演练：定位会话、检查发简历是否可用，不发送
  python scripts/pw_chat_send.py --to 华为 --msg "您好..." --send   # 真实发送（Enter 提交）

说明：
- 依赖 patchright + 本机 Chrome；先确保 boss_cookie.txt 有效。
- 消息发送走 WebSocket wss://ws.zhipin.com/chatws（无 HTTP 发送端点），本脚本通过页面 UI 输入并回车。
- 发送前检查：若会话显示「求简历」= 对方未回复，暂时不能发简历（脚本仅提示，不会发简历）。
- 发送后写 out-dir：reply_ledger.json（幂等台账）。
"""
import argparse
import datetime
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def save_ledger(out_dir, to, msg, delivered):
    os.makedirs(out_dir, exist_ok=True)
    p = os.path.join(out_dir, "reply_ledger.json")
    try:
        data = json.load(open(p, encoding="utf-8"))
    except Exception:
        data = []
    data.append({"at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                 "to": to, "msg": msg[:120], "delivered": delivered})
    json.dump(data, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser(description="Boss 聊天发送消息（浏览器自动化）— 默认演练，--send 才发送")
    ap.add_argument("--to", required=True, help="会话关键词（招聘者/公司名的一部分，如 华为）")
    ap.add_argument("--msg", required=True, help="要发送的消息正文")
    ap.add_argument("--cookie-file", default="boss_cookie.txt")
    ap.add_argument("--profile-dir", default="./boss_browser_profile")
    ap.add_argument("--out-dir", default=None, help="台账输出目录（默认 ./boss_insight_YYYYMMDD/data）")
    ap.add_argument("--send", action="store_true", help="真实发送（不传=演练）")
    args = ap.parse_args()

    msg = args.msg.replace("\r", " ").replace("\n", " ").strip()  # 换行会被当成 Enter 提前发送
    if not msg:
        ap.error("--msg 不能为空")
    if not args.out_dir:
        args.out_dir = os.path.join(".", f"boss_insight_{datetime.date.today():%Y%m%d}", "data")

    from pw_common import browser_context

    with browser_context(args.profile_dir, args.cookie_file) as ctx:
        page = ctx.new_page()
        page.goto("https://www.zhipin.com/web/geek/chat", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(5000)
        try:
            page.get_by_text(args.to, exact=False).first.click()
        except Exception as e:
            print(f"!! 未找到会话「{args.to}」：{e}", flush=True)
            return 1
        page.wait_for_timeout(2500)
        body = page.evaluate("() => document.body ? document.body.innerText : ''")
        if args.to not in body:
            print(f"!! 点击后未确认会话「{args.to}」", flush=True)
            return 1
        resume_btn = "发简历" in body
        need_reply = "求简历" in body
        print(f"会话「{args.to}」已打开 | 发简历按钮显示={resume_btn} | 求简历提示={need_reply}", flush=True)
        print("提示：按钮初始显示「发简历」≠可发；点击后若提示「求简历：双方回复后可用」=需对方回复后才能发。", flush=True)

        if not args.send:
            print("演练模式：未发送。加 --send 才会真实发送。", flush=True)
            return 0

        try:
            inp = page.locator("div.chat-input").first
            inp.click(timeout=15000)
            page.wait_for_timeout(300)
            page.keyboard.type(msg, delay=20)
            page.wait_for_timeout(300)
            page.keyboard.press("Enter")
        except Exception as e:
            print(f"!! 发送失败（输入框/回车异常）：{e}", flush=True)
            return 1
        page.wait_for_timeout(4000)
        after = page.evaluate("() => document.body ? document.body.innerText : ''")
        delivered = msg[:12] in after
        print(f"发送结果：消息出现在对话中={delivered}（{len(msg)} 字）", flush=True)
        save_ledger(args.out_dir, args.to, msg, delivered)
        print(f"已写入 {os.path.join(args.out_dir, 'reply_ledger.json')}", flush=True)
        return 0 if delivered else 1


if __name__ == "__main__":
    sys.exit(main())
