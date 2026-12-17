"""Site-page gate: checks built HTML pages before they go live.

Two kinds of check, kept apart:
  code checks   deterministic, run offline on the built HTML (placeholders, fake clients, initials badges,
                unsourced stats, claims that contradict the offer, broken internal links, missing meta/schema,
                images without alt, hidden unicode, secrets, duplicate titles). A failed code check fails the page.
  rubric judges model judges from a different family than the builder grade each page against the site rubric
                (Playbook, CITED, expert-database gaps). A judge that did not run makes the page ERROR, never FAIL.

Verdicts per page: PASS, FAIL, ERROR. ERROR means "rerun needed": it says nothing about the page.
A site run PASSES only if every page passes. The receipt (gate-receipt.json) holds a sha256 of every page,
so a publish step can verify that the exact files it ships are the files that passed (`aqh site verify`).

CLI:
  aqh site check --dir dist --base-url https://example.com --rulebook rulebooks/site-default.toml \
                 [--rubric rulebooks/site-rubric.json --judges 1|2|3] [--net] [--src SRC] \
                 [--builder-session ID --checker-session ID] [--out results/site-DATE]
  aqh site verify --dir dist --receipt results/site-DATE/gate-receipt.json
exit 0 PASS, 1 FAIL, 2 usage/ERROR
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None

from .qa.gate import HIDDEN_UNICODE, SECRET
from .design_proof import check_design_proof
from .skill_checks import run_skill_checks, judge_items as skill_judge_items, summarize as skill_summary

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
BLOCK = {"p", "li", "td", "th", "dd", "dt", "figcaption", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6", "caption", "summary"}
DEFAULT_RULEBOOK = Path(__file__).resolve().parents[1] / "rulebooks" / "site-default.toml"


# ---------------------------------------------------------------- parsing

@dataclass
class Node:
    tag: str
    attrs: dict
    line: int
    parent: "Node | None" = None
    children: list = field(default_factory=list)   # Node or str
    hidden: bool = False                          # inside <script>/<style>/<template>/<noscript>

    def text(self) -> str:
        out = []
        for c in self.children:
            out.append(c if isinstance(c, str) else c.text())
        return re.sub(r"\s+", " ", " ".join(out)).strip()

    def cls(self) -> str:
        return self.attrs.get("class") or ""

    def walk(self):
        yield self
        for c in self.children:
            if isinstance(c, Node):
                yield from c.walk()

    def ancestors(self):
        p = self.parent
        while p is not None:
            yield p
            p = p.parent


class _Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", {}, 1)
        self.cur = self.root
        self.jsonld: list[tuple[int, str]] = []
        self._raw: list[str] | None = None
        self._raw_line = 0

    def handle_starttag(self, tag, attrs):
        a = {k: (v if v is not None else "") for k, v in attrs}
        line = self.getpos()[0]
        if tag == "script":
            self._raw, self._raw_line = [], line
            self._raw_ld = a.get("type", "").lower() == "application/ld+json"
            return
        n = Node(tag, a, line, self.cur, hidden=self.cur.hidden or tag in ("style", "template", "noscript"))
        self.cur.children.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        a = {k: (v if v is not None else "") for k, v in attrs}
        self.cur.children.append(Node(tag, a, self.getpos()[0], self.cur, hidden=self.cur.hidden))

    def handle_endtag(self, tag):
        if tag == "script":
            if self._raw is not None and getattr(self, "_raw_ld", False):
                self.jsonld.append((self._raw_line, "".join(self._raw)))
            self._raw = None
            return
        n = self.cur
        while n is not self.root and n.tag != tag:
            n = n.parent
        if n is not self.root:
            self.cur = n.parent

    def handle_data(self, data):
        if self._raw is not None:
            self._raw.append(data)
            return
        if data.strip() and not self.cur.hidden and self.cur.tag != "style":
            self.cur.children.append(data)


@dataclass
class Page:
    path: str          # site path, e.g. /pricing/
    file: str
    html: str
    root: Node
    jsonld: list
    sha256: str

    @classmethod
    def load(cls, file: Path, site_dir: Path) -> "Page":
        html = file.read_text(encoding="utf-8", errors="replace")
        b = _Builder()
        b.feed(html)
        b.close()
        rel = file.relative_to(site_dir).as_posix()
        path = "/" + (rel[: -len("index.html")] if rel.endswith("index.html") else rel)
        return cls(path, str(file), html, b.root, b.jsonld, hashlib.sha256(html.encode()).hexdigest())

    def find(self, tag: str):
        return [n for n in self.root.walk() if n.tag == tag and not n.hidden]

    def meta(self, name: str, attr: str = "name") -> str | None:
        for n in self.find("meta"):
            if n.attrs.get(attr, "").lower() == name:
                return n.attrs.get("content", "")
        return None

    def noindex(self) -> bool:
        return "noindex" in (self.meta("robots") or "").lower()

    def visible_blocks(self):
        """(node, text) for each text block in <body>, innermost block elements only."""
        body = next(iter(self.find("body")), self.root)
        for n in body.walk():
            if n.hidden:
                continue
            if n.tag in BLOCK or (n.tag in ("div", "span", "em", "strong", "a", "small", "b") and any(isinstance(c, str) for c in n.children)):
                t = n.text()
                if t:
                    yield n, t

    def body_text(self) -> str:
        body = next(iter(self.find("body")), self.root)
        return body.text()


# ---------------------------------------------------------------- findings

@dataclass
class Finding:
    check: str
    status: str        # FAIL | ERROR | NOTE
    page: str
    line: int
    snippet: str
    why: str
    where: str = ""    # nearest heading, or "schema", or source file:line

    def row(self) -> str:
        loc = f"line {self.line}" + (f", {self.where}" if self.where else "")
        return f"{self.status} {self.check} | {self.page} | {loc} | \"{self.snippet[:110]}\" | {self.why}"


def _heading(n: Node) -> str:
    """Nearest heading before or around n (for a human-readable location in minified HTML)."""
    best = ""
    for a in [n, *n.ancestors()]:
        par = a.parent
        if par is None:
            continue
        for sib in par.children:
            if sib is a:
                break
            if isinstance(sib, Node):
                for h in sib.walk():
                    if h.tag in ("h1", "h2", "h3") and not h.hidden:
                        best = h.text()
        if best:
            return "under \"" + best[:60] + "\""
    return ""


def load_rulebook(path: str | Path | None) -> dict:
    p = Path(path) if path else DEFAULT_RULEBOOK
    with p.open("rb") as f:
        rb = tomllib.load(f)
    if rb.get("extends"):
        base = load_rulebook((p.parent / rb["extends"]).resolve())
        for k, v in rb.items():
            if isinstance(v, list) and isinstance(base.get(k), list):
                base[k] = base[k] + v
            else:
                base[k] = v
        rb = base
    rb["_path"] = str(p)
    return rb


def _in_template(n: Node, rb: dict) -> bool:
    keep = set(rb.get("template_classes", []))
    return any(set(a.cls().split()) & keep for a in [n, *n.ancestors()])


PLACEHOLDER = [
    ("lorem ipsum", re.compile(r"\blorem ipsum\b", re.I)),
    ("todo marker", re.compile(r"\b(TODO|TBD|FIXME|XXX+)\b")),
    ("template braces", re.compile(r"\{\{|\}\}|\$\{")),
    ("render error", re.compile(r"\b(undefined|NaN|\[object Object\])\b")),
    ("bracket placeholder", re.compile(r"\[(your|first|last|business|company|name|phone|email|city|insert|client|placeholder)[^\]]{0,30}\]", re.I)),
    ("dummy person", re.compile(r"\b(John|Jane) Doe\b|\bAcme\b")),
    ("dummy contact", re.compile(r"\bexample\.(com|org)\b|\b555-01\d\d\b", re.I)),
]
FAKE_CLIENT = re.compile(r"\b(?:Example|Sample|Demo|Test|Dummy) [A-Z][\w&'-]*(?: [A-Z][\w&'-]*)*,? (?:Co\b\.?|LLC|Inc\b\.?|Ltd|Company|Corp\b\.?)"
                         r"|\b(?:Your|Sample|Example) (?:Business|Company) Name\b")
INITIALS_CLASS = re.compile(r"avatar|initial|monogram|mono\b|letter|logo-mark|badge", re.I)
STAT = re.compile(r"(?<![\w#-])\d+(?:[.,]\d+)?\s?%|\b\d+(?:\.\d+)?x\b(?! ?\d)|\b\d+(?:\.\d+)? times (?:more|as|higher|faster)\b"
                  r"|\b\d+ (?:in|out of) \d+\b|\b\d{1,3}(?:,\d{3})+\+? (?:businesses|customers|clients|owners|reviews|searches|calls|leads|users)\b", re.I)


def _external_link(n: Node) -> bool:
    return any(x.tag == "a" and x.attrs.get("href", "").startswith(("http://", "https://")) for x in n.walk()) \
        or any(x.tag in ("cite", "sup") for x in n.walk())


# ---------------------------------------------------------------- code checks

def check_page(pg: Page, rb: dict, pages: dict[str, Page], base_url: str) -> list[Finding]:
    F: list[Finding] = []

    def add(check, n, snippet, why, status="FAIL", where=None):
        F.append(Finding(check, status, pg.path, n.line if n else 1, snippet.strip(), why, _heading(n) if (n and where is None) else (where or "")))

    seen = set()
    blocks = list(pg.visible_blocks())
    # 1-3: placeholders, fake clients, initials badges, contradictions, unsourced stats (visible text)
    for n, t in blocks:
        own = " ".join(c for c in n.children if isinstance(c, str)).strip() or t
        key = (n.line, own[:60])
        if key in seen:
            continue
        seen.add(key)
        if not _in_template(n, rb):
            for name, rx in PLACEHOLDER:
                m = rx.search(own)
                if m:
                    add("placeholder", n, own, f"{name}: \"{m.group(0)}\"")
        # An element inside a template_classes wrapper is a marked sample (e.g. a specimen document), not a client.
        for rx in ([] if _in_template(n, rb) else [FAKE_CLIENT]) + [re.compile(x) for x in rb.get("fake_names", [])]:
            m = rx.search(own)
            if m:
                add("fake_client", n, own, f"made-up business shown as real: \"{m.group(0)}\"")
                break
        if re.fullmatch(r"[A-Z]{2,3}", own) and (INITIALS_CLASS.search(n.cls()) or any(INITIALS_CLASS.search(a.cls()) for a in list(n.ancestors())[:2])):
            add("initials_badge", n, own, "initials badge stands in for a real logo or photo")
        for c in rb.get("contradiction", []):
            m = re.search(c["pattern"], own, re.I)
            if m:
                add("contradicts_offer", n, own, f"\"{m.group(0)}\": {c['why']}")
        if n.tag in BLOCK or n.tag in ("div", "span", "strong", "small"):
            m = STAT.search(own)
            if m and not any(re.search(x, own, re.I) for x in rb.get("stat_allow", [])):
                scope = [n, n.parent] + [a for a in n.ancestors() if a.tag in ("figure", "table", "blockquote")]
                if not any(s is not None and _external_link(s) for s in scope):
                    add("unsourced_stat", n, own, f"\"{m.group(0)}\" has no source link next to it")
    # contradictions also inside structured data (search engines and AI answers read it)
    for line, raw in pg.jsonld:
        for c in rb.get("contradiction", []):
            m = re.search(c["pattern"], raw, re.I)
            if m:
                F.append(Finding("contradicts_offer", "FAIL", pg.path, line, raw[max(0, m.start() - 60): m.end() + 30],
                                 f"\"{m.group(0)}\" in schema: {c['why']}", "schema"))
    # 4: hidden unicode, secrets, private paths (whole HTML)
    if HIDDEN_UNICODE.search(pg.html):
        F.append(Finding("hidden_unicode", "FAIL", pg.path, 1, "", "invisible/bidi characters in the page"))
    for name, rx in SECRET:
        if rx.search(pg.html):
            F.append(Finding("secret", "FAIL", pg.path, 1, "", f"{name}-shaped value in the page"))
    # Web addresses are blanked first: a real URL can contain /home/ or /Users/ in its path (e.g. garanteprivacy.it/home/docweb/...).
    no_urls = re.sub(r"(?:https?:)?//[^\s\"'<>()]+", lambda u: " " * len(u.group(0)), pg.html)
    m = re.search(r"(/home/[a-z]|/mnt/|C:\\\\Users\\\\|/Users/[A-Za-z])", no_urls)
    if m:
        F.append(Finding("private_path", "FAIL", pg.path, pg.html[: m.start()].count("\n") + 1, pg.html[m.start(): m.start() + 60], "local file path in the page"))
    # 5: meta and schema
    F += check_meta(pg, rb, base_url)
    # 6: links and images
    F += check_links(pg, pages, base_url)
    for img in pg.find("img"):
        if "alt" not in img.attrs:
            add("img_alt", img, img.attrs.get("src", ""), "image has no alt attribute")
    return F


def check_meta(pg: Page, rb: dict, base_url: str) -> list[Finding]:
    F = []
    exempt = any(re.search(x, pg.path) for x in rb.get("meta_exempt_paths", []))

    def fail(check, why, snippet="", line=1, where="head"):
        F.append(Finding(check, "FAIL", pg.path, line, snippet, why, where))

    titles = pg.find("title")
    title = titles[0].text() if titles else ""
    lo, hi = rb.get("title_len", [15, 65])
    if not title:
        fail("meta_title", "no <title>")
    elif not lo <= len(title) <= hi:
        fail("meta_title", f"title is {len(title)} characters (want {lo}-{hi})", title, titles[0].line)
    desc = pg.meta("description")
    lo, hi = rb.get("description_len", [50, 160])
    if desc is None:
        fail("meta_description", "no meta description")
    elif not lo <= len(desc) <= hi:
        fail("meta_description", f"description is {len(desc)} characters (want {lo}-{hi})", desc)
    html = pg.find("html")
    if not html or not html[0].attrs.get("lang"):
        fail("html_lang", "<html> has no lang")
    h1 = [n for n in pg.find("h1")]
    if len(h1) != 1 and not exempt:
        fail("one_h1", f"{len(h1)} <h1> elements (want exactly 1)", " | ".join(x.text()[:40] for x in h1), h1[0].line if h1 else 1, "body")
    if pg.noindex():
        F.append(Finding("noindex", "NOTE", pg.path, 1, pg.meta("robots") or "", "page is noindex; index-only checks skipped", "head"))
        return F
    if exempt:
        return F
    canon = [n for n in pg.find("link") if n.attrs.get("rel", "").lower() == "canonical"]
    want = base_url.rstrip("/") + pg.path if base_url else None
    if not canon:
        fail("canonical", "no canonical link")
    elif want and canon[0].attrs.get("href") != want:
        fail("canonical", f"canonical is {canon[0].attrs.get('href')!r}, page is {want!r}", canon[0].attrs.get("href", ""), canon[0].line)
    for prop in ("og:title", "og:description", "og:image"):
        if pg.meta(prop, "property") is None:
            fail("open_graph", f"no {prop}")
    if not pg.jsonld:
        fail("schema", "no JSON-LD structured data")
    visible = pg.body_text().lower()
    for line, raw in pg.jsonld:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            fail("schema", f"JSON-LD does not parse: {e.msg}", raw[:80], line, "schema")
            continue
        items = data.get("@graph", [data]) if isinstance(data, dict) else data
        for it in items if isinstance(items, list) else [items]:
            if not isinstance(it, dict):
                continue
            if "@type" not in it:
                fail("schema", "JSON-LD item has no @type", raw[:80], line, "schema")
            if it.get("@type") == "FAQPage":
                for q in it.get("mainEntity", []) or []:
                    name = str(q.get("name", "")) if isinstance(q, dict) else ""
                    if name and re.sub(r"\s+", " ", name.lower()).strip() not in visible:
                        fail("schema_visible", "FAQ question in schema is not on the visible page", name, line, "schema")
    return F


def _resolve(site_dir: Path, path: str) -> Path | None:
    p = path.split("#")[0].split("?")[0] or "/"
    cand = [site_dir / p.lstrip("/")]
    if p.endswith("/"):
        cand = [site_dir / p.lstrip("/") / "index.html"]
    else:
        cand += [site_dir / (p.lstrip("/") + ".html"), site_dir / p.lstrip("/") / "index.html"]
    return next((c for c in cand if c.is_file()), None)


def check_links(pg: Page, pages: dict[str, Page], base_url: str) -> list[Finding]:
    F = []
    site_dir = Path(pages["__dir__"]) if "__dir__" in pages else Path(pg.file).parent
    host = urlparse(base_url).netloc if base_url else ""
    ids = {n.attrs.get("id") for n in pg.root.walk() if n.attrs.get("id")}
    for n in pg.find("a"):
        href = n.attrs.get("href")
        if href is None:
            continue
        snip = (n.text() or href)[:60]
        if href.strip() in ("", "#") or href.startswith("javascript:"):
            F.append(Finding("broken_link", "FAIL", pg.path, n.line, snip, f"empty or dead href {href!r}", _heading(n)))
            continue
        if href.startswith(("mailto:", "tel:", "sms:")):
            continue
        u = urlparse(urljoin(base_url.rstrip("/") + pg.path if base_url else "https://x" + pg.path, href))
        if u.netloc and u.netloc != host and (host or u.netloc != "x"):
            pages.setdefault("__external__", {}).setdefault(href, []).append((pg.path, n.line, snip))
            continue
        if href.startswith("#"):
            if href[1:] and href[1:] not in ids:
                F.append(Finding("broken_link", "FAIL", pg.path, n.line, snip, f"anchor {href} has no matching id", _heading(n)))
            continue
        target = _resolve(site_dir, u.path)
        if target is None:
            F.append(Finding("broken_link", "FAIL", pg.path, n.line, snip, f"{u.path} is not in the build", _heading(n)))
        elif u.fragment and target.suffix == ".html":
            tp = target.read_text(encoding="utf-8", errors="replace")
            if not re.search(r'\sid=["\']?' + re.escape(u.fragment) + r'["\'\s>]', tp):
                F.append(Finding("broken_link", "FAIL", pg.path, n.line, snip, f"anchor #{u.fragment} not found on {u.path}", _heading(n)))
    return F


def check_external(ext: dict, timeout: int = 15) -> list[Finding]:
    """Opt-in (--net). A 4xx/5xx is FAIL; a network or TLS error is ERROR (says nothing about the page)."""
    F = []
    for href, uses in ext.items():
        status, err = None, None
        for method in ("HEAD", "GET"):
            try:
                req = urllib.request.Request(href, method=method, headers={"User-Agent": "Mozilla/5.0 (aqh site gate)"})
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    status = r.status
                break
            except urllib.error.HTTPError as e:
                status = e.code
                if method == "HEAD" and e.code in (403, 405, 429):
                    continue
                break
            except Exception as e:  # noqa: BLE001
                err = str(e)[:120]
        for page, line, snip in uses:
            if status is not None and status >= 400:
                F.append(Finding("broken_link", "FAIL", page, line, snip, f"{href} returns HTTP {status}"))
            elif status is None:
                F.append(Finding("external_link_check", "ERROR", page, line, snip, f"{href} could not be reached: {err}"))
    return F


def check_site(pages: dict[str, Page], rb: dict) -> list[Finding]:
    F = []
    for what, get in (("title", lambda p: (p.find("title")[0].text() if p.find("title") else "")),
                      ("meta description", lambda p: p.meta("description") or ""),
                      ("h1", lambda p: (p.find("h1")[0].text() if p.find("h1") else ""))):
        seen: dict[str, str] = {}
        for p in pages.values():
            if not isinstance(p, Page) or p.noindex() or any(re.search(x, p.path) for x in rb.get("meta_exempt_paths", [])):
                continue
            v = get(p).strip().lower()
            if v and v in seen:
                F.append(Finding("duplicate", "FAIL", p.path, 1, get(p), f"same {what} as {seen[v]}", "head"))
            elif v:
                seen[v] = p.path
    return F


# ---------------------------------------------------------------- rubric judges

RUBRIC_SYS = ("You are a strict website QA reviewer. Grade ONE web page against each RUBRIC item. Use only the PAGE text given. "
              "Return ONLY JSON: {\"items\": [{\"id\": \"...\", \"pass\": true|false, \"why\": \"max 20 words, quote the page when it fails\"}], "
              "\"invented_facts\": [\"claims on the page that look made up or unsupported, max 20 words each\"]}. "
              "Grade every item you are given. When the page does not show something an item requires, that item fails. "
              "Do not rewrite the page.")


def page_kind(path: str, rb: dict) -> str:
    for kind, pats in (rb.get("page_kinds") or {}).items():
        if any(re.search(p, path) for p in pats):
            return kind
    return "money"


def content_images(pg: Page) -> list:
    """Visible <img> elements that carry content: not aria-hidden, not role=presentation, not empty alt (decorative)."""
    out = []
    for n in pg.find("img"):
        a = n.attrs
        if a.get("aria-hidden") == "true" or a.get("role") in ("presentation", "none"):
            continue
        if "alt" in a and not (a.get("alt") or "").strip():
            continue
        out.append(n)
    return out


def word_count(pg: Page) -> int:
    return len(re.findall(r"\w+", pg.body_text()))


def item_fits(item: dict, pg: Page, kind: str) -> bool:
    """Whether a rubric item applies to this page: its page kind, then any 'requires' facts the code can measure.
    Judges are only asked about items that fit, so a page is never failed for lacking something the item assumes."""
    if item.get("applies_to", "all") not in ("all", kind):
        return False
    req = item.get("requires") or {}
    if req.get("images") and not content_images(pg):
        return False
    if req.get("min_words") and word_count(pg) < int(req["min_words"]):
        return False
    return True


def page_for_judge(pg: Page) -> str:
    head = [f"URL path: {pg.path}", f"TITLE: {pg.find('title')[0].text() if pg.find('title') else ''}",
            f"META DESCRIPTION: {pg.meta('description') or ''}", f"ROBOTS: {pg.meta('robots') or 'index'}"]
    for _, raw in pg.jsonld:
        head.append("JSON-LD: " + re.sub(r"\s+", " ", raw)[:2500])
    imgs = content_images(pg)
    if imgs:
        head.append("CONTENT IMAGES (src | alt):")
        head += [f"- {n.attrs.get('src', '')[:80]} | {n.attrs.get('alt', '(no alt)')[:120]}" for n in imgs[:25]]
    body = []
    for n in next(iter(pg.find("body")), pg.root).walk():
        if n.hidden:
            continue
        if n.tag in ("h1", "h2", "h3", "h4"):
            body.append(f"\n{'#' * int(n.tag[1])} {n.text()}")
        elif n.tag in ("p", "li", "td", "th", "figcaption", "blockquote", "summary", "dt", "dd"):
            links = [x.attrs.get("href") for x in n.walk() if x.tag == "a" and x.attrs.get("href")]
            body.append(("- " if n.tag == "li" else "") + n.text() + (f"  [links: {', '.join(links[:4])}]" if links else ""))
    out, prev = [], None
    for b in body:
        if b != prev:
            out.append(b)
        prev = b
    return "\n".join(head) + "\n\nPAGE TEXT:\n" + "\n".join(out)


def judge_page(pg: Page, items: list[dict], preset: str) -> tuple[dict, dict]:
    from .adapters.llm_api import chat, parse_json
    from .qa.judge import NO_RETRY, JUDGE_RETRIES, _backoff
    rubric = "\n".join(f"- {it['id']}: {it['rule']}" for it in items)
    user = f"RUBRIC:\n{rubric}\n\nPAGE:\n{page_for_judge(pg)}"
    last = None
    for attempt in range(JUDGE_RETRIES + 1):
        try:
            raw, meta = chat(preset, RUBRIC_SYS, user, max_tokens=8000, temperature=0, json_mode=True, tag=f"site:{pg.path}")
            d = parse_json(raw)
            if not isinstance(d, dict) or not isinstance(d.get("items"), list):
                raise RuntimeError(f"{preset} returned no items list")
            return d, meta
        except Exception as e:  # noqa: BLE001
            last = e
            if any(x in str(e) for x in NO_RETRY) or attempt == JUDGE_RETRIES:
                break
            _backoff(attempt + 1)
    raise RuntimeError(str(last)[:180])


def judge_presets(builder: str, n: int, explicit: list[str] | None = None) -> list[str]:
    """n judges, each from a different family than the builder and than each other. explicit: preset names or or:<model>."""
    from .adapters.llm_api import resolve_preset
    from .families import family
    from .qa.judge import AUTO_ORDER
    out, fams = [], {family(builder)}
    for p in explicit or [p for p in AUTO_ORDER if p != "sonar"]:
        try:
            f = family(resolve_preset(p)["model"])
        except (ValueError, KeyError):
            continue
        if f not in fams:
            out.append(p)
            fams.add(f)
        if len(out) == n:
            break
    return out


def rubric_adjustments(rb: dict) -> tuple[list[dict], list[str]]:
    """[[rubric_adjust]] entries from a site rulebook: an owner's decision that a rubric item does not apply
    (not_applicable = true, optionally only on paths matching `paths`) or applies in reworded form (rule = "...").
    Each needs `why` naming the owner's decision and its date; an entry without it is reported, never applied."""
    ok, bad = [], []
    for a in rb.get("rubric_adjust", []) or []:
        if not isinstance(a, dict) or not a.get("id") or not str(a.get("why", "")).strip():
            bad.append(str(a)[:120])
        elif not a.get("not_applicable") and not str(a.get("rule", "")).strip():
            bad.append(str(a)[:120])
        else:
            ok.append(a)
    return ok, bad


