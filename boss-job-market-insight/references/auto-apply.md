# 功能 D：自动投递（定时发现 + 匹配 + 确认后投递）

## Step 0：前置条件与安全演练（缺一不启动）

| 条件 | 说明 |
|---|---|
| 简历或偏好 | 至少其一：上传简历（用于评分器）或输入偏好清单 |
| Boss cookie / 已登录浏览器 | 引导流程同 SKILL.md「Boss cookie 获取引导」；使用浏览器接管时由用户自行登录 |
| 明确开启指令 | 用户明确要求"开启自动投递"，功能默认关闭 |

**默认是「演练模式（rehearsal）」，不是真实投递**（借鉴 job-hunter-skill）：
- 用户只说「看看 / 跑一下 / 试试」→ 只做**演练**：发现 → 过滤 → 评分 → 输出候选清单 + 招呼语草稿，**不点击、不发送任何写操作**；
- 只有用户明确指令「开启自动投递 / 正式投递」才进入 apply；执行前**再次说明「这会产生真实投递行为」并等用户确认**。

**启动前必须逐项复述并确认**：
1. **匹配阈值**：默认 **60 分**（复用功能 B 评分模型），用户可调整
2. **确认模式**：默认**逐条确认**（发现候选 → 列出岗位+评分+理由 → 用户批准 → 投递）；免确认直投需用户明确语句开启
3. **过滤条件**：城市/区域、薪资底线、年限/学历/公司规模（可选，对应 BOSS 搜索筛选参数）、方向关键词、**黑名单关键词**（命中岗位标题/公司名即跳过）
4. **轮询配置**：职位发现间隔（下限 60 秒，**默认 120 秒**，可调但不得低于 60 秒、建议保持 120 秒，加随机抖动 ±30%）；22:00-8:00 暂停
5. **招呼语**：准备 **≥3 条随机选**（避免机械重复）；用户未提供时，基于简历真实内容生成草稿供确认（禁止夸大）

## Step 1：初始化评分器

- 有简历 → 按 resume-review.md Step 1 解析（存在 `career_assets.md` 时一并读入作为素材）
- 有偏好 → 过滤条件 + 权重（`profile.yaml` 的 `scoring_weights` 优先；首次使用按 profile-and-assets.md 引导：从简历抽 8~15 个 skills 给用户复查确认）
- **技能命中必须逐项验证**：以简历原文精确匹配为 exact；近义/推断命中标 near 并列入「待用户确认」；警惕公司名与履历行假阳性（实测：前公司「OPC（郑州）」曾误命中 OPC UA 协议关键词）；未验证项不得计入加分
- 输出评分配置到 `data/apply_config.json`（阈值 / 确认模式 / 过滤条件 / 黑名单 / 招呼语 / 每日上限 / 已投递集合）；首次写入需向用户复述完整配置摘要并确认

## Step 2：定时发现新职位（风控优先）

- **发现渠道优先级**：①Boss"推荐/最新职位"等轻量读接口 ②搜索接口（**不建议高频使用**——stoken 消耗极快，若用搜索做轮询，频率降至 ≥10 分钟/次且计入搜索预算）
- 轮询间隔：下限 **60 秒**，**默认 120 秒** + **随机抖动 ±30%**；22:00-8:00 暂停（HR 不在线，纯耗风控额度）
- 关注**招聘者在线标识**的职位优先（回复率高）
- 新职位去重：与 `data/apply_config.json` / `data/apply_ledger.json` 的已处理集合比对

## Step 3：匹配评分 → 候选池

- 对每个新职位按功能 B 评分模型打分
- **> 阈值**（默认 60）→ 进入候选池；≤ 阈值 → 记录不投
- 候选池按分数排序

## Step 4：确认门（默认开启）

- 逐条展示：`公司 | 岗位 | 薪资 | 评分 | 命中理由 | 留意点` → 用户批准 → 投递
- **免确认模式**（用户明确开启后才生效）：
  - 单会话投递上限 **≤10 条**（防止失控），达到后暂停并汇报
  - 黑名单与区域过滤仍强制生效（免确认不免过滤）
  - 每条投递后仍写入审计日志

## Step 5：执行投递（写操作，最高风控等级）

### 5.1 浏览器自动化 / 接管（写操作推荐，二选一）

**方式 A（推荐，已实测）：patchright 启动持久化 Chrome + 注入 cookie**
- `scripts/pw_common.py` 即此方式：`patchright` `launch_persistent_context(profile_dir, channel="chrome", headless=False, no_viewport=True)` + `add_cookies(来自 boss_cookie.txt)`；
- cookie 来自用户已在浏览器登录导出的 `boss_cookie.txt`（**不在自动化窗口输入账密/验证码**）；每账号独立 profile 目录。

**方式 B：CDP 接管用户已登录浏览器（流程约定，脚本未实现）**
- 用户自己启动 Chrome/Edge（`--remote-debugging-port=9222 --user-data-dir=...`）并手动登录后，skill 通过 CDP 连接；**端口未监听 → 提示用户启动浏览器，不自动 launch**。

