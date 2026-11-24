"""Composition root: the only place where concrete classes are wired together.

    python main.py            # CLI, data in data/wallet.json
    python main.py --gui      # Tkinter GUI
    python main.py --memory   # nothing saved to disk
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from domain.exceptions import StorageError
from repositories.json_file import JsonFileStorage
from repositories.memory import InMemoryStorage
from services.auth_service import AuthService
from services.pot_service import PotService
from services.wallet_service import WalletService


def build(storage):
    auth = AuthService(storage.users, storage.wallets, storage)
    wallet = WalletService(storage.users, storage.wallets, storage.transactions, storage)
    pots = PotService(storage.wallets, storage.transactions, storage.pots, storage)
    return auth, wallet, pots


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--gui", action="store_true")
    p.add_argument("--memory", action="store_true")
    p.add_argument("--data", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                  "data", "wallet.json"))
    args = p.parse_args()
    try:
        storage = InMemoryStorage() if args.memory else JsonFileStorage(args.data)
    except StorageError as e:
        sys.exit(f"[!] {e}")
    auth, wallet, pots = build(storage)
    if args.gui:
        from presentation.gui.app import GuiApp
        GuiApp(auth, wallet, pots).mainloop()
    else:
        from presentation.cli.app import CliApp
        CliApp(auth, wallet, pots).run()


if __name__ == "__main__":
    main()
