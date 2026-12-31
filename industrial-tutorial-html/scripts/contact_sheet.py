# -*- coding: utf-8 -*-
"""生成源截图联系表（contact sheet），确立每张图的 ground truth。

用途：教程配图前必须先生成联系表并目检确认每张图内容，
杜绝「图注与图片内容错乱」（本类任务最高频事故）。

用法：
    python contact_sheet.py <截图目录> [输出png=contact_sheet.png] [列数=3]

输出：联系表 PNG，每格含序号+文件名前缀+原始尺寸（无 CJK 字体时仅序号+尺寸）。
生成后必须用 Read 工具目检，把「前缀 → 真实内容」记入工作笔记。
"""
import sys, os

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("错误: 缺少 Pillow，请先安装: pip install Pillow")
    sys.exit(2)


def main():
    if len(sys.argv) < 2:
        print("用法: python contact_sheet.py <截图目录> [输出png=contact_sheet.png] [列数=3]")
        sys.exit(2)
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "contact_sheet.png"
    try:
        cols = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    except ValueError:
        print(f"错误: 列数必须是整数: {sys.argv[3]}")
        sys.exit(2)
    cols = max(1, cols)
    if not os.path.isdir(src):
        print(f"错误: 目录不存在: {src}")
        sys.exit(1)
    exts = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif", ".tif", ".tiff"}
    files = sorted(os.path.join(src, f) for f in os.listdir(src)
                   if os.path.splitext(f)[1].lower() in exts
                   and os.path.isfile(os.path.join(src, f)))
    if not files:
        print(f"错误: {src} 下没有图片文件（支持 {'/'.join(sorted(exts))}）")
        sys.exit(1)

    font = None
    for name in ("msyh.ttc", "msyh.ttf", "simhei.ttf",
                 "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf",
                 "pingfang.ttf",
                 "/System/Library/Fonts/PingFang.ttc",
                 "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
                 "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"):
        try:
            font = ImageFont.truetype(name, 18)
            break
        except Exception:
            continue
    cjk_ok = font is not None
    if not cjk_ok:
        # 系统无 CJK 字体：PIL 默认位图字体（拉丁字形、字号小），
        # 标签只画 序号+尺寸，文件名靠 stdout 对照表
        font = ImageFont.load_default()
        print("提示: 未找到 CJK 字体，标签仅含序号+尺寸；文件名对照：")
        for i, f in enumerate(files):
            print(f"  {i}: {os.path.basename(f)}")

    th_w, th_h = 420, 300
    cell_w, cell_h = 440, 360
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), "white")
    d = ImageDraw.Draw(sheet)

    usable = 0
    for i, f in enumerate(files):
        try:
            im = Image.open(f)
            size = im.size
            im = im.convert("RGB")
            im.thumbnail((th_w, th_h))
        except Exception as e:
            print(f"跳过无法打开的文件 {f}: {e}")
            # 画灰底占位格：保留序号位置，防止后续图序号错位
            x = (i % cols) * cell_w + 10
            y = (i // cols) * cell_h + 30
            d.rectangle([x, y, x + th_w, y + th_h], fill="#e5e7eb")
            d.text((x, y - 25), f"{i}: {os.path.basename(f)} (无法打开)", fill="#9ca3af", font=font)
            continue
        x = (i % cols) * cell_w + 10
        y = (i // cols) * cell_h + 30
        sheet.paste(im, (x, y))
        label = f"{i}: {os.path.basename(f)[:20]} {size}" if cjk_ok else f"{i}  {size}"
        d.text((x, y - 25), label, fill="black", font=font)
        usable += 1

    try:
        sheet.save(out)
    except Exception as e:
        print(f"错误: 无法保存联系表到 {out}: {e}")
        sys.exit(1)
    print(f"saved {out} ({usable} images, {rows} rows)")
    if usable != len(files):
        print(f"警告: {len(files) - usable} 个文件无法打开已占位跳过，映射数量请以 {usable} 为准")
    print("下一步: 用 Read 目检本图，记录 前缀->真实内容 映射表")


if __name__ == "__main__":
    main()
