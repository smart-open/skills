---
name: industrial-tutorial-html
description: 工业自动化/上位机视觉教程 HTML 生成器。基于真实设备截图与代码，产出单文件离线图文教程（base64 内嵌图、逐行注释代码、流程图、排查表）。触发词：教程/学习手册/图文讲解/示例讲解 HTML、基于截图整理文档。双运行时镜像脚本（Python+Pillow 或 Node+sharp/jimp 二选一），流程图/页面美化技能缺失时自动降级。
when_to_use: 用户要求把设备截图、实操流程、代码整理成图文教程或学习手册 HTML 时使用
argument-hint: <截图目录或主题描述>
---

# 工业教程 HTML 生成器

从真实设备截图 + 操作流程 + 代码，生成单文件离线 HTML 教程。
方法论沉淀自「九点标定抓取示例讲解」与「12 点标定示例讲解（真机自动示教/生产抓取）」两次完整开发过程。

## 快速开始（最小命令序列）

```bash
# 0. 选运行时：有 Python 用 python 版（下方命令）；无 Python 用 node 版（末尾四行），先在【工作目录】npm i sharp
# 1. 联系表 → Read 目检，记录 前缀->真实内容
python <skill>/scripts/contact_sheet.py <截图目录>
# 2. 写 build_xxx.py（参考 SKILL.md 阶段 3 骨架）→ 构建
python -I build_xxx.py
# 3. 写映射 JSON（src_dir/files/stale_strings）→ 字节级校验
python -I <skill>/scripts/verify_html.py <标题>.html <映射>.json   # ALL MATCH: True 才交付
# 4. 结构回归（锚点/章节编号/图号/alt==图注/孤立行；无第三方依赖，可选任一运行时）
python -X utf8 <skill>/scripts/check_structure.py <标题>.html       # STRUCTURE OK: True

# —— Node 运行时对应命令 ——
node <skill>/scripts/contact_sheet.mjs <截图目录>
node build_xxx.mjs
node <skill>/scripts/verify_html.mjs <标题>.html <映射>.json
node <skill>/scripts/check_structure.mjs <标题>.html
```

## 环境要求（双运行时，二选一）

技能脚本提供 Python 与 Node.js 双运行时镜像，功能与输入格式完全一致，
按目标机器现有环境任选其一：

| 运行时 | 要求 | 图像库安装 | 选择时机 |
|---|---|---|---|
| Python | 3.8+ | `pip install Pillow`（唯一第三方依赖） | 已有 Python 环境时 |
| Node.js | ≥18 | `npm i sharp`（推荐，联系表支持中文标签）或 `npm i jimp@0.22`（纯 JS，图上不绘制文字标签，按 stdout 序号对照表核对） | 机器无 Python 时（agent 客户端普遍自带 Node） |

> `check_structure.*` 与 `package_skill.*` 无第三方依赖；缺图像库时 `contact_sheet.*`、`verify_html.*` 会给出安装提示并以退出码 2 结束。

**铁律：build 与 verify 必须用同一运行时**——PIL 与 sharp/jimp 的 JPEG
编码器字节不兼容，Python 产出的 HTML 用 Node 校验会全部误报 MISSING
（反之亦然）。选定运行时后全程不变。

- **路径规则**：一律用变量拼路径，禁止硬编码盘符或用户目录。
  `<skill>/scripts/...` 指 skill 安装目录——先用 Glob/ls 确定实际位置再拼命令。
- **shell 兼容**：示例命令为 POSIX sh；Windows 下在 Git Bash / bash.exe 中运行。
- **打包脚本跨目录运行**：`package_skill.*` 按自身位置定位技能根目录；
  若脚本被复制到别处运行，设环境变量 `SKILL_DIR` 指向技能根目录。
- **中文输出**：脚本 stdout 为 UTF-8；Windows 控制台乱码不影响功能，
  校验结果以退出码为准（0=通过 1=内容不过 2=用法错）。
