"""Forms and mailbox check: offline form/link checks, mail DNS from a records file, live TEST submission."""
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from aqh import site as S

ROOT = Path(__file__).resolve().parents[1]
BASE_RB = (ROOT / "rulebooks" / "site-default.toml").as_posix()

PAGE = """<!doctype html><html lang="en"><head><title>Contact us about your plan today</title>
<meta name="description" content="Tell us about your business and we reply within one working day with a plan and a price.">
</head><body><main><h1>Contact</h1>{body}</main></body></html>"""

GOOD_FORM = ('<form method="post" action="/contact.php"><input name="name" required>'
             '<input type="email" name="email" required><input name="website" class="hp"><button type="submit">Send</button></form>')


def dns(**over):
    """Records snapshot for good.co; override per test."""
    recs = {
        "good.co": {"MX": ["mx1.mail.test"], "TXT": ["v=spf1 include:spf.mail.test ~all"]},
        "_dmarc.good.co": {"TXT": ["v=DMARC1; p=quarantine"]},
        "mail._domainkey.good.co": {"TXT": ["v=DKIM1; k=rsa; p=MIIB"]},
    }
    recs.update(over)
    return recs


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.dist = self.tmp / "dist"
        self.dist.mkdir()

    def site(self, body, extra=None, contact=""):
        (self.dist / "index.html").write_text(PAGE.format(body=body), encoding="utf-8")
        for path, html in (extra or {}).items():
            p = self.dist / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(html, encoding="utf-8")
        rb = self.tmp / "rb.toml"
        rb.write_text(f'extends = "{BASE_RB}"\njudges_required = 0\n[contact]\n'
                      'dns_required = false\nlive_forms_required = false\nsite_domain_mail = false\n' + contact, encoding="utf-8")
        return str(rb)

    def run_(self, rb, records=None, **kw):
        rec = None
        if records is not None:
            rec = self.tmp / "dns.json"
            rec.write_text(json.dumps(records), encoding="utf-8")
        return S.run_site(str(self.dist), kw.pop("base", "https://good.co"), rb, builder_session="b", checker_session="c",
                          dns_records=str(rec) if rec else None, **kw)

    def fails(self, r, check):
        return [f for f in r["findings"] if f["check"] == check and f["status"] == "FAIL"]

    def errors(self, r, check):
        return [f for f in r["findings"] if f["check"] == check and f["status"] == "ERROR"]


class Forms(Base):
    def test_form_without_action_fails(self):
        r = self.run_(self.site('<form><input type="email" name="email" required><button>Go</button></form>'))
        self.assertTrue(self.fails(r, "form_endpoint"))
        self.assertEqual(r["verdict"], "FAIL")

    def test_endpoint_not_in_build_and_not_listed_fails(self):
        r = self.run_(self.site(GOOD_FORM))
        self.assertIn("not in the build", self.fails(r, "form_endpoint")[0]["why"])

    def test_listed_server_endpoint_passes(self):
        r = self.run_(self.site(GOOD_FORM, contact='server_endpoints = ["/contact.php"]\n'))
        self.assertFalse(self.fails(r, "form_endpoint") + self.fails(r, "form_fields"))
        self.assertEqual(r["contact"]["endpoints"], ["/contact.php"])

    def test_relative_action_resolves_from_page_path(self):
        body = GOOD_FORM.replace('action="/contact.php"', 'action="../contact.php"')
        rb = self.site("", extra={"get/index.html": PAGE.format(body=body)}, contact='server_endpoints = ["/contact.php"]\n')
        self.assertFalse(self.fails(self.run_(rb), "form_endpoint"))

    def test_post_to_static_page_fails(self):
        body = GOOD_FORM.replace('/contact.php', '/thanks/')
        rb = self.site(body, extra={"thanks/index.html": PAGE.format(body="<p>Thanks</p>")})
        self.assertIn("static page", self.fails(self.run_(rb), "form_endpoint")[0]["why"])

    def test_get_search_form_to_existing_page_passes(self):
        body = '<form method="get" action="/audit/"><input name="q" type="url"><button type="submit">Check</button></form>'
        rb = self.site(body, extra={"audit/index.html": PAGE.format(body="<p>Audit</p>")})
        r = self.run_(rb)
        self.assertFalse(self.fails(r, "form_endpoint") + self.fails(r, "form_fields"))

    def test_nameless_field_fails(self):
        body = GOOD_FORM.replace('<input name="name" required>', '<input id="name" required>')
        r = self.run_(self.site(body, contact='server_endpoints = ["/contact.php"]\n'))
        self.assertIn("no name", self.fails(r, "form_fields")[0]["why"])

    def test_no_submit_button_fails(self):
        body = GOOD_FORM.replace('<button type="submit">Send</button>', '')
        r = self.run_(self.site(body, contact='server_endpoints = ["/contact.php"]\n'))
        self.assertIn("no submit", self.fails(r, "form_fields")[0]["why"])

    def test_lead_form_without_required_email_or_phone_fails(self):
        body = GOOD_FORM.replace('type="email" name="email" required', 'type="email" name="email"')
        r = self.run_(self.site(body, contact='server_endpoints = ["/contact.php"]\n'))
        self.assertIn("email or phone", self.fails(r, "form_fields")[0]["why"])

    def test_disabled_contact_check_skips_everything(self):
        rb = self.site('<form><input name="x"></form>')
        Path(rb).write_text(Path(rb).read_text().replace("[contact]\n", "[contact]\nenabled = false\n"))
        self.assertFalse(self.fails(self.run_(rb), "form_endpoint"))


