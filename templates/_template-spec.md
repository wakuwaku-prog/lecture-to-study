# 模板库说明（templates/）

本目录是 `lecture-to-study` 的**体例真源**：讲解稿长什么样、多详细、插多少图，都从这里取，不在 SKILL.md 里散写。

## 目录约定

```
templates/
  _template-spec.md              ← 本文件：模板库怎么用、怎么新增
  exemplars/
    <track>-<课次>/               ← 一个 exemplar = 一次已验收的成稿
      profile.json               ← 机器可读阈值（检查器只读这个）
      snippets.md                ← 给人抄的片段库（frontmatter/主线/小节/小测/附录）
      EXPLAINER.template.md      ← 可复制的空骨架（{{…}} 占位）
      NOTES.md                   ← 可选：本 exemplar 的取舍与已知偏离
```

当前 exemplar：`histology-H01`（H01 上皮组织，2026-11-10，46 KB / 603 行 / 24 图 / 32 题）；`cell-biology-L06`（L06 蛋白质分选，2026-10-29，87 KB / 1027 行 / 27 图 / 35 题，9 节 / 15601 汉字；2026-12-13 升到 profile 1.2.x，加 `layout` 版式段（反模式判定，不强制每节块形态））。

## 节内版式（2026-12-13 定稿，cell-biology 系列；profile 的 `layout` 段）

「字数够」不等于「好读」，但「每节都摆表格+流程图+要点」同样不等于好读——那是公式化。定稿原则：**形式由知识类型决定，检查器只抓反模式。**

| 知识类型 | 首选形式 |
|---|---|
| 对比 / 多对象多属性 | 表格 + 1 段读表说明 |
| 时序 / 因果链 / 空间路径 | Mermaid 或编号步骤 + 1 段「哪步易错」 |
| 可枚举的判据 / 易错点 / 检查项 | 要点清单 5–8 条，每条 ≥12 字 |
| 机制「为什么成立」 | 2–3 段短段（≤150 字），段首给结论 |
| 实验 / 读图 | 四栏表或「先读什么→再看什么」 |

| 反模式 | 阈值 | 检查器读数 |
|---|---|---|
| 单段正文过长 | >150 汉字 | `layout.max_paragraph_chars` |
| 整节清单化 | 要点占 ≥65% 汉字且 ≥8 条 | `layout.list_ratio_max` + `list_min_bullets` |
| 长段堆叠 | ≥4 段、每段 >110 字、无表/流程图 | `layout.prose_wall` |
| 节内结构模板化 | 半数以上节套同一个「内容块」小标题（如 `**要点清单**`） | `layout.repeat_label_ratio_max` |
| 全稿密度 | 140–190 汉字/页（>280 提醒啰嗦） | `density.chars_per_page` |

写法：相邻两节换主形式；同一节不要表+流程+要点三样全上；课件图不算结构化块，图注只写「证明哪一步、怎么读」。没有 `layout` 段的旧 profile，检查器对该项输出 `SKIP`（不阻断）。

已知迁移债：L06 自身第 4/10 节、L10 / Week11 / L12 / L11 旧稿按定稿版会得版式 WARN，见 `exemplars/cell-biology-L06/NOTES.md` §8。

## 两种用法，不要混

| 场景 | 用什么 | 产出 |
|---|---|---|
| 新写一讲 | `EXPLAINER.template.md` 填空 + `snippets.md` 抄片段 | 讲解稿 md |
| 改造旧讲次 | 先跑检查器看缺什么，再按 `snippets.md` 补件 | 改进的 md + 前后对照 |

**模板不是复制粘贴的墙纸**：骨架固定，内容必须来自该课教师课件与调研转写；照抄 H01 的措辞、例子、题目都算失败（会被 `check_explainer_form.py` 的 `--dup` 抽查会发现题干重复）。

## 派生关系

```
references/03-explainer.md   ← 规则文字（为什么这样写）
        ↓ 实测一次成稿
templates/exemplars/<课次>/profile.json  ← 数值真源（多少字、几张图、几道题）
        ↓
scripts/check_explainer_form.py          ← 只报警的体检
        ↓
新讲次 md → md2lecture_html.py → 离线 HTML
```

规则文字与数值冲突时，以 **profile.json + 实测成稿** 为准，并同步更新 `03-explainer.md`。

## 新增/替换 exemplar 的流程

1. 选一份「结构完整、教师课件齐全、课堂转写可用、已过人工通读」的成稿。
2. 用 `scripts/measure_explainer.py`（或直接跑检查器 `--emit-profile`）量出：页数、汉字数、图数、题数、时间戳数、各节字/图/题。
3. 复制 `profile.json`：改 `profile_id`、`applies_to`（track / note_type / track_topic_field）、`derived_from`、`measured*` 与阈值（阈值＝实测的合理下沿，不照抄别的学科）。
4. 复制 `snippets.md` 与 `EXPLAINER.template.md`，按该学科特有块调整（组织学＝低倍→高倍读图；细胞生物学＝机制步骤与实验读图）。
5. `NOTES.md` 写明本 exemplar 与规则的已知偏离（例如某节只有 1 题、时间码偏多），供后来人判断「是范例还是待修」。
6. 在 `templates/_template-spec.md` 的「当前 exemplar」里登记，并在 `SKILL.md` 的模板库一节指向它。

## 报警策略（2026-12-01 决定）

- 检查器默认 **warn-only**：输出 `PASS / WARN / SKIP`，退出码 0。
- `--strict` 时 `WARN` 记为失败（退出码 1），只给维护者本地用；接入 CI 前必须先让全部现有讲次清零。
- 任何 `SKIP` 必须写理由（例如「本讲无对应页面」），否则按 `WARN` 处理。

## 阈值怎么定（避免越改越松）

1. 阈值只从**已验收成稿的实测值**推，不从「理想值」推。
2. 下沿取实测分布的 10 分位；上沿取 90 分位，超出只提醒不复位。
3. 每科一张 profile；跨学科借用时保留阈值语义、替换学科项。
4. 阈值改动要写进 `profile.json` 的 `version` 与 `NOTES.md` 的变更记录。
5. 例外：有些字段是**体例规约**而不是实测分位（`layout` 段就是这类）。它必须写清「为什么这么定」和「哪些旧稿会因此报 WARN」，并在合规样本攒到 3 份后复测回填 `measured`——不许把它当成「又一条可以随手放大的下限」。
