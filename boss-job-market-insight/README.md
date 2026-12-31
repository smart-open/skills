# boss-job-market-insight

Boss 直聘岗位市场分析与求职助手：围绕「一个岗位方向 + 一个城市」完成从市场分析到求职落地的闭环，职位不限领域（上位机、Java、前端、嵌入式、测试、产品等均可）。

## 功能总览

| 功能 | 说明 | 输入 | 输出 |
|---|---|---|---|
| **A 职场市场分析** | 岗位列表采集、JD 补齐、多维统计、双维度星级、图表与报告 | 城市/省市 + 职位 + Boss cookie | `市场分析报告_YYYYMMDD.md/.html/.pdf` + `resources/` 图表 |
| **B 岗位推荐** | 按薪资/方向/行业/年限/城市偏好过滤并加权评分 | 求职偏好 + cookie | 默认 5~10 个匹配岗位清单与理由（数量可指定） |
| **C 简历诊断优化** | 八维审查、市场关键词比对、A/B 双版本优化稿 | 简历文件（cookie 可选） | 合并文档 `简历诊断与优化_YYYYMMDD.md`（诊断 → 优化方案 → 优化稿 A/B） |
| **D 自动投递**（默认关闭） | 定时发现高匹配职位 → 确认 → 立即沟通，写审计日志 | 简历/偏好 + cookie + 明确开启 | 投递候选清单 / 投递记录，默认先演练（rehearsal） |
| **E 消息自动回复**（默认关闭） | 定时查看未读消息 → 基于简历与 JD 生成回复 → 发送 | 简历 + 个人描述 + cookie + 明确开启 | 未读会话、回复草稿、发送记录，默认先演练 |
| **F 面试准备**（可选） | 按目标岗位 JD 输出自我介绍、项目 STAR 讲法、高频问题与反问 | 岗位 JD + 简历/素材库 | `面试准备_YYYYMMDD.md/.html` |

功能组合：A/B/C 可复用同一份采集数据；D/E/F 仅在用户明确要求时执行。支持 `profile.yaml`（求职画像）和 `career_assets.md`（个人素材库）跨任务复用。

## 目录结构

```text
boss-job-market-insight/
├── SKILL.md                     # 技能入口与总规则
├── README.md
├── assets/                      # 业务流程图（svg/png）
├── references/
│   ├── market-analysis.md       # 功能 A：7 阶段采集与分析协议
│   ├── job-recommendation.md    # 功能 B：岗位推荐
│   ├── resume-review.md         # 功能 C：简历诊断
│   ├── resume-optimization-rules.md # 简历优化规则（企业筛选兼容性等）
│   ├── auto-apply.md            # 功能 D：自动投递
│   ├── auto-reply.md            # 功能 E：消息自动回复
│   ├── interview-prep.md        # 功能 F：面试准备
│   ├── profile-and-assets.md    # 求职画像与素材库
│   └── baseline-keywords.json   # 内置基线关键词
└── scripts/
    ├── doctor.py                # 环境自检
    ├── collect.py / collect.js  # 岗位列表/JD 采集（Python / Node 双实现）
    ├── chat_watch.py            # 未读消息只读查看 / 定时轮询
    ├── pw_common.py             # patchright 浏览器上下文封装（写操作可选）
    ├── pw_apply.py              # 立即沟通（默认演练，--yes 才真实点击）
    └── pw_chat_send.py          # 发送消息（默认演练，--send 才发送）
```

## 安装与依赖

