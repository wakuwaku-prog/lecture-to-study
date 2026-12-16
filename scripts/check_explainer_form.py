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

# 附录标题的序号前缀：`十、` `（十）` `10.` `10、`。附录常被写成 `## 十、速查表`，
# 不是章序号，判定附录前要先剥掉。
ORDINAL_PREFIX_RE = re.compile(
    r"^\s*(?:[一二三四五六七八九十百]+[、.．]|[（(]\s*[一二三四五六七八九十百]+\s*[）)]"
    r"|\d{1,2}[、.．])\s*"
)
# 章序号兜底：section_title_pattern 只描述「页段写在括号里」的理想形态，缺页段的
# 编号标题（L06「九、…（M6P）」「十一、…」）仍应算编号节。
NUMBERED_SECTION_RE = re.compile(r"^##\s*(?:[一二三四五六七八九十百]+、|\d{1,2}[、.])")
TABLE_SEP_RE = re.compile(r"^\|[\s\-:|]+\|$")
ORDERED_ITEM_RE = re.compile(r"^\d{1,2}[.)、]\s+")
# 待核实写成 callout 的形态（L06）：`> [!question]- 待核实（To verify）` + `> - ` 列表
PENDING_WORD_RE = re.compile(r"待核实|to\s+verify", re.I)
CALL_BULLET_RE = re.compile(r"^>\s*[-*+]\s+")
# 「内容块」类加粗小标题：每节都套同一个才判模板化；随堂小测/本段必须记住等结构件不算。
LIST_LABEL_RE = re.compile(r"清单|要点|速记|核心|记忆")
DEFAULT_MAINLINE = "本讲知识主线"
APPENDIX_QUANTIFIERS = ("一页", "本讲", "全课", "本节")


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
    # 版式统计（2026-12-13 新增）：用来查「整节堆成一段长文、没有表格/流程图/要点」
    par_lens: list[int] = field(default_factory=list)
    tables: int = 0
    mermaids: int = 0
    bullets: int = 0
    bullet_chars: int = 0
    table_chars: int = 0
    table_rows: int = 0
    label: str = ""
    # 知识块入口（2026-12-13, 1.3.0）：每节 / 每个 ### 小节的第一块是什么。
    # [("para", "第一段原文")] / [("table", "")] / [("img", "")] / [("fence", "")] /
    # [("bullet", "")] / [("call", "")] / [("quiz", "")]
    entry: list[tuple[str, str]] = field(default_factory=list)
    subs: list[tuple[str, list[tuple[str, str]]]] = field(default_factory=list)


APPENDIX_H2 = ("综合自测卷", "英中术语对照", "速查表", "待核实", "相关链接",
               "术语对照", "术语表", "本讲知识主线", "参考", "相关笔记", "课后回查")


def strip_ordinal_prefix(title: str) -> str:
    """剥掉 `## ` 标题前的序号前缀，用来认附录标题。

    支持 `十、`、`（十）`、`10.`、`10、` 四类前导；只剥一层，剥完去掉紧随的冒号。
    例：`十、一页速查表：12 个关键蛋白` → `一页速查表：12 个关键蛋白`。
    """
    return ORDINAL_PREFIX_RE.sub("", title, count=1).lstrip("：: 　").strip()


def appendix_kind(title: str) -> str:
    """把 `## …` 标题判成附录名（APPENDIX_H2 里的一项）；不是附录返回空串。

    先剥序号前缀（`## 十、速查表` → `速查表`），再容忍 `一页/本讲/全课/本节`
    这类量词前缀，所以 `## 十、一页速查表：12 个关键蛋白` 也认作速查表。
    """
    base = strip_ordinal_prefix(title)
    cands = [base]
    for q in APPENDIX_QUANTIFIERS:
        if base.startswith(q) and len(base) > len(q):
            cands.append(base[len(q):].lstrip("：: 　").strip())
    for cand in cands:
        for name in APPENDIX_H2:
            if cand.startswith(name):
                return name
    return ""


def count_pending_callout(doc: Doc, block: list[str]) -> None:
    """统计「待核实」callout 块内的条目（列表项与表格数据行）。

    Obsidian 折叠 callout 形态（L06）：
        > [!question]- 待核实（To verify）
        > - 课件 p6 只有标题、无正文 …
    只认 `[!question]` 与 `[!warning]` 两种 callout，且标题行或整块正文必须出现
    「待核实 / to verify」；块内的普通段落不计，表格跳过 `|---|` 分隔行与第一条表头行。
    """
    if not block:
        return
    m_call = CALLOUT_RE.match(block[0])
    if not m_call or m_call.group(1).lower() not in ("question", "warning"):
        return
    if not PENDING_WORD_RE.search("\n".join(block)):
        return
    header_seen = False
    for raw in block[1:]:
        s = re.sub(r"^\s*>\s?", "", raw).strip()
        if not s:
            continue
        if s.startswith("|"):
            if TABLE_SEP_RE.match(s):
                continue
            if not header_seen:
                header_seen = True
                continue
            doc.pending_items += 1
            doc.pending_by_form["callout"] += 1
        elif re.match(r"^[-*+]\s+", s):
            doc.pending_items += 1
            doc.pending_by_form["callout"] += 1


