"""HTML document templates — branded, localized (en/ur/ar) and RTL-aware.

Templates are intentionally string-based and dependency-free. User-supplied
values are HTML-escaped. Layout mirrors the reference samples: a branded header
lockup, applicant + unit blocks, a pricing summary, the full installment/ledger
table, totals, signature blocks, bank details, and (for the booking form) the
Terms & Conditions.
"""

from __future__ import annotations

from html import escape

RTL_LANGS = {"ur", "ar"}

# Minimal label catalogue; extend per locale as templates grow.
_LABELS = {
    "en": {
        "payment_schedule": "Payment Schedule",
        "booking_form": "Booking Form",
        "statement": "Statement of Account",
        "receipt": "Payment Receipt",
        "applicant": "Applicant",
        "unit": "Unit Details",
        "reservation_no": "Reservation No",
        "mobile": "Mobile",
        "cnic": "CNIC",
        "address": "Address",
        "unit_no": "Unit No",
        "floor": "Floor",
        "category": "Category",
        "size": "Size",
        "standard_price": "Standard Price",
        "discount": "Discount",
        "net_amount": "Total Net Amount",
        "payment": "Payment",
        "type": "Type",
        "due_date": "Due Date",
        "due_amount": "Due Amount",
        "paid": "Paid",
        "outstanding": "Outstanding",
        "status": "Status",
        "total_sale": "Total Sale",
        "total_received": "Total Received",
        "total_due": "Total Due Till Date",
        "total_balance": "Total Balance",
        "office_copy": "OFFICE COPY",
        "client_copy": "CLIENT COPY",
        "banks": "Company Bank Accounts",
        "print": "Print / Download PDF",
        "terms": "Terms & Conditions",
        "transaction_successful": "Transaction Successful",
    },
    "ur": {
        "payment_schedule": "ادائیگی شیڈول",
        "statement": "اکاؤنٹ اسٹیٹمنٹ",
        "applicant": "درخواست گزار",
        "net_amount": "کل خالص رقم",
        "due_date": "مقررہ تاریخ",
        "due_amount": "واجب الادا رقم",
        "print": "پرنٹ کریں",
        "transaction_successful": "کامیاب لین دین",
    },
    "ar": {
        "payment_schedule": "جدول الدفع",
        "statement": "كشف الحساب",
        "applicant": "مقدم الطلب",
        "net_amount": "إجمالي المبلغ الصافي",
        "due_date": "تاريخ الاستحقاق",
        "due_amount": "المبلغ المستحق",
        "print": "طباعة",
        "transaction_successful": "تمت المعاملة بنجاح",
    },
}


def label(lang: str, key: str) -> str:
    return _LABELS.get(lang, {}).get(key) or _LABELS["en"].get(key, key)


def _e(value) -> str:
    return escape(str(value if value is not None else ""))


def _page(title: str, body: str, lang: str, tenant, accent: str) -> str:
    direction = "rtl" if lang in RTL_LANGS else "ltr"
    lockup = _e(tenant.branding.lockup)
    company = _e(tenant.branding.company_name)
    return f"""<!doctype html>
<html lang="{_e(lang)}" dir="{direction}">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{_e(title)}</title>
<style>
  :root {{ --accent: {accent}; }}
  @page {{ size: A4; margin: 14mm; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: 'Segoe UI', Tahoma, Arial, sans-serif; color:#1f2937; margin:0; padding:24px; }}
  .doc {{ max-width: 820px; margin: 0 auto; }}
  .head {{ display:flex; justify-content:space-between; align-items:flex-start;
           border-bottom:3px solid var(--accent); padding-bottom:12px; margin-bottom:18px; }}
  .lockup {{ font-weight:800; font-size:20px; color:var(--accent); letter-spacing:.5px; }}
  .company {{ font-size:12px; color:#6b7280; margin-top:2px; }}
  .title {{ text-align:end; }}
  .title h1 {{ font-size:20px; margin:0; color:#111827; }}
  .badge {{ display:inline-block; background:var(--accent); color:#fff; font-size:11px;
            font-weight:700; padding:3px 10px; border-radius:4px; margin-top:6px; }}
  .grid {{ display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-bottom:16px; }}
  .card {{ border:1px solid #e5e7eb; border-radius:8px; padding:12px; }}
  .card h3 {{ margin:0 0 8px; font-size:12px; text-transform:uppercase; color:var(--accent); }}
  .row {{ display:flex; justify-content:space-between; font-size:13px; padding:2px 0; }}
  .row span:first-child {{ color:#6b7280; }}
  table {{ width:100%; border-collapse:collapse; font-size:12.5px; margin-top:8px; }}
  th {{ background:var(--accent); color:#fff; text-align:start; padding:7px 9px; font-weight:600; }}
  td {{ padding:6px 9px; border-bottom:1px solid #eef2f7; }}
  tr:nth-child(even) td {{ background:#f9fafb; }}
  .num {{ text-align:end; font-variant-numeric: tabular-nums; }}
  .totals {{ margin-top:14px; margin-inline-start:auto; width:320px; }}
  .totals .row {{ font-size:13.5px; }}
  .totals .grand {{ font-weight:800; color:var(--accent); border-top:2px solid var(--accent); padding-top:6px; }}
  .signs {{ display:flex; justify-content:space-between; margin-top:46px; gap:24px; }}
  .sign {{ flex:1; text-align:center; border-top:1px solid #9ca3af; padding-top:6px; font-size:12px; color:#374151; }}
  .terms {{ margin-top:20px; font-size:11px; color:#374151; }}
  .terms li {{ margin-bottom:4px; }}
  .pill {{ font-size:11px; padding:1px 7px; border-radius:999px; }}
  .Pending {{ background:#fef3c7; }} .Partial {{ background:#dbeafe; }}
  .Paid {{ background:#dcfce7; }} .Overdue {{ background:#fee2e2; }}
  .toolbar {{ text-align:center; margin-bottom:16px; }}
  .toolbar button {{ background:var(--accent); color:#fff; border:0; padding:9px 18px;
                     border-radius:6px; font-size:13px; cursor:pointer; }}
  @media print {{ .toolbar {{ display:none; }} body {{ padding:0; }} }}
</style>
</head>
<body>
<div class="toolbar"><button onclick="window.print()">{_e(label(lang,'print'))}</button></div>
<div class="doc">
  <div class="head">
    <div><div class="lockup">{lockup}</div><div class="company">{company}</div></div>
    <div class="title">{body['title_block']}</div>
  </div>
  {body['content']}
</div>
</body></html>"""


