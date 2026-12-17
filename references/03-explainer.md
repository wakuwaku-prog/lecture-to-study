# 03 · 讲解层（L3）：md 真源 + 单文件 HTML 派生

> 上游是 L2 笔记与画像；下游是 L4 考题与 L5 质量门。流水线第 ⑦ 步，见 [`00-pipeline.md`](00-pipeline.md)。
> 脚本：[`../scripts/build_explainer_html.py`](../scripts/build_explainer_html.py) · 模板：[`../templates/explainer.html`](../templates/explainer.html)
>
> **本文件是讲解层的写作指南与 DOM 契约定义**（SKILL.md 已指回此处）。`docs/PLAN.md` §6.2/§6.3 保留设计理由与演进史。
> HTML 契约变更顺序：**先改本文件 → 再改模板 → 最后改脚本**。有意偏离见 §7。

## 0. 一条铁律

**md 是唯一真源。** 对话讲解（`dsh-ui` 卷子）与单文件 HTML 都只是它的呈现形态，**内容不得漂移**：
HTML 里的正文必须能在 md/对话原文里找到出处，不允许「HTML 版顺手补一段没核实的话」。

### 0.1 尺度：写作指南，不是合同清单

讲解稿是**写给人读的一篇文章**，不是一张逐格填写的检查表。本文件以前把这些写成带数字的「必须」，
结果是稿子在分数上全绿、人读起来像填表。现在的分工是：

| 文档 / 脚本 | 管什么 | 不管什么 |
|---|---|---|
| 本文件 §0–§1 | **写作指南**：好讲稿的原则、常见坏法、改写例子 | 不设阈值、不判分 |
| `../templates/exemplars/…` | **格式范例**：轨道骨架、可抄片段、放大了的图注对照 | 不是数值真源 |
| `scripts/check_explainer_coverage.py` | **结构合同**：可机检的少数事实（元数据、标题、节、图注来源、题目答案与来源、附录存在；**页图覆盖率 ≥70%**）；页覆盖（正文引用页码）只作报告 | 不检查字/页、段长、句式、开头词、术语括号、每节题数 |
| `scripts/prose_review.py` | **审稿提示**：把可疑处（导语与图后段重合、读图段偏短或没有判断、模板句高频、长段）列出来，**永远 exit 0，无分数** | 不是检查器，不做判定 |

「一类内容出现过」可以被机检查；「它讲得好不好」只能由人读。阈值若有用，也只在一处：
防退化的**建议量级**（见 §1.8），而不是合格线。

### 0.2 先看范文

写之前先看一眼同轨道的成稿与片段，体会**口气、密度、图文关系**，比读规则有用：

| 轨道 | exemplar（先读这四件） |
|---|---|
| 细胞生物学 L## | [`../templates/exemplars/cell-biology-L06/`](../templates/exemplars/cell-biology-L06/NOTES.md)：`EXPLAINER.template.md` 骨架、`snippets.md` 可抄片段与图注对照、`NOTES.md` 修订记录、`profile.json` 轨道卡 |
| 组织学 H## | [`../templates/exemplars/histology-H01/`](../templates/exemplars/histology-H01/)：同上四件 |

---

## 1. 讲解稿怎么写：原则（不是槽位）

**讲解稿不是课件的文字版，是一篇带读者走完一次推理的讲稿。** 合格的讲解让读者合上稿子能做三件事：
复述机制、读懂一张没见过的证据图、预测新情境下的结果。

### 1.1 先立问题，再给论证

读者要的不是「这一节讲了什么」，而是「这一节在解决哪个问题」。开头一段就给这一节的真问题：
前一节留下的矛盾、一张反常的图、一个反例、一个尺度换算、两个解释的分歧、实验读数的怪处。
然后像说话一样推进：因为……所以……再看……反过来……；一段只推一步。
**不要**写成「先讲概念→再讲分类→再讲特点」的结构化清单——那样的稿子可以全对，但没人能一晚上读完。

- 坏法：「第二节介绍 GPCR。GPCR 是七次跨膜受体，由 G 蛋白介导信号……」
- 好法：「同一条肾上腺素，为什么在血管里让平滑肌收缩、在肝脏里却让糖原分解？
  差别不在配体，而在受体接上的那根 G 蛋白。这一节要判定的是：一种配体如何产生两种相反的效应。」

### 1.2 结论先行，解释在后

每一节都在开头交代「这一节要判定什么、不判定会卡在哪一步」。这是允许的，甚至是推荐的。
**但是**：开头给了结论之后，图后的段落就不要再把同一句话重讲一遍。
读图段应该给出**读者自己看这张图能验证的东西**：从哪一部分开始看、标尺/对照/坐标轴怎么读、
读数说明了什么、支持哪条结论、哪里读不出来。