def section_title_pattern(profile: dict | None) -> re.Pattern:
    """取 profile 的 structure.section_title_pattern；缺省或写坏时退回内置 SECTION_RE。"""
    raw = ((profile or {}).get("structure") or {}).get("section_title_pattern")
    if isinstance(raw, str) and raw.strip():
        try:
            return re.compile(raw)
        except re.error:
            return SECTION_RE
    return SECTION_RE


def section_display_title(body: str) -> str:
    """章节标题文字：去掉 `## ` 与结尾的（p…）页段（页段另由 PAGE_RE 抽成 min/max）。"""
    return re.sub(r"\s*[（(][^（）()]*p\d+[^（）()]*[）)]\s*$", "", body).strip()


def quiz_marker_pattern(profile: dict | None) -> re.Pattern | None:
    """把 structure.per_section_quiz_marker 转成正则；`N` 是数量占位。

    `### 随堂小测：N 题` → `### 随堂小测：\\d+ 题`。
    该键缺省时返回 None，调用方退回旧的 `**随堂小测**` 包含判断（保证 H01 行为不变）。
    """
    raw = ((profile or {}).get("structure") or {}).get("per_section_quiz_marker")
    if not isinstance(raw, str) or not raw:
        return None
    pat = r"\d+".join(re.escape(part) for part in raw.split("N"))
    try:
        return re.compile(pat)
    except re.error:
        return None


def mainline_titles(profile: dict | None) -> list[str]:
    """profile 的主线节标题（structure.mainline_section，字符串或字符串数组）。

    「未定义」包括键不存在、null、空数组、空串——此时返回 []，检查器据此出 SKIP
    而不是 WARN，避免把「该课没有这一块」当成内容缺陷。
    """
    val = ((profile or {}).get("structure") or {}).get("mainline_section")
    if isinstance(val, str):
        return [val.strip()] if val.strip() else []
    if isinstance(val, (list, tuple)):
        return [str(v).strip() for v in val if str(v).strip()]
    return []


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
    cheatsheet_by_form: dict = field(
        default_factory=lambda: {"list": 0, "table": 0})
    pending_items: int = 0
    # 待核实的三种形态分开记：`## 待核实` 列表项 / 该节表格数据行 / callout 块内条目
    pending_by_form: dict = field(
        default_factory=lambda: {"section_list": 0, "section_table": 0, "callout": 0})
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


