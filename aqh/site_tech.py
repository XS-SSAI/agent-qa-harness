"""Site-wide technical SEO checks for the site gate, run once per build (not page by page).

  sitemap   sitemap.xml / sitemap-index.xml exists, parses, lists every indexable page, lists no noindex,
            non-canonical or missing URL, and every URL is absolute on the site's own host.
  robots    robots.txt exists, does not block the whole site or any indexable page for search engines,
            does not block the AI crawlers (CITED: GPTBot, ClaudeBot, PerplexityBot, Google-Extended, ...),
            and points at the sitemap.
  speed     home page + money pages. Two parts:
              weight      offline, always: HTML/CSS/JS/image bytes from the build and render-blocking scripts.
              lighthouse  headless Chrome on the build served on localhost; fails on "poor" Core Web Vitals
                          or a low performance score. Chrome or Lighthouse missing = ERROR (rerun needed), never FAIL.

Every threshold and the money-page list live in the site rulebook ([sitemap], [robots], [speed], money_pages).
All findings use page "(site)": a site-level FAIL fails the run.
"""
from __future__ import annotations

import functools
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import xml.etree.ElementTree as ET
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

SITE = "(site)"
SITEMAP_FILES = ["sitemap-index.xml", "sitemap_index.xml", "sitemap.xml"]
AI_CRAWLERS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User",
               "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot-Extended"]
SEARCH_CRAWLERS = ["Googlebot", "Bingbot"]


def _cfg(rb: dict, name: str) -> dict:
    v = rb.get(name)
    return v if isinstance(v, dict) else {}


def _indexable(pages: dict, rb: dict) -> dict:
    """Pages a search engine should index: not noindex, not exempt (404, thank-you pages), not excluded by [sitemap].exclude."""
    ex = list(rb.get("meta_exempt_paths", [])) + list(_cfg(rb, "sitemap").get("exclude", []))
    return {p: pg for p, pg in pages.items() if not p.startswith("__") and not pg.noindex()
            and not any(re.search(x, p) for x in ex)}


def _site_path(site_dir: Path, path: str) -> Path | None:
    from .site import _resolve
    return _resolve(site_dir, path)


def _file_to_path(site_dir: Path, f: Path) -> str:
    rel = f.relative_to(site_dir).as_posix()
    return "/" + (rel[: -len("index.html")] if rel.endswith("index.html") else rel)


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


# ---------------------------------------------------------------- sitemap

def check_sitemap(pages: dict, site_dir: Path, rb: dict, base_url: str, Finding) -> list:
    cfg = _cfg(rb, "sitemap")
    if cfg.get("required", True) is False:
        return []
    F = []

    def fail(why, snippet="", where="sitemap", status="FAIL"):
        F.append(Finding("sitemap", status, SITE, 1, snippet, why, where))

    files = cfg.get("files") or SITEMAP_FILES
    start = next((site_dir / f for f in files if (site_dir / f).is_file()), None)
    if start is None:
        fail(f"no {' or '.join(files)} in the build: search engines and AI crawlers can't find every page")
        return F
    base = urlparse(base_url) if base_url else None
    listed: dict[str, str] = {}          # resolved site path -> URL as written
    seen_files: set[Path] = set()

    def parse(f: Path, depth: int):
        if f in seen_files or depth > 2:
            return
        seen_files.add(f)
        name = f.relative_to(site_dir).as_posix()
        try:
            root = ET.parse(f).getroot()
        except ET.ParseError as e:
            fail(f"{name} does not parse as XML: {e}", where=name)
            return
        kind = _local(root.tag)
        if kind not in ("urlset", "sitemapindex"):
            fail(f"{name} root is <{kind}>, want <urlset> or <sitemapindex>", where=name)
            return
        locs = [(el.text or "").strip() for el in root.iter() if _local(el.tag) == "loc"]
        if not locs:
            fail(f"{name} lists no URLs", where=name)
        for loc in locs:
            u = urlparse(loc)
            if u.scheme not in ("http", "https") or not u.netloc:
                fail(f"{name}: {loc!r} is not an absolute URL", loc, name)
                continue
            if base and (u.netloc.lower() != base.netloc.lower() or u.scheme != base.scheme):
                fail(f"{name}: {loc} is not on {base.scheme}://{base.netloc}", loc, name)
                continue
            target = _site_path(site_dir, u.path)
            if target is None:
                fail(f"{name}: {loc} is not in the build (broken URL)", loc, name)
                continue
            if kind == "sitemapindex":
                parse(target, depth + 1)
                continue
            if target.suffix != ".html":
                continue
            path = _file_to_path(site_dir, target)
            if path in listed:
                F.append(Finding("sitemap", "NOTE", SITE, 1, loc, f"{name}: {path} listed twice", name))
                continue
            listed[path] = loc
            pg = pages.get(path)
            if pg is not None and pg.noindex():
                fail(f"{name}: {loc} is noindex but listed in the sitemap", loc, name)
            elif base and loc != base_url.rstrip("/") + path:
                fail(f"{name}: {loc} is not the page's canonical URL {base_url.rstrip('/') + path}", loc, name)

    parse(start, 0)
    for path in sorted(_indexable(pages, rb)):
        if path not in listed:
            fail(f"indexable page {path} is not in the sitemap", path, start.name)
    return F


