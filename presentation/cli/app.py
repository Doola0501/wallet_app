import getpass
from domain.exceptions import WalletError
from domain.models import TxStatus, TxType


class CliApp:
    """Presentation only: reads input, prints output, turns WalletError into messages."""

    def __init__(self, auth, wallet, pots):
        self.auth, self.wallet, self.pots = auth, wallet, pots

    def run(self) -> None:
        print("=== Digital Wallet ===")
        while True:
            print("\n1) Login  2) Register  0) Exit")
            choice = input("> ").strip()
            if choice == "0":
                print("Bye!")
                return
            if choice in ("1", "2"):
                self._safe(self.login if choice == "1" else self.register)

    def _safe(self, fn, *args):
        try:
            return fn(*args)
        except WalletError as e:
            print(f"[!] {e}")
        except (KeyboardInterrupt, EOFError):
            print()

    def register(self):
        user = self.auth.register(input("Name: "), input("Phone (01XXXXXXXXX): "),
                                  input("Email: "), getpass.getpass("Password: "))
        print(f"Registered. Welcome, {user.name}!")

    def login(self):
        user = self.auth.login(input("Phone: "), getpass.getpass("Password: "))
        print(f"Welcome back, {user.name}!")
        self.dashboard(user.id)

    def dashboard(self, uid):
        actions = {"1": self.show_balance, "2": self.deposit, "3": self.withdraw,
                   "4": self.transfer, "5": self.history, "6": self.profile,
                   "7": self.change_password, "8": self.pots_menu}
        while True:
            print("\n1) Balance  2) Deposit  3) Withdraw  4) Transfer  5) History"
                  "  6) Profile  7) Change password  8) Savings pots  0) Logout")
            choice = input("> ").strip()
            if choice == "0":
                return
            if choice in actions:
                self._safe(actions[choice], uid)

    def show_balance(self, uid):
        print(f"Balance: {self.wallet.balance(uid)}")

    def deposit(self, uid):
        tx = self.wallet.deposit(uid, input("Amount: "))
        print(f"Deposited {tx.amount}. Balance: {self.wallet.balance(uid)}")

    def withdraw(self, uid):
        tx = self.wallet.withdraw(uid, input("Amount: "))
        print(f"Withdrew {tx.amount}. Balance: {self.wallet.balance(uid)}")

    def transfer(self, uid):
        phone, amount = input("Recipient phone: "), input("Amount: ")
        if input(f"Send {amount} to {phone}? (y/n): ").lower() != "y":
            print("Cancelled")
            return
        tx = self.wallet.transfer(uid, phone, amount)
        print(f"Sent {tx.amount} (fee {tx.fee}). Balance: {self.wallet.balance(uid)}")

    def history(self, uid):
        txs = self.wallet.history(uid)
        if not txs:
            print("No transactions yet")
        for t in txs:
            sign = "-" if uid == t.from_user else "+"
            flag = "" if t.status is TxStatus.COMPLETED else " (FAILED)"
            print(f"{t.created_at[:19]}  {t.type.value:<10} {sign}{t.amount}  fee {t.fee}{flag}")
        print("Ledger consistent:", "yes" if self.wallet.reconcile(uid) else "NO")

    def profile(self, uid):
        user = self.auth.users.get(uid)
        print(f"Name: {user.name}\nPhone: {user.phone}\nEmail: {user.email}")
        if input("Edit? (y/n): ").lower() == "y":
            name, email = input("New name (blank=keep): "), input("New email (blank=keep): ")
            self.auth.update_profile(uid, name or None, email or None)
            print("Profile updated")

    def change_password(self, uid):
        self.auth.change_password(uid, getpass.getpass("Current: "), getpass.getpass("New: "))
        print("Password changed")

    def pots_menu(self, uid):
        while True:
            pots = self.pots.list(uid)
            print("\n--- Savings pots ---")
            for i, pot in enumerate(pots, 1):
                star = " *goal reached!*" if pot.reached else ""
                print(f"{i}) {pot.name:<14} {pot.bar()}  {pot.saved} / {pot.target}{star}")
            print("n) New pot  a) Add money  t) Take money  d) Delete pot  0) Back")
            c = input("> ").strip().lower()
            if c == "0":
                return
            self._safe(self._pot_action, uid, c, pots)

    def _pot_action(self, uid, c, pots):
        if c == "n":
            pot = self.pots.create(uid, input("Name (e.g. Laptop): "), input("Target amount: "))
            print(f"Created '{pot.name}'")
            return
        if c not in ("a", "t", "d"):
            return
        idx = int(input("Pot number: ") or 0) - 1
        if not 0 <= idx < len(pots):
            print("[!] Invalid pot number")
            return
        pot = pots[idx]
        if c == "a":
            pot = self.pots.add_money(uid, pot.id, input("Amount: "))
            print(f"Saved! {pot.bar()}" + ("  Goal reached!" if pot.reached else ""))
        elif c == "t":
            pot = self.pots.take_money(uid, pot.id, input("Amount: "))
            print(f"Moved back to wallet. {pot.bar()}")
        else:
            self.pots.delete(uid, pot.id)
            print("Pot deleted, money returned to wallet")