这也是「重复讲解」最常见的来源：开头的导语和图后段是同一句话的两次复述。
两者的分工是：**导语给问题和「看完你应该能回答什么」；图后段给这张图自己说出的证据与推论。**
自查办法：把图后第一段单独抽出来读，如果离开图也能成立、且与导语说的是同一件事，就该改写或删掉。

### 1.3 图要被讲，不是被配

**每张图的功能是「作为一个证据被读」，不是「一张好看的插图」。** 图的引入段（为什么看它）→ 图 → 图注 →
读图段。读图段至少回答两件事：**先读哪里**（部位、坐标轴、对照列、标尺、箭头方向），**读出了什么**
（支持这一段的哪条结论、或者排除了哪种解释）。图后没有正文，等于把图贴在文里不管。

「只描述图面、没有提知识点」是最常见的坏法：读图段说「图中左侧是蓝色箭头，右侧是红色箭头」，
可读完还是不知道这张图想证明什么。判断标准很简单：**把图注和颜色描述拿掉之后，读图段剩下的那句话
是否包含一个知识判断（原因、结果、判据、限制）？** 没有就是只描述图面。

- 坏法：「图中展示了细胞呼吸的各个阶段。左侧是糖酵解，中间是柠檬酸循环，右侧是电子传递链。」
- 好法：「看这张图先找碳的去向：葡萄糖的 6 个碳在阶段 II 全部变成 CO₂ 出线，所以阶段 III 里只有
  电子在走、没有碳的进入。还原当量的位置说明，能量不是一次性释放，而是被拆成两份载体……」

### 1.4 让术语自己出现，不把词表抄进正文

专业词第一次出现时带上英文，例如「线粒体（mitochondrion）」「类囊体（thylakoid）」，
给只读中文的读者一个能对上原课件与论文的锚点。**只在第一次出现时给一次**，后面的重复括号是噪音。
一个术语表放在开头是好的索引；但它不替代正文里的解释——机制里出现的每个词，正文该解释就解释。

### 1.5 证据、边界与你的推断，写成三种不同的句子

课件事实写成「课件原文」「课件页面」「按转写核对」；自己作出的推断要显式以推断的口吻写；
不确定的地方保留「待核实」并说明卡在哪。**不要**用确定的语气写一个其实是推断的句子，
也不要把「课件没提」悄悄补成「课件认为」。课堂上讲过的实验，要写出问题、自变量、对照、读数、
结论，以及它**排除了什么解释**——只写「做了某某实验证明某某」不算讲实验。

### 1.6 允许替代解释，把「为什么不是另一个」讲出来

好的科学讲解不给唯一答案，而是给判据。比如「这一现象与 A、B 两套机制都相容，区分它们是：
A 预测加抑制剂后读数不变，B 预测下降。课件只给了前者。」读者学到的不是一个结论，是**判别方法**。

### 1.7 题目依附在讲过的位置

每节讲完，用 2–4 道（视内容）选择题/判断题收口，题考的是这一节讲过的推理，而不是死记术语。
综合卷放在全文之后，混合各节，模拟考卷的题法。**题不重讲正文，正文里也不预抄答案。**
题量按知识密度定：内容少的节可以只有 1–2 题；不要为了凑题把同一知识点翻来覆去地问。

### 1.8 建议量级（参考，不是合格线）

下面是成稿的常见量级，用于**防退化**（比如整节没有图，或读图段只有一句话），不是逐项打分的指标。
内容决定篇幅；某节内容确实多，写长了不是错误。

| 项 | 常见量级 | 说明 |
|---|---|---|
| 全讲篇幅 | 常见约 150–300 汉字/页 | 像素类课（L10 信号转导）会显著更高，不为对齐数字删内容 |
| 编号节 | 8–20 节（视课件页数与逻辑分块） | 每节由一组连贯的图/问题自然收束 |
| 图 | **课件页图覆盖 ≥70%**（默认阈值；见 §1.13），每图配图注与读图段 | 黑帧/空白/占位页写进 `excluded_pages`，其余页都要有图 |
| 读图段 | 一两个句子到一小段，含定位与判断 | 只有「图中有…」而不说它支持什么判断时，考虑补一句 |
| 段落 | 常见 30–150 汉字 | 超 150 可拆可不拆；连写 300+ 时可考虑拆 |
| 题目 | 随堂每节 1–5 题 + 综合卷 12–14 题 | 英文作答训练可选 |

### 1.9 章节骨架（常见形态，不是硬性模板）