# ---------------------------------------------------------------- robots.txt

def parse_robots(text: str) -> tuple[list[tuple[list[str], list[tuple[str, str]]]], list[str], list[str]]:
    """Groups [(agents, [(allow|disallow, pattern)])], sitemap URLs, unknown lines."""
    groups, sitemaps, unknown = [], [], []
    agents: list[str] = []
    rules: list[tuple[str, str]] = []
    last_was_agent = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            if line:
                unknown.append(raw.strip())
            continue
        key, val = (x.strip() for x in line.split(":", 1))
        key = key.lower()
        if key == "user-agent":
            if not last_was_agent and (agents or rules):
                groups.append((agents, rules))
                agents, rules = [], []
            agents.append(val.lower())
            last_was_agent = True
            continue
        last_was_agent = False
        if key in ("allow", "disallow"):
            if agents:
                rules.append((key, val))
        elif key == "sitemap":
            sitemaps.append(val)
        elif key not in ("crawl-delay", "host", "clean-param", "content-signal"):
            unknown.append(raw.strip())
    if agents or rules:
        groups.append((agents, rules))
    return groups, sitemaps, unknown


def _rules_for(groups, agent: str) -> list[tuple[str, str]]:
    """Google's rule: the group(s) with the most specific matching user-agent token; '*' only if none match."""
    a = agent.lower()
    tokens = {x for ags, _ in groups for x in ags if x != "*" and (x == a or a.startswith(x))}
    if not tokens:
        return [r for ags, rs in groups for r in rs if "*" in ags]
    best = max(tokens, key=len)
    return [r for ags, rs in groups for r in rs if best in ags]


def _rx(pattern: str) -> re.Pattern:
    end = pattern.endswith("$")
    body = re.escape(pattern[:-1] if end else pattern).replace(r"\*", ".*")
    return re.compile("^" + body + ("$" if end else ""))


def robots_allows(groups, agent: str, path: str) -> bool:
    """Longest matching rule wins; Allow wins a tie; an empty Disallow allows everything."""
    best_len, allow = -1, True
    for kind, pat in _rules_for(groups, agent):
        if kind == "disallow" and pat == "":
            continue
        if _rx(pat).match(path):
            n = len(pat)
            if n > best_len or (n == best_len and kind == "allow"):
                best_len, allow = n, kind == "allow"
    return allow


