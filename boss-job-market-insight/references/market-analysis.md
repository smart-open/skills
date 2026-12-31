# 功能 A：职场市场分析（7 阶段执行手册）

## 阶段 0：凭证与参数确认

- 向用户确认：城市/省市（映射 city 代码，省级需求确认覆盖范围：省代码或拆分主要城市）、职位关键词（主词 + 可选辅助词）、是否需要与往期环比。
- cookie 校验：**以内容为准**——cookie 须包含 `__zp_stoken__`，并建议带 `zp_token` 请求头。来源请求不限（会话级 cookie），但若内容缺失 stoken（如该浏览器会话从未加载过职位列表页）→ 重新按 SKILL.md 步骤引导导出。**调用采集脚本前**，按 SKILL.md「curl → cookie 文件转换」规则将 curl 转存为 3 行格式的 `boss_cookie.txt`。
- 搜索 URL 拼接：中文关键词需 URL 编码；同会话已有本职位数据时复用 `data/`，不重复采集。
- **常用城市代码（BOSS `city` 参数）**：全国 `100010000`、北京 `101010100`、上海 `101020100`、广州 `101280100`、深圳 `101280600`、杭州 `101210100`、天津 `101030100`、武汉 `101200100`、成都 `101270100`、西安 `101110100`、苏州 `101190400`、南京 `101190100`、厦门 `101230200`、合肥 `101220100`、郑州 `101180100`、重庆 `101040100`、长沙 `101250100`、沈阳 `101070100`、大连 `101070200`、济南 `101120100`、青岛 `101120200`、东莞 `101280200`、福州 `101230100`（未列城市以浏览器地址栏 `city=` 参数为准）。

## 阶段 1：岗位列表采集

> 💡 **优先直接调用内置参考实现（双语言等价，按环境二选一，均已实测验证）**：
> ```bash
> # Python ≥3.7（优先）
> python <技能目录>/scripts/collect.py --query <kw> --city <code> --out-dir ./boss_insight_YYYYMMDD/data --cookie-file <cookie文件>
> # Node.js ≥18（无 Python 时）
> node <技能目录>/scripts/collect.js --query <kw> --city <code> --out-dir ./boss_insight_YYYYMMDD/data --cookie-file <cookie文件>
> ```
> 附加参数：`--pages`（翻页数）、`--resume`（断点续采）、`--max-jd`（会话 JD 预算）、`--search-interval/--jd-interval/--keyword-interval`（默认即风控军规值）。**`--out-dir` 可省略**（默认 `./boss_insight_当天日期/data`）。以下协议描述供自行实现或脚本不可用时参考。

- 接口：`GET https://www.zhipin.com/wapi/zpgeek/search/joblist.json?query=<kw>&city=<code>&page=<p>&pageSize=30&scene=1`（Referer 需设为对应搜索页 URL）
- 可选筛选（对齐 BOSS 前端筛选）：URL 可追加 `salary` / `experience` / `degree` / `scale` 参数（取自 BOSS 前端筛选实际值；未验证前不猜测取值）
- 响应解析：`zpData.jobList[]`；**翻页终止条件：`zpData.hasMore` 为 false 或空列表**
- **条目必须完整保留**：`encryptJobId`（去重键）、`securityId` 与 `lid`（阶段 2 JD 补齐的必传参数）、`jobName/salaryDesc/jobExperience/jobDegree/cityName/areaDistrict/businessDistrict/brandName/brandScaleName/brandIndustry/skills/jobLabels/welfareList` 等（实测字段名；不存在 jobRequire/jobArea 字段）
- 携带完整 cookie + 请求头 `zp_token`、`user-agent`、`x-requested-with: XMLHttpRequest`
- 逐页抓取（每页 30，最多 5~6 页），**页间隔 ≥5 秒**，`encryptJobId` 去重 → `data/jobs_list.json`
- `code=37`：登录态失败 → 匿名试一次 → 仍失败则停止搜索，用已有快照继续
- **保护规则：`if jobs:` 才允许写快照文件**

## 阶段 2：JD 全文补齐（目标 100%）

- 接口：`GET https://www.zhipin.com/wapi/zpgeek/job/card.json?securityId=<列表项 securityId>&lid=<列表项 lid>`（两者均需 URL 编码；**securityId 来自列表项，encryptJobId 仅作去重键**）；Referer 设为对应搜索页
- 响应解析：`zpData.jobCard` → 取 `postDescription` + `jobLabels` + `address`
- 通道：登录态慢速（**15 秒/条**）→ 匿名无 cookie（风控后兜底，同样 15 秒/条）→ 停机。**注意：匿名通道的 JD 可能被截断**（实测正文不完整），需要完整 JD 时优先登录态；截断不影响统计类用途，报告中注明覆盖率口径。
- 断点续采：读 `data/jobs_full.json`，已有 `postDescription` 跳过；每 10 条落盘
- 产出 `data/jobs_full.json`，向用户报告覆盖率

## 阶段 3：多维统计 → data/stats.json

| 维度 | 口径 |
|---|---|
| 薪资 | 解析 salaryDesc（如 "20-30K·14薪"）：中位数（区间中值排序取中）、区间分布、各方向中位数 |
| 区域 | cityName / areaDistrict / businessDistrict 映射区县（card.json 的 address 可补充详细位置），"未标注"单独计 |
| 年限/学历/规模/行业 | jobExperience / jobDegree；brandScaleName / brandStageName / brandIndustry 映射规模与行业 |
| 方向标签 | jobName 关键词分类，可多标签，注明口径 |
| 主技术栈 | skills 数组 + jobName 判主语言（互斥口径） |
| 环比（可选） | 与往期数据按 encryptJobId 比对 kept/added/removed/salary_changed，注明分母 |

