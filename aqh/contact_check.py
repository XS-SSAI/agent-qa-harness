"""Forms and mailbox check for the site gate.

A page can pass every copy, SEO and design check and still lose every lead: a form that posts to a file that was
never uploaded, a field with no name (never sent), an email domain with no MX record, or two SPF records (receivers
then treat SPF as broken). This module checks the ways a visitor can reach the business.

Offline (always, on the built HTML):
  form_endpoint   every <form> has an action that resolves: a file in the build, a server endpoint the rulebook
                  lists (deployed outside the build, e.g. /contact.php), or an external URL. No action, "#",
                  javascript: or a POST to a static page = FAIL.
  form_fields     every field has a name, the form has a submit control, and a POST lead form asks for a
                  required email or phone. Missing = FAIL.
  contact_link    mailto: addresses parse and are not on reserved test domains; tel:/sms: and WhatsApp
                  (wa.me, api.whatsapp.com) numbers have 7-15 digits and nothing else. Malformed = FAIL.
Mail DNS (needs --net or --dns-records FILE):
  mail_dns        for every mail domain (addresses on the site, rulebook mailboxes/mail_domains, the site's own
                  domain): MX present (FAIL if missing), exactly one SPF record and not +all (FAIL), a DMARC record
                  (FAIL if missing), a DKIM key at a known selector (FAIL if the rulebook names selectors, NOTE if
                  it doesn't and none of the common ones answer). A lookup that can't run is ERROR, never FAIL.
Live (opt-in, --test-forms [URL]):
  form_live       one submission per form endpoint, every text field marked "TEST aqh gate <token>", honeypots
                  left empty. PASS needs a 2xx answer (after redirects) that lands on a success page or says the
                  message was received. 4xx/5xx or an error page = FAIL; network error = ERROR.
                  Each token is listed in the report so whoever has inbox access can confirm the notification arrived.

Rulebook ([contact] table, all optional):
  enabled, dns_required, live_forms_required, server_endpoints, mail_domains, mailboxes, dkim_selectors,
  site_domain_mail, success_paths, test_email
"""
from __future__ import annotations

import json
import re
import secrets
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from urllib.parse import urljoin, urlparse

FIELD_TAGS = ("input", "select", "textarea")
NOT_SENT = {"submit", "button", "reset", "image"}
RESERVED_TLD = re.compile(r"\.(test|invalid|example|localhost|local)$", re.I)
EMAIL = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")
TEXT_EMAIL = re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")
PHONE_CHARS = re.compile(r"^\+?[\d\s().\-]+$")
HONEYPOT = re.compile(r"^(website|url|homepage|hp|honeypot|_gotcha|bot[-_]?field|fax)$", re.I)
COMMON_DKIM = ["default", "google", "selector1", "selector2", "k1", "s1", "s2", "mail", "dkim", "spacemail", "zoho",
               "mxvault", "smtp", "protonmail"]
SUCCESS_TEXT = re.compile(r"\b(thank(s| you)|received|we('ll| will) (be in touch|reply|get back)|message (was )?sent|"
                          r"check your (inbox|email)|you're in|download)\b", re.I)
ERROR_TEXT = re.compile(r"\b(error|failed|invalid|try again|not allowed|forbidden|please (enter|check))\b", re.I)
DEFAULT_SUCCESS_PATHS = ["/sent/", "/thanks", "/thank-you", "/get/", "/success"]


def cfg(rb: dict) -> dict:
    c = dict(rb.get("contact") or {})
    c.setdefault("enabled", True)
    c.setdefault("dns_required", False)
    c.setdefault("live_forms_required", False)
    c.setdefault("server_endpoints", [])
    c.setdefault("mail_domains", [])
    c.setdefault("mailboxes", [])
    c.setdefault("dkim_selectors", [])
    c.setdefault("site_domain_mail", True)
    c.setdefault("success_paths", DEFAULT_SUCCESS_PATHS)
    c.setdefault("test_email", "")
    return c