def adjusted_item(item: dict, pg: Page, rb: dict) -> dict | None:
    """The rubric item as judges should see it on this page: None when the owner marked it not applicable here."""
    for a in rubric_adjustments(rb)[0]:
        if a["id"] != item["id"]:
            continue
        if a.get("paths") and not any(re.search(x, pg.path) for x in a["paths"]):
            continue
        if a.get("not_applicable"):
            return None
        return {**item, "rule": str(a["rule"]).strip()}
    return item


def run_judges(pages: list[Page], rubric: dict, rb: dict, n: int, explicit: list[str] | None = None) -> tuple[list[Finding], dict]:
    from concurrent.futures import ThreadPoolExecutor
    builder = rb.get("builder_model", "claude")
    presets = judge_presets(builder, n, explicit)
    F, usd, log = [], 0.0, {"presets": presets, "pages": {}}
    if len(presets) < n:
        return [Finding("judge_ran", "ERROR", "(site)", 1, "", f"only {len(presets)} judge(s) cross-family to {builder!r}")], log
    for pg in pages:
        if pg.noindex() and not rb.get("judge_noindex", False):
            continue
        kind = page_kind(pg.path, rb)
        if kind in rb.get("judge_skip_kinds", ["skip", "legal"]):
            continue
        items = [adjusted_item(it, pg, rb) for it in rubric["items"] if item_fits(it, pg, kind)]
        items = [it for it in items if it is not None]
        if not items:
            continue
        votes: dict[str, list[tuple[bool, str]]] = {it["id"]: [] for it in items}
        invented = []
        def one(p):
            try:
                return p, judge_page(pg, items, p), None
            except Exception as e:  # noqa: BLE001
                return p, None, e
        with ThreadPoolExecutor(max_workers=len(presets)) as ex:
            results = list(ex.map(one, presets))
        for p, got, err in results:
            if err is not None:
                F.append(Finding("judge_ran", "ERROR", pg.path, 1, "", f"{p}: {str(err)[:160]}", "judge"))
                continue
            d, meta = got
            usd += float(meta.get("usd") or 0)
            for r in d["items"]:
                if isinstance(r, dict) and r.get("id") in votes:
                    votes[r["id"]].append((r.get("pass") is True, str(r.get("why", ""))[:160]))
            invented += [str(x)[:160] for x in d.get("invented_facts") or [] if str(x).strip()]
        log["pages"][pg.path] = {k: v for k, v in votes.items()}
        by_id = {it["id"]: it for it in items}
        for iid, vs in votes.items():
            if not vs:
                continue
            fails = [w for ok, w in vs if not ok]
            if len(fails) * 2 > len(vs) or (len(vs) <= 2 and fails):
                F.append(Finding(f"rubric:{iid}", "FAIL", pg.path, 1, by_id[iid]["rule"][:110], f"{len(fails)}/{len(vs)} judges: {fails[0]}", "judge"))
        if invented and len(presets) == 1:
            F.append(Finding("rubric:invented", "FAIL", pg.path, 1, "; ".join(invented)[:110], "judge flagged made-up or unsupported claims", "judge"))
    log["usd"] = round(usd, 4)
    return F, log


