# -*- coding: utf-8 -*-
"""Boss直聘职位采集器（boss-job-market-insight 技能参考实现）

实战验证来源：2026-12 三期苏州采集（90~150 岗，JD 100% 覆盖），接口与解析路径均经实测。
用法：
  python collect.py --query 上位机 --query 机器视觉 --city 101190400 --out-dir ./boss_insight_20260101/data
  python collect.py --resume --out-dir ./boss_insight_20260101/data     # 断点续采（跳过搜索）
  python collect.py --query Java --out-dir ./d/data --cookie-file ./boss_cookie.txt --pages 3

cookie 文件格式（3 行）：第 1 行 cookie；第 2 行 zp_token；第 3 行 user-agent（可选）。
风控规则内置：搜索页间隔>=5s、JD>=15s、关键词间>=30s（均加随机抖动）、
code=36/37 立即停机、空结果不覆盖快照、每 10 条 JD 落盘、会话 JD 预算上限。
仅依赖 Python 标准库。
"""
import argparse
import json
import os
import random
import time
import urllib.parse
import urllib.request

DEFAULT_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
              " (KHTML, like Gecko) Chrome/160.0.0.0 Safari/537.36")
SESSION_MAX_JD = 150


def jitter(sec):
    """在最低间隔基础上加 0~30% 随机抖动（风控防规律特征）。"""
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


class Client:
    def __init__(self, cookie, zp_token, ua):
        self.cookie, self.zp_token, self.ua = cookie, zp_token, ua

    def get_json(self, url, referer, use_cookie=True):
        req = urllib.request.Request(url)
        req.add_header("accept", "application/json, text/plain, */*")
        req.add_header("user-agent", self.ua)
        req.add_header("x-requested-with", "XMLHttpRequest")
        req.add_header("referer", referer)
        if use_cookie and self.cookie:
            req.add_header("cookie", self.cookie)
            if self.zp_token:
                req.add_header("zp_token", self.zp_token)
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8"))


class RiskStop(Exception):
    """code=36/37 触发，立即终止保护账号。"""


def search_page(client, query, city, page):
    q = urllib.parse.quote(query)
    url = (f"https://www.zhipin.com/wapi/zpgeek/search/joblist.json?query={q}"
           f"&city={city}&page={page}&pageSize=30&scene=1")
    referer = f"https://www.zhipin.com/web/geek/job?query={q}&city={city}"
    data = client.get_json(url, referer)
    code = data.get("code")
    if code in (36, 37):
        raise RiskStop(f"search p{page} code={code} msg={data.get('message')}")
    if code != 0:
        print(f"  [search {query} p{page}] code={code} msg={data.get('message')} —— 跳过该页", flush=True)
        return None, []
    zd = data.get("zpData") or {}
    return bool(zd.get("hasMore")), zd.get("jobList") or []


def search_all(client, query, city, max_pages, interval):
    out, has_more, page = [], True, 1
    while page <= max_pages and has_more:
        try:
            has_more, items = search_page(client, query, city, page)
        except RiskStop as e:
            print(f"  !! {e} —— 立即停止搜索", flush=True)
            raise
        except Exception as e:
            print(f"  [search {query} p{page}] error: {e} —— 跳过该页", flush=True)
            break
        new = 0
        for it in items:
            it["_query"] = query
            out.append(it)
            new += 1
        print(f"  [search {query} p{page}] got {len(items)}, new {new}, total {len(out)}", flush=True)
        if has_more and items:
            time.sleep(jitter(interval))
        page += 1
    return out