**共同约束**
- 不代替用户输入账号/密码/验证码，不绕过登录/验证码；
- **多账号隔离**：每个账号独立 `user-data-dir`/profile，cookie 互不污染；一个账号异常不影响其他账号
- **反检测注意**（auto-resume 实战 + 2026-12-30 实测）：persistent context（非 incognito）+ 真实浏览器默认 UA/viewport（不覆盖、不伪造）；不加暴露自动化的启动参数；不建议 headless（登录必需 + 风控敏感）；**实测原生 Playwright / 普通 CDP 打开 BOSS 页面会被识别并清空为 `about:blank`；patchright 可正常加载、点击与发送**
- **状态机**：`idle → launching → awaiting_login → running → paused / stopped / finished(当日打满) / error`；任何时刻可停
- 页面操作顺序：岗位卡片 → 详情页 → **等 ≥5 秒**（模拟真人浏览）→ 严格按文本「立即沟通」点击 → 发送招呼语 → 返回列表；**已沟通/已投递**（页面标记 + 本地台账）双检查，命中即跳过
- 「立即沟通」写接口已实测验证（见 5.4）；其余写接口（如 `friend/continuechat.json`）**以用户浏览器实际请求为准**，禁止编造端点与参数

### 5.2 幂等台账（强制）

`data/apply_ledger.json`（可用 SQLite 替代）每条记录：`task_id/账号`、`job_key`（encryptJobId 或 job_detail id）、`day`、`greeted_at`、`title`、`company`。

- 同一 `task + job_key + day` 只投一次；每日计数用于上限检查（默认每日上限 10，单会话 ≤10，服从用户配置）
- **服务端限额**：遇到「无法进行沟通 / 明天再来 / 已达上限」等提示 → **立即终止全部任务**，记录日志并通知用户，不再继续后续子任务

### 5.3 写操作风控

- 动作间隔 **≥30 秒**；单会话 ≤10 次；每条投递写入审计日志
- 遇 code=36/37 → **立即终止全部定时任务**，通知用户，已投递结果如实汇报

### 5.4 已验证写接口：立即沟通（friend/add）

> 2026-12-30 实测（patchright + 登录态 cookie）：打开岗位详情页点击「立即沟通」→ 抓包 code=0；按钮变「继续沟通」，会话列表出现该 HR 会话，自动发送默认招呼语（状态：送达）。

- **请求**：`POST https://www.zhipin.com/wapi/zpgeek/friend/add.json?securityId=<岗位 securityId>&jobId=<encryptJobId>&lid=<lid>`（无请求体；参数均在 query）
  - 请求头需带 `cookie`（含 `__zp_stoken__`）、`zp_token`、`user-agent`、`x-requested-with: XMLHttpRequest`、`referer` 为岗位详情页 URL
- **响应** `code=0`：`zpData` 含 `showGreeting`、`greeting`（默认招呼语）、`bossSource`、`securityId`（**新会话的 securityId**）、`encBossId`（招聘者加密 ID）
- **成功判定**：岗位详情按钮「立即沟通」→「继续沟通」；聊天页会话列表出现该 HR 会话并带默认招呼语（[送达]）
- **后续只读调用**（浏览器实测参数）：
  - `GET /wapi/zpchat/geek/getBossData?bossId=<encBossId>&bossSource=0&securityId=<会话securityId>`
  - `GET /wapi/zpchat/geek/historyMsg?bossId=<encBossId>&maxMsgId=0&c=20&page=1&src=0&securityId=<会话securityId>`
  - `POST /wapi/zpchat/session/geekEnter`（form: `jobSource=0&k810=0&securityId=...`，进入会话时页面会自动调用，勿高频）
- **已对话岗位**：按钮显示「继续沟通」，对应端点 `/wapi/zpgeek/friend/continuechat.json`（未单独实测，使用前先抓包确认）
- 注意：该接口会**真实发送招呼语给招聘者**——只能在用户确认（或免确认模式）后调用；仍需遵守间隔/上限/审计/幂等台账
- **参考实现**：`python scripts/pw_apply.py --job-id <encryptJobId>`（默认演练：只检测按钮「立即沟通/继续沟通」不点击；加 `--yes` 才真实点击）；已沟通过（「继续沟通」）自动跳过不重复投递；成功写 `data/apply_audit.md` 与 `data/apply_ledger.json`。依赖 patchright（见 SKILL.md 可移植性）。

## Step 6：审计日志（强制）

每次投递写入 `data/apply_audit.md`：
```markdown
| 时间 | 公司/岗位 | 评分 | 确认方式(用户批准/免确认) | 动作结果 | 开场白摘要 |
```
每轮轮询结束后向用户推送简要汇总（新发现 N 条 / 候选 M 条 / 已投 K 条）；演练模式标注「演练（未投递）」。

## 停止条件

用户指令停止 / 触发风控 / 服务端限额提示 / 会话结束 / 达到单会话或每日投递上限。
