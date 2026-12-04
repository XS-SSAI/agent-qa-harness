"""Token-cost module: usage parsing, prices, dollars per passed task, error bars, winner call. No model calls."""
import io
import json
import math
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from aqh import costbench, selftest
from aqh.core import Output, Task
from aqh.tokens import Usage, cost_usd, from_litellm, load_prices, parse_usage, price_for

ROOT = Path(__file__).resolve().parents[1]
GOOD = {t: (ROOT / a).read_text(encoding="utf-8").strip() for t, a in [
    ("listings-denver", "calibration/listings-denver.good.md"),
    ("city-page-denver", "calibration/city-page-denver.good.md"),
    ("methodology-page-wedding", "calibration/methodology-page-wedding.good.md")]}
PRICES = {"price_date": "2026-12-03", "source": "test", "models": {
    "cheap-model": {"input": 0.30, "output": 1.20, "cache_read": 0.03},
    "dear-model": {"input": 3.00, "output": 15.00, "cache_read": 0.30, "cache_write": 3.75}}}


def _tasks():
    all_tasks = selftest.suite_tasks()
    return [(Task.load(ROOT / f"tasks/{t}.json"), selftest.rulebook_for(t, all_tasks)) for t in GOOD]


class Scripted:
    """An agent with a fixed answer and fixed provider usage. pattern: 'pass', 'fail' or 'alternate'."""

    def __init__(self, name, model, usage, pattern="pass", usd=None):
        self.name, self.model, self.usage, self.pattern, self.usd, self.calls = name, model, usage, pattern, usd, 0

    def run(self, task):
        self.calls += 1
        ok = self.pattern == "pass" or (self.pattern == "alternate" and self.calls % 2 == 1)
        meta = {"agent": self.name, "model": self.model, "usage": parse_usage(self.usage).otel()}
        if self.usd is not None:
            meta.update(usd=self.usd, usd_source="claude-code JSON")
        return Output(text=GOOD[task.id] if ok else "", meta=meta)


def _prices_file(d, prices=PRICES):
    p = Path(d) / "prices.json"
    p.write_text(json.dumps(prices), encoding="utf-8")
    return load_prices(p)


def _run(agents, repeats, d):
    return costbench.run_cost(agents, _tasks(), repeats, Path(d), emit=lambda *_: None)


OPENAI_USAGE = {"prompt_tokens": 1000, "completion_tokens": 500,
                "prompt_tokens_details": {"cached_tokens": 400}, "completion_tokens_details": {"reasoning_tokens": 200}}


