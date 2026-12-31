#!/usr/bin/env node
/**
 * verify_html.mjs — 教程 HTML 字节级图文校验（Node 运行时版）
 *
 * 与 verify_html.py 功能等价、映射 JSON 格式完全一致：
 *   { src_dir, files{键->文件名}, maxw_default, maxw_overrides{},
 *     jpeg_quality, stale_strings[], stale_patterns[], brace_check }
 *
 * 注意：JPEG 编码器与 Python PIL 字节不兼容——verify 必须与 build
 * 使用同一运行时（Python build 配 .py 校验，Node build 配 .mjs 校验）。
 *
 * 用法: node verify_html.mjs <html路径> <映射json路径>
 * 退出码: 0=全部通过  1=内容不通过  2=用法/输入错误
 *
 * 依赖: Node >=18；图像处理优先 sharp（npm i sharp），
 *       无 sharp 时回退 jimp（npm i jimp@0.22，纯 JS）。
 */
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

/**
 * ESM 裸说明符（import 'sharp'）从【脚本自身目录】向上找 node_modules，
 * 不从 CWD——脚本装在技能目录、图像库装在用户项目时会解析失败。
 * 依次尝试 脚本目录链 → CWD → NODE_PATH。
 * 注意：必须用 fileURLToPath 而非 url.pathname——后者是百分号编码，
 * 中文/空格路径（如 D:/上位机学习/）下 existsSync 永远 false。
 */
function importFrom(name) {
  const here = path.dirname(fileURLToPath(import.meta.url));
  const bases = [here, process.cwd(), ...(process.env.NODE_PATH ? process.env.NODE_PATH.split(path.delimiter) : [])];
  for (const base of bases) {
    // CJS require 解析（sharp/jimp 都有 CJS 入口），基于候选目录构造 require
    try {
      return createRequire(path.join(base, "noop.js"))(name);
    } catch { /* try next base */ }
  }
  throw new Error(`模块未找到: ${name}`);
}

let encoderName = "";

async function loadEncoder() {
  try {
    const sharp = await importFrom("sharp");
    encoderName = "sharp";
    return {
      async open(p) { return sharp(p); },
      async info(im) { const m = await im.metadata(); return { w: m.width, h: m.height }; },
      async resizeJpeg(im, maxw, quality) {
        const buf = await im.clone().resize({ width: maxw, withoutEnlargement: true })
          .jpeg({ quality }).toBuffer();
        return buf;
      },
    };
  } catch { /* fall through to jimp */ }
  try {
    const Jimp = await importFrom("jimp");
    encoderName = "jimp";
    return {
      async open(p) { return await Jimp.read(p); },
      async info(im) { return { w: im.getWidth(), h: im.getHeight() }; },
      async resizeJpeg(im, maxw, quality) {
        im = im.clone();
        if (im.getWidth() > maxw) im.resize(maxw, Jimp.AUTO);
        return im.quality(quality).getBufferAsync(Jimp.MIME_JPEG);
      },
    };
  } catch {
    console.error("错误: 缺少图像库，请在项目目录 npm i sharp（推荐）或 npm i jimp@0.22；" +
      "或设 NODE_PATH 指向已安装的 node_modules");
    process.exit(2);
  }
}

function fail(msg) { console.error(msg); process.exit(2); }