class Links(Base):
    def test_good_links_pass(self):
        body = ('<a href="mailto:hello@good.co?subject=Hi">Email</a> <a href="tel:+1 (786) 327-0085">Call</a> '
                '<a href="sms:+17863270085">Text</a> <a href="https://wa.me/17863270085?text=Hi">WhatsApp</a> '
                '<a href="https://api.whatsapp.com/send?phone=34600111222">WA</a>')
        r = self.run_(self.site(body))
        self.assertFalse(self.fails(r, "contact_link"))
        self.assertIn("good.co", r["contact"]["mail_domains"])

    def test_bad_links_fail(self):
        body = ('<a href="mailto:hello@">Email</a> <a href="mailto:hi@shop.test">Test</a> <a href="tel:12">Call</a> '
                '<a href="https://wa.me/+34 600 111 222">WhatsApp</a> <a href="sms:call-me">Text</a>')
        r = self.run_(self.site(body))
        self.assertEqual(len(self.fails(r, "contact_link")), 5)

    def test_visible_email_text_is_a_mail_domain(self):
        r = self.run_(self.site("<p>Write to sales@other.co any time.</p>"))
        self.assertIn("other.co", r["contact"]["mail_domains"])


class MailDNS(Base):
    def rb(self, more=""):
        return self.site('<a href="mailto:hello@good.co">Email</a>', contact='dkim_selectors = ["mail"]\n' + more)

    def test_good_dns_passes(self):
        r = self.run_(self.rb(), dns())
        self.assertFalse([f for f in r["findings"] if f["check"] == "mail_dns"])
        self.assertTrue(r["contact"]["dns_checked"])

    def test_no_mx_fails(self):
        r = self.run_(self.rb(), dns(**{"good.co": {"TXT": ["v=spf1 ~all"]}}))
        self.assertIn("no MX", self.fails(r, "mail_dns")[0]["why"])

    def test_two_spf_records_fail(self):
        r = self.run_(self.rb(), dns(**{"good.co": {"MX": ["mx1"], "TXT": ["v=spf1 include:a ~all", "v=spf1 include:b ~all"]}}))
        self.assertIn("2 SPF records", self.fails(r, "mail_dns")[0]["why"])

    def test_plus_all_spf_fails(self):
        r = self.run_(self.rb(), dns(**{"good.co": {"MX": ["mx1"], "TXT": ["v=spf1 +all"]}}))
        self.assertIn("+all", self.fails(r, "mail_dns")[0]["why"])

    def test_missing_dmarc_fails(self):
        rec = dns()
        del rec["_dmarc.good.co"]
        self.assertIn("DMARC", self.fails(self.run_(self.rb(), rec), "mail_dns")[0]["why"])

    def test_missing_named_dkim_fails(self):
        rec = dns()
        del rec["mail._domainkey.good.co"]
        self.assertIn("DKIM", self.fails(self.run_(self.rb(), rec), "mail_dns")[0]["why"])

    SPACESHIP_DUMP = {"domain": "good.co", "items": [
        {"type": "MX", "name": "@", "exchange": "mx1.mail.test", "preference": 0},
        {"type": "TXT", "name": "@", "value": "v=spf1 include:spf.spacemail.com ~all"},
        {"type": "TXT", "name": "@", "value": "v=spf1 include:spf.shared.spaceship.host ~all"},
        {"type": "TXT", "name": "_dmarc", "value": "v=DMARC1; p=none"},
        {"type": "TXT", "name": "mail._domainkey", "value": "v=DKIM1; p=MIIB"}]}

    def with_live(self, answer):
        """Replace the public DNS lookup: answer is a list of TXT values, or an exception to raise."""
        from aqh import contact_check as C
        orig = C.Resolver.live
        calls = []

        def fake(self_, name, typ):
            calls.append((name, typ))
            if isinstance(answer, Exception):
                raise answer
            return list(answer)
        C.Resolver.live = fake
        self.addCleanup(setattr, C.Resolver, "live", orig)
        return calls

    def test_spaceship_merge_case_passes(self):
        # Spaceship lists two SPF entries but publishes one merged record (support, 18 Dec 2026).
        calls = self.with_live(["v=spf1 include:spf.shared.spaceship.host include:spf.spacemail.com ~all"])
        r = self.run_(self.rb(), self.SPACESHIP_DUMP)
        self.assertFalse(self.fails(r, "mail_dns") + self.errors(r, "mail_dns"))
        self.assertIn(("good.co", "TXT"), calls)
        self.assertTrue([f for f in r["findings"] if f["check"] == "mail_dns" and f["status"] == "NOTE" and "merged" in f["why"]])

    def test_zone_list_with_two_published_spf_still_fails(self):
        self.with_live(["v=spf1 include:a ~all", "v=spf1 include:b ~all", "google-site-verification=x"])
        fails = self.fails(self.run_(self.rb(), self.SPACESHIP_DUMP), "mail_dns")
        self.assertEqual(len(fails), 1)
        self.assertIn("publishes 2 SPF records", fails[0]["why"])

    def test_zone_list_without_live_dns_is_error_not_fail(self):
        from aqh import contact_check as C
        self.with_live(C.DNSUnavailable("blocked"))
        r = self.run_(self.rb(), self.SPACESHIP_DUMP)
        self.assertFalse(self.fails(r, "mail_dns"))
        self.assertIn("live public DNS lookup", self.errors(r, "mail_dns")[0]["why"])

    def test_zone_list_with_one_spf_needs_no_live_lookup(self):
        calls = self.with_live(RuntimeError("must not be called"))
        dump = json.loads(json.dumps(self.SPACESHIP_DUMP))
        del dump["items"][2]
        r = self.run_(self.rb(), dump)
        self.assertFalse(self.fails(r, "mail_dns") + self.errors(r, "mail_dns"))
        self.assertEqual(calls, [])

    def test_mailbox_and_site_domain_are_checked(self):
        rb = self.site("<p>Hi</p>", contact='mailboxes = ["cesar@good.co"]\n')
        Path(rb).write_text(Path(rb).read_text().replace("site_domain_mail = false", "site_domain_mail = true"))
        r = self.run_(rb, {}, base="https://www.site.co")
        doms = r["contact"]["mail_domains"]
        self.assertIn("good.co", doms)
        self.assertIn("site.co", doms)
        self.assertEqual(len([f for f in self.fails(r, "mail_dns") if "no MX" in f["why"]]), 2)

    def test_dns_required_but_not_run_is_error_not_pass(self):
        rb = self.rb()
        Path(rb).write_text(Path(rb).read_text().replace("dns_required = false", "dns_required = true"))
        r = self.run_(rb)
        self.assertTrue(self.errors(r, "mail_dns"))
        self.assertNotEqual(r["verdict"], "PASS")

    def test_lookup_failure_is_error(self):
        from aqh import contact_check as C
        res = C.Resolver(doh=["http://127.0.0.1:9/none"], timeout=1)
        orig = C.shutil.which
        C.shutil.which = lambda _: None
        try:
            out = C.check_dns({"good.co": ["test"]}, {}, res, S.Finding)
        finally:
            C.shutil.which = orig
        self.assertEqual([f.status for f in out], ["ERROR"])


