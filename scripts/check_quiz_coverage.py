#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""题库概念标签反查（最低线）：题库的 tags 在讲解正文里有没有对应内容。

用途：**只筛最低线**——某个概念在正文完全没露面。注意：「标签命中」不等于「讲到」；
真正的标准是读完这段能不能把题推出来（机制、读数、条件、边界），这只能人/代理逐题核。
检查粒度是**概念标签**，
不是逐词比对——中文笔记以中文术语为主，英文标签要靠术语对照表桥接，
桥不上的标签单独列出交人判断。范式见 `references/03-explainer.md` §1.10。

判定一个标签「已讲」：满足任一条
  1. 标签原文或其中一个词（≥4 字母）出现在笔记里；
  2. 标签词能通过笔记的「英中术语对照」表映射到中文，且该中文出现在笔记里；
  3. 标签的中文名（若题库给了 `zh` 字段）出现在笔记里。
否则列为「未桥接」——需人工判断是真缺，还是笔记用了别的说法。

用法：
    python check_quiz_coverage.py --vault <库根> --lecture <讲解 md> --bank <题库 json>
    python check_quiz_coverage.py --vault <库根> --auto        # 按目录名自动配对

退出码：0（warn-only）；--strict 时有未桥接标签→退出码 1。
"""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

EN_TOKEN = re.compile(r"[A-Za-z][A-Za-z\-]{2,}")
WORD_SPLIT = re.compile(r"[-_ ]")


def load_bank(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(data, list):
        return data
    for key in ("items", "questions", "bank"):
        if isinstance(data.get(key), list):
            return data[key]
    raise SystemExit(f"题库结构不识别：{path}（顶层键 {list(data)[:8]}）")


def parse_glossary(md: str) -> dict[str, str]:
    """从 `| 中文 | English |` 两列表里抽出 en→zh 桥接词。"""
    out: dict[str, str] = {}
    for line in md.splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        zh, en = cells[0], cells[1]
        if not re.fullmatch(r"[A-Za-z][A-Za-z /()\-]{2,}", en):
            continue
        if not zh or set(zh) <= set("-: "):
            continue
        for w in EN_TOKEN.findall(en):
            out.setdefault(w.lower(), zh)
        for abbr in re.findall(r"\(([A-Z][A-Za-z0-9\-]{1,12})\)", en):
            out.setdefault(abbr.lower(), zh)
    return out


def tag_covered(tag: str, zh_hint: str, md: str, md_lower: str,
                gloss: dict[str, str]) -> bool:
    if tag.lower() in md_lower:
        return True
    if zh_hint and zh_hint in md:
        return True
    for w in [x for x in WORD_SPLIT.split(tag.lower()) if len(x) >= 4]:
        if w in md_lower:
            return True
        zh = gloss.get(w)
        if zh and zh in md:
            return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", required=True)
    ap.add_argument("--lecture")
    ap.add_argument("--bank")
    ap.add_argument("--auto", action="store_true",
                    help="按目录名自动配对（每课取「全课讲解」md + 同目录「题库.json」）")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    vault = Path(args.vault).resolve()
    pairs: list[tuple[Path, Path]] = []
    if args.auto:
        for lecture in sorted(vault.rglob("*全课讲解*.md")):
            if "_backup" in lecture.parts or "_讲解体例" in lecture.name:
                continue
            banks = [p for p in lecture.parent.glob("*题库*.json")]
            if banks:
                pairs.append((lecture, banks[0]))
    else:
        if not (args.lecture and args.bank):
            ap.error("需要 --lecture 与 --bank（或用 --auto）")
        pairs.append((Path(args.lecture), Path(args.bank)))

    total_bad = 0
    report = []
    for lecture, bank in pairs:
        md = lecture.read_text(encoding="utf-8-sig", errors="replace")
        md_lower = md.lower()
        gloss = parse_glossary(md)
        items = load_bank(bank)
        tag_items: dict[str, list[str]] = defaultdict(list)
        tag_zh: dict[str, str] = {}
        untagged = 0
        for it in items:
            tags = [str(t) for t in (it.get("tags") or []) if str(t).strip()]
            if not tags:
                untagged += 1
            for t in tags:
                tag_items[t].append(str(it.get("id", "?")))
                zh = it.get(f"tag_zh_{t}") or it.get("tag_zh")
                if isinstance(zh, str):
                    tag_zh.setdefault(t, zh)
        missing = []
        for t, ids in sorted(tag_items.items()):
            if tag_covered(t, tag_zh.get(t, ""), md, md_lower, gloss):
                continue
            missing.append({"tag": t, "items": ids})
        total_bad += len(missing)
        report.append({
            "lecture": str(lecture.relative_to(vault)) if lecture.is_relative_to(vault) else str(lecture),
            "bank": bank.name,
            "items": len(items),
            "tags": len(tag_items),
            "glossary": len(gloss),
            "untagged_items": untagged,
            "missing": missing,
        })
        if not args.json:
            print(f"{'待判' if missing else 'PASS'}  {lecture.name}  "
                  f"题库 {len(items)} 题 / {len(tag_items)} 个标签 / 未桥接 {len(missing)} 个"
                  f"（术语桥接 {len(gloss)} 条{'；无标签题 %d' % untagged if untagged else ''}）（{bank.name}）")
            for m in missing:
                print(f"    - {m['tag']}  ← {', '.join(m['items'])}")
            if len(missing) > 40:
                print(f"    … 另 {len(missing) - 40} 个")

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"\n共 {len(pairs)} 组；未桥接标签 {total_bad} 个")
        print("提示：未桥接≠没讲（笔记可能用了别的说法）；逐条对照正文，缺的补正文、改题或标注待核实（§1.10）。")
    if args.strict and total_bad:
        return 1
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
