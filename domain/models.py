from __future__ import annotations
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
from .exceptions import InsufficientFunds
from .money import Money


class TxType(str, Enum):
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    TRANSFER = "transfer"
    POT_DEPOSIT = "pot_deposit"        # wallet -> savings pot
    POT_WITHDRAWAL = "pot_withdrawal"  # savings pot -> wallet


class TxStatus(str, Enum):
    COMPLETED = "completed"
    FAILED = "failed"


def new_id() -> str:
    return uuid.uuid4().hex


@dataclass
class User:
    name: str
    phone: str
    email: str
    password_hash: str
    salt: str
    id: str = field(default_factory=new_id)
    failed_attempts: int = 0
    locked_until: Optional[str] = None  # ISO timestamp

    def to_dict(self) -> dict: return dict(self.__dict__)

    @classmethod
    def from_dict(cls, d: dict) -> "User": return cls(**d)


@dataclass
class Wallet:
    """Aggregate that protects its own invariant: balance never negative."""
    user_id: str
    balance: Money = Money(0)

    def deposit(self, amount: Money) -> None:
        self.balance = self.balance + amount

    def withdraw(self, amount: Money) -> None:
        if amount > self.balance:
            raise InsufficientFunds(f"Insufficient funds. Balance: {self.balance}")
        self.balance = self.balance - amount

    def to_dict(self) -> dict:
        return {"user_id": self.user_id, "balance": self.balance.minor}

    @classmethod
    def from_dict(cls, d: dict) -> "Wallet":
        return cls(d["user_id"], Money(d["balance"]))


@dataclass(frozen=True)
class Transaction:
    """Immutable ledger entry."""
    type: TxType
    status: TxStatus
    amount: Money
    created_at: str
    from_user: Optional[str] = None
    to_user: Optional[str] = None
    fee: Money = Money(0)
    id: str = field(default_factory=new_id)

    def to_dict(self) -> dict:
        return {"id": self.id, "type": self.type.value, "status": self.status.value,
                "amount": self.amount.minor, "fee": self.fee.minor,
                "from_user": self.from_user, "to_user": self.to_user,
                "created_at": self.created_at}

    @classmethod
    def from_dict(cls, d: dict) -> "Transaction":
        return cls(TxType(d["type"]), TxStatus(d["status"]), Money(d["amount"]),
                   d["created_at"], d["from_user"], d["to_user"], Money(d["fee"]), d["id"])

    def effect_on(self, user_id: str) -> Money:
        """Signed effect of this entry on a user's balance (completed only)."""
        if self.status is not TxStatus.COMPLETED:
            return Money(0)
        if self.type is TxType.DEPOSIT and self.to_user == user_id:
            return self.amount
        if self.type is TxType.WITHDRAWAL and self.from_user == user_id:
            return Money(-self.amount.minor)
        if self.type is TxType.POT_DEPOSIT and self.from_user == user_id:
            return Money(-self.amount.minor)
        if self.type is TxType.POT_WITHDRAWAL and self.to_user == user_id:
            return self.amount
        if self.type is TxType.TRANSFER:
            if self.from_user == user_id:
                return Money(-(self.amount.minor + self.fee.minor))
            if self.to_user == user_id:
                return self.amount
        return Money(0)


@dataclass
class Pot:
    """A savings goal ("jar"). Money inside is set aside from the spendable balance."""
    user_id: str
    name: str
    target: Money
    saved: Money = Money(0)
    id: str = field(default_factory=new_id)

    @property
    def progress(self) -> float:
        return min(1.0, self.saved.minor / self.target.minor) if self.target.minor else 0.0

    @property
    def reached(self) -> bool:
        return self.saved >= self.target

    def bar(self, width: int = 20) -> str:
        filled = int(self.progress * width)
        return "[" + "#" * filled + "-" * (width - filled) + f"] {self.progress:.0%}"

    def to_dict(self) -> dict:
        return {"id": self.id, "user_id": self.user_id, "name": self.name,
                "target": self.target.minor, "saved": self.saved.minor}

    @classmethod
    def from_dict(cls, d: dict) -> "Pot":
        return cls(d["user_id"], d["name"], Money(d["target"]), Money(d["saved"]), d["id"])
