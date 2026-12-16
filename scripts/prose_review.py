#!/usr/bin/env python3
"""讲解稿行文审稿提示（只读、永远 exit 0）：把可疑处列出来，交给人判断。

不是检查器，不判 PASS/FAIL，不设分数。它只做三件事：
  1. 找出「导语与图后读图段高度重合」的候选（同节首段 vs 图注后第一段，4-gram 重合）；
  2. 标出图后读图段里可能是「只描述图面」的候选：字数偏短、且没有解释/判断类词；
  3. 统计段首重复、常见句式开头词、超长段落（>150 字）的位置。

是否真的啰嗦、是否真的只是描述图，须人读上下文判断。改法见
references/03-explainer.md（写作指南：问题导向 / 每张图只解释一次 / 图后段给判断）。

用法:
  python scripts/prose_review.py "01 细胞生物学/L*/L* — 全课讲解*.md"
  python scripts/prose_review.py path/to/讲解.md --json
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from collections import Counter
from pathlib import Path

HEADING_RE = re.compile(r"^(#{2,3})\s+(.+?)\s*$")
IMG_RE = re.compile(r"!\[\[([^\]]+?)\]\]")
CAPTION_RE = re.compile(r"^\*[^*].*\*$")
HAN_RE = re.compile(r"[\u4e00-\u9fff]")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
LIST_OR_TABLE_RE = re.compile(r"^\s*(?:[-*+]\s|\d+[.)、]\s|>|\||!\[\[|---\s*$)")
EXPLAIN_CUES = ("所以", "因此", "这说明", "可见", "意味着", "因为", "说明", "证明", "判据",
                "结论", "决定", "表明", "提示", "才能", "否则", "换言之", "也就是说",
                "相当于", "用来", "目的是", "解释", "判断", "取决于", "关键是", "问题在于")
OPENER_WORDS = ("图中", "图上", "图里", "这张图", "左图", "右图", "上排", "下排",
                "可见", "所以", "因此", "这说明", "可以看到", "注意", "首先")
SHORT_READ_HAN = 25
LONG_PARA_CHARS = 150


def han(s: str) -> int:
    return len(HAN_RE.findall(s))


def paragraphs(lines: list[str]) -> list[dict]:
    out, i, n = [], 0, len(lines)
    while i < n:
        s = lines[i].strip()
        if not s or HEADING_RE.match(lines[i]) or s.startswith("#") or LIST_OR_TABLE_RE.match(s) or CAPTION_RE.match(s):
            i += 1
            continue
        start = i
        buf = [lines[i].strip()]
        j = i + 1
        while j < n and lines[j].strip() and not HEADING_RE.match(lines[j]) and not LIST_OR_TABLE_RE.match(lines[j]) and not CAPTION_RE.match(lines[j]):
            buf.append(lines[j].strip())
            j += 1
        out.append({"line": start + 1, "text": "".join(buf)})
        i = j
    return out


def ngrams(s: str, k: int = 4) -> set:
    s = re.sub(r"\s+", "", s)
    return {s[i:i + k] for i in range(max(0, len(s) - k + 1))}


def review(text: str) -> dict:
    lines = text.splitlines()
    # 去掉 frontmatter 与代码块
    start = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, min(len(lines), 200)):
            if lines[i].strip() == "---":
                start = i + 1
                break
    body, fence = [], None
    for line in lines[start:]:
        m = FENCE_RE.match(line)
        if m:
            fence = None if fence else m.group(1)
            body.append("")
            continue
        body.append("" if fence else line)

    # 切节
    secs = []
    cur = {"title": None, "start": 0, "lines": []}
    for idx, line in enumerate(body):
        m = HEADING_RE.match(line)
        if m and len(m.group(1)) == 2:
            secs.append(cur)
            cur = {"title": m.group(2).strip(), "start": idx + 1, "lines": []}
        else:
            cur["lines"].append(line)
    secs.append(cur)

    cands = []
    opener_counter = Counter()
    all_paras = []
    long_paras = []
    for si, sec in enumerate(secs):
        if not sec["lines"]:
            continue
        paras = paragraphs(sec["lines"])
        all_paras.extend(paras)
        for p in paras:
            if not p["text"].startswith("**"):
                opener_counter[p["text"][:10]] += 1
            if len(p["text"]) > LONG_PARA_CHARS:
                long_paras.append((p["line"] + sec["start"], len(p["text"])))
        lead = paras[0]["text"] if paras else ""
        # 图后第一段
        n = len(sec["lines"])
        for i, line in enumerate(sec["lines"]):
            if not IMG_RE.search(line):
                continue
            j = i + 1
            while j < n and not sec["lines"][j].strip():
                j += 1
            if j < n and CAPTION_RE.match(sec["lines"][j].strip()):
                j += 1
            while j < n and not sec["lines"][j].strip():
                j += 1
            if j >= n:
                cands.append({"kind": "图后缺读图段", "section": si, "line": line and i + 1 + sec["start"],
                              "note": "图片与图注后没有段落"})
                continue
            read = "".join(x.strip() for x in sec["lines"][j:j + 1])
            k = j + 1
            while k < n and sec["lines"][k].strip() and not HEADING_RE.match(sec["lines"][k]) and not LIST_OR_TABLE_RE.match(sec["lines"][k]) and not CAPTION_RE.match(sec["lines"][k]):
                read += sec["lines"][k].strip()
                k += 1
            line_no = i + 1 + sec["start"]
            h = han(read)
            if h < SHORT_READ_HAN:
                cands.append({"kind": "读图段偏短", "section": si, "line": line_no,
                              "note": "%d 汉字，看图后是否为「只指位置/颜色/标签」" % h})
            if not any(c in read for c in EXPLAIN_CUES):
                cands.append({"kind": "读图段可能只描述图面", "section": si, "line": line_no,
                              "note": "未见解释/判断类词（所以/这说明/因为…）；请人读确认"})
            if lead and h >= SHORT_READ_HAN:
                a, b = ngrams(lead), ngrams(read)
                if a and b:
                    overlap = len(a & b) / max(1, min(len(a), len(b)))
                    if overlap >= 0.30:
                        cands.append({"kind": "导语与图后段重合", "section": si, "line": line_no,
                                      "note": "4-gram 重合 %.0f%%，可能同一件事讲两遍" % (overlap * 100)})

    # 段首重复 & 高频开头词
    if long_paras:
        shown = "、".join("L%d(%d字)" % (ln, ch) for ln, ch in long_paras[:6])
        more = " 等" if len(long_paras) > 6 else ""
        cands.append({"kind": "超长段落", "section": None, "line": None,
                      "note": "共 %d 段 >%d 字（可拆则拆，不必强求）：%s%s" % (len(long_paras), LONG_PARA_CHARS, shown, more)})
    for op, c in opener_counter.items():
        if c >= 2 and op:
            cands.append({"kind": "段首重复", "section": None, "line": None,
                          "note": "「%s…」出现 %d 次" % (op, c)})
    starts = Counter()
    for p in all_paras:
        for w in OPENER_WORDS:
            if p["text"].startswith(w):
                starts[w] += 1
                break
    for w, c in starts.items():
        if c >= 4:
            cands.append({"kind": "开头词偏多", "section": None, "line": None,
                          "note": "以「%s」开头的段落 %d 段（可换几种入口）" % (w, c)})
    lens = sorted(len(p["text"]) for p in all_paras)
    stats = {"paragraphs": len(all_paras),
             "median_len": lens[len(lens) // 2] if lens else 0,
             "max_len": lens[-1] if lens else 0,
             "sections": len([s for s in secs if s["lines"]])}
    return {"stats": stats, "candidates": cands}


def main() -> int:
    ap = argparse.ArgumentParser(description="讲解稿行文审稿提示（只读，永远 exit 0）")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    files: list[Path] = []
    for p in args.paths:
        if any(c in p for c in "*?["):
            files.extend(Path(m).resolve() for m in glob.glob(p))
        else:
            files.append(Path(p).resolve())

    results = []
    for f in files:
        try:
            r = review(Path(f).read_text(encoding="utf-8", errors="replace"))
        except Exception as e:  # 审稿工具不因单文件失败而中断
            r = {"stats": {}, "candidates": [{"kind": "读取失败", "section": None, "line": None, "note": str(e)}]}
        r["file"] = str(f)
        results.append(r)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return 0

    total = 0
    for r in results:
        st = r["stats"]
        print(f"\n=== {Path(r['file']).name}")
        print(f"    节 {st.get('sections', 0)} · 段 {st.get('paragraphs', 0)} · 段长中位 {st.get('median_len', 0)} · 最长 {st.get('max_len', 0)}")
        if not r["candidates"]:
            print("  （未列出候选；仍建议人读一遍）")
        for c in r["candidates"]:
            loc = f"L{c['line']}" if c.get("line") else (f"§{c['section'] + 1}" if c.get("section") is not None else "全文")
            print(f"  - [{c['kind']}] {loc} {c['note']}")
        total += len(r["candidates"])
    print(f"\n提示: 共 {len(results)} 篇、{total} 条候选；这是审稿提示，不是判定，也不会阻断。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