# ---------------------------------------------------------------- source mapping

def map_to_source(findings: list[Finding], src: Path) -> None:
    """Point each finding at the source file and line that holds its text (first match), for the people fixing it."""
    files = [p for p in src.rglob("*") if p.suffix in (".astro", ".md", ".mdx", ".ts", ".js", ".json", ".html", ".tsx", ".jsx", ".vue", ".svelte")
             and "node_modules" not in p.parts and "dist" not in p.parts]
    texts = {p: p.read_text(encoding="utf-8", errors="replace") for p in files}
    for f in findings:
        if f.status == "NOTE" or not f.snippet:
            continue
        # Try the full snippet first, then the matched phrase; only point at a file when exactly one file holds it.
        cands = [f.snippet[:70].strip()]
        if f.why.count('"') >= 2:
            cands.append(f.why.split('"')[1])
        for needle in cands:
            needle = re.split(r"[\"“”{}<>]", needle)[0].strip()
            if len(needle) < 6:
                continue
            hits = [(p, t.find(needle)) for p, t in texts.items() if needle in t]
            if len(hits) == 1:
                p, i = hits[0]
                f.where = (f.where + "; " if f.where else "") + f"src {p.relative_to(src).as_posix()}:{texts[p][:i].count(chr(10)) + 1}"
                break
            if len(hits) > 1:
                f.where = (f.where + "; " if f.where else "") + f"src: {len(hits)} files, e.g. {hits[0][0].relative_to(src).as_posix()}"
                break


