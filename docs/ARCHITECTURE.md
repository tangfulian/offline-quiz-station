# 架构与扩展说明

## 1. 总体结构

站点是纯静态的：运行时没有后端、没有外部 CDN、没有第三方 JS 库。每个课程页是一个自包含 HTML（内联 CSS、JS 与完整题库数组），首页由脚本扫描课程页生成。

```text
builder/banks/*.json
        │  build_course_app.py（读模板、题库 JSON、公式表）
        ▼
courses/*.html          （自包含课程页：题库 + 渲染/判分/乱序逻辑）
        │  build_index.py（扫描 h1、题量、题型、set、存储键）
        ▼
index.html              （课程卡片、总题量、各课已答/错题进度）
```

构建只需要 Python 标准库；生成的页面双击即可运行，也可直接托管到 GitHub Pages。

## 2. 题库数据格式

`builder/banks/*.json` 是题目对象数组，核心字段：

| 字段 | 说明 |
| --- | --- |
| `number` | 全局题号（字符串，页面内唯一） |
| `type` | 题型：单选题 / 多选题 / 判断题 / 填空题 / 简答题 / 计算题 / 综合论述题，兼容 `(单选题, 1 分)` 写法 |
| `title` | 题干（构建时可含 `\(...\)` 公式，输出前转成渲染占位符） |
| `options` | 选项数组；选择题为文本选项，可含 `[[img:dataURI]]` 图片选项 |
| `right_answer` | 标准答案：选择题为原卷字母（如 `ACD`），判断题为 `对 / 错`，填空题 / 简答题为文本 |
| `explain` | 解析（Markdown 子集 + 公式占位符）；可含 `**记忆点**` 等增强块 |
| `set` | 范围键（如 `dm / ml / paper`，`ch01…`），一页多套题时用于范围切换 |
| `chapter` | 范围显示名，卡片标题上展示 |
| `orig_no` | 原卷题号（追加合并题时保留原编号） |
| `multi_blank` | 多空填空题标记；少空时转为自评，避免误判 |
| `imgs` | 题干配图（data URI 数组） |
| `math` | 题干原文含公式但无法完整还原时的提示标记 |
| `src` | 题源说明 |

## 3. 生成器 `build_course_app.py`

1. 读取 `template.html`，定位其中 `<script>` 里的 `const bank = [...]` 数组并整体替换为题目 JSON；JSON 用紧凑序列化（无缩进换行），比缩进格式少 3%—8% 体积，`JSONDecoder.raw_decode` 解析不受影响。
2. 按顺序应用 `PATCHES`（功能补丁）：题型解析、多空填空判分、配图渲染、计算题与综合论述题支持、章节标签、解析 Markdown 渲染等。
3. 题库带 `set` 字段时，把 `bank` 改为 `ALL` 并在页面注入范围切换条与初始化 JS（范围键按课程哈希隔离）。
4. `book=True` 时追加答案册 / 错题本 / 五种模式标签 / 主题切换等补丁，并加入 `../index.html` 回首页链接。
5. 构建期公式处理 `prep_math`：`\(...\)` 中的单字符走 `[[gm:x]]` 斜体，其余查 `math_svg.json` 的内联 SVG data URI，查不到则保留源码提示；运行时不加载数学库。
6. 按课程名计算 CRC32 后缀，重写 `localStorage` 键，保证多门课同源下互不覆盖；写入 `<title>`、`meta keywords` 与 `meta description`（均带内容标签「大数据专业复习资料 / 大三上复习科目」）；最后调用 `option_shuffle.apply_option_shuffle()` 注入选项乱序。
7. 同一份合并题库可拆成多页：`build()` 支持 `pick`（筛选子集）、`renumber`（按页面从 1 重新编号）、`strip_fields`（去掉合并页范围用的字段）。大数据原理的 `banks/bigdata.json`（423 题）即由此生成 `bigdata-theory.html`（`set != 'lab'`，345 题，保留 11 章范围条）与 `bigdata-lab.html`（`set == 'lab'`，重编 1—78，去掉 `set` / `chapter`）。两页传入不同的课程键，因此 `localStorage` 键也彼此隔离。
8. 输出到 `courses/<ASCII 文件名>.html`，末尾自动调用 `build_index.build()` 重建首页。首页卡片按题量降序、显示文件体积而不是构建日期，因此产物与平台、时区、构建时间无关，可由 CI 用 `git diff --exit-code` 校验同步。

## 4. 选项乱序的不变量

