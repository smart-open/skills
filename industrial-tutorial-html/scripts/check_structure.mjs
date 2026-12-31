#!/usr/bin/env node
/**
 * check_structure.mjs — 教程 HTML 结构回归检查（Node 运行时版）
 * 与 check_structure.py 功能等价、输出口径一致。
 *
 * 检查：内嵌图数/唯一数、id 重复、锚点命中、h2/h3 编号连续、
 *       图号 X-Y 连续、alt==figcaption、f-string 花括号残留、
 *       代码块疑似孤立行（警告）。
 *
 * 用法: node check_structure.mjs <html路径>
 * 退出码: 0=通过 1=结构不通过 2=用法/输入错误
 */
import fs from "node:fs";

function stripTags(s) {
  const ent = { "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'", "&amp;": "&" };
  return s.replace(/<[^>]+>/g, "")
    .replace(/&lt;|&gt;|&quot;|&#39;|&amp;/g, m => ent[m])
    .trim();
}

function unescapeAttr(s) {
  const ent = { "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'", "&amp;": "&" };
  return s.replace(/&lt;|&gt;|&quot;|&#39;|&amp;/g, m => ent[m]);
}

function checkSequence(nums, label) {
  const errs = [];
  if (!nums.length) return errs;
  if (nums[0] !== 0 && nums[0] !== 1)
    errs.push(`${label} 起始号异常: ${nums[0]}（应为 0 或 1）`);
  for (let i = 1; i < nums.length; i++) {
    if (nums[i] !== nums[i - 1] + 1)
      errs.push(`${label} 编号不连续: ${nums[i - 1]} -> ${nums[i]}`);
  }
  return errs;
}

function main() {
  const htmlPath = process.argv[2];
  if (!htmlPath) {
    console.error("用法: node check_structure.mjs <html路径>");
    process.exit(2);
  }
  if (!fs.existsSync(htmlPath)) {
    console.error(`错误: HTML 不存在: ${htmlPath}`);
    process.exit(2);
  }
  const raw = fs.readFileSync(htmlPath, "utf-8").replace(/^\uFEFF/, "");
  let ok = true;
  const msgs = [];

  // 1. 图片
  const emb = [...raw.matchAll(/data:image\/[^;]+;base64,([A-Za-z0-9+/=]+)/g)].map(m => m[1]);
  console.log(`图片: 内嵌 ${emb.length}，唯一 ${new Set(emb).size}`);

  // 2. id / 锚点
  const ids = [...raw.matchAll(/\bid="([^"]+)"/g)].map(m => m[1]);
  const dupIds = [...new Set(ids)].filter(x => ids.filter(y => y === x).length > 1).sort();
  if (dupIds.length) { ok = false; msgs.push(`重复 id: [${dupIds}]`); }
  const hrefs = [...raw.matchAll(/href="#([^"]+)"/g)].map(m => m[1]);
  const idset = new Set(ids);
  const miss = [...new Set(hrefs.filter(h => !idset.has(h)))].sort();
  if (miss.length) { ok = false; msgs.push(`失效锚点: [${miss}]`); }
  else console.log(`锚点: ${hrefs.length} 个全部有效`);

  // 3. h2 编号
  const h2nums = [];
  for (const m of raw.matchAll(/<h2[^>]*>([\s\S]*?)<\/h2>/g)) {
    const nm = m[1].match(/class="no">\s*(\d+)\s*</);
    if (nm) h2nums.push(parseInt(nm[1], 10));
  }
  if (h2nums.length) {
    const errs = checkSequence(h2nums, "h2 章节号");
    if (errs.length) { ok = false; msgs.push(...errs); }
    else console.log(`h2 章节号: [${h2nums.join(", ")}] 连续`);
  }

  // 4. h3 小节号 X.Y
  const groups = new Map();
  for (const m of raw.matchAll(/<h3[^>]*>([\s\S]*?)<\/h3>/g)) {
    const t = stripTags(m[1]);
    const nm = t.match(/^(\d+)\.(\d+)\b/);
    if (nm) {
      const major = parseInt(nm[1], 10);
      if (!groups.has(major)) groups.set(major, []);
      groups.get(major).push(parseInt(nm[2], 10));
    }
  }
  for (const major of [...groups.keys()].sort((a, b) => a - b)) {
    const minors = groups.get(major);
    const errs = checkSequence(minors, `h3 ${major}.x 小节号`);
    if (new Set(minors).size !== minors.length)
      errs.push(`h3 ${major}.x 小节号重复: [${minors.join(", ")}]`);
    if (errs.length) { ok = false; msgs.push(...errs); }
  }
  if (groups.size) {
    const parts = [...groups.keys()].sort((a, b) => a - b).map(k => `${k}.x=[${groups.get(k).join(",")}]`);
    console.log("h3 小节号: " + parts.join(", "));
  }

  // 5. 图号
  const caps = [...raw.matchAll(/<figcaption>([\s\S]*?)<\/figcaption>/g)].map(m => stripTags(m[1]));
  const figGroups = new Map();
  for (const cap of caps) {
    const nm = cap.match(/图\s*(\d+)-(\d+)/);
    if (nm) {
      const chap = parseInt(nm[1], 10);
      if (!figGroups.has(chap)) figGroups.set(chap, []);
      figGroups.get(chap).push(parseInt(nm[2], 10));
    }
  }
  for (const chap of [...figGroups.keys()].sort((a, b) => a - b)) {
    const nums = figGroups.get(chap);
    const errs = checkSequence(nums, `图 ${chap}-x`);
    if (new Set(nums).size !== nums.length)
      errs.push(`图 ${chap}-x 图号重复: [${nums.join(", ")}]`);
    if (errs.length) { ok = false; msgs.push(...errs); }
  }

  // 6. figure 块：必须有 img alt 与 figcaption，且 alt==figcaption
  const figs = [...raw.matchAll(/<figure\b[^>]*>([\s\S]*?)<\/figure>/g)].map(m => m[1]);
  const badAlt = [];
  figs.forEach((inner, idx) => {
    const altM = inner.match(/<img\b[^>]*\balt="([^"]*)"/);
    const capM = inner.match(/<figcaption>([\s\S]*?)<\/figcaption>/);
    if (!altM || !capM) { badAlt.push([idx + 1, "缺少 img alt 或 figcaption"]); return; }
    const altT = unescapeAttr(altM[1]);
    const capT = stripTags(capM[1]);
    if (!altT || altT !== capT) badAlt.push([idx + 1, altT.slice(0, 30)]);
  });
  if (badAlt.length) {
    ok = false;
    msgs.push(`alt 与 figcaption 不一致/缺失: ${badAlt.length} 处，例: ${JSON.stringify(badAlt[0])}`);
  } else {
    console.log(`图文: figure ${figs.length} 个，图注 ${caps.length} 条，alt==figcaption ${figs.length}/${figs.length}`);
  }
  if (figs.length !== emb.length)
    console.log(`警告: figure 数量 ${figs.length} 与内嵌图数量 ${emb.length} 不一致`);

  // 7. 花括号
  const brace = (raw.match(/\{\{|\}\}/g) || []).length;
  if (brace) { ok = false; msgs.push(`f-string 花括号残留: ${brace} 处`); }

  // 8. 代码块孤立行（警告）
  const orphans = [];
  let ci = 0;
  for (const m of raw.matchAll(/<pre\b[^>]*class="[^"]*\bcode\b[^"]*"[^>]*>([\s\S]*?)<\/pre>/g)) {
    ci++;
    const txt = stripTags(m[1].replace(/<[^>]+>/g, ""));
    for (const ln of txt.split(/\r?\n/)) {
      if (/^:\s*\S/.test(ln)) orphans.push([ci, ln.trim().slice(0, 60)]);
    }
  }
  if (orphans.length)
    console.log(`警告: 代码块疑似孤立行 ${orphans.length} 处: ${JSON.stringify(orphans.slice(0, 3))}`);

  for (const msg of msgs) console.log("FAIL:", msg);
  console.log("STRUCTURE OK:", ok);
  process.exit(ok ? 0 : 1);
}

try { main(); } catch (e) { console.error(`运行异常: ${e.message}`); process.exit(2); }