# ---------------------------------------------------------------- run + report

def page_verdicts(pages: list[Page], findings: list[Finding]) -> dict[str, str]:
    out = {}
    for pg in pages:
        st = {f.status for f in findings if f.page == pg.path}
        out[pg.path] = "FAIL" if "FAIL" in st else "ERROR" if "ERROR" in st else "PASS"
    site_err = [f for f in findings if f.page == "(site)" and f.status == "ERROR"]
    if site_err:
        out = {k: ("FAIL" if v == "FAIL" else "ERROR") for k, v in out.items()}
    return out


def run_site(site_dir: str, base_url: str = "", rulebook: str | None = None, rubric: str | None = None, judges: int = 0,
             net: bool = False, src: str | None = None, builder_session: str = "", checker_session: str = "",
             only: list[str] | None = None, judge_presets_list: list[str] | None = None) -> dict:
    d = Path(site_dir).resolve()
    rb = load_rulebook(rulebook)
    files = sorted(p for p in d.rglob("*.html") if "node_modules" not in p.parts)
    pages = {}
    for f in files:
        pg = Page.load(f, d)
        if any(re.search(x, pg.path) for x in rb.get("skip_paths", [])):
            continue
        if only and pg.path not in only:
            continue
        pages[pg.path] = pg
    ctx = dict(pages)
    ctx["__dir__"] = str(d)
    findings: list[Finding] = []
    if not builder_session or not checker_session:
        findings.append(Finding("independent_checker", "ERROR", "(site)", 1, "", "builder and checker session ids not given; the gate needs a check by a session that did not build the pages"))
    elif builder_session == checker_session:
        findings.append(Finding("independent_checker", "ERROR", "(site)", 1, builder_session, "the session that built the pages ran the check; run it from another session"))
    for pg in pages.values():
        findings += check_page(pg, rb, ctx, base_url)
    findings += check_site(pages, rb)
    findings += check_design_proof(pages, src, rb, Finding)
    findings += run_skill_checks(pages, d, src, rb, Finding, page_kind)
    if net:
        findings += check_external(ctx.get("__external__", {}))
    judge_log = {}
    if judges:
        if not rubric or not Path(rubric).is_file():
            findings.append(Finding("judge_ran", "ERROR", "(site)", 1, "", "judges asked for but no rubric file"))
        else:
            rub = json.loads(Path(rubric).read_text(encoding="utf-8"))
            rub["items"] = list(rub["items"]) + skill_judge_items(rb)
            jf, judge_log = run_judges(list(pages.values()), rub, rb, judges, judge_presets_list)
            findings += jf
    adj, bad_adj = rubric_adjustments(rb)
    for a in adj:
        what = "not applicable" + (f" on {', '.join(a['paths'])}" if a.get("paths") else "") if a.get("not_applicable") else f"reworded to: {str(a['rule']).strip()[:120]}"
        findings.append(Finding("rubric_adjust", "NOTE", "(site)", 1, a["id"], f"{a['id']} {what}. Why: {str(a['why']).strip()[:200]}"))
    for b in bad_adj:
        findings.append(Finding("rubric_adjust", "ERROR", "(site)", 1, b, "rubric_adjust entry needs an id, a why (owner's decision and date) and either not_applicable = true or a rule"))
    need = int(rb.get("judges_required", 0))
    if judges < need:
        findings.append(Finding("judges_required", "ERROR", "(site)", 1, "",
                                f"this gate needs {need} cross-family judges (Playbook, CITED, expert gaps); code checks alone can't pass it. "
                                f"Run the judge step where the judge keys are, with --judges {need} (docs/SITE-GATE.md)"))
    if src:
        map_to_source(findings, Path(src))
    verdicts = page_verdicts(list(pages.values()), findings)
    overall = "FAIL" if ("FAIL" in verdicts.values() or any(f.page == "(site)" and f.status == "FAIL" for f in findings)) else "ERROR" if ("ERROR" in verdicts.values() or any(f.page == "(site)" and f.status == "ERROR" for f in findings)) else "PASS"
    return {
        "verdict": overall, "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "dir": str(d), "base_url": base_url,
        "rulebook": rb["_path"], "rubric": rubric or "", "judges": judges, "external_links_checked": net,
        "builder_session": builder_session, "checker_session": checker_session,
        "pages": {p: {"verdict": v, "sha256": pages[p].sha256} for p, v in verdicts.items()},
        "findings": [asdict(f) for f in findings], "judge_log": judge_log,
        "skills": skill_summary(findings, rb, src, bool(judges)),
    }