class _Stub(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n).decode()
        _Stub.seen.append((self.path, body))
        if self.path == "/contact.php":
            self.send_response(303)
            self.send_header("Location", "/sent/")
            self.end_headers()
        elif self.path == "/silent.php":
            self.send_response(200)
            self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(b"<h1>Thanks, we got it</h1>")


class Live(Base):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), _Stub)
        cls.url = f"http://127.0.0.1:{cls.srv.server_port}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        super().setUp()
        _Stub.seen.clear()

    def test_good_endpoint_passes_and_marks_entry_test(self):
        rb = self.site(GOOD_FORM, contact='server_endpoints = ["/contact.php"]\n')
        r = self.run_(rb, test_forms=self.url)
        self.assertFalse([f for f in r["findings"] if f["check"] == "form_live"])
        sub = r["contact"]["submissions"][0]
        self.assertEqual(sub["status"], "PASS")
        path, body = _Stub.seen[0]
        self.assertIn("TEST+aqh+gate+" + sub["token"], body)
        self.assertIn("website=&", body + "&")  # honeypot left empty

    def test_404_endpoint_fails(self):
        body = GOOD_FORM.replace("/contact.php", "/gone.php")
        r = self.run_(self.site(body, contact='server_endpoints = ["/gone.php"]\n'), test_forms=self.url)
        self.assertIn("404", self.fails(r, "form_live")[0]["why"])

    def test_blank_answer_fails(self):
        body = GOOD_FORM.replace("/contact.php", "/silent.php")
        r = self.run_(self.site(body, contact='server_endpoints = ["/silent.php"]\n'), test_forms=self.url)
        self.assertTrue(self.fails(r, "form_live"))

    def test_unreachable_is_error(self):
        rb = self.site(GOOD_FORM, contact='server_endpoints = ["/contact.php"]\n')
        r = self.run_(rb, test_forms="http://127.0.0.1:9")
        self.assertTrue(self.errors(r, "form_live"))

    def test_live_required_but_not_run_is_error(self):
        rb = self.site(GOOD_FORM, contact='server_endpoints = ["/contact.php"]\n')
        Path(rb).write_text(Path(rb).read_text().replace("live_forms_required = false", "live_forms_required = true"))
        r = self.run_(rb)
        self.assertTrue(self.errors(r, "form_live"))
        self.assertNotEqual(r["verdict"], "PASS")


if __name__ == "__main__":
    unittest.main()
