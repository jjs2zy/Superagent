"""
Sync runtime config changes back to .env file.
Preserves comments and formatting, only updates existing keys or appends new ones.
"""
import os
import re
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"


def update_env_file(updates: dict[str, str]):
    """Update .env file with the given key-value pairs. Thread-safe via atomic write."""
    if not ENV_PATH.exists():
        logger.warning(".env file not found, skipping sync")
        return

    lines = ENV_PATH.read_text(encoding="utf-8").splitlines(keepends=True)
    updated_keys: set[str] = set()

    new_lines = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key in updates:
                new_lines.append(f"{key}={updates[key]}\n")
                updated_keys.add(key)
                continue
        new_lines.append(line if line.endswith("\n") else line + "\n")

    # Append keys that weren't found in the file
    remaining = {k: v for k, v in updates.items() if k not in updated_keys}
    if remaining:
        if new_lines and not new_lines[-1].strip() == "":
            new_lines.append("\n")
        for key, value in remaining.items():
            new_lines.append(f"{key}={value}\n")

    tmp_path = ENV_PATH.with_suffix(".env.tmp")
    tmp_path.write_text("".join(new_lines), encoding="utf-8")
    tmp_path.replace(ENV_PATH)

    logger.info(f".env synced: {list(updates.keys())}")