- **图片来源不限**：截图目录、用户聊天附件、任意本地路径均可。
- **安全与脱敏**：IP 地址、账号、路径、设备序列号等敏感信息按用户要求脱敏（如统一写 `192.168.0.x`）；不得把密码、密钥、Token 写入 build 脚本、映射 JSON 或 HTML；截图本身无法修改时，正文/图注用占位说明，不硬编码真实地址。

## 可选依赖技能（缺失时自动降级）

| 技能 | 用途 | 缺失时的降级方案 |
|---|---|---|
| fireworks-tech-graph | 复杂拓扑/时序流程图 SVG | 页内 flowline 胶囊 + 手写简洁 SVG（同样要 XML 校验），不阻塞交付 |
| frontend-design | 页面视觉打磨 | 直接按 references/style-guide.md 实现，该文件本身即为完整设计规范 |

判定方式：会话可用技能列表里查不到即视为缺失，**不要尝试联网安装**，
直接走降级路径并在交付说明中注明。

## 铁律（先读）

1. **先联系表，后配图**：所有源截图必须先跑 `scripts/contact_sheet.{py,mjs}`（按所选运行时）生成联系表并用 Read 目检，产出「文件前缀 → 真实内容」表，再写生成脚本。用户重新附截图 = 配图仍有错，重做联系表而非局部修补。
2. **截图解析用双路径**：整页结构用 Read 直接读图；看不清局部细节（表格数值、按钮文字）时裁剪放大再读。
3. **一切以截图为准**：正文数值（坐标、参数、分辨率）必须来自截图真实内容；与旧稿冲突时以截图为准并全局替换。
4. **生成脚本模式**：不手写 HTML，写 `build_xxx.{py,mjs}`（模板 + 图片压缩转 base64 内嵌），保证一键重建、可校验。Python f-string 中 CSS/JS 花括号必须双写；Node 模板字符串无需。
5. **改完即重建**：每次编辑脚本后立即构建并跑 `scripts/verify_html.{py,mjs}`，不要攒到最后（曾因「改了脚本没重建」让用户看到旧图）。
6. **sed 全局替换后必查误伤**：如 `s/place/Place/g` 会把 `.replace` 改坏，替换后先构建一次确认无异常。
7. **代码块与源工程逐行对照**：有原始程序（.prg/.py/.xml/.ini 等）就解压/打开逐行核对，禁止凭记忆写代码。拆分长代码用完整分隔标记并在切分后检查首尾，防止残留孤立行（如 `: 模式4: ...`）；全局变量声明（`Real RobotData(10)`、`Real cnt`）不能丢；脱敏/占位（IP 改 `192.168.0.x`）要在注释里写明。
8. **关键数值脚本复算，不抄旧稿**：标定矩阵、误差、半径、角度、坐标等用脚本从 XML/日志/源码重算；正文里的每个数都要能追到源头。图注参数（端口、寄存器、字节数、阈值）必须重读原图逐项核对，曾把端口 502 写成 602、把旋转点 11 坐标误写成基准点坐标。
9. **多源不一致要显式说明**：原始工程文件/XML > 官方手册 > 原始截图 > 旧稿摘要。遇到不同来源数值差异（截图 Z=-48.521 vs pts 文件 -48.039），不硬抄一个数，改用区间/约值并注明"以保存的工程文件为准"。
10. **协议与代码闭环，矛盾直说**：回执/触发/分支判断的字段要在「发送模块配置、协议解析、机器人分支代码」三处对齐。若截图与代码冲突（如 VM 发送首字段 OK，而 SPEL+ 判断 `Result$="T1"`），必须用注意块写明冲突和两种修正方案，不能掩盖或脑补。
11. **官方手册原文优先，区分"定义"与"本例用法"**：字段/指令语义先引厂商手册原句，再写本例对应；手册没写的内部算法不臆测。配置参数作用（如 VM 示教物理点/示教拍照物理点）与程序实际执行（如机器人 `CZ(Pick)`）要分成两条链路讲清。
12. **每次改完做全量回归**：除 verify_html 外，还要查章节/小节编号连续、图号连续、TOC 锚点全部有效、图注==alt、新旧关键词清零、代码块无孤立行；新增章节要同步目录、头部统计数字、页脚日期。