- 开头：`> [!abstract] 怎么用这份讲解稿`（含 `> [!abstract] 证据口径` 卡）→ 术语表 → `## 本讲在考卷上的位置`
  （一张考核定位表 + `> [!important] 一句话记住本讲` + `> [!warning] 本讲的课件缺口与证据边界`）
- 主体：按逻辑分块的 `## 一、…（p1–p9）` 形式编号节（若有页码）或任意描述性标题
- 每节尾：`> [!important] 本段必须记住`（要点）+ `### 随堂小测：N 题`
- 结尾：`## 中文总结` → `## 综合自测卷` → `## 英文作答训练（Short-answer drills）`（可选）→
  `## 英中术语对照（Term glossary）` → `## 速查表` → 可选 `## 课堂回放补充` / `## 实验与证据` →
  `## 待核实`（可无）→ `## 相关链接`

**形式可以变**：标题怎么写、有几节、小节怎么分，按学科与内容决定。`###` 小节标题写清「讲什么对象、
什么角度」（如 `### 一套装置，两种区室（p5）`），避免「补充/其他/说明/小结/拓展/备注」这类空名。

### 1.10 md 技术规则（少数真的影响渲染的）

- 图片统一写 `![[相对库根的路径|宽度]]`（如 `![[01 细胞生物学/L08 能量转换/资料/页图/p21.jpg|760]]`），
  **不写本机绝对路径**。图注紧跟图片空行后，写 `*p21 — 说明（S63）*`，带来源编号 `S##`。
- frontmatter 开头，字段含 `note_type: explainer`、`course_code`、`lecture`、`status`、`source`、`date`、`tags`；
  其余字段照同轨道 exemplar。
- 表格前后各空一行；Mermaid 代码块用 ```` ```mermaid ````；公式用 `$…$`。
- 不要在正文里写回放时间码（`12:34`）——时间码属于临时记录和 `V##` 页；课件页码 `p21` 可以保留。
- 题目编号用 `**1.** 题干`，选项 `- (A) …`，答案块 `> [!success]- 答案与解析` 内写 `**答案 A。**` 加
  `来源：S63 pNN`。英文作答训练用 `> [!tip] 参考要点（作答后再看）`，不要求 `来源：`。

### 1.11 常见的坏法（改写对照）

| 坏法 | 症状 | 怎么改 |
|---|---|---|
| 导语与图后段同构 | 同一结论先说一遍、看图后再说一遍 | 导语换成「看这张图要判定什么」，图后段只写图自己的读数与推论 |
| 只描述图面 | 读图段全是颜色/位置/标签，没有判断 | 每段末尾加一句「所以/这意味着/读不出来的部分」，把证据连回机制 |
| 模板段首复用 | 每张图后面都是「图中最显眼的是一条…」 | 给每张图选不同的入口：标尺、对照、异常读数、数量级、先判断再回读、常见误读 |
| 结构化清单 | 全篇「概念→分类→特点→意义」四段式 | 改成由问题推进的段落，让下一段的开头来自上一段留下的问题 |
| 只讲结论不讲证据 | 「凋亡由 Caspase 介导」 | 补上实验：读出条带、对照、加抑制剂后的变化、排除了什么 |
| 零散的待核实 | 不确定处被写成确定句 | 改成「课件未说明…（待核实）」，或标出证据只到哪一步 |

### 1.12 写完之后，用人眼过一遍

运行检查器只回答少数客观问题，写完仍须人读：

1. 每一节第一节是**问题**还是概念清单？
2. 每张图后那一段，能不能读出「先看哪里、读出什么、支持什么」？
3. 有没有哪里其实是同一结论讲了两遍（尤其是导语与读图段之间）？
4. 有没有读图段只描述图面、抽掉颜色和位置就没内容？
5. 不确定/推断/课件事实三种语气是否分得清？
6. 每个小节标题是否说清对象与角度，而不是「概述/补充」？
7. 题型与考法是否对得上《本讲在考卷上的位置》那张表？
8. 页图覆盖率是否 ≥70%？（看 `check_explainer_coverage.py` 的「页图覆盖」行，缺页会列出）

再把 `scripts/check_explainer_coverage.py` 跑一遍（结构合同）+ `scripts/prose_review.py` 跑一遍（审稿提示）。
两者都不判文风好坏；差异自己看。

### 1.13 页图覆盖（硬约定）

讲解稿里**去重嵌入的课件页图页数 ÷ 课件总页数 ≥ 70%**（默认阈值，对应画像
`explainer.minPageImageCoverage`；可用 `--min-image-coverage` 调整）。课件页图指
`…/资料/页图/pNN.jpg`（png/webp 同样识别）。

