# Payment Schedule & Installment Engine

> Brief §4: *"This is the heart of the Builders vertical and must match the
> attached samples exactly."*

The engine lives in `backend/apps/reps/reps/core/` and is pure Python (no Frappe
dependency). It is exercised by 79 unit tests.

## Modules

| Module | Responsibility |
| --- | --- |
| `money.py` | exact integer-minor-unit `Money`, currency-aware arithmetic, exact `allocate()`, reference formatting |
| `dates.py` | month-stepping due dates with short-month clamping |
| `payment_schedule.py` | `PaymentPlan` → reconciled `PaymentSchedule`; statuses; Statement totals; `reschedule()` |
| `collection.py` | `apply_payment()` allocation across lines |
| `notices.py` | overdue → Demand/Reminder/Final/cancellation ladder |

## The plan builder (§4.1)

A `PaymentPlan` describes a booking's money structure:

- **Booking money** — one-off, due on the sell date.
- **N periodic installments** — monthly / quarterly / half-yearly, on a fixed
  due day, from a start date.
- **Optional milestones** — labelled lump sums on specific dates.
- **Possession payment** — final lump on the possession date.
- **Discount** handling — `net = standard_price − discount`.

The per-installment amount can be **given explicitly** or **derived** so the
schedule reconciles. Either way the engine enforces the rule:

```
booking money + Σ installments + Σ milestones + possession  ==  net amount
```

If explicit amounts don't reconcile, `ReconciliationError` is raised. If derived,
`Money.allocate()` splits the remaining amount with the classic largest-remainder
method, so the parts always sum back exactly — no lost or invented paisa/fils.
The odd minor unit lands on the last installment by default (`remainder_to`).

## The worked reference example (booking `test-0001`)

1000 sqft commercial unit:

```
standard price        1,000,000.00
− discount              100,000.00
= net amount            900,000.00

booking money            20,000.00   (due on sell date)
29 × installment         30,000.00   = 870,000.00  (monthly, day 10)
possession               10,000.00   (due 10-Sep-2028)
                       ───────────
total                   900,000.00   ✓ reconciles to net
```

```python
from datetime import date
from reps.core.money import Money
from reps.core.payment_schedule import PaymentPlan, generate_schedule

plan = PaymentPlan(
    booking_date=date(2025, 1, 15),
    currency="PKR",
    standard_price=Money.of(1_000_000, "PKR"),
    discount=Money.of(100_000, "PKR"),
    booking_money=Money.of(20_000, "PKR"),
    installment_count=29,                 # amount derived → 30,000 each
    first_installment_date=date(2025, 2, 10),
    due_day=10,
    possession_amount=Money.of(10_000, "PKR"),
    possession_date=date(2028, 9, 10),
)

schedule = generate_schedule(plan)
assert schedule.total_due == Money.of(900_000, "PKR")   # reconciles
assert len(schedule.lines) == 31                        # booking + 29 + possession
```

## Each schedule line (§4.2)

Output columns map directly to the Payment Schedule and Statement-of-Account
samples:

| Field | Source |
| --- | --- |
| Payment / Installment Type | `type` (`Booking`, `Installment`, `Milestone`, `Possession`) |
| Due Date | `due_date` (rendered `10-Sep-2028`) |
| Due Amount | `due_amount` (rendered `30,000.00`) |
| Paid / Paid Date / Reference | tracked as payments are applied |
| Outstanding | `due_amount − paid_amount` |
| Status | `Pending` / `Partial` / `Paid` / `Overdue`, computed as-of a date |

`PaymentSchedule.totals(as_of)` yields the four Statement figures:
**Total Sale**, **Total Received**, **Total Due Till Date**, **Total Balance**.

## Collection & ledger linkage (§4.3)

`collection.apply_payment(schedule, payment)`:

- allocates oldest-due-first (or to a pinned line),
- supports **partial**, **advance**, and **multi-installment** allocation,
- returns the updated schedule **plus an allocation breakdown** — the glue layer
  posts one ERPNext Payment Entry to the GL and renders the "Transaction
  Successful" e-receipt from this breakdown,
- leaves any over-payment as `unallocated_credit` on the booking.

The input schedule is never mutated; a new schedule is returned so the glue can
diff and commit atomically.

## Rescheduling (§4.1)

`payment_schedule.reschedule(old, new_plan)` regenerates onto a new structure
while **carrying paid amounts forward** oldest-first, so the customer never loses
credit for money already received. This backs the approval-gated reschedule
workflow with full history.

## Notices (§6)

`notices.evaluate(schedule, as_of, config)` returns the single highest-severity
action due — escalating on the **most-overdue** line while reporting the
outstanding amount and sequence list across **all** overdue lines (so the notice
shows the full breakdown). Defaults follow the Pakistan T&C cadence
(15-day demand, 30-day reminder, 45-day final, 60-day cancellation-eligible),
and are fully configurable per tenant/country.
