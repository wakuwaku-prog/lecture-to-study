#!/usr/bin/env python3
"""结构合同检查器（讲解 md）：只核可机检的事实，不评价文风、不打分。

合同（全部来自交付约定，而非从某篇成稿的表面特征推出来的阈值）：
  1. 文件可读，有 frontmatter；有 H1 标题；有 `##` 节。
  2. 页覆盖：若同目录有 P## 课件总览，报告课件页被正文引用的比例与未引页。
     只是一份事实报告（空白页、过渡页本来可能不引），不补、不扣分。
  3. 图注来源：每个 `![[…]]` 图片后面紧跟的图注须带来源编号（S##）。
  4. 题目：每道 `**N.**` 题后面须有答案（`答案`）与来源（S##）。
  5. 附录存在：综合自测卷 / 英文作答训练 / 英中术语对照 / 速查表 / 相关链接。
     存在即可，不卡行数、列名、题型或格式；「待核实」不是必选项。

不检查：字数/节长/段长阈值、句式与开头词、术语首现括号、每节小测数量、
callout 种类、标题正则、模板短语。那些属于写作指南与 `prose_review.py`
的提示项，不是合格线。

输出与 `check_all.py` 口径一致：`检查 N 篇讲解，ERROR x，WARN y` + `RESULT: PASS|FAIL`。
默认退出码 0（warn-only）；`--strict` 时非 PASS 才返回 1。

用法：
  python scripts/check_explainer_coverage.py "01 细胞生物学/L*/L* — 全课讲解*.md"
  python scripts/check_explainer_coverage.py path/to/讲解.md --json
  python scripts/check_explainer_coverage.py path/to/讲解.md --strict
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from pathlib import Path

HEADING_RE = re.compile(r"^(#{2,3})\s+(.+?)\s*$")
H1_RE = re.compile(r"^#\s+(.+?)\s*$")
IMG_RE = re.compile(r"!\[\[([^\]]+?)\]\]")
QUIZ_ITEM_RE = re.compile(r"^\*\*(\d+)\.\*\*\s*(.+)$")
PAGE_REF_RE = re.compile(r"(?<![A-Za-z0-9])p(\d{1,3})(?![0-9])")
PAGE_ROW_RE = re.compile(r"^\|\s*[pP]?(\d{1,3})\s*\|")
WIKILINK_RE = re.compile(r"\[\[([^\]]+?)\]\]")
TS_RE = re.compile(r"(?<![\d:])\d{1,2}:\d{2}(?![\d:])")
SOURCE_RE = re.compile(r"S\d+")
FENCE_RE = re.compile(r"^\s*(```|~~~)")

APPENDIX_KEYS = [
    ("综合自测卷", ("综合自测卷", "综合卷", "自测卷")),
    ("英文作答训练", ("英文作答",)),
    ("英中术语对照", ("术语对照", "术语表", "glossary")),
    ("速查表", ("速查表", "cheatsheet")),
    ("相关链接", ("相关链接", "related links")),
]


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def parse_frontmatter(text: str):
    """返回 (fields: dict, body_start_line_no, end_line_no) 或 (None, 0, 0)。"""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, 0, 0
    for i in range(1, min(len(lines), 200)):
        if lines[i].strip() == "---":
            fields = {}
            for raw in lines[1:i]:
                m = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.*)$", raw)
                if m:
                    fields[m.group(1)] = m.group(2).strip().strip('"')
            return fields, i + 1, i + 1
    return None, 0, 0


def mask_code(text: str) -> str:
    """把围栏代码块内的行替换为空行，避免把代码里的 # / | / ![[ 当正文。"""
    out = []
    fence = None
    for line in text.splitlines():
        m = FENCE_RE.match(line)
        if m:
            fence = None if fence else m.group(1)
            out.append("")
            continue
        out.append("" if fence else line)
    return "\n".join(out)


