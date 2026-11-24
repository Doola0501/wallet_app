from datetime import datetime, timezone
from typing import List, Optional
from domain.exceptions import (DailyLimitExceeded, InsufficientFunds, SelfTransfer,
                               UserNotFound, WalletError)
from domain.money import Money, ZERO
from domain.models import Transaction, TxStatus, TxType, new_id
from .fees import FeePolicy, PercentFee
from . import validators as v


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class WalletService:
    """Use cases. Orchestrates; business rules on balances live in Wallet."""

    def __init__(self, users, wallets, transactions, uow,
                 fee_policy: Optional[FeePolicy] = None,
                 daily_limit: Money = Money(10_000_00), clock=utcnow):
        self.users, self.wallets, self.transactions, self.uow = users, wallets, transactions, uow
        self.fee_policy = fee_policy or PercentFee()
        self.daily_limit, self.clock = daily_limit, clock

    # ---- queries
    def balance(self, user_id: str) -> Money:
        return self._wallet(user_id).balance

    def history(self, user_id: str) -> List[Transaction]:
        return sorted(self.transactions.for_user(user_id), key=lambda t: t.created_at, reverse=True)

    def reconcile(self, user_id: str) -> bool:
        """Balance must equal the sum of all completed ledger effects."""
        total = sum((t.effect_on(user_id).minor for t in self.transactions.for_user(user_id)), 0)
        return total == self._wallet(user_id).balance.minor

    # ---- commands
    def deposit(self, user_id: str, amount_text: str) -> Transaction:
        amount = v.parse_positive_amount(amount_text)
        wallet = self._wallet(user_id)
        wallet.deposit(amount)
        tx = self._record(TxType.DEPOSIT, TxStatus.COMPLETED, amount, to_user=user_id)
        self.uow.commit()
        return tx

    def withdraw(self, user_id: str, amount_text: str) -> Transaction:
        amount = v.parse_positive_amount(amount_text)
        wallet = self._wallet(user_id)
        try:
            self._check_daily_limit(user_id, amount)
            wallet.withdraw(amount)
        except (InsufficientFunds, DailyLimitExceeded):
            self._record(TxType.WITHDRAWAL, TxStatus.FAILED, amount, from_user=user_id)
            self.uow.commit()
            raise
        tx = self._record(TxType.WITHDRAWAL, TxStatus.COMPLETED, amount, from_user=user_id)
        self.uow.commit()
        return tx

    def transfer(self, sender_id: str, recipient_phone: str, amount_text: str,
                 request_id: Optional[str] = None) -> Transaction:
        if request_id:                                    # idempotency: same request twice = once
            existing = self.transactions.get(request_id)
            if existing:
                return existing
        amount = v.parse_positive_amount(amount_text)
        recipient = self.users.by_phone(v.validate_phone(recipient_phone))
        if recipient is None:
            raise UserNotFound("No user with that phone number")
        if recipient.id == sender_id:
            raise SelfTransfer("You cannot transfer money to yourself")
        src, dst = self._wallet(sender_id), self._wallet(recipient.id)
        fee = self.fee_policy.fee_for(amount)
        try:
            self._check_daily_limit(sender_id, amount + fee)
            if amount + fee > src.balance:
                raise InsufficientFunds(f"Insufficient funds (amount + fee {amount + fee}). "
                                        f"Balance: {src.balance}")
        except WalletError as e:
            self._record(TxType.TRANSFER, TxStatus.FAILED, amount, sender_id, recipient.id,
                         fee, request_id)
            self.uow.commit()
            raise
        # All checks passed: both mutations below cannot fail, then one atomic commit.
        src.withdraw(amount + fee)
        dst.deposit(amount)
        tx = self._record(TxType.TRANSFER, TxStatus.COMPLETED, amount, sender_id,
                          recipient.id, fee, request_id)
        self.uow.commit()
        return tx

    # ---- helpers
    def _wallet(self, user_id: str):
        wallet = self.wallets.get(user_id)
        if wallet is None:
            raise UserNotFound("Wallet not found")
        return wallet

    def _record(self, type_, status, amount, from_user=None, to_user=None,
                fee=ZERO, tx_id=None) -> Transaction:
        tx = Transaction(type_, status, amount, self.clock().isoformat(),
                         from_user, to_user, fee, tx_id or new_id())
        self.transactions.add(tx)
        return tx

    def _check_daily_limit(self, user_id: str, outgoing: Money) -> None:
        day = self.clock().date().isoformat()
        spent = sum((-t.effect_on(user_id).minor for t in self.transactions.for_user(user_id)
                     if t.created_at.startswith(day) and t.type in (TxType.WITHDRAWAL, TxType.TRANSFER)
                     and t.effect_on(user_id).minor < 0), 0)
        if spent + outgoing.minor > self.daily_limit.minor:
            raise DailyLimitExceeded(f"Daily outgoing limit of {self.daily_limit} exceeded")
