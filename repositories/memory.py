from typing import Dict, List
from domain.models import Pot, Transaction, User, Wallet
from .interfaces import PotRepository, TransactionRepository, UnitOfWork, UserRepository, WalletRepository


class InMemoryUsers(UserRepository):
    def __init__(self): self.items: Dict[str, User] = {}
    def add(self, user): self.items[user.id] = user
    def get(self, user_id): return self.items.get(user_id)
    def by_phone(self, phone): return next((u for u in self.items.values() if u.phone == phone), None)
    def by_email(self, email):
        return next((u for u in self.items.values() if u.email.lower() == email.lower()), None)


class InMemoryWallets(WalletRepository):
    def __init__(self): self.items: Dict[str, Wallet] = {}
    def add(self, wallet): self.items[wallet.user_id] = wallet
    def get(self, user_id): return self.items.get(user_id)


class InMemoryTransactions(TransactionRepository):
    def __init__(self): self.items: List[Transaction] = []
    def add(self, tx): self.items.append(tx)
    def get(self, tx_id): return next((t for t in self.items if t.id == tx_id), None)
    def for_user(self, user_id):
        return [t for t in self.items if user_id in (t.from_user, t.to_user)]


class InMemoryPots(PotRepository):
    def __init__(self): self.items: Dict[str, Pot] = {}
    def add(self, pot): self.items[pot.id] = pot
    def get(self, pot_id): return self.items.get(pot_id)
    def for_user(self, user_id): return [p for p in self.items.values() if p.user_id == user_id]
    def remove(self, pot_id): self.items.pop(pot_id, None)


class InMemoryStorage(UnitOfWork):
    """Bundle of the three repositories + unit of work. commit() is a no-op."""
    def __init__(self):
        self.users = InMemoryUsers()
        self.wallets = InMemoryWallets()
        self.transactions = InMemoryTransactions()
        self.pots = InMemoryPots()

    def commit(self) -> None:
        pass
