#!/usr/bin/env node
/**
 * Boss直聘职位采集器（boss-job-market-insight 技能参考实现 · Node.js 版）
 * 与 scripts/collect.py 等价：同一 CLI 契约、同一风控规则，按机器环境二选一。
 * 要求 Node.js >= 18（使用全局 fetch）。
 *
 * 用法：
 *   node collect.js --query 上位机 --city 101190400 --out-dir ./boss_insight_20260101/data
 *   node collect.js --resume --out-dir ./boss_insight_20260101/data
 * cookie 文件格式（3 行）：第 1 行 cookie；第 2 行 zp_token；第 3 行 user-agent（可选）。
 */
"use strict";
const fs = require("fs");
const path = require("path");

const DEFAULT_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/160.0.0.0 Safari/537.36";
const SESSION_MAX_JD = 150;

function parseArgs(argv) {
  const a = {
    query: [], city: "101190400", outDir: null, cookieFile: "boss_cookie.txt",
    pages: 6, searchInterval: 5, jdInterval: 15, keywordInterval: 30,
    resume: false, maxJd: 150,
  };
  for (let i = 2; i < argv.length; i++) {
    const k = argv[i];
    const next = () => {
      const v = argv[++i];
      if (v === undefined) { console.error(`参数 ${k} 缺少取值`); process.exit(2); }
      return v;
    };
    if (k === "--query") a.query.push(next());
    else if (k === "--city") a.city = next();
    else if (k === "--out-dir") a.outDir = next();
    else if (k === "--cookie-file") a.cookieFile = next();
    else if (k === "--pages") a.pages = Number(next());
    else if (k === "--search-interval") a.searchInterval = Number(next());
    else if (k === "--jd-interval") a.jdInterval = Number(next());
    else if (k === "--keyword-interval") a.keywordInterval = Number(next());
    else if (k === "--resume") a.resume = true;
    else if (k === "--max-jd") a.maxJd = Number(next());
    else if (k === "--help" || k === "-h") {
      console.log("用法: node collect.js --query <kw>[--query <kw2>...] --out-dir <dir> [--city <code>] [--pages 6] [--resume] [--max-jd 150] [--cookie-file boss_cookie.txt]");
      process.exit(0);
    } else { console.error(`未知参数: ${k}`); process.exit(2); }
  }
  // 输入校验（与 collect.py 契约一致）
  if (!(a.pages >= 1)) { console.error("--pages 必须 >= 1"); process.exit(2); }
  if (!(a.maxJd >= 1)) { console.error("--max-jd 必须 >= 1"); process.exit(2); }
  if (Math.min(a.searchInterval, a.jdInterval, a.keywordInterval) <= 0) {
    console.error("间隔参数（--search-interval/--jd-interval/--keyword-interval）必须 > 0");
    process.exit(2);
  }
  return a;
}

function loadCookie(p) {
  if (!p || !fs.existsSync(p)) return { cookie: "", zpToken: "", ua: DEFAULT_UA };
  // 去掉 Windows 记事本/PowerShell 5 的 UTF-8 BOM；保留空行（第 2 行 zpToken 可为空占位）
  const lines = fs.readFileSync(p, "utf-8").replace(/^\uFEFF/, "").split(/\r?\n/).map(s => s.trim());
  return {
    cookie: lines[0] || "",
    zpToken: lines[1] || "",
    ua: lines[2] || DEFAULT_UA,
  };
}

const jitter = (sec) => sec * (1 + Math.random() * 0.3);
const sleep = (sec) => new Promise(r => setTimeout(r, sec * 1000));

function dumpSafe(file, jobs) {
  // 空结果保护：不覆盖已有快照
  if (jobs.length) {
    fs.writeFileSync(file, JSON.stringify(jobs), "utf-8");
  } else {
    console.log(`!! 采集结果为空，跳过覆盖 ${file}`);
  }
}

class RiskStop extends Error {}