async function main() {
  const [,, htmlPath, mapPath] = process.argv;
  if (!htmlPath || !mapPath)
    fail("用法: node verify_html.mjs <html路径> <映射json路径>");
  if (!fs.existsSync(htmlPath)) fail(`错误: HTML 不存在: ${htmlPath}`);
  if (!fs.existsSync(mapPath)) fail(`错误: 映射 JSON 不存在: ${mapPath}`);

  let cfg;
  try { cfg = JSON.parse(fs.readFileSync(mapPath, "utf-8")); }
  catch (e) { fail(`错误: 映射 JSON 格式无效: ${e.message}`); }

  // 教程 HTML 应为 UTF-8；先跳过 BOM；遇到其他编码时用替换符容错而非崩溃
  const html = fs.readFileSync(htmlPath, "utf-8").replace(/^\uFEFF/, "");
  if (!cfg || typeof cfg !== "object" || Array.isArray(cfg))
    fail("错误: 映射 JSON 根节点必须是对象");
  const srcDir = cfg.src_dir;
  if (typeof srcDir !== "string" || !fs.existsSync(srcDir) || !fs.statSync(srcDir).isDirectory())
    fail(`错误: 源图目录不存在或未配置 src_dir: ${srcDir}`);
  const maxwDef = cfg.maxw_default ?? 1400;
  if (!Number.isInteger(maxwDef) || maxwDef <= 0) fail("错误: maxw_default 必须是正整数");
  const maxwOv = cfg.maxw_overrides ?? {};
  if (!maxwOv || typeof maxwOv !== "object" || Array.isArray(maxwOv) ||
      Object.values(maxwOv).some(v => !Number.isInteger(v) || v <= 0))
    fail("错误: maxw_overrides 必须是 键->正整数 的对象");
  const qRaw = cfg.jpeg_quality ?? 85;
  if (typeof qRaw !== "number" || !Number.isFinite(qRaw)) fail("错误: jpeg_quality 必须是 1~100 的数字");
  const quality = Math.trunc(Math.min(100, Math.max(1, qRaw)));
  const fileMap = cfg.files ?? null;
  if (!fileMap || typeof fileMap !== "object" || Array.isArray(fileMap) || !Object.keys(fileMap).length ||
      Object.values(fileMap).some(v => typeof v !== "string" || !v))
    fail("错误: 映射 JSON 缺少非空的 files 字段（键->源文件名）");
  if ((cfg.stale_strings ?? null) !== null && !Array.isArray(cfg.stale_strings))
    fail("错误: stale_strings 必须是数组");
  if ((cfg.stale_patterns ?? null) !== null && !Array.isArray(cfg.stale_patterns))
    fail("错误: stale_patterns 必须是数组");
  const encoder = await loadEncoder();

  // 匹配任意 image/* 的 data URI（jpeg/png/svg+xml/webp…），避免正文
  // 讲解 base64 示例文字时虚增计数
  const embedded = [...html.matchAll(/data:image\/[^;]+;base64,([A-Za-z0-9+/=]+)/g)].map(m => m[1]);
  console.log(`embedded: ${embedded.length} (unique ${new Set(embedded).size}) [encoder: ${encoderName}]`);

  let ok = true;
  for (const [key, fn] of Object.entries(fileMap)) {
    const p = path.join(srcDir, fn);
    if (!fs.existsSync(p)) { console.log(`${key}: MISSING (源文件不存在: ${fn})`); ok = false; continue; }
    let buf;
    try {
      const im = await encoder.open(p);
      const { w } = await encoder.info(im);
      const maxw = maxwOv[key] ?? maxwDef;
      buf = await encoder.resizeJpeg(im, maxw, quality);
    } catch (e) {
      console.log(`${key}: MISSING (无法处理 ${fn}: ${e.message})`);
      ok = false;
      continue;
    }
    const expect = buf.toString("base64");
    const hit = embedded.includes(expect);
    console.log(`${key}: ${hit ? "MATCH" : "MISSING"}`);
    ok = ok && hit;
  }

  const nFiles = Object.keys(fileMap).length;
  if (embedded.length !== nFiles) {
    const more = embedded.length > nFiles ? "多" : "少";
    console.log(`警告: 内嵌图数量 ${embedded.length} 比映射数量 ${nFiles} ${more} ` +
      `(${embedded.length - nFiles >= 0 ? "+" : ""}${embedded.length - nFiles})——核对 files 映射是否与 build 的 FILES 一致`);
    ok = false;
  }

  for (const s of cfg.stale_strings ?? []) {
    if (!s || typeof s !== "string") continue;
    const c = html.split(s).length - 1;
    if (c) { console.log(`残留 [${s}]: ${c} 处`); ok = false; }
  }
  for (const pat of cfg.stale_patterns ?? []) {
    if (!pat || typeof pat !== "string") continue;
    let hits;
    try { hits = html.match(new RegExp(pat, "g")); }
    catch (e) { console.error(`错误: stale_patterns 正则无效 [${pat}]: ${e.message}`); process.exit(2); }
    if (hits) { console.log(`残留正则 [${pat}]: ${hits.length} 处`); ok = false; }
  }

  // 花括号残留检查仅对 Python f-string build 有意义；Node 模板字符串 build
  // （或正文含字面 {{ 的教程）可通过 "brace_check": false 关闭
  if (cfg.brace_check !== false) {
    const brace = (html.match(/\{\{|\}\}/g) ?? []).length;
    if (brace) { console.log(`f-string 花括号残留: ${brace} 处`); ok = false; }
  }

  console.log("ALL MATCH:", ok);
  process.exit(ok ? 0 : 1);
}

main().catch(e => fail(`运行异常: ${e.message}`));