def parse_doc(path: Path) -> dict:
    text = read_text(path)
    fm, body_start, _ = parse_frontmatter(text)
    masked = mask_code(text)
    lines = masked.splitlines()
    headings = []
    for i, line in enumerate(lines):
        m = HEADING_RE.match(line)
        if m:
            headings.append({"level": len(m.group(1)), "text": m.group(2).strip(), "line": i + 1})
        elif H1_RE.match(line) and not any(h["level"] == 0 for h in headings):
            headings.insert(0, {"level": 0, "text": H1_RE.match(line).group(1).strip(), "line": i + 1})
    title = next((h["text"] for h in headings if h["level"] == 0), None)
    sections = [h for h in headings if h["level"] == 2]
    subheads = [h for h in headings if h["level"] == 3]

    def nearest_heading(lineno: int, level: int | None = None):
        best = None
        for h in headings:
            if h["level"] == 0 or h["line"] >= lineno:
                continue
            if level is not None and h["level"] != level:
                continue
            if best is None or h["line"] > best["line"]:
                best = h
        return best

    # ---------------- images & captions ----------------
    images = []
    for i, line in enumerate(lines):
        for m in IMG_RE.finditer(line):
            cap = ""
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines):
                cap = lines[j].strip()
            images.append({"target": m.group(1), "line": i + 1, "caption": cap, "has_source": bool(SOURCE_RE.search(cap))})

    # ---------------- quiz items ----------------
    items = []
    for i, line in enumerate(lines):
        m = QUIZ_ITEM_RE.match(line)
        if not m:
            continue
        # 该题的区域：到下一道题或下一个标题为止
        end = len(lines)
        for j in range(i + 1, len(lines)):
            if QUIZ_ITEM_RE.match(lines[j]) or HEADING_RE.match(lines[j]) or H1_RE.match(lines[j]):
                end = j
                break
        block = "\n".join(lines[i:end])
        h = nearest_heading(i + 1)
        h2 = nearest_heading(i + 1, 2)
        drill = bool(h2 and any(k in h2["text"] for k in ("英文作答", "Short-answer", "short-answer")))
        comp = bool(h and any(k in h["text"] for k in ("综合自测卷", "综合卷", "自测卷")))
        items.append({
            "num": m.group(1), "line": i + 1, "comprehensive": comp, "drill": drill,
            "has_answer": ("答案" in block) or ("参考要点" in block), "has_source": bool(SOURCE_RE.search(block)),
        })

    # ---------------- page refs ----------------
    body = text[text.find("\n", 0) + 1:] if fm is not None else text
    pages_cited = sorted({int(x) for x in PAGE_REF_RE.findall(body)})
    overview = None
    for cand in sorted(path.parent.glob("P*课件总览*.md")):
        overview = cand
        break
    pages_known = []
    if overview is not None:
        ov_text = read_text(overview)
        ov_lines = ov_text.splitlines()
        # 两种表头写法都见得到：旧版 `| p1 | … |`，新版 `| 1 | … |`。
        # 只取「## PDF p1–pN」之后的数字行，避免把回放时间表/统计表混进来。
        in_pdf = False
        saw_section = False
        for line in ov_lines:
            if line.startswith("## "):
                in_pdf = "PDF" in line and "p1" in line.replace(" ", "")
                saw_section = saw_section or in_pdf
                continue
            if saw_section and not in_pdf:
                continue
            m = PAGE_ROW_RE.match(line)
            if m:
                pages_known.append(int(m.group(1)))
        if not pages_known:
            for line in ov_lines:
                m = PAGE_ROW_RE.match(line)
                if m:
                    pages_known.append(int(m.group(1)))
        pages_known = sorted(set(pages_known))
    missing_pages = [p for p in pages_known if p not in set(pages_cited)] if pages_known else []

    # ---------------- appendices ----------------
    appendix_found = {}
    all_heading_texts = [h["text"].lower() for h in headings]
    for label, keys in APPENDIX_KEYS:
        appendix_found[label] = any(any(k.lower() in t for k in keys) for t in all_heading_texts)

    return {
        "path": str(path), "frontmatter": fm, "title": title,
        "sections": sections, "subheads": subheads, "images": images, "items": items,
        "pages_cited": pages_cited, "pages_known": pages_known, "overview": str(overview) if overview else None,
        "missing_pages": missing_pages, "appendix_found": appendix_found,
        "timestamps": len(TS_RE.findall(body)), "wikilinks": len(WIKILINK_RE.findall(text)),
        "text_chars": len(body), "lines": len(text.splitlines()), "parse_error": None,
    }