- **分母**：优先取同目录 `P## — 课件总览` 页表的页数；没有时依次用 frontmatter
  `source_pages` / `page_total`，再没有就取 `资料/页图/` 的页图文件数。
- **分子**：正文 `![[…/资料/页图/pNN.jpg|…]]` 去重后的页数（每页一张，不重复计）。
  同一页出现两次不增加覆盖率。
- **可排除页**：全黑帧、空白页、视频封面/占位页等没有教学内容的页，写进 frontmatter：
  `excluded_pages: [12, 31]`（或 `excluded_pages: 12, 31`）。排除页从分母扣除，
  其余页仍须嵌入。不要用排除名单把普通内容页删掉。
- **先做页图计划再写正文**：按节列出要嵌的页图与每张要讲的读图点，嵌够 ≥70% 页再动笔；
  不要让正文先写完再补图，那样通常只补「关键图」那十几张。
- `scripts/check_explainer_coverage.py` 的「页图覆盖」行在不足时判 **FAIL**（计入 ERROR、`RESULT: FAIL`），
  报告会列出缺的页号；`--strict` 时退出码 1；`scripts/check_all.py` 的 `explainer-form` 行会显示这个 FAIL。
- 这是唯一由数字封死的图画约定；其余文风、段落、句式仍按 §1 的建议量级，不设阈值。

---

## 2. 单文件 HTML：什么时候派生

**按需派生，不默认派生。** 画像 `explainer.mode` 是总闸：

| mode | 行为 |
|---|---|
| `none` / `markdown-only` | **不派生**。脚本直接退出码 4；要强行构建必须显式 `--force`（源片段里的 `<!--MODE:-->` **顶不掉**画像的总闸） |
| `single-file-html` | 课次讲解单文件 |
| `chapter-html` | 章级单文件（额外支持徽章 / 综合卷 / 速查卡） |

产物落画像 `explainer.outDir`。体积上限 `explainer.maxBytes`（默认 4 MB），图片长边 `imageMaxEdgePx`（默认 1600），
默认图宽取自 `imageWidthAttr`（如 `max-width:min(720px,100%)` → 720）。

---

## 3. `build_explainer_html.py` 真实 CLI

```bash
python "$SKILL/scripts/build_explainer_html.py" \
  --src "<src.html>" --out "<out.html>" --vault "<知识库根>" \
  [--profile "<vault-profile.json>"] [--template "<explainer.html>"] \
  [--mode single-file-html|chapter-html] \
  [--max-edge 1600] [--quality 82] [--width 720] \
  [--assets-list "<清单.txt>"] [--force] [--no-check] [--dry-run]
```

| 参数 | 说明 |
|---|---|
| `--src` | **必填**。源片段 html（含 `{{IMG:…}}` 标记） |
| `--out` | 输出 html；省略时用画像 `explainer.outDir` + `TITLE` |
| `--vault` | 相对图片路径的基准；省略时依次取「画像所在库 → `--src` 所在目录」 |
| `--profile` | 画像；省略时自动找 `<vault>/_scripts/vault-profile.json` |
| `--template` | 省略时用本 skill 的 `templates/explainer.html` |
| `--mode` | 覆盖源片段与画像的 mode（**不覆盖画像的 none/markdown-only 总闸**） |
| `--max-edge` / `--quality` / `--width` | 覆盖画像；`--width` 只是**默认**图宽，标记里的 `w=` 优先 |
| `--assets-dir` | **目录口径**：与 L5 的 `check_html_assets.py --assets DIR` 完全一致（同一份 `assets/` 目录、同一条双向差集规则）。省略时自动探测：`--out` 所在目录有 `assets/` 就用目录口径 |
| `--assets-list` | **声明清单口径**：清单文件（每行一个路径），优先于源片段的 `<!--ASSETS:-->` |
| `--force` | 画像说 `none`/`markdown-only` 时仍构建 |
| `--no-check` | 跳过自检（**不推荐**；交付前必须补跑） |
| `--dry-run` | 只统计不写文件，并打印全部自检结论 |

**退出码**：`0` 成功 · `2` 缺图（stderr 列出全部缺失路径） · `3` 自检未通过（**不写出文件**） ·
`4` 参数/画像不允许 · `5` 环境或模板异常（缺 Pillow、模板占位符个数不对）。

---

## 4. 源片段格式

开头三行元信息注释（必填），随后是正文 HTML；图片用 `{{IMG:相对知识库根的路径|caption|w=720}}`。

