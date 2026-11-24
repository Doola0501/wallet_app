from datetime import datetime, timezone
from typing import List
from domain.exceptions import InsufficientFunds, PotError, ValidationError
from domain.models import Pot, Transaction, TxStatus, TxType
from . import validators as v


class PotService:
    """Savings pots. Moving money in/out is recorded in the same ledger,
    so reconcile() keeps working and one commit keeps it atomic."""

    def __init__(self, wallets, transactions, pots, uow, clock=lambda: datetime.now(timezone.utc)):
        self.wallets, self.transactions, self.pots, self.uow, self.clock = \
            wallets, transactions, pots, uow, clock

    def create(self, user_id: str, name: str, target_text: str) -> Pot:
        name = name.strip()
        if len(name) < 2:
            raise ValidationError("Pot name must be at least 2 characters")
        if any(p.name.lower() == name.lower() for p in self.pots.for_user(user_id)):
            raise PotError("You already have a pot with this name")
        pot = Pot(user_id, name, v.parse_positive_amount(target_text))
        self.pots.add(pot)
        self.uow.commit()
        return pot

    def list(self, user_id: str) -> List[Pot]:
        return sorted(self.pots.for_user(user_id), key=lambda p: p.name.lower())

    def add_money(self, user_id: str, pot_id: str, amount_text: str) -> Pot:
        amount, pot = v.parse_positive_amount(amount_text), self._pot(user_id, pot_id)
        self.wallets.get(user_id).withdraw(amount)          # raises InsufficientFunds
        pot.saved = pot.saved + amount
        self._record(TxType.POT_DEPOSIT, amount, from_user=user_id)
        self.uow.commit()
        return pot

    def take_money(self, user_id: str, pot_id: str, amount_text: str) -> Pot:
        amount, pot = v.parse_positive_amount(amount_text), self._pot(user_id, pot_id)
        if amount > pot.saved:
            raise InsufficientFunds(f"Only {pot.saved} in this pot")
        pot.saved = pot.saved - amount
        self.wallets.get(user_id).deposit(amount)
        self._record(TxType.POT_WITHDRAWAL, amount, to_user=user_id)
        self.uow.commit()
        return pot

    def delete(self, user_id: str, pot_id: str) -> None:
        pot = self._pot(user_id, pot_id)
        if pot.saved.is_positive():
            self.take_money(user_id, pot_id, str(pot.saved.minor / 100))  # return money first
        self.pots.remove(pot_id)
        self.uow.commit()

    def _pot(self, user_id, pot_id) -> Pot:
        pot = self.pots.get(pot_id)
        if pot is None or pot.user_id != user_id:
            raise PotError("Pot not found")
        return pot

    def _record(self, type_, amount, from_user=None, to_user=None):
        self.transactions.add(Transaction(type_, TxStatus.COMPLETED, amount,
                                          self.clock().isoformat(), from_user, to_user))
