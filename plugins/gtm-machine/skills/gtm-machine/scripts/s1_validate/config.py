"""S1 Validate — configuration. All secrets from env, never hardcoded."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    anthropic_api_key: str = os.environ.get("ANTHROPIC_API_KEY", "")
    exa_api_key: str = os.environ.get("EXA_API_KEY", "")
    serpapi_api_key: str = os.environ.get("SERPAPI_API_KEY", "")
    firecrawl_api_key: str = os.environ.get("FIRECRAWL_API_KEY", "")

    synthesis_model: str = os.environ.get("S1_SYNTHESIS_MODEL", "claude-sonnet-5")
    extract_model: str = os.environ.get("S1_EXTRACT_MODEL", "claude-haiku-4-5-20251001")

    max_signals_per_idea: int = 24          # hard cap on gathered evidence items
    max_cost_usd_per_run: float = 10.0      # guardrail from architecture §1
    request_timeout_s: float = 30.0

    out_dir: str = os.environ.get("S1_OUT_DIR", "runs")


settings = Settings()

RUBRIC_VERSION = "v1.0-2026-07-27"