- **数据清洗（BOSS 反爬乱码）**：标题/公司名可能含自定义字体的 PUA 字符（U+E000–U+F8FF）、方块（U+25A0–U+25FF、U+2580–U+259F、U+2B1B/U+2B1C）及标题末尾薪资乱码段（如 `□□-□□K·□□薪`）——统计前先剔除乱码字符并去掉薪资尾段，否则 company/jobName 频次与展示会被污染（来自 auto-resume 实战清洗规则）。

## 阶段 4：双维度星级 → data/stars.json

```python
def stars_of(freq, imp, N):
    mkt = min(freq * 10 / N, 5.0)         # 市场需求分：出现率×10（每10%计1分，50% 封顶 5 分）
    com = round(0.6 * mkt + 0.4 * imp)    # 综合星级，round 取整（实测校准：82%+imp5→★5、55%+imp2→★4）
    return com
```

技术重点分（imp）评估标准：5=核心硬技能（决定上岗）；3=必备但学习成本低；1=加分项。新领域无先例时按此判据即时评估。

**关键词体系（支持任意职位，两轮归纳法）**：

1. **第一轮·通用词表**：先统计跨职位通用的工程关键词（编程语言：C#/C++/Java/Python/Go/JS…；数据库：MySQL/Redis/SQLServer/MongoDB…；工程素养：多线程/Git/设计模式/单元测试/技术文档…）。
2. **领域词归纳**：从第一轮高频 JD 中提取该职位特有领域词（如上位机→串口/PLC/Modbus/Halcon；前端→Vue/React/小程序；嵌入式→RTOS/驱动/单片机），必要时对 JD 做词频抽取辅助发现。
3. **第二轮·精确统计**：对领域词全集做正式频次统计，进入星级模型。

**无内置基线的领域**：`baseline-keywords.json` 仅含部分领域；其余职位完成本轮采集后，可将实测频次与星级回写为新领域基线（经用户同意），供简历诊断离线复用。

## 阶段 5：图表

- **可依赖技能检查（首次产出前执行一次）**：若会话中有 `fireworks-tech-graph` 技能 → 按其规范生成 SVG 并走其视觉复核流程；缺失 → 尝试按 SKILL.md「可依赖技能」自动安装；仍不可得 → 用下方内建规范降级，交付时注明。
- PNG（matplotlib，若可用）：主技术栈饼图、区域/年限/规模/方向条形图、学历饼图、行业 Top10、薪资中位数、薪资区间、关键词 Top20 分级配色。字体按 SKILL.md 回退链。
- SVG（5 张，纯代码生成）：①开发流程图；②代码分层架构图（技能色块双行标注：`技能名 ★星级` + `市 <次数> (<率%)> · 重 <imp>`）；③关键词 Top14 条形图；④**技术架构全景图**（按开发流程分层：UI层/工程交付层/通信层/控制视觉层/数据集成层/基础支撑层，每个技能色块标注出现率，色深=星级）；⑤**技术关系网**（JD 共现网络：节点大小=出现岗位数、颜色=星级；边粗细/深浅=同一条 JD 同时出现的岗位数，**只保留 Top ~28 强共现边**避免 100 边毛线球；配 Top10 共现组合面板与解读——共现 = 「同一岗位同时要求」的关联强度，用来识别枢纽技能与绑定组合）。
- 共现统计口径：与出现率同口径（JD 正文+skills+jobLabels+jobName），对关键词两两做同文档命中计数；报告解读须基于 Top 共现数据（如「Top10 中 9 条含 C# → C# 为枢纽技能」）。
- 生成后强制校验：ElementTree XML 解析 + 关键数据 grep 抽查（防止数据块残留旧值）。
- SVG 文本（标题/标签/数值）含 `<`、`>`、`&` 时必须 XML 转义（如薪资分桶 `<10K`、`>=40K`），否则 ElementTree 校验失败（实测踩坑）。

## 阶段 6：报告撰写

固定结构：
```
# 📊 <城市>「<职位>」岗位市场分析报告（YYYY-MM-DD 期）
> 口径说明（数据时间/来源/风控限制/JD 覆盖率/星级模型）
⚡ 一页速览（3 条核心结论 + 建议动作，给没时间读全文的用户）
🔄 〇、周环比总览（可选）
📋 一、市场总览
📈 二、多维统计分析（每图配解读，注明口径）
⭐ 三、技术知识点清单（关键词 → 按开发流程星级表 → 分层架构 → 技术架构全景图 → 技术关系网）
🏭 四、业务场景分类（技术栈/硬性要求/薪资带）
🎯 五、求职建议（数据驱动，编号）
```
写作纪律：解读可追溯数据；口径一致；推翻往期结论须显式修正；举例必须来自真实样本。

## 阶段 7：交付

- HTML 美化：会话中有 `frontend-design` 技能时调用其设计规范提升视觉质感；缺失时按 SKILL.md「可依赖技能」自动安装；不可得则用内建基础 CSS（蓝色主题/斑马纹表格/图片防跨页截断）降级。
- md → HTML（图片引用重写为 `file:///` 绝对路径或 base64 内嵌）→ PDF（可选）。
- Edge/Chrome 无头打印：中文输出路径先打印 ASCII 临时名再复制；PowerShell 环境用参数数组展开调用。
- pypdf 校验页数与文本可搜索；**注意：SVG 为矢量图，pypdf 的 `/Image` 位图计数为 0 属正常（≠ 渲染失败）**——对 SVG 改用「PDF 文本抽取包含图表标题关键字」验证真实渲染；PNG 则按嵌入图片数校验。失败回退为交付自包含 HTML。
- 最终向用户报告：报告路径、页数、图数、样本量、口径限制。