def report_md(r: dict, title: str = "Site gate") -> str:
    fs = [Finding(**f) for f in r["findings"]]
    n = {k: sum(1 for v in r["pages"].values() if v["verdict"] == k) for k in ("PASS", "FAIL", "ERROR")}
    out = [f"# {title}: {r['verdict']}", "",
           f"{len(r['pages'])} pages: {n['PASS']} PASS, {n['FAIL']} FAIL, {n['ERROR']} ERROR. "
           f"Judges: {', '.join(r['judge_log'].get('presets', [])) or 'not run'}"
           + (f" (spend ${r['judge_log'].get('usd', 0):.4f})" if r.get('judge_log') else "")
           + f". External links: {'checked' if r['external_links_checked'] else 'not checked'}.", ""]
    site = [f for f in fs if f.page == "(site)" and f.status == "ERROR"]
    if site:
        out += ["## Run problems (ERROR, rerun needed)", ""] + [f"- {f.check}: {f.why}" for f in site] + [""]
    site_fail = [f for f in fs if f.page == "(site)" and f.status == "FAIL"]
    if site_fail:
        out += ["## Site-wide fails", ""] + [f"- {f.check}: {f.why}" for f in site_fail] + [""]
    if r.get("skills"):
        out += ["## Skills (used = transcript event + every check for that skill passed)", "",
                "| Skill | Called | Code checks failed | Judge items failed | Used |", "|---|---|---|---|---|"]
        for sk, v in r["skills"].items():
            out.append(f"| {sk} | {'yes' if v['event'] else 'no'} | {', '.join(v['checks_failed']) or 'none'} of {v['checks']} | "
                       f"{(', '.join(v['judge_failed']) or 'none') if v['judged'] else 'not judged'} | {'YES' if v['used'] else 'no'} |")
        out.append("")
    by_check: dict[str, int] = {}
    for f in fs:
        if f.status == "FAIL":
            by_check[f.check] = by_check.get(f.check, 0) + 1
    if by_check:
        out += ["## Fails by check", ""] + [f"- {k}: {v}" for k, v in sorted(by_check.items(), key=lambda x: -x[1])] + [""]
    out += ["## Pages", "", "| Page | Verdict | Fails | Errors |", "|---|---|---|---|"]
    for p, v in sorted(r["pages"].items()):
        out.append(f"| {p} | {v['verdict']} | {sum(1 for f in fs if f.page == p and f.status == 'FAIL')} | {sum(1 for f in fs if f.page == p and f.status == 'ERROR')} |")
    out += ["", "## Every fail (page, line, where, text, why)", ""]
    for f in sorted(fs, key=lambda f: (f.page, f.status, f.check, f.line)):
        if f.status in ("FAIL", "ERROR") and f.page != "(site)":
            out.append(f"- {f.row()}")
    return "\n".join(out) + "\n"