class UsageTests(unittest.TestCase):
    def test_openai_style(self):
        u = parse_usage(OPENAI_USAGE)
        self.assertEqual((u.input_tokens, u.cache_read_input_tokens, u.output_tokens, u.reasoning_output_tokens),
                         (1000, 400, 500, 200))
        self.assertEqual(u.otel()["gen_ai.usage.cache_read.input_tokens"], 400)

    def test_anthropic_input_gets_cache_added(self):
        u = parse_usage({"input_tokens": 100, "cache_read_input_tokens": 900, "cache_creation_input_tokens": 50,
                         "output_tokens": 300}, anthropic=True)
        self.assertEqual((u.input_tokens, u.cache_read_input_tokens, u.cache_creation_input_tokens), (1050, 900, 50))

    def test_gemini_hidden_reasoning_counts_as_output(self):
        u = parse_usage({"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 400})
        self.assertEqual((u.output_tokens, u.reasoning_output_tokens), (300, 250))

    def test_deepseek_cache_hits(self):
        self.assertEqual(parse_usage({"prompt_tokens": 100, "completion_tokens": 5, "prompt_cache_hit_tokens": 60})
                         .cache_read_input_tokens, 60)

    def test_older_cache_write_name_is_still_read(self):
        u = Usage.from_otel({"gen_ai.usage.input_tokens": 100, "gen_ai.usage.cache_creation.input_tokens": 40})
        self.assertEqual(u.cache_creation_input_tokens, 40)
        self.assertIn("gen_ai.usage.cache_write.input_tokens", u.otel())

    def test_otel_round_trip_and_empty(self):
        u = parse_usage(OPENAI_USAGE)
        self.assertEqual(Usage.from_otel(u.otel()), u)
        self.assertIsNone(Usage.from_otel(None))
        self.assertEqual(parse_usage(None), Usage())


class PriceTests(unittest.TestCase):
    def test_cost_uses_cached_rate_and_bills_reasoning_as_output(self):
        u = parse_usage(OPENAI_USAGE)
        # 600 uncached x 3 + 400 cached x 0.30 + 500 output (reasoning included) x 15, per 1M
        self.assertAlmostEqual(cost_usd(u, PRICES["models"]["dear-model"]), (600 * 3 + 400 * 0.3 + 500 * 15) / 1e6)

    def test_no_cache_rate_falls_back_to_input_rate(self):
        u = Usage(1000, 0, 1000, 0, 0)
        self.assertAlmostEqual(cost_usd(u, {"input": 2.0, "output": 1.0}), 1000 * 2.0 / 1e6)

    def test_lookup_is_exact_not_fuzzy(self):
        self.assertIsNotNone(price_for("cheap-model", PRICES))
        self.assertIsNotNone(price_for("openrouter/cheap-model", PRICES))
        self.assertIsNone(price_for("cheap-model-2", PRICES))
        self.assertIsNone(price_for(None, PRICES))

    def test_from_litellm_converts_to_per_million(self):
        table = {"x/y": {"input_cost_per_token": 1.25e-06, "output_cost_per_token": 1e-05,
                         "cache_read_input_token_cost": 1.25e-07, "cache_creation_input_token_cost": 0.0}}
        d = from_litellm(table, {"y": "x/y"}, "2026-12-03")
        self.assertEqual(d["models"]["y"], {"input": 1.25, "output": 10.0, "litellm_key": "x/y", "cache_read": 0.125})
        self.assertEqual(d["price_date"], "2026-12-03")
        with self.assertRaises(KeyError):
            from_litellm(table, {"z": "missing"})

    def test_shipped_price_file_is_dated_and_sane(self):
        d = load_prices()
        self.assertRegex(d["price_date"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertIn("LiteLLM", d["source"])
        for m, p in d["models"].items():
            self.assertGreater(p["input"], 0, m)
            self.assertGreater(p["output"], 0, m)


    def test_ergo_preset_is_priced_and_has_its_own_family(self):
        from aqh.adapters.llm_api import PRESETS
        from aqh.adapters import REGISTRY
        from aqh import families
        e = PRESETS["ergo"]
        self.assertEqual(e["model"], "amazon/ergo-1.0")
        self.assertIn("openrouter.ai", e["url"])
        self.assertEqual(e["key"], "OPENROUTER_API_KEY")
        self.assertIn("ergo", REGISTRY)
        self.assertEqual(families.family(e["model"]), "amazon")
        self.assertEqual(e["family"], "amazon")
        for other in ("deepseek-pro", "gemini-flash", "mimo"):
            self.assertNotEqual(families.family(PRESETS[other]["model"]), "amazon")
        p = price_for("amazon/ergo-1.0", load_prices())
        self.assertEqual((p["input"], p["output"]), e["price"])
        self.assertEqual(price_for("openrouter/amazon/ergo-1.0", load_prices()), p)


class AdapterUsageTests(unittest.TestCase):
    def test_chat_records_otel_usage_and_cost_source(self):
        from aqh.adapters import llm_api

        class R:
            def __init__(self, b): self.b = b
            def read(self): return self.b
            def __enter__(self): return self
            def __exit__(self, *a): return False

        body = {"model": "deepseek/deepseek-v4-pro-20261201", "choices": [{"message": {"content": "hi"}}],
                "usage": {**OPENAI_USAGE, "cost": 0.0123}}
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.dict(os.environ, {"AQH_BASE_URL": "https://example.invalid/v1", "AQH_MODEL": "deepseek/deepseek-v4-pro",
                                             "AQH_KEY_ENV": "AQH_TEST_KEY", "AQH_TEST_KEY": "test"}), \
                mock.patch.object(llm_api.urllib.request, "urlopen", return_value=R(json.dumps(body).encode())), \
                mock.patch.object(llm_api.spend, "LEDGER", Path(d) / "spend.jsonl"):
            _, meta = llm_api.chat("openai-compat", "s", "u")
        self.assertEqual(meta["usage"]["gen_ai.usage.cache_read.input_tokens"], 400)
        self.assertEqual(meta["usage"]["gen_ai.usage.reasoning.output_tokens"], 200)
        self.assertEqual((meta["usd"], meta["usd_source"]), (0.0123, "provider"))
        self.assertEqual(meta["model_reported"], "deepseek/deepseek-v4-pro-20261201")


class CostBenchTests(unittest.TestCase):
    def test_cheaper_agent_wins_with_three_repeats(self):
        with tempfile.TemporaryDirectory() as d:
            prices = _prices_file(d)
            u = {"prompt_tokens": 1000, "completion_tokens": 500}
            rows = _run([Scripted("cheap", "cheap-model", u), Scripted("dear", "dear-model", u)], 3, d)
            s = costbench.summarise(rows, prices)
        self.assertEqual(len(rows), 18)
        cheap, dear = s["agents"]
        self.assertEqual((cheap["agent"], cheap["passes"], cheap["runs"]), ("cheap", 9, 9))
        self.assertAlmostEqual(cheap["usd_per_pass"], (1000 * 0.30 + 500 * 1.20) / 1e6)
        self.assertEqual(s["call"]["winner"], "cheap")
        self.assertTrue(s["call"]["enough"])
        self.assertIn("Winner: cheap", s["call"]["text"])

    def test_a_cheaper_but_flakier_winner_says_so(self):
        with tempfile.TemporaryDirectory() as d:
            rows = _run([Scripted("cheap-flaky", "cheap-model", {"prompt_tokens": 1000, "completion_tokens": 500}, "alternate"),
                         Scripted("dear", "dear-model", {"prompt_tokens": 1000, "completion_tokens": 500})], 3, d)
            s = costbench.summarise(rows, _prices_file(d))
        self.assertEqual(s["call"]["winner"], "cheap-flaky")
        self.assertIn("passes less often (5/9 against 9/9)", s["call"]["text"])

    def test_one_repeat_is_not_enough(self):
        with tempfile.TemporaryDirectory() as d:
            u = {"prompt_tokens": 1000, "completion_tokens": 500}
            rows = _run([Scripted("cheap", "cheap-model", u), Scripted("dear", "dear-model", u)], 1, d)
            s = costbench.summarise(rows, _prices_file(d))
        self.assertIsNone(s["call"]["winner"])
        self.assertTrue(s["call"]["text"].startswith("Not enough runs to call a winner"))

    def test_failures_raise_cost_per_pass_and_a_close_call_is_not_called(self):
        with tempfile.TemporaryDirectory() as d:
            u = {"prompt_tokens": 1000, "completion_tokens": 500}
            # same price, one passes every run, the other every other run: about 2x per pass, but noisy
            rows = _run([Scripted("steady", "cheap-model", u), Scripted("flaky", "cheap-model", u, "alternate")], 3, d)
            s = costbench.summarise(rows, _prices_file(d))
        steady = next(a for a in s["agents"] if a["agent"] == "steady")
        flaky = next(a for a in s["agents"] if a["agent"] == "flaky")
        self.assertEqual(flaky["passes"], 5)
        self.assertAlmostEqual(flaky["usd_per_pass"] / steady["usd_per_pass"], 9 / 5)
        self.assertNotIn("passes less often", s["call"]["text"])   # the cheaper one here is also the steadier one
        self.assertLess(flaky["usd_per_pass_ci"][0], flaky["usd_per_pass_ci"][1])

    def test_identical_agents_are_never_called(self):
        with tempfile.TemporaryDirectory() as d:
            u = {"prompt_tokens": 1000, "completion_tokens": 500}
            rows = _run([Scripted("a", "cheap-model", u), Scripted("b", "cheap-model", u)], 3, d)
            s = costbench.summarise(rows, _prices_file(d))
        self.assertIsNone(s["call"]["winner"])

    def test_zero_passes_and_unknown_cost(self):
        with tempfile.TemporaryDirectory() as d:
            u = {"prompt_tokens": 1000, "completion_tokens": 500}
            rows = _run([Scripted("never", "cheap-model", u, "fail"), Scripted("mystery", "no-such-model", u)], 3, d)
            s = costbench.summarise(rows, _prices_file(d))
            md = costbench.report_md(s, _prices_file(d), {"date": "2026-12-03"})
        never = next(a for a in s["agents"] if a["agent"] == "never")
        mystery = next(a for a in s["agents"] if a["agent"] == "mystery")
        self.assertIsNone(never["usd_per_pass"])
        self.assertEqual(never["usd_per_pass_ci"], [math.inf, math.inf])
        self.assertEqual(mystery["unknown_cost_runs"], 9)
        self.assertIsNone(mystery["usd_per_pass"])
        self.assertIn("no passed task", md)
        self.assertIn("incomplete (9 runs with no cost)", md)

    def test_agent_reported_dollars_are_used_and_labelled(self):
        with tempfile.TemporaryDirectory() as d:
            rows = _run([Scripted("cli", "claude-code", {}, usd=0.05)], 3, d)
            s = costbench.summarise(rows, _prices_file(d))
        a = s["agents"][0]
        self.assertAlmostEqual(a["usd_per_pass"], 0.05)
        self.assertEqual(a["cost_source"], ["reported by the agent"])
        self.assertIn("Only one agent ran", s["call"]["text"])

    def test_error_rows_are_left_out(self):
        class Boom:
            name = "boom"
            def run(self, task): raise RuntimeError("openai-compat HTTP 429: rate limit")
        with tempfile.TemporaryDirectory() as d:
            rows = _run([Boom()], 1, d)
            s = costbench.summarise(rows, _prices_file(d))
        self.assertEqual((s["agents"][0]["runs"], s["agents"][0]["errors"]), (0, 3))

    def test_bootstrap_is_seeded(self):
        by_task = {"a": [(1.0, True), (1.0, False)], "b": [(2.0, True)], "c": [(1.0, False), (1.0, True)]}
        self.assertEqual(costbench.boot_cpp(by_task, seed=3), costbench.boot_cpp(by_task, seed=3))


class ReportAndCliTests(unittest.TestCase):
    def test_report_stamps_price_date_and_warns_when_stale(self):
        with tempfile.TemporaryDirectory() as d:
            u = {"prompt_tokens": 1000, "completion_tokens": 500}
            rows = _run([Scripted("cheap", "cheap-model", u)], 3, d)
            prices = _prices_file(d)
            costbench.write(costbench.summarise(rows, prices), prices, {"date": "2026-12-03"}, Path(d))
            md = (Path(d) / "cost.md").read_text(encoding="utf-8")
            self.assertIn("price date **2026-12-03**", md)
            self.assertNotIn("days old", md)
            self.assertIn("gen_ai.usage", md)
            self.assertIn("days old", costbench.report_md(costbench.summarise(rows, prices), prices, {"date": "2027-02-01"}))
            self.assertIn("call", json.loads((Path(d) / "cost.json").read_text(encoding="utf-8")))
            # report rebuilds from the saved run
            with redirect_stdout(io.StringIO()):
                self.assertEqual(costbench.main(["report", "--run", d, "--prices", str(Path(d) / "prices.json")]), 0)

    def test_run_refuses_without_yes(self):
        buf = io.StringIO()
        with mock.patch("aqh.adapters.get_agent", side_effect=AssertionError("no agent may start")), redirect_stdout(buf):
            rc = costbench.main(["run", "--agents", "mimo,gemini-flash"])
        self.assertEqual(rc, 2)
        self.assertIn("4 task(s) x 3 repeat(s) = 24 agent runs", buf.getvalue())
        self.assertIn("Not started", buf.getvalue())

    def test_bring_your_own_tasks_and_full_mode(self):
        own = [str(ROOT / "tasks/listings-denver.json")]
        self.assertEqual([t.id for t, _ in costbench.select_tasks(task_paths=own)], ["listings-denver"])
        self.assertEqual(len(costbench.select_tasks(include_heldout=True)), 6)
        buf = io.StringIO()
        with redirect_stdout(buf):
            costbench.main(["run", "--agents", "x", "--mode", "full", "--tasks", "2", "--repeats", "7"])
        self.assertIn("1 agent(s) x 2 task(s) x 7 repeat(s) = 14 agent runs", buf.getvalue())

    def test_prices_command_from_a_local_litellm_copy(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "litellm.json"
            src.write_text(json.dumps({"gpt-x": {"input_cost_per_token": 1e-06, "output_cost_per_token": 2e-06}}))
            out = Path(d) / "p.json"
            with redirect_stdout(io.StringIO()):
                costbench.main(["prices", "--models", "gpt-x", "--litellm", str(src), "--date", "2026-12-03", "--out", str(out)])
            self.assertEqual(json.loads(out.read_text())["models"]["gpt-x"]["output"], 2.0)


if __name__ == "__main__":
    unittest.main()