```html
<!--TITLE: L06 — 全课讲解 眼动追踪-->
<!--SUBTITLE: Eye Tracking: Active Sampling, Measurement and Inference-->
<!--META: 讲解来源：会话 session-… （2026-10-13）· 正文 66,088 字 · 内嵌 14 张-->
<!--MODE: chapter-html-->                                   ← 可选
<!--CHIPS: 约 3 节课内容|{{NIMG}} 张页图|{{NQ}} 道题-->      ← 可选，仅章级
<!--ASSETS: 09 参考资料/附件/…/PDF p01.jpg|…/PDF p02.jpg--> ← 可选，自检③ 的比对基准
```

- `{{IMG:路径|caption|w=720}}`：`w=` 可省（省了用画像默认值）。**路径不 URL 编码**，含空格与中文直接写。
  构建时按长边等比缩小、base64 内嵌，并**强制**加 `style="max-width:min(Npx,100%)"`。
- caption 会进 `<figcaption>`（原样，可含 HTML）；`alt` 是去掉 `<>"` 的 caption。
- `{{NIMG}}` / `{{NQ}}` / `{{NQUIZ}}`：被换成**真实**张数/题数/题组数（防止徽章数字漂移，见 §8）。
- 正文里残留的 `$…$` / `$$…$$` 会被包成 `<code>`（模板不渲染数学，内容原样保留）。
- **不要**在正文或注释里写出 `{{IMG:` 的字面量（连「说明怎么写标记」都不要）——自检① 是按字面量数的。

### 测验写法

冻结契约（§6.2，课次级与章级小测都用它）：

```html
<div class="quiz" data-groups="q1,q2">
  <div class="q" data-group="q1" data-answer="1">
    <p class="qtext">1. 题干</p>
    <label><input type="radio" name="q1" value="0"> A. …</label>   <!-- ×4 -->
    <p class="expl">解析：…（指回课件页码或原文）</p>
  </div>
  <div class="row"><button class="grade">交卷 · 看结果</button>
    <button class="ghost">重做</button><p class="score"></p></div>
</div>
```

- `data-answer` 必须等于某个选项的 `value`（自检⑥ 会拦）；`name` 在同一题组内一致、**跨题组不得重复**（会串判分）。
- `.qhead` / `.qtitle` / `.qprog` **不要手写**：`grade()` 运行时自建。

章级附加形态（有机化学 `quiz()` 路线，点选项即时判分）：

```html
<div class="quiz" data-group="c1">
  <div class="q" data-a="1">
    <div class="stem"><span class="qno">1</span><span class="stembody">题干</span></div>
    <div class="opts"><button class="opt" type="button"><span class="k">A</span><span>…</span></button> <!-- ×4 --></div>
    <div class="sol"><b>答案 B</b><span class="solsep">·</span>解析…</div>
  </div>
  <div class="quizbar"><button class="reset" data-reset="c1">重做这组题</button>
    <div class="score" data-for="c1">这一组还没开始作答</div></div>
</div>
```

章末综合卷（`#paperScore` + `data-resetpaper`）：

```html
<div class="paperhead"><span class="big" id="paperScore">0 / 20</span>
  <span>点击选项立刻判分</span>
  <button class="reset" type="button" data-resetpaper="1">重做全部</button></div>
<div class="paper"> …一个 20 题的 .quiz（冻结形态）… </div>
```

两套形态**可以同页共存**：模板里两段 JS 的选择器不相交（冻结段只认 `.q[data-group]`，章级段只认 `.q[data-a]`）。

**两套形态对照表（别混用）**

| | 冻结形态（§6.2） | 章级形态（§6.3） |
|---|---|---|
| 题块 | `.q[data-group][data-answer]` | `.q[data-a]` |
| 选项 | `<label><input type="radio" name=组 value=n>` | `<button class="opt"><span class="k">A</span>` |
| 题干 | `<p class="qtext">` | `.stem` > `.qno` + `.stembody` |
| 解析 | `<p class="expl">`，`.q.revealed` 时显示 | `.sol`（含 `<b>答案 X</b>` + `.solsep`），`.q.done` 时显示 |
| 判分时机 | 点 `button.grade` 一次性交卷 | 点选项**即时**判分，且每题只有一次机会 |
| 标记 | `label.ok` / `label.bad`（`.q` 加 `revealed`） | `.opt.ok` / `.opt.bad`（`.q` 加 `done`） |
| 组内计分 | `.score`（`得分：ok / total`） | `.quizbar` > `.score[data-for=组]`（`已答 n/N　答对 k`） |
| 复位 | `button.ghost` | `[data-reset=组]` |
| 适用 | **课次级**小测；也可做章末综合卷的题块 | **章级**每节小测；综合卷的即时判分 |
| 综合卷计分 | `#paperScore` + `[data-resetpaper]`（两种题块都算得出来） | 同左 |

