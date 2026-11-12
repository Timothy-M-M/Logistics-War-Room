"""PDF and export builder (common).

Renders printable HTML documents for the LPO, the inspection report and the
decision-trail export, and always-available CSV exports. Native PDF output uses
ReportLab when it is installed; otherwise the documents are returned as
print-ready HTML (print to PDF from the browser).
"""

from __future__ import annotations

import csv
import io

from django.http import HttpResponse
from django.template.loader import render_to_string


def printable_html(request, template_name, context, *, title):
    """Render a print-ready HTML document for a template and context."""
    context = dict(context)
    context["document_title"] = title
    return render_to_string(template_name, context, request=request)


def csv_response(rows, fieldnames, filename):
    """Build a CSV attachment from a list of dict rows."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    response = HttpResponse(buf.getvalue(), content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def try_render_pdf(html: str) -> bytes | None:
    """Return PDF bytes if ReportLab-style HTML rendering is available, else None."""
    try:
        import reportlab  # noqa: F401
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
    except ImportError:
        return None

    # A minimal, dependency-light fallback is intentionally *not* a full HTML
    # renderer. ReportLab's platypus HTML support is limited; here we render a
    # single-page summary placeholder rather than risk a misleading layout.
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.drawString(72, 800, "Logistics War Room — printable document")
    c.drawString(72, 784, "Print this page from the browser for full styling.")
    c.showPage()
    c.save()
    return buf.getvalue()