def check_robots(pages: dict, site_dir: Path, rb: dict, base_url: str, Finding) -> list:
    cfg = _cfg(rb, "robots")
    if cfg.get("required", True) is False:
        return []
    F = []

    def fail(why, snippet="", status="FAIL"):
        F.append(Finding("robots", status, SITE, 1, snippet, why, "robots.txt"))

    f = site_dir / "robots.txt"
    if not f.is_file():
        fail("no robots.txt in the build")
        return F
    groups, sitemaps, unknown = parse_robots(f.read_text(encoding="utf-8", errors="replace"))
    search = cfg.get("search_crawlers") or SEARCH_CRAWLERS
    ai = cfg.get("ai_crawlers") or AI_CRAWLERS
    paths = sorted(_indexable(pages, rb)) or ["/"]
    money = set(speed_pages(pages, rb))
    for agent in ["*", *search, *ai]:
        if not robots_allows(groups, agent, "/"):
            who = "every crawler" if agent == "*" else agent
            why = "an AI crawler the CITED method needs" if agent in ai else "a search engine"
            fail(f"robots.txt blocks the whole site for {who} ({why})", f"User-agent: {agent}")
            continue
        blocked = [p for p in paths if not robots_allows(groups, agent, p)]
        if blocked:
            m = [p for p in blocked if p in money]
            fail(f"robots.txt blocks {len(blocked)} indexable page(s) for {'every crawler' if agent == '*' else agent}"
                 + (f", including money page(s) {', '.join(m[:5])}" if m else "") + f": {', '.join(blocked[:5])}",
                 f"User-agent: {agent}")
    base = urlparse(base_url) if base_url else None
    if not sitemaps:
        fail("robots.txt has no Sitemap: line")
    for s in sitemaps:
        u = urlparse(s)
        if u.scheme not in ("http", "https") or not u.netloc:
            fail(f"Sitemap: {s!r} is not an absolute URL", s)
        elif base and u.netloc.lower() != base.netloc.lower():
            fail(f"Sitemap: {s} is not on {base.netloc}", s)
        elif _site_path(site_dir, u.path) is None:
            fail(f"Sitemap: {s} is not in the build", s)
    for line in unknown[:5]:
        fail(f"robots.txt line not understood by crawlers: {line!r}", line, "NOTE")
    return F


# ---------------------------------------------------------------- page speed

def speed_pages(pages: dict, rb: dict) -> list[str]:
    """Home page + money pages. money_pages in the rulebook (exact site paths) wins; otherwise the home page plus
    up to [speed].max_auto_pages pages of kind "money" (shallowest first)."""
    from .site import page_kind
    have = {p for p in pages if not p.startswith("__")}
    listed = list(rb.get("money_pages") or [])
    out = ["/"] if "/" in have else []
    if listed:
        out += [p for p in listed if p != "/"]
        return out
    n = int(_cfg(rb, "speed").get("max_auto_pages", 4))
    auto = sorted((p for p in _indexable(pages, rb) if p != "/" and page_kind(p, rb) == "money" and p.endswith(("/", ".html"))),
                  key=lambda p: (p.count("/"), p))
    return out + auto[:n]


def _asset(site_dir: Path, page_path: str, ref: str, host: str) -> Path | None:
    from urllib.parse import urljoin
    u = urlparse(urljoin("https://" + (host or "x") + page_path, ref))
    if u.netloc != (host or "x"):
        return None
    f = site_dir / u.path.lstrip("/")
    return f if f.is_file() else None


