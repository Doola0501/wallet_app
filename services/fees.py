from abc import ABC, abstractmethod
from decimal import Decimal
from domain.money import Money, ZERO


class FeePolicy(ABC):
    """Strategy: how a transfer fee is calculated."""
    @abstractmethod
    def fee_for(self, amount: Money) -> Money: ...


class NoFee(FeePolicy):
    def fee_for(self, amount): return ZERO


class PercentFee(FeePolicy):
    def __init__(self, rate: str = "0.005", minimum: str = "1", maximum: str = "15"):
        self.rate = Decimal(rate)
        self.minimum = Money.parse(minimum)
        self.maximum = Money.parse(maximum)

    def fee_for(self, amount):
        return min(max(amount.percent(self.rate), self.minimum), self.maximum)
