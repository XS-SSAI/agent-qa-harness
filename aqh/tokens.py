"""Token usage and dollar cost. Standard library only, no network unless you ask `aqh cost prices` to fetch.

Usage follows the OpenTelemetry GenAI names (gen_ai.usage.*), as in the semantic-conventions-genai repository
(checked 3 Dec 2026; the older name gen_ai.usage.cache_creation.input_tokens is still read):
  input_tokens                    all input tokens, cached ones included
  output_tokens                   all output tokens, reasoning ones included
  cache_read.input_tokens         input served from the provider's cache (part of input_tokens)
  cache_write.input_tokens        input written to the provider's cache (part of input_tokens)
  reasoning.output_tokens         output spent on reasoning (part of output_tokens)

parse_usage() turns what a provider reports into that shape:
  OpenAI-style   prompt_tokens (cached included), completion_tokens (reasoning included),
                 prompt_tokens_details.cached_tokens, completion_tokens_details.reasoning_tokens
  Anthropic      input_tokens (cache NOT included), cache_read_input_tokens, cache_creation_input_tokens, output_tokens
  DeepSeek       prompt_cache_hit_tokens instead of cached_tokens
  Gemini via the OpenAI endpoint can leave reasoning out of completion_tokens but bill it; total_tokens catches that.

Prices live in a JSON file (prices/prices.json): USD per 1M tokens, with the date the prices were taken and where
from. Every cost report prints that date. `aqh cost prices` rebuilds the file from LiteLLM's maintained price list.
"""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRICES = ROOT / "prices" / "prices.json"
LITELLM_URL = "https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json"
OTEL = {
    "input_tokens": "gen_ai.usage.input_tokens",
    "output_tokens": "gen_ai.usage.output_tokens",
    "cache_read_input_tokens": "gen_ai.usage.cache_read.input_tokens",
    "cache_creation_input_tokens": "gen_ai.usage.cache_write.input_tokens",
    "reasoning_output_tokens": "gen_ai.usage.reasoning.output_tokens",
}


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_input_tokens: int = 0
    cache_creation_input_tokens: int = 0
    reasoning_output_tokens: int = 0

    def otel(self) -> dict:
        return {OTEL[k]: v for k, v in asdict(self).items()}

    @classmethod
    def from_otel(cls, d: dict | None) -> "Usage | None":
        if not d:
            return None
        d = {**d}
        d.setdefault(OTEL["cache_creation_input_tokens"], d.get("gen_ai.usage.cache_creation.input_tokens"))
        return cls(**{k: int(d.get(v) or 0) for k, v in OTEL.items()})

    def __add__(self, other: "Usage") -> "Usage":
        return Usage(**{k: getattr(self, k) + getattr(other, k) for k in OTEL})


def _i(x) -> int:
    return int(x) if isinstance(x, (int, float)) and x > 0 else 0


def parse_usage(u: dict | None, anthropic: bool = False) -> Usage:
    """Provider usage block -> Usage (OTel totals: input includes cache, output includes reasoning)."""
    u = u or {}
    if anthropic or ("input_tokens" in u and "prompt_tokens" not in u):
        cr, cw = _i(u.get("cache_read_input_tokens")), _i(u.get("cache_creation_input_tokens"))
        out = _i(u.get("output_tokens"))
        reas = _i((u.get("output_tokens_details") or {}).get("reasoning_tokens"))
        return Usage(_i(u.get("input_tokens")) + cr + cw, out, cr, cw, min(reas, out))
    tin, tout = _i(u.get("prompt_tokens")), _i(u.get("completion_tokens"))
    cr = _i((u.get("prompt_tokens_details") or {}).get("cached_tokens")) or _i(u.get("prompt_cache_hit_tokens"))  # DeepSeek
    cw = _i((u.get("prompt_tokens_details") or {}).get("cache_write_tokens"))
    reas = _i((u.get("completion_tokens_details") or {}).get("reasoning_tokens"))
    tot = _i(u.get("total_tokens"))
    if tot and tin and tot - tin > tout:      # reasoning billed but left out of completion_tokens (Gemini)
        reas = max(reas, tot - tin - tout)
        tout = tot - tin
    return Usage(tin, tout, min(cr, tin), min(cw, tin), min(reas, tout))


def load_prices(path: str | Path | None = None) -> dict:
    p = Path(path) if path else PRICES
    d = json.loads(p.read_text(encoding="utf-8"))
    if not d.get("price_date") or not isinstance(d.get("models"), dict):
        raise ValueError(f"{p}: needs price_date and models")
    d["_path"] = str(p)
    return d


def price_for(model: str | None, prices: dict) -> dict | None:
    """Exact model id, or the id without an 'openrouter/' prefix. No fuzzy matching: a wrong price is worse than none."""
    if not model:
        return None
    m = prices["models"]
    return m.get(model) or (m.get(model[len("openrouter/"):]) if model.startswith("openrouter/") else None)


def cost_usd(usage: Usage, price: dict) -> float:
    """Dollars for one call. Cached input at its own rate (input rate if none); reasoning is billed as output."""
    inp = price["input"]
    cr = price.get("cache_read")
    cw = price.get("cache_write")
    uncached = max(0, usage.input_tokens - usage.cache_read_input_tokens - usage.cache_creation_input_tokens)
    return (uncached * inp
            + usage.cache_read_input_tokens * (inp if cr is None else cr)
            + usage.cache_creation_input_tokens * (inp if cw is None else cw)
            + usage.output_tokens * price["output"]) / 1e6


def _per_m(x) -> float | None:
    return round(float(x) * 1e6, 6) if isinstance(x, (int, float)) else None


def from_litellm(table: dict, models: dict[str, str], price_date: str | None = None) -> dict:
    """Build a prices file from LiteLLM's price list. models maps our model id -> LiteLLM key."""
    out, missing = {}, []
    for ours, key in models.items():
        e = table.get(key)
        if not isinstance(e, dict) or not isinstance(e.get("input_cost_per_token"), (int, float)) \
                or not isinstance(e.get("output_cost_per_token"), (int, float)):
            missing.append(key)
            continue
        row = {"input": _per_m(e["input_cost_per_token"]), "output": _per_m(e["output_cost_per_token"]), "litellm_key": key}
        if _per_m(e.get("cache_read_input_token_cost")) is not None:
            row["cache_read"] = _per_m(e["cache_read_input_token_cost"])
        if _per_m(e.get("cache_creation_input_token_cost")):   # a 0.0 write price would hide input cost; use input rate
            row["cache_write"] = _per_m(e["cache_creation_input_token_cost"])
        out[ours] = row
    if missing:
        raise KeyError("not in the LiteLLM price list (or no token prices): " + ", ".join(missing))
    return {"price_date": price_date or time.strftime("%Y-%m-%d"), "unit": "USD per 1M tokens",
            "source": "LiteLLM model_prices_and_context_window.json (" + LITELLM_URL + ")", "models": out}


def read_litellm(src: str) -> dict:
    """A downloaded copy of LiteLLM's price list, or its URL (one free GET)."""
    if src.startswith("https://"):
        import urllib.request
        with urllib.request.urlopen(urllib.request.Request(src, headers={"User-Agent": "aqh"}), timeout=60) as r:
            return json.loads(r.read().decode())
    return json.loads(Path(src).read_text(encoding="utf-8"))
