"""Shared application logger, configured once on first import.

Reference: https://docs.python.org/3/library/logging.html#logging.basicConfig
"""

import logging
import sys
from pathlib import Path

from gist_api.config import load_config

# Same layout as gunicorn's own log lines, so the output looks uniform.
LOG_FORMAT = "%(asctime)s [%(process)d] [%(levelname)s] %(module)s: %(message)s"
DATE_FORMAT = "[%Y-%m-%d %H:%M:%S %z]"

config = load_config()
handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]

# Log to a file when LOG_FILE is set
if config["log_file"]:
    Path(config["log_file"]).parent.mkdir(parents=True, exist_ok=True)
    handlers.append(logging.FileHandler(config["log_file"], encoding="utf-8"))

logging.basicConfig(
    level=config["log_level"], format=LOG_FORMAT, datefmt=DATE_FORMAT, handlers=handlers
)
logger = logging.getLogger("gist_api")
