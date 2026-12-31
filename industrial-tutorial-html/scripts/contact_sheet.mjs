#!/usr/bin/env node
/**
 * contact_sheet.mjs — 生成源截图联系表（Node 运行时版）
 *
 * 与 contact_sheet.py 功能等价：缩略图拼贴 + 序号/前缀/尺寸标签。
 * CJK 标签渲染说明：
 *   - sharp（推荐）：libvips 支持 SVG 文字，中文正常（依赖系统已有任一 CJK 字体）
 *   - jimp（jimp@0.22）：内置字体仅拉丁字形，因此图上不绘制文字标签；
 *     按联系表网格位置（先行后列）+ stdout 输出的序号对照表目检
 *
 * 用法: node contact_sheet.mjs <截图目录> [输出png=contact_sheet.png] [列数=3]
 * 退出码: 0=成功  1=目录/文件错误  2=用法/缺依赖错误
 *
 * 依赖: Node >=18；sharp（npm i sharp）或 jimp（npm i jimp@0.22）
 */
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

/**
 * ESM/CJS 裸说明符从脚本自身目录解析 node_modules，不从 CWD——
 * 脚本装在技能目录、图像库装在用户项目时会解析失败。
 * 依次尝试 脚本目录链 → CWD → NODE_PATH。
 * 注意：必须用 fileURLToPath 而非 url.pathname——后者是百分号编码，
 * 中文/空格路径下 existsSync 永远 false。
 */
function importFrom(name) {
  const here = path.dirname(fileURLToPath(import.meta.url));
  const bases = [here, process.cwd(), ...(process.env.NODE_PATH ? process.env.NODE_PATH.split(path.delimiter) : [])];
  for (const base of bases) {
    try {
      return createRequire(path.join(base, "noop.js"))(name);
    } catch { /* try next base */ }
  }
  throw new Error(`模块未找到: ${name}`);
}

let enc = null, encName = "";
async function loadEncoder() {
  try {
    const sharp = importFrom("sharp");
    encName = "sharp";
    return {
      thumb: async (p, w, h) =>
        sharp(p).resize(w, h, { fit: "inside" }).png().toBuffer(),
      meta: async (p) => { const m = await sharp(p).metadata(); return { w: m.width, h: m.height }; },
      // 标签页（SVG 文本，支持 CJK；jimp 回退时用纯 ASCII 渲染或无文字标签条）
      labelPage: (text, w, h, bg = "white", fg = "black") => {
        const esc = text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
        return Buffer.from(
          `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">` +
          `<rect width="100%" height="100%" fill="${bg}"/>` +
          `<text x="8" y="${h - 8}" font-size="15" font-family="sans-serif" fill="${fg}">${esc}</text></svg>`);
      },
      sheet: (w, h, items) =>
        sharp({ create: { width: w, height: h, channels: 3, background: "#ffffff" } })
          .composite(items).png().toBuffer(),
      svgCapable: true,
    };
  } catch { /* fall through */ }
  try {
    const Jimp = importFrom("jimp");
    encName = "jimp";
    return {
      async thumb(p, w, h) {
        const im = (await Jimp.read(p)).clone();
        im.background(0xffffffff); // contain 补边用白底，防默认透明黑边
        im.contain(w, h);
        return im.getBufferAsync(Jimp.MIME_PNG);
      },
      async meta(p) { const im = await Jimp.read(p); return { w: im.getWidth(), h: im.getHeight() }; },
      // jimp 内置字体无 CJK 字形：labelPage 置 null，主流程跳过文字标签，
      // 仅靠网格位置 + stdout 序号对照表目检
      labelPage: null,
      async sheet(w, h, items) {
        const base = new Jimp(w, h, 0xffffffff);
        for (const it of items) {
          const cell = await Jimp.read(it.input);
          base.composite(cell, it.left, it.top);
        }
        return base.getBufferAsync(Jimp.MIME_PNG);
      },
      svgCapable: false,
    };
  } catch {
    console.error("错误: 缺少图像库，请在项目目录 npm i sharp（推荐，支持中文标签）或 npm i jimp@0.22；" +
      "或设 NODE_PATH 指向已安装的 node_modules");
    process.exit(2);
  }
}

