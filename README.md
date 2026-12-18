# 离线刷题站 · Offline Quiz Station

把课程题库打包成**单文件、零依赖、可完全离线运行**的静态刷题网站：**4 门课 · 5 个题库 · 1679 题 · 4 种刷题模式**。原生 HTML / CSS / JavaScript，无框架、无外部资源，双击 `index.html` 即用，也可以直接托管到 GitHub Pages。

> **内容标签**：`大数据专业复习资料` · `大三上复习科目`
>
> 覆盖大数据专业本科大三上学期 4 门课程（计算机网络、大数据原理、数据挖掘与机器学习、数据采集与预处理）的期末复习题库；其中大数据原理拆成「理论考试 345 题」与「实验原理 78 题」两个独立页面。

![首页](docs/screenshots/home-dark.png)

| 顺序刷题：选项乱序 + 四段式解析 | 答案册：浅色主题 + 乱序字母同步 |
| --- | --- |
| ![顺序刷题](docs/screenshots/practice-shuffle-dark.png) | ![答案册](docs/screenshots/explain-light.png) |

## 功能特性

- **四种模式**：全题答案册（搜索、按题型筛选、遮答案自测、打印）、顺序刷题、全卷作答（自动判分）、随机抽卷（按题型配额组卷）。
- **错题本**：刷题与全卷中的错题可一键标记，支持按错题组卷重做与清空。
- **选项乱序**：单选 / 多选题每次打开随机重排选项，答案册、刷题、全卷、抽卷、错题本、解析中的选项字母同步换算；作答记录仍按原卷字母存储，刷新、切开关、切范围不丢记录；答案册打印时自动还原原卷顺序。
- **四段式解析**：答案 / 得分点之外，附「记忆点、英文、例子、延伸」四类增强块，覆盖数据挖掘与机器学习 391 题、大数据原理理论考试 345 题、大数据原理实验原理 78 题、数据采集与预处理 315 题，计算机网络含 4 题，共 1133 题。
- **公式与富文本**：构建期把 `\(...\)` 公式离线渲染成内联 SVG（`math_svg.json`），页面自带轻量 Markdown 渲染（表格、代码块、解析配图、加粗标签），运行时不依赖 MathJax / KaTeX。
- **学习状态**：已答记录、错题本、抽卷进度、顺序刷题位置、当前标签、范围、乱序开关、深浅主题都存 `localStorage`；各题库使用独立键，互不覆盖。刷新后回到上次的标签与题目。
- **键盘操作**：顺序刷题里 `← / →` 切题、`S` 显示或隐藏答案、`W` 标记或取消错题；`/` 聚焦答案册搜索框或跳题输入框，`Enter` 确认，`Esc` 清空搜索或关闭目录弹窗；首页 `/` 聚焦课程过滤。
- **错题本联动**：顺序刷题里标记的错题会写入持久化错题本，与全卷作答、随机抽卷自动收集的错题统一计数，可回到错题本标签查看或组卷重做。
- **体验细节**：深 / 浅主题切换、移动端自适应（紧凑头部、横向滑动标签与范围条）、答案册打印还原原序、键盘焦点样式、`prefers-reduced-motion` 支持、单文件内联全部数据与样式，断网可用。
- **模拟考试**：按范围随机组卷，可选题量（20 / 30 / 50 / 100）与时长（10～60 分钟）；倒计时结束自动交卷，交卷后给出客观题得分、各题型与各章节正确率，错题自动收进错题本；刷新页面可恢复未交的试卷。
- **章节薄弱统计**：全卷作答后按章节统计正确率（单选题 / 多选题 / 判断题），课程页答案册顶部按薄弱程度排序展示，点章节可直接切到该范围去练；首页卡片显示最薄弱的章节。
- **题目纠错**：答案册每题带「报错」按钮，点击打开 GitHub Issue 新建页并预填课程、题号、题干、标准答案（仓库名在 `builder/build_course_app.py` 的 `ISSUE_REPO` 里改）。
- **手机离线 PWA**：`manifest.webmanifest` + `sw.js`，部署到 GitHub Pages（HTTPS）后手机可「添加到主屏幕」，首次访问后缓存全部页面，断网也能用。