def parse(path: Path, profile: dict | None = None) -> Doc:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    lines = text.split("\n")
    doc = Doc(path=path, text=text)
    doc.frontmatter, start = parse_frontmatter(lines)

    # 结构口径全部来自 profile：节标题正则、随堂小测标记、主线节标题
    sec_re = section_title_pattern(profile)
    marker_re = quiz_marker_pattern(profile)
    ml_titles = mainline_titles(profile) or [DEFAULT_MAINLINE]

    cur: Section | None = None
    current_h2 = ""
    appendix = ""
    pending_header_pending = False
    call_block: list[str] = []
    in_comprehensive = False
    img_pending = False
    mermaid_open = False
    mermaid_closed_at = -1
    par_buf: list[str] = []
    in_table = False
    # 知识块入口跟踪（1.3.0）：scope 是当前「知识块」的第一块；pending_sub 记录它属于
    # 哪个 ### 小节（None 表示属于本节开头）。
    scope: list[tuple[str, str]] = []
    pending_sub: str | None = None

    def rec(kind: str, text: str = "") -> None:
        """记下当前知识块的第一块是什么（只记第一块，够用来查裸块开场）。"""
        if cur is not None and not scope:
            scope.append((kind, text.strip()[:400]))

    def close_scope() -> None:
        """把当前知识块的第一块归到所属的节或 ### 小节。"""
        nonlocal scope, pending_sub
        if cur is not None and scope:
            if pending_sub is not None:
                cur.subs.append((pending_sub, scope))
            elif not cur.entry:
                cur.entry = scope
        scope = []
        pending_sub = None

    def flush_par() -> None:
        """把缓冲区里的一串正文行收成一段，记长度供「长段落」检查。

        空行、标题、表格、列表、引用、图片、公式块都是段落边界。少于 12 个汉字的
        碎片（「示例：」「来源：」这类引导语）不算独立段落，避免被当成短文或长文。
        """
        nonlocal par_buf
        if cur is not None and par_buf:
            joined = "".join(par_buf).strip()
            n = len(HAN.findall(joined))
            if n >= 12:
                cur.par_lens.append(n)
                rec("para", joined)
        par_buf = []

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
            rec("call")

        if stripped.startswith("```mermaid") or stripped.startswith("~~~mermaid"):
            doc.has_mermaid = True
            mermaid_open = True
            rec("fence")
            if cur is not None:
                cur.mermaids += 1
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

        if line.startswith("## ") and not line.startswith("### "):
            # 换到新的 ## 之前，先把一个还没收尾的 callout 块结掉
            flush_par()
            close_scope()
            in_table = False
            count_pending_callout(doc, call_block)
            call_block = []
            body = line[3:].strip()
            current_h2 = body
            kind = appendix_kind(body)
            m2 = sec_re.match(line)
            if m2:
                appendix = ""
                in_comprehensive = False
                # 页段一律用 PAGE_RE 抽（profile 的正则未必留捕获组）
                pages = [int(x) for x in PAGE_RE.findall(body)]
                rng = (min(pages), max(pages)) if pages else (0, 0)
                cur = Section(len(doc.sections) + 1, section_display_title(body), rng)
                doc.sections.append(cur)
            elif kind:
                appendix = kind
                in_comprehensive = kind == "综合自测卷"
                pending_header_pending = True
                cur = None
            elif NUMBERED_SECTION_RE.match(line):
                # 兜底：profile 的正则只描述「页段写在括号里」的理想形态；L06 的
                # 「九、…（M6P）」「十一、…」没有页段，仍是编号节，页码记 (0,0)。
                appendix = ""
                in_comprehensive = False
                pages = [int(x) for x in PAGE_RE.findall(body)]
                rng = (min(pages), max(pages)) if pages else (0, 0)
                cur = Section(len(doc.sections) + 1, section_display_title(body), rng)
                doc.sections.append(cur)
            else:
                appendix = ""
                in_comprehensive = False
                # 未编号节：仍按页段统计，用来诊断「节标题不合规」
                pages = [int(x) for x in PAGE_RE.findall(body)]
                if pages:
                    cur = Section(len(doc.sections) + 1, section_display_title(body),
                                  (min(pages), max(pages)), numbered=False)
                    doc.sections.append(cur)
                else:
                    cur = None
            if any(body.startswith(t) for t in ml_titles):
                doc.has_mainline = True
            continue

        # 知识块（### 小节）：小节标题本身不算内容块；它的第一块单独记，供入口检查。
        if stripped.startswith("### "):
            flush_par()
            in_table = False
            if cur is not None:
                close_scope()
                pending_sub = stripped[4:].strip()
                cur.han += len(HAN.findall(line))
                cur.timestamps += len(TS_RE.findall(line))
                if marker_re is not None:
                    if marker_re.search(stripped):
                        cur.has_marker = True
                    else:
                        cur.subheads += 1
                elif "**随堂小测**" in stripped:
                    cur.has_marker = True
                else:
                    cur.subheads += 1
            continue

        # 版式切分：空行/列表/表格/引用/图片/公式/测题都是段落边界；表格与列表单独
        # 计数，供「每节要有可视化块、不要整节堆长段」的检查使用。
        if not stripped:
            flush_par()
            in_table = False
        elif re.match(r"^[-*+]\s+", stripped):
            flush_par()
            in_table = False
            rec("bullet")
            if cur is not None and not stripped.startswith(("- (", "* (", "- [ ]", "* [ ]")):
                cur.bullets += 1
                cur.bullet_chars += len(HAN.findall(stripped))
        elif stripped.startswith("|"):
            flush_par()
            if cur is not None:
                rec("table")
                if not in_table:
                    cur.tables += 1
                if not TABLE_SEP_RE.match(stripped):
                    cur.table_rows += 1
                    cur.table_chars += len(HAN.findall(stripped))
            in_table = True
        elif stripped.startswith((">", "![", "```", "~~~")) \
                or QUIZ_ITEM_RE.match(stripped) or ORDERED_ITEM_RE.match(stripped):
            flush_par()
            in_table = False
            if cur is not None and ORDERED_ITEM_RE.match(stripped):
                cur.bullets += 1
                cur.bullet_chars += len(HAN.findall(stripped))
        else:
            in_table = False
            par_buf.append(stripped)
            if cur is not None and not cur.label:
                mm_label = re.fullmatch(r"\*\*([^*]{2,12})\*\*", stripped)
                if mm_label:
                    cur.label = mm_label.group(1)

        if appendix == "英中术语对照":
            if stripped.startswith("|") and not TABLE_SEP_RE.match(stripped) \
                    and "English" not in stripped:
                doc.glossary_rows += 1
        elif appendix == "速查表":
            # 表格形态（H01：`| 想判断 | 看什么 |`）与列表形态（L06：18 条 `- `）都算行
            if stripped.startswith("|"):
                if not TABLE_SEP_RE.match(stripped) and "想判断" not in stripped:
                    doc.cheatsheet_rows += 1
                    doc.cheatsheet_by_form["table"] += 1
            elif stripped.startswith(("- ", "* ")) or ORDERED_ITEM_RE.match(stripped):
                if not stripped.startswith("- [ ]"):
                    doc.cheatsheet_rows += 1
                    doc.cheatsheet_by_form["list"] += 1
        elif appendix == "待核实":
            if stripped.startswith(("- ", "* ", "- [ ]", "* [ ]")):
                doc.pending_items += 1
                doc.pending_by_form["section_list"] += 1
            elif stripped.startswith("|"):
                # 表头 = 进入本节后遇到的第一条 | 行；`|---|` 分隔行一律不计
                if TABLE_SEP_RE.match(stripped):
                    pass
                elif pending_header_pending:
                    pending_header_pending = False
                else:
                    doc.pending_items += 1
                    doc.pending_by_form["section_table"] += 1
        elif appendix == "相关链接":
            if stripped.startswith(("- ", "* ")):
                doc.related_items += 1

        # 待核实也可能写成 Obsidian callout（L06：`> [!question]- 待核实（To verify）`）。
        # callout 必须先整块缓冲：「待核实」可能只出现在正文里，而 [!warning] 也有待核实表。
        if CALLOUT_RE.match(line):
            count_pending_callout(doc, call_block)
            call_block = [line]
        elif call_block:
            if stripped.startswith(">"):
                call_block.append(line)
            elif stripped:
                count_pending_callout(doc, call_block)
                call_block = []

        if cur is not None:
            cur.han += len(HAN.findall(line))
            if marker_re is not None:
                # profile 给了 per_section_quiz_marker（如 `### 随堂小测：N 题`）→ 按正则认
                if marker_re.search(stripped):
                    cur.has_marker = True
            elif "**随堂小测**" in stripped:
                # 没给该键时退回旧口径，保证既有的 `**随堂小测**` 稿不受影响
                cur.has_marker = True
            cur.timestamps += len(TS_RE.findall(line))

            imgs = list(IMG_RE.finditer(line))
            if imgs:
                rec("img")
                cur.images += len(imgs)
                for im in imgs:
                    w = WIDTH_RE.search(im.group(1) + "]]")
                    if w:
                        doc.image_widths.append(int(w.group(1)))
                img_pending = True

            if QUIZ_ITEM_RE.match(stripped):
                rec("quiz")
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

    flush_par()
    close_scope()
    # 文末最后一个 callout 块可能没有后续非空行来触发收尾
    count_pending_callout(doc, call_block)
    return doc