def verify(site_dir: str, receipt: str) -> tuple[bool, list[str]]:
    """Publish-time check: the files about to ship are byte-identical to the files that passed."""
    r = json.loads(Path(receipt).read_text(encoding="utf-8"))
    probs = []
    if r.get("verdict") != "PASS":
        probs.append(f"receipt verdict is {r.get('verdict')}, not PASS")
    d = Path(site_dir).resolve()
    for p, v in r["pages"].items():
        rel = p.lstrip("/") + ("index.html" if p.endswith("/") or p == "/" else "")
        f = d / rel
        if not f.is_file():
            probs.append(f"{p}: file missing")
        elif hashlib.sha256(f.read_text(encoding="utf-8", errors="replace").encode()).hexdigest() != v["sha256"]:
            probs.append(f"{p}: changed after the gate ran")
    known = set(r["pages"])
    rb_skip = []
    for f in d.rglob("*.html"):
        rel = f.relative_to(d).as_posix()
        path = "/" + (rel[: -len("index.html")] if rel.endswith("index.html") else rel)
        if path not in known:
            rb_skip.append(path)
    probs += [f"{p}: not checked by the gate" for p in rb_skip if not any(re.search(x, p) for x in r.get("skip_paths", []))]
    return not probs, probs


def fetch_site(base_url: str, out: str, limit: int = 200, timeout: int = 20) -> list[str]:
    """Mirror a live site's HTML pages (same host, links followed from / and sitemap.xml) into out/<path>/index.html,
    so the gate can check what is live. Read-only GETs."""
    base = base_url.rstrip("/")
    host = urlparse(base).netloc
    d = Path(out)
    queue, seen, saved = ["/"], set(), []

    def get(url):
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (aqh site gate)"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read().decode("utf-8", errors="replace")

    for sm in ("/sitemap-index.xml", "/sitemap.xml", "/sitemap-0.xml"):
        try:
            _, _, xml = get(base + sm)
            queue += [urlparse(u).path for u in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml) if urlparse(u).netloc == host and not u.endswith(".xml")]
        except Exception:  # noqa: BLE001
            pass
    while queue and len(saved) < limit:
        path = queue.pop(0)
        if path in seen:
            continue
        seen.add(path)
        try:
            status, ctype, html = get(base + path)
        except Exception:  # noqa: BLE001
            continue
        if "html" not in ctype:
            continue
        rel = path.lstrip("/")
        f = d / (rel + "index.html" if (not rel or rel.endswith("/")) else rel if rel.endswith(".html") else rel + "/index.html")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(html, encoding="utf-8")
        saved.append(path)
        for href in re.findall(r"""href=["']([^"'#?]+)""", html):
            u = urlparse(urljoin(base + path, href))
            if u.netloc == host and not re.search(r"\.(png|jpe?g|webp|svg|gif|pdf|xml|txt|css|js|woff2?|ico)$", u.path, re.I):
                queue.append(u.path)
        for tag in re.findall(r"<link\b[^>]*>", html, re.I):   # same-host stylesheets, for the skill checks' CSS rules
            m = re.search(r"""href=["']?([^"' >]+)""", tag)
            if not (m and re.search(r"rel=[\"']?stylesheet", tag, re.I)):
                continue
            u = urlparse(urljoin(base + path, m.group(1)))
            css_f = d / u.path.lstrip("/")
            if u.netloc != host or not u.path.endswith(".css") or css_f.exists():
                continue
            try:
                _, _, css = get(base + u.path)
                css_f.parent.mkdir(parents=True, exist_ok=True)
                css_f.write_text(css, encoding="utf-8")
            except Exception:  # noqa: BLE001
                pass
    return saved