def check_weight(pages: dict, site_dir: Path, rb: dict, base_url: str, Finding) -> list:
    """Offline page weight on the home and money pages: bytes of the HTML and the same-site CSS, JS and images it
    loads from the build, the biggest image, and scripts that block rendering in <head>."""
    cfg = _cfg(rb, "speed")
    if cfg.get("required", True) is False or cfg.get("weight", True) is False:
        return []
    F = []
    host = urlparse(base_url).netloc if base_url else ""
    lim = {"page": cfg.get("max_page_kb", 1600), "js": cfg.get("max_js_kb", 350), "css": cfg.get("max_css_kb", 150),
           "img": cfg.get("max_image_kb", 400), "block": cfg.get("max_render_blocking_scripts", 0)}
    for path in speed_pages(pages, rb):
        pg = pages.get(path)
        if pg is None:
            F.append(Finding("page_speed", "FAIL", SITE, 1, path, f"money page {path} (rulebook money_pages) is not in the build", "speed"))
            continue
        kb = {"html": len(pg.html.encode()) / 1024, "js": 0.0, "css": 0.0, "img": 0.0}
        biggest, seen = (0.0, ""), set()
        for n in pg.root.walk():
            ref, kind = None, None
            if n.tag == "link" and re.search(r"\bstylesheet\b", n.attrs.get("rel", ""), re.I):
                ref, kind = n.attrs.get("href"), "css"
            elif n.tag == "link" and re.search(r"\bmodulepreload\b", n.attrs.get("rel", ""), re.I):
                ref, kind = n.attrs.get("href"), "js"
            elif n.tag == "img" and n.attrs.get("loading", "").lower() != "lazy":
                ref, kind = n.attrs.get("src"), "img"
            if ref and ref not in seen:
                seen.add(ref)
                a = _asset(site_dir, path, ref, host)
                if a is not None:
                    size = a.stat().st_size / 1024
                    kb[kind] += size
                    if kind == "img" and size > biggest[0]:
                        biggest = (size, ref)
        # <script src> is not a Node (the parser keeps scripts raw), so read them from the HTML.
        head = pg.html.split("</head>", 1)[0] if "</head>" in pg.html else ""
        blocking = []
        for tag in re.findall(r"<script\b[^>]*>", pg.html, re.I):
            m = re.search(r"""\bsrc=["']?([^"' >]+)""", tag)
            if not m:
                continue
            if m.group(1) not in seen:
                seen.add(m.group(1))
                a = _asset(site_dir, path, m.group(1), host)
                if a is not None:
                    kb["js"] += a.stat().st_size / 1024
            if tag in head and not re.search(r"\b(async|defer)\b|type=[\"']?module", tag, re.I):
                blocking.append(m.group(1))
        total = sum(kb.values())

        def over(what, got, cap):
            F.append(Finding("page_speed", "FAIL", SITE, 1, path, f"{path}: {what} is {got:.0f} KB (limit {cap} KB)", "speed"))
        if total > lim["page"]:
            over("first-load weight (HTML, CSS, JS, eager images)", total, lim["page"])
        if kb["js"] > lim["js"]:
            over("JavaScript", kb["js"], lim["js"])
        if kb["css"] > lim["css"]:
            over("CSS", kb["css"], lim["css"])
        if biggest[0] > lim["img"]:
            over(f"image {biggest[1]}", biggest[0], lim["img"])
        if len(blocking) > lim["block"]:
            F.append(Finding("page_speed", "FAIL", SITE, 1, path,
                             f"{path}: {len(blocking)} render-blocking script(s) in <head> (no async/defer): {', '.join(blocking[:3])}", "speed"))
    return F


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _serve(site_dir: Path):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *a):  # noqa: D401
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", _free_port()), functools.partial(Quiet, directory=str(site_dir)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def find_chrome() -> str | None:
    for p in [os.environ.get("CHROME_PATH", "")] + [shutil.which(x) or "" for x in
              ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "chrome-headless-shell")]:
        if p and Path(p).is_file():
            return p
    return None


def find_lighthouse() -> list[str] | None:
    env = os.environ.get("AQH_LIGHTHOUSE")
    if env:
        return env.split()
    if shutil.which("lighthouse"):
        return ["lighthouse"]
    return None


def run_lighthouse(url: str, cmd: list[str], chrome: str, form_factor: str, timeout: int = 180) -> dict:
    out = Path(tempfile.mkdtemp()) / "lhr.json"
    try:
        args = cmd + [url, "--output=json", f"--output-path={out}", "--quiet", "--only-categories=performance",
                      "--chrome-flags=--headless=new --no-sandbox --disable-gpu"]
        if form_factor == "desktop":
            args.append("--preset=desktop")
        env = dict(os.environ, CHROME_PATH=chrome)
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, env=env)
        if p.returncode != 0 or not out.is_file():
            raise RuntimeError((p.stderr or p.stdout or f"exit {p.returncode}").strip()[-200:])
        return json.loads(out.read_text(encoding="utf-8"))
    finally:
        shutil.rmtree(out.parent, ignore_errors=True)