def measured(doc: Doc) -> dict:
    secs = doc.sections
    # 页码统计只取真正标了页段的节：抽不到页码的编号节记为 (0,0)，不能把下限拉到 0
    paged = [s for s in secs if s.pages[1] > 0]
    pages_lo = min((s.pages[0] for s in paged), default=0)
    pages_hi = max((s.pages[1] for s in paged), default=0)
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
        "paragraphs": sum(len(s.par_lens) for s in secs),
        "max_paragraph_chars": max((max(s.par_lens) for s in secs if s.par_lens), default=0),
        "tables": sum(s.tables for s in secs),
        "section_mermaids": sum(s.mermaids for s in secs),
        "bullets": sum(s.bullets for s in secs),
        "section_layout": [
            {"char": s.han, "pars": len(s.par_lens),
             "max_par": max(s.par_lens) if s.par_lens else 0,
             "tables": s.tables, "mermaid": s.mermaids, "bullets": s.bullets,
             "bullet_ratio": round(s.bullet_chars / s.han, 2) if s.han else 0,
             "table_ratio": round(s.table_chars / s.han, 2) if s.han else 0,
             "table_rows": s.table_rows}
            for s in secs
        ],
        "glossary_rows": doc.glossary_rows,
        "cheatsheet_rows": doc.cheatsheet_rows,
        "cheatsheet_by_form": doc.cheatsheet_by_form,
        "cheatsheet_form": "+".join(k for k, v in doc.cheatsheet_by_form.items() if v) or "none",
        "pending_items": doc.pending_items,
        "pending_by_form": doc.pending_by_form,
        "pending_form": "+".join(k for k, v in doc.pending_by_form.items() if v) or "none",
        "related_items": doc.related_items,
        "comprehensive_quiz": doc.comp_quiz,
    }


