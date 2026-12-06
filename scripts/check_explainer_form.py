#!/usr/bin/env python3
"""Check one or more explainer markdown files against a template-library profile.

Produced by `templates/exemplars/<exemplar>/profile.json`; default policy is
WARN-ONLY (exit code 0) so that new collaborators are never blocked. Pass
--strict to make WARN fatal.

Examples
--------
python scripts/check_explainer_form.py path/to/讲解.md \
    --profile templates/exemplars/histology-H01/profile.json

python scripts/check_explainer_form.py "02 组织学/*/*讲解*.md" \
    --profile templates/exemplars/histology-H01/profile.json --json

python scripts/check_explainer_form.py path/to/讲解.md --emit-profile
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

HAN = re.compile(r"[\u4e00-\u9fff]")
SECTION_RE = re.compile(r"^##\s*([一二三四五六七八九十]+)、\s*(.+?)\s*[（(]\s*(p\d+.*?p\d+)\s*[）)]\s*$")
PAGE_RE = re.compile(r"p(\d+)")
IMG_RE = re.compile(r"!\[\[([^\]]+?)\]\]")
WIDTH_RE = re.compile(r"\|(\d{3,4})\s*\]\]")
QUIZ_ITEM_RE = re.compile(r"^\*\*(\d+)\.\*\*\s*(.+)$")
CAPTION_SRC_RE = re.compile(r"[*][^*]*[（(]\s*S\d+")
ANSWER_LINE_RE = re.compile(r"^>\s*\*\*答案\s*[A-Z]")
ANS_SRC_RE = re.compile(r"S\d+\s*p\d+|S\d+\s*第\s*\d+\s*节")
TS_RE = re.compile(r"\b\d{1,2}:\d{2}\b")
CALLOUT_RE = re.compile(r"^>\s*\[!(\w+)\]\s*(.*)$")


@dataclass
class Section:
    idx: int
    title: str
    pages: tuple[int, int]
    han: int = 0
    images: int = 0
    captions_ok: int = 0
    quiz: int = 0
    quiz_src: int = 0
    timestamps: int = 0
    subheads: int = 0
    has_marker: bool = False
    numbered: bool = True


APPENDIX_H2 = ("综合自测卷", "英中术语对照", "速查表", "待核实", "相关链接",
               "术语对照", "术语表", "本讲知识主线", "参考", "相关笔记", "课后回查")


@dataclass
class Doc:
    path: Path
    text: str
    frontmatter: dict = field(default_factory=dict)
    sections: list[Section] = field(default_factory=list)
    callouts: dict = field(default_factory=dict)
    has_mainline: bool = False
    has_mermaid: bool = False
    mainline_caption: bool = False
    comp_quiz: int = 0
    comp_src: int = 0
    glossary_rows: int = 0
    cheatsheet_rows: int = 0
    pending_items: int = 0
    related_items: int = 0
    image_widths: list[int] = field(default_factory=list)
    bad_captions: list[str] = field(default_factory=list)


def parse_frontmatter(lines: list[str]) -> tuple[dict, int]:
    if not lines or lines[0].strip() != "---":
        return {}, 0
    fm: dict[str, str] = {}
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return fm, i + 1
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", lines[i])
        if m:
            fm[m.group(1)] = m.group(2).strip()
        elif fm and lines[i].startswith((" ", "-")) and lines[i].strip():
            last = list(fm)[-1]
            fm[last] = (fm[last] + " " + lines[i].strip()).strip()
    return {}, 0


def parse(path: Path) -> Doc:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    lines = text.split("\n")
    doc = Doc(path=path, text=text)
    doc.frontmatter, start = parse_frontmatter(lines)

    cur: Section | None = None
    current_h2 = ""
    in_comprehensive = False
    img_pending = False
    mermaid_open = False
    mermaid_closed_at = -1

    for lineno, raw in enumerate(lines[start:]):
        line = raw.rstrip()
        stripped = line.strip()

        # 图注紧跟图片行：上一行是图片时，本行若带来源即算合格图注
        if img_pending:
            img_pending = False
            if CAPTION_SRC_RE.search(stripped):
                if cur is not None:
                    cur.captions_ok += 1
            elif stripped and not stripped.startswith(("!", ">")):
                doc.bad_captions.append(stripped[:60])

        m = CALLOUT_RE.match(line)
        if m:
            doc.callouts.setdefault(m.group(1).lower(), m.group(2))

        if stripped.startswith("```mermaid") or stripped.startswith("~~~mermaid"):
            doc.has_mermaid = True
            mermaid_open = True
            continue
        if mermaid_open and (stripped.startswith("```") or stripped.startswith("~~~")):
            mermaid_open = False
            mermaid_closed_at = lineno
            continue

        # 主线图后的一句话图注：mermaid 结束后 1–3 行内的第一条正文行
        if mermaid_closed_at >= 0 and 1 <= lineno - mermaid_closed_at <= 3 and stripped \
                and not stripped.startswith(("#", "!", ">", "|", "-")):
            doc.mainline_caption = True
            mermaid_closed_at = -1

        if line.startswith("## "):
            current_h2 = line[3:].strip()
            in_comprehensive = current_h2.startswith("综合自测卷")
            m2 = SECTION_RE.match(line)
            if m2:
                pages = [int(x) for x in PAGE_RE.findall(m2.group(3))]
                rng = (min(pages), max(pages)) if pages else (0, 0)
                cur = Section(len(doc.sections) + 1, m2.group(2).strip(), rng)
                doc.sections.append(cur)
            elif current_h2.startswith(APPENDIX_H2):
                cur = None
            else:
                # 未编号节：仍按页段统计，用来诊断「节标题不合规」
                pages = [int(x) for x in PAGE_RE.findall(current_h2)]
                if pages:
                    cur = Section(len(doc.sections) + 1, current_h2, (min(pages), max(pages)),
                                  numbered=False)
                    doc.sections.append(cur)
                else:
                    cur = None
            if current_h2.startswith("本讲知识主线"):
                doc.has_mainline = True
            continue

        if current_h2.startswith("英中术语对照"):
            if stripped.startswith("|") and not re.match(r"^\|[\s\-:|]+\|$", stripped) \
                    and "English" not in stripped:
                doc.glossary_rows += 1
        elif current_h2.startswith("速查表"):
            if stripped.startswith("|") and not re.match(r"^\|[\s\-:|]+\|$", stripped) \
                    and "想判断" not in stripped:
                doc.cheatsheet_rows += 1
        elif current_h2.startswith("待核实"):
            if stripped.startswith("- [ ]"):
                doc.pending_items += 1
        elif current_h2.startswith("相关链接"):
            if stripped.startswith(("- ", "* ")):
                doc.related_items += 1

        if cur is not None:
            cur.han += len(HAN.findall(line))
            if stripped.startswith("### "):
                cur.subheads += 1
            if "**随堂小测**" in stripped:
                cur.has_marker = True
            cur.timestamps += len(TS_RE.findall(line))

            imgs = list(IMG_RE.finditer(line))
            if imgs:
                cur.images += len(imgs)
                for im in imgs:
                    w = WIDTH_RE.search(im.group(1) + "]]")
                    if w:
                        doc.image_widths.append(int(w.group(1)))
                img_pending = True

            if QUIZ_ITEM_RE.match(stripped):
                if in_comprehensive:
                    doc.comp_quiz += 1
                else:
                    cur.quiz += 1
            elif stripped.startswith(">"):
                # 解析行：答案与来源同在一行时也算
                if ANS_SRC_RE.search(stripped):
                    if in_comprehensive:
                        doc.comp_src += 1
                    else:
                        cur.quiz_src += 1
        elif in_comprehensive and QUIZ_ITEM_RE.match(stripped):
            doc.comp_quiz += 1
            if ANS_SRC_RE.search(stripped):
                doc.comp_src += 1
        elif in_comprehensive and stripped.startswith(">") and ANS_SRC_RE.search(stripped):
            doc.comp_src += 1

    return doc


def measured(doc: Doc) -> dict:
    secs = doc.sections
    pages_lo = min((s.pages[0] for s in secs), default=0)
    pages_hi = max((s.pages[1] for s in secs), default=0)
    pages = max(pages_hi - pages_lo + 1, 1)
    han = len(HAN.findall(doc.text))
    imgs = sum(s.images for s in secs)
    quiz = sum(s.quiz for s in secs) + doc.comp_quiz
    return {
        "sections": len(secs),
        "pages": pages,
        "page_range": [pages_lo, pages_hi],
        "chars_han": han,
        "chars_per_page": round(han / pages, 1),
        "images": imgs,
        "images_per_page": round(imgs / pages, 2),
        "quiz_items": quiz,
        "quiz_per_section": [s.quiz for s in secs],
        "section_chars": [s.han for s in secs],
        "section_images": [s.images for s in secs],
        "timestamps": sum(s.timestamps for s in secs),
        "glossary_rows": doc.glossary_rows,
        "cheatsheet_rows": doc.cheatsheet_rows,
        "pending_items": doc.pending_items,
        "related_items": doc.related_items,
        "comprehensive_quiz": doc.comp_quiz,
    }


def check(doc: Doc, profile: dict) -> list[dict]:
    rows: list[dict] = []
    st = profile.get("structure", {})
    dn = profile.get("density", {})
    im = profile.get("images", {})
    qz = profile.get("quiz", {})
    ap = profile.get("appendices", {})
    ev = profile.get("evidence", {})
    m = measured(doc)
    secs = doc.sections

    def add(block, status, detail):
        rows.append({"block": block, "status": status, "detail": detail})

    # 1. 元数据与口径
    problems = []
    for f in st.get("frontmatter_fields", []):
        name = f.replace("{track}", profile.get("applies_to", {}).get("track", "histology"))
        if name not in doc.frontmatter:
            problems.append(f"缺字段 {name}")
    for co in st.get("required_callouts", []):
        marker = co["marker"].lstrip("[!").rstrip("]")
        text = doc.callouts.get(marker.lower(), "")
        if not text:
            problems.append(f"缺 callout {co['marker']}")
        else:
            for kw in co.get("must_contain", []):
                if kw not in doc.text:
                    problems.append(f"{co['marker']} 未出现关键词「{kw}」")
    add("元数据与口径", "WARN" if problems else "PASS", "；".join(problems) or "14 字段与三段 callout 齐全")

    # 2. 知识主线
    problems = []
    if not doc.has_mainline:
        problems.append("缺「## 本讲知识主线」")
    if st.get("mainline_requires") and "mermaid" in st["mainline_requires"] and not doc.has_mermaid:
        problems.append("缺 mermaid 主线图")
    if not doc.mainline_caption:
        problems.append("主线图后缺一句话图注")
    add("知识主线", "WARN" if problems else "PASS", "；".join(problems) or "主线两段 + 口诀 + 证据边界 + Mermaid + 图注")

    # 3. 节结构
    problems = []
    lo, hi = st.get("section_min", 4), st.get("section_max", 10)
    unnumbered = [s for s in secs if not s.numbered]
    if unnumbered:
        problems.append(f"{len(unnumbered)} 个 ## 未按「一、标题（p##–p##）」编号")
    if not (lo <= len(secs) <= hi):
        problems.append(f"编号节 {len(secs)} 个，应在 {lo}–{hi}")
    for s in secs:
        if s.subheads == 0:
            problems.append(f"第 {s.idx} 节无 ### 小节")
        if not s.has_marker:
            problems.append(f"第 {s.idx} 节缺 **随堂小测**")
    add("节结构", "WARN" if problems else "PASS", "；".join(problems) or f"{len(secs)} 节均含 ### 小节与随堂小测")

    # 4. 内容密度
    problems = []
    cpp = dn.get("chars_per_page", {})
    if m["chars_per_page"] < cpp.get("min", 0):
        problems.append(f"{m['chars_per_page']} 字/页 < 下限 {cpp.get('min')}")
    elif cpp.get("warn_above") and m["chars_per_page"] > cpp["warn_above"]:
        problems.append(f"{m['chars_per_page']} 字/页 > 提醒线 {cpp['warn_above']}（可能啰嗦）")
    sc = dn.get("section_chars", {})
    short = [f"第{i+1}节{s.han}字" for i, s in enumerate(secs) if s.han < sc.get("min", 0)]
    if short:
        problems.append("节过短：" + "、".join(short))
    over = [f"第{i+1}节{s.han}字" for i, s in enumerate(secs) if sc.get("warn_above") and s.han > sc["warn_above"]]
    if over:
        problems.append("节偏长：" + "、".join(over))
    ps = dn.get("pages_per_section", {})
    wide = [f"第{i+1}节{s.pages[1]-s.pages[0]+1}页" for i, s in enumerate(secs)
            if ps.get("max") and s.pages[1] - s.pages[0] + 1 > ps["max"]]
    if wide:
        problems.append("节覆盖页过多：" + "、".join(wide))
    add("内容密度", "WARN" if problems else "PASS",
        "；".join(problems) or f"{m['chars_per_page']} 字/页（下限 {cpp.get('min')}，理想 {cpp.get('ideal')}）")

    # 5. 配图
    problems = []
    if m["images"] < im.get("total_min", 0):
        problems.append(f"全课 {m['images']} 图 < 下限 {im['total_min']}")
    if m["images_per_page"] < im.get("total_per_page", {}).get("min", 0):
        problems.append(f"{m['images_per_page']} 图/页 < 下限 {im['total_per_page']['min']}")
    few = [f"第{i+1}节{s.images}图" for i, s in enumerate(secs) if s.images < im.get("per_section", {}).get("min", 0)]
    if few:
        problems.append("图不足：" + "、".join(few))
    no_src = [f"第{i+1}节" for i, s in enumerate(secs) if s.images and s.captions_ok < s.images]
    if no_src:
        problems.append("图注缺来源：" + "、".join(no_src))
    w_lo, w_hi = im.get("width_px", [0, 99999])
    bad_w = [w for w in doc.image_widths if not (w_lo <= w <= w_hi)]
    if bad_w:
        problems.append(f"宽度越界 {sorted(set(bad_w))}（应为 {w_lo}–{w_hi}）")
    add("配图", "WARN" if problems else "PASS",
        "；".join(problems) or f"{m['images']} 图（{m['images_per_page']}/页），图注均带来源")

    # 6. 题与附录
    problems = []
    qmin = qz.get("per_section", {}).get("min", 2)
    low = [f"第{i+1}节{s.quiz}题" for i, s in enumerate(secs) if s.quiz < qmin]
    if low:
        problems.append("随堂题不足：" + "、".join(low))
    qmax = qz.get("per_section", {}).get("max")
    high = [f"第{i+1}节{s.quiz}题" for i, s in enumerate(secs) if qmax and s.quiz > qmax]
    if high:
        problems.append("随堂题超过上限：" + "、".join(high))
    cm = qz.get("comprehensive", {})
    if m["comprehensive_quiz"] < cm.get("min", 0):
        problems.append(f"综合卷 {m['comprehensive_quiz']} 题 < 下限 {cm['min']}")
    if qz.get("total_min") and m["quiz_items"] < qz["total_min"]:
        problems.append(f"全课 {m['quiz_items']} 题 < 下限 {qz['total_min']}")
    if qz.get("explanation_requires_source"):
        missing = sum(s.quiz for s in secs) - sum(s.quiz_src for s in secs)
        if missing > 0:
            problems.append(f"{missing} 道随堂题解析缺来源")
        if m["comprehensive_quiz"] - doc.comp_src > 0:
            problems.append(f"{m['comprehensive_quiz'] - doc.comp_src} 道综合题解析缺来源")
    gl = ap.get("glossary", {})
    if m["glossary_rows"] < gl.get("min_rows", 0):
        problems.append(f"术语表 {m['glossary_rows']} 行 < {gl['min_rows']}")
    cs = ap.get("cheatsheet", {})
    if m["cheatsheet_rows"] < cs.get("min_rows", 0):
        problems.append(f"速查表 {m['cheatsheet_rows']} 行 < {cs['min_rows']}")
    pd = ap.get("pending", {})
    if m["pending_items"] < pd.get("min_items", 0):
        problems.append(f"待核实 {m['pending_items']} 条 < {pd['min_items']}")
    rl = ap.get("related_links", {})
    if m["related_items"] < rl.get("min_items", 0):
        problems.append(f"相关链接 {m['related_items']} 条 < {rl['min_items']}")
    add("题与附录", "WARN" if problems else "PASS",
        "；".join(problems) or f"随堂 {m['quiz_items'] - m['comprehensive_quiz']} 题 + 综合 {m['comprehensive_quiz']} 题，附录齐全")

    # 提示行（不计入行状态）
    ts_hi = ev.get("timestamps", {}).get("per_section_warn_above")
    ts_notes = [f"第{i+1}节{s.timestamps}处" for i, s in enumerate(secs) if ts_hi and s.timestamps > ts_hi]
    if ts_notes:
        add("提示", "WARN", "时间码偏多：" + "、".join(ts_notes) + "（理想每节 2 处，只留课堂补充与解析）")
    if doc.bad_captions:
        add("提示", "WARN", "未识别到带来源图注的图片：" + "；".join(doc.bad_captions[:3]))

    return rows


def main() -> int:
    ap_ = argparse.ArgumentParser(description="Explainers vs template-library profile (warn-only)")
    ap_.add_argument("paths", nargs="+")
    ap_.add_argument("--profile", required=True)
    ap_.add_argument("--strict", action="store_true", help="WARN 也算失败")
    ap_.add_argument("--json", action="store_true", help="输出机器可读 JSON")
    ap_.add_argument("--emit-profile", action="store_true", help="打印该 md 的实测值")
    args = ap_.parse_args()

    profile = json.loads(Path(args.profile).read_text(encoding="utf-8"))
    files: list[Path] = []
    for p in args.paths:
        files.extend(Path(m).resolve() for m in glob.glob(p)) if any(c in p for c in "*?[") else files.append(Path(p))

    results = []
    worst = "PASS"
    for f in files:
        doc = parse(f)
        if args.emit_profile:
            results.append({"file": str(f), "measured": measured(doc)})
            continue
        rows = check(doc, profile)
        statuses = {r["status"] for r in rows}
        st = "FAIL" if "FAIL" in statuses else ("WARN" if "WARN" in statuses else "PASS")
        worst = "FAIL" if st == "FAIL" else ("WARN" if st == "WARN" or worst == "WARN" else worst)
        results.append({"file": str(f), "measured": measured(doc), "rows": rows, "status": st})

    if args.json or args.emit_profile:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print(f"\n=== {Path(r['file']).name}  [{r['status']}]")
            m = r["measured"]
            print(f"    节 {m['sections']} · 页 {m['page_range'][0]}–{m['page_range'][1]} · "
                  f"{m['chars_han']} 汉字（{m['chars_per_page']}/页）· {m['images']} 图 · "
                  f"{m['quiz_items']} 题 · 时间码 {m['timestamps']}")
            for row in r["rows"]:
                mark = {"PASS": "OK  ", "WARN": "WARN", "SKIP": "SKIP", "FAIL": "FAIL"}[row["status"]]
                print(f"  [{mark}] {row['block']:<8} {row['detail']}")
        print(f"\nprofile: {args.profile}  policy: {'strict' if args.strict else 'warn-only（默认不阻断）'}")
        n_err = sum(1 for r in results for row in r["rows"] if row["status"] == "FAIL")
        n_warn = sum(1 for r in results for row in r["rows"] if row["status"] == "WARN")
        # 与 check_all.py 的 RESULT/HEADLINE 口径对齐（WARN 通过 RESULT: PASS + WARN 计数表达）
        print(f"检查 {len(results)} 篇讲解，ERROR {n_err}，WARN {n_warn}")
        if n_err:
            print(f"RESULT: FAIL（{n_err} 个 ERROR）")
        elif args.strict and n_warn:
            # strict 下 WARN 也算不通过，必须让 RESULT 行也变成 FAIL，否则被总门当 PASS
            print(f"RESULT: FAIL（0 个 ERROR，{n_warn} 个 WARN，strict 模式）")
        else:
            print("RESULT: PASS")
        print(f"结果: {worst}")

    if args.strict and worst != "PASS":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