def check(doc: dict) -> list[dict]:
    rows = []

    def add(block, status, detail):
        rows.append({"block": block, "status": status, "detail": detail})

    # 1. 元数据 / 标题 / 节
    errs = []
    if doc.get("parse_error"):
        errs.append(doc["parse_error"])
    if doc["frontmatter"] is None:
        errs.append("没有 frontmatter（--- 块）")
    if not doc["title"]:
        errs.append("没有 H1 标题")
    if not doc["sections"]:
        errs.append("没有 `##` 节")
    warns = []
    if doc["frontmatter"] is not None and doc["frontmatter"].get("note_type", "") != "explainer":
        warns.append("frontmatter 的 note_type 不是 explainer")
    if errs:
        add("元数据与标题", "FAIL", "；".join(errs))
    else:
        detail = "%d 字段 · %d 节 · %d 小节" % (len(doc["frontmatter"]), len(doc["sections"]), len(doc["subheads"]))
        if warns:
            add("元数据与标题", "WARN", detail + "；" + "；".join(warns))
        else:
            add("元数据与标题", "PASS", detail)

    # 2. 页覆盖（报告，不是合格线）
    if doc["overview"] and doc["pages_known"]:
        k = len(doc["pages_known"])
        covered = k - len(doc["missing_pages"])
        miss = doc["missing_pages"]
        if miss:
            shown = "、".join("p%d" % p for p in miss[:12])
            more = " 等" if len(miss) > 12 else ""
            detail = "引用 %d/%d 页（未引：%s%s）" % (covered, k, shown, more)
        else:
            detail = "引用 %d/%d 页" % (covered, k)
        add("页覆盖", "PASS", detail)
    else:
        add("页覆盖", "SKIP", "同目录未找到 P## 课件总览（或没有 p## 表行），未计算页覆盖")

    # 3. 图注来源
    imgs = doc["images"]
    bad = [im for im in imgs if not im["has_source"]]
    if not imgs:
        add("图注来源", "SKIP", "正文没有 [[!…]] 图片嵌入")
    elif bad:
        detail = "%d/%d 张图的图注缺 S## 来源（行 %s）" % (
            len(bad), len(imgs), "、".join(str(im["line"]) for im in bad[:8]))
        add("图注来源", "FAIL", detail)
    else:
        add("图注来源", "PASS", "%d 张图注均带 S## 来源" % len(imgs))

    # 4. 题目答案与来源（英文作答训练是开放问答题，只要求「参考要点」，不要求 S## 来源）
    all_items = doc["items"]
    items = [it for it in all_items if not it.get("drill")]
    drills = len(all_items) - len(items)
    if not items:
        add("题目答案与来源", "SKIP", "没有识别到选择/判断题形式的题目")
    else:
        bad_ans = [it for it in items if not it["has_answer"]]
        bad_src = [it for it in items if not it["has_source"]]
        per = sum(1 for it in items if not it["comprehensive"])
        comp = len(items) - per
        detail = "随堂 %d 题 + 综合 %d 题" % (per, comp)
        if drills:
            detail += "（另英文作答训练 %d 题，只要求参考要点，不计来源）" % drills
        if bad_ans or bad_src:
            bits = []
            if bad_ans:
                bits.append("缺答案/要点：%s" % "、".join("L%d" % it["line"] for it in bad_ans[:8]))
            if bad_src:
                bits.append("缺来源：%s" % "、".join("L%d" % it["line"] for it in bad_src[:8]))
            add("题目答案与来源", "FAIL", detail + "；" + "；".join(bits))
        else:
            add("题目答案与来源", "PASS", detail + "，每题均有答案/要点与来源")

    # 5. 附录存在
    missing_ap = [label for label, ok in doc["appendix_found"].items() if not ok]
    if not missing_ap:
        add("附录存在", "PASS", "综合自测卷 · 英文作答训练 · 英中术语对照 · 速查表 · 相关链接 均存在")
    else:
        add("附录存在", "WARN", "缺：%s（存在即可，不卡数量与格式）" % "、".join(missing_ap))

    return rows


