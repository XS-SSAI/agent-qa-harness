"""design-proof check: the components a site claims to borrow are really in its code.

Vendor-neutral. The site keeps a JSON file (default design-proof.json at the source root):

    {"items": [{"id": "...", "vendor": "21st", "ref": "26891",
                "files": [{"path": "src/pages/index.astro"}],
                "pages": ["/"],
                "markers": ["data-ref=\\"21st:26891\\""]}]}

The check FAILs when the file is missing or unreadable, when a listed file path does not exist in the
source, or when none of an item's markers appears in its listed source files or in the built HTML of
its listed pages. It never fetches anything.

With `require_skill_events = true` the file also needs a `skills_evidence` list: one entry per builder session,
each either `"status": "no evidence"` or `skill_calls` that all carry `skill`, `event_id` and `at` (taken from
the session transcript). `required_skills` names skills that must appear at least once with an event id.
The check can't open transcripts, so it checks that the ids are given, not that they are real.
"""
from __future__ import annotations

import json
from pathlib import Path


def check_design_proof(pages: dict, src: str | Path | None, rb: dict, finding_cls) -> list:
    cfg = rb.get("design_proof") or {}
    if not cfg.get("required"):
        return []
    F = finding_cls
    name = cfg.get("file", "design-proof.json")
    if not src:
        return [F("design_proof", "ERROR", "(site)", 1, "", f"the rulebook requires {name}; run with --src pointing at the site source")]
    root = Path(src)
    proof = root / name
    if not proof.is_file():
        return [F("design_proof", "FAIL", "(site)", 1, name, f"{name} is missing from the site source; list every borrowed component in it")]
    try:
        doc = json.loads(proof.read_text(encoding="utf-8"))
        items = doc["items"]
        assert isinstance(items, list)
    except Exception as e:  # noqa: BLE001
        return [F("design_proof", "FAIL", "(site)", 1, name, f"{name} can't be read as a design proof ({type(e).__name__}); it needs an items list")]
    out = []
    for n, it in enumerate(items):
        iid = str(it.get("id") or f"item {n + 1}")
        listed = [p for p in it.get("pages", []) if p in pages]
        where = listed or ["(site)"]
        files = [f.get("path", "") if isinstance(f, dict) else str(f) for f in it.get("files", [])]
        markers = [m for m in it.get("markers", []) if m]
        if not files:
            out += [F("design_proof", "FAIL", p, 1, iid, f"{iid}: no file paths listed") for p in where]
        texts = []
        for fp in files:
            p = root / fp
            if not fp or not p.is_file():
                out += [F("design_proof", "FAIL", pg, 1, iid, f"{iid}: listed file {fp!r} does not exist in the source", fp) for pg in where]
            else:
                texts.append(p.read_text(encoding="utf-8", errors="replace"))
        texts += [pages[p].html for p in listed]
        if not markers:
            out += [F("design_proof", "FAIL", p, 1, iid, f"{iid}: no marker listed (for example data-ref=\"vendor:id\")") for p in where]
        elif not any(m in t for m in markers for t in texts):
            out += [F("design_proof", "FAIL", p, 1, iid, f"{iid}: marker {markers[0]!r} not found in its source files or built page",
                      ", ".join(files)) for p in where]
    if cfg.get("require_skill_events") or cfg.get("required_skills"):
        out += _check_skills(doc, cfg, name, F)
    return out


def _check_skills(doc: dict, cfg: dict, name: str, F) -> list:
    ev = doc.get("skills_evidence")
    if not isinstance(ev, list) or not ev:
        return [F("design_proof_skills", "FAIL", "(site)", 1, name, f"{name} has no skills_evidence list; give each builder session's skill calls with transcript event ids")]
    out, seen = [], set()
    for n, e in enumerate(ev):
        sess = str(e.get("session") or f"entry {n + 1}")
        if str(e.get("status", "")).lower() == "no evidence":
            out.append(F("design_proof_skills", "NOTE", "(site)", 1, sess, f"{sess}: no transcript evidence"))
            continue
        calls = e.get("skill_calls")
        if not isinstance(calls, list):
            out.append(F("design_proof_skills", "FAIL", "(site)", 1, sess, f"{sess}: no skill_calls list and not marked \"no evidence\""))
            continue
        for c in calls:
            if not (isinstance(c, dict) and c.get("skill") and c.get("event_id") and c.get("at")):
                out.append(F("design_proof_skills", "FAIL", "(site)", 1, sess, f"{sess}: a skill call lacks skill, event_id or at: {str(c)[:80]}"))
            else:
                seen.add(str(c["skill"]).split(":")[-1])
    for sk in cfg.get("required_skills", []):
        if sk.split(":")[-1] not in seen:
            out.append(F("design_proof_skills", "FAIL", "(site)", 1, sk, f"required skill {sk} has no skill call with a transcript event id"))
    return out
