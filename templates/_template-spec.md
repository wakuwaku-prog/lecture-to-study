# 讲解范例库（办法与约定）

> 2026-12-16 改版：**范例库不再承载数值阈值**。阈值检查器（`scripts/check_explainer_form.py` +
> `profile.json` 的阈值段）已退役；`profile.json` 现在只是一张**轨道卡**（本轨道范例是谁、常用骨架、量级备注）。
> 讲解怎么写看 [`../references/03-explainer.md`](../references/03-explainer.md) §0–§1；
> 检查看 `scripts/check_explainer_coverage.py`（结构合同）与 `scripts/prose_review.py`（审稿提示，不判分）。

## 目录约定

```
templates/exemplars/
  <track>-<课次>/                 ← 一个 exemplar = 一份已验收成稿的配套材料
    EXPLAINER.template.md         ← 骨架（带 {{占位}}），照着填
    snippets.md                   ← 可抄片段：开头卡、术语表、读图段、题目、图注好坏对照
    profile.json                  ← 轨道卡（不是阈值；无合格线）
    NOTES.md                      ← 修订记录、量级参考、已知缺点（给人看的）
```

现有 exemplar：

| 轨道 | exemplar | 来源稿 | 量级（仅参考，非门槛） |
|---|---|---|---|
| 细胞生物学 L## | `cell-biology-L06` | `01 细胞生物学/L06 蛋白质分选/L06 — 全课讲解 … Protein sorting among cellular compartments.md` | 约 264 汉字/页，28 图，19 节，41 题 |
| 组织学 H## | `histology-H01` | `02 组织学/H01 上皮组织/H01 — 全课讲解 上皮组织 Epithelial tissue.md` | 约 189 汉字/页，25 图，8 节，33 题 |

## 怎么用

1. **先读范例**：本轨道 `EXPLAINER.template.md` + `snippets.md`，体会口气、密度、图文关系。
   `snippets.md` 里的句子请当成「好句样例」理解，照抄措辞或题目不会对。
2. **写稿**：以 `references/03-explainer.md` §0–§1 的原则（问题导向、结论先行、图要被讲、
   每张图只解释一次、读图给判断、术语随文、证据边界、允许替代解释）为纲；不必逐条对照任何清单。
3. **自检**：`python scripts/check_explainer_coverage.py <md>` 看结构合同事实
   （元数据/标题/节/图注来源/题目答案与来源/附录存在；**页图覆盖 ≥70%，不足判 FAIL**；页覆盖只作报告）。
   再跑 `python scripts/prose_review.py <md>` 读一读提示，或直接人读一遍。
4. **可读但不强制的形态**：每节以问题开头、节尾 1–5 道随堂小测、文末综合卷与术语表、
   图注带 `S##` 来源。两套轨道骨架不同（L 轨常见 `## 本讲在考卷上的位置`，H 轨常见
   `## 本讲知识主线`），照本轨道那份来。

## 几点自律（不设合格线）

- 范例是**参考**不是**模板墙**：内容必须来自该课教师课件与资料；照抄别的课的措辞、例子、题目没有意义。
- 量级只哪儿来哪儿用：防退化（整节没图、读图段只有一句、整稿无题）时拿出来对照，不为对齐数字删内容或灌水。
- 领域差异大的课（如信号转导页数多、图密）写得长是正常的，不要因为「比范例长」去剪。
- `NOTES.md` 记「改了什么、为什么、还剩什么缺点」；不再记录阈值推导与 WARN 计数。
- 发现问题先改指南（`references/03-explainer.md`）或检查器（`scripts/check_explainer_coverage.py`），不要往轨道卡里加数值。
