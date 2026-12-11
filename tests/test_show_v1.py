"""Show gate v1: his words, his hard rules as code checks, judges (mocked), repeat-offender promotion, receipts."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aqh import show as S

ASK = "Make the REDLINE frame with Nano Banana 3. Reference: https://lnkd.in/p/abc"


def checks(r, status="FAIL"):
    return {f["check"] for f in r["findings"] if f["status"] == status}


class Base(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())

    def file(self, name, data=b"x" * 100):
        p = self.d / name
        p.write_bytes(data if isinstance(data, bytes) else data.encode())
        return str(p)

    def run_gate(self, items, kind="post", ask=ASK, **kw):
        kw.setdefault("made_by", "nano-banana-3")
        kw.setdefault("builder_session", "maker")
        kw.setdefault("checker_session", "checker")
        return S.run_show(items, kind, ask, **kw)


class HisWords(Base):
    def test_missing_ask_fails(self):
        r = self.run_gate([self.file("p.txt", "Short clean post.")], kind="report", ask="")
        self.assertIn("his_words_missing", checks(r))

    def test_duplicate_link_fails(self):
        r = self.run_gate([self.file("p.txt", "ok")], kind="report", ask="refs https://lnkd.in/p/X and https://lnkd.in/p/X")
        self.assertIn("duplicate_input", checks(r))

    def test_named_model_substituted_fails(self):
        r = self.run_gate([self.file("p.txt", "ok")], kind="report", ask="use Gemini Neon for this", made_by="html-template")
        self.assertIn("named_model_substituted", checks(r))

    def test_named_model_matched_passes(self):
        r = self.run_gate([self.file("p.txt", "ok")], kind="report", ask="use Gemini Neon for this", made_by="gemini-neon")
        self.assertEqual(r["verdict"], "PASS", r["findings"])

    def test_self_check_is_error(self):
        r = self.run_gate([self.file("p.txt", "ok")], kind="report", builder_session="same", checker_session="same")
        self.assertIn("self_check", checks(r, "ERROR"))
        self.assertEqual(r["verdict"], "ERROR")


class PostRules(Base):
    def test_cta_bullets_brand_em_dash_banned(self):
        t = "Most teams waste hours — here's why.\n• Step one\nComment REDLINE and I'll send it.\nWe at Sales Systems AI delve deep."
        r = self.run_gate([self.file("p.md", t)], kind="post", judges=0)
        self.assertTrue({"cta_in_text", "bullets", "brand_in_post", "em_dash", "banned_phrase"} <= checks(r), r["findings"])

    def test_clean_post_needs_judges(self):
        r = self.run_gate([self.file("p.md", "Three numbers from 40 audits.\n- One\n- Two")], kind="post")
        self.assertEqual(r["verdict"], "ERROR")
        self.assertIn("judges_not_run", checks(r, "ERROR"))

    def test_hidden_unicode_and_secret(self):
        r = self.run_gate([self.file("r.txt", "key sk-ant-" + "a" * 30 + " and ​")], kind="report")
        self.assertTrue({"secret", "hidden_unicode"} <= checks(r))


class VisualRules(Base):
    def gate(self, items, text="", hits=(), **kw):
        with mock.patch.object(S, "tesseract_ok", return_value=True), mock.patch.object(S, "ocr", return_value=(text, list(hits))):
            return self.run_gate(items, kind="visual", **kw)

    def test_slide_numbers_fail(self):
        r = self.gate([self.file("f.jpg")], hits=["1/7"])
        self.assertIn("slide_numbers", checks(r))

    def test_slide_number_regex(self):
        self.assertTrue(S.slide_hits("THE LADDER  1 / 7"))
        self.assertTrue(S.slide_hits("Slide 3"))
        self.assertFalse(S.slide_hits("24/7 support"))
        self.assertFalse(S.slide_hits("2026/12/11"))

    def test_banned_word_on_image(self):
        r = self.gate([self.file("f.jpg")], text="Unlock seamless growth")
        self.assertIn("banned_phrase", checks(r))

    def test_motion_before_ok_and_both_formats(self):
        r = self.gate([self.file("x.gif"), self.file("x.mp4")])
        self.assertTrue({"jpeg_first", "gif_and_mp4"} <= checks(r))
        r2 = self.gate([self.file("y.mp4")], approved_final=True)
        self.assertNotIn("jpeg_first", checks(r2))

    def test_too_heavy(self):
        r = self.gate([self.file("big.jpg", b"x" * (1100 * 1024))])
        self.assertIn("too_heavy", checks(r))

    def test_no_ocr_is_error_not_pass(self):
        with mock.patch.object(S, "tesseract_ok", return_value=False):
            r = self.run_gate([self.file("f.jpg")], kind="visual")
        self.assertIn("ocr_unavailable", checks(r, "ERROR"))
        self.assertNotEqual(r["verdict"], "PASS")


class Judges(Base):
    POOL = ["or:openai/gpt-5-mini", "or:x-ai/grok-4-fast", "or:qwen/qwen3-vl-235b-a22b-instruct"]

    def gate(self, votes, ledger=None):
        seq = iter(votes)

        def fake(p, kind, ask, text, lib, preset, rb, set_size=1):
            v = next(seq)
            if isinstance(v, Exception):
                raise v
            return {"score": v[0], "tags": v[1], "reasons": ""}, {"model": preset, "family": "x", "usd": 0.0}
        with mock.patch.object(S, "tesseract_ok", return_value=True), mock.patch.object(S, "ocr", return_value=("", [])), \
                mock.patch.object(S, "judge_item", side_effect=fake):
            return self.run_gate([self.file("f.jpg")], kind="visual", judges=3, ledger=ledger)

    def test_presets_skip_maker_and_agent_family(self):
        rb = S.load_rulebook(None)
        ps = S.judge_presets("nano-banana-3", 3, rb, ["or:google/gemini-2.5-flash", "or:anthropic/claude-haiku-4-5"] + self.POOL)
        self.assertEqual(ps, self.POOL)

    def test_majority_pass(self):
        self.assertEqual(self.gate([(8, []), (7, []), (4, ["low_density"])])["verdict"], "PASS")

    def test_majority_fail(self):
        r = self.gate([(3, ["low_density"]), (5, ["generic_template"]), (8, [])])
        self.assertIn("judges_fail", checks(r))

    def test_blocking_tag_fails_high_score(self):
        r = self.gate([(9, ["slide_numbers"]), (9, ["slide_numbers"]), (9, [])])
        self.assertIn("judges_fail", checks(r))

    def test_judge_error_is_error(self):
        r = self.gate([(9, []), RuntimeError("HTTP 500"), (9, [])])
        self.assertEqual(r["verdict"], "ERROR")

    def test_repeat_offence_becomes_hard(self):
        led = self.d / "ledger.jsonl"
        S.append_ledger(led, [{"date": "2026-12-10", "item": "a", "check": "no_proof_or_numbers", "source": "owner"},
                              {"date": "2026-12-11", "item": "b", "check": "no_proof_or_numbers", "source": "owner"}])
        r = self.gate([(9, ["no_proof_or_numbers"]), (9, []), (9, [])], ledger=str(led))
        self.assertIn("repeat_offence", checks(r))


class Receipt(Base):
    def test_verify_catches_change(self):
        p = self.file("r.txt", "Clean report.")
        out = self.d / "out"
        r = self.run_gate([p], kind="report", out=str(out))
        self.assertEqual(r["verdict"], "PASS", r["findings"])
        ok, _ = S.verify([p], str(out / "gate-receipt.json"))
        self.assertTrue(ok)
        Path(p).write_text("Edited after the gate.")
        ok, probs = S.verify([p], str(out / "gate-receipt.json"))
        self.assertFalse(ok)
        self.assertIn("changed", probs[0])

    def test_fail_logged_to_ledger(self):
        led = self.d / "l.jsonl"
        self.run_gate([self.file("p.md", "• bullet")], kind="post", ledger=str(led))
        rows = [json.loads(x) for x in led.read_text().splitlines()]
        self.assertIn("bullets", {x["check"] for x in rows})


if __name__ == "__main__":
    unittest.main()
