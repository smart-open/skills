# -*- coding: utf-8 -*-
"""Boss直聘消息查看器（boss-job-market-insight 功能 E 读通道参考实现，只读）

已验证端点（2026-12-30 登录态实测 code=0，Referer=https://www.zhipin.com/web/geek/chat）：
  1) 会话列表：GET /wapi/zprelation/friend/getGeekFriendList.json?page=1&pageSize=30
     → zpData.result[]（unreadMsgCount / lastMsg / lastTS / brandName / name / title /
       encryptBossId / encryptJobId / securityId / jobId）——注意必须带 page/pageSize，
       不带参数返回 zpData:{} 空对象；groupInfoList 是群聊列表（个人求职为空），不要用
  2) 历史消息：GET /wapi/zpchat/geek/historyMsg?securityId=<会话securityId>&page=1&pageSize=20
     → zpData.messages[]（body 为 dict 结构）

用法：
  python chat_watch.py --once                 # 只看一次未读会话（推荐先验证）
  python chat_watch.py                        # 定时轮询（默认 120s + ±30% 抖动，22:00-8:00 暂停）
  python chat_watch.py --once --out-dir ./boss_insight_20260101/data

说明：本脚本只读。发送回复/简历为写操作——发送消息走 WebSocket wss://ws.zhipin.com/chatws
（MQTT+protobuf，无 HTTP 端点，须浏览器自动化 patchright 或用户抓包）；发简历需对方回复——
点「发简历」后若提示「求简历：双方回复后可用」则不可发；写操作间隔 ≥30 秒、单会话 ≤15 条、须用户确认。
仅依赖 Python 标准库。
"""
import argparse
import datetime
import json
import os
import random
import sys
import time
import urllib.parse
import urllib.request

CHAT_REFERER = "https://www.zhipin.com/web/geek/chat"
DEFAULT_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
              " (KHTML, like Gecko) Chrome/160.0.0.0 Safari/537.36")


def jitter(sec):
    return sec * (1.0 + random.uniform(0, 0.3))


def load_cookie(path):
    if not path or not os.path.exists(path):
        return "", "", DEFAULT_UA
    # utf-8-sig 去掉 Windows 记事本/PowerShell 5 的 UTF-8 BOM；保留空行（第 2 行 zp_token 可为空占位）
    lines = [l.strip() for l in open(path, encoding="utf-8-sig").read().splitlines()]
    cookie = lines[0] if lines else ""
    zp_token = lines[1] if len(lines) > 1 else ""
    ua = lines[2] if len(lines) > 2 and lines[2] else DEFAULT_UA
    return cookie, zp_token, ua


class RiskStop(Exception):
    """code=36/37 触发：立即终止保护账号。"""


class Client:
    def __init__(self, cookie, zp_token, ua):
        self.cookie, self.zp_token, self.ua = cookie, zp_token, ua

    def get_json(self, url):
        req = urllib.request.Request(url)
        req.add_header("accept", "application/json, text/plain, */*")
        req.add_header("user-agent", self.ua)
        req.add_header("x-requested-with", "XMLHttpRequest")
        req.add_header("referer", CHAT_REFERER)
        if self.cookie:
            req.add_header("cookie", self.cookie)
            if self.zp_token:
                req.add_header("zp_token", self.zp_token)
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode("utf-8"))
        code = data.get("code")
        if code in (36, 37):
            raise RiskStop(f"code={code} msg={data.get('message')}")
        if code != 0:
            print(f"  [warn] code={code} msg={data.get('message')}", flush=True)
        return data


def fetch_sessions(client, page=1, page_size=30):
    url = (f"https://www.zhipin.com/wapi/zprelation/friend/getGeekFriendList.json"
           f"?page={page}&pageSize={page_size}")
    data = client.get_json(url)
    zd = data.get("zpData") or {}
    result = zd.get("result") if isinstance(zd, dict) else None
    return result if isinstance(result, list) else []


def fetch_history(client, security_id, page=1, page_size=20):
    q = urllib.parse.urlencode({"securityId": security_id, "page": page, "pageSize": page_size})
    url = f"https://www.zhipin.com/wapi/zpchat/geek/historyMsg?{q}"
    data = client.get_json(url)
    zd = data.get("zpData") or {}
    return zd.get("messages") or [] if isinstance(zd, dict) else []