# ---------------------------------------------------------------- collect

def forms_on(pg) -> list[dict]:
    out = []
    for f in pg.find("form"):
        fields = []
        for n in f.walk():
            if n.tag in FIELD_TAGS and not n.hidden:
                t = (n.attrs.get("type") or ("text" if n.tag == "input" else n.tag)).lower()
                opts = [o.attrs.get("value", o.text()) for o in n.walk() if o.tag == "option"] if n.tag == "select" else []
                fields.append({"node": n, "tag": n.tag, "type": t, "name": n.attrs.get("name", ""), "required": "required" in n.attrs,
                               "value": n.attrs.get("value", ""), "options": opts, "id": n.attrs.get("id", ""),
                               "hidden_box": bool(re.search(r"\b(hp|honeypot|visually-hidden|sr-only|hidden)\b", n.cls() + " " +
                                                            " ".join(a.cls() for a in n.ancestors() if a is not f)))})
        has_submit = any(n.tag == "button" and (n.attrs.get("type", "submit").lower() == "submit") for n in f.walk()) \
            or any(x["tag"] == "input" and x["type"] in ("submit", "image") for x in fields)
        out.append({"node": f, "action": f.attrs.get("action"), "method": (f.attrs.get("method") or "get").lower(),
                    "enctype": (f.attrs.get("enctype") or "").lower(), "fields": fields, "has_submit": has_submit,
                    "js_handler": any(k in f.attrs for k in ("onsubmit", "data-endpoint", "data-netlify", "netlify", "data-action"))})
    return out


def endpoint_path(pg_path: str, action: str) -> str:
    return urlparse(urljoin("https://x" + pg_path, action)).path


# ---------------------------------------------------------------- offline checks

