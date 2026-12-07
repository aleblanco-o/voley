#!/usr/bin/env python3
"""
Static Reference Hub Generator for Voley DE (SSOT: research.md -> docs/index.html)
100% Python 3.11+ stdlib — English UI, Flexoki + Helvetica theme, zero data loss assertions.
Usage:
  python3 scripts/build_site.py          # builds docs/index.html
  python3 scripts/build_site.py --check  # verifies docs/index.html is up to date
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESEARCH_MD = ROOT / "research.md"
OUT_HTML = ROOT / "docs" / "index.html"

STOP_DOING_PREFIXES = ("H", "K", "L", "J")
STOP_DOING_EXACT = {
    "G12", "G13", "G14", "D16", "D17", "D20", "F12", "F13",
    "A16", "A17", "A18", "E14",
}


def slugify(text: str) -> str:
    s = text.lower()
    s = re.sub(r"`|\*|_", "", s)
    s = re.sub(r"[^a-z0-9äöüß]+", "-", s).strip("-")
    return s or "sec"


def render_inline(text: str, link_ids: set[str] | None = None) -> str:
    placeholders: list[str] = []

    def stash(html_frag: str) -> str:
        idx = len(placeholders)
        placeholders.append(html_frag)
        return f"\x00PH{idx}\x00"

    def repl_code(m: re.Match[str]) -> str:
        raw = m.group(1)
        esc = html.escape(raw)
        if link_ids and raw in link_ids:
            return stash(f'<a href="#feat-{html.escape(raw)}" class="id-ref">{esc}</a>')
        return stash(f"<code>{esc}</code>")

    text = re.sub(r"`([^`]+)`", repl_code, text)

    def repl_link(m: re.Match[str]) -> str:
        label_raw, url_raw = m.group(1), m.group(2).strip()
        label_html = render_inline(label_raw, link_ids=None)
        esc_url = html.escape(url_raw, quote=True)
        if url_raw.startswith(("http://", "https://")):
            return stash(f'<a href="{esc_url}" target="_blank" rel="noopener noreferrer">{label_html}</a>')
        return stash(f'<a href="{esc_url}">{label_html}</a>')

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", repl_link, text)

    text = text.replace("<br>", stash("<br>")).replace("<br/>", stash("<br>"))
    text = re.sub(r"<del[^>]*>(.*?)</del>", lambda m: stash(f"<del>{html.escape(m.group(1))}</del>"), text)
    text = re.sub(r"<ins[^>]*>(.*?)</ins>", lambda m: stash(f"<ins>{html.escape(m.group(1))}</ins>"), text)

    text = html.escape(text)
    text = text.replace(r"\$", "$")
    text = text.replace(r"$\sqrt{E}$", "√E")

    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+?)\*(?!\*)", r"<em>\1</em>", text)

    if link_ids:
        sorted_ids = sorted(link_ids, key=len, reverse=True)
        id_pat = re.compile(r"\b(" + "|".join(re.escape(i) for i in sorted_ids) + r")\b")
        text = id_pat.sub(lambda m: f'<a href="#feat-{m.group(1)}" class="id-ref">{m.group(1)}</a>', text)

    for idx, frag in enumerate(placeholders):
        text = text.replace(f"\x00PH{idx}\x00", frag)
    return text


def split_md_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def is_table_sep(line: str) -> bool:
    s = line.strip()
    if not s.startswith("|"):
        return False
    cells = split_md_row(s)
    return bool(cells) and all(re.match(r"^:?-{2,}:?$", c.replace(" ", "")) for c in cells)


def md_to_html(
    md_text: str,
    *,
    link_ids: set[str] | None = None,
    table_id: str | None = None,
    table_class: str = "data-table",
    tall_table: bool = False,
    heading_offset: int = 0,
    row_anchor_prefix: str | None = None,
) -> str:
    lines = md_text.splitlines()
    out: list[str] = []
    i = 0
    n = len(lines)
    assigned_table_id = False

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped or stripped == "---":
            i += 1
            continue

        if stripped.startswith("```"):
            lang = stripped[3:].strip().lower()
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            code_body = "\n".join(buf)
            if lang == "mermaid":
                esc_src = html.escape(code_body, quote=True)
                out.append(
                    f'<div class="mermaid-frame">'
                    f'<div class="mermaid" data-src="{esc_src}"><pre>{html.escape(code_body)}</pre></div>'
                    f'<details class="fold-box" style="margin:10px 0 0"><summary>Mermaid Source</summary>'
                    f'<div class="fold-body"><pre><code>{html.escape(code_body)}</code></pre></div></details>'
                    f"</div>"
                )
            else:
                out.append(f"<pre><code>{html.escape(code_body)}</code></pre>")
            continue

        if stripped.startswith("$$") and stripped.endswith("$$") and len(stripped) > 4:
            expr = stripped[2:-2].strip()
            pretty = re.sub(r"\\text\{([^}]+)\}", r"\1", expr)
            pretty = pretty.replace(r"\sqrt{", "√(").replace(r"\frac{", "(").replace("}{", ") / ").replace("}", ")")
            out.append(f'<div class="formula-box">{html.escape(pretty)}</div>')
            i += 1
            continue

        hm = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if hm:
            lvl = min(6, max(2, len(hm.group(1)) + heading_offset))
            htxt = hm.group(2).strip()
            hid = slugify(htxt)
            out.append(f'<h{lvl} id="h-{hid}">{render_inline(htxt, link_ids=None)}</h{lvl}>')
            i += 1
            continue

        if stripped.startswith(">"):
            bq_lines = []
            while i < n and lines[i].strip().startswith(">"):
                bq_lines.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            cls = ""
            if bq_lines and bq_lines[0].startswith("[!WARNING]"):
                cls = ' class="bq-warn"'
                bq_lines[0] = bq_lines[0].replace("[!WARNING]", "**Warning:**").strip()
            elif bq_lines and bq_lines[0].startswith("[!IMPORTANT]"):
                cls = ' class="bq-important"'
                bq_lines[0] = bq_lines[0].replace("[!IMPORTANT]", "**Important:**").strip()
            inner = md_to_html("\n".join(bq_lines), link_ids=link_ids)
            out.append(f"<blockquote{cls}>{inner}</blockquote>")
            continue

        if stripped.startswith("|") and i + 1 < n and is_table_sep(lines[i + 1]):
            headers = split_md_row(lines[i])
            i += 2
            body_rows = []
            while i < n and lines[i].strip().startswith("|"):
                body_rows.append(split_md_row(lines[i]))
                i += 1
            tid_attr = ""
            if table_id and not assigned_table_id:
                tid_attr = f' id="{table_id}"'
                assigned_table_id = True
            shell_cls = "table-shell table-shell--tall" if tall_table else "table-shell"
            thead = "<tr>" + "".join(f"<th>{render_inline(h, link_ids=None)}</th>" for h in headers) + "</tr>"
            tb_html = []
            for row in body_rows:
                while len(row) < len(headers):
                    row.append("")
                if row[0].startswith("**") and all(not c for c in row[1:]):
                    tb_html.append(
                        f'<tr class="group-row"><td colspan="{len(headers)}">{render_inline(row[0], link_ids=None)}</td></tr>'
                    )
                    continue
                tr_id = ""
                if row_anchor_prefix and row[0].isdigit():
                    tr_id = f' id="{row_anchor_prefix}-{row[0]}"'
                cells_html = []
                for cell in row[: len(headers)]:
                    rendered = render_inline(cell, link_ids=link_ids)
                    pm = re.match(r"^\*\*(P[1-5])(.*)\*\*$", cell.strip())
                    if pm:
                        rendered = f'<span class="pill" data-prio="{pm.group(1)}">{html.escape(pm.group(1) + pm.group(2))}</span>'
                    cells_html.append(f"<td>{rendered}</td>")
                tb_html.append(f"<tr{tr_id}>" + "".join(cells_html) + "</tr>")
            out.append(
                f'<div class="{shell_cls}"><table{tid_attr} class="{table_class}">'
                f"<thead>{thead}</thead><tbody>{''.join(tb_html)}</tbody></table></div>"
            )
            continue

        if re.match(r"^(\*|-|\d+\.)\s+", stripped):
            is_ol = bool(re.match(r"^\d+\.\s+", stripped))
            tag = "ol" if is_ol else "ul"
            items: list[str] = []
            while i < n:
                cur = lines[i]
                cur_s = cur.strip()
                if not cur_s:
                    break
                indent = len(cur) - len(cur.lstrip(" "))
                m_top = re.match(r"^(?:\*|-|\d+\.)\s+(.*)$", cur_s)
                if not m_top:
                    break
                if indent >= 2 and items:
                    sub_items = []
                    while i < n:
                        sc = lines[i]
                        if (len(sc) - len(sc.lstrip(" "))) >= 2 and re.match(r"^(?:\*|-|\d+\.)\s+", sc.strip()):
                            sm = re.match(r"^(?:\*|-|\d+\.)\s+(.*)$", sc.strip())
                            sub_items.append(f"<li>{render_inline(sm.group(1), link_ids=link_ids)}</li>")
                            i += 1
                        else:
                            break
                    items[-1] = items[-1][:-5] + "<ul>" + "".join(sub_items) + "</ul></li>"
                else:
                    items.append(f"<li>{render_inline(m_top.group(1), link_ids=link_ids)}</li>")
                    i += 1
            out.append(f"<{tag}>{''.join(items)}</{tag}>")
            continue

        p_lines = []
        while i < n:
            cur_s = lines[i].strip()
            if (
                not cur_s
                or cur_s == "---"
                or cur_s.startswith(("#", ">", "```", "$$"))
                or (cur_s.startswith("|") and i + 1 < n and is_table_sep(lines[i + 1]))
                or re.match(r"^(\*|-|\d+\.)\s+", cur_s)
            ):
                break
            p_lines.append(cur_s)
            i += 1
        if p_lines:
            out.append(f"<p>{render_inline(' '.join(p_lines), link_ids=link_ids)}</p>")

    return "\n".join(out)


def split_top_sections(text: str) -> dict[int, str]:
    matches = list(re.finditer(r"^## (\d+)\.\s+.*$", text, flags=re.M))
    assert len(matches) == 11, f"Expected 11 top-level sections, found {len(matches)}"
    sections: dict[int, str] = {}
    for idx, m in enumerate(matches):
        num = int(m.group(1))
        start = m.end() + 1
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        sections[num] = text[start:end].strip()
    return sections


def split_subsections(section_text: str, level: int = 3) -> list[tuple[str, str]]:
    prefix = "#" * level + " "
    matches = list(re.finditer(rf"^{re.escape(prefix)}(.+)$", section_text, flags=re.M))
    if not matches:
        return [("", section_text.strip())]
    out: list[tuple[str, str]] = []
    if matches[0].start() > 0:
        lead = section_text[: matches[0].start()].strip()
        if lead:
            out.append(("_lead", lead))
    for idx, m in enumerate(matches):
        title = m.group(1).strip()
        start = m.end() + 1
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(section_text)
        out.append((title, section_text[start:end].strip()))
    return out


def classify_phases(raw: str) -> list[str]:
    low = raw.lower().replace("aplazada", "deferred")
    found = []
    for p in ("0", "1a", "1b", "2a", "2b", "3", "4", "5", "backlog", "deferred"):
        if re.search(rf"\b{re.escape(p)}\b", low):
            found.append(p)
    return found or ["backlog"]


def classify_dsgvo(raw: str) -> str:
    low = raw.lower()
    if "art. 9" in low or "health" in low or "salud" in low:
        return "art9"
    if "minor" in low or "menor" in low:
        return "minor"
    if "image" in low or "imag" in low or "imág" in low:
        return "img"
    if "personal data" in low or "datos personales" in low:
        return "pii"
    return "none"


def render_phase_pills(raw: str) -> str:
    phases = classify_phases(raw)
    if "(" in raw:
        return f'<span class="pill" data-phase="{phases[0]}">{html.escape(raw)}</span>'
    return " ".join(f'<span class="pill" data-phase="{p}">{html.escape(p)}</span>' for p in phases)


def render_dsgvo_pill(raw: str) -> str:
    code = classify_dsgvo(raw)
    label = "—" if code == "none" and raw.strip() in ("—", "-") else raw.strip()
    return f'<span class="pill" data-dsgvo="{code}">{html.escape(label)}</span>'


def build_catalog_html(sec5: str, search_index: list[dict]) -> tuple[str, set[str], int, int]:
    subs = split_subsections(sec5, level=3)

    cat_order: list[tuple[str, str, list[list[str]]]] = []
    all_ids: set[str] = set()
    base_count = 0
    v2_count = 0

    for title, body in subs:
        m_cat = re.match(r"^([A-N])\.\s+(.*)$", title)
        if m_cat:
            code = m_cat.group(1)
            rows = []
            for line in body.splitlines():
                if line.strip().startswith("|") and not is_table_sep(line):
                    cols = split_md_row(line)
                    if cols and re.match(r"^[A-N]\d+$", cols[0]):
                        rows.append(cols)
                        all_ids.add(cols[0])
                        base_count += 1
            cat_order.append((code, title, rows))

    v2_rows: list[list[str]] = []
    sec52_body = next((b for t, b in subs if t.startswith("5.2")), "")
    for line in sec52_body.splitlines():
        if line.strip().startswith("|") and not is_table_sep(line):
            cols = split_md_row(line)
            if cols and cols[0] != "ID" and len(cols) >= 7:
                fid = re.sub(r"[`*]", "", cols[0]).strip()
                primary_id = fid.split("/")[0].strip()
                v2_rows.append([fid, primary_id, cols[1], cols[2], cols[3], cols[4], cols[5], cols[6]])
                all_ids.add(primary_id)
                v2_count += 1

    tr_chunks: list[str] = []
    tr_chunks.append(
        '<tr class="group-row" data-cat-group="V2"><td colspan="7">v2.0 Additions (UX, Mobile, DVV 2025–28 &amp; DevOps Audits)</td></tr>'
    )
    for fid, pid, feat, pain, phase_raw, worker, dsgvo, why in v2_rows:
        phases = classify_phases(phase_raw)
        dcode = classify_dsgvo(dsgvo)
        desc_html = f"{render_inline(feat)}<br><span style='font-size:12px;color:var(--text-muted)'>{render_inline(why)}</span>"
        tr_chunks.append(
            f'<tr id="feat-{html.escape(pid)}" data-id="{html.escape(pid)}" data-cat="V2" '
            f'data-phase="{",".join(phases)}" data-worker="{html.escape(worker.lower())}" '
            f'data-dsgvo="{dcode}" data-stop-doing="false">'
            f'<td><span class="id-tag id-tag--v2">{html.escape(fid)}</span></td>'
            f"<td>{desc_html}</td>"
            f"<td>{render_inline(pain)}</td>"
            f"<td><span class='pill'>New v2.0</span></td>"
            f"<td>{render_phase_pills(phase_raw)}</td>"
            f"<td>{render_inline(worker)}</td>"
            f"<td>{render_dsgvo_pill(dsgvo)}</td>"
            f"</tr>"
        )
        search_index.append({
            "badge": pid,
            "title": re.sub(r"[`*]", "", feat)[:90],
            "subtitle": f"Catalog v2.0 · Phase {phase_raw} · {worker}",
            "kind": "Feature v2.0",
            "anchor": f"feat-{pid}",
            "keywords": f"{fid} {pain} {dsgvo} {why}",
        })

    for code, title, rows in cat_order:
        tr_chunks.append(
            f'<tr class="group-row" data-cat-group="{code}"><td colspan="7">{html.escape(title)} ({len(rows)})</td></tr>'
        )
        for cols in rows:
            fid, feat, pain, orig, phase_raw, worker, dsgvo = (cols + [""] * 7)[:7]
            phases = classify_phases(phase_raw)
            dcode = classify_dsgvo(dsgvo)
            is_stop = (code in STOP_DOING_PREFIXES) or (fid in STOP_DOING_EXACT)
            tr_chunks.append(
                f'<tr id="feat-{html.escape(fid)}" data-id="{html.escape(fid)}" data-cat="{code}" '
                f'data-phase="{",".join(phases)}" data-worker="{html.escape(worker.lower())}" '
                f'data-dsgvo="{dcode}" data-stop-doing="{str(is_stop).lower()}">'
                f'<td><span class="id-tag">{html.escape(fid)}</span></td>'
                f"<td>{render_inline(feat)}</td>"
                f"<td>{render_inline(pain)}</td>"
                f"<td>{render_inline(orig)}</td>"
                f"<td>{render_phase_pills(phase_raw)}</td>"
                f"<td>{render_inline(worker)}</td>"
                f"<td>{render_dsgvo_pill(dsgvo)}</td>"
                f"</tr>"
            )
            search_index.append({
                "badge": fid,
                "title": re.sub(r"[`*]", "", feat)[:90],
                "subtitle": f"Cat. {code} · Phase {phase_raw} · Pain {pain} · {worker}",
                "kind": "Feature",
                "anchor": f"feat-{fid}",
                "keywords": f"{title} {orig} {dsgvo}",
            })

    cat_options = ['<option value="">All categories (254)</option>', '<option value="V2">v2.0 Additions (6)</option>']
    for code, title, rows in cat_order:
        cat_options.append(f'<option value="{code}">{html.escape(title)} ({len(rows)})</option>')

    descartadas_md = next((b for t, b in subs if t.startswith("Discarded")), "")
    stop_doing_md = next((b for t, b in subs if t.startswith("5.3")), "")
    conv_md = next((b for t, b in subs if t.startswith("5.1")), "")

    catalog_html = f"""
    <div class="filter-bar">
      <input id="cat-q" class="filter-input" type="search" placeholder="Filter by ID (A1, D11, G3b), text, or pain...">
      <select id="cat-cat" class="filter-select" aria-label="Category">{''.join(cat_options)}</select>
      <select id="cat-phase" class="filter-select" aria-label="Phase">
        <option value="">All phases</option>
        <option value="0">Phase 0</option><option value="1a">Phase 1a</option><option value="1b">Phase 1b</option>
        <option value="2a">Phase 2a</option><option value="2b">Phase 2b</option><option value="3">Phase 3</option>
        <option value="4">Phase 4</option><option value="5">Phase 5</option>
        <option value="backlog">Backlog</option><option value="deferred">Deferred</option>
      </select>
      <select id="cat-worker" class="filter-select" aria-label="Worker">
        <option value="">Any Worker</option>
        <option value="worker-s">Worker-S</option>
        <option value="worker-m">Worker-M</option>
        <option value="manual">Manual/external</option>
        <option value="outside">Outside Worker</option>
        <option value="browser">+ browser test</option>
      </select>
      <select id="cat-dsgvo" class="filter-select" aria-label="DSGVO">
        <option value="">All DSGVO</option>
        <option value="none">No PII (—)</option>
        <option value="pii">Personal data</option>
        <option value="art9">Art. 9 health</option>
        <option value="minor">Minors</option>
        <option value="img">Images</option>
      </select>
      <button type="button" class="chip-btn" id="preset-phase1" aria-pressed="false">Phase 1 Only</button>
      <button type="button" class="chip-btn" id="preset-zero-pii" aria-pressed="false">0 PII</button>
      <button type="button" class="chip-btn" id="preset-hide-stop" aria-pressed="false">Hide Stop Doing</button>
      <div class="filter-meta">
        <span id="cat-counter">{base_count + v2_count} / {base_count + v2_count} features</span>
        <button type="button" class="icon-btn" id="cat-reset" style="height:28px">Reset</button>
      </div>
    </div>

    <div class="table-shell table-shell--tall">
      <table id="catalog-table" class="data-table data-table--sticky-id">
        <thead>
          <tr><th>ID</th><th>Feature</th><th>Pain</th><th>Origin</th><th>Phase</th><th>Worker</th><th>DSGVO</th></tr>
        </thead>
        <tbody>{''.join(tr_chunks)}</tbody>
      </table>
    </div>

    <details class="fold-box">
      <summary>Catalog conventions (Total: 248 base + 6 v2.0 additions)</summary>
      <div class="fold-body prose">{md_to_html(conv_md)}</div>
    </details>

    <details class="fold-box">
      <summary>Stop Doing List — Features frozen outside active scope (§5.3)</summary>
      <div class="fold-body prose">{md_to_html(stop_doing_md, link_ids=all_ids)}</div>
    </details>

    <details class="fold-box">
      <summary>Discarded, Deferred, and Merged Features (Full Traceability)</summary>
      <div class="fold-body prose">{md_to_html(descartadas_md, link_ids=all_ids)}</div>
    </details>
    """
    return catalog_html, all_ids, base_count, v2_count


def parse_phase1_issues(md_block: str, subphase: str) -> list[dict]:
    issues = []
    for line in md_block.splitlines():
        m = re.match(r"^\|\s*`(\d\d)`\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|$", line.strip())
        if m:
            num, cat_id, lane, size, desc = m.groups()
            size_clean = re.sub(r"\*", "", size).strip()
            issues.append({
                "key": f"{subphase}-{num}",
                "num": num,
                "subphase": subphase,
                "cat_id": cat_id.strip(),
                "lane": lane.strip(),
                "size": size_clean,
                "desc": desc.strip(),
            })
    return issues


def build_phase1_interactive(
    issues_1a: list[dict],
    issues_1b: list[dict],
    link_ids: set[str],
    search_index: list[dict],
) -> str:
    all_issues = issues_1a + issues_1b

    list_rows = []
    for sub_label, group in (
        ("Phase 1a — Live Feed + Login-Free Offline Planner/Aufstellungskarte (23 issues)", issues_1a),
        ("Phase 1b — SAMS API v2 Auto-Sync, Standings, and Spielverlegung Alerts (15 issues)", issues_1b),
    ):
        list_rows.append(f'<tr class="group-row"><td colspan="6">{sub_label}</td></tr>')
        for iss in group:
            lane_primary = "Base" if "Base" in iss["lane"] else iss["lane"].split("/")[0].strip()
            list_rows.append(
                f'<tr id="issue-{iss["key"]}" data-issue="{iss["key"]}" data-subphase="{iss["subphase"]}" '
                f'data-lane="{html.escape(iss["lane"])}" data-size="{html.escape(iss["size"])}" data-done="false">'
                f'<td><input type="checkbox" class="issue-check" data-issue-check="{iss["key"]}" aria-label="Complete {iss["key"]}"></td>'
                f'<td><span class="id-tag">{iss["key"]}</span></td>'
                f'<td>{render_inline(iss["cat_id"], link_ids=link_ids)}</td>'
                f'<td><span class="pill" data-lane="{lane_primary}">{html.escape(iss["lane"])}</span></td>'
                f'<td><span class="pill">{html.escape(iss["size"])}</span></td>'
                f'<td class="issue-desc">{render_inline(iss["desc"], link_ids=link_ids)}</td>'
                f"</tr>"
            )
            search_index.append({
                "badge": iss["key"],
                "title": f"{re.sub(r'`', '', iss['cat_id'])} — {re.sub(r'[*`]', '', iss['desc'])[:75]}",
                "subtitle": f"Phase {iss['subphase']} · Lane {iss['lane']} · Size {iss['size']}",
                "kind": "Phase 1 Issue",
                "anchor": f"issue-{iss['key']}",
                "keywords": f"{iss['cat_id']} {iss['desc']}",
            })

    lanes = [
        ("A", "Lane A · Calendar, Hub & Base", lambda l: "Base" in l or "A" in l),
        ("B", "Lane B · Rules Engine, UI & Offline", lambda l: "B" in l),
        ("C", "Lane C · Core, Deploy & SAMS", lambda l: "C" in l),
    ]
    board_cols = []
    for lcode, ltitle, pred in lanes:
        cards = []
        col_items = [x for x in all_issues if pred(x["lane"])]
        for iss in col_items:
            cards.append(
                f'<div class="issue-card" data-subphase="{iss["subphase"]}" data-lane="{html.escape(iss["lane"])}" '
                f'data-size="{html.escape(iss["size"])}" data-done="false">'
                f'<div class="issue-card-top">'
                f'<input type="checkbox" class="issue-check" data-issue-check="{iss["key"]}" aria-label="Complete {iss["key"]}">'
                f'<span class="id-tag">{iss["key"]}</span>'
                f'<span class="pill" data-phase="{iss["subphase"]}">{iss["subphase"]}</span>'
                f'<span class="pill">{html.escape(iss["size"])}</span>'
                f'<span style="font-size:12px;font-weight:600">{render_inline(iss["cat_id"], link_ids=link_ids)}</span>'
                f"</div>"
                f'<div style="color:var(--text-secondary)">{render_inline(iss["desc"], link_ids=link_ids)}</div>'
                f"</div>"
            )
        board_cols.append(
            f'<div class="lane-col">'
            f'<div class="lane-col-head"><span>{ltitle}</span><span class="pill" data-lane="{lcode}">{len(col_items)}</span></div>'
            f'<div class="lane-col-body">{"".join(cards)}</div>'
            f"</div>"
        )

    return f"""
    <div style="margin:0 0 14px">
      <div style="display:flex;justify-content:space-between;align-items:center;font-size:13px;margin-bottom:6px;gap:8px;flex-wrap:wrap">
        <strong>Interactive Phase 1 Progress (saved in browser)</strong>
        <div style="display:flex;align-items:center;gap:8px">
          <span data-p1-progress-text style="font-family:var(--font-mono);font-size:12.5px">0/38 (0%)</span>
          <button type="button" class="icon-btn" id="p1-export" style="height:26px;font-size:11.5px">Export JSON</button>
          <button type="button" class="icon-btn" id="p1-clear-progress" style="height:26px;font-size:11.5px">Reset</button>
        </div>
      </div>
      <div class="progress-track"><div class="progress-fill" data-p1-progress-bar style="width:0%"></div></div>
    </div>

    <div class="filter-bar">
      <input id="p1-q" class="filter-input" type="search" placeholder="Filter issue (e.g. 1a-09, SAMS, RFC 5545, B1)...">
      <select id="p1-sub" class="filter-select" aria-label="Sub-phase">
        <option value="">1a + 1b (38)</option>
        <option value="1a">1a Only (23)</option>
        <option value="1b">1b Only (15)</option>
      </select>
      <select id="p1-lane" class="filter-select" aria-label="Lane">
        <option value="">All lanes</option>
        <option value="Base">Base</option>
        <option value="A">Lane A (calendar)</option>
        <option value="B">Lane B (lineup)</option>
        <option value="C">Lane C (core/sams)</option>
      </select>
      <select id="p1-size" class="filter-select" aria-label="Size">
        <option value="">Size S / M</option>
        <option value="S">Worker-S (28)</option>
        <option value="M">Worker-M (10)</option>
      </select>
      <select id="p1-status" class="filter-select" aria-label="Status">
        <option value="">All</option>
        <option value="todo">Pending</option>
        <option value="done">Completed</option>
      </select>
      <button type="button" class="chip-btn" id="p1-mode-list" aria-pressed="true">List</button>
      <button type="button" class="chip-btn" id="p1-mode-board" aria-pressed="false">3 Lanes</button>
      <div class="filter-meta">
        <span id="p1-counter">38 / 38 issues</span>
        <button type="button" class="icon-btn" id="p1-reset-filters" style="height:28px">Reset</button>
      </div>
    </div>

    <div id="p1-list-wrap" class="table-shell table-shell--tall">
      <table id="p1-issues-table" class="data-table data-table--sticky-id">
        <thead><tr><th style="width:36px">✓</th><th>Issue</th><th>Catalog ID</th><th>Lane</th><th>Size</th><th>Technical Description &amp; Acceptance Criteria</th></tr></thead>
        <tbody>{''.join(list_rows)}</tbody>
      </table>
    </div>

    <div id="p1-lane-board" class="lane-board" hidden>{''.join(board_cols)}</div>
    """


def build_site() -> str:
    raw_md = RESEARCH_MD.read_text(encoding="utf-8")
    sections = split_top_sections(raw_md)
    search_index: list[dict] = []

    catalog_html, all_ids, base_count, v2_count = build_catalog_html(sections[5], search_index)
    assert base_count == 248, f"Expected 248 base features, got {base_count}"
    assert v2_count == 6, f"Expected 6 v2.0 additions, got {v2_count}"

    s1_subs = dict(split_subsections(sections[1], level=3))
    s1_v2 = next(v for k, v in s1_subs.items() if k.startswith("1.1"))
    s1_orig = next(v for k, v in s1_subs.items() if k.startswith("1.2"))

    s7_by = dict(split_subsections(sections[7], level=3))
    s7_1 = next(v for k, v in s7_by.items() if k.startswith("7.1"))
    s7_2 = next(v for k, v in s7_by.items() if k.startswith("7.2"))
    s7_3 = next(v for k, v in s7_by.items() if k.startswith("7.3"))
    s7_4 = next(v for k, v in s7_by.items() if k.startswith("7.4"))
    s7_5 = next(v for k, v in s7_by.items() if k.startswith("7.5"))
    s7_6 = next(v for k, v in s7_by.items() if k.startswith("7.6"))

    s7_5_parts = split_subsections(s7_5, level=4)
    p75_fase0 = next(v for k, v in s7_5_parts if k.startswith("Phase 0 — Technical"))
    p75_valle = next(v for k, v in s7_5_parts if "Valley of Death" in k)
    p75_despacho = next(v for k, v in s7_5_parts if "Parallel 3-Lane Dispatch Strategy" in k)
    p75_1a = next(v for k, v in s7_5_parts if k.startswith("Phase 1a — Live Feed +"))
    p75_1b = next(v for k, v in s7_5_parts if k.startswith("Phase 1b — SAMS API v2"))
    p75_presupuesto = next(v for k, v in s7_5_parts if "5.1 Realistic Cost" in k)
    p75_gates = next(v for k, v in s7_5_parts if "5.2 Mandatory Exit Gates" in k)
    p75_orig_ref = "\n\n".join(
        f"#### {k}\n\n{v}"
        for k, v in s7_5_parts
        if any(tag in k for tag in ("Top-20", "Manual Preparation", "Pure Python", "Once the Key Arrives"))
    )

    issues_1a = parse_phase1_issues(p75_1a, "1a")
    issues_1b = parse_phase1_issues(p75_1b, "1b")
    assert len(issues_1a) == 23, f"Expected 23 Phase 1a issues, got {len(issues_1a)}"
    assert len(issues_1b) == 15, f"Expected 15 Phase 1b issues, got {len(issues_1b)}"

    phase1_interactive_html = build_phase1_interactive(issues_1a, issues_1b, all_ids, search_index)

    s6_subs = dict(split_subsections(sections[6], level=3))
    s6_1 = next(v for k, v in s6_subs.items() if k.startswith("6.1"))
    s6_2 = next(v for k, v in s6_subs.items() if k.startswith("6.2"))
    s6_3 = next(v for k, v in s6_subs.items() if k.startswith("6.3"))
    orig_prio_rows = len([
        l for l in s6_2.splitlines()
        if l.startswith("|") and not is_table_sep(l) and not l.startswith("| Feature")
        and not l.startswith("| **")
    ])
    assert orig_prio_rows == 106, f"Expected 106 original prioritization rows, got {orig_prio_rows}"

    s4_subs = dict(split_subsections(sections[4], level=3))
    s4_1 = next(v for k, v in s4_subs.items() if k.startswith("4.1"))
    s4_2 = next(v for k, v in s4_subs.items() if k.startswith("4.2"))
    pain_matches = re.findall(r"^\|\s*(\d+)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|", s4_1, flags=re.M)
    assert len(pain_matches) == 27, f"Expected 27 pain points, got {len(pain_matches)}"
    for pnum, ptitle, pwho in pain_matches:
        search_index.append({
            "badge": f"Pain #{pnum}",
            "title": re.sub(r"[*`]", "", ptitle)[:88],
            "subtitle": f"Pain point #{pnum} · Affects: {pwho}",
            "kind": "Pain Point",
            "anchor": f"pain-{pnum}",
            "keywords": f"pain {pnum} {pwho}",
        })

    s8_subs = dict(split_subsections(sections[8], level=3))
    s8_1 = next(v for k, v in s8_subs.items() if k.startswith("8.1"))
    s8_2 = next(v for k, v in s8_subs.items() if k.startswith("8.2"))

    s9_subs = dict(split_subsections(sections[9], level=3))
    s9_1 = next(v for k, v in s9_subs.items() if k.startswith("9.1"))
    s9_2 = next(v for k, v in s9_subs.items() if k.startswith("9.2"))

    s10_subs = split_subsections(sections[10], level=3)
    s10_1 = "\n\n".join(f"### {k}\n\n{v}" for k, v in s10_subs if k.startswith("10.1") or k.startswith("Critical Evaluation"))
    s10_2 = next(v for k, v in s10_subs if k.startswith("10.2"))

    s11_subs = dict(split_subsections(sections[11], level=3))
    s11_1 = next(v for k, v in s11_subs.items() if k.startswith("11.1"))
    s11_2 = next(v for k, v in s11_subs.items() if k.startswith("11.2"))
    src_groups = len(re.findall(r"^\d+\.\s+", sections[11], flags=re.M))
    assert src_groups == 13, f"Expected 13 source groups, got {src_groups}"

    mermaid_count = len(re.findall(r"^```mermaid\s*$", raw_md, flags=re.M))
    assert mermaid_count == 2, f"Expected 2 Mermaid diagrams, got {mermaid_count}"

    nav_entries = [
        ("§1", "Executive Summary v2.0 & Phase 0 Decisions", "Overview", "overview", "moat koach spielerplus worker docker"),
        ("§2", "DVV/NWVV Market, Koach Volleyball, TeamLix, Teamkasse", "Market & Pains", "market", "475424 seasonality august"),
        ("§3", "Pricing-Style Competitive Matrix", "Market & Pains", "market", "pricing spielerplus mein volleyball spond"),
        ("§4", "27 Pain Points & Verified NWVV Fines (€40 / €15)", "Market & Pains", "market", "hannover bvv rlnw schiedsgericht"),
        ("§6", "Corrected 2-Lane Prioritization Model (v2.0)", "Prioritization", "prioritization", "wsjf priority inheritance scoring"),
        ("§7", "Phase 1 Master Plan (38 Issues, 3 Lanes, Offline PWA)", "Phase 1 Plan", "phase-1", "architecture mermaid a4 print laufer mom test"),
        ("§8", "Integrations: SAMS HAL+JSON, RFC 5545, MIME G3b", "Integrations", "integrations", "uid spielnummer vtimezone exdate etag"),
        ("§9", "DSGVO, § 5 DDG, IP Masking & Pydantic Sanitization", "DSGVO & Legal", "dsgvo", "impressum avv hetzner breyer art 9"),
        ("§10", "Multi-Agent Audit (Dec 7) & Gemini Corrections", "Audits & Sources", "sources", "veracity refuted confirmed"),
        ("§11", "Complete Sources (13 Groups, 81+ Links)", "Audits & Sources", "sources", "pdf nwvv sro dufue dvv"),
    ]
    for badge, title, kind, view, kw in nav_entries:
        search_index.append({"badge": badge, "title": title, "subtitle": f"Go to #{view}", "kind": kind, "view": view, "keywords": kw})

    p0_checklist_html = """
    <div class="checklist-card">
      <div class="checklist-card-head">
        <span>Executable Phase 0 Checklist (4 Blockers Before /epic)</span>
        <span id="p0-counter" style="font-family:var(--font-mono);color:var(--accent)">0 / 4</span>
      </div>
      <label class="check-item" data-done="false">
        <input type="checkbox" data-p0-check="p0-1">
        <span class="check-item-text"><strong>1. NWVV API Key + swagger.json + Worker Top-up:</strong> Request key from NWVV, download &amp; sanitize <code>nwvv.de/api/v2/swagger.json</code> (strip PII examples), and top up Worker balance to <strong>$15–$20</strong>.</span>
      </label>
      <label class="check-item" data-done="false">
        <input type="checkbox" data-p0-check="p0-2">
        <span class="check-item-text"><strong>2. Dockerfile M24 + FastAPI Seed (Manual, $0):</strong> Pin hashes (<code>tzdata</code>, <code>icalendar</code>, <code>python-dateutil</code>, <code>fastapi</code>, <code>jinja2</code>, <code>python-multipart</code>, <code>httpx</code>, <code>pydantic</code>), delete Django seed, and define <em>Spielnummer</em> <code>UID</code> contract.</span>
      </label>
      <label class="check-item" data-done="false">
        <input type="checkbox" data-p0-check="p0-3">
        <span class="check-item-text"><strong>3. The Mom Test Interviews + iOS/Android Census:</strong> Coach (15 min), 2nd Referee (A4 mockup + <code>F20</code> rules), 3 players, and device/calendar census of all 14 players (Go/Kill decision for <code>E5</code> &amp; feed).</span>
      </label>
      <label class="check-item" data-done="false">
        <input type="checkbox" data-p0-check="p0-4">
        <span class="check-item-text"><strong>4. decisions.md + Legal (M3, M22):</strong> Sign electronic AVV on German host (Hetzner), publish static <code>Impressum</code> (§ 5 DDG) + <code>Datenschutzerklärung</code>, set Operator = <em>Verantwortlicher</em>, and lock Red Rule (SAMS data free).</span>
      </label>
    </div>
    """

    html_s1_v2 = md_to_html(s1_v2, link_ids=all_ids)
    html_s1_orig = md_to_html(s1_orig, link_ids=all_ids)

    html_p75_despacho = md_to_html(p75_despacho, link_ids=all_ids)
    html_p75_presupuesto = md_to_html(p75_presupuesto, link_ids=all_ids)
    html_p75_gates = md_to_html(p75_gates, link_ids=all_ids)
    html_p75_fase0 = md_to_html(p75_fase0, link_ids=all_ids)
    html_p75_valle = md_to_html(p75_valle, link_ids=all_ids)
    html_s7_arch = (
        f"<h3>7.2 Mobile Engineering Synthesis &amp; Critical Corrections</h3>{md_to_html(s7_2, link_ids=all_ids)}"
        f"<h3>7.3 Expert Mobile Architecture (PWA + Zero-Build Offline Island)</h3>{md_to_html(s7_3, link_ids=all_ids)}"
        f"<h3>7.4 Product, UX &amp; Mobile UI + DIN A4 Print Specification</h3>{md_to_html(s7_4, link_ids=all_ids)}"
    )
    html_s7_roadmap = (
        f"<h3>7.1 Global 8-Phase Overview</h3>{md_to_html(s7_1, link_ids=all_ids)}"
        f"<h3>7.6 Phases 2a, 2b, 3, 4, 5 &amp; Backlog</h3>{md_to_html(s7_6, link_ids=all_ids)}"
    )
    html_p75_orig = md_to_html(p75_orig_ref, link_ids=all_ids)

    html_s6_3 = md_to_html(s6_3, link_ids=all_ids)
    html_s6_1 = md_to_html(s6_1, link_ids=all_ids)
    html_s6_2 = md_to_html(s6_2, link_ids=None, table_id="prio-orig-table", tall_table=True)

    html_s8_2 = md_to_html(s8_2, link_ids=all_ids)
    html_s8_1 = md_to_html(s8_1, link_ids=all_ids)

    html_s9_2 = md_to_html(s9_2, link_ids=all_ids)
    html_s9_1 = md_to_html(s9_1, link_ids=all_ids)

    html_s4_2 = md_to_html(s4_2, link_ids=all_ids)
    html_s4_1 = md_to_html(s4_1, link_ids=all_ids, table_id="pains-table", tall_table=True, row_anchor_prefix="pain")
    html_s2 = md_to_html(sections[2], link_ids=all_ids)
    html_s3 = md_to_html(sections[3], link_ids=all_ids, table_id="pricing-table", tall_table=True)

    html_s10_2 = md_to_html(s10_2, link_ids=all_ids)
    html_s10_1 = md_to_html(s10_1, link_ids=all_ids)
    html_s11 = (
        f'<div id="sources-list">'
        f"<h3>11.2 Additional Sources from v2.0 Audit (Group 13)</h3>{md_to_html(s11_2)}"
        f"<h3>11.1 Preserved Original Sources (Groups 1–12)</h3>{md_to_html(s11_1)}"
        f"</div>"
    )

    search_json = json.dumps(search_index, ensure_ascii=False).replace("</", "<\\/")

    doc = f"""<!doctype html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Voley DE · Spec v2.0 — Development Reference Hub</title>
  <meta name="description" content="Master research, 254-feature catalog, 2-lane prioritization, and Phase 1 Master Plan for the German volleyball team app.">
  <script>
    (function(){{
      var t = localStorage.getItem("voley_ref_theme");
      if (!t && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) t = "dark";
      if (t) document.documentElement.setAttribute("data-theme", t);
    }})();
  </script>
  <link rel="stylesheet" href="assets/styles.css">