def mask(s, keep=1):
    s = str(s or "")
    return s[:keep] + "***" if len(s) > keep else s


def check_once(client, out_dir, max_history):
    """查看一次会话列表，返回未读会话列表。"""
    sessions = fetch_sessions(client)
    unread_sessions = []
    for s in sessions:
        try:
            unread = int(s.get("unreadMsgCount") or 0)
        except Exception:
            unread = 0
        if unread > 0:
            item = {
                "brandName": s.get("brandName"), "name": s.get("name"), "title": s.get("title"),
                "unread": unread, "lastMsg": s.get("lastMsg"), "lastTime": s.get("lastTime"),
                "lastTS": s.get("lastTS"), "encryptJobId": s.get("encryptJobId"),
                "securityId": s.get("securityId"),
            }
            # 取最近上下文（供生成回复草稿）
            try:
                msgs = fetch_history(client, s.get("securityId") or "")
                item["history_count"] = len(msgs)
                item["history_tail"] = [
                    {"type": m.get("type"), "text": (m.get("body") or {}).get("text")
                     if isinstance(m.get("body"), dict) else None}
                    for m in msgs[-max_history:]
                ]
            except Exception as e:
                item["history_error"] = str(e)
            time.sleep(jitter(2))  # 会话间低频间隔，避免多会话时连发请求
            unread_sessions.append(item)

    print(f"会话总数={len(sessions)}，未读会话={len(unread_sessions)}", flush=True)
    for i, it in enumerate(unread_sessions, 1):
        print(f"  {i}. {mask(it['brandName'])} / {mask(it['name'])} ({it.get('title') or '?'}) "
              f"未读{it['unread']}条 ⏱{it.get('lastTime')} msg={str(it.get('lastMsg') or '')[:40]}", flush=True)

    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "unread_sessions.json")
    json.dump({"checked_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
               "total_sessions": len(sessions), "unread_sessions": unread_sessions},
              open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"已写入 {path}", flush=True)
    return unread_sessions


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Boss直聘未读消息查看（只读，功能 E 读通道）")
    ap.add_argument("--cookie-file", default="boss_cookie.txt", help="cookie 文件路径（3 行格式）")
    ap.add_argument("--out-dir", default=None, help="输出目录（默认 ./boss_insight_YYYYMMDD/data）")
    ap.add_argument("--interval", type=float, default=120, help="轮询间隔秒（默认 120，下限 120）")
    ap.add_argument("--once", action="store_true", help="只检查一次后退出")
    ap.add_argument("--max-history", type=int, default=20, help="未读会话保留的最近消息条数")
    args = ap.parse_args()

    if args.interval < 120:
        ap.error("--interval 下限为 120 秒（功能 E 风控要求：消息查看默认与下限均为 120s）")
    if args.max_history < 1:
        ap.error("--max-history 必须 >= 1")
    if not args.out_dir:
        args.out_dir = os.path.join(".", f"boss_insight_{datetime.date.today():%Y%m%d}", "data")
    cookie, zp_token, ua = load_cookie(args.cookie_file)
    if not cookie:
        print("!! 未找到 cookie（默认 boss_cookie.txt）——E 读通道需要登录态", flush=True)
        return 1
    client = Client(cookie, zp_token, ua)

    while True:
        # 夜间 22:00-8:00 暂停（--once 手动查看不受限）
        now = datetime.datetime.now()
        if not args.once and (now.hour >= 22 or now.hour < 8):
            print(f"[{now:%H:%M}] 夜间时段暂停（22:00-8:00），等待至 08:00", flush=True)
            time.sleep(1800)
            continue
        try:
            check_once(client, args.out_dir, args.max_history)
        except RiskStop as e:
            print(f"!! 风控触发：{e}。立即终止全部定时任务并通知用户。", flush=True)
            return 1
        except Exception as e:
            print(f"!! 请求异常：{e}", flush=True)
        if args.once:
            break
        time.sleep(jitter(args.interval))
    return 0


if __name__ == "__main__":
    sys.exit(main())