## 工作流（五阶段）

### 阶段 1：大纲确认（模糊大纲必须先确认）

用户提供的大纲不完整时，按固定递进结构梳理并**经用户确认后再动笔**：

```
原理（为什么这么做） → 总流程（全景链路图） → 按步骤讲解（每步：目的/操作/参数表/截图/注意） → 实操验证（数值示例、联调步骤） → 注意事项与排查表
```

大纲明确时可直接进入阶段 2。

### 阶段 2：素材 ground truth

```bash
# Python 运行时
python <skill>/scripts/contact_sheet.py <截图目录>            # 默认输出 contact_sheet.png、3 列
# Node 运行时
node <skill>/scripts/contact_sheet.mjs <截图目录> [输出.png] [列数]
```
- Read 目检联系表 → 记录映射表（前缀、尺寸、真实内容）
- 截图中的关键数值（点位表、匹配结果、误差、端口/寄存器）抄录进工作笔记，作为正文数值来源
- **收集工程源文件做对照**：设备项目（.zip/.prg/.pts/.xml/.txt/日志）解压读取，与截图互相印证；标定 XML 等是误差/矩阵/坐标的权威来源
- 用户中途新附截图或厂商手册：重跑联系表/读取原文，更新映射与术语；旧稿文字只当线索，重新取证
- 发现多源数值不一致时记录差异，正文按第 9 条铁律按权威源取值并加注

### 阶段 3：编写 build_xxx（与所选运行时一致）

结构要点（与具体项目解耦，任何主题通用）：

1. `FILES` 字典/对象：语义键 → 源文件名，**注释写联系表确认的真实内容**
2. 图片预处理循环：压缩（JPEG q85，maxwidth 1400/竖版 1100）→ base64
3. 长代码块（如机器人程序）用模块级常量 + 逐行中文注释
4. 辅助函数：`esc()`（XML 转义）、`fig(key, cap, w)`（图+图注）、`note/warn`（强调块）、`code()`
5. HTML 模板：按 `references/style-guide.md` 的设计语言（hero 渐变 + 目录网格 + 章节卡片 + 步骤列表 + 参数表 + 流程链 + 灯箱）
6. 输出到当前会话工作目录，文件名 = 文档标题

> Python 版用 f-string 模板（CSS/JS 花括号必须双写 `{{ }}`）；
> Node 版用 JS 模板字符串（`${}` 插值，花括号无需转义，更简洁）。

Python build 最小骨架（Node 版逐行对应，换 require/模板字符串即可）：

```python
# -*- coding: utf-8 -*-
import base64, io, os
from PIL import Image

SRC = '<截图目录>'
FILES = {  # 语义键 -> 源文件名，注释写联系表确认的真实内容
    'p1_paper': 'xxx.png',   # 纸上9圈实物照片
}
IMG = {}
for k, fn in FILES.items():
    im = Image.open(os.path.join(SRC, fn)); w, h = im.size
    maxw = 1100 if k == 'p5_obj' else 1400          # 竖版特写用小 maxw
    if w > maxw: im = im.resize((maxw, int(h*maxw/w)), Image.LANCZOS)
    buf = io.BytesIO(); im.convert('RGB').save(buf, 'JPEG', quality=85)  # 与映射 JSON jpeg_quality 一致
    IMG[k] = 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()

def esc(s): return s.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')
def fig(key, cap, w='860px'):
    return f'<figure><img src="{IMG[key]}" style="max-width:{w}" alt="{esc(cap)}"><figcaption>{cap}</figcaption></figure>'

html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8"><title>标题</title>
<style>body {{ font-family:"Microsoft YaHei"; margin:40px auto; max-width:1120px; }}</style></head>
<body><h1>标题</h1>
{fig('p1_paper', '图 1-1 说明文字（含图内关键数值）')}
</body></html>"""   # 注意: CSS 花括号在 f-string 中必须双写

open('标题.html', 'w', encoding='utf-8').write(html)
print('written', os.path.getsize('标题.html')//1024, 'KB')
```