def check_forms(pages: dict, rb: dict, Finding, site_dir: Path, heading) -> tuple[list, list[dict]]:
    """Returns findings and the list of endpoints for the live test."""
    from .site import Page, _resolve  # noqa: PLC0415
    c = cfg(rb)
    server = {("/" + e.lstrip("/")) for e in c["server_endpoints"]}
    F, endpoints = [], {}
    for pg in pages.values():
        if not isinstance(pg, Page):
            continue
        for fm in forms_on(pg):
            n = fm["node"]
            act = fm["action"]
            label = f"<form method={fm['method']} action={act!r}>"
            where = heading(n)
            if act is None or act.strip() in ("", "#") or act.strip().lower().startswith("javascript:"):
                why = ("form has no action, so it submits back to this page and the lead goes nowhere"
                       if not fm["js_handler"] else "form relies on a script handler with no action; the gate can't confirm where it sends")
                F.append(Finding("form_endpoint", "FAIL", pg.path, n.line, label, why, where))
                continue
            u = urlparse(urljoin("https://x" + pg.path, act))
            ext = u.netloc not in ("", "x")
            path = u.path or "/"
            if not ext:
                target = _resolve(site_dir, path)
                if path in server:
                    pass
                elif target is None:
                    F.append(Finding("form_endpoint", "FAIL", pg.path, n.line, label,
                                     f"{path} is not in the build and the rulebook doesn't list it under [contact] server_endpoints; "
                                     "the form posts to a file that may not exist", where))
                    continue
                elif fm["method"] == "post" and target.suffix in (".html", ".htm"):
                    F.append(Finding("form_endpoint", "FAIL", pg.path, n.line, label,
                                     f"POST to the static page {path}; static hosting can't receive a form post", where))
                    continue
            named = [x for x in fm["fields"] if x["type"] not in NOT_SENT]
            for x in named:
                if not x["name"]:
                    F.append(Finding("form_fields", "FAIL", pg.path, x["node"].line, f"<{x['tag']} type={x['type']} id={x['id']!r}>",
                                     "field has no name, so the browser never sends what the visitor types", where))
            if not fm["has_submit"]:
                F.append(Finding("form_fields", "FAIL", pg.path, n.line, label, "form has no submit button", where))
            if fm["method"] == "post":
                contact = [x for x in named if x["required"] and (x["type"] in ("email", "tel") or re.search(r"e-?mail|phone|tel", x["name"], re.I))]
                if not contact:
                    F.append(Finding("form_fields", "FAIL", pg.path, n.line, label,
                                     "lead form doesn't require an email or phone, so a reply may be impossible", where))
            key = (u.geturl() if ext else path, fm["method"])
            endpoints.setdefault(key, {"endpoint": key[0], "external": ext, "method": fm["method"], "enctype": fm["enctype"],
                                       "page": pg.path, "line": n.line, "fields": fm["fields"]})
    return F, list(endpoints.values())


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def check_links(pages: dict, rb: dict, Finding, heading) -> tuple[list, set[str]]:
    """Contact links. Returns findings and every email address seen (links and visible text)."""
    from .site import Page  # noqa: PLC0415
    F, emails = [], set()
    for pg in pages.values():
        if not isinstance(pg, Page):
            continue
        for _, t in pg.visible_blocks():
            emails.update(m.group(0).lower() for m in TEXT_EMAIL.finditer(t))
        for n in pg.find("a"):
            href = (n.attrs.get("href") or "").strip()
            low = href.lower()
            snip = (n.text() or href)[:60]
            where = heading(n)
            if low.startswith("mailto:"):
                addrs = urllib.parse.unquote(href[7:].split("?")[0]).split(",")
                for a in addrs:
                    a = a.strip()
                    if not EMAIL.match(a):
                        F.append(Finding("contact_link", "FAIL", pg.path, n.line, href[:80], f"mailto address {a!r} is not a valid email", where))
                    elif RESERVED_TLD.search(a.split("@")[1]):
                        F.append(Finding("contact_link", "FAIL", pg.path, n.line, href[:80], f"{a} is on a reserved test domain and can't receive mail", where))
                    else:
                        emails.add(a.lower())
            elif low.startswith(("tel:", "sms:")):
                num = urllib.parse.unquote(href.split(":", 1)[1].split("?")[0].split(";")[0])
                if not num or not PHONE_CHARS.match(num) or not 7 <= len(_digits(num)) <= 15:
                    F.append(Finding("contact_link", "FAIL", pg.path, n.line, href[:80], f"{href.split(':')[0]} number {num!r} is not a dialable number", where))
            elif re.match(r"https?://(www\.)?(wa\.me|api\.whatsapp\.com|whatsapp\.com)/", low):
                u = urlparse(href)
                if "wa.me" in u.netloc:
                    num = u.path.strip("/")
                else:
                    num = urllib.parse.parse_qs(u.query).get("phone", [""])[0]
                if num.startswith("message/") or u.path.startswith("/channel"):
                    continue
                if not re.fullmatch(r"\d{7,15}", num or "") or num.startswith("0"):
                    F.append(Finding("contact_link", "FAIL", pg.path, n.line, href[:80],
                                     f"WhatsApp number {num!r} must be digits only with country code (no +, spaces or leading 0)", where))
    return F, emails


# ---------------------------------------------------------------- DNS

class DNSUnavailable(Exception):
    pass


