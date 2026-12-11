"""Show gate: checks anything an agent is about to show its owner (visuals, posts, reports, site copy) before it is shown.

Same design as the nightly audit and the site gate, applied to every output:
  his words     the owner's ask travels whole (--ask file, verbatim). Missing ask = FAIL. A duplicated input
                link in the ask = FAIL (ask him before running on a bad input). A model he named that did not make
                the output = FAIL (named model does the work).
  code checks   deterministic: slide numbers on visuals (OCR, full image and corners), JPEG first (no GIF/MP4 before
                his OK), never GIF and MP4 of the same piece, size caps, banned words and phrases, em dashes,
                bullets, comment-keyword CTA in post text, brand names in posts, hidden unicode, secrets.
  judges        vision/text judges from a family other than the maker's and other than the agent's own (anthropic),
                each from a different family, score against the owner's best-performing library. A judge that did
                not run is ERROR, never PASS. Visuals and posts are never PASS without judges.
  repeat rule   every FAIL (gate or owner rejection, `aqh show label`) goes to an append-only ledger. A check or judge
                tag that failed on 2 different days becomes hard: one judge reporting it fails the item.
  receipt       gate-receipt.json holds a sha256 per item; `aqh show verify` proves the files about to be shown are
                the files that passed.

Verdicts: PASS, FAIL, ERROR. FAIL and ERROR are never shown to the owner.

CLI:
  aqh show check ITEM... --kind visual|post|report|copy --ask ask.txt --made-by MODEL \
                 --builder-session ID --checker-session ID [--rulebook rulebooks/show-cesar.toml] \
                 [--library DIR] [--judges N | --judge PRESET ...] [--approved-final] [--ledger FILE] [--out DIR]
  aqh show verify ITEM... --receipt DIR/gate-receipt.json
  aqh show label --ledger FILE --item NAME --tags slide_numbers,low_density --note "his words" [--date YYYY-MM-DD]
exit 0 PASS, 1 FAIL, 2 ERROR/usage
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None

from .qa.gate import HIDDEN_UNICODE, SECRET

DEFAULT_RULEBOOK = Path(__file__).resolve().parents[1] / "rulebooks" / "show-cesar.toml"
IMAGE = {".jpg", ".jpeg", ".png", ".webp"}
MOTION = {".gif", ".mp4", ".mov", ".webm"}
TEXT = {".md", ".txt", ".html", ".htm"}
SLIDE_NUM = re.compile(r"(?<![\d/])(\d{1,2})\s*/\s*(\d{1,2})(?![\d/])|\b(?:slide|frame|page|part|mark)\s*#?\d{1,2}\b", re.I)


def slide_hits(text: str) -> list[str]:
    """'1/7', '3 / 6', 'Slide 2'. N/M counts only when 1 <= N <= M <= 30, so '24/7' is not a slide number."""
    out = []
    for m in SLIDE_NUM.finditer(text):
        if m.group(1) and not (1 <= int(m.group(1)) <= int(m.group(2)) <= 30):
            continue
        out.append(m.group(0))
    return out


@dataclass
class Finding:
    item: str
    check: str
    status: str  # FAIL | ERROR
    why: str
    snippet: str = ""

    def row(self) -> str:
        s = f" `{self.snippet[:80]}`" if self.snippet else ""
        return f"- **{self.status}** {self.item}: {self.check}: {self.why}{s}"


def load_rulebook(path: str | Path | None) -> dict:
    if tomllib is None:  # pragma: no cover
        raise RuntimeError("Python 3.11+ needed (tomllib)")
    with open(path or DEFAULT_RULEBOOK, "rb") as f:
        return tomllib.load(f)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ---------------------------------------------------------------- his words

URL = re.compile(r"https?://[^\s<>\"')\]]+")


def check_ask(ask_text: str | None, made_by: str, rb: dict) -> list[Finding]:
    out = []
    if not ask_text or not ask_text.strip():
        return [Finding("(ask)", "his_words_missing", "FAIL", "no verbatim ask attached; his words travel whole")]
    urls = [u.rstrip(".,;") for u in URL.findall(ask_text)]
    for u, n in Counter(urls).items():
        if n > 1:
            out.append(Finding("(ask)", "duplicate_input", "FAIL", f"the same link appears {n} times; ask him before running", u))
    low, mb = ask_text.lower(), (made_by or "").lower()
    for name, tokens in (rb.get("ask", {}).get("named_models") or {}).items():
        if re.search(r"\b" + re.escape(name.lower()) + r"\b", low):
            if not mb:
                out.append(Finding("(ask)", "named_model_unproven", "FAIL", f"he named {name}; --made-by not given", name))
            elif not any(t.lower() in mb for t in tokens):
                out.append(Finding("(ask)", "named_model_substituted", "FAIL", f"he named {name}; made by {made_by}", made_by))
    return out


# ---------------------------------------------------------------- text checks

def _words_re(words: list[str]) -> re.Pattern | None:
    words = [w for w in words if w.strip()]
    if not words:
        return None
    return re.compile(r"(?<![A-Za-z])(?:" + "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True)) + r")(?![A-Za-z])", re.I)


def check_text(name: str, text: str, kind: str, rb: dict, from_ocr: bool = False) -> list[Finding]:
    out = []
    t = rb.get("text", {})
    add = lambda c, why, snip="": out.append(Finding(name, c, "FAIL", why, snip))  # noqa: E731
    rx = _words_re(t.get("banned_words", []) + t.get("banned_phrases", []))
    if rx:
        for m in {m.group(0).lower() for m in rx.finditer(text)}:
            add("banned_phrase", "on his banned list", m)
    if from_ocr:
        return out
    if HIDDEN_UNICODE.search(text):
        add("hidden_unicode", "invisible or direction-changing characters")
    for nm, r in SECRET:
        if r.search(text):
            add("secret", f"looks like a {nm}")
    if t.get("no_em_dash", True) and "—" in text:
        add("em_dash", "em dash in text", text[max(0, text.index("—") - 30): text.index("—") + 30])
    if kind == "post":
        p = rb.get("post", {})
        cta = p.get("cta_in_text")
        if cta and (m := re.search(cta, text)):
            add("cta_in_text", "the hook/CTA goes on the infographic, never in the text", m.group(0))
        for ch in p.get("bullet_chars", []):
            if ch in text:
                add("bullets", "hyphens, not bullets", ch)
                break
        brx = _words_re(p.get("banned_brands", []))
        if brx and (m := brx.search(text)):
            add("brand_in_post", "no brand name in posts", m.group(0))
        tags = re.findall(r"(?<!\w)#\w+", text)
        if len(tags) > int(p.get("max_hashtags", 3)):
            add("hashtag_stack", f"{len(tags)} hashtags")
    return out


# ---------------------------------------------------------------- visuals

def tesseract_ok() -> bool:
    return shutil.which("tesseract") is not None


def _tess(path: str, psm: str) -> str:
    r = subprocess.run(["tesseract", path, "-", "--psm", psm], capture_output=True, text=True, timeout=120)
    return r.stdout


def ocr(path: Path) -> tuple[str, list[str]]:
    """Full-image text plus slide-number hits from upscaled corner crops (where carousels put '1/7')."""
    full = _tess(str(path), "11")
    hits = slide_hits(full)
    try:
        from PIL import Image, ImageOps
    except ImportError:
        raise RuntimeError("Pillow is needed for the corner scan (pip install pillow)") from None
    im = Image.open(path).convert("L")
    W, H = im.size
    bw, bh = int(W * 0.30), int(H * 0.16)
    boxes = [(0, 0, bw, bh), (W - bw, 0, W, bh), (0, H - bh, bw, H), (W - bw, H - bh, W, H),
             (int(W * .35), 0, int(W * .65), bh), (int(W * .35), H - bh, int(W * .65), H)]
    with tempfile.TemporaryDirectory() as td:
        tmp = os.path.join(td, "c.png")
        for b in boxes:
            c = im.crop(b)
            c = c.resize((c.width * 3, c.height * 3))
            for img in (c, ImageOps.autocontrast(c, cutoff=2)):
                img.save(tmp)
                for psm in ("11", "6"):
                    hits += slide_hits(_tess(tmp, psm))
    return full, sorted({re.sub(r"\s+", "", h) for h in hits})


def image_size(p: Path) -> tuple[int, int] | None:
    try:
        from PIL import Image
        with Image.open(p) as im:
            return im.size
    except Exception:  # noqa: BLE001
        return None


def check_visual(p: Path, rb: dict, approved_final: bool, all_items: list[Path]) -> tuple[list[Finding], str]:
    v = rb.get("visual", {})
    out, ext, name = [], p.suffix.lower(), p.name
    if ext in MOTION:
        if v.get("jpeg_first", True) and not approved_final:
            out.append(Finding(name, "jpeg_first", "FAIL", "GIF/MP4 only after he okayed the JPEG preview (--approved-final)"))
        sibs = {q.suffix.lower() for q in all_items if q.stem == p.stem and q.suffix.lower() in MOTION}
        if {".gif", ".mp4"} <= sibs:
            out.append(Finding(name, "gif_and_mp4", "FAIL", "only GIF or MP4, never both"))
        return out, ""
    cap = int(v.get("max_jpeg_kb", 1024))
    if p.stat().st_size > cap * 1024:
        out.append(Finding(name, "too_heavy", "FAIL", f"{p.stat().st_size // 1024} KB > {cap} KB preview cap"))
    if not tesseract_ok():
        out.append(Finding(name, "ocr_unavailable", "ERROR", "tesseract not installed: slide numbers and banned words not checked"))
        return out, ""
    try:
        text, hits = ocr(p)
    except RuntimeError as e:
        out.append(Finding(name, "ocr_unavailable", "ERROR", str(e)))
        return out, ""
    if v.get("no_slide_numbers", True) and hits:
        out.append(Finding(name, "slide_numbers", "FAIL", "slide/frame numbering on the visual", ", ".join(hits)))
    out += check_text(name, text, "visual", rb, from_ocr=True)
    return out, text


# ---------------------------------------------------------------- judges

def judge_presets(made_by: str, n: int, rb: dict, explicit: list[str] | None = None) -> list[str]:
    """n judges: none from the maker's family, none from an excluded family (the agent's own), all different families."""
    from .adapters.llm_api import resolve_preset
    from .families import family, UnknownModel
    excl = set(rb.get("judges", {}).get("exclude_families", ["anthropic"]))
    try:
        excl.add(family(made_by))
    except (UnknownModel, ValueError):
        pass
    out = []
    for p in explicit or rb.get("judges", {}).get("pool", []):
        try:
            f = family(resolve_preset(p)["model"])
        except (UnknownModel, ValueError, KeyError):
            continue
        if f not in excl:
            out.append(p)
            excl.add(f)
        if len(out) == n:
            break
    return out


def _data_uri(p: Path, max_side: int = 1024) -> str:
    raw, mime = p.read_bytes(), {".png": "image/png", ".webp": "image/webp", ".gif": "image/gif"}.get(p.suffix.lower(), "image/jpeg")
    try:
        from PIL import Image
        import io
        with Image.open(p) as im:
            im = im.convert("RGB")
            im.thumbnail((max_side, max_side))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=85)
            raw, mime = buf.getvalue(), "image/jpeg"
    except Exception:  # noqa: BLE001
        pass
    return f"data:{mime};base64," + base64.b64encode(raw).decode()


def vision_chat(preset: str, system: str, parts: list[dict], max_tokens: int = 1500, tag: str = "") -> tuple[str, dict]:
    """One OpenAI-compatible chat call with image parts. Books cost in the spend ledger; obeys the cap."""
    from . import spend
    from .adapters.llm_api import resolve_preset, _scrub
    cfg = resolve_preset(preset)
    if cfg.get("anthropic"):
        raise RuntimeError("vision judges use OpenAI-compatible endpoints only")
    key = os.environ.get(cfg["key"], "")
    if not key:
        raise RuntimeError(f"env var {cfg['key']} is not set (needed for {preset})")
    spend.guard()
    body = {"model": cfg["model"], "temperature": 0, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": parts}]}
    if "openrouter" in cfg["url"]:
        body["usage"] = {"include": True}
    req = urllib.request.Request(cfg["url"], data=json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"}, method="POST")
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            d = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise RuntimeError(_scrub(f"{preset} HTTP {e.code}: {e.read().decode(errors='replace')[:300]}", key)) from None
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(_scrub(f"{preset} error: {e}", key)) from None
    text = d["choices"][0]["message"].get("content") or ""
    u = d.get("usage", {})
    c = u.get("cost")
    usd = float(c) if isinstance(c, (int, float)) else 0.0
    spend.book(cfg["model"], usd, tag=tag or preset)
    return text, {"model": cfg["model"], "family": cfg["family"], "usd": round(usd, 6), "seconds": round(time.time() - t0, 1)}


def judge_item(p: Path, kind: str, ask: str, text: str, library: list[Path], preset: str, rb: dict, set_size: int = 1) -> tuple[dict, dict]:
    from .adapters.llm_api import parse_json
    j = rb.get("judges", {})
    tags = j.get("tags", [])
    system = (j.get("rubric", "") + "\n\nAllowed tags: " + ", ".join(tags) +
              '\nReply with JSON only: {"score": 1-10, "tags": [..], "reasons": "two sentences"}')
    parts: list[dict] = [{"type": "text", "text": "THE OWNER'S ASK (verbatim):\n" + (ask or "(none)")}]
    if library:
        parts.append({"type": "text", "text": f"REFERENCE: {len(library)} of the owner's best-performing posts' images."})
        parts += [{"type": "image_url", "image_url": {"url": _data_uri(q, 768)}} for q in library]
    one_of = f" It is one of {set_size} items made for this ask; grade it alone, not the count." if set_size > 1 else ""
    parts.append({"type": "text", "text": f"ITEM TO GRADE ({kind}, file {p.name}).{one_of}"})
    if p.suffix.lower() in IMAGE | {".gif"}:
        parts.append({"type": "image_url", "image_url": {"url": _data_uri(p)}})
    else:
        parts.append({"type": "text", "text": text[:20000]})
    raw, meta = vision_chat(preset, system, parts, tag=f"show:{p.name}")
    v = parse_json(raw)
    v["score"] = float(v.get("score", 0))
    v["tags"] = [t for t in v.get("tags", []) if t in tags]
    return v, meta


# ---------------------------------------------------------------- repeat-offender ledger

def ledger_rows(path: Path | None) -> list[dict]:
    if not path or not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def promoted(path: Path | None, after: int = 2) -> set[str]:
    days: dict[str, set] = {}
    for r in ledger_rows(path):
        days.setdefault(r.get("check", ""), set()).add(r.get("date", ""))
    return {c for c, d in days.items() if c and len(d) >= after}


def append_ledger(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- run

def run_show(items: list[str], kind: str, ask_text: str | None, made_by: str = "", builder_session: str = "",
             checker_session: str = "", rulebook: str | None = None, library: str | None = None, judges: int = 0,
             explicit: list[str] | None = None, approved_final: bool = False, ledger: str | None = None, out: str | None = None) -> dict:
    rb = load_rulebook(rulebook)
    paths = [Path(i) for i in items]
    findings: list[Finding] = []
    if not builder_session or not checker_session:
        findings.append(Finding("(gate)", "checker_unknown", "ERROR", "--builder-session and --checker-session are both needed"))
    elif builder_session == checker_session:
        findings.append(Finding("(gate)", "self_check", "ERROR", "the session that made it cannot pass it"))
    findings += check_ask(ask_text, made_by, rb)
    texts: dict[str, str] = {}
    for p in paths:
        if not p.is_file():
            findings.append(Finding(p.name, "missing", "ERROR", "file not found"))
            continue
        ext = p.suffix.lower()
        if ext in IMAGE | MOTION:
            f, t = check_visual(p, rb, approved_final, paths)
            findings += f
            texts[p.name] = t
        elif ext in TEXT:
            t = p.read_text(encoding="utf-8", errors="replace")
            texts[p.name] = t
            findings += check_text(p.name, t, kind, rb)
        else:
            findings.append(Finding(p.name, "unknown_type", "ERROR", f"no checks for {ext}"))

    led = Path(ledger) if ledger else None
    hard = promoted(led, int(rb.get("repeat", {}).get("promote_after_days", 2)))
    lib = sorted(q for q in Path(library).iterdir() if q.suffix.lower() in IMAGE)[: int(rb.get("judges", {}).get("library_max", 6))] if library else []
    needs_judges = kind in set(rb.get("judges", {}).get("required_for", ["visual", "post"]))
    want = judges or (len(explicit) if explicit else 0)
    presets = judge_presets(made_by, want, rb, explicit) if want else []
    votes: dict[str, list] = {}
    if want and len(presets) < want:
        findings.append(Finding("(gate)", "judges_unavailable", "ERROR", f"only {len(presets)} judge(s) outside the maker's and agent's families"))
    pass_score = float(rb.get("judges", {}).get("pass_score", 7))
    blocking = set(rb.get("judges", {}).get("blocking_tags", []))
    for p in paths:
        if not p.is_file() or any(f.item == p.name and f.status == "FAIL" for f in findings):
            continue  # failed code checks: no need to spend on judges
        if not presets:
            if needs_judges:
                findings.append(Finding(p.name, "judges_not_run", "ERROR", f"a {kind} is never PASS without judges"))
            continue
        vs = []
        for pr in presets:
            try:
                v, meta = judge_item(p, kind, ask_text or "", texts.get(p.name, ""), lib, pr, rb, set_size=len(paths))
                ok = v["score"] >= pass_score and not (set(v["tags"]) & blocking)
                vs.append({"preset": pr, **meta, **v, "pass": ok})
            except Exception as e:  # noqa: BLE001
                vs.append({"preset": pr, "error": str(e)[:300]})
        votes[p.name] = vs
        ran = [x for x in vs if "error" not in x]
        if len(ran) < len(presets):
            findings.append(Finding(p.name, "judge_error", "ERROR", f"{len(presets) - len(ran)} judge(s) did not run"))
            continue
        hard_hit = sorted({t for x in ran for t in x["tags"] if t in hard})
        if hard_hit:
            findings.append(Finding(p.name, "repeat_offence", "FAIL", "a judge saw a rule he already rejected twice", ", ".join(hard_hit)))
        elif sum(x["pass"] for x in ran) * 2 <= len(ran):
            tags = Counter(t for x in ran for t in x["tags"])
            findings.append(Finding(p.name, "judges_fail", "FAIL",
                                    f"{sum(x['pass'] for x in ran)}/{len(ran)} judges pass; median score {sorted(x['score'] for x in ran)[len(ran) // 2]:.0f}",
                                    ", ".join(f"{t}x{n}" for t, n in tags.most_common(4))))

    per = {}
    for p in paths:
        st = {f.status for f in findings if f.item in (p.name, "(ask)", "(gate)")}
        per[p.name] = "ERROR" if "ERROR" in st and "FAIL" not in st else "FAIL" if "FAIL" in st else "PASS"
    verdict = "FAIL" if "FAIL" in per.values() else "ERROR" if "ERROR" in per.values() else "PASS"
    r = {"verdict": verdict, "kind": kind, "made_by": made_by, "builder_session": builder_session,
         "checker_session": checker_session, "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
         "items": {p.name: {"path": str(p), "sha256": sha(p) if p.is_file() else None, "verdict": per[p.name]} for p in paths},
         "findings": [asdict(f) for f in findings], "judges": presets, "votes": votes, "hard_rules": sorted(hard)}
    if led:
        day = time.strftime("%Y-%m-%d")
        append_ledger(led, [{"date": day, "item": f.item, "check": f.check, "source": "gate", "why": f.why}
                            for f in findings if f.status == "FAIL"] +
                      [{"date": day, "item": n, "check": t, "source": "judge"}
                       for n, vs in votes.items() for x in vs if "error" not in x and not x["pass"] for t in x["tags"]])
    if out:
        o = Path(out)
        o.mkdir(parents=True, exist_ok=True)
        (o / "gate-receipt.json").write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
        (o / "report.md").write_text(report_md(r), encoding="utf-8")
    return r


def report_md(r: dict) -> str:
    out = [f"# Show gate: {r['verdict']}", "", f"kind {r['kind']}, made by {r['made_by'] or '?'}, checked by {r['checker_session'] or '?'}, {r['time']}", ""]
    for n, v in r["items"].items():
        out.append(f"- {n}: **{v['verdict']}**")
    out += ["", "## Findings", ""] + [Finding(**f).row() for f in r["findings"]] if r["findings"] else ["", "No findings."]
    for n, vs in r["votes"].items():
        out += ["", f"## Judges on {n}", ""]
        for x in vs:
            out.append(f"- {x['preset']}: ERROR {x['error']}" if "error" in x else
                       f"- {x['preset']}: {x['score']:.0f}/10 {'pass' if x['pass'] else 'fail'} {x['tags']} {x.get('reasons', '')}")
    return "\n".join(out) + "\n"


def verify(items: list[str], receipt: str) -> tuple[bool, list[str]]:
    r = json.loads(Path(receipt).read_text(encoding="utf-8"))
    probs = [] if r.get("verdict") == "PASS" else [f"receipt verdict is {r.get('verdict')}, not PASS"]
    by_name = r.get("items", {})
    for i in items:
        p = Path(i)
        v = by_name.get(p.name)
        if not v:
            probs.append(f"{p.name}: not checked by the gate")
        elif not p.is_file():
            probs.append(f"{p.name}: file missing")
        elif sha(p) != v["sha256"]:
            probs.append(f"{p.name}: changed after the gate ran")
    return not probs, probs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="aqh show", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("items", nargs="+")
    c.add_argument("--kind", required=True, choices=["visual", "post", "report", "copy"])
    c.add_argument("--ask", help="file holding his message verbatim")
    c.add_argument("--made-by", default="")
    c.add_argument("--builder-session", default="")
    c.add_argument("--checker-session", default="")
    c.add_argument("--rulebook")
    c.add_argument("--library", help="folder of best-performing post images")
    c.add_argument("--judges", type=int, default=0)
    c.add_argument("--judge", action="append", help="preset or or:<openrouter model>; repeatable")
    c.add_argument("--approved-final", action="store_true", help="he okayed the JPEG preview; motion allowed")
    c.add_argument("--ledger")
    c.add_argument("--out")
    v = sub.add_parser("verify")
    v.add_argument("items", nargs="+")
    v.add_argument("--receipt", required=True)
    lb = sub.add_parser("label")
    lb.add_argument("--ledger", required=True)
    lb.add_argument("--item", required=True)
    lb.add_argument("--tags", required=True)
    lb.add_argument("--note", default="")
    lb.add_argument("--date", default=time.strftime("%Y-%m-%d"))
    a = ap.parse_args(argv)
    if a.cmd == "verify":
        ok, probs = verify(a.items, a.receipt)
        print("VERIFIED" if ok else "NOT VERIFIED\n" + "\n".join(probs))
        return 0 if ok else 1
    if a.cmd == "label":
        append_ledger(Path(a.ledger), [{"date": a.date, "item": a.item, "check": t.strip(), "source": "owner", "note": a.note}
                                       for t in a.tags.split(",") if t.strip()])
        print(f"logged {a.tags} for {a.item}")
        return 0
    ask = Path(a.ask).read_text(encoding="utf-8") if a.ask and Path(a.ask).is_file() else None
    r = run_show(a.items, a.kind, ask, a.made_by, a.builder_session, a.checker_session, a.rulebook, a.library,
                 a.judges, a.judge, a.approved_final, a.ledger, a.out)
    print(report_md(r))
    return {"PASS": 0, "FAIL": 1}.get(r["verdict"], 2)
