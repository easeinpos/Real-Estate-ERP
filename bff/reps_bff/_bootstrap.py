"""Make the proven domain engine importable from the BFF.

The engine (``reps.core``) lives in the Frappe app at
``backend/apps/reps``. Rather than duplicate any money/installment logic in the
gateway, the BFF reuses it directly (ADR-0003: single source of truth). This
adds that app directory to ``sys.path`` exactly once, as early as possible.
"""

from __future__ import annotations

import pathlib
import sys

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
_ENGINE_DIR = _REPO_ROOT / "backend" / "apps" / "reps"

if _ENGINE_DIR.is_dir() and str(_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(_ENGINE_DIR))

REPO_ROOT = _REPO_ROOT
FRONTEND_DIR = _REPO_ROOT / "frontend"