- **存储层永远是原卷字母**：作答记录、错题本、抽卷答案按原卷字母保存；判分逻辑不变。
- **渲染层映射**：`optRows(q)` 用 Fisher–Yates 生成排列（同一次页面会话内按题号 + 选项文本缓存，刷新后才换）；`origToShow(q)` 给出「原卷字母 → 展示字母」的双射。
- **解析同步换算**：`remapExplain(q, text)` 把解析中独立的 A—F 选项引用换成展示字母；`OPT_KEEP_RES` 保护 `C++`、`C#`、`B 字节`、`A 类地址`、SQL 字面量 `'A'`、`C 语言 / 比 C 慢` 等非选项字母；`OPT_PLAIN_RE` 跳过整题字母都是变量的题目；`OPT_LOCK_RES` 锁定题面本身把 A/B/C/D 当对象名的题目（不参与乱序）。
- **增强解析的写法边界**：大数据原理的 `_bd_enrich` 四块文字刻意不写独立选项字母（CAP 定理写中文全称、进程写甲乙丙），所以乱序前后整行不变；数据挖掘与机器学习的既有增强解析会引用选项字母（如「D 错」「B 说反了」），由 `remapExplain` 正常换算。
- **打印还原**：答案册打印触发临时原序，打印结束恢复乱序展示。

## 5. 前端关键实现

- 模式标签：`book`（全题与全题答案）、`practice`（顺序刷题）、`paper`（全卷作答）、`exam`（随机抽卷）、`wrong`（错题本）。
- 标签与位置记忆：`switchTab` 把当前标签写入 `soilscope_tab_v1_<课程CRC>`；顺序刷题每次渲染把题号写入 `soilscope_practice_v1_<课程CRC>`，刷新或切回时按题号恢复（当前范围找不到该题则回第一题）。
- 键盘快捷键：顺序刷题内 `← / →` 切题、`S` 切换答案与解析、`W` 切换错题标记；`/` 按当前标签聚焦答案册搜索框或跳题输入框；`Enter` 确认跳转或立即搜索；`Esc` 清空搜索或关闭目录弹窗。输入框、文本域获得焦点时不触发单键快捷键。
- 错题本：顺序刷题的「标记错题」直接调用 `addWrong / removeWrong` 写入 `soilscope_wrongbook_v1_<课程CRC>`，与全卷作答、随机抽卷共用同一份数据与计数；旧版只在内存 Set 里标记、刷新即丢的问题已消除。
- 判分：单选全等；多选集合全等才判对；判断题统一为 `对 / 错`；填空题宽松文本比对（含多空拆分）；简答 / 计算 / 综合论述为主观自评。
- 渲染：`md()` 处理解析中的表格、围栏代码、行内代码、`[[img:...]]`、`[[gm:...]]`、`[[eqimg:...]]`；`esc()` 统一转义题干与选项。答案册搜索 120ms 防抖后再全量重建，回车立即执行、Esc 清空。
- 可访问性与移动端：所有交互控件有 `:focus-visible` 轮廓；目录弹窗带 `role="dialog" aria-modal="true"` 并支持点遮罩关闭；`prefers-reduced-motion` 关闭过渡；600px 以下隐藏冗长提示、题量说明限两行、标签与范围条单行横滑，390px 宽度下无页面级横向滚动。
- 状态：各模式通过 `localStorage` 独立键持久化，首页只读各题库已答与错题数量展示进度条。

## 5.1 功能扩展（模拟考试 / 薄弱统计 / 纠错 / PWA）

- 扩展代码集中在 `builder/build_course_app.py` 的 `FEATURE_PATCHES`、`FEATURE_JS`、`FEATURE_CSS`，在 `book=True` 时注入每个课程页；新页面同样自动带上。
- **模拟考试**：独立的 `mock` 标签，按当前选择的范围随机抽题（可按题量 / 时长配置），倒计时存绝对截止时间 `end`（刷新可恢复），超时自动调用 `gradeMock(true)`；交卷后按题型与 `set` 章节统计正确率，错题走现有 `wrongBook`。
- **章节薄弱统计**：`computeStats()` 基于 `paperAns` 与 `judgeValue()` 计算每个 `set` 的客观题正确 / 错误数，写入 `soilscope_stats_v1_<crc>` 并渲染答案册顶部的 `#weakBox`（按正确率升序，点章节调用 `setScope`）；首页 `build_index.py` 读取该摘要显示最薄弱章节。
- **题目纠错**：答案册每题 `.ab-report-btn` 调用 `openReport(q)`，打开 `https://github.com/<ISSUE_REPO>/issues/new` 并预填标题与正文；仓库名在 `ISSUE_REPO` 常量修改。
- **PWA**：`manifest.webmanifest`、`sw.js`、`icons/` 位于仓库根；页面注入 `manifest` 链接并在 http/https 下注册 `../sw.js`（首页为 `./sw.js`）。Service Worker 采用网络优先 + 缓存回退，首次访问后离线可打开五个课程页与首页；`file://` 下不注册，不影响单文件离线用法。

