"""REPS BFF — the typed API gateway between the custom frontend and ERPNext.

Importing this package wires the engine path (``_bootstrap``) before anything
under :mod:`reps.core` is imported.
"""

from . import _bootstrap  # noqa: F401  — must run first

__version__ = "0.1.0"