def load_records(file: str) -> dict:
    """Records snapshot: {"domain": {"MX": [...], "TXT": {"name": [...]}}} or a registrar dump
    ({"domain": "x.co", "items": [{"type": "TXT", "name": "@", "value": ...}, ...]}), or a list of those.
    Returns {fqdn: {TYPE: [values]}}. A registrar dump is the registrar's record list, not what resolvers see:
    some registrars (Spaceship) merge several SPF entries into one published TXT, so names from a dump are marked
    in out["__zone__"] and their SPF is judged from a live lookup (see check_dns)."""
    data = json.loads(Path(file).read_text(encoding="utf-8"))
    out: dict = {"__zone__": set()}

    def put(fqdn, typ, val):
        out.setdefault(fqdn.lower().rstrip("."), {}).setdefault(typ.upper(), []).append(val)

    for block in (data if isinstance(data, list) else [data]):
        if "items" in block and "domain" in block:
            dom = block["domain"].lower()
            out["__zone__"].add(dom)
            for it in block["items"]:
                name = it.get("name", "@")
                fq = dom if name in ("@", "") else f"{name}.{dom}"
                typ = it.get("type", "").upper()
                val = it.get("value") or it.get("exchange") or it.get("address") or it.get("cname") or it.get("target") or ""
                put(fq, typ, val)
        else:
            for fq, recs in block.items():
                for typ, vals in recs.items():
                    for v in vals:
                        put(fq, typ, v)
    return out


class Resolver:
    """DNS lookups: a records snapshot first (if given), else DNS-over-HTTPS, else dig."""

    def __init__(self, records_file: str | None = None, doh: list[str] | None = None, timeout: int = 10):
        self.snap = load_records(records_file) if records_file else None
        self.zone = self.snap.pop("__zone__", set()) if self.snap is not None else set()
        self.doh = doh or ["https://cloudflare-dns.com/dns-query", "https://dns.google/resolve"]
        self.timeout = timeout
        self.source = "records file" if self.snap is not None else ""

    def is_zone_list(self, domain: str) -> bool:
        """True when this domain's records came from a registrar's record list, not a published-DNS answer."""
        return domain.lower().rstrip(".") in self.zone

    def lookup(self, name: str, typ: str) -> list[str]:
        name = name.lower().rstrip(".")
        if self.snap is not None:
            return list(self.snap.get(name, {}).get(typ.upper(), []))
        return self.live(name, typ)

    def live(self, name: str, typ: str) -> list[str]:
        """Public DNS answer (DNS over HTTPS, then dig), whatever the snapshot says."""
        name = name.lower().rstrip(".")
        errs = []
        for base in self.doh:
            try:
                q = f"{base}?name={urllib.parse.quote(name)}&type={typ}"
                req = urllib.request.Request(q, headers={"Accept": "application/dns-json", "User-Agent": "aqh site gate"})
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    d = json.loads(r.read().decode())
                if not self.source:
                    self.source = urlparse(base).netloc
                if d.get("Status") not in (0, 3):
                    raise DNSUnavailable(f"{name} {typ}: resolver status {d.get('Status')}")
                code = {"MX": 15, "TXT": 16}.get(typ.upper())
                vals = [a.get("data", "") for a in d.get("Answer", []) if code is None or a.get("type") == code]
                if typ.upper() == "TXT":
                    vals = ["".join(re.findall(r'"((?:[^"\\]|\\.)*)"', v)) or v for v in vals]
                if typ.upper() == "MX":
                    vals = [v.split()[-1].rstrip(".") if v.split() else v for v in vals]
                return vals
            except DNSUnavailable:
                raise
            except Exception as e:  # noqa: BLE001
                errs.append(f"{urlparse(base).netloc}: {str(e)[:80]}")
        if shutil.which("dig"):
            try:
                r = subprocess.run(["dig", "+short", "+time=5", "+tries=1", typ, name], capture_output=True, text=True, timeout=15)
                if r.returncode == 0 and "connection timed out" not in r.stdout:
                    self.source = self.source or "dig"
                    vals = [x.strip() for x in r.stdout.splitlines() if x.strip()]
                    if typ.upper() == "TXT":
                        vals = ["".join(re.findall(r'"((?:[^"\\]|\\.)*)"', v)) or v for v in vals]
                    if typ.upper() == "MX":
                        vals = [v.split()[-1].rstrip(".") for v in vals]
                    return vals
                errs.append("dig: " + (r.stderr or r.stdout)[:80])
            except Exception as e:  # noqa: BLE001
                errs.append(f"dig: {str(e)[:80]}")
        raise DNSUnavailable("; ".join(errs) or "no resolver")


