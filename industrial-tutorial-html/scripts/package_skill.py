# -*- coding: utf-8 -*-
"""把 industrial-tutorial-html 技能打包成可分发的 zip。

产物可直接解压到目标机器的技能目录：
  - 项目级:  <项目>/.qoder/skills/industrial-tutorial-html/
  - 用户级:  ~/.qoder-cn/skills/industrial-tutorial-html/

用法: python package_skill.py [输出zip路径]
"""
import os, sys, zipfile

NAME = "industrial-tutorial-html"


def resolve_root():
    # 与 package_skill.mjs 口径一致：优先 SKILL_DIR（脚本被复制到别处运行时用），
    # 否则按脚本自身位置上推一级（包内原位运行）
    env = os.environ.get("SKILL_DIR")
    if env and os.path.isfile(os.path.join(env, "SKILL.md")):
        return os.path.abspath(env)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.isfile(os.path.join(here, "SKILL.md")):
        return here
    print("错误: 未找到 SKILL.md——请在技能包原位运行，或设 SKILL_DIR 环境变量指向技能根目录",
          file=sys.stderr)
    sys.exit(1)


HERE = resolve_root()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else f"{NAME}.zip"
    # 自动收集技能根目录下全部交付文件（SKILL.md + scripts/ + references/ + assets/），
    # 排除 __pycache__ 与临时产物，避免 FILES 手工同步漏打
    include, skip_dirs = [], {"__pycache__", ".pytest_cache", "node_modules"}
    for root, dirs, names in os.walk(HERE):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for n in sorted(names):
            if n.endswith((".pyc", ".zip")) or n.startswith(".DS_"):
                continue
            rel = os.path.relpath(os.path.join(root, n), HERE)
            include.append(rel.replace(os.sep, "/"))
    if "SKILL.md" not in include:
        print("错误: 未找到 SKILL.md，请在技能根目录结构下运行")
        sys.exit(1)
    try:
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for rel in include:
                z.write(os.path.join(HERE, rel), f"{NAME}/{rel}")
    except OSError as e:
        print(f"错误: 无法写入 zip: {e}", file=sys.stderr)
        sys.exit(1)
    print(f"packed {out}: {len(include)} files, {os.path.getsize(out)//1024} KB")
    print("安装: 解压到 .qoder/skills/ 或 ~/.qoder-cn/skills/ 后 /skills reload")


if __name__ == "__main__":
    main()
