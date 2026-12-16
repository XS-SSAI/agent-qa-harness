"""Skill checks: a design skill only counts as used when the built site follows its rules.

The design-proof check (design_proof.py) shows a skill was *called* (transcript event ids). This module checks
the *result*: for each skill in the rulebook's `[design_proof] required_skills` (or `[skill_checks] skills`), a few
pass/fail rules taken from that skill's own SKILL.md, each citing the section it comes from. They run on the built
HTML and its CSS (inline <style>, style="" and linked local stylesheets), never fetch anything and cost nothing.

Rules a reader can only judge by reading the copy go to the rubric judges instead (rulebooks/site-skill-rubric.json,
items carry a `skill` field and are only asked when that skill is required). Rules that need eyes on a rendered
page (palette mood, collage look, card grids) are not covered here.

A skill is reported as used when: it has a transcript event in design-proof.json, none of its code checks failed,
and none of its judge items failed (when judges ran). See `summarize`.

`[skill_checks] waive = ["skill:<skill>:<check>"]` turns one check off for a site; give the reason in a comment.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

CHECKS: list[tuple[str, str, str, object]] = []   # (skill, check id, SKILL.md section, fn)


def check(skill: str, cid: str, section: str):
    def deco(fn):
        CHECKS.append((skill, cid, section, fn))
        return fn
    return deco


# ---------------------------------------------------------------- CSS

MASK_PROP = re.compile(r"(?:-webkit-)?mask(?:-[\w-]+)?", re.I)


@dataclass
class Rule:
    ctx: list            # enclosing @media/@supports/... heads
    sel: str             # selector, "@font-face" or "@keyframes name"
    decls: list          # [(prop, value)]
    origin: str          # where the CSS came from (page path, file)


def parse_css(css: str, origin: str = "") -> list[Rule]:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out: list[Rule] = []

    def decls(body: str):
        body = re.sub(r"[^;{}]*\{[^{}]*\}", "", body)
        res = []
        for d in body.split(";"):
            if ":" in d:
                p, v = d.split(":", 1)
                res.append((p.strip().lower(), v.strip()))
        return res

    def walk(s: str, ctx: list):
        i = 0
        while True:
            j = s.find("{", i)
            if j < 0:
                return
            head = s[i:j].split(";")[-1].split("}")[-1].strip()
            depth, k = 1, j + 1
            while k < len(s) and depth:
                depth += {"{": 1, "}": -1}.get(s[k], 0)
                k += 1
            body = s[j + 1:k - 1]
            low = head.lower()
            if low.startswith(("@media", "@supports", "@layer", "@container", "@document")):
                walk(body, ctx + [head])
            elif low.startswith(("@keyframes", "@-webkit-keyframes")):
                out.append(Rule(ctx, head, [], origin))
            else:
                out.append(Rule(ctx, head, decls(body), origin))
                if "{" in body and not low.startswith("@"):
                    walk(body, ctx + [head])
            i = k

    walk(css, [])
    return out


def _page_css(pg, site_dir: Path | None) -> list[tuple[str, str]]:
    """(origin, css) for one page: inline <style>, linked local stylesheets."""
    out = [(pg.path, m) for m in re.findall(r"<style[^>]*>(.*?)</style>", pg.html, flags=re.S | re.I)]
    for tag in re.findall(r"<link\b[^>]*>", pg.html, flags=re.I):
        if not re.search(r"rel=[\"']?stylesheet", tag, re.I):
            continue
        m = re.search(r"href=[\"']?([^\"' >]+)", tag, re.I)
        if not m or re.match(r"(https?:)?//", m.group(1)) or not site_dir:
            continue
        f = site_dir / m.group(1).split("?")[0].lstrip("/")
        if f.is_file():
            out.append((f.relative_to(site_dir).as_posix(), f.read_text(encoding="utf-8", errors="replace")))
    return out


@dataclass
class Ctx:
    pages: dict
    site_dir: Path | None
    src: Path | None
    proof: dict | None
    page_kind: object = None
    skills: tuple = ()
    rules: list = field(default_factory=list)
    root_vars: dict = field(default_factory=dict)
    mask_vars: set = field(default_factory=set)

    @classmethod
    def build(cls, pages, site_dir, src, proof, page_kind):
        c = cls(pages, site_dir, src, proof, page_kind)
        seen = set()
        for pg in pages.values():
            for origin, css in _page_css(pg, site_dir):
                if (origin if not origin.startswith("/") else css) in seen:
                    continue
                seen.add(origin if not origin.startswith("/") else css)
                c.rules += parse_css(css, origin)
            for n in pg.root.walk():
                if n.attrs.get("style"):
                    c.rules.append(Rule([], f"[style] {n.tag}", [(p.strip().lower(), v.strip()) for p, _, v in
                                                                  (d.partition(":") for d in n.attrs["style"].split(";")) if v], pg.path))
        uniq: dict = {}
        for r in c.rules:      # Astro inlines the same CSS into every page: one rule, counted once, first page named
            key = (tuple(r.ctx), r.sel, tuple(r.decls))
            if key in uniq:
                uniq[key][1] += 1
            else:
                uniq[key] = [r, 0]
        c.rules = []
        for r, more in uniq.values():
            if more:
                r.origin = f"{r.origin} (+{more} more)"
            c.rules.append(r)
        mask_use, other_use = set(), set()
        for r in c.rules:
            for p, v in r.decls:
                if p.startswith("--"):
                    c.root_vars.setdefault(p, v)
                for name in re.findall(r"var\(\s*(--[\w-]+)", v):
                    (mask_use if MASK_PROP.fullmatch(p) else other_use).add(name)
        c.mask_vars = mask_use - other_use     # used only inside mask properties: alpha, not a theme color
        return c

    def resolve(self, v: str, depth=0) -> str:
        if depth > 5:
            return v
        return re.sub(r"var\(\s*(--[\w-]+)\s*(?:,\s*([^)]*))?\)",
                      lambda m: self.resolve(self.root_vars.get(m.group(1), m.group(2) or ""), depth + 1), v)

    def decls(self, prop_re: str):
        for r in self.rules:
            if r.sel.startswith("@keyframes"):
                continue
            for p, v in r.decls:
                if re.fullmatch(prop_re, p):
                    yield r, p, v


# ---------------------------------------------------------------- text helpers

GENERIC_FONTS = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "inherit", "initial", "unset", "revert",
                 "ui-sans-serif", "ui-serif", "ui-monospace", "ui-rounded", "emoji", "math", "fangsong"}
EMOJI = re.compile("[\U0001F300-\U0001FAFF\U0001F000-\U0001F2FF☀-➿⭐⭕]")
NUMBER_LABEL = re.compile(r"^\s*(0[1-9]|\d{1,2}\s*/\s*\d{1,2}|\d{1,2}\s+of\s+\d{1,2}|(step|stage|slide|frame)\s+\d+(\s*/\s*\d+)?)\s*[.:)]?\s*$", re.I)


def headings(pg):
    return [n for n in pg.root.walk() if not n.hidden and re.fullmatch(r"h[1-6]", n.tag)]


def ctas(pg):
    out = []
    for n in pg.root.walk():
        if n.hidden:
            continue
        if n.tag == "button" or (n.tag == "input" and n.attrs.get("type") in ("submit", "button")) \
                or (n.tag == "a" and (re.search(r"(^|[\s_-])(btn|button|cta)([\s_-]|$)", n.cls()) or n.attrs.get("role") == "button")):
            out.append(n)
    return out


def label_of(n) -> str:
    return (n.text() or n.attrs.get("value") or n.attrs.get("aria-label") or "").strip()


def first_family(ctx: Ctx, v: str) -> str:
    v = ctx.resolve(v)
    return v.split(",")[0].strip().strip("\"'").lower()


FONT_SIZE_TOKEN = re.compile(r"(?:[\d.]+(?:px|rem|em|%|pt|pc|vw|vh|vmin|vmax|ch|ex|lh|rlh|cqw|cqi|q|mm|cm|in)|0"
                             r"|(?:xx?-|x{3}-)?(?:small|large)|medium|smaller|larger"
                             r"|(?:clamp|calc|min|max)\(.*\))(?:/\S+)?", re.I)


def font_shorthand_family(v: str) -> str:
    """Family part of a `font:` shorthand ("500 13px/1.4 'Public Sans', sans-serif" -> "'Public Sans', sans-serif").

    Style, variant, weight and stretch come before the size; the family is everything after the size token.
    Returns "" for keyword values (inherit, caption, ...) that carry no size.
    """
    toks, cur, depth, quote = [], "", 0, ""
    for ch in v.strip():
        if quote:
            cur += ch
            quote = "" if ch == quote else quote
        elif ch in "\"'":
            cur, quote = cur + ch, ch
        elif ch == "(":
            cur, depth = cur + ch, depth + 1
        elif ch == ")":
            cur, depth = cur + ch, max(0, depth - 1)
        elif ch.isspace() and depth == 0:
            if cur:
                toks.append(cur)
            cur = ""
        else:
            cur += ch
    if cur:
        toks.append(cur)
    for i, t in enumerate(toks[:-1]):
        if FONT_SIZE_TOKEN.fullmatch(t):
            return " ".join(toks[i + 1:])
    return ""


def fam_list(ctx: Ctx, v: str) -> list[str]:
    return [f.strip().strip("\"'").lower() for f in ctx.resolve(v).split(",") if f.strip()]


def has_motion(ctx: Ctx) -> bool:
    if any(r.sel.lower().startswith(("@keyframes", "@-webkit-keyframes")) for r in ctx.rules):
        return True
    for _, p, v in ctx.decls(r"animation(-name)?|transition(-property)?"):
        if v.strip().lower() not in ("none", "0", "0s", "initial", "unset"):
            return True
    return False


def has_reduced_motion(ctx: Ctx) -> bool:
    return any("prefers-reduced-motion" in " ".join(r.ctx).lower() for r in ctx.rules) or \
        any("prefers-reduced-motion" in pg.html for pg in ctx.pages.values())


def form_fields(pg):
    for n in pg.root.walk():
        if n.hidden:
            continue
        if n.tag in ("select", "textarea") or (n.tag == "input" and n.attrs.get("type", "text") not in ("hidden", "submit", "button", "image", "reset")):
            yield n


def labelled(pg, n) -> bool:
    if n.attrs.get("aria-label") or n.attrs.get("aria-labelledby"):
        return True
    if any(a.tag == "label" for a in n.ancestors()):
        return True
    i = n.attrs.get("id")
    return bool(i) and any(l.attrs.get("for") == i for l in pg.find("label"))


def _phrase(ctx: Ctx, pat: str, what: str, tags=None):
    rx = re.compile(pat, re.I)
    for pg in ctx.pages.values():
        for n, t in pg.visible_blocks():
            if tags and n.tag not in tags:
                continue
            m = rx.search(t)
            if m:
                yield pg.path, n.line, t[:90], f'{what}: "{m.group(0)}"'


def _hover_ok(r: Rule) -> bool:
    return any(re.search(r"hover\s*:\s*hover", c, re.I) for c in r.ctx)


# ---------------------------------------------------------------- 21st-dev-components

@check("21st-dev-components", "no_demo_content", "§3 Port it properly")
def _(ctx):
    yield from _phrase(ctx, r"\blorem ipsum\b|\bdolor sit amet\b|\bJohn Doe\b|\bJane Doe\b|\bAcme( Inc| Corp)?\b|(?-i:\bYour (?:Company|Brand|Logo)\b)|\bplaceholder\b",
                       "demo or placeholder content left in")
    for pg in ctx.pages.values():
        for n in pg.find("img"):
            s = n.attrs.get("src", "")
            if re.search(r"placehold|placeholder|unsplash\.com/random|picsum\.photos|via\.placeholder|dummyimage", s, re.I):
                yield pg.path, n.line, s[:90], "placeholder image left in"


@check("21st-dev-components", "reduced_motion", "§3 Port it properly")
def _(ctx):
    if has_motion(ctx) and not has_reduced_motion(ctx):
        yield "(site)", 1, "", "the site animates but has no prefers-reduced-motion rule"


@check("21st-dev-components", "works_at_390", "§3 Port it properly")
def _(ctx):
    for pg in ctx.pages.values():
        vp = pg.meta("viewport") or ""
        if "width=device-width" not in vp.replace(" ", ""):
            yield pg.path, 1, vp, "no viewport meta with width=device-width, so the page can't fit a 390px phone"


@check("21st-dev-components", "element_listed", "§5 Report back")
def _(ctx):
    if ctx.proof is None:
        return
    items = ctx.proof.get("items") or []
    is21 = [it for it in items if str(it.get("vendor", "")).lower().startswith("21st")
            or any("21st" in str(m) for m in it.get("markers", []))]
    if not is21 and not str(ctx.proof.get("no_21st_reason", "")).strip():
        yield "(site)", 1, "design-proof.json", "no 21st.dev element is listed and no no_21st_reason is given"


# ---------------------------------------------------------------- ux-readability-and-page-length

@check("ux-readability-and-page-length", "paragraph_length", "§1 R1")
def _(ctx):
    for pg in ctx.pages.values():
        mid = []
        for n in pg.root.walk():
            if n.hidden or n.tag not in ("p", "li", "dd"):
                continue
            w = len(re.findall(r"\w+", n.text()))
            if w > 60:
                yield pg.path, n.line, n.text()[:90], f"paragraph of {w} words (hard fail over 60)"
            elif w > 40:
                mid.append(n)
        if len(mid) > 2:
            yield pg.path, mid[0].line, mid[0].text()[:90], f"{len(mid)} paragraphs of 41-60 words (hard fail over 2)"


@check("ux-readability-and-page-length", "sentence_length", "§1 R2")
def _(ctx):
    for pg in ctx.pages.values():
        for n in pg.root.walk():
            if n.hidden or n.tag not in ("p", "li", "dd", "blockquote"):
                continue
            for s in re.split(r"(?<=[.!?])\s+", n.text()):
                w = len(re.findall(r"\w+", s))
                if w > 35:
                    yield pg.path, n.line, s[:90], f"sentence of {w} words (hard fail over 35)"
                    break


@check("ux-readability-and-page-length", "h1_and_h2s", "§1 R3")
def _(ctx):
    for pg in ctx.pages.values():
        h1 = [n for n in pg.find("h1")]
        for n in h1:
            if len(n.text()) > 70:
                yield pg.path, n.line, n.text()[:90], f"H1 is {len(n.text())} characters (limit 70)"
            if re.search(r"\[\d+\]", n.text()):
                yield pg.path, n.line, n.text()[:90], "footnote marker in the H1"
        seen = {}
        for n in pg.find("h2"):
            k = re.sub(r"\W+", " ", n.text().lower()).strip()
            if k and k in seen:
                yield pg.path, n.line, n.text()[:90], "duplicate H2 on the page"
            seen[k] = 1


@check("ux-readability-and-page-length", "home_sections", "§1 R4")
def _(ctx):
    pg = ctx.pages.get("/")
    if not pg:
        return
    secs = [n for n in pg.find("section") if not any(a.tag == "section" for a in n.ancestors())]
    count, what = (len(secs), "top-level <section>s") if secs else (len(pg.find("h2")) + 1, "sections (H2s plus hero)")
    if count > 8:
        yield "/", 1, "", f"home page has {count} {what} (hard fail over 8)"


@check("ux-readability-and-page-length", "integrity_markers", "§1 R12")
def _(ctx):
    yield from _phrase(ctx, r"\bTODO\b|\bTBD\b|\bFIXME\b|Preview build|\[placeholder\]|\[\d+\]", "build note or marker visible")


# ---------------------------------------------------------------- premium-site-design-standard

@check("premium-site-design-standard", "font_families", "§2 Type rules")
def _(ctx):
    fams = {}
    for r, p, v in ctx.decls(r"font-family|font"):
        if r.sel == "@font-face":
            continue
        if p == "font":
            v = font_shorthand_family(ctx.resolve(v))
            if not v:
                continue
        f = first_family(ctx, v)
        if f and f not in GENERIC_FONTS and not f.startswith("var("):
            fams.setdefault(f, r.origin)
    if len(fams) > 2:
        yield "(site)", 1, ", ".join(sorted(fams)), f"{len(fams)} font families in use (limit 2)"


@check("premium-site-design-standard", "font_display_swap", "§2 Type rules")
def _(ctx):
    for r in ctx.rules:
        if r.sel == "@font-face":
            d = dict(r.decls)
            if d.get("font-display", "").lower() != "swap":
                yield "(site)", 1, f"{d.get('font-family', '?')} in {r.origin}", "@font-face without font-display: swap"


@check("premium-site-design-standard", "hover_in_media", "§6 Motion rules")
def _(ctx):
    for r in ctx.rules:
        if ":hover" in r.sel and not _hover_ok(r):
            yield "(site)", 1, f"{r.sel[:60]} in {r.origin}", "hover style outside @media (hover:hover)"


@check("premium-site-design-standard", "h2_claim_not_label", "§7 Copy rhythm rules")
def _(ctx):
    labels = {"features", "our features", "services", "our services", "about", "about us", "benefits", "testimonials",
              "our team", "pricing", "overview", "solutions", "our solutions", "why choose us", "what we do", "contact"}
    for pg in ctx.pages.values():
        if ctx.page_kind and ctx.page_kind(pg.path) in ("legal", "skip"):
            continue                                   # §7 is about marketing copy; terms and privacy keep plain labels
        for n in pg.find("h2"):
            if n.text().strip(" .:!").lower() in labels:
                yield pg.path, n.line, n.text(), "H2 is a label, not a claim"


@check("premium-site-design-standard", "image_dimensions", "§8 Quality checklist")
def _(ctx):
    for pg in ctx.pages.values():
        for n in pg.find("img"):
            if not (n.attrs.get("width") and n.attrs.get("height")):
                yield pg.path, n.line, n.attrs.get("src", "")[:90], "image without width and height (layout shift)"


# ---------------------------------------------------------------- anti-slop-frontend-design

def _gradient_text(ctx):
    for r in ctx.rules:
        d = dict(r.decls)
        clip = d.get("background-clip", "") + d.get("-webkit-background-clip", "")
        bg = ctx.resolve(d.get("background", "") + d.get("background-image", ""))
        if "text" in clip and "gradient" in bg:
            yield "(site)", 1, f"{r.sel[:60]} in {r.origin}", "gradient text (background-clip: text over a gradient)"


def _side_stripe(ctx):
    for r, p, v in ctx.decls(r"border-(left|right|inline-start|inline-end)(-width)?"):
        m = re.search(r"([\d.]+)px", ctx.resolve(v))
        if m and float(m.group(1)) > 1:
            yield "(site)", 1, f"{r.sel[:60]}: {p}: {v} in {r.origin}", "side-stripe border wider than 1px"


@check("anti-slop-frontend-design", "gradient_text", "§1 The slop catalogue")
def _(ctx):
    yield from _gradient_text(ctx)


@check("anti-slop-frontend-design", "stock_indigo", "§1 The slop catalogue")
def _(ctx):
    for r, p, v in ctx.decls(r"[\w-]+"):
        m = re.search(r"#(6366f1|4f46e5)\b", v, re.I)
        if m:
            yield "(site)", 1, f"{r.sel[:50]}: {p}: {v[:40]} in {r.origin}", f"stock indigo {m.group(0)}"


@check("anti-slop-frontend-design", "transition_all", "§1 The slop catalogue")
def _(ctx):
    for r, p, v in ctx.decls(r"transition(-property)?"):
        if re.search(r"(^|,|\s)all(\s|,|$)", v.lower()):
            yield "(site)", 1, f"{r.sel[:60]} in {r.origin}", "transition: all"


@check("anti-slop-frontend-design", "side_stripe", "§1 The slop catalogue")
def _(ctx):
    yield from _side_stripe(ctx)


@check("anti-slop-frontend-design", "vague_copy", "§1 The slop catalogue")
def _(ctx):
    yield from _phrase(ctx, r"\bunlock the power\b|\bseamless(ly)?\b|\bsupercharge\w*\b", "vague slop copy")


# ---------------------------------------------------------------- frontend-design

@check("frontend-design", "arrow_on_cta", "Design principles")
def _(ctx):
    for pg in ctx.pages.values():
        for n in ctx_ctas(pg):
            if re.search(r"[→➔➜⟶]\s*$|->\s*$", label_of(n)):
                yield pg.path, n.line, label_of(n)[:90], "arrow appended to the button label"


INLINE = {"span", "a", "b", "strong", "em", "i", "small", "time", "abbr", "mark", "sup", "sub"}


def _inline_text(n) -> str:
    """Text of n and its inline descendants only, so separate cards or rows don't add up to one string."""
    out = []
    for c in n.children:
        if isinstance(c, str):
            out.append(c)
        elif c.tag in INLINE and not c.hidden:
            out.append(_inline_text(c))
    return " ".join(out)