def mail_domains(emails: set[str], rb: dict, base_url: str) -> dict[str, list[str]]:
    """domain -> why it's checked."""
    c = cfg(rb)
    out: dict[str, list[str]] = {}
    for e in sorted(emails):
        out.setdefault(e.split("@")[1], []).append(f"{e} on the site")
    for e in c["mailboxes"]:
        out.setdefault(e.lower().split("@")[1], []).append(f"{e.lower()} (rulebook mailbox)")
    for d in c["mail_domains"]:
        out.setdefault(d.lower(), []).append("rulebook mail domain")
    if c["site_domain_mail"] and base_url:
        host = urlparse(base_url).netloc.lower().split(":")[0]
        host = host[4:] if host.startswith("www.") else host
        if host and not RESERVED_TLD.search(host):
            out.setdefault(host, []).append("the site's own domain")
    return {d: w for d, w in out.items() if not RESERVED_TLD.search(d)}


FREE_MAIL = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "yahoo.com", "icloud.com", "proton.me", "protonmail.com"}


def check_dns(domains: dict[str, list[str]], rb: dict, resolver: Resolver, Finding) -> list:
    c = cfg(rb)
    F = []
    for dom, why in domains.items():
        ctx = ", ".join(why)[:110]
        try:
            mx = [m for m in resolver.lookup(dom, "MX") if m and m != "."]
            if not mx:
                F.append(Finding("mail_dns", "FAIL", "(site)", 1, dom, f"{dom} has no MX record, so mail to it bounces ({ctx})", "dns"))
            if dom in FREE_MAIL:
                continue  # the provider runs SPF/DKIM/DMARC; only MX matters here
            txt = resolver.lookup(dom, "TXT")
            spf = [t for t in txt if t.lower().startswith("v=spf1")]
            if resolver.is_zone_list(dom) and len(spf) > 1:
                # The registrar's list shows several SPF entries; the registrar may publish them merged. Only the
                # published answer counts, so ask public DNS. No answer = ERROR, never FAIL.
                listed = len(spf)
                try:
                    spf = [t for t in resolver.live(dom, "TXT") if t.lower().startswith("v=spf1")]
                except DNSUnavailable as e:
                    F.append(Finding("mail_dns", "ERROR", "(site)", 1, " | ".join(spf)[:110],
                                     f"{dom}: the registrar's record list shows {listed} SPF entries, which some registrars "
                                     f"(Spaceship) merge into one when publishing; a live public DNS lookup is needed to judge SPF ({e})", "dns"))
                    spf = None
                else:
                    if len(spf) == 1:
                        F.append(Finding("mail_dns", "NOTE", "(site)", 1, spf[0][:110],
                                         f"{dom}: the registrar lists {listed} SPF entries but publishes one merged record", "dns"))
            if spf is None:
                pass
            elif not spf:
                F.append(Finding("mail_dns", "FAIL", "(site)", 1, dom, f"{dom} has no SPF record; replies and form mail from it land in spam", "dns"))
            elif len(spf) > 1:
                F.append(Finding("mail_dns", "FAIL", "(site)", 1, " | ".join(spf)[:110],
                                 f"{dom} publishes {len(spf)} SPF records; receivers treat that as a broken SPF (RFC 7208 permerror). Merge them into one", "dns"))
            elif re.search(r"(^|\s)\+?all\b", spf[0]) and not re.search(r"[~?-]all\b", spf[0]):
                F.append(Finding("mail_dns", "FAIL", "(site)", 1, spf[0][:110], f"{dom} SPF ends in +all, so anyone can send as {dom}", "dns"))
            dmarc = [t for t in resolver.lookup("_dmarc." + dom, "TXT") if t.lower().startswith("v=dmarc1")]
            if not dmarc:
                F.append(Finding("mail_dns", "FAIL", "(site)", 1, dom, f"{dom} has no DMARC record (_dmarc.{dom})", "dns"))
            elif len(dmarc) > 1:
                F.append(Finding("mail_dns", "FAIL", "(site)", 1, dom, f"{dom} has {len(dmarc)} DMARC records; receivers ignore all of them", "dns"))
            sels = list(c["dkim_selectors"]) or COMMON_DKIM
            found = [s for s in sels if any("p=" in t for t in resolver.lookup(f"{s}._domainkey.{dom}", "TXT"))]
            if not found:
                if c["dkim_selectors"]:
                    F.append(Finding("mail_dns", "FAIL", "(site)", 1, dom, f"no DKIM key at {', '.join(s + '._domainkey.' + dom for s in sels)}", "dns"))
                else:
                    F.append(Finding("mail_dns", "NOTE", "(site)", 1, dom, f"no DKIM key at common selectors for {dom}; list the real selector in [contact] dkim_selectors", "dns"))
        except DNSUnavailable as e:
            F.append(Finding("mail_dns", "ERROR", "(site)", 1, dom, f"could not look up {dom}: {e}", "dns"))
    return F


