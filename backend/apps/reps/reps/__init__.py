"""REPS — Real Estate Platform Suite (headless ERPNext custom app).

This package intentionally performs **no Frappe import at module load time** so
that the pure domain logic in :mod:`reps.core` can be unit-tested without a
running Frappe/ERPNext site. Frappe-dependent code lives under :mod:`reps.api`.
"""

__version__ = "0.1.0"