## 课程与题量

| 课程 | 题量 | 题型分布 | 范围 / 章节 |
| --- | ---: | --- | --- |
| 计算机网络 | 550 | 单选 219 / 填空 57 / 判断 30 / 计算 96 / 简答 148 | 试卷真题、计算机专业考试卷、背诵册、计算册、真题复制、408 题库 |
| 大数据原理理论考试 | 345 | 单选 133 / 多选 123 / 判断 8 / 填空 56 / 简答 25 | 11 章（概述、Hadoop、HDFS、HBase、NoSQL、云数据库、MapReduce、Hive、Spark、流计算、Flink） |
| 大数据原理实验原理 | 78 | 单选 30 / 填空 30 / 简答 18 | 整门课混合（实验原理） |
| 数据挖掘与机器学习 | 391 | 单选 167 / 多选 63 / 判断 77 / 填空 42 / 简答 38 / 综合论述 4 | 数据挖掘、机器学习、随堂真题 |
| 数据采集与预处理 | 315 | 单选 97 / 多选 51 / 判断 119 / 填空 35 / 简答 13 | 整门课混合 |
| **合计** | **1679** | 单选 646 / 多选 237 / 判断 234 / 填空 220 / 简答 242 / 计算 96 / 综合论述 4 | 20 个可切换范围 |

## 快速开始

无需安装任何依赖，直接打开根目录的 `index.html` 即可（`file://` 可用）。题目、样式、脚本均已内联在各课程页中，不发起网络请求。

## 构建

需要 Python 3.8+，**仅使用标准库**（`json / os / re / zlib`）：

```bash
python builder/build_course_app.py   # 由 banks/*.json 重新生成 courses/*.html 与 index.html
python tests/smoke_check.py          # 标准库产物检查：题量、字段完整性、自包含、关键入口、四段解析
python tests/ui_check.py             # 可选界面回归：需要 Playwright + Chromium
```

- `build_course_app.py` 与 `build_index.py` 只用标准库；产物与构建时间无关（不写日期、排序固定），同一份数据在任何机器重建结果逐字节一致。
- `tests/ui_check.py` 覆盖冒烟检查测不到的行为：快捷键、刷新恢复标签与位置、错题本联动、答案册搜索与高亮、遮答案自测、主题持久化、首页过滤、390px 移动端无横向溢出、控制台零报错。没装 Playwright 时会打印提示并跳过。
- `.github/workflows/ci.yml` 在每次 push / PR 时用 Python 3.12 重建页面、运行冒烟检查，并用 `git diff --exit-code` 确认提交的 `courses/*.html`、`index.html` 与源数据同步；另有一个 `ui-check` 任务安装 Playwright + Chromium 跑界面回归。
- 修改或新增题库：改 `builder/banks/*.json`，在 `builder/build_course_app.py` 末尾的构建清单里登记（题库路径、输出文件名、范围定义），重跑即可。
- 大数据原理的 423 题合并在 `builder/banks/bigdata.json`，构建时用 `pick` 拆成两页：`bigdata-theory.html`（345 题，保留 1—345 题号与 11 章范围条）与 `bigdata-lab.html`（78 题，重编 1—78，去掉合并页用的 `set` / `chapter`）。两页使用独立存储键，进度互不干扰。
- 大数据原理的四段解析增强内容在 `builder/_bd_enrich/ch*.json`，合并脚本为 `python builder/bd_enrich_apply.py`（幂等，可 `--dry` 预演）。
- 首页 `index.html` 由 `builder/build_index.py` 扫描 `courses/*.html` 自动生成，不需要手工维护卡片。

## 部署到 GitHub Pages

1. 推送到 GitHub 仓库（默认分支 `main`）；
2. 仓库 **Settings → Pages → Build and deployment** 选择 **Deploy from a branch**，分支选 `main`、目录选 `/ (root)`；
3. 保存后访问 `https://<你的 GitHub 用户名>.github.io/<仓库名>/`。

