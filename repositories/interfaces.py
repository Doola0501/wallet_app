from abc import ABC, abstractmethod
from typing import List, Optional
from domain.models import Transaction, User, Wallet


class UserRepository(ABC):
    @abstractmethod
    def add(self, user: User) -> None: ...
    @abstractmethod
    def get(self, user_id: str) -> Optional[User]: ...
    @abstractmethod
    def by_phone(self, phone: str) -> Optional[User]: ...
    @abstractmethod
    def by_email(self, email: str) -> Optional[User]: ...


class WalletRepository(ABC):
    @abstractmethod
    def add(self, wallet: Wallet) -> None: ...
    @abstractmethod
    def get(self, user_id: str) -> Optional[Wallet]: ...


class TransactionRepository(ABC):
    @abstractmethod
    def add(self, tx: Transaction) -> None: ...
    @abstractmethod
    def get(self, tx_id: str) -> Optional[Transaction]: ...
    @abstractmethod
    def for_user(self, user_id: str) -> List[Transaction]: ...


class UnitOfWork(ABC):
    """commit() makes all pending changes durable at once (all-or-nothing)."""
    @abstractmethod
    def commit(self) -> None: ...


class PotRepository(ABC):
    @abstractmethod
    def add(self, pot) -> None: ...
    @abstractmethod
    def get(self, pot_id: str): ...
    @abstractmethod
    def for_user(self, user_id: str) -> list: ...
    @abstractmethod
    def remove(self, pot_id: str) -> None: ...