def ctx_ctas(pg):
    return ctas(pg)


@check("frontend-design", "middot_meta", "Design principles")
def _(ctx):
    for pg in ctx.pages.values():
        for n, t in pg.visible_blocks():
            if _inline_text(n).count("·") >= 2:
                yield pg.path, n.line, t[:90], "middot meta string (A · B · C)"


@check("frontend-design", "fake_numbering", "Design principles")
def _(ctx):
    for pg in ctx.pages.values():
        for n, t in pg.visible_blocks():
            if NUMBER_LABEL.match(t) and not any(a.tag == "ol" for a in n.ancestors()):
                yield pg.path, n.line, t, "number label used as decoration (01, 1/7, Step 1); only real ordered steps get numbers, in an <ol>"


@check("frontend-design", "ai_palette", "Design principles")
def _(ctx):
    allcss = " ".join(v for _, _, v in ctx.decls(r"[\w-]+")).lower()
    if "#f4f1ea" in allcss and "#d97757" in allcss:
        yield "(site)", 1, "#F4F1EA + #D97757", "the cream and terracotta pair the skill names as an AI default"


# ---------------------------------------------------------------- impeccable

# Conflict settled by César (15 Dec 2026): where premium-site-design-standard is also required,
# premium wins. Its type scale asks for display tracking near -0.045em, so the floor drops to -0.05em.
TRACK_FLOOR, TRACK_FLOOR_PREMIUM = -0.04, -0.05


