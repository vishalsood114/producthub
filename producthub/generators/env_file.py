"""
Manages the .env file — reads, writes, and removes credential entries.
"""

import os
from pathlib import Path
from dotenv import load_dotenv, dotenv_values


def load_existing_env(base_dir: str | None = None) -> dict[str, str]:
    """Load existing .env file if present."""
    base = Path(base_dir) if base_dir else Path.cwd()
    env_path = base / ".env"

    if env_path.exists():
        load_dotenv(env_path)
        return dotenv_values(env_path)

    return {}


def save_env_vars(env_vars: dict[str, str], base_dir: str | None = None):
    """
    Save credentials to .env file.
    Merges with existing entries rather than overwriting.
    """
    base = Path(base_dir) if base_dir else Path.cwd()
    env_path = base / ".env"

    # Load existing
    existing = {}
    if env_path.exists():
        existing = dotenv_values(env_path)

    # Merge (new values override existing)
    existing.update(env_vars)

    # Write back
    lines = [
        "# ProductHub credentials — auto-generated, do NOT commit this file\n",
        "# Regenerate with: producthub connect\n\n",
    ]

    for key, value in sorted(existing.items()):
        if value:  # Only write non-empty values
            lines.append(f"{key}={value}\n")

    env_path.write_text("".join(lines))

    # Also load into current process
    for key, value in env_vars.items():
        if value:
            os.environ[key] = value


def remove_env_vars(var_names: list[str], base_dir: str | None = None):
    """Remove specific variables from .env file."""
    base = Path(base_dir) if base_dir else Path.cwd()
    env_path = base / ".env"

    if not env_path.exists():
        return

    existing = dotenv_values(env_path)
    for var in var_names:
        existing.pop(var, None)
        os.environ.pop(var, None)

    # Rewrite
    lines = [
        "# ProductHub credentials — auto-generated, do NOT commit this file\n",
        "# Regenerate with: producthub connect\n\n",
    ]

    for key, value in sorted(existing.items()):
        if value:
            lines.append(f"{key}={value}\n")

    env_path.write_text("".join(lines))