function fail(msg, code = 2) { console.error(msg); process.exit(code); }

async function main() {
  const [,, src, outArg, colsArg] = process.argv;
  if (!src) fail("用法: node contact_sheet.mjs <截图目录> [输出png=contact_sheet.png] [列数=3]");
  const out = outArg || "contact_sheet.png";
  if (!fs.existsSync(src) || !fs.statSync(src).isDirectory()) fail(`错误: 目录不存在: ${src}`, 1);

  let cols = 3;
  if (colsArg !== undefined) {
    if (!/^-?\d+$/.test(String(colsArg))) fail(`错误: 列数必须是整数: ${colsArg}`);
    cols = Math.max(1, parseInt(colsArg, 10));
  }
  const enc = await loadEncoder();
  const exts = new Set([".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif", ".tif", ".tiff"]);
  const files = fs.readdirSync(src).filter(f => {
    if (!exts.has(path.extname(f).toLowerCase())) return false;
    try { return fs.statSync(path.join(src, f)).isFile(); }
    catch { return false; }
  }).sort().map(f => path.join(src, f));
  if (!files.length) fail(`错误: ${src} 下没有图片文件`);

  const TH_W = 420, TH_H = 300, CELL_W = 440, CELL_H = 360;
  const rows = Math.ceil(files.length / cols);
  const sheetW = cols * CELL_W, sheetH = rows * CELL_H;
  const items = [];
  let usable = 0;

  for (let i = 0; i < files.length; i++) {
    const f = files[i];
    const x = (i % cols) * CELL_W + 10, y = Math.floor(i / cols) * CELL_H + 30;
    let size = "?x?";
    try {
      const m = await enc.meta(f);
      size = `${m.w}x${m.h}`;
      items.push({ input: await enc.thumb(f, TH_W, TH_H), top: y, left: x });
      usable++;
    } catch (e) {
      console.log(`跳过无法打开的文件 ${path.basename(f)}: ${e.message}`);
      // 画灰底占位格：保留序号位置，防止后续图序号错位
      if (enc.labelPage) {
        items.push({
          input: enc.labelPage(`${i}: ${path.basename(f).slice(0, 20)} (无法打开)`, TH_W, TH_H, "#e5e7eb", "#9ca3af"),
          top: y, left: x,
        });
      }
      continue;
    }
    if (enc.svgCapable && enc.labelPage) {
      const prefix = path.basename(f).slice(0, 20);
      const label = `${i}: ${prefix} ${size}`;
      items.push({ input: await enc.labelPage(label, CELL_W - 10, 28), top: y - 28, left: x });
    }
  }

  const buf = await enc.sheet(sheetW, sheetH, items);
  try { fs.writeFileSync(out, buf); }
  catch (e) { fail(`错误: 无法保存联系表到 ${out}: ${e.message}`, 1); }
  console.log(`saved ${out} (${usable} images, ${rows} rows) [encoder: ${encName}${enc.svgCapable ? "" : ", 标签无中文(CJK 字形缺失), 请按序号+尺寸对照源文件名目检"}]`);
  if (usable !== files.length)
    console.log(`警告: ${files.length - usable} 个文件无法打开已占位跳过，映射数量请以 ${usable} 为准`);
  if (!enc.svgCapable) {
    // jimp 无法在图上画序号：stdout 输出对照表，按联系表网格位置（先行后列）核对
    console.log("序号对照表（联系表按行优先排列）:");
    files.forEach((f, i) => console.log(`  ${i}: ${path.basename(f)}`));
  }
  console.log("下一步: 用 Read 目检本图，记录 前缀->真实内容 映射表");
}

main().catch(e => fail(`运行异常: ${e.message}`));