@check("impeccable", "letter_spacing", "Typography")
def _(ctx):
    floor = TRACK_FLOOR_PREMIUM if "premium-site-design-standard" in ctx.skills else TRACK_FLOOR
    for r, p, v in ctx.decls(r"letter-spacing"):
        m = re.search(r"(-?[\d.]+)em", ctx.resolve(v))
        if m and float(m.group(1)) < floor - 1e-9:
            yield "(site)", 1, f"{r.sel[:60]}: {v} in {r.origin}", f"letter-spacing tighter than {floor}em"


@check("impeccable", "z_index", "Layout")
def _(ctx):
    for r, p, v in ctx.decls(r"z-index"):
        if re.fullmatch(r"9{3,}|\d{4,}", v.strip()):
            yield "(site)", 1, f"{r.sel[:60]}: z-index {v} in {r.origin}", "arbitrary z-index (999/9999)"


@check("impeccable", "reveal_gates_content", "Motion")
def _(ctx):
    for r in ctx.rules:
        d = dict(r.decls)
        if d.get("opacity", "").strip() in ("0", "0.0") and re.search(r"reveal|fade|animate|aos|in-view|appear", r.sel, re.I) \
                and not re.search(r"\.js\b|\[data-js|html\.|:not\(\.no-js", r.sel) \
                and not any("scripting" in c for c in r.ctx):
            yield "(site)", 1, f"{r.sel[:60]} in {r.origin}", "content starts invisible until a script reveals it; without JS it stays hidden"


