from __future__ import annotations
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from .exceptions import InvalidAmount

CURRENCY = "EGP"


@dataclass(frozen=True, order=True)
class Money:
    """Value object. Stores integer piastres, never floats."""
    minor: int = 0

    @classmethod
    def parse(cls, text: str) -> "Money":
        try:
            d = Decimal(str(text).strip().replace(",", ""))
        except InvalidOperation:
            raise InvalidAmount("Amount must be a number, e.g. 150 or 150.50")
        if not d.is_finite():
            raise InvalidAmount("Amount must be a number")
        if d != d.quantize(Decimal("0.01")):
            raise InvalidAmount("Amount can have at most 2 decimal places")
        return cls(int(d * 100))

    def __add__(self, o: "Money") -> "Money": return Money(self.minor + o.minor)
    def __sub__(self, o: "Money") -> "Money": return Money(self.minor - o.minor)

    def percent(self, rate: Decimal) -> "Money":
        return Money(int((Decimal(self.minor) * rate).quantize(Decimal("1"), ROUND_HALF_UP)))

    def is_positive(self) -> bool: return self.minor > 0

    def __str__(self) -> str:
        sign = "-" if self.minor < 0 else ""
        major, cents = divmod(abs(self.minor), 100)
        return f"{sign}{major:,}.{cents:02d} {CURRENCY}"


ZERO = Money(0)