def measured(doc: dict) -> dict:
    items = [it for it in doc["items"] if not it.get("drill")]
    per = sum(1 for it in items if not it["comprehensive"])
    comp = len(items) - per
    return {
        "sections": len(doc["sections"]), "images": len(doc["images"]),
        "quiz_items": len(items), "quiz_per_section": per, "quiz_comprehensive": comp,
        "drills": len(doc["items"]) - len(items),
        "pages_cited": doc["pages_cited"], "pages_known": doc["pages_known"],
        "missing_pages": doc["missing_pages"], "timestamps": doc["timestamps"],
        "wikilinks": doc["wikilinks"], "chars": doc["text_chars"], "lines": doc["lines"],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="讲解 md 结构合同检查（不评价文风；默认 warn-only）")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--profile", default=None, help="忽略：只为兼容旧命令保留（阈值已废弃）")
    ap.add_argument("--strict", action="store_true", help="WARN/ERROR 也算失败（退出码 1）")
    ap.add_argument("--json", action="store_true", help="输出机器可读 JSON")
    args = ap.parse_args()

    files: list[Path] = []
    for p in args.paths:
        if any(c in p for c in "*?["):
            files.extend(Path(m).resolve() for m in glob.glob(p))
        else:
            files.append(Path(p).resolve())

    results = []
    worst = "PASS"
    for f in files:
        try:
            doc = parse_doc(f)
        except Exception as e:  # 不因单个文件崩溃
            doc = {"parse_error": "读取失败：%s" % e, "frontmatter": None, "title": None,
                   "sections": [], "subheads": [], "images": [], "items": [],
                   "pages_cited": [], "pages_known": [], "overview": None, "missing_pages": [],
                   "appendix_found": {k: False for k, _ in APPENDIX_KEYS}, "timestamps": 0,
                   "wikilinks": 0, "text_chars": 0, "lines": 0}
        rows = check(doc)
        statuses = {r["status"] for r in rows}
        st = "FAIL" if "FAIL" in statuses else ("WARN" if "WARN" in statuses else "PASS")
        worst = "FAIL" if st == "FAIL" else ("WARN" if st == "WARN" or worst == "WARN" else worst)
        results.append({"file": str(f), "measured": measured(doc), "rows": rows, "status": st})

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            m = r["measured"]
            print(f"\n=== {Path(r['file']).name}  [{r['status']}]")
            pc = ("%d/%d" % (len(m["pages_known"]) - len(m["missing_pages"]), len(m["pages_known"]))) if m["pages_known"] else "未统计"
            print(f"    节 {m['sections']} · 图 {m['images']} · 题 {m['quiz_items']}"
                  f"（随堂 {m['quiz_per_section']} + 综合 {m['quiz_comprehensive']} + 英文作答 {m['drills']}）"
                  f"· 页覆盖 {pc} · 时间码 {m['timestamps']}")
            for row in r["rows"]:
                mark = {"PASS": "OK  ", "WARN": "WARN", "SKIP": "SKIP", "FAIL": "FAIL"}[row["status"]]
                print(f"  [{mark}] {row['block']:<8} {row['detail']}")
        n_err = sum(1 for r in results for row in r["rows"] if row["status"] == "FAIL")
        n_warn = sum(1 for r in results for row in r["rows"] if row["status"] == "WARN")
        print("\n说明: 只核结构合同（元数据/标题/节/页覆盖报告/图注来源/题目答案与来源/附录存在）；"
              "不评价文风与讲解深度，页面覆盖只是报告、不是合格线。文风请另跑 prose_review.py 并人工判断。")
        print(f"检查 {len(results)} 篇讲解，ERROR {n_err}，WARN {n_warn}")
        if n_err:
            print(f"RESULT: FAIL（{n_err} 个 ERROR）")
        elif args.strict and n_warn:
            print(f"RESULT: FAIL（0 个 ERROR，{n_warn} 个 WARN，strict 模式）")
        else:
            print("RESULT: PASS")
        print(f"结果: {worst}")

    if args.strict and worst != "PASS":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