组名约定：`name` / `data-group` **每个题块各自唯一**（同一份题里两个 `.q` 用同一个组名会让两组 radio 互相排斥——自检⑥ 会拦）。

### 每种形态由谁生成（不要互换）

两套形态对应两个构建器，产物互相不可替代：

| 形态 | 唯一合法产出路径 | 说明 |
|---|---|---|
| 章级形态（`.q[data-a]` + `.opt`，Mermaid 图） | 知识库内 `90 工具与模板/讲解构建/md2lecture_html.py` | 直接吃讲解 md：认 `### 小节`、Mermaid 围栏（渲染成 `class="flow"` 行式流程图）、`**N.**` + `- (A)` + `> [!success]- 答案` 题目块；`--embed` 出单文件 base64 |
| 冻结形态（`.q[data-answer]` + radio） | 本 skill 的 `build_explainer_html.py` | 吃**源片段 HTML**（三段注释 + `{{IMG:}}`），不解析 Markdown、**不认 Mermaid**、不认 `.q[data-a]` |

**已知边界（2026-12-10 核实）**：库里 17 份已交付讲解 HTML 全部由 `md2lecture_html.py` 产出。
用 `build_explainer_html.py` 重出这几份会**丢掉 Mermaid 图与现有题目形态**——它至今只适用于
「单文件 + 源片段」路线。要改章级产物的版式，改 `md2lecture_html.py` 与它内联的 CSS/JS，
不要拿本 skill 的模板去套。

### 质量门如何判这两种形态

`scripts/check_html_assets.py`（L5）**逐题自判形态**，同一页里两种题块共存也各自核对：

- `data-a` = **0-based 选项下标**（章级形态），越界报 `quiz.answerRange`；
- `data-answer` = **选项的 `value` 字符串**（冻结形态），不是任何选项的 value 报 `quiz.answerValue`；
- 两种形态都核「解析里写的答案字母」与 data 属性是否一致（`quiz.answerLetterMismatch`）；
  章级形态解析写成 `<b>答案：</b>` 却没有字母 → `quiz.answerLetterMissing`（WARN，不假红）。

`html.imgDeclared` 也只在**页面自己声明了图数**时才核对（`<!--META: … 内嵌 N 张-->` 或用
`--declared-images N`）；没声明时报 INFO 并给出实测 `data:image/` 数，不是通过。

---

## 5. 冻结 DOM 契约（照抄，不要自己发明类名）

本节即**权威清单**（`docs/PLAN.md` §6.2 / §6.3 是设计理由与演进史）。模板已内置，**只用下面这些标签**：

`h2` `h3` `h4` `p` `ul` `ol` `li` `blockquote` `code` `pre` `svg` ·
`table.tbl`（JS 自动包 `.tblwrap`）· `details.acc` · `ol.steps` ·
`div.callout.info|success|warning|error`（+ `p.ct`）· `figure.fig`（+ `figcaption`）· `figure.fig.svgfig` ·
`.key` `.must`（+ `.calt`）· `.map`（+ `.n` `.t` `.d`）· `.hero .chips > span.chip` · `.paperhead` `.paper`

| 用途 | 标记（已冻结） |
|---|---|
| 阅读进度 | `#progress`（宽度 = 滚动百分比） |
| 顶栏 | `header.topbar` > `.tb-inner` / `.tb-title` / `#tbSub` / `.tb-actions` > `#tocBtn` `#topBtn` |
| 布局 | `.layout` > `aside.toc#toc` + `main#content` |
| 侧栏目录 | `aside.toc{position:sticky;top:64px}`；条目由 JS 从 `main` 内 `h2,h3` **运行时生成**（缺 id 补 `sec-N`），高亮取 `top<=120` 的最后一个 |
| 灯箱 | 只绑 `main figure.fig img` → `#lightbox.show`；点 `#lightbox` 或 `Escape` 关闭（**内联 SVG 不进灯箱**） |
| 暗色 | `:root{--…}` + `@media (prefers-color-scheme:dark)`，只换变量 |
| 打印 | `@media print` 隐藏 `.topbar, aside.toc, #toTop, #progress, .quiz button`，并**展开答案/解析** |
| 内嵌图 | `data:image/jpeg;base64,…`，每张带 `style="max-width:min(Npx,100%)"` |

**已知坑（别照抄错的那个）**：真实产物里 `.quiz` 上的 `data-groups` 属性 **JS 从未使用**，
真正生效的是每个 `.q` 上的 `data-group`。`data-groups` 留着无害，但**不要指望它**。

---

