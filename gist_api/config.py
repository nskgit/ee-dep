"""Application configuration resolved from environment variables."""

import os
from typing import Any


def load_config() -> dict[str, Any]:
    """Build and return the configuration dict from environment variables."""
    return {
        "github_api_url": os.getenv("GITHUB_API_URL", "https://api.github.com"),
        # Stripped: a stray space or newline would make the Authorization header invalid.
        "github_token": os.getenv("GITHUB_TOKEN", "").strip(),
        "request_timeout": 5.0,  # Seconds to wait for one GitHub reply.
        "max_retries": 3,  # Retries after the first attempt.
        "retry_delay": 2.0,  # Seconds between retries.
        "per_page": _int_env("GISTS_PER_PAGE", 100),  # GitHub allows at most 100.
        "log_level": os.getenv("LOG_LEVEL", "INFO").upper(),
        "log_file": os.getenv("LOG_FILE", "logs/gist_api.log"),
    }


def _int_env(name: str, default: int) -> int:
    """Read an integer env var, returning the default if missing or invalid."""
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default