</head>
<body>
  <div class="app-shell">
    <header class="mobile-topbar">
      <button type="button" class="icon-btn" id="drawer-open" aria-label="Open navigation">☰</button>
      <span class="mobile-topbar-title" id="mobile-view-title">Overview &amp; Phase 0</span>
      <button type="button" class="icon-btn" data-open-search aria-label="Search">⌘K</button>
      <button type="button" class="icon-btn" data-theme-toggle>☾</button>
    </header>

    <div class="drawer-backdrop" id="drawer-backdrop" data-open="false"></div>

    <aside class="sidebar" id="sidebar" data-open="false" aria-label="Primary navigation">
      <div class="sidebar-header">
        <div class="brand-row">
          <span class="brand-title"><span class="brand-dot"></span>Voley DE · Spec</span>
          <span class="brand-ver">v2.0</span>
        </div>
        <button type="button" class="sidebar-search-btn" data-open-search>
          <span>Search ID, rule, issue…</span>
          <span class="kbd">⌘K</span>
        </button>
      </div>

      <nav class="sidebar-nav">
        <div>
          <div class="nav-group-label">Daily Execution</div>
          <ul class="nav-list">
            <li><a class="nav-link" href="#overview" data-view="overview" data-label="Overview & Phase 0"><span class="nav-num">01</span>Overview &amp; Phase 0</a></li>
            <li><a class="nav-link" href="#phase-1" data-view="phase-1" data-label="Phase 1 Plan"><span class="nav-num">02</span>Phase 1 Plan<span class="nav-badge">38</span></a></li>
            <li><a class="nav-link" href="#catalog" data-view="catalog" data-label="Catalog (254)"><span class="nav-num">03</span>Catalog<span class="nav-badge">254</span></a></li>
          </ul>
        </div>
        <div>
          <div class="nav-group-label">Engineering &amp; Legal</div>
          <ul class="nav-list">
            <li><a class="nav-link" href="#prioritization" data-view="prioritization" data-label="Prioritization"><span class="nav-num">04</span>Prioritization</a></li>
            <li><a class="nav-link" href="#integrations" data-view="integrations" data-label="Integrations"><span class="nav-num">05</span>Integrations</a></li>
            <li><a class="nav-link" href="#dsgvo" data-view="dsgvo" data-label="DSGVO & Legal"><span class="nav-num">06</span>DSGVO &amp; Legal</a></li>
          </ul>
        </div>
        <div>
          <div class="nav-group-label">Strategy &amp; Archive</div>
          <ul class="nav-list">
            <li><a class="nav-link" href="#market" data-view="market" data-label="Market & Pains"><span class="nav-num">07</span>Market &amp; Pains<span class="nav-badge">27</span></a></li>
            <li><a class="nav-link" href="#sources" data-view="sources" data-label="Audits & Sources"><span class="nav-num">08</span>Audits &amp; Sources<span class="nav-badge">13</span></a></li>
          </ul>
        </div>
      </nav>

      <div class="sidebar-footer">
        <a href="#phase-1" class="sidebar-progress-btn nav-link" data-view="phase-1" data-label="Phase 1 Plan" style="box-shadow:none">
          <div class="sidebar-progress-row">
            <span style="font-weight:700">Phase 1 Progress</span>
            <span data-p1-progress-text style="font-family:var(--font-mono)">0/38 (0%)</span>
          </div>
          <div class="progress-track"><div class="progress-fill" data-p1-progress-bar style="width:0%"></div></div>
        </a>
        <div class="sidebar-footer-actions">
          <span style="font-size:11.5px;color:var(--text-muted)">SSOT: <code>research.md</code></span>
          <div style="display:flex;gap:5px">
            <button type="button" class="icon-btn" id="lock-now-btn" style="height:28px;font-size:12px" title="Lock site">🔒</button>
            <button type="button" class="icon-btn" data-theme-toggle style="height:28px;font-size:12px">☾ Dark</button>
          </div>
        </div>
      </div>
    </aside>

    <main class="main-stage">
      <div class="content-column">

        <!-- VIEW 1: OVERVIEW & PHASE 0 -->
        <section id="view-overview" class="view-panel is-active">
          <div class="view-header">
            <div class="view-eyebrow">01 · Master Reference v2.0 · Zero Data Loss</div>
            <h1 class="view-title">German Volleyball App — Development Hub</h1>
            <p class="view-subtitle">True competitive moat against SpielerPlus and Koach Volleyball: live SAMS REST API v2 + positional quorum + Schiedsgericht/Dreierturnier ops + DVV 2025–2028 court-side workflow.</p>
          </div>

          <div class="kpi-grid">
            <div class="kpi-card">
              <span class="kpi-label">Total Catalog</span>
              <span class="kpi-value">248 + 6</span>
              <span class="kpi-meta">Base features + v2.0 additions</span>
            </div>
            <div class="kpi-card">
              <span class="kpi-label">Phase 1 Backlog</span>
              <span class="kpi-value">38 issues</span>
              <span class="kpi-meta">23 (1a) + 15 (1b) across 3 lanes</span>
            </div>
            <div class="kpi-card">
              <span class="kpi-label">Realistic Worker</span>
              <span class="kpi-value">~$12–$15</span>
              <span class="kpi-meta">Top up $15–$20 · M24 before /epic</span>
            </div>
            <div class="kpi-card">
              <span class="kpi-label">DVV Market 2026</span>
              <span class="kpi-value">475,424</span>
              <span class="kpi-meta">6,536 clubs · NWVV &gt;2,300 teams</span>
            </div>
          </div>

          {p0_checklist_html}

          <div class="tabs-bar" role="tablist" data-tab-group="overview">
            <button type="button" class="tab-btn" role="tab" data-tab="v2" aria-selected="true">Strategic Synthesis v2.0 (§1.1)</button>
            <button type="button" class="tab-btn" role="tab" data-tab="orig" aria-selected="false">Original Summary Dec 3 (§1.2)</button>
          </div>

          <div data-tab-panel="overview" data-tab="v2" class="prose">{html_s1_v2}</div>
          <div data-tab-panel="overview" data-tab="orig" class="prose" hidden>{html_s1_orig}</div>
        </section>

        <!-- VIEW 2: PHASE 1 PLAN -->
        <section id="view-phase-1" class="view-panel">
          <div class="view-header">
            <div class="view-eyebrow">02 · Execution Phase 0 + 1a + 1b</div>
            <h1 class="view-title">Master Development Plan — Phase 1</h1>
            <p class="view-subtitle">38 issues across 3 disjoint lanes for <code>max_open_mrs = 3</code>, PWA + Zero-Build Offline Island architecture, Sporthalle High-Contrast UI + DIN A4 Print, and technical/PLG gates.</p>
          </div>

          <div class="tabs-bar" role="tablist" data-tab-group="phase1">
            <button type="button" class="tab-btn" role="tab" data-tab="backlog" aria-selected="true">38 Issues &amp; 3 Lanes</button>
            <button type="button" class="tab-btn" role="tab" data-tab="arch" aria-selected="false">Mobile Architecture &amp; UX (§7.2–7.4)</button>
            <button type="button" class="tab-btn" role="tab" data-tab="roadmap" aria-selected="false">Phases 2a–5 Roadmap (§7.1, §7.6)</button>
            <button type="button" class="tab-btn" role="tab" data-tab="orig" aria-selected="false">Preserved Original (Top-20)</button>
          </div>

          <div data-tab-panel="phase1" data-tab="backlog" class="prose">
            {phase1_interactive_html}

            <h3>Parallel 3-Lane Dispatch (max_open_mrs = 3)</h3>
            {html_p75_despacho}

            <details class="fold-box">
              <summary>Full Phase 0 Checklist &amp; Unbiased Interview Script (The Mom Test)</summary>
              <div class="fold-body prose">{html_p75_fase0}</div>
            </details>

            <details class="fold-box">
              <summary>Mitigating the Phase 1a "Valley of Death" (if SAMS API Key Is Delayed)</summary>
              <div class="fold-body prose">{html_p75_valle}</div>
            </details>

            <h3>Budget, Timeline &amp; Exit Gates</h3>
            {html_p75_presupuesto}
            {html_p75_gates}
          </div>

          <div data-tab-panel="phase1" data-tab="arch" class="prose" hidden>{html_s7_arch}</div>
          <div data-tab-panel="phase1" data-tab="roadmap" class="prose" hidden>{html_s7_roadmap}</div>
          <div data-tab-panel="phase1" data-tab="orig" class="prose" hidden>{html_p75_orig}</div>
        </section>

        <!-- VIEW 3: CATALOG 254 -->
        <section id="view-catalog" class="view-panel">
          <div class="view-header">
            <div class="view-eyebrow">03 · Complete Inventory · 100% Preserved</div>
            <h1 class="view-title">Feature Catalog (248 Base + 6 v2.0)</h1>
            <p class="view-subtitle">Filter by category, phase, Worker size, or DSGVO level. Click any feature ID chip anywhere in the hub to jump straight to its row.</p>
          </div>
          {catalog_html}
        </section>

        <!-- VIEW 4: PRIORITIZATION -->
        <section id="view-prioritization" class="view-panel">
          <div class="view-header">
            <div class="view-eyebrow">04 · Scoring &amp; Sequencing</div>
            <h1 class="view-title">Feature Prioritization (2-Lane Model v2.0)</h1>
            <p class="view-subtitle">Corrected model covering 100% of the catalog with Priority Inheritance for enablers, plus the full quantitative audit and preserved 106-row v1.0 table.</p>
          </div>

          <div class="tabs-bar" role="tablist" data-tab-group="prio">
            <button type="button" class="tab-btn" role="tab" data-tab="v2" aria-selected="true">2-Lane Model v2.0 (§6.3)</button>
            <button type="button" class="tab-btn" role="tab" data-tab="audit" aria-selected="false">Scoring Audit (§6.1)</button>
            <button type="button" class="tab-btn" role="tab" data-tab="orig" aria-selected="false">Original v1.0 Table — 106 Rows (§6.2)</button>
          </div>

          <div data-tab-panel="prio" data-tab="v2" class="prose">{html_s6_3}</div>
          <div data-tab-panel="prio" data-tab="audit" class="prose" hidden>{html_s6_1}</div>
          <div data-tab-panel="prio" data-tab="orig" class="prose" hidden>
            <div class="filter-bar">
              <input id="prio-orig-q" class="filter-input" type="search" placeholder="Filter across all 106 original rows...">
              <div class="filter-meta"><span id="prio-orig-counter">106 / 106</span></div>
            </div>
            {html_s6_2}
          </div>
        </section>

        <!-- VIEW 5: INTEGRATIONS -->
        <section id="view-integrations" class="view-panel">
          <div class="view-header">
            <div class="view-eyebrow">05 · Technical Contracts</div>
            <h1 class="view-title">Integrations: SAMS, RFC 5545, MIME Email &amp; Push</h1>
            <p class="view-subtitle">Contracts for SAMS REST API v2 (<code>application/hal+json</code>), Adaptive Polling, <em>Spielnummer</em> <code>UID</code> continuity, <code>VTIMEZONE Europe/Berlin</code>, MIME email <code>G3b</code>, and <code>D3-safe</code>.</p>
          </div>

          <div class="tabs-bar" role="tablist" data-tab-group="integ">
            <button type="button" class="tab-btn" role="tab" data-tab="v2" aria-selected="true">Technical Contracts v2.0 (§8.2)</button>
            <button type="button" class="tab-btn" role="tab" data-tab="matrix" aria-selected="false">Integrations Matrix (§8.1)</button>
          </div>

          <div data-tab-panel="integ" data-tab="v2" class="prose">{html_s8_2}</div>
          <div data-tab-panel="integ" data-tab="matrix" class="prose" hidden>{html_s8_1}</div>
        </section>

        <!-- VIEW 6: DSGVO & LEGAL -->
        <section id="view-dsgvo" class="view-panel">
          <div class="view-header">
            <div class="view-eyebrow">06 · Privacy &amp; German Legal Compliance</div>
            <h1 class="view-title">DSGVO, § 5 DDG &amp; Privacy by Design</h1>
            <p class="view-subtitle">Mandatory safeguards from the first public URL: IP masking, Pydantic <code>extra="ignore"</code> SAMS sanitization, § 5 DDG Impressum, hosting AVV, and RFC 3986 #hash state.</p>
          </div>

          <div class="tabs-bar" role="tablist" data-tab-group="dsgvo">
            <button type="button" class="tab-btn" role="tab" data-tab="v2" aria-selected="true">Phase 0/1 Safeguards (§9.2)</button>
            <button type="button" class="tab-btn" role="tab" data-tab="marco" aria-selected="false">Complete Legal Framework (§9.1)</button>
          </div>

          <div data-tab-panel="dsgvo" data-tab="v2" class="prose">{html_s9_2}</div>
          <div data-tab-panel="dsgvo" data-tab="marco" class="prose" hidden>{html_s9_1}</div>
        </section>

        <!-- VIEW 7: MARKET & PAINS -->
        <section id="view-market" class="view-panel">
          <div class="view-header">
            <div class="view-eyebrow">07 · DACH Market Evidence</div>
            <h1 class="view-title">Market, Competition, Pricing &amp; 27 Pain Points</h1>
            <p class="view-subtitle">DVV 2026 metrics (475,424 members), verified competitors (SpielerPlus iOS/Android, Koach Volleyball, TeamLix), Teamkasse payment channel, and actual NWVV fines.</p>
          </div>

          <div class="tabs-bar" role="tablist" data-tab-group="market">
            <button type="button" class="tab-btn" role="tab" data-tab="pains" aria-selected="true">Pain Points &amp; Calibration (§4)</button>
            <button type="button" class="tab-btn" role="tab" data-tab="market" aria-selected="false">Market &amp; Competition (§2)</button>
            <button type="button" class="tab-btn" role="tab" data-tab="pricing" aria-selected="false">Pricing Matrix (§3)</button>
          </div>

          <div data-tab-panel="market" data-tab="pains" class="prose">
            <h3>4.2 Critical Evidence Calibration &amp; Verified NWVV Fines</h3>
            {html_s4_2}
            <h3>4.1 Complete Table of 27 Pain Points</h3>
            <div class="filter-bar">
              <input id="pains-q" class="filter-input" type="search" placeholder="Filter pain points by topic, role, or evidence...">
              <div class="filter-meta"><span id="pains-counter">27 / 27</span></div>
            </div>
            {html_s4_1}
          </div>

          <div data-tab-panel="market" data-tab="market" class="prose" hidden>{html_s2}</div>

          <div data-tab-panel="market" data-tab="pricing" class="prose" hidden>
            <div class="filter-bar">
              <input id="pricing-q" class="filter-input" type="search" placeholder="Filter features in the comparison matrix...">
              <div class="filter-meta"><span id="pricing-counter"></span></div>
            </div>
            {html_s3}
          </div>
        </section>

        <!-- VIEW 8: AUDITS & SOURCES -->
        <section id="view-sources" class="view-panel">
          <div class="view-header">
            <div class="view-eyebrow">08 · Traceability &amp; Verification</div>
            <h1 class="view-title">Audit Log &amp; Complete Sources</h1>
            <p class="view-subtitle">Multi-agent verification log (Dec 7), prior Gemini corrections (Dec 3), and all 13 groups of official regulations, docs, and verified links.</p>
          </div>

          <div class="tabs-bar" role="tablist" data-tab-group="sources">
            <button type="button" class="tab-btn" role="tab" data-tab="v2" aria-selected="true">v2.0 Audit — Dec 7 (§10.2)</button>
            <button type="button" class="tab-btn" role="tab" data-tab="gemini" aria-selected="false">Gemini Corrections — Dec 3 (§10.1)</button>
            <button type="button" class="tab-btn" role="tab" data-tab="srcs" aria-selected="false">Sources — 13 Groups (§11)</button>
          </div>

          <div data-tab-panel="sources" data-tab="v2" class="prose">{html_s10_2}</div>
          <div data-tab-panel="sources" data-tab="gemini" class="prose" hidden>{html_s10_1}</div>
          <div data-tab-panel="sources" data-tab="srcs" class="prose" hidden>
            <div class="filter-bar">
              <input id="sources-q" class="filter-input" type="search" placeholder="Filter sources by domain, regulation, or keyword...">
            </div>
            {html_s11}
          </div>
        </section>

      </div>
    </main>
  </div>

  <!-- Cmd/Ctrl+K Search Modal -->
  <div id="cmdk-modal" class="cmdk-backdrop" hidden>
    <div class="cmdk-dialog" role="dialog" aria-modal="true" aria-label="Quick search">
      <div class="cmdk-input-wrap">
        <span style="color:var(--text-muted)">⌕</span>
        <input id="cmdk-input" class="cmdk-input" type="search" placeholder="Search by ID (D11, G3b, 1a-09), pain point, DVV rule, or section..." autocomplete="off">
        <span class="kbd">ESC</span>
      </div>
      <div id="cmdk-results" class="cmdk-results"></div>
      <div class="cmdk-footer">
        <span>↑↓ navigate · Enter jump · Esc close</span>
        <span>{len(search_index)} indexed entries</span>
      </div>
    </div>
  </div>

  <div id="toast" class="toast" hidden></div>

  <script id="search-index" type="application/json">{search_json}</script>
  <script src="assets/app.js" defer></script>