@check("impeccable", "side_stripe", "Absolute bans")
def _(ctx):
    yield from _side_stripe(ctx)


@check("impeccable", "gradient_text", "Absolute bans")
def _(ctx):
    yield from _gradient_text(ctx)


# ---------------------------------------------------------------- ui-ux-pro-max

@check("ui-ux-pro-max", "zoom_allowed", "§1 Accessibility")
def _(ctx):
    for pg in ctx.pages.values():
        vp = (pg.meta("viewport") or "").replace(" ", "").lower()
        if "user-scalable=no" in vp or "user-scalable=0" in vp or re.search(r"maximum-scale=1(\.0)?(,|$)", vp):
            yield pg.path, 1, vp, "viewport blocks zoom"


@check("ui-ux-pro-max", "heading_order", "§1 Accessibility")
def _(ctx):
    for pg in ctx.pages.values():
        prev = 0
        for n in headings(pg):
            lv = int(n.tag[1])
            if prev and lv > prev + 1:
                yield pg.path, n.line, n.text()[:90], f"heading jumps from h{prev} to h{lv}"
            prev = lv


@check("ui-ux-pro-max", "form_labels", "§1 Accessibility")
def _(ctx):
    for pg in ctx.pages.values():
        for n in form_fields(pg):
            if not labelled(pg, n):
                yield pg.path, n.line, n.attrs.get("name") or n.attrs.get("placeholder") or n.tag, "form field without a label"