def check(doc: Doc, profile: dict) -> list[dict]:
    narr = profile.get("narrative") or {}
    rows: list[dict] = []
    st = profile.get("structure", {})
    dn = profile.get("density", {})
    im = profile.get("images", {})
    qz = profile.get("quiz", {})
    ap = profile.get("appendices", {})
    ev = profile.get("evidence", {})
    m = measured(doc)
    secs = doc.sections
    # 缺标记时提示用 profile 自己的写法（H01 是 **随堂小测**，L## 是 ### 随堂小测：N 题）
    marker_text = st.get("per_section_quiz_marker") or "**随堂小测**"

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
    ml_titles = mainline_titles(profile)
    if not ml_titles:
        # profile 没定义主线节 → 这一项无从判断，SKIP 而不是判 WARN（不计入 PASS）
        add("知识主线", "SKIP",
            "该 profile 未定义主线节（structure.mainline_section 缺失 / null / 空数组），"
            "本行 SKIP，不计入 PASS")
    else:
        problems = []
        caption_required = st.get("mainline_caption_after_mermaid", True)
        if not doc.has_mainline:
            problems.append(f"缺「## {ml_titles[0]}」")
        if st.get("mainline_requires") and "mermaid" in st["mainline_requires"] \
                and not doc.has_mermaid:
            problems.append("缺 mermaid 主线图")
        if caption_required and not doc.mainline_caption:
            problems.append("主线图后缺一句话图注")
        add("知识主线", "WARN" if problems else "PASS",
            "；".join(problems) or "主线两段 + 口诀 + 证据边界 + Mermaid + 图注")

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
            problems.append(f"第 {s.idx} 节缺 {marker_text}")
    add("节结构", "WARN" if problems else "PASS",
        "；".join(problems) or f"{len(secs)} 节均含 ### 小节与随堂小测")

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

    # 4b. 版式（可读性）：不规定每节必须凑齐表格/流程图/要点——形式由知识类型决定
    #      （对比→表、时序→流程图、可枚举项→要点、机制推理→短段落）。这里只抓两类
    #      反模式：① 单段过长（堆在一段里讲不清）；② 整节清单化（机制被拆成碎条目）。
    lay = profile.get("layout") or {}
    if not lay:
        add("版式（可读性）", "SKIP", "该 profile 未定义 layout 段（旧版 profile），本行不计入 PASS")
    else:
        problems = []
        mpc = lay.get("max_paragraph_chars", 0) or 0
        if mpc:
            long_secs = []
            for i, s in enumerate(secs):
                long = [n for n in s.par_lens if n > mpc]
                if long:
                    long_secs.append(f"第{i+1}节{len(long)}段（最长{max(long)}字）")
            if long_secs:
                problems.append(f"长段落 >{mpc} 字：" + "、".join(long_secs))
        lrmax = lay.get("list_ratio_max", 0) or 0
        lrmin = lay.get("list_min_bullets", 1) or 1
        if lrmax:
            washed = []
            for i, s in enumerate(secs):
                if not s.han or s.bullets < lrmin:
                    continue
                ratio = s.bullet_chars / s.han
                if ratio >= lrmax:
                    washed.append(f"第{i+1}节{s.bullets}条占{round(ratio * 100)}%")
            if washed:
                problems.append("整节清单化（机制应写成连贯段落）：" + "、".join(washed))
        pw = lay.get("prose_wall") or {}
        pmin, pchars = pw.get("min_paragraphs", 0) or 0, pw.get("min_chars", 0) or 0
        if pmin and pchars:
            walls = []
            for i, s in enumerate(secs):
                if s.tables or s.mermaids:
                    continue
                if len(s.par_lens) >= pmin and min(s.par_lens) > pchars:
                    walls.append(f"第{i+1}节{len(s.par_lens)}段均>{pchars}字")
            if walls:
                problems.append("长段堆叠且无表/流程图：" + "、".join(walls))
        # 兼容 1.1.0 profile 的旧规则（强制每节有结构化块）
        types = lay.get("visual_per_section_types") or []
        bmin = lay.get("bullets_per_section_min", 0) or 0
        if types:
            bare = []
            for i, s in enumerate(secs):
                have = {"table": s.tables > 0,
                        "mermaid": s.mermaids > 0,
                        "image": s.images > 0,
                        "bullets": bool(bmin) and s.bullets >= bmin}
                if not any(have.get(t, False) for t in types):
                    bare.append(f"第{i+1}节")
            if bare:
                problems.append("缺结构化块（" + "/".join(types) + "）：" + "、".join(bare))
        mix = "/".join(str(round(s.bullet_chars / s.han * 100)) if s.han else "-" for s in secs)
        rr = lay.get("repeat_label_ratio_max", 0) or 0
        if rr and len(secs) >= 3:
            counts: dict[str, int] = {}
            for s in secs:
                # 只盯「内容块」类标签（要点清单/速记/核心要点…）；「随堂小测」「本段必须
                # 记住」这类是标准结构件，出现在每节是体例要求，不算模板化。
                if s.label and LIST_LABEL_RE.search(s.label):
                    counts[s.label] = counts.get(s.label, 0) + 1
            need = max(3, int(len(secs) * rr + 0.999))
            bad = [f"「{k}」{v} 节" for k, v in counts.items() if v >= need]
            if bad:
                problems.append("节内结构模板化（每节套同一个内容块）：" + "、".join(bad))
        add("版式（可读性）", "WARN" if problems else "PASS",
            "；".join(problems) or f"无 >{mpc} 字长段；{m['tables']} 表 / "
                                   f"{m['section_mermaids']} 流程图 / {m['bullets']} 条要点；"
                                   f"各节要点占比 {mix}%")

    # 4c. 知识块入口（2026-12-13, 1.3.0）：每个知识块要「有名字、有引入」。
    #      名字 = 节/小节标题本身说明了讲什么；引入 = 进入形式块之前先有一句交代
    #      （要解决的问题，或这一段从哪来、要回答什么）。引入不强制写成问句：
    #      一句陈述性的引导同样算引入；只抓「标题无名字」和「直接甩出表格/图/要点」。
    en = profile.get("entry") or {}
    if not en:
        add("知识块入口（名字与引入）", "SKIP", "该 profile 未定义 entry 段（旧版 profile），本行不计入 PASS")
    else:
        KIND_ZH = {"table": "表格", "img": "图片", "fence": "流程图", "quiz": "题目",
                   "call": "callout", "bullet": "要点列表", "para": "段落"}
        lead = en.get("section_lead") or {}
        lmin = lead.get("min_chars", 12) or 0
        exempt = en.get("section_lead_exempt") or []
        naked = en.get("naked_kinds") or ["table", "img", "fence", "quiz", "call", "bullet"]
        submin = en.get("subheading_min_chars", 4) or 0
        banned = en.get("subheading_banned_words") or []
        sub_ex = re.compile(en.get("sub_exempt_pattern") or r"随堂小测|答案|解析")

        problems: list[str] = []
        ok_blocks = 0
        used_first: set[tuple[int, str]] = set()

        def check_block(scope_title: str, entry, tail: str) -> None:
            """判一个知识块的入口；合规则计一次。"""
            nonlocal ok_blocks
            kind, text = (entry[0] if entry else ("", ""))
            if kind == "para":
                n = len(HAN.findall(text))
                if lmin and n < lmin:
                    problems.append(f"{tail}「{scope_title}」引入过短（{n} 字 < {lmin}）")
                else:
                    ok_blocks += 1
            elif kind in naked:
                problems.append(f"{tail}「{scope_title}」直接以{KIND_ZH.get(kind, kind)}开场，"
                                f"前面没有一句引入")
            elif not kind:
                problems.append(f"{tail}「{scope_title}」没有名字也没有引入")
            else:
                problems.append(f"{tail}「{scope_title}」没有引入")

        for i, s_ in enumerate(secs):
            if any(t in s_.title for t in exempt):
                continue
            tail = f"第{i+1}节"
            if s_.entry:
                check_block(s_.title, s_.entry, tail)
            else:
                # 节标题后直接进 ### 小节：名字与引入交给第一个小节承担
                first = next(((t, e) for t, e in s_.subs if not sub_ex.search(t)), None)
                if first:
                    used_first.add((i, first[0]))
                    check_block(first[0], first[1], tail)
                else:
                    problems.append(f"{tail}「{s_.title}」没有名字也没有引入")
            for title, sub_entry in s_.subs:
                if sub_ex.search(title) or (i, title) in used_first:
                    continue
                hn = len(HAN.findall(title))
                if submin and hn < submin:
                    problems.append(f"{tail}小节「{title}」标题太短（{hn} 字）")
                elif title.strip() in banned:
                    problems.append(f"{tail}小节「{title}」是泛称（缺名字）")
                check_block(title, sub_entry, f"{tail}小节")
        add("知识块入口（名字与引入）", "WARN" if problems else "PASS",
            "；".join(problems) or f"{ok_blocks} 个知识块均有名字，且在表格/图/要点之前有一句引入")

    # 4c2. 行文逻辑（2026-12-13, 1.5.1）：先摆问题，再用连贯论证推进；禁止模板式引导句。
    #      判两件可判的事：① 文中是否出现填空骨架句（「这段要回答的是」「合上讲义，你能
    #      说出」这类把内容往槽位里塞的句式）；② 每个编号节的第一段有没有先交代本节要
    #      解决的问题（问题/为什么/是否/取决于…任一提示词，或首段以问号收尾）。
    pr = profile.get("prose") or {}
    problems = []
    for phrase in (pr.get("template_phrases") or [
            "这段要回答的是", "本段要回答的是", "合上讲义", "这一段的要点",
            "你能说出", "下面我们看", "这里要强调的是"]):
        cnt = doc.text.count(phrase)
        if cnt:
            problems.append(f"模板式引导句「{phrase}」{cnt} 处")
    if pr.get("require_problem_lead"):
        cue = re.compile(pr.get("problem_cue_pattern") or
                         r"问题|为什么|是否|能不能|取决于|关键|要弄清|先问|难点"
                         r"|如何|怎样|哪一侧|哪一层|才算|还是")
        nolead = []
        for i, s_ in enumerate(secs):
            first = s_.entry[0] if s_.entry else None
            if first is None and s_.subs:
                first = s_.subs[0][1][0] if s_.subs[0][1] else None
            if first is None:
                nolead.append(f"第{i+1}节")
                continue
            kind, text = first
            head = text.strip()
            if kind != "para" or not (
                    cue.search(head[:300]) or head[:300].rstrip().endswith(("？", "?"))):
                nolead.append(f"第{i+1}节")
        if nolead:
            problems.append("未先摆出本节要解决的问题：" + "、".join(nolead))
    if pr:
        add("行文逻辑（连贯论证）", "WARN" if problems else "PASS",
            "；".join(problems) or "无模板式引导句，各节首段均先交代要解决的问题")

    # 4d. 图文结合：每张图都要被讲（定位 → 读符号 → 得读数 → 连结论）
    problems = []
    if m["images"]:
        loc_re = re.compile(
            r"左列|右列|左侧|右侧|上半|下半|上方|下方|上排|下排|中间|中央|边缘|深处"
            r"|箭头|标号|曲线|虚线|实线|横轴|纵轴|横坐标|纵坐标|色块|深色|浅色"
            r"|第一管|第二管|第三管|第一行|第二行|流程|自上而下|自左|第一段|分支"
            r"|节点|阴影|放大|嵌在|外圈|内圈|两端|环路|虚线框|右端|左端|顶行|底行")
        CCL_RE = re.compile(r"所以|因此|这说明|表明|可见|结论|意味着|才谈得上|才知道|说明")
        lines = doc.text.splitlines()
        cur_title = "正文"
        sec_i = 0
        bad: dict[int, dict] = {}
        for idx, ln in enumerate(lines):
            st = ln.strip()
            if NUMBERED_SECTION_RE.match(st):
                sec_i += 1
                cur_title = re.sub(r"^##\s*", "", st)
                cur_title = strip_ordinal_prefix(cur_title) or "本节"
                continue
            if not IMG_RE.search(st):
                continue
            if sec_i == 0:  # 开篇 hero 图不计入（没有知识块可挂）
                continue
            j = idx + 1
            buf: list[str] = []
            while j < len(lines):
                s2 = lines[j].strip()
                if (NUMBERED_SECTION_RE.match(s2) or s2.startswith("## ")
                        or s2.startswith("### ") or IMG_RE.search(s2)):
                    break
                if s2 and not (s2.startswith("*") and CAPTION_SRC_RE.search(s2)):
                    buf.append(s2)
                j += 1
            body = re.sub(r"[*_`>#\[\]|!\-\u2014]+", " ", "\n".join(buf))
            h = len(HAN.findall(body))
            rec = bad.setdefault(sec_i, {"title": cur_title, "short": 0,
                                         "noloc": 0, "noccl": 0, "n": 0})
            rec["n"] += 1
            if h < narr.get("image_read_min_han", 40):
                rec["short"] += 1
            elif not loc_re.search(body):
                rec["noloc"] += 1
            elif not CCL_RE.search(body):
                rec["noccl"] += 1
        for _, rec in sorted(bad.items()):
            if not (rec["short"] or rec["noloc"] or rec["noccl"]):
                continue
            parts = []
            if rec["short"]:
                parts.append(f"{rec['short']} 处图后无读图文字（<{narr.get('image_read_min_han', 40)} 汉字）")
            if rec["noloc"]:
                parts.append(f"{rec['noloc']} 处读图未指认部位")
            if rec["noccl"]:
                parts.append(f"{rec['noccl']} 处读图只列事实没给结论（缺「所以/这说明」）")
            problems.append(f"「{rec['title']}」{'、'.join(parts)}")
        add("图文结合（每张图都要被讲）", "WARN" if problems else "PASS",
            "；".join(problems) or f"{m['images']} 张图后均有定位 + 读数的读图文字")

    # 4e. 关键词中英对照：开头 5–8 行 中文 / English / 一句话
    problems = []
    lines = doc.text.splitlines()
    first_sec = next((i for i, ln in enumerate(lines)
                      if NUMBERED_SECTION_RE.match(ln.strip())), None)
    n_rows = 0
    gloss: list[tuple[str, str]] = []
    if first_sec is not None:
        hdr_ok = False
        for ln in lines[:first_sec]:
            st = ln.strip()
            if not st.startswith("|"):
                continue
            cells = [c.strip() for c in st.strip("|").split("|")]
            if not hdr_ok:
                joined = " ".join(cells)
                if "中" in joined and re.search(r"English|英文", joined):
                    hdr_ok = True
                continue
            if TABLE_SEP_RE.match(st):
                continue
            if hdr_ok and any(cells):
                n_rows += 1
                if len(cells) >= 2 and cells[0] and re.search(r"[A-Za-z]", cells[1]):
                    gloss.append((re.sub(r"[（(].*?[）)]", "", cells[0]).strip(), cells[1]))
    t_lo, t_hi = (narr.get("terms_rows") or [5, 8])[:2]
    if n_rows < t_lo:
        problems.append(f"开头术语表 {n_rows} 行（需 {t_lo}–{t_hi} 行：中文 / English / 一句话）")
    add("关键词中英对照（开头术语表）", "WARN" if problems else "PASS",
        "；".join(problems) or "开头有关键词中英对照表")

    # 4f. 术语首现中英对照（1.5.2）：开头术语表只是索引，正文里每个专业词**第一次出现**
    #     必须写成「中文（English）」，读者顺着读就能对上英文；只查开头表等于没查。
    #     两处都查：开头关键词表 + 文末「英中术语对照」全表。
    problems = []
    body_lines = [ln for ln in lines[(first_sec or 0):]
                  if ln.strip() and not re.match(r"^(\||#|!\[\[|\*p\d|\*\*?p\d|>|~~~|```)", ln.strip())]
    body = "\n".join(body_lines)
    tail_gloss: list[tuple[str, str]] = []
    for i, ln in enumerate(lines):
        if i < (first_sec or 0):
            continue
        if not re.match(r"^##\s*.*(术语|glossar|Glossar)", ln.strip(), re.I):
            continue
        for ln2 in lines[i + 1:]:
            st = ln2.strip()
            if st.startswith("## "):
                break
            if not st.startswith("|"):
                continue
            cells = [c.strip() for c in st.strip("|").split("|")]
            if len(cells) >= 2 and cells[0] and re.search(r"[A-Za-z]", cells[1]) \
               and cells[0] not in ("中文", "术语", "词", "英文") and cells[1] not in ("English",):
                if not re.match(r"^[-\s|]+$", cells[0]):
                    tail_gloss.append((re.sub(r"[（(].*?[）)]", "", cells[0]).strip(), cells[1]))

    def _norm(x: str) -> str:
        return re.sub(r"[^a-z0-9]", "", x.lower())

    def _has_en(seg: str, en: str) -> bool:
        if re.search(r"[（(]\s*" + re.escape(en), seg, re.I):
            return True
        ne = _norm(en)[:12]
        for m in re.finditer(r"[（(]\s*([^）)]{2,40})[）)]", seg):
            got = _norm(m.group(1))[:12]
            if got and len(ne) >= 5 and (got == ne or got.startswith(ne) or ne.startswith(got)):
                return True
        return False

    seen: set[str] = set()
    missing: list[str] = []
    for zh, en in gloss + tail_gloss:
        en0 = en.split("/")[0].split("(")[0].strip()
        key = zh + "|" + _norm(en0)
        if not zh or not en0 or key in seen:
            continue
        seen.add(key)
        idx = body.find(zh)
        if idx < 0:
            missing.append(f"{zh}（{en0}）未在正文段落出现")
            continue
        seg = body[idx: idx + len(zh) + 40]
        if not _has_en(seg, en0):
            missing.append(f"{zh}（{en0}）")
    if missing:
        problems.append("正文首现未带英文：" + "、".join(missing[:8]) +
                        (f" 等 {len(missing)} 个" if len(missing) > 8 else ""))
    add("术语首现中英对照（随文）", "WARN" if problems else "PASS",
        "；".join(problems) or f"{len(seen)} 个术语均在正文首现处带英文")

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
        doc = parse(f, profile)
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
