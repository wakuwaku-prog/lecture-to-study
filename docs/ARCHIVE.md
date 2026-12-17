# 版本与旧版归档

## 当前版（main）

- **c7154e5（2026-12-17）** `rework(explainer): 写作指南 + 结构合同 + 审稿提示，退役阈值检查器`
- 讲解层改为：`references/03-explainer.md` 的 §0–§1 是写作指南（原理、失败模式、例子）；结构事实由 `scripts/check_explainer_coverage.py` 检查（元数据 / 标题 / 节 / 页图覆盖 ≥70%（2026-12-17 起硬约定，缺页写 `excluded_pages`）/ 页覆盖报告 / 图注来源 / 题目答案与来源 / 附录存在，**只核结构合同，不打分**）；`scripts/prose_review.py` 只给审稿提示（只读、恒 exit 0、不判分）。
- `scripts/check_all.py` 的 explainer 行改调 `check_explainer_coverage.py`；`templates/exemplars/*/profile.json` 由阈值表改为「轨道卡」；`scripts/check_explainer_form.py` 标记**退役**，保留文件只为兼容旧命令，不再作为门槛引用。
- 附带新增 `scripts/check_quiz_coverage.py`（题库覆盖报告）。

## 旧版（已归档）

- **tag `v1.2.1-legacy`** → `195dca2`（2026-12-13）：讲解模板库 v1.2.1 / 阈值检查器时代。
  - 当时 `scripts/check_explainer_form.py`（1.3.0 口径）对每页汉字数、节字数、段长、段长/句长变异系数、模板句复用、读图入口等给出阈值 WARN；`templates/exemplars/*/profile.json` 里存着这些数值阈值；`references/03-explainer.md` 是「六节拍」体例与格式细则。
  - 旧版内容已冻结在该 tag 的提交里，不随 main 演化；main 仅保留退役的脚本文件，不再保留旧阈值文档与旧 profile 数值。

### 取回方式

```bash
# 看旧版某个文件
git show v1.2.1-legacy:references/03-explainer.md

# 在单独目录展开整个旧版
git worktree add ../lecture-to-study-v1.2.1-legacy v1.2.1-legacy

# 远端按 tag 拉取（GitHub 仓库 Tags 页可直接下载 zip）
git fetch --tags origin
```

## 归档说明

- 改版前工作区里没有未提交的旧版文件，所有改动都在 `c7154e5` 一个提交内；旧版完整状态由 tag 固化。
- 本次没有删除任何旧文件：`check_explainer_form.py`、`templates/exemplars/*/profile.json`、旧 `NOTES.md` 仍可回查，只是文档口径已更新为「退役 / 轨道卡」。
- 2026-12-17 验证：从 GitHub 新克隆的仓库 HEAD 与 `main` 一致（`c7154e5`），tag `v1.2.1-legacy` 指向 `195dca2`；克隆内 `check_explainer_coverage.py` 对 `L10 — 全课讲解（实验稿）信号转导 Signal Transduction.md` 返回 PASS（ERROR 0 / WARN 0）。
