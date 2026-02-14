"""
File-based prompt cache — avoids re-running identical Codex calls.

Cache keys are derived from the SHA-256 of the full prompt text.
Cached responses are stored as plain UTF-8 text files under
``<cache_dir>/<hash>.txt``.
"""

from __future__ import annotations

import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)


class PromptCache:
    """Simple file-system cache for Codex prompt responses."""

    def __init__(self, cache_dir: str) -> None:
        self._dir = os.path.abspath(cache_dir)
        os.makedirs(self._dir, exist_ok=True)
        logger.debug("PromptCache initialised at %s", self._dir)

    def _path(self, prompt_hash: str) -> str:
        return os.path.join(self._dir, f"{prompt_hash}.txt")

    def get(self, prompt_hash: str) -> Optional[str]:
        """Return cached output for *prompt_hash*, or ``None``."""
        path = self._path(prompt_hash)
        if os.path.isfile(path):
            logger.info("cache HIT  %s", prompt_hash)
            with open(path, encoding="utf-8") as f:
                return f.read()
        logger.debug("cache MISS %s", prompt_hash)
        return None

    def put(self, prompt_hash: str, content: str) -> None:
        """Store *content* under *prompt_hash*."""
        path = self._path(prompt_hash)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        logger.debug("cache STORE %s (%d chars)", prompt_hash, len(content))

    def clear(self) -> int:
        """Remove all cached entries. Returns count of deleted files."""
        count = 0
        for name in os.listdir(self._dir):
            fp = os.path.join(self._dir, name)
            if os.path.isfile(fp) and name.endswith(".txt"):
                os.remove(fp)
                count += 1
        logger.info("cache CLEARED %d entries", count)
        return count
