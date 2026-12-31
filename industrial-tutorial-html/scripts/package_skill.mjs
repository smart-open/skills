#!/usr/bin/env node
/**
 * package_skill.mjs — 把 industrial-tutorial-html 技能打包成可分发 zip（Node 版）
 *
 * 与 package_skill.py 等价：自动收集技能根目录全部交付文件
 * （排除 __pycache__/.pyc/zip/.DS_Store），打成 <name>/<相对路径> 结构。
 *
 * 用法: node package_skill.mjs [输出zip路径]
 * 依赖: Node >=18 自带 zlib——zip 用 store/deflate 手写实现，零三方依赖。
 */
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";
import { fileURLToPath } from "node:url";

const NAME = "industrial-tutorial-html";
// 技能根目录定位：优先 SKILL_DIR 环境变量（脚本被复制到别处运行时用），
// 否则按脚本自身位置上推一级（包内原位运行）。
// 注意：必须用 fileURLToPath——url.pathname 是百分号编码，中文路径下失效。
function resolveHere() {
  if (process.env.SKILL_DIR && fs.existsSync(path.join(process.env.SKILL_DIR, "SKILL.md")))
    return process.env.SKILL_DIR;
  const self = fileURLToPath(import.meta.url);
  const up = path.dirname(path.dirname(self));
  if (fs.existsSync(path.join(up, "SKILL.md"))) return up;
  fail("错误: 未找到 SKILL.md——请在技能包原位运行，或设 SKILL_DIR 环境变量指向技能根目录");
}
const HERE = resolveHere();

// ---------- 最小 zip 写入器（store + deflate） ----------
function crc32(buf) {
  let table = crc32.table;
  if (!table) {
    table = crc32.table = new Int32Array(256);
    for (let n = 0; n < 256; n++) {
      let c = n;
      for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
      table[n] = c;
    }
  }
  let crc = -1;
  for (let i = 0; i < buf.length; i++) crc = (crc >>> 8) ^ table[(crc ^ buf[i]) & 0xff];
  return (crc ^ -1) >>> 0;
}

function buildZip(entries) { // entries: [{name, data}]
  const chunks = [], central = [];
  let offset = 0;
  for (const { name, data } of entries) {
    const nameBuf = Buffer.from(name, "utf-8");
    const compressed = zlib.deflateRawSync(data, { level: 9 });
    const useDeflate = compressed.length < data.length;
    const body = useDeflate ? compressed : data;
    const crc = crc32(data);

    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0);
    local.writeUInt16LE(20, 4);
    local.writeUInt16LE(0x0800, 6); // UTF-8 filename flag
    local.writeUInt16LE(useDeflate ? 8 : 0, 8);
    local.writeUInt32LE(crc, 14);
    local.writeUInt32LE(body.length, 18);
    local.writeUInt32LE(data.length, 22);
    local.writeUInt16LE(nameBuf.length, 26);
    chunks.push(local, nameBuf, body);

    const cen = Buffer.alloc(46);
    cen.writeUInt32LE(0x02014b50, 0);
    cen.writeUInt16LE(20, 4);
    cen.writeUInt16LE(20, 6);
    cen.writeUInt16LE(0x0800, 8);
    cen.writeUInt16LE(useDeflate ? 8 : 0, 10);
    cen.writeUInt32LE(crc, 16);
    cen.writeUInt32LE(body.length, 20);
    cen.writeUInt32LE(data.length, 24);
    cen.writeUInt16LE(nameBuf.length, 28);
    cen.writeUInt32LE(offset, 42);
    central.push(cen, nameBuf);
    offset += 30 + nameBuf.length + body.length;
  }
  const cdBuf = Buffer.concat(central);
  const eocd = Buffer.alloc(22);
  eocd.writeUInt32LE(0x06054b50, 0);
  eocd.writeUInt16LE(entries.length, 8);
  eocd.writeUInt16LE(entries.length, 10);
  eocd.writeUInt32LE(cdBuf.length, 12);
  eocd.writeUInt32LE(offset, 16);
  return Buffer.concat([...chunks, cdBuf, eocd]);
}

function fail(msg) { console.error(msg); process.exit(1); }

function main() {
  const out = process.argv[2] || `${NAME}.zip`;
  // HERE 由 resolveHere() 保证含 SKILL.md，无需重复检查

  const skipDirs = new Set(["__pycache__", ".pytest_cache", "node_modules"]);
  const entries = [];
  (function walk(dir) {
    for (const n of fs.readdirSync(dir).sort()) {
      if (n.startsWith(".DS_")) continue;
      const p = path.join(dir, n);
      const rel = path.relative(HERE, p).replaceAll("\\", "/");
      let st;
      try { st = fs.statSync(p); }
      catch (e) { console.log(`跳过无法访问的文件 ${rel}: ${e.message}`); continue; }
      if (st.isDirectory()) {
        if (!skipDirs.has(n)) walk(p);
        continue;
      }
      if (n.endsWith(".pyc") || n.endsWith(".zip")) continue;
      entries.push({ name: `${NAME}/${rel}`, data: fs.readFileSync(p) });
    }
  })(HERE);

  try { fs.writeFileSync(out, buildZip(entries)); }
  catch (e) { fail(`错误: 无法写入 zip: ${e.message}`); }
  console.log(`packed ${out}: ${entries.length} files, ${Math.floor(fs.statSync(out).size / 1024)} KB`);
  console.log("安装: 解压到 .qoder/skills/ 或 ~/.qoder-cn/skills/ 后 /skills reload");
}

main();