仓库根目录已带 `.nojekyll`，跳过 Jekyll 处理，静态文件直接发布。

部署后手机浏览器打开站点菜单「添加到主屏幕」即可离线使用（PWA 需要 HTTPS，GitHub Pages 默认支持）。如果换了仓库名，记得同步改 `builder/build_course_app.py` 里的 `ISSUE_REPO`（题目纠错按钮指向它）。

## 目录结构

```
.
├── index.html                 # 站点首页（课程卡片 / 总题量 / 各课进度 / 薄弱章节）
├── manifest.webmanifest       # PWA 清单
├── sw.js                      # Service Worker（缓存全部页面，断网可用）
├── icons/                     # PWA 图标 192 / 512
├── courses/
│   ├── computer-network.html  # 计算机网络 550 题
│   ├── bigdata-theory.html    # 大数据原理理论考试题库 345 题
│   ├── bigdata-lab.html       # 大数据原理实验原理题库 78 题
│   ├── data-mining-ml.html    # 数据挖掘与机器学习 391 题
│   └── data-collection.html   # 数据采集与预处理 315 题
├── builder/
│   ├── build_course_app.py    # 主生成器：模板 + 题库 + 功能补丁 → 单文件课程页
│   ├── build_index.py         # 扫描课程页，自动生成首页
│   ├── option_shuffle.py      # 选项乱序与字母映射补丁
│   ├── bd_enrich_apply.py     # 大数据原理解析增强合并脚本
│   ├── template.html          # 刷题页模板
│   ├── math_svg.json          # 预渲染公式表（符号 + SVG data URI）
│   ├── banks/                 # 各题库 JSON（统一数据契约；bigdata.json 为 423 题合并源，构建时拆成理论 / 实验两页）
│   └── _bd_enrich/、_bd_explains/   # 大数据原理解析增强与分章解析源数据
├── tests/
│   ├── smoke_check.py        # 零依赖产物检查
│   └── ui_check.py           # Playwright 界面回归（可选）
├── .github/workflows/ci.yml  # 重建 + 冒烟检查 + 产物同步校验
├── docs/
│   ├── ARCHITECTURE.md        # 架构、数据格式与扩展说明
│   └── screenshots/           # README 截图
├── LICENSE                    # MIT（仅代码；题库内容见下）
├── .gitignore
└── .nojekyll
```

## 工程亮点

- **构建期静态生成**：Python 脚本读取统一格式的题库 JSON，套用模板与功能补丁，批量产出 5 个自包含 HTML；题库数据与页面实现分离，重跑几秒完成，产物可复现。
- **乱序不破坏判分**：用置换映射把「原卷字母 → 展示字母」放在渲染层，存储层永远是原卷字母；解析里的选项引用通过 `remapExplain` 同步换算，并对 `C++`、`S/A`、SQL 字面量 `'A'`、C 语言等非选项字母做保护。
- **解析渲染不引第三方库**：页面内置轻量 Markdown / 公式占位符渲染器，解析中的 GFM 表格、代码块、配图与内联 SVG 公式离线可读。
- **数据质量校验**：`tests/smoke_check.py` 校验 1679 题题量、题干 / 答案 / 解析完整度、页面零外链、五种模式入口与首页互链；`tests/ui_check.py` 用 Playwright 做交互与移动端回归；CI 在每次推送时强制页面产物与源数据同步。

## 说明与限制

- 作答记录存在浏览器本地 `localStorage`，换浏览器、清缓存或使用隐私模式会丢失；站点没有后端与账号体系。
- 题库内容整理自课程习题、复习资料与公开题库，仅供学习交流使用，不构成商业授权；如涉及版权问题请联系删除。代码部分采用 MIT 许可（见 `LICENSE`）。

## 扩展与二次开发

数据格式、构建流程、乱序算法约束、新增课程步骤见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。