@check("ui-ux-pro-max", "emoji_icons", "§4 Style Selection")
def _(ctx):
    for pg in ctx.pages.values():
        for n in pg.root.walk():
            if n.hidden or n.tag not in ("h1", "h2", "h3", "h4", "button", "a", "li", "nav", "span", "i"):
                continue
            own = " ".join(c for c in n.children if isinstance(c, str))
            m = EMOJI.search(own)
            if m:
                yield pg.path, n.line, own.strip()[:60], f"emoji used as an icon ({m.group(0)})"


@check("ui-ux-pro-max", "lazy_images", "§3 Performance")
def _(ctx):
    for pg in ctx.pages.values():
        for n in pg.find("img")[3:]:
            if n.attrs.get("loading") != "lazy":
                yield pg.path, n.line, n.attrs.get("src", "")[:90], "image below the first three without loading=\"lazy\""


# ---------------------------------------------------------------- design-taste-frontend

@check("design-taste-frontend", "no_em_dash", "§9.G")
def _(ctx):
    for pg in ctx.pages.values():
        for n, t in pg.visible_blocks():
            if "—" in t or re.search(r"\s–\s", t):
                yield pg.path, n.line, t[:90], "em or en dash in visible text"
                break
        for n in pg.find("img"):
            if "—" in n.attrs.get("alt", ""):
                yield pg.path, n.line, n.attrs["alt"][:90], "em dash in alt text"