1. 把 `boss-job-market-insight/` 文件夹整体放入技能目录，例如用户级 `~/.qoder-cn/skills/boss-job-market-insight/`（Windows：`C:\Users\<用户名>\.qoder-cn\skills\`）或项目级 `<项目>/.qoder/skills/boss-job-market-insight/`；放入后重载技能列表。
2. 环境要求：
   - **Python ≥ 3.7**（推荐）：采集/分析仅用标准库；`markdown`、`matplotlib`、`pypdf` 可选。
   - **Node.js ≥ 18**（可选替代）：无 Python 时可用 `collect.js`（使用全局 `fetch`）。
   - **patchright**（可选，仅功能 D/E 的浏览器自动化写操作需要）：`pip install patchright`，使用本机 Chrome。
   - PDF 导出优先用 Edge/Chrome 无头打印；无浏览器时交付自包含 HTML。
3. 运行环境自检：

```bash
cd <工作目录>
python <技能目录>/boss-job-market-insight/scripts/doctor.py
# 或输出 JSON
python <技能目录>/boss-job-market-insight/scripts/doctor.py --json
```

退出码 `0` 表示通过（warning 不计为失败）。

## 使用说明

### ① 准备 Boss cookie（功能 A/B/D/E 需要）

1. 浏览器打开搜索页 `https://www.zhipin.com/web/geek/job?query=<职位>&city=<城市代码>`，等待职位列表加载完成。
2. F12 → Network → 过滤 `joblist` → 刷新页面。
3. 点击 `joblist.json` → 右键 → Copy → Copy as cURL (bash)。
4. 确认内容完整（cookie 中能找到 `__zp_stoken__=`，这是关键风控令牌），粘贴给 Agent 或自行整理。

把 curl 转成工作目录下的 `boss_cookie.txt`（UTF-8 纯文本，3 行）：

```text
第 1 行：-b 或 --data-raw 参数中的 cookie 字符串
第 2 行：-H 'zp_token: ...' 冒号后的值（没有则留空行）
第 3 行：-H 'user-agent: ...' 的值（可留空用默认）
```

### ② 在对话中提出需求

```text
分析苏州上位机岗位
按我的偏好推荐 8 个岗位（简历见 xx.pdf）
帮我诊断并优化简历
帮我准备这个岗位的面试
```

Agent 会先确认目标功能、城市/职位和产物，再执行；Cookie 缺失时会给出完整获取引导。

### ③ 查看产物

所有产物落在当前工作目录的 `boss_insight_YYYYMMDD/` 下：

```text
boss_insight_YYYYMMDD/
├── data/          # jobs_list.json / jobs_full.json / stats.json / stars.json / scores.json 等
├── resources/     # 图表 PNG/SVG
├── 市场分析报告_YYYYMMDD.md/.html/.pdf
├── 岗位推荐_YYYYMMDD.md/.html
├── 面试准备_YYYYMMDD.md/.html
└── 简历诊断与优化_YYYYMMDD.md/.html/.pdf
```

### ④ 脚本命令行（可选）

```bash
# 采集（Python 或 Node 二选一）
python <技能目录>/boss-job-market-insight/scripts/collect.py --query "上位机" --out-dir ./boss_insight_20261231/data
node   <技能目录>/boss-job-market-insight/scripts/collect.js --query "上位机"

# 查看未读消息（只读）
python <技能目录>/boss-job-market-insight/scripts/chat_watch.py --once
python <技能目录>/boss-job-market-insight/scripts/chat_watch.py --interval 180

# 自动投递（默认演练；--yes 才真实点击）
python <技能目录>/boss-job-market-insight/scripts/pw_apply.py --job-id <encryptJobId> --yes

# 发送消息（默认演练；--send 才真实发送）
python <技能目录>/boss-job-market-insight/scripts/pw_chat_send.py --to <会话关键词> --msg "..." --send
```

正常采集最小只需 `--query`（断点续采用 `--resume`，与 `--query` 二选一）；`--out-dir` 默认 `./boss_insight_当天日期/data`，cookie 默认读取当前目录 `boss_cookie.txt`。

## 注意事项

- **Cookie 等同登录凭证**：只用于本次采集，不会写入报告或产物；采集完建议删除 `boss_cookie.txt` 或妥善保管。
- **风控与频率**：搜索翻页 ≥5 秒、JD 请求 ≥15 秒、不同关键词间隔 ≥30 秒；单关键词 ≤6 页、单会话 JD ≤150 条；遇 `code=36/37` 立即停止。
- **写操作默认关闭且默认演练**：D/E 必须由用户明确开启，正式投递/发送前会再次确认，且全部写入审计日志。
- **隐私**：简历报告会脱敏手机号/身份证/住址；`profile.yaml`、`career_assets.md`、各类 ledger 仅本地使用，勿提交仓库。
- **合规**：仅限个人求职用途，不批量抓取、不转售数据。
- **可选增强技能**：`fireworks-tech-graph`（SVG 图表）、`frontend-design`（报告美化）；缺失时优先尝试安装，安装不可行则自动降级，不阻塞主流程。
