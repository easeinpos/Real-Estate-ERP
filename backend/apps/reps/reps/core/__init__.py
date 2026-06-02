"""Pure, framework-independent domain logic for the Real-Estate ERP.

Nothing in this sub-package imports Frappe. It is the single source of truth
for money handling, localization, the installment engine, collection
allocation and the notice ladder, and is exercised by the test suite directly.
"""

from .collection import (
    Allocation,
    AllocationResult,
    Payment,
    PaymentMode,
    apply_payment,
)
from .dates import add_months, format_human, schedule_dates
from .localization import (
    format_cnic,
    format_emirates_id,
    is_valid_cnic,
    is_valid_emirates_id,
    is_valid_trn,
    normalize_msisdn,
)
from .money import CURRENCIES, CurrencyMismatchError, Money, total
from .notices import NoticeConfig, NoticeLevel, NoticeOutcome, evaluate
from .payment_schedule import (
    Frequency,
    LineStatus,
    LineType,
    Milestone,
    PaymentPlan,
    PaymentSchedule,
    ReconciliationError,
    ScheduleLine,
    StatementTotals,
    generate_schedule,
    reschedule,
)

__all__ = [
    "Money",
    "CURRENCIES",
    "CurrencyMismatchError",
    "total",
    "add_months",
    "schedule_dates",
    "format_human",
    "is_valid_cnic",
    "format_cnic",
    "is_valid_emirates_id",
    "format_emirates_id",
    "is_valid_trn",
    "normalize_msisdn",
    "PaymentPlan",
    "PaymentSchedule",
    "ScheduleLine",
    "StatementTotals",
    "Milestone",
    "Frequency",
    "LineType",
    "LineStatus",
    "ReconciliationError",
    "generate_schedule",
    "reschedule",
    "Payment",
    "PaymentMode",
    "Allocation",
    "AllocationResult",
    "apply_payment",
    "NoticeConfig",
    "NoticeLevel",
    "NoticeOutcome",
    "evaluate",
]