写作要求：
- 每步：目的 → 操作步骤（ol.steps）→ 参数表 → 截图（图注含图内关键数值）→ 注意块
- 知识连贯：原理节预告后文、步骤节回引原理（"为什么是 9 点"在第 3 节讲，第 8 节数学推导交叉引用）
- 数值示例贯穿：至少一个端到端手算验证（如标定点代入矩阵，误差与标定报告对齐）
- 协议/坐标系等核心机制在 协议表、模块配置、代码注释 三处口径一致
- 领域语法核对：涉及特定语言/平台指令（SPEL+、PLC 梯形图等）时，
  对照该平台官方文档核对易混点，勿凭通用编程常识推断
- **字段/参数以官方手册定义为准**：用户提供手册截图时，把原文语义逐字核对后引用（"官方定义……"），再另起"本例对应……"；最后可加一条来源 note
- **配置参数与程序执行分开讲**：先写"配置里两字段各管什么"，再给代码/数据来源表（如 X/Y/U 来自视觉、Z 来自已示教 Pick 的 `CZ(Pick)`），避免把配置项误当成执行数据
- **用户反复追问处是最薄弱处**：每轮用户问"为什么/有什么关系"之后，把解答精炼回写对应小节（只在一处主讲，其余用交叉引用）
- **篇幅与结构**：先"一句话结论 + 2~4 列对照表"，再代码/数值证据，最后一句话总结或操作红线；同一知识点不要在多节重复展开；解释型 h3 控制在 2~3 屏，过长就合并表/删重复 note（12.2 曾因六段式展开被用户指出"篇幅太大、内容冗余"，压缩约 40% 后交付）
- **每章末尾闭环**：真机/实操类章节结束加"要点总结 + 常见问题排查"（现象-原因-处理），并给排查顺序 note；新增章节同步目录、头部统计值、footer 日期
- **代码块组织**：长代码拆模块常量（如 ROBOT_CODE/ROBOT_TCP/ROBOT_INIT）或用完整分隔标记切分，切完校验首尾无孤立行

流程图：简单链路用页内 flowline 胶囊；复杂拓扑若 fireworks-tech-graph
可用则生成 SVG → validate → 导出 PNG → base64 内嵌，否则按降级方案。

### 阶段 4：构建与字节级校验