## 6. 自检（默认执行，任一 FAIL → 退出码 3，不写出文件）

| # | 检查 | 通过条件 |
|---|---|---|
| ① | 占位符残留 | `{{IMG:` = 0 且未替换的模板占位 = 0 |
| ② | 内嵌图数 | `src="data:image/` 次数 = 实际内嵌 = 声明图数（同时报 `grep -c "data:image/"` 行数，两者不等说明正文里字面写了 `data:image/`） |
| ③ | assets 双向差集 | **两条口径，构建器都会显式打印用了哪条，不无声降级**：<br>**目录口径**（`--assets-dir`，或自动探测到 `--out` 旁有 `assets/`）——正文引用 vs 目录内图片（递归、只看图片扩展名），与 L5 `check_html_assets.py` 同一规则，能同时抓「引用了但不存在」与「存在但没被引用」；引用落在目录之外会被标成「（不在 assets/ 内）」判 FAIL。<br>**声明清单口径**（`--assets-list` / `<!--ASSETS:-->` / `assets.txt` / `图片清单.txt`）——正文引用 vs 本文声明要内嵌的图（单文件 base64 形态没有 assets 目录，这是唯一选择）。<br>**都没有** → SKIP（行里仍打印真实引用数），正向差集仍要求文件存在 |
| ④ | 窄屏宽度 | 每个内嵌 `<img>` 都带 `max-width:min(Npx,100%)`；行内 `style` 里写死 px = 0 |
| ⑤ | 体积 | ≤ 画像 `maxBytes`（默认 4 MB） |
| ⑥ | 测验 | `data-answer` / `data-a` 都指向真实存在的选项；radio `name` 不跨题组重复 |

附加提醒（**WARN，不判失败**）：选项数 ≠ 4、某题没有解析、章级模式缺 `#hero .chip` / `#paperScore` / `data-resetpaper`。

交付前的等价 grep（与 `10 讲解 HTML/SPEC` 一致）：

```bash
F="10 讲解 HTML/<文件名>.html"
grep -c "{{IMG:" "$F"        # 0
grep -c "data:image/" "$F"   # = 你选的图数
grep -c "⚠️ 缺图" "$F"       # 0
grep -o "{{[A-Z]*}}" "$F"    # 空
```

---

## 7. 与冻结契约的偏差（有意为之，已获 Lead 裁定）

> 本层是 DOM 契约的**权威定义**（SKILL.md 已指回本文件）。契约变更顺序：**先改本文件 → 再改
> [`../templates/explainer.html`](../templates/explainer.html) → 最后改
> [`../scripts/build_explainer_html.py`](../scripts/build_explainer_html.py)**。
> 下面四条是相对 `docs/PLAN.md` §6.2/§6.3 原始描述的**有意偏离**，不是笔误。

| # | 原始描述 | 本层实现 | 理由（Lead 已裁定接受） |
|---|---|---|---|
| 1 | §6.3 章级用**手写 `nav.toc`** + `spy()` 高亮 | 章级也用 §6.2 的 `aside.toc#toc`（sticky），条目由 JS 从 `main` 内 `h2,h3` **运行时生成** | 手写目录必然漂移（有机化学库已出现徽章数字与实际题数不一致）。`nav.toc` 的 CSS 与 `spy()` 高亮**保留**，仅在源片段自带显式目录时生效 |
| 2 | §6.2 一套测验契约 | 冻结形态（`.q[data-group][data-answer]`）**与**章级形态（`.q[data-a]` + `.opt` 即时判分）**同页并存** | 课次级要「交卷式」、章级要「点选项即时判分」；两段 JS 选择器不相交，互不触发。对照表见 §4 |
| 3 | 既有实现 `embed.py` 只在写了 `w=` 时才加宽度 | **每张**内嵌图都强制 `style="max-width:min(Npx,100%)"`（`w=` 只决定 N） | §6.2 明确要求每张带该 style；写死 px 或漏写会在窄屏顶破卡片 |
| 4 | 模式由源片段 `<!--MODE:-->` 决定 | 画像 `explainer.mode` 是**总闸**：`none`/`markdown-only` 时源片段顶不掉，必须 `--force` | 画像代表库级政策，源片段只是单次输入；政策优先，`--force` 作逃生门 |

`--flag` > 画像 > 内置默认 的优先级链对 `max-edge` / `quality` / `width` / `maxBytes` / `mode` 一律适用；
**唯一例外**是 `--width` 只是默认值，标记里的 `w=` 优先于它。

---

## 8. 踩过的坑（每条都真的发生过）