@check("design-taste-frontend", "no_pure_black", "§4.2 Color Calibration")
def _(ctx):
    for r, p, v in ctx.decls(r"color|background(-color)?|--[\w-]+|fill|stroke|border(-\w+)?"):
        if p in ctx.mask_vars:      # a variable used only in mask-image sets alpha, not a visible color
            continue
        if re.search(r"#000000\b|#000\b|rgb\(\s*0\s*,\s*0\s*,\s*0\s*\)", v, re.I):
            yield "(site)", 1, f"{r.sel[:50]}: {p}: {v[:40]} in {r.origin}", "pure black #000"


@check("design-taste-frontend", "banned_default_serif", "§4.1 Typography")
def _(ctx):
    for r, p, v in ctx.decls(r"font-family|font"):
        if p == "font":
            v = font_shorthand_family(ctx.resolve(v))
        for f in fam_list(ctx, v):
            if re.fullmatch(r"fraunces( variable)?|instrument[ _]serif", f):
                yield "(site)", 1, f"{r.sel[:50]}: {f} in {r.origin}", "Fraunces or Instrument Serif, banned as default fonts"
                break


@check("design-taste-frontend", "filler_words", "§9.D")
def _(ctx):
    yield from _phrase(ctx, r"\belevate\w*\b|\bunleash\w*\b|\bnext-gen\b|\brevolutioni[sz]\w*\b|\bseamless\b|\bJohn Doe\b|\bAcme\b",
                       "filler word or generic name")


# ---------------------------------------------------------------- landing-page-conversion-simplification

@check("landing-page-conversion-simplification", "cta_above_first_h2", "§1 Above the fold first")
def _(ctx):
    for path, pg in ctx.pages.items():
        if ctx.page_kind and ctx.page_kind(path) != "money" and path != "/":
            continue
        order = [n for n in pg.root.walk() if not n.hidden]
        h2 = next((i for i, n in enumerate(order) if n.tag == "h2"), len(order))
        cta = {id(n) for n in ctas(pg)}
        if not any(id(n) in cta for n in order[:h2]):
            yield path, 1, "", "no button before the first H2"


@check("landing-page-conversion-simplification", "no_placeholder_labels", "§2 Body")
def _(ctx):
    for pg in ctx.pages.values():
        for n in form_fields(pg):
            if n.attrs.get("placeholder") and not labelled(pg, n):
                yield pg.path, n.line, n.attrs["placeholder"][:90], "placeholder used as the field's only label"


@check("landing-page-conversion-simplification", "button_names_outcome", "§2 Body")
def _(ctx):
    for pg in ctx.pages.values():
        for n in ctas(pg):
            if label_of(n).strip(" .!").lower() in ("submit", "send", "click here", "go", "ok", "learn more", "continue"):
                yield pg.path, n.line, label_of(n), "button doesn't say what happens"


@check("landing-page-conversion-simplification", "no_fake_urgency", "Do not")
def _(ctx):
    yield from _phrase(ctx, r"\bonly \d+ (left|spots?|seats?|places?)\b|\b\d+ (people|customers|others) (bought|signed up|joined|are viewing)\b"
                            r"|\blimited time\b|\b(offer|deal|sale) ends\b|\bhurry\b|\bact now\b", "fake urgency or scarcity")


# ---------------------------------------------------------------- element tokens (his "Add that check", 15 Dec)

TW_PALETTE = r"(?:slate|gray|grey|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)"
COLOR_LIT = re.compile(r"#[0-9a-f]{3,8}\b|\b(?:rgba?|hsla?|oklch|oklab|lab|lch)\([^)]*\)", re.I)
TW_COLOR = re.compile(r"\b(?:bg|text|border|from|via|to|ring|fill|stroke|outline|decoration|shadow|divide|accent|caret)-(?:" + TW_PALETTE
                      + r"-\d{2,3}|\[#[0-9a-fA-F]{3,8}\]|\[(?:rgb|hsl)a?\([^\]]*\)\])")
TW_FONT = re.compile(r"\bfont-\[['\"]?([^\]'\"]+)")
FONT_DECL = re.compile(r"font-family\s*:\s*((?:\"[^\"\n]*\"|'[^'\n]*'|[^;}{<>\n\"'])+)", re.I)
FONT_OK = GENERIC_FONTS | {"system-ui", "-apple-system", "blinkmacsystemfont"}


