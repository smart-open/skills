# -*- coding: utf-8 -*-
"""教程 HTML 结构回归检查（与 check_structure.mjs 功能等价）。

在 verify_html（图片字节比对/旧文案/花括号）之外，检查版式结构是否自洽：
  1. TOC 等页内锚点是否全部命中 id、id 是否重复
  2. h2 章节号（<span class="no">N</span>）是否连续
  3. h3 小节号（X.Y）是否连续、无重复
  4. 图号「图 X-Y」是否按章连续（1..N）、无重复
  5. figure 的 alt 与 figcaption 是否一致
  6. f-string 花括号残留 {{ / }}
  7. 代码块是否出现孤立行（形如 ": 模式4..."）——仅警告，不置失败
另输出内嵌 base64 图片数量/唯一数供核对。

用法: python check_structure.py <html路径>
退出码: 0=通过  1=结构不通过  2=用法/输入错误
"""
import sys, os, re, html

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def strip_tags(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def check_sequence(nums, label):
    """检查编号序列从 0 或 1 开始且逐一递增；返回错误列表。"""
    errs = []
    if not nums:
        return errs
    if nums[0] not in (0, 1):
        errs.append(f"{label} 起始号异常: {nums[0]}（应为 0 或 1）")
    for i in range(1, len(nums)):
        if nums[i] != nums[i - 1] + 1:
            errs.append(f"{label} 编号不连续: {nums[i-1]} -> {nums[i]}")
    return errs


def main():
    if len(sys.argv) < 2:
        print("用法: python check_structure.py <html路径>")
        sys.exit(2)
    path = sys.argv[1]
    if not os.path.isfile(path):
        print(f"错误: HTML 不存在: {path}")
        sys.exit(2)
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        raw = f.read()
    ok = True
    msgs = []

    # 1. 图片
    emb = re.findall(r"data:image/[^;]+;base64,([A-Za-z0-9+/=]+)", raw)
    print(f"图片: 内嵌 {len(emb)}，唯一 {len(set(emb))}")

    # 2. id / 锚点
    ids = re.findall(r'\bid="([^"]+)"', raw)
    dup_ids = sorted({x for x in ids if ids.count(x) > 1})
    if dup_ids:
        ok = False
        msgs.append(f"重复 id: {dup_ids}")
    hrefs = re.findall(r'href="#([^"]+)"', raw)
    idset = set(ids)
    miss = sorted({h for h in hrefs if h not in idset})
    if miss:
        ok = False
        msgs.append(f"失效锚点: {miss}")
    else:
        print(f"锚点: {len(hrefs)} 个全部有效")

    # 3. h2 编号（<span class="no">N</span>）
    h2_nums = []
    for m in re.finditer(r"<h2[^>]*>(.*?)</h2>", raw, re.S):
        nm = re.search(r'class="no">\s*(\d+)\s*<', m.group(1))
        if nm:
            h2_nums.append(int(nm.group(1)))
    if h2_nums:
        errs = check_sequence(h2_nums, "h2 章节号")
        if errs:
            ok = False
            msgs.extend(errs)
        else:
            print(f"h2 章节号: {h2_nums} 连续")

    # 4. h3 小节号 X.Y
    groups = {}
    h3_all = [strip_tags(m.group(1)) for m in re.finditer(r"<h3[^>]*>(.*?)</h3>", raw, re.S)]
    for t in h3_all:
        m = re.match(r"(\d+)\.(\d+)\b", t)
        if m:
            groups.setdefault(int(m.group(1)), []).append(int(m.group(2)))
    for major, minors in sorted(groups.items()):
        errs = check_sequence(minors, f"h3 {major}.x 小节号")
        if len(set(minors)) != len(minors):
            errs.append(f"h3 {major}.x 小节号重复: {minors}")
        if errs:
            ok = False
            msgs.extend(errs)
    if groups:
        print("h3 小节号: " + ", ".join(f"{k}.x={v}" for k, v in sorted(groups.items())))

    # 5. 图号 + 6. alt==figcaption
    caps = [strip_tags(m.group(1)) for m in re.finditer(r"<figcaption>(.*?)</figcaption>", raw, re.S)]
    fig_groups = {}
    for cap in caps:
        m = re.match(r"图\s*(\d+)-(\d+)", cap)
        if m:
            fig_groups.setdefault(int(m.group(1)), []).append(int(m.group(2)))
    for chap, nums in sorted(fig_groups.items()):
        errs = check_sequence(nums, f"图 {chap}-x")
        if len(set(nums)) != len(nums):
            errs.append(f"图 {chap}-x 图号重复: {nums}")
        if errs:
            ok = False
            msgs.extend(errs)

    figs = re.findall(r"<figure\b[^>]*>(.*?)</figure>", raw, re.S)
    bad_alt = []
    for i, inner in enumerate(figs, 1):
        alt_m = re.search(r'<img\b[^>]*\balt="([^"]*)"', inner)
        cap_m = re.search(r"<figcaption>(.*?)</figcaption>", inner, re.S)
        if not alt_m or not cap_m:
            bad_alt.append((i, "缺少 img alt 或 figcaption"))
            continue
        alt_t = html.unescape(alt_m.group(1))
        cap_t = strip_tags(cap_m.group(1))
        if not alt_t or alt_t != cap_t:
            bad_alt.append((i, alt_t[:30]))
    if bad_alt:
        ok = False
        msgs.append(f"alt 与 figcaption 不一致/缺失: {len(bad_alt)} 处，例: {bad_alt[0]}")
    else:
        print(f"图文: figure {len(figs)} 个，图注 {len(caps)} 条，alt==figcaption {len(figs)}/{len(figs)}")
    if len(figs) != len(emb):
        print(f"警告: figure 数量 {len(figs)} 与内嵌图数量 {len(emb)} 不一致")

    # 7. 花括号残留
    brace = raw.count("{{") + raw.count("}}")
    if brace:
        ok = False
        msgs.append(f"f-string 花括号残留: {brace} 处")

    # 8. 代码块孤立行（警告）
    orphans = []
    for ci, c in enumerate(re.findall(r'<pre\b[^>]*class="[^"]*\bcode\b[^"]*"[^>]*>(.*?)</pre>', raw, re.S), 1):
        txt = html.unescape(re.sub(r"<[^>]+>", "", c))
        for ln in txt.splitlines():
            if re.match(r"^:\s*\S", ln):
                orphans.append((ci, ln.strip()[:60]))
    if orphans:
        print(f"警告: 代码块疑似孤立行 {len(orphans)} 处: {orphans[:3]}")

    for m in msgs:
        print("FAIL:", m)
    print("STRUCTURE OK:", ok)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