def main(argv=None) -> int:
    import argparse
    import sys
    ap = argparse.ArgumentParser(prog="aqh site", description="Pre-publish gate for built site pages.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="check a built site folder")
    c.add_argument("--dir", required=True, help="built site folder (e.g. dist)")
    c.add_argument("--base-url", default="", help="production origin, e.g. https://revenueagent.co")
    c.add_argument("--rulebook", help="site rulebook TOML (default rulebooks/site-default.toml)")
    c.add_argument("--rubric", default=str(Path(__file__).resolve().parents[1] / "rulebooks" / "site-rubric.json"))
    c.add_argument("--judges", type=int, default=0, help="cross-family rubric judges per page (0 = code checks only)")
    c.add_argument("--judge-presets", help="comma-separated judge presets or or:<openrouter model id>, one per family")
    c.add_argument("--net", action="store_true", help="also fetch external links (network errors are ERROR, not FAIL)")
    c.add_argument("--src", help="site source folder, to point each fail at a source file:line")
    c.add_argument("--only", help="comma-separated site paths to check")
    c.add_argument("--builder-session", default=os.environ.get("AQH_BUILDER_SESSION", ""))
    c.add_argument("--checker-session", default=os.environ.get("AQH_CHECKER_SESSION", ""))
    c.add_argument("--out", help="results folder (default results/site-<time>)")
    c.add_argument("--title", default="Site gate")
    fe = sub.add_parser("fetch", help="mirror a live site's HTML pages into a folder (read-only)")
    fe.add_argument("--base-url", required=True); fe.add_argument("--out", required=True); fe.add_argument("--limit", type=int, default=200)
    v = sub.add_parser("verify", help="confirm the files about to ship are the files that passed")
    v.add_argument("--dir", required=True); v.add_argument("--receipt", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        got = fetch_site(a.base_url, a.out, a.limit)
        print(f"saved {len(got)} pages to {a.out}")
        return 0 if got else 2
    if a.cmd == "verify":
        ok, probs = verify(a.dir, a.receipt)
        print("VERIFIED: every page matches a PASS receipt" if ok else "NOT VERIFIED")
        for p in probs:
            print(" -", p)
        return 0 if ok else 1
    if not Path(a.dir).is_dir():
        print(f"no such folder: {a.dir}", file=sys.stderr)
        return 2
    r = run_site(a.dir, a.base_url, a.rulebook, a.rubric, a.judges, a.net, a.src, a.builder_session, a.checker_session,
                 [x.strip() for x in a.only.split(",")] if a.only else None,
                 [x.strip() for x in a.judge_presets.split(",")] if a.judge_presets else None)
    out = Path(a.out or f"results/site-{time.strftime('%Y%m%d-%H%M%S')}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "report.md").write_text(report_md(r, a.title), encoding="utf-8")
    receipt = {k: r[k] for k in ("verdict", "checked_at", "base_url", "rulebook", "judges", "builder_session", "checker_session", "pages")}
    receipt["skip_paths"] = load_rulebook(a.rulebook).get("skip_paths", [])
    (out / "gate-receipt.json").write_text(json.dumps(receipt, indent=1), encoding="utf-8")
    n = {k: sum(1 for x in r["pages"].values() if x["verdict"] == k) for k in ("PASS", "FAIL", "ERROR")}
    print(f"{r['verdict']}: {len(r['pages'])} pages, {n['PASS']} pass, {n['FAIL']} fail, {n['ERROR']} error")
    print("report:", out / "report.md")
    return {"PASS": 0, "FAIL": 1}.get(r["verdict"], 2)