```bash
# Python 运行时
python -I build_xxx.py
python -I <skill>/scripts/verify_html.py <html> <映射.json>
python -X utf8 <skill>/scripts/check_structure.py <html>
# Node 运行时
node build_xxx.mjs
node <skill>/scripts/verify_html.mjs <html> <映射.json>
node <skill>/scripts/check_structure.mjs <html>
```
映射 JSON 含 src_dir / files / stale_strings（旧IP、旧命名、被纠正的旧数值与已删旧句关键词）/ stale_patterns /
jpeg_quality（默认85）/ brace_check（默认 true，仅 Python f-string build 需要；
Node 模板字符串 build 或正文含字面 {{ 时设 false）——**jpeg_quality 必须与
build 的压缩参数一致**，否则期望 base64 对不上会全部误报 MISSING。
必须 ALL MATCH: True 且 STRUCTURE OK: True 才算过。
`check_structure.{py,mjs}` 为纯文本结构检查（无第三方依赖），同时校验：
TOC/锚点全部命中、id 不重复、h2 章节号连续、h3 X.Y 小节号连续、图号 X-Y 按章连续、
alt==figcaption（31/31 之类）、花括号残留、代码块疑似孤立行（警告，如 `: 模式4...`）。
Python `-I` 隔离模式仅用于自包含单文件脚本；import 同目录模块时去掉。

### 阶段 5：多维度审查（用 references/review-checklist.md）

按 A 图文一致性 / B 技术准确性 / C 内容完整性闭环 / D 工程产物 / E 证据优先级 逐维过，
每项留验证证据。发现问题 → 改脚本 → 重建 → 重校验，直到全绿。

实战补充（12 点标定项目暴露的六类缺陷，逐一排查）：
1. **旧稿结论/数值继承**：点 11 坐标与半径、误差下限等要回到 XML/结果截图重算，不能沿用先前摘要。
2. **图注参数误读**：Modbus 端口/字节、IP、寄存器号必须放大截图核对；错误图注往往比错图更隐蔽。
3. **代码块被拆分破坏**：字符串 split 残留 `: 模式...` 孤立行、漏全局变量声明；解压源工程逐行对照。
4. **多源数值冲突**：界面截图 vs 保存文件（Z −48.521 vs −48.039）不硬选，写约值并注明以保存文件为准。
5. **协议/代码矛盾**：VM 13发送数据首字段 OK 与代码 `If Result$="T1"` 不匹配——必须写成注意块 + 排查表项，给出两种修正。
6. **讲解膨胀**：解释型小节越补越长（12.2 曾到 6 小段/表），用户看不懂或嫌长时按"一句话结论 + 一表 + 代码/示例 + 合并常见疑问"重写，删重复 note。

## 常见坑速查

| 坑 | 对策 |
|---|---|
| 图注与图片内容错乱（最高频） | 铁律 1：联系表 ground truth + 字节级反向比对 |
| 图注参数写错（端口 602/寄存器 602/258，实为 502 与字节 256） | 重新裁图核对每个数字；改完把旧数值加入 stale_strings |
| 改了脚本没重建，用户看到旧版 | 铁律 5：改完即重建 |
| sed 误伤代码（replace→rePlace） | 铁律 6：替换后立即构建验证 |
| **Python build 配 Node verify（或反之）全 MISSING** | JPEG 编码器字节不兼容，build/verify 必须同运行时 |
| jimp 联系表中文标签变方框 | 用 sharp（SVG 文字渲染）；或接受英文/序号标签 |
| 竖版长图占满整屏 | figure img max-height:640px |
| f-string 花括号残留 | CSS/JS 花括号双写，verify 脚本检查 {{ }} |
| 截图小字看不清误读数值 | 裁剪局部放大后再 Read |
| 用户命名规范要求（大小写统一） | 改完 grep 三处核对：正文/代码/表格，截图不一致处加"注意"说明 |
| 代码块 split 残留孤立行/重复行 | 用完整分隔标记切分，构建后 grep `\n: ` 等特征；补全全局变量声明 |
| 数值沿用旧稿导致前后不自洽 | 从 XML/源截图脚本复算矩阵、半径、误差范围；旧数值进 stale_patterns |
| 界面截图与工程文件快照不一致 | 写约值/区间，注"以当前保存文件/加载为准" |
| 协议首字段与代码分支不匹配 | 注意块写清冲突与两种修法（如发送数据1 改 T1，或判断改 OK），排查表加一行 |
| 新增章节漏更目录/统计/日期 | 构建后解析 anchors、检查 TOC、h2 编号与 header stats、footer |
| 解释型小节篇幅失控/多段复述 | 一表 + 一代码 + 一句话总结；合并重复 note；单节 ≤2~3 屏 |
| 交互式修改 heredoc 补丁引号冲突 | 用 Edit 工具精确替换，不用 heredoc 补丁 |
| package_skill 从复制位置运行报"未找到 SKILL.md" | 设 `SKILL_DIR` 环境变量指向技能根目录 |

## 交付清单

- [ ] `<标题>.html`（单文件、图全内嵌）在工作目录；优先 ≤2.5MB，截图多时 4~5MB 需报告实际大小
- [ ] verify_html（py 或 mjs，与 build 同运行时）ALL MATCH: True
- [ ] 结构回归：章节号/小节号连续、图号连续、TOC 锚点全有效、图注==alt、braces=0、旧关键词/旧数值残留=0、代码块无孤立行
- [ ] 代码块与源工程逐行对照（无漏声明/无重复行），关键数值有脚本复算记录，官方字段定义有原文出处
- [ ] review-checklist 五维全过（A 图文 / B 技术 / C 完整性 / D 工程 / E 证据）
- [ ] 向用户报告：文件链接 + 修复/改动要点 + 验证证据