def _norm_color(c: str) -> str:
    c = c.lower().replace(" ", "")
    m = re.fullmatch(r"#([0-9a-f])([0-9a-f])([0-9a-f])", c)
    return "#" + "".join(x * 2 for x in m.groups()) if m else c


def _rgb(c: str):
    """The (r, g, b) of a hex or rgb()/rgba() color literal, ignoring alpha; None for anything else."""
    c = c.strip().lower()
    m = re.fullmatch(r"#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})", c)
    if m:
        h = m.group(1)
        h = "".join(x * 2 for x in h) if len(h) in (3, 4) else h
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.fullmatch(r"rgba?\(\s*([\d.]+)(%?)[\s,]+([\d.]+)(%?)[\s,]+([\d.]+)(%?)\s*(?:[,/]\s*[\d.]+%?\s*)?\)", c)
    if m:
        vals = []
        for v, pct in zip(m.group(1, 3, 5), m.group(2, 4, 6)):
            x = float(v) * 2.55 if pct else float(v)
            vals.append(int(round(x)))
        return tuple(vals)
    return None


def on_palette(c: str, colors: set) -> bool:
    """A color is on the palette when it is a token value, or a token color at any alpha (rgba of a palette color)."""
    if _norm_color(c) in colors:
        return True
    rgb = _rgb(c)
    return rgb is not None and rgb in {_rgb(t) for t in colors}


def site_tokens(ctx: Ctx) -> tuple[set, set]:
    """Colors and font families the site defines as its own theme: values of custom properties (--x) and @font-face families."""
    colors, fonts = set(), set()
    for name, v in ctx.root_vars.items():
        if name in ctx.mask_vars:   # mask-only variables are not palette colors
            continue
        rv = ctx.resolve(v)
        colors |= {_norm_color(c) for c in COLOR_LIT.findall(rv)}
        if re.search(r"font|family|sans|serif|mono|display|heading|body", name):
            fonts |= {f for f in fam_list(ctx, rv) if f}
    for r in ctx.rules:
        if r.sel == "@font-face":
            f = dict(r.decls).get("font-family", "").strip("\"' ").lower()
            if f:
                fonts.add(f)
    return colors, fonts


def element_token_findings(ctx: Ctx):
    """Each 21st.dev or Mobbin element listed in design-proof.json uses the site's own fonts and colors: no hard-coded
    color that isn't one of the site's token values, no Tailwind default-palette color class, no font family the
    site doesn't define. Looks at the element's listed source files and, in the built pages, at the marked element."""
    if ctx.proof is None:
        return
    colors, fonts = site_tokens(ctx)
    for n, it in enumerate(ctx.proof.get("items") or []):
        vendor = str(it.get("vendor", "")).lower()
        markers = [str(m) for m in it.get("markers", []) if m]
        if not (vendor.startswith(("21st", "mobbin")) or any(re.search(r"21st|mobbin", m, re.I) for m in markers)):
            continue
        iid = str(it.get("id") or f"item {n + 1}")
        where = [p for p in it.get("pages", []) if p in ctx.pages] or ["(site)"]
        texts = []
        for f in it.get("files", []):
            fp = f.get("path", "") if isinstance(f, dict) else str(f)
            p = (ctx.src / fp) if ctx.src and fp else None
            if p and p.is_file():
                texts.append((fp, p.read_text(encoding="utf-8", errors="replace")))
        for path in where:
            pg = ctx.pages.get(path)
            if pg is None:
                continue
            for node in pg.root.walk():
                attrs = " ".join(f'{k}="{v}"' for k, v in node.attrs.items())
                if any(m in attrs or m.split("=")[-1].strip("\"'") in attrs for m in markers):
                    texts.append((f"built {path} <{node.tag}> line {node.line}", _node_markup(node)))
        bad = []
        for fname, t in texts:
            t_ = re.sub(r"var\(\s*--[\w-]+\s*(?:,[^)]*)?\)", "", t)          # var(--x, fallback) is a token use
            t_ = re.sub(r"--[\w-]+\s*:[^;]*;", "", t_)                       # defining a token is fine
            t_ = _strip_masks(t_)                                            # mask colors are alpha only
            off_c = sorted({c for c in COLOR_LIT.findall(t_) if not on_palette(c, colors)})
            off_tw = sorted({m.group(0) for m in TW_COLOR.finditer(t_)})
            off_f = set()
            for m in FONT_DECL.finditer(t_):
                off_f |= {f for f in fam_list(ctx, m.group(1)) if f and f not in fonts and f not in FONT_OK}
            for m in TW_FONT.finditer(t_):
                f = m.group(1).split(",")[0].replace("_", " ").strip().lower()
                if f not in fonts and f not in FONT_OK:
                    off_f.add(f)
            vals = off_c + off_tw + sorted(off_f)
            if vals:
                bad.append((fname, vals))
        for fname, vals in bad:
            for path in where:
                yield path, 1, iid, f"{iid}: off-token values in {fname}: {', '.join(vals[:8])}{' …' if len(vals) > 8 else ''}"