def lighthouse_metrics(lhr: dict) -> dict:
    a = lhr.get("audits", {})
    num = lambda k: (a.get(k) or {}).get("numericValue")  # noqa: E731
    score = ((lhr.get("categories") or {}).get("performance") or {}).get("score")
    if lhr.get("runtimeError") or score is None:
        raise RuntimeError(str((lhr.get("runtimeError") or {}).get("message") or "no performance score")[:160])
    return {"performance": round(score * 100), "lcp_ms": num("largest-contentful-paint"),
            "cls": num("cumulative-layout-shift"), "tbt_ms": num("total-blocking-time")}


def check_lighthouse(pages: dict, site_dir: Path, rb: dict, Finding) -> tuple[list, dict]:
    """Lighthouse on the built site served from localhost. Defaults fail only on clear problems: a performance
    score under 80, or Core Web Vitals in Google's "poor" band (LCP over 4 s, CLS over 0.25, TBT over 600 ms)."""
    cfg = _cfg(rb, "speed")
    if cfg.get("required", True) is False or cfg.get("lighthouse", True) is False:
        return [], {}
    targets = [p for p in speed_pages(pages, rb) if p in pages]
    cmd, chrome = find_lighthouse(), find_chrome()
    if not targets:
        return [], {}
    if not cmd or not chrome:
        missing = " and ".join(x for x, ok in (("Lighthouse", cmd), ("Chrome", chrome)) if not ok)
        return [Finding("page_speed_ran", "ERROR", SITE, 1, "", f"{missing} not found here, so page speed was not measured; "
                        "rerun where both are installed (CHROME_PATH, `npm i -g lighthouse`)", "speed")], {}
    th = {"performance": cfg.get("min_performance", 80), "lcp_ms": cfg.get("max_lcp_ms", 4000),
          "cls": cfg.get("max_cls", 0.25), "tbt_ms": cfg.get("max_tbt_ms", 600)}
    runs = max(1, int(cfg.get("runs", 1)))
    form = cfg.get("form_factor", "mobile")
    srv = _serve(site_dir)
    F, log = [], {"form_factor": form, "runs": runs, "pages": {}}
    try:
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        for path in targets:
            got = []
            for _ in range(runs):
                try:
                    got.append(lighthouse_metrics(run_lighthouse(base + path, cmd, chrome, form)))
                except Exception as e:  # noqa: BLE001
                    F.append(Finding("page_speed_ran", "ERROR", SITE, 1, path, f"Lighthouse failed on {path}: {str(e)[:160]}", "speed"))
                    break
            if len(got) < runs:
                continue
            m = {k: sorted(x[k] for x in got if x[k] is not None)[len(got) // 2] if any(x[k] is not None for x in got) else None
                 for k in got[0]}
            log["pages"][path] = m
            probs = []
            if m["performance"] is not None and m["performance"] < th["performance"]:
                probs.append(f"performance {m['performance']} (min {th['performance']})")
            if m["lcp_ms"] is not None and m["lcp_ms"] > th["lcp_ms"]:
                probs.append(f"LCP {m['lcp_ms'] / 1000:.1f} s (max {th['lcp_ms'] / 1000:.1f} s)")
            if m["cls"] is not None and m["cls"] > th["cls"]:
                probs.append(f"CLS {m['cls']:.2f} (max {th['cls']})")
            if m["tbt_ms"] is not None and m["tbt_ms"] > th["tbt_ms"]:
                probs.append(f"TBT {m['tbt_ms']:.0f} ms (max {th['tbt_ms']} ms)")
            if probs:
                F.append(Finding("page_speed", "FAIL", SITE, 1, path, f"{path} ({form}): " + "; ".join(probs), "speed"))
    finally:
        srv.shutdown()
    return F, log


def run_tech_checks(pages: dict, site_dir: Path, rb: dict, base_url: str, Finding) -> tuple[list, dict]:
    F = check_sitemap(pages, site_dir, rb, base_url, Finding)
    F += check_robots(pages, site_dir, rb, base_url, Finding)
    F += check_weight(pages, site_dir, rb, base_url, Finding)
    lf, log = check_lighthouse(pages, site_dir, rb, Finding)
    return F + lf, log
