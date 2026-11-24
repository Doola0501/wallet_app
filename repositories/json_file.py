import json
import os
import tempfile
from domain.exceptions import StorageError
from domain.models import Pot, Transaction, User, Wallet
from .memory import InMemoryStorage


class JsonFileStorage(InMemoryStorage):
    """Same repositories as in-memory, but commit() writes one JSON file atomically
    (temp file + os.replace), so a crash never leaves a half-written file."""

    def __init__(self, path: str):
        super().__init__()
        self.path = path
        self._load()

    def _load(self) -> None:
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for d in data["users"]: self.users.add(User.from_dict(d))
            for d in data["wallets"]: self.wallets.add(Wallet.from_dict(d))
            for d in data["transactions"]: self.transactions.add(Transaction.from_dict(d))
            for d in data.get("pots", []): self.pots.add(Pot.from_dict(d))
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as e:
            raise StorageError(f"Data file {self.path} is corrupt: {e}") from e

    def commit(self) -> None:
        data = {"users": [u.to_dict() for u in self.users.items.values()],
                "wallets": [w.to_dict() for w in self.wallets.items.values()],
                "transactions": [t.to_dict() for t in self.transactions.items],
                "pots": [p.to_dict() for p in self.pots.items.values()]}
        folder = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(folder, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=folder, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        except OSError as e:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise StorageError(f"Could not save data: {e}") from e