# Masks only use a color for its alpha: CSS mask properties, and canvas gradient stops in pure black, white or
# transparent (the usual fade-out mask). Their colors are not theme colors, so they are blanked before the token check.
MASK_DECL = re.compile(r"(?<![\w-])(?:-webkit-)?mask(?:-[\w-]+)?\s*:[^;}{]*", re.I)
_ALPHA_ONLY = (r"(?:#(?:000|fff)(?:[0-9a-f]|[0-9a-f]{2})?(?:000|fff)?|black|white|transparent"
               r"|rgba?\(\s*(?:0\s*,\s*0\s*,\s*0|255\s*,\s*255\s*,\s*255)\s*(?:,\s*[\d.]+%?\s*)?\))")
MASK_STOP = re.compile(r"addColorStop\(\s*[^,()]+(?:\([^()]*\)[^,()]*)*,\s*(['\"`])\s*" + _ALPHA_ONLY + r"\s*\1\s*\)", re.I)


def _strip_masks(t: str) -> str:
    return MASK_STOP.sub("", MASK_DECL.sub("", t))


def _node_markup(node) -> str:
    parts = []
    for n in node.walk():
        parts.append(" ".join(f'{k}="{v}"' for k, v in n.attrs.items()))
    return "\n".join(parts)


# ---------------------------------------------------------------- running

def skills_for(rb: dict) -> list[str]:
    cfg = rb.get("skill_checks") or {}
    if cfg.get("off"):
        return []
    sk = cfg.get("skills") or (rb.get("design_proof") or {}).get("required_skills") or []
    return [s.split(":")[-1] for s in sk]


def run_skill_checks(pages: dict, site_dir, src, rb: dict, finding_cls, page_kind=None) -> list:
    skills = skills_for(rb)
    tokens = bool((rb.get("design_proof") or {}).get("required")) and (rb.get("design_proof") or {}).get("check_tokens", True)
    if not skills and not tokens:
        return []
    F = finding_cls
    proof = None
    name = (rb.get("design_proof") or {}).get("file", "design-proof.json")
    if src and (Path(src) / name).is_file():
        try:
            proof = json.loads((Path(src) / name).read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            proof = None
    ctx = Ctx.build(pages, Path(site_dir) if site_dir else None, Path(src) if src else None, proof,
                    (lambda p: page_kind(p, rb)) if page_kind else None)
    ctx.skills = tuple(skills)
    waive = set((rb.get("skill_checks") or {}).get("waive", []))
    out = []
    if tokens:
        for page, line, snip, why in element_token_findings(ctx):
            out.append(F("design_proof_tokens", "FAIL", page, line, snip,
                         why + " (borrowed elements must use the site's own fonts and colors; 21st-dev-components §3)"))
    for skill, cid, section, fn in CHECKS:
        if skill not in skills or f"skill:{skill}:{cid}" in waive:
            continue
        seen = set()
        for page, line, snip, why in fn(ctx):
            key = (page, snip, why)
            if key in seen:
                continue
            seen.add(key)
            out.append(F(f"skill:{skill}:{cid}", "FAIL", page, line, snip, f"{why} ({skill} {section})"))
    for sk in skills:
        if not any(s == sk for s, *_ in CHECKS):
            out.append(F("skill_checks", "ERROR", "(site)", 1, sk, f"no code checks are written for skill {sk}; it can't be shown as used"))
    return out


def judge_items(rb: dict, path: str | Path | None = None) -> list[dict]:
    """Rubric items for the required skills, from site-skill-rubric.json (next to the rulebooks)."""
    skills = skills_for(rb)
    if not skills:
        return []
    p = Path(path) if path else Path(__file__).resolve().parents[1] / "rulebooks/site-skill-rubric.json"
    if not p.is_file():
        return []
    return [it for it in json.loads(p.read_text(encoding="utf-8"))["items"] if it.get("skill") in skills]


def summarize(findings: list, rb: dict, src, judged: bool) -> dict:
    """Per skill: was it called (transcript event), which code checks and judge items failed, and is it used."""
    skills = skills_for(rb)
    if not skills:
        return {}
    events = set()
    name = (rb.get("design_proof") or {}).get("file", "design-proof.json")
    try:
        doc = json.loads((Path(src) / name).read_text(encoding="utf-8")) if src else {}
        for e in doc.get("skills_evidence") or []:
            for c in e.get("skill_calls") or []:
                if isinstance(c, dict) and c.get("event_id") and c.get("at") and c.get("skill"):
                    events.add(str(c["skill"]).split(":")[-1])
    except Exception:  # noqa: BLE001
        pass
    jids = {it["id"]: it["skill"] for it in judge_items(rb)}
    out = {}
    for sk in skills:
        failed = sorted({f.check.split(":")[-1] for f in findings if f.check.startswith(f"skill:{sk}:") and f.status == "FAIL"})
        jfail = sorted({f.check.split(":", 1)[1] for f in findings if f.check.startswith("rubric:") and jids.get(f.check.split(":", 1)[1]) == sk and f.status == "FAIL"})
        n = sum(1 for s, *_ in CHECKS if s == sk)
        out[sk] = {"event": sk in events, "checks": n, "checks_failed": failed, "judge_items": sum(1 for v in jids.values() if v == sk),
                   "judge_failed": jfail, "judged": judged,
                   "used": sk in events and n > 0 and not failed and not jfail}
    return out