# ---------------------------------------------------------------- live test

def _payload(fields: list[dict], token: str, test_email: str) -> list[tuple[str, str]]:
    data = []
    for x in fields:
        nm, t = x["name"], x["type"]
        if not nm or t in NOT_SENT or t == "file":
            continue
        if HONEYPOT.match(nm) or x["hidden_box"] and not x["required"] and t != "hidden":
            data.append((nm, ""))
        elif t == "hidden":
            data.append((nm, x["value"]))
        elif t in ("checkbox", "radio"):
            if x["required"] or t == "radio":
                data.append((nm, x["value"] or "on"))
        elif t == "email" or re.search(r"e-?mail", nm, re.I):
            data.append((nm, test_email or f"aqh-test+{token}@example.org"))
        elif t == "tel" or re.search(r"phone|tel", nm, re.I):
            data.append((nm, "+1 202 555 0100"))
        elif t == "url" or re.search(r"url|site|web", nm, re.I):
            data.append((nm, "https://example.org/aqh-test"))
        elif t == "number":
            data.append((nm, "1"))
        elif t == "select":
            opts = [o for o in x["options"] if o]
            data.append((nm, x["value"] or (opts[0] if opts else "TEST")))
        else:
            data.append((nm, f"TEST aqh gate {token} - please ignore"))
    out, radios = [], set()
    for k, v in data:  # one value per radio group
        if any(x["name"] == k and x["type"] == "radio" for x in fields):
            if k in radios:
                continue
            radios.add(k)
        out.append((k, v))
    return out


def submit(ep: dict, base: str, token: str, test_email: str, success_paths=None, timeout: int = 20) -> tuple[str, str, int | None, str]:
    """Returns (status, why, http code, final url). status: PASS | FAIL | ERROR."""
    url = ep["endpoint"] if ep["external"] else base.rstrip("/") + ep["endpoint"]
    body = urllib.parse.urlencode(_payload(ep["fields"], token, test_email)).encode()
    headers = {"User-Agent": "Mozilla/5.0 (aqh site gate form test)", "Content-Type": "application/x-www-form-urlencoded",
               "Referer": base.rstrip("/") + ep["page"]}
    if ep["method"] == "get":
        req = urllib.request.Request(url + ("&" if "?" in url else "?") + body.decode(), headers=headers)
    else:
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            code, final, text = r.status, r.geturl(), r.read(200_000).decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return "FAIL", f"{ep['method'].upper()} {url} answered HTTP {e.code}", e.code, url
    except Exception as e:  # noqa: BLE001
        return "ERROR", f"could not reach {url}: {str(e)[:100]}", None, url
    return judge_response(ep, code, final, text, success_paths)