async function getJson(client, url, referer, useCookie = true) {
  const headers = {
    "accept": "application/json, text/plain, */*",
    "user-agent": client.ua,
    "x-requested-with": "XMLHttpRequest",
    "referer": referer,
  };
  if (useCookie && client.cookie) {
    headers["cookie"] = client.cookie;
    if (client.zpToken) headers["zp_token"] = client.zpToken;
  }
  const r = await fetch(url, { headers });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return await r.json();
}

async function searchAll(client, query, city, maxPages, interval) {
  const out = [];
  const q = encodeURIComponent(query);
  for (let page = 1; page <= maxPages; page++) {
    const url = `https://www.zhipin.com/wapi/zpgeek/search/joblist.json?query=${q}&city=${city}&page=${page}&pageSize=30&scene=1`;
    const referer = `https://www.zhipin.com/web/geek/job?query=${q}&city=${city}`;
    const data = await getJson(client, url, referer);
    if (data.code === 36 || data.code === 37) throw new RiskStop(`search p${page} code=${data.code} msg=${data.message}`);
    if (data.code !== 0) {
      console.log(`  [search ${query} p${page}] code=${data.code} msg=${data.message} —— 跳过该页`);
      break;
    }
    const zd = data.zpData || {};
    const items = zd.jobList || [];
    let newN = 0;
    for (const it of items) { it._query = query; out.push(it); newN++; }
    console.log(`  [search ${query} p${page}] got ${items.length}, new ${newN}, total ${out.length}`);
    if (!zd.hasMore || !items.length) break;
    await sleep(jitter(interval));
  }
  return out;
}

async function fetchJd(client, jobs, outPath, city, interval, refererQuery, sessionMax) {
  let fail = 0, sessionCount = 0;
  for (let i = 0; i < jobs.length; i++) {
    const j = jobs[i];
    if (j.postDescription) continue;
    if (sessionCount >= sessionMax) {
      console.log(`  !! 达到单会话 JD 预算上限 ${sessionMax}，分次执行（--resume 续采）`);
      break;
    }
    const sid = encodeURIComponent(j.securityId || "");
    const lid = encodeURIComponent(j.lid || "");
    const url = `https://www.zhipin.com/wapi/zpgeek/job/card.json?securityId=${sid}&lid=${lid}`;
    const referer = `https://www.zhipin.com/web/geek/job?query=${encodeURIComponent(j._query || refererQuery)}&city=${city}`;
    for (let attempt = 0; attempt < 3; attempt++) {
      try {
        const data = await getJson(client, url, referer, !!client.cookie);
        if (data.code === 0) {
          const jc = (data.zpData || {}).jobCard || {};
          j.postDescription = jc.postDescription;
          j.jobLabels2 = jc.jobLabels;
          j.address = jc.address;
          j.jd_source = j.postDescription ? "card" : "none";
          break;
        }
        console.log(`  [jd ${i + 1}] code=${data.code} msg=${data.message}`);
        if (data.code === 36 || data.code === 37) throw new RiskStop(`jd ${i + 1} code=${data.code}`);
      } catch (e) {
        if (e instanceof RiskStop) throw e;
        console.log(`  [jd ${i + 1}] error: ${e.message}`);
      }
      await sleep(6 + attempt * 6);
    }
    if (!j.postDescription) fail++;
    sessionCount++;
    if ((i + 1) % 10 === 0) {
      console.log(`  [jd] ${i + 1}/${jobs.length} done, fail ${fail}`);
      dumpSafe(outPath, jobs);
    }
    await sleep(jitter(interval));
  }
  dumpSafe(outPath, jobs);
  if (fail) console.log(`!! JD 失败 ${fail} 条（风控/网络），可稍后 --resume 续采`);
}