def _kv(rows: list[tuple[str, str]]) -> str:
    return "".join(f'<div class="row"><span>{_e(k)}</span><span>{_e(v)}</span></div>' for k, v in rows)


def _applicant_unit(lang: str, header: dict) -> str:
    c, u, p = header["customer"], header["unit"], header["project"]
    applicant = _kv([
        (label(lang, "applicant"), c["name"]),
        (label(lang, "reservation_no"), header["booking_no"]),
        (label(lang, "mobile"), c["mobile"]),
        (label(lang, "cnic"), c["cnic"]),
        (label(lang, "address"), c["address"]),
    ])
    unit = _kv([
        (label(lang, "unit_no"), u["unit_no"]),
        (label(lang, "floor"), u["floor"]),
        (label(lang, "category"), u["category"]),
        (label(lang, "size"), f"{u['size']} {u['size_unit']}"),
        ("Project", p["name"]),
    ])
    return (
        f'<div class="grid"><div class="card"><h3>{_e(label(lang,"applicant"))}</h3>{applicant}</div>'
        f'<div class="card"><h3>{_e(label(lang,"unit"))}</h3>{unit}</div></div>'
    )


def _pricing(lang: str, header: dict) -> str:
    return (
        '<div class="card" style="margin-bottom:14px">'
        + _kv([
            (label(lang, "standard_price"), header["standard_price"]),
            (label(lang, "discount"), header["discount"]),
        ])
        + f'<div class="row grand" style="font-weight:800"><span>{_e(label(lang,"net_amount"))}'
        f'</span><span>{_e(header["net_amount"])}</span></div>'
        + "</div>"
    )


