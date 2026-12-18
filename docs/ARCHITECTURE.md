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

1. 读取 `template.html`，定位其中 `<script>` 里的 `const bank = [...]` 数组并整体替换为题目 JSON。
2. 按顺序应用 `PATCHES`（功能补丁）：题型解析、多空填空判分、配图渲染、计算题与综合论述题支持、章节标签、解析 Markdown 渲染、查询增强等。
3. 题库带 `set` 字段时，把 `bank` 改为 `ALL` 并在页面注入范围切换条与初始化 JS（范围键按课程哈希隔离）。
4. `book=True` 时追加答案册 / 错题本 / 六种模式标签 / 主题切换等补丁，并加入 `../index.html` 回首页链接。
5. 构建期公式处理 `prep_math`：`\(...\)` 中的单字符走 `[[gm:x]]` 斜体，其余查 `math_svg.json` 的内联 SVG data URI，查不到则保留源码提示；运行时不加载数学库。
6. 按课程名计算 CRC32 后缀，重写 `localStorage` 键，保证多门课同源下互不覆盖；最后调用 `option_shuffle.apply_option_shuffle()` 注入选项乱序。
7. 输出到 `courses/<ASCII 文件名>.html`，末尾自动调用 `build_index.build()` 重建首页。

## 4. 选项乱序的不变量

- **存储层永远是原卷字母**：作答记录、错题本、抽卷答案按原卷字母保存；判分逻辑不变。
- **渲染层映射**：`optRows(q)` 用 Fisher–Yates 生成排列（同一次页面会话内按题号 + 选项文本缓存，刷新后才换）；`origToShow(q)` 给出「原卷字母 → 展示字母」的双射。
- **解析同步换算**：`remapExplain(q, text)` 把解析中独立的 A—F 选项引用换成展示字母；`OPT_KEEP_RES` 保护 `C++`、`C#`、`B 字节`、`A 类地址`、SQL 字面量 `'A'` 等非选项字母；`OPT_PLAIN_RE` 跳过整题字母都是变量的题目；`OPT_LOCK_RES` 锁定题面本身把 A/B/C/D 当对象名的题目（不参与乱序）。
- **打印还原**：答案册打印触发临时原序，打印结束恢复乱序展示。

## 5. 前端关键实现

- 模式标签：`book`（全题与全题答案）、`practice`（顺序刷题）、`paper`（全卷作答）、`exam`（随机抽卷）、`wrong`（错题本）。
- 判分：单选全等；多选集合全等才判对；判断题统一为 `对 / 错`；填空题宽松文本比对（含多空拆分）；简答 / 计算 / 综合论述为主观自评。
- 渲染：`md()` 处理解析中的表格、围栏代码、行内代码、`[[img:...]]`、`[[gm:...]]`、`[[eqimg:...]]`；`esc()` 统一转义题干与选项。
- 状态：各模式通过 `localStorage` 独立键持久化，首页只读各课已答与错题数量展示进度条。

## 6. 新增一门课

1. 准备符合上述字段的题库 JSON，放到 `builder/banks/`。
2. 在 `builder/build_course_app.py` 的 `if __name__ == '__main__':` 中增加一次 `build(...)` 调用：课程键（也是存储键命名依据）、题库路径、输出文件名（ASCII，位于 `courses/`）。
3. 若同一页混合多套题，传入 `scopes=[(set值, 显示名), ...]` 与 `hint=` 文案；需要答案册时传 `book=True`。
4. 运行 `python builder/build_course_app.py`，再运行 `python tests/smoke_check.py`，并在测试的 `EXPECTED` 中登记新课程题量与名称。

## 7. 数据与解析增强

- 大数据原理 423 题的四段式解析增强源在 `builder/_bd_enrich/ch01…ch12.json`（键为题号，值 `{mem, en, eg, rel}`），由 `builder/bd_enrich_apply.py` 幂等合并进 `banks/bigdata.json`：先剥掉旧的 `**记**` 行与四块标记，再按「记忆点 → 英文 → 例子 → 延伸」追加；实验 78 题（`set=lab`）不参与。
- `builder/_bd_explains/` 保存大数据原理理论题的重写解析源文件，供追溯与再生成使用。
- 测试口径：`tests/smoke_check.py` 以通用标签 `**记忆点**`（兼容 `**记忆点**（口诀）`）统计四段解析覆盖。

## 8. 已知边界

- 状态仅存在浏览器 `localStorage`，没有云同步；作答记录按 `file://` / 域名隔离。
- 解析 Markdown 只实现项目用到的子集，不是完整 CommonMark；公式由构建期预渲染，题库原文仍保留 LaTeX。
- 题库内容仅供学习交流，代码以 MIT 许可发布，二者的授权范围在 `LICENSE` 中分开说明。