def judge_response(ep: dict, code: int, final: str, text: str, success_paths=None) -> tuple[str, str, int, str]:
    sp = success_paths or DEFAULT_SUCCESS_PATHS
    fp = urlparse(final).path
    plain = re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", text))
    if code >= 400:
        return "FAIL", f"answered HTTP {code}", code, final
    if ep["method"] == "get":
        return "PASS", f"HTTP {code} at {fp}", code, final
    if any(s in fp for s in sp):
        return "PASS", f"HTTP {code}, landed on {fp}", code, final
    if SUCCESS_TEXT.search(plain) and not ERROR_TEXT.search(plain[:2000]):
        return "PASS", f"HTTP {code}, page says the message was received", code, final
    if not plain.strip():
        return "FAIL", f"HTTP {code} with an empty page and no redirect: the visitor sees nothing", code, final
    return "FAIL", f"HTTP {code} at {fp} but no thank-you page or success message: {plain.strip()[:80]!r}", code, final


def check_live(endpoints: list[dict], base: str, rb: dict, Finding) -> tuple[list, list[dict]]:
    c = cfg(rb)
    F, log = [], []
    for ep in endpoints:
        if ep["method"] == "get" and not ep["external"] and not ep["endpoint"].endswith(".php"):
            continue  # a GET to a static page is a link, already checked by broken_link
        token = secrets.token_hex(4)
        st, why, code, final = submit(ep, base, token, c["test_email"], c["success_paths"])
        log.append({"endpoint": ep["endpoint"], "method": ep["method"], "page": ep["page"], "token": token, "status": st,
                    "why": why, "http": code, "final_url": final})
        if st != "PASS":
            F.append(Finding("form_live", st, ep["page"], ep["line"], f"{ep['method'].upper()} {ep['endpoint']}", why))
    return F, log


# ---------------------------------------------------------------- entry point

def run_contact(pages: dict, rb: dict, base_url: str, site_dir: Path, Finding, heading, net: bool = False,
                dns_records: str | None = None, test_forms: str | None = None) -> tuple[list, dict]:
    c = cfg(rb)
    if not c["enabled"]:
        return [], {}
    F, endpoints = check_forms(pages, rb, Finding, site_dir, heading)
    LF, emails = check_links(pages, rb, Finding, heading)
    F += LF
    doms = mail_domains(emails, rb, base_url)
    summary: dict = {"forms": len(endpoints), "endpoints": [e["endpoint"] for e in endpoints], "mail_domains": doms,
                     "dns_checked": False, "live_tested": False, "submissions": []}
    if doms and (net or dns_records):
        try:
            res = Resolver(dns_records)
        except Exception as e:  # noqa: BLE001
            F.append(Finding("mail_dns", "ERROR", "(site)", 1, str(dns_records), f"could not read DNS records file: {e}"))
            res = None
        if res:
            F += check_dns(doms, rb, res, Finding)
            summary["dns_checked"], summary["dns_source"] = True, res.source or "dns"
    elif doms and c["dns_required"]:
        F.append(Finding("mail_dns", "ERROR", "(site)", 1, ", ".join(doms),
                         "mail domains not checked (MX, SPF, DKIM, DMARC); rerun with --net or --dns-records FILE"))
    live_eps = [e for e in endpoints if not (e["method"] == "get" and not e["external"] and not e["endpoint"].endswith(".php"))]
    if test_forms and live_eps:
        lf, log = check_live(endpoints, test_forms, rb, Finding)
        F += lf
        summary["live_tested"], summary["submissions"], summary["live_base"] = True, log, test_forms
    elif live_eps and c["live_forms_required"]:
        F.append(Finding("form_live", "ERROR", "(site)", 1, ", ".join(e["endpoint"] for e in live_eps),
                         "forms not tested live; rerun with --test-forms (live or staging URL) so each endpoint gets one TEST entry"))
    return F, summary