async function main() {
  const a = parseArgs(process.argv);
  if (!a.outDir) {
    const d = new Date();
    const ymd = `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, "0")}${String(d.getDate()).padStart(2, "0")}`;
    a.outDir = path.join(".", `boss_insight_${ymd}`, "data");
  }
  if (a.resume && a.query.length) {
    console.log("!! 警告：--resume 模式将忽略 --query（跳过搜索，仅补齐 JD）");
  }
  fs.mkdirSync(a.outDir, { recursive: true });
  const listPath = path.join(a.outDir, "jobs_list.json");
  const fullPath = path.join(a.outDir, "jobs_full.json");
  const { cookie, zpToken, ua } = loadCookie(a.cookieFile);
  const client = { cookie, zpToken, ua };
  if (!cookie) console.log("!! 无 cookie：搜索不可用（code=37），仅匿名 JD 兜底可用（内容可能截断）");

  let jobs = [];
  try {
    if (a.resume) {
      if (fs.existsSync(listPath)) {
        jobs = JSON.parse(fs.readFileSync(listPath, "utf-8"));
        console.log(`resume mode: ${jobs.length} jobs from snapshot`);
      } else {
        console.log("!! --resume 但快照缺失或为空：请先跑一次完整采集（带 --query），或检查 --out-dir 是否正确");
        process.exit(1);
      }
    } else {
      if (!a.query.length) { console.error("--query 与 --resume 至少提供一个"); process.exit(2); }
      const seen = new Set();
      for (let qi = 0; qi < a.query.length; qi++) {
        try {
          console.log(`search: ${a.query[qi]}`);
          for (const it of await searchAll(client, a.query[qi], a.city, a.pages, a.searchInterval)) {
            const jid = it.encryptJobId;
            if (jid && !seen.has(jid)) { seen.add(jid); jobs.push(it); }
          }
        } catch (e) {
          if (e instanceof RiskStop) throw e;
          console.log(`  !! 搜索异常: ${e.message} —— 跳过该关键词`);
        }
        if (qi < a.query.length - 1) await sleep(jitter(a.keywordInterval));
      }
      console.log(`total unique jobs: ${jobs.length}`);
      dumpSafe(listPath, jobs);
    }
  } catch (e) {
    if (e instanceof RiskStop) {
      if (jobs.length) {
        dumpSafe(listPath, jobs);
        console.log(`!! 风控触发：${e.message}。已落盘已采集 ${jobs.length} 条，稍后 --resume 补齐。`);
      } else {
        console.log(`!! 风控触发：${e.message}。请休息后再试或重新导出 cookie。`);
      }
      process.exit(1);
    }
    throw e;
  }
  if (a.resume && !jobs.length) {
    console.log("!! --resume 但快照缺失或为空：请先跑一次完整采集（带 --query），或检查 --out-dir 是否正确");
    process.exit(1);
  }

  const fields = ["_query", "encryptJobId", "securityId", "lid", "jobName", "salaryDesc",
    "jobExperience", "jobDegree", "cityName", "areaDistrict", "businessDistrict",
    "brandName", "brandIndustry", "brandScaleName", "brandStageName",
    "skills", "jobLabels", "welfareList"];
  let recs = jobs.map(j => Object.fromEntries(fields.map(k => [k, j[k]])));
  try {
    const prev = JSON.parse(fs.readFileSync(fullPath, "utf-8"));
    const pmap = new Map(prev.map(p => [p.encryptJobId, p]));
    let merged = 0;
    for (const r of recs) {
      const p = pmap.get(r.encryptJobId);
      if (p && p.postDescription) {
        for (const k of ["postDescription", "jobLabels2", "address", "jd_source"]) r[k] = p[k];
        merged++;
      }
    }
    console.log(`resumed: ${merged} JDs already fetched`);
  } catch (e) { /* 无历史快照 */ }

  console.log("fetching JDs...");
  try {
    await fetchJd(client, recs, fullPath, a.city, a.jdInterval, a.query[0] || "", Math.min(SESSION_MAX_JD, a.maxJd));
  } catch (e) {
    if (e instanceof RiskStop) {
      dumpSafe(fullPath, recs);
      const okNow = recs.filter(x => x.postDescription).length;
      console.log(`!! 风控触发：${e.message}。已落盘 ${okNow}/${recs.length} 条，稍后 --resume 续采。`);
      process.exit(1);
    }
    throw e;
  }
  const ok = recs.filter(x => x.postDescription).length;
  console.log(`done: ${ok} with JD / ${recs.length} total`);
}

main().catch(e => { console.error(`!! 运行错误: ${e.message}`); process.exit(1); });