1. **写死 px 宽度** → 窄屏顶破卡片。图一律 `max-width:min(Npx,100%)`；自检④ 会拦。模板 CSS 里的
   `max-width:1280px` 是布局，不算问题——所以检查只看**行内 style**。
2. **把占位符字面量写进模板注释** → 注释里那份也被替换，正文被注入两遍（本层自测时踩过一次）。
   脚本现在会先查 `{{CONTENT}}`/`{{CHIPS}}` 是否**恰好各出现一次**，否则退出码 5。
3. **正文里字面写出 `{{IMG:` 或 `data:image/`** → 自检① ② 是笨 grep，会被自己的说明文字绊倒。
   写「IMG 占位标记」「内嵌图 URI」即可。
4. **徽章数字手写** → 有机化学库曾写「36 道题」而实际 38 道。用 `{{NIMG}}`/`{{NQ}}`/`{{NQUIZ}}` 让脚本填。
5. **`data-groups` 无效** → 真实产物里 `.quiz` 上的 `data-groups` **JS 从不读取**；真正生效的是每个 `.q` 上的
   `data-group`（配合同题块的 `input[name=…]`）。照抄 `data-groups` 当分组依据 = 判分静默失效。
6. **表格里嵌图不转义竖线** → `![[…jpg|300]]` 会把 `300` 当成表格分隔。
7. **折叠 callout 装页图** → 默认不可见；课件页图块用展开的 `[!example]+`。
8. **手写目录** → 会漂移。目录由 JS 从 `h2/h3` 运行时生成；章级也用它（`nav.toc` 只在源片段自带显式目录时才有样式与 `spy()` 高亮）。
9. **assets 清单写成「候选池」** → 声明清单口径是双向差集，清单要写**本文实际内嵌的那几张**，
   不是目录里所有页图。（章级形态请改用目录口径，它天然没有这个问题。）
10. **心理库目前没有 `_scripts/vault-profile.json`**（2026-10-19 查实）→ 所以走内置默认
    1600 / 82 / 720 是对的，与既有 `embed.py` 产物一致。画像由 L2 的
    `build_vault_profile.py` 生成；**画像一落地就要核对优先级链**（`--flag` > 画像 > 内置默认）是否与
    `build_vault_profile.py` 写出的字段名（`imageMaxEdgePx` / `imageWidthAttr` / `maxBytes` / `outDir` / `mode`）一致。
11. **同一 `.quiz` 里两个 `.q` 共用组名** → 两组 radio 的 `name` 相同，浏览器会把它们当**同一道题**：
    选 A 题的选项会清掉 B 题的已选项，判分串台（本层写自测样例时真的这么写过一次）。
    组名约定：`name` / `data-group` **每个题块各自唯一**；自检⑥ 会拦「跨题组重复」。
12. **质量门只认同一种题目形态** → 检查器曾按 `docs/PLAN.md` 写的冻结形态硬查，把库里 17 份
    真实的章级形态产物全判 FAIL（`quiz.optionsMissing` 551 条），其实题目一个都没坏。
    教训：检查器（gate）与产物形态对不上时，**先改门去认产物**，不要改产物去迁就门，
    也不要因为「门绿了」就以为产物对——**门只证明它查过的那些事态**。
13. **把 `data-a` 和 `data-answer` 当成同一个东西** → 前者是 0-based 下标，后者是选项 `value`。
    混着判会出现「下标 3 在 4 个选项里合法、却是第 4 项」这种看起来对、实际对不上解析的漏判。

---

## 9. 交付前核对

- [ ] md 真源与 HTML 正文同源；证据标记与不确定性说明保留。
- [ ] `{{IMG:` / `{{[A-Z]*}}` 残留为 0；`data:image/` 数 = 图数；体积 ≤ 画像上限。
- [ ] 每张图都是 `max-width:min(Npx,100%)`，窄屏不溢出。
- [ ] 测验：`data-answer` 指向真实选项、`name` 每组唯一（不跨题块重复）、每题有解析且解析指回来源。
- [ ] **assets 口径已确认并写进报告**：章级用目录口径（`assets/` 双向差集），单文件用声明清单口径；
      两者都缺 → SKIP 行里要有真实引用数。构建器打印的口径与 L5 `check_html_assets.py` 用的口径一致。
- [ ] 章级：`hero .chips`、每节一组小测、`#paperScore` + `data-resetpaper`、一页速查表齐全。
- [ ] **产出路径已确认**：章级形态产物出自 `md2lecture_html.py`；若动过 `build_explainer_html.py`
      或模板 CSS/JS，重出后要核对 Mermaid 图与两套题目形态还在。
- [ ] 产物落在画像 `explainer.outDir`；没有往知识库写临时文件。