def _schedule_table(lang: str, sched: dict, ledger: bool) -> str:
    head = (
        f"<th>#</th><th>{_e(label(lang,'payment'))}</th><th>{_e(label(lang,'type'))}</th>"
        f"<th>{_e(label(lang,'due_date'))}</th><th class='num'>{_e(label(lang,'due_amount'))}</th>"
    )
    if ledger:
        head += (
            f"<th class='num'>{_e(label(lang,'paid'))}</th>"
            f"<th class='num'>{_e(label(lang,'outstanding'))}</th>"
            f"<th>{_e(label(lang,'status'))}</th>"
        )
    rows = []
    for ln in sched["lines"]:
        cells = (
            f"<td>{ln['sequence']}</td><td>{_e(ln['label'])}</td><td>{_e(ln['type'])}</td>"
            f"<td>{_e(ln['due_date_human'])}</td><td class='num'>{_e(ln['due_amount'])}</td>"
        )
        if ledger:
            cells += (
                f"<td class='num'>{_e(ln['paid_amount'])}</td>"
                f"<td class='num'>{_e(ln['outstanding'])}</td>"
                f"<td><span class='pill {ln['status']}'>{_e(ln['status'])}</span></td>"
            )
        rows.append(f"<tr>{cells}</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table>"


def _signatures(lang: str, names: list[str]) -> str:
    cells = "".join(f'<div class="sign">{_e(n)}</div>' for n in names)
    return f'<div class="signs">{cells}</div>'


def _banks(lang: str, tenant) -> str:
    if not tenant.branding.banks:
        return ""
    rows = "".join(
        f"<tr><td>{_e(b.name)}</td><td>{_e(b.account_title)}</td><td>{_e(b.iban)}</td></tr>"
        for b in tenant.branding.banks
    )
    return (
        f'<h3 style="margin-top:18px;color:var(--accent);font-size:12px;text-transform:uppercase">'
        f'{_e(label(lang,"banks"))}</h3>'
        f"<table><thead><tr><th>Bank</th><th>Title</th><th>IBAN</th></tr></thead><tbody>{rows}</tbody></table>"
    )


# --------------------------------------------------------------------------
# Document builders
# --------------------------------------------------------------------------
def payment_schedule(tenant, header, sched, lang) -> str:
    accent = tenant.branding.primary_color
    title = f'<h1>{_e(label(lang,"payment_schedule"))}</h1>'
    content = (
        _applicant_unit(lang, header)
        + _pricing(lang, header)
        + _schedule_table(lang, sched, ledger=False)
        + _signatures(lang, ["Applicant", "Applicant 2", "Company Representative"])
    )
    return _page(label(lang, "payment_schedule"), {"title_block": title, "content": content}, lang, tenant, accent)


def statement(tenant, header, sched, lang) -> str:
    accent = tenant.branding.primary_color
    t = sched["totals"]
    title = (
        f'<h1>{_e(label(lang,"statement"))}</h1>'
        f'<span class="badge">{_e(header["status"])}</span>'
    )
    totals = (
        '<div class="totals card">'
        + _kv([
            (label(lang, "total_sale"), t["total_sale"]),
            (label(lang, "total_received"), t["total_received"]),
            (label(lang, "total_due"), t["total_due_till_date"]),
        ])
        + f'<div class="row grand"><span>{_e(label(lang,"total_balance"))}</span>'
        f'<span>{_e(t["total_balance"])}</span></div></div>'
    )
    content = (
        _applicant_unit(lang, header)
        + _schedule_table(lang, sched, ledger=True)
        + totals
        + _banks(lang, tenant)
    )
    return _page(label(lang, "statement"), {"title_block": title, "content": content}, lang, tenant, accent)


def booking_form(tenant, header, sched, lang, copy: str) -> str:
    accent = tenant.branding.primary_color
    copy_label = label(lang, "office_copy") if copy == "OFFICE" else label(lang, "client_copy")
    title = f'<h1>{_e(label(lang,"booking_form"))}</h1><span class="badge">{_e(copy_label)}</span>'
    content = (
        _applicant_unit(lang, header)
        + _pricing(lang, header)
        + _schedule_table(lang, sched, ledger=False)
        + _signatures(lang, ["Nominee", "Executive Sale Officer", "Applicant"])
        + _terms(lang, tenant)
    )
    return _page(f"{label(lang,'booking_form')} — {copy_label}",
                 {"title_block": title, "content": content}, lang, tenant, accent)


def receipt(tenant, header, payment, lang) -> str:
    accent = tenant.branding.primary_color
    title = f'<h1>{_e(label(lang,"receipt"))}</h1>'
    if payment is None:
        content = "<div class='card'>No payments recorded yet.</div>"
    else:
        from ..backend.base import Tenant  # noqa: F401 (type hint only)
        cur = header["currency"]
        amount_minor = payment["amount_minor"]
        whole, frac = divmod(abs(amount_minor), 100)
        amount = f"{whole:,}.{frac:02d} {cur}"
        content = (
            f'<div class="badge" style="font-size:13px">✔ {_e(label(lang,"transaction_successful"))}</div>'
            '<div class="card" style="margin-top:14px">'
            + _kv([
                (label(lang, "applicant"), header["customer"]["name"]),
                (label(lang, "reservation_no"), header["booking_no"]),
                ("Amount", amount),
                ("Mode", payment["mode"]),
                ("Reference", payment.get("reference") or "—"),
                ("Date", payment["received_on"]),
                ("Payment Entry", payment.get("gl_ref") or "—"),
            ])
            + "</div>"
            + _signatures(lang, ["Received By", "Authorized Signature"])
        )
    return _page(label(lang, "receipt"), {"title_block": title, "content": content}, lang, tenant, accent)


def _terms(lang: str, tenant) -> str:
    company = _e(tenant.branding.company_name)
    items = [
        f"Registration & application charges are non-refundable.",
        f"Allotment is subject to {company} by-laws and the relevant Building Control Authority approvals.",
        "Installments must be paid by the due dates; delayed payments may attract surcharge.",
        "On default, a 15-day demand notice, 30-day reminder and a final notice precede cancellation.",
        "On cancellation, a service charge of 15–20% of the paid amount is deducted before refund.",
        "Transfer of the unit is permitted on payment of a 5% transfer fee and management approval.",
        "The company is not liable for delays caused by force majeure events beyond its control.",
    ]
    lis = "".join(f"<li>{_e(i)}</li>" for i in items)
    return (
        f'<div class="terms"><h3 style="color:var(--accent);font-size:12px;text-transform:uppercase">'
        f'{_e(label(lang,"terms"))}</h3><ol>{lis}</ol>'
        '<p style="margin-top:10px">I/We have read and agreed to the above Terms &amp; Conditions and Declaration.</p>'
        f"{_signatures(lang, ['Applicant Signature', 'Date'])}</div>"
    )
