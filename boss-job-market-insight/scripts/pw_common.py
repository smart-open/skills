# -*- coding: utf-8 -*-
"""patchright 浏览器公共封装（boss-job-market-insight 写操作可选依赖）

- 安装：`pip install patchright`（不需要额外下载浏览器，使用本机 Chrome：channel="chrome"）
- 为什么用 patchright：BOSS 会识别原生 Playwright/普通 CDP 并把页面清空为 about:blank；
  patchright 是反检测分支，2026-12-30 实测可正常加载/点击/发送。
- 只读功能（A/B/C/E 读通道/doctor）不依赖本模块。
"""
import os
from contextlib import contextmanager

DEFAULT_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
              " (KHTML, like Gecko) Chrome/160.0.0.0 Safari/537.36")


def load_cookie_file(path):
    """读取 3 行 cookie 文件（保留空行占位；utf-8-sig 去 BOM）。"""
    if not path or not os.path.exists(path):
        return "", "", DEFAULT_UA
    lines = [l.strip() for l in open(path, encoding="utf-8-sig").read().splitlines()]
    cookie = lines[0] if lines else ""
    zp_token = lines[1] if len(lines) > 1 else ""
    ua = lines[2] if len(lines) > 2 and lines[2] else DEFAULT_UA
    return cookie, zp_token, ua


def cookie_items(cookie_str):
    """把 `k1=v1; k2=v2` 形式的 cookie 字符串转成 Playwright add_cookies 结构。"""
    out = []
    for part in (cookie_str or "").split(";"):
        part = part.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            out.append({"name": k.strip(), "value": v.strip(), "domain": ".zhipin.com", "path": "/"})
    return out


@contextmanager
def browser_context(profile_dir, cookie_file):
    """打开真实 Chrome（persistent profile）+ 注入 cookie 的上下文（yield BrowserContext）。"""
    try:
        from patchright.sync_api import sync_playwright
    except Exception:
        print("!! 未安装 patchright：请先执行 `pip install patchright`（写操作浏览器自动化需要；只读功能不依赖）。", flush=True)
        raise SystemExit(2)
    cookie_str, _, _ = load_cookie_file(cookie_file)
    if not cookie_str:
        print(f"!! 未找到 cookie 文件：{cookie_file}（写操作需要登录态）", flush=True)
        raise SystemExit(2)
    os.makedirs(profile_dir, exist_ok=True)
    with sync_playwright() as p:
        try:
            ctx = p.chromium.launch_persistent_context(
                profile_dir, channel="chrome", headless=False, no_viewport=True,
                locale="zh-CN", timezone_id="Asia/Shanghai")
        except Exception as e:
            # 回退：本机可能只有 Edge
            try:
                ctx = p.chromium.launch_persistent_context(
                    profile_dir, channel="msedge", headless=False, no_viewport=True,
                    locale="zh-CN", timezone_id="Asia/Shanghai")
            except Exception:
                print(f"!! 启动浏览器失败：{e}（需要本机安装 Chrome 或 Edge，并先关闭占用同一 profile 的窗口）", flush=True)
                raise SystemExit(2)
        ctx.add_cookies(cookie_items(cookie_str))
        try:
            yield ctx
        finally:
            try:
                ctx.close()
            except Exception:
                pass