## 6. 新增一门课

1. 准备符合上述字段的题库 JSON，放到 `builder/banks/`。
2. 在 `builder/build_course_app.py` 的 `if __name__ == '__main__':` 中增加一次 `build(...)` 调用：课程键（也是存储键命名依据）、题库路径、输出文件名（ASCII，位于 `courses/`）。
3. 若同一页混合多套题，传入 `scopes=[(set值, 显示名), ...]` 与 `hint=` 文案；需要答案册时传 `book=True`。
4. 运行 `python builder/build_course_app.py`，再运行 `python tests/smoke_check.py`，并在测试的 `EXPECTED` 中登记新课程题量与名称。

## 7. 数据与解析增强

- 大数据原理 423 题的四段式解析增强源在 `builder/_bd_enrich/ch01…ch12.json`（键为题号，值 `{mem, en, eg, rel}`），由 `builder/bd_enrich_apply.py` 幂等合并进 `banks/bigdata.json`：先剥掉旧的 `**记**` 行与四块标记，再按「记忆点 → 英文 → 例子 → 延伸」追加；实验 78 题（`set=lab`）不参与（其四块解析来自原实验题库）。构建时理论 345 题与实验 78 题分别被 `pick` 拆到 `bigdata-theory.html` / `bigdata-lab.html`，实验题重编为 1—78。
- `builder/_bd_explains/` 保存大数据原理理论题的重写解析源文件，供追溯与再生成使用。
- 测试口径：`tests/smoke_check.py` 以通用标签 `**记忆点**`（兼容 `**记忆点**（口诀）`）统计四段解析覆盖。

## 8. 测试与持续集成

- `tests/smoke_check.py`（标准库）：题量、字段完整、页面自包含（无外链脚本 / 样式 / 图片）、五种模式入口与模拟考试 / 纠错 / 薄弱统计标记、回首页链接、`meta description` / `keywords` 与内容标签、答案册搜索与键盘提示标记、四段增强解析覆盖、PWA 文件与 manifest 检查。
- `tests/ui_check.py`（可选，Playwright + Chromium）：五页加载零报错、增强标签唯一且乱序换算不丢标签、大数据原理两页增强行换算前后不变、顺序刷题快捷键与刷新恢复、错题本联动、答案册搜索防抖与标黄、遮答案自测、主题持久化、首页 `/` 过滤、模拟考试交卷报告、题目纠错链接、章节薄弱统计、390px 无横向溢出。
- `.github/workflows/ci.yml`：`build-and-check` 任务 checkout → Python 3.12 → `builder/build_course_app.py` → `tests/smoke_check.py` → `git diff --exit-code`；`ui-check` 任务安装 Playwright + Chromium 后运行 `tests/ui_check.py`。最后一步要求提交的生成页与题库 / 模板同步；改了源数据忘了重建，CI 会直接失败。

`localStorage` 键（`<crc>` 为课程名 CRC32，防止同源下多门课互相覆盖）：

| 键 | 内容 |
| --- | --- |
| `soilscope_paper_answers_v2_<crc>` | 全卷作答（题号 → 原卷字母或文本） |
| `soilscope_wrongbook_v1_<crc>` | 错题本（题号 → 上次作答） |
| `soilscope_exam_v1_<crc>` | 随机抽卷题目、作答与是否已交卷 |
| `soilscope_practice_v1_<crc>` | 顺序刷题上次停留的题号 |
| `soilscope_tab_v1_<crc>` | 上次激活的标签 |
| `soilscope_mock_v1_<crc>` | 模拟考试题目、作答、倒计时结束时间与交卷报告 |
| `soilscope_stats_v1_<crc>` | 各章节/范围的客观题正确率摘要（首页读它显示薄弱章节） |
| `bank_scope_v1_<crc>` | 上次选择的刷题范围 |
| `opt_shuffle_v2` / `theme_v1` | 选项乱序开关 / 明暗主题（全局共用） |

## 9. 已知边界

- 状态仅存在浏览器 `localStorage`，没有云同步；作答记录按 `file://` / 域名隔离。
- 解析 Markdown 只实现项目用到的子集，不是完整 CommonMark；公式由构建期预渲染，题库原文仍保留 LaTeX。
- 题库内容仅供学习交流，代码以 MIT 许可发布，二者的授权范围在 `LICENSE` 中分开说明。
