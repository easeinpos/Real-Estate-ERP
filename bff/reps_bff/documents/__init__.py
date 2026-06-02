"""Tenant-branded, localized document generation (brief §8).

Renders print-ready HTML (Payment Schedule, Booking Form office/client copies,
Statement of Account, e-Receipt). The HTML paginates via CSS ``@page`` and is
the same markup a production deployment pipes through headless Chromium /
WeasyPrint to emit binary PDF; the UI previews it inline and "Download" uses the
browser's print-to-PDF.
"""

from .render import DOCUMENT_TYPES, render_document

__all__ = ["render_document", "DOCUMENT_TYPES"]
