# -*- coding: utf-8 -*-
"""教程 HTML 交付前的字节级图文校验。

校验项：
  1. 每张内嵌 base64 图与源文件反向比对（防止图注错乱/丢图）
  2. 旧文案残留检查（旧IP、旧命名、旧标题等，由映射 JSON stale_strings 指定）
  3. f-string 花括号残留（{{ / }}）
  4. 命名规范残留（可选正则）

用法：
    python verify_html.py <html路径> <映射json路径>

映射 JSON 格式（语义键 -> 源文件名），与生成脚本 FILES 字典一致：
    {
      "src_dir": "C:/path/to/images",
      "maxw_default": 1400,
      "maxw_overrides": {"p5_obj": 1100},
      "jpeg_quality": 85,
      "files": {"p1_paper": "d3c95706-....png", ...},
      "stale_strings": ["192.168.0.117", "旧标题"],
      "stale_patterns": ["yuandian|zhenkong"],
      "brace_check": true
    }

输出：逐项 MATCH/MISSING + ALL MATCH 汇总，全部通过退出码 0。
"""
import sys, os, json, re, base64, io

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

try:
    from PIL import Image
except ImportError:
    print("错误: 缺少 Pillow，请先安装: pip install Pillow")
    sys.exit(2)


def main():
    if len(sys.argv) < 3:
        print("用法: python verify_html.py <html> <映射json>")
        sys.exit(2)
    html_path, map_path = sys.argv[1], sys.argv[2]
    if not os.path.isfile(html_path):
        print(f"错误: HTML 不存在: {html_path}")
        sys.exit(2)
    if not os.path.isfile(map_path):
        print(f"错误: 映射 JSON 不存在: {map_path}")
        sys.exit(2)
    try:
        with open(map_path, encoding="utf-8") as f:
            cfg = json.load(f)
    except json.JSONDecodeError as e:
        print(f"错误: 映射 JSON 格式无效: {e}")
        sys.exit(2)
    with open(html_path, encoding="utf-8-sig", errors="replace") as f:
        html = f.read()  # 教程 HTML 应为 UTF-8；utf-8-sig 兼容 BOM；遇非 UTF-8 用替换符容错而非崩溃

    if not isinstance(cfg, dict):
        print("错误: 映射 JSON 根节点必须是对象")
        sys.exit(2)
    src_dir = cfg.get("src_dir")
    if not isinstance(src_dir, str) or not os.path.isdir(src_dir):
        print(f"错误: 源图目录不存在或未配置 src_dir: {src_dir}")
        sys.exit(2)
    maxw_def = cfg.get("maxw_default", 1400)
    if isinstance(maxw_def, bool) or not isinstance(maxw_def, int) or maxw_def <= 0:
        print("错误: maxw_default 必须是正整数")
        sys.exit(2)
    maxw_ov = cfg.get("maxw_overrides") or {}
    if not isinstance(maxw_ov, dict) or any(
            isinstance(v, bool) or not isinstance(v, int) or v <= 0 for v in maxw_ov.values()):
        print("错误: maxw_overrides 必须是 键->正整数 的对象")
        sys.exit(2)
    files = cfg.get("files")
    if not isinstance(files, dict) or not files or any(
            not isinstance(v, str) or not v for v in files.values()):
        print("错误: 映射 JSON 缺少非空的 files 字段（键->源文件名）")
        sys.exit(2)
    q_raw = cfg.get("jpeg_quality", 85)
    if isinstance(q_raw, bool) or not isinstance(q_raw, (int, float)):
        print("错误: jpeg_quality 必须是 1~100 的数字")
        sys.exit(2)
    stale_strings = cfg.get("stale_strings") or []
    stale_patterns = cfg.get("stale_patterns") or []
    if not isinstance(stale_strings, list) or not isinstance(stale_patterns, list):
        print("错误: stale_strings / stale_patterns 必须是数组")
        sys.exit(2)
    # 匹配任意 image/* 的 data URI（jpeg/png/svg+xml/webp…），避免正文
    # 讲解 base64 示例文字时虚增计数
    embedded = re.findall(r"data:image/[^;]+;base64,([A-Za-z0-9+/=]+)", html)
    print(f"embedded: {len(embedded)} (unique {len(set(embedded))})")

    ok = True
    q = int(min(100, max(1, q_raw)))
    for key, fn in files.items():
        if not isinstance(fn, str) or not fn:
            print(f"{key}: MISSING (文件名无效: {fn!r})")
            ok = False
            continue
        p = os.path.join(src_dir, fn)
        if not os.path.isfile(p):
            print(f"{key}: MISSING (源文件不存在: {fn})")
            ok = False
            continue
        try:
            with Image.open(p) as im:
                w, h = im.size
                maxw = maxw_ov.get(key, maxw_def)
                if w > maxw:
                    im = im.resize((maxw, int(h * maxw / w)), Image.LANCZOS)
                buf = io.BytesIO()
                im.convert("RGB").save(buf, "JPEG", quality=q)
        except Exception as e:
            print(f"{key}: MISSING (无法处理 {fn}: {e})")
            ok = False
            continue
        expect = base64.b64encode(buf.getvalue()).decode()
        hit = expect in embedded
        print(f"{key}: {'MATCH' if hit else 'MISSING'}")
        ok = ok and hit

    n_files = len(files)
    if len(embedded) != n_files:
        more = "多" if len(embedded) > n_files else "少"
        print(f"警告: 内嵌图数量 {len(embedded)} 比映射数量 {n_files} {more} "
              f"({len(embedded) - n_files:+d})——核对 files 映射是否与 build 的 FILES 一致")
        ok = False

    for s in stale_strings:
        if not s or not isinstance(s, str):
            continue
        c = html.count(s)
        if c:
            print(f"残留 [{s}]: {c} 处")
            ok = False
    for pat in stale_patterns:
        if not pat or not isinstance(pat, str):
            continue
        try:
            hits = re.findall(pat, html)
        except re.error as e:
            print(f"错误: stale_patterns 正则无效 [{pat}]: {e}")
            sys.exit(2)
        if hits:
            print(f"残留正则 [{pat}]: {len(hits)} 处")
            ok = False

    # 花括号残留检查仅对 Python f-string build 有意义；Node 模板字符串 build
    # （或正文含字面 {{ 的教程）可通过 "brace_check": false 关闭
    if cfg.get("brace_check", True):
        brace = html.count("{{") + html.count("}}")
        if brace:
            print(f"f-string 花括号残留: {brace} 处")
            ok = False

    print("ALL MATCH:", ok)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