def dump(path, jobs):
    """空结果保护：jobs 为空时不覆盖已有快照。"""
    if jobs:
        json.dump(jobs, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    else:
        print(f"!! 采集结果为空，跳过覆盖 {path}", flush=True)


def fetch_jd(client, jobs, out_path, city, interval, referer_query, session_max=SESSION_MAX_JD):
    fail, session_count = 0, 0
    for i, j in enumerate(jobs, 1):
        if j.get("postDescription"):
            continue
        if session_count >= session_max:
            print(f"  !! 达到单会话 JD 预算上限 {session_max}，分次执行（--resume 续采）", flush=True)
            break
        sid = urllib.parse.quote(j.get("securityId") or "")
        lid = urllib.parse.quote(j.get("lid") or "")
        url = f"https://www.zhipin.com/wapi/zpgeek/job/card.json?securityId={sid}&lid={lid}"
        referer = f"https://www.zhipin.com/web/geek/job?query={urllib.parse.quote(j.get('_query') or referer_query)}&city={city}"
        for attempt in range(3):
            try:
                data = client.get_json(url, referer, use_cookie=bool(client.cookie))
                if data.get("code") == 0:
                    jc = (data.get("zpData") or {}).get("jobCard") or {}
                    j["postDescription"] = jc.get("postDescription")
                    j["jobLabels2"] = jc.get("jobLabels")
                    j["address"] = jc.get("address")
                    j["jd_source"] = "card" if j.get("postDescription") else "none"
                    break
                print(f"  [jd {i}] code={data.get('code')} msg={data.get('message')}", flush=True)
                if data.get("code") in (36, 37):
                    raise RiskStop(f"jd {i} code={data.get('code')}")
            except RiskStop:
                raise
            except Exception as e:
                print(f"  [jd {i}] error: {e}", flush=True)
            time.sleep(6 + attempt * 6)
        if not j.get("postDescription"):
            fail += 1
        session_count += 1
        if i % 10 == 0:
            print(f"  [jd] {i}/{len(jobs)} done, fail {fail}", flush=True)
            dump(out_path, jobs)
        time.sleep(jitter(interval))
    dump(out_path, jobs)
    if fail:
        print(f"!! JD 失败 {fail} 条（风控/网络），可稍后 --resume 续采", flush=True)


def main():
    try:
        import sys
        sys.stdout.reconfigure(encoding="utf-8")  # Windows 控制台中文防乱码
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Boss直聘职位采集（风控安全版）")
    ap.add_argument("--query", action="append", help="职位关键词，可多次传入")
    ap.add_argument("--city", default="101190400", help="城市代码（默认苏州）")
    ap.add_argument("--out-dir", default=None, help="产物数据目录（默认 ./boss_insight_YYYYMMDD/data，可省略）")
    ap.add_argument("--cookie-file", default="boss_cookie.txt", help="cookie 文件路径（3 行格式）")
    ap.add_argument("--pages", type=int, default=6, help="单关键词最大翻页数（默认 6）")
    ap.add_argument("--search-interval", type=float, default=5, help="搜索翻页最低间隔秒（默认 5）")
    ap.add_argument("--jd-interval", type=float, default=15, help="JD 请求最低间隔秒（默认 15）")
    ap.add_argument("--keyword-interval", type=float, default=30, help="关键词间最低间隔秒（默认 30）")
    ap.add_argument("--resume", action="store_true", help="断点续采：跳过搜索，仅补齐 JD")
    ap.add_argument("--max-jd", type=int, default=150, help="本次会话最多抓取 JD 条数（默认 150，测试可用小值）")
    args = ap.parse_args()

    # 输入校验（负数间隔会让 time.sleep 抛 ValueError，0 会静默空跑）
    if args.pages < 1:
        ap.error("--pages 必须 >= 1")
    if args.max_jd < 1:
        ap.error("--max-jd 必须 >= 1")
    if min(args.search_interval, args.jd_interval, args.keyword_interval) <= 0:
        ap.error("间隔参数（--search-interval/--jd-interval/--keyword-interval）必须 > 0")

    import datetime
    if not args.out_dir:
        args.out_dir = os.path.join(".", f"boss_insight_{datetime.date.today():%Y%m%d}", "data")
    if args.resume and args.query:
        print("!! 警告：--resume 模式将忽略 --query（跳过搜索，仅补齐 JD）", flush=True)

    os.makedirs(args.out_dir, exist_ok=True)
    list_path = os.path.join(args.out_dir, "jobs_list.json")
    full_path = os.path.join(args.out_dir, "jobs_full.json")
    cookie, zp_token, ua = load_cookie(args.cookie_file)
    client = Client(cookie, zp_token, ua)
    if not cookie:
        print("!! 无 cookie：搜索不可用（code=37），仅匿名 JD 兜底可用（内容可能截断）", flush=True)

    jobs = []
    try:
        if args.resume:
            if os.path.exists(list_path):
                jobs = json.load(open(list_path, encoding="utf-8"))
                print(f"resume mode: {len(jobs)} jobs from snapshot", flush=True)
            else:
                print("!! --resume 但快照缺失或为空：请先跑一次完整采集（带 --query），或检查 --out-dir 是否正确", flush=True)
                return 1
        else:
            if not args.query:
                ap.error("--query 与 --resume 至少提供一个")
            seen = set()
            for qi, q in enumerate(args.query):
                print(f"search: {q}", flush=True)
                for it in search_all(client, q, args.city, args.pages, args.search_interval):
                    jid = it.get("encryptJobId")
                    if jid and jid not in seen:
                        seen.add(jid)
                        jobs.append(it)
                if qi < len(args.query) - 1:
                    time.sleep(jitter(args.keyword_interval))
            print(f"total unique jobs: {len(jobs)}", flush=True)
            dump(list_path, jobs)
    except RiskStop as e:
        if jobs:
            dump(list_path, jobs)
            print(f"!! 风控触发：{e}。已落盘已采集 {len(jobs)} 条，稍后 --resume 补齐。", flush=True)
        else:
            print(f"!! 风控触发：{e}。请休息后再试或重新导出 cookie。", flush=True)
        return 1
    if args.resume and not jobs:
        print("!! --resume 但快照缺失或为空：请先跑一次完整采集（带 --query），或检查 --out-dir 是否正确", flush=True)
        return 1

    fields = ("_query", "encryptJobId", "securityId", "lid", "jobName", "salaryDesc",
              "jobExperience", "jobDegree", "cityName", "areaDistrict", "businessDistrict",
              "brandName", "brandIndustry", "brandScaleName", "brandStageName",
              "skills", "jobLabels", "welfareList")
    recs = [{k: j.get(k) for k in fields} for j in jobs]
    try:
        prev = json.load(open(full_path, encoding="utf-8"))
        pmap = {p.get("encryptJobId"): p for p in prev}
        merged = 0
        for r in recs:
            p = pmap.get(r.get("encryptJobId"))
            if p and p.get("postDescription"):
                for k in ("postDescription", "jobLabels2", "address", "jd_source"):
                    r[k] = p.get(k)
                merged += 1
        print(f"resumed: {merged} JDs already fetched", flush=True)
    except FileNotFoundError:
        pass
    print("fetching JDs...", flush=True)
    try:
        fetch_jd(client, recs, full_path, args.city, args.jd_interval,
                 (args.query[0] if args.query else ""),
                 session_max=min(SESSION_MAX_JD, args.max_jd))
    except RiskStop as e:
        dump(full_path, recs)
        ok_now = sum(1 for x in recs if x.get("postDescription"))
        print(f"!! 风控触发：{e}。已落盘 {ok_now}/{len(recs)} 条，稍后 --resume 续采。", flush=True)
        return 1
    except Exception as e:
        dump(full_path, recs)
        print(f"!! JD 采集异常：{e}（已落盘当前进度，稍后 --resume 续采）", flush=True)
        return 1
    ok = sum(1 for x in recs if x.get("postDescription"))
    print(f"done: {ok} with JD / {len(recs)} total", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
