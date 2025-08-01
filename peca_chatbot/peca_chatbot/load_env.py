from __future__ import annotations

import os
from pathlib import Path


def load_env() -> None:
    """Load variables from a ``.env`` file if present.

    The loader first checks the repository root two levels above this file and
    then the ``peca_chatbot`` directory itself. Variables that are already set
    in ``os.environ`` are not overwritten.
    """
    # Repository root: ``/path/to/repo``
    root_env = Path(__file__).resolve().parents[2] / ".env"
    # ``peca_chatbot`` package directory: ``/path/to/repo/peca_chatbot``
    package_env = Path(__file__).resolve().parent.parent / ".env"

    for env_path in (root_env, package_env):
        if not env_path.exists():
            continue
        with env_path.open() as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                os.environ.setdefault(key, value)