</body>
</html>
"""

    src_urls = set(re.findall(r"https?://[^\s\)\]>`,]+", raw_md))
    out_urls = set(re.findall(r"https?://[^\s\"'<>`,]+", doc))
    missing_urls = [u for u in src_urls if u not in out_urls and html.escape(u, quote=True) not in doc]
    assert not missing_urls, f"Missing URLs in generated HTML: {missing_urls[:5]}"

    return doc


def load_password() -> str | None:
    pw = os.environ.get("VOLEY_SITE_PASSWORD", "").strip()
    if pw:
        return pw
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s.startswith("VOLEY_SITE_PASSWORD="):
                val = s.split("=", 1)[1].strip().strip('"').strip("'")
                if val:
                    return val
    return None


def wrap_with_aes_lock(full_doc: str, password: str) -> str:
    """Encrypt everything inside <body> (excluding app.js tag) with AES-256-GCM + PBKDF2-SHA256."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    m = re.search(r"<body>(.*)<script src=\"assets/app\.js\" defer></script>\s*</body>", full_doc, flags=re.S)
    assert m, "Could not locate body payload to encrypt"
    inner_payload = m.group(1).strip()

    iterations = 310_000
    salt = os.urandom(16)
    iv = os.urandom(12)
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations, dklen=32)
    ct = AESGCM(key).encrypt(iv, inner_payload.encode("utf-8"), None)

    blob = json.dumps({
        "v": 1,
        "iter": iterations,
        "salt": base64.b64encode(salt).decode("ascii"),
        "iv": base64.b64encode(iv).decode("ascii"),
        "ct": base64.b64encode(ct).decode("ascii"),
    })

    head_end = full_doc.index("<body>")
    head_part = full_doc[:head_end]

    locked_body = f"""<body>
  <div id="lock-screen" class="lock-screen">
    <div class="lock-card">
      <div class="lock-head">
        <span class="brand-title"><span class="brand-dot"></span>Voley DE · Spec</span>
        <span class="brand-ver">AES-256-GCM</span>
      </div>
      <h1 class="lock-title">Private Reference Hub</h1>
      <p class="lock-sub">This specification is encrypted client-side. Enter the password to decrypt and load the hub in your browser.</p>
      <form id="lock-form" class="lock-form" autocomplete="off">
        <input id="lock-pw" class="lock-input" type="password" placeholder="Password" required autofocus>
        <label class="lock-remember">
          <input id="lock-remember" type="checkbox" checked>
          <span>Keep unlocked in this browser tab</span>
        </label>
        <div id="lock-error" class="lock-error" hidden>Incorrect password. Please try again.</div>
        <button id="lock-submit" class="lock-btn" type="submit">Unlock</button>
      </form>
      <div class="lock-foot">
        <span>Zero plaintext on GitHub</span>
        <span>PBKDF2 · 310k</span>
      </div>
    </div>
  </div>
  <div id="app-root" hidden></div>

  <script id="encrypted-payload" type="application/json">{blob}</script>
  <script src="assets/app.js" defer></script>
  <script>
  (() => {{
    const SESSION_KEY = "voley_unlock_pw";
    const b64ToBytes = (b64) => Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));

    async function decryptWithPassword(password) {{
      const payload = JSON.parse(document.getElementById("encrypted-payload").textContent);
      const enc = new TextEncoder();
      const baseKey = await crypto.subtle.importKey("raw", enc.encode(password), "PBKDF2", false, ["deriveKey"]);
      const aesKey = await crypto.subtle.deriveKey(
        {{ name: "PBKDF2", salt: b64ToBytes(payload.salt), iterations: payload.iter, hash: "SHA-256" }},
        baseKey,
        {{ name: "AES-GCM", length: 256 }},
        false,
        ["decrypt"]
      );
      const plainBuf = await crypto.subtle.decrypt(
        {{ name: "AES-GCM", iv: b64ToBytes(payload.iv) }},
        aesKey,
        b64ToBytes(payload.ct)
      );
      return new TextDecoder().decode(plainBuf);
    }}

    async function tryUnlock(password, remember) {{
      const btn = document.getElementById("lock-submit");
      const err = document.getElementById("lock-error");
      btn.disabled = true;
      btn.textContent = "Decrypting…";
      err.hidden = true;
      try {{
        const htmlStr = await decryptWithPassword(password);
        if (remember) sessionStorage.setItem(SESSION_KEY, password);
        const root = document.getElementById("app-root");
        root.innerHTML = htmlStr;
        root.hidden = false;
        document.getElementById("lock-screen").remove();
        document.getElementById("encrypted-payload").remove();
        if (typeof window.initVoleyApp === "function") {{
          window.initVoleyApp();
        }} else {{
          window.addEventListener("load", () => window.initVoleyApp && window.initVoleyApp(), {{ once: true }});
        }}
      }} catch (_e) {{
        sessionStorage.removeItem(SESSION_KEY);
        err.hidden = false;
        btn.disabled = false;
        btn.textContent = "Unlock";
        document.getElementById("lock-pw").select();
      }}
    }}

    document.addEventListener("DOMContentLoaded", () => {{
      const saved = sessionStorage.getItem(SESSION_KEY);
      if (saved) {{
        tryUnlock(saved, true);
      }}
      document.getElementById("lock-form").addEventListener("submit", (e) => {{
        e.preventDefault();
        const pw = document.getElementById("lock-pw").value;
        const rem = document.getElementById("lock-remember").checked;
        if (pw) tryUnlock(pw, rem);
      }});
    }});
  }})();
  </script>
</body>
</html>
"""
    return head_part + locked_body


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Fail if docs/index.html differs from generated output (unencrypted mode)")
    parser.add_argument("--no-encrypt", action="store_true", help="Build unencrypted HTML for local inspection")
    args = parser.parse_args()

    rendered = build_site()
    if args.check:
        if not OUT_HTML.exists() or OUT_HTML.read_text(encoding="utf-8") != rendered:
            print("ERROR: docs/index.html is out of sync with research.md.", file=sys.stderr)
            return 1
        print("OK: docs/index.html is in sync with research.md (all lossless checks passed).")
        return 0

    pw = None if args.no_encrypt else load_password()
    if pw:
        rendered = wrap_with_aes_lock(rendered, pw)
        mode_note = "AES-256-GCM ENCRYPTED"
    else:
        mode_note = "UNENCRYPTED (set VOLEY_SITE_PASSWORD or .env to encrypt)"

    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(rendered, encoding="utf-8")
    print(f"Built {OUT_HTML} ({len(rendered):,} bytes) [{mode_note}] — ALL lossless assertions PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
