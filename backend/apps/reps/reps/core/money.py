"""Exact money handling for the Real-Estate ERP.

Financial values are represented as **integer minor units** (paisa for PKR,
fils for AED) so that arithmetic is always exact — there is no binary
floating-point representation error in any installment, allocation, or total.

A :class:`Money` instance is immutable and currency-aware: you cannot
accidentally add PKR to AED. Formatting follows the conventions shown in the
reference documents (e.g. ``1,000,000.00``) and is locale-overridable so the
same value can be rendered for ``en``, ``ur`` (Urdu) and ``ar`` (Arabic).

This module has **no dependency on Frappe** and is unit-testable on its own.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, Mapping, Sequence, Union

Number = Union[int, str, Decimal]


@dataclass(frozen=True)
class Currency:
    code: str
    symbol: str
    name: str
    decimals: int = 2


# The two markets the product must serve out-of-the-box (§2.3).
CURRENCIES: Mapping[str, Currency] = {
    "PKR": Currency(code="PKR", symbol="Rs", name="Pakistani Rupee", decimals=2),
    "AED": Currency(code="AED", symbol="AED", name="UAE Dirham", decimals=2),
}


class CurrencyMismatchError(ValueError):
    """Raised when two Money values of different currencies are combined."""


def get_currency(code: str) -> Currency:
    try:
        return CURRENCIES[code]
    except KeyError as exc:  # pragma: no cover - defensive
        raise ValueError(f"Unsupported currency: {code!r}") from exc


@dataclass(frozen=True, order=False)
class Money:
    """An exact monetary amount stored as integer minor units."""

    minor: int
    currency: str

    def __post_init__(self) -> None:
        if not isinstance(self.minor, int) or isinstance(self.minor, bool):
            raise TypeError("Money.minor must be an int (minor units)")
        # Validates the currency code eagerly so bad data fails fast.
        get_currency(self.currency)

    # ----- constructors ------------------------------------------------
    @classmethod
    def of(cls, amount: Number, currency: str) -> "Money":
        """Build Money from a *major-unit* amount (e.g. ``900000`` rupees).

        Accepts int/str/Decimal. ``float`` is intentionally rejected to avoid
        silently importing binary rounding error into financial data.
        """
        if isinstance(amount, float):
            raise TypeError(
                "Refusing to build Money from float; pass int, str or Decimal"
            )
        cur = get_currency(currency)
        scale = Decimal(10) ** cur.decimals
        value = (Decimal(amount) * scale).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        return cls(int(value), currency)

    @classmethod
    def zero(cls, currency: str) -> "Money":
        return cls(0, currency)

    # ----- helpers -----------------------------------------------------
    def _check(self, other: "Money") -> None:
        if self.currency != other.currency:
            raise CurrencyMismatchError(
                f"Cannot combine {self.currency} with {other.currency}"
            )

    @property
    def major(self) -> Decimal:
        """The value in major units as an exact Decimal."""
        cur = get_currency(self.currency)
        return Decimal(self.minor) / (Decimal(10) ** cur.decimals)

    @property
    def is_zero(self) -> bool:
        return self.minor == 0

    @property
    def is_positive(self) -> bool:
        return self.minor > 0

    # ----- arithmetic --------------------------------------------------
    def __add__(self, other: "Money") -> "Money":
        self._check(other)
        return Money(self.minor + other.minor, self.currency)

    def __sub__(self, other: "Money") -> "Money":
        self._check(other)
        return Money(self.minor - other.minor, self.currency)

    def __neg__(self) -> "Money":
        return Money(-self.minor, self.currency)

    def times(self, factor: int) -> "Money":
        """Multiply by an integer count (e.g. 29 installments)."""
        if not isinstance(factor, int) or isinstance(factor, bool):
            raise TypeError("Money.times expects an int factor")
        return Money(self.minor * factor, self.currency)

    # ----- comparisons -------------------------------------------------
    def __lt__(self, other: "Money") -> bool:
        self._check(other)
        return self.minor < other.minor

    def __le__(self, other: "Money") -> bool:
        self._check(other)
        return self.minor <= other.minor

    def __gt__(self, other: "Money") -> bool:
        self._check(other)
        return self.minor > other.minor

    def __ge__(self, other: "Money") -> bool:
        self._check(other)
        return self.minor >= other.minor

    # ----- allocation --------------------------------------------------
    def allocate(self, parts: Union[int, Sequence[int]]) -> list["Money"]:
        """Split this amount exactly with no lost or invented minor units.

        ``parts`` may be an integer N (split into N near-equal parts) or a
        sequence of integer weights (proportional split). The classic
        *largest-remainder* method is used so the returned amounts always sum
        back to the original to the last paisa/fils.
        """
        if isinstance(parts, int) and not isinstance(parts, bool):
            if parts <= 0:
                raise ValueError("Cannot allocate into a non-positive number of parts")
            weights = [1] * parts
        else:
            weights = list(parts)
            if not weights or any(w < 0 for w in weights):
                raise ValueError("Allocation weights must be non-empty and non-negative")
            if sum(weights) == 0:
                raise ValueError("Allocation weights must not all be zero")

        total_weight = sum(weights)
        base, remainder = divmod(self.minor, total_weight)
        # Distribute the base share, then hand out the remainder one minor unit
        # at a time to the parts with the largest fractional shortfall.
        shares = [base * w for w in weights]
        fractional = [
            ((self.minor * w) - shares[i] * total_weight, i)
            for i, w in enumerate(weights)
        ]
        fractional.sort(reverse=True)
        for k in range(remainder):
            shares[fractional[k][1]] += 1
        return [Money(s, self.currency) for s in shares]

    # ----- formatting --------------------------------------------------
    def format(
        self,
        *,
        with_symbol: bool = False,
        thousands: str = ",",
        decimal_point: str = ".",
    ) -> str:
        """Render like the reference docs, e.g. ``1,000,000.00``.

        Separators are overridable for locale rendering (``ur``/``ar``).
        """
        cur = get_currency(self.currency)
        negative = self.minor < 0
        digits = str(abs(self.minor)).rjust(cur.decimals + 1, "0")
        whole, frac = digits[: -cur.decimals], digits[-cur.decimals :]
        grouped = _group_thousands(whole, thousands)
        out = grouped if cur.decimals == 0 else f"{grouped}{decimal_point}{frac}"
        if negative:
            out = f"-{out}"
        if with_symbol:
            out = f"{cur.symbol} {out}"
        return out

    def __str__(self) -> str:
        return f"{self.format()} {self.currency}"


def _group_thousands(whole: str, sep: str) -> str:
    out = []
    for i, ch in enumerate(reversed(whole)):
        if i and i % 3 == 0:
            out.append(sep)
        out.append(ch)
    return "".join(reversed(out))


def total(amounts: Iterable[Money], currency: str) -> Money:
    """Sum an iterable of Money, defaulting to zero in ``currency`` if empty."""
    acc = Money.zero(currency)
    for amt in amounts:
        acc = acc + amt
    return acc
