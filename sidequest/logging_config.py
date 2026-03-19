"""Centralized logging configuration for SideQuest."""

import logging
from pathlib import Path

LOG_FORMAT = "%(asctime)s [%(name)s] %(levelname)s %(message)s"


def setup_logging(testing: bool = False) -> logging.Logger:
    """Configure the sidequest root logger. Idempotent — safe to call multiple times.

    Args:
        testing: When True, skip FileHandler attachment so tests don't
                 pollute production log files.

    Returns:
        The configured ``sidequest`` root logger.
    """
    sq = logging.getLogger(__package__)
    sq.setLevel(logging.DEBUG)

    if not testing:
        # Only add a FileHandler if one isn't already present
        if not any(isinstance(h, logging.FileHandler) for h in sq.handlers):
            log_dir = Path.home() / ".sidequest" / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(log_dir / "discord.log")
            file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
            file_handler.setLevel(logging.WARNING)
            sq.addHandler(file_handler)

    return sq
