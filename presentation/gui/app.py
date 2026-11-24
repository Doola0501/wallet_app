import tkinter as tk
from tkinter import messagebox, ttk
from domain.exceptions import WalletError

BG, CARD, ACCENT, TEXT = "#f4f6fa", "#ffffff", "#e60000", "#222222"


class GuiApp(tk.Tk):
    """Passive views: they forward events to services and show results.
    No business rules here; same services as the CLI."""

    def __init__(self, auth, wallet, pots):
        super().__init__()
        self.auth, self.wallet, self.pots, self.uid = auth, wallet, pots, None
        self.title("Digital Wallet")
        self.geometry("460x600")
        self.configure(bg=BG)
        style = ttk.Style(self)
        style.configure("TLabel", background=BG, foreground=TEXT, font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10), padding=6)
        style.configure("Card.TLabel", background=CARD, font=("Segoe UI", 20, "bold"))
        self.frame = None
        self.show_login()

    # ---- navigation
    def _swap(self):
        if self.frame:
            self.frame.destroy()
        self.frame = tk.Frame(self, bg=BG, padx=24, pady=24)
        self.frame.pack(fill="both", expand=True)
        return self.frame

    def _call(self, fn, *args):
        try:
            return fn(*args)
        except WalletError as e:
            messagebox.showerror("Error", str(e))

    def _field(self, parent, label, secret=False):
        ttk.Label(parent, text=label).pack(anchor="w", pady=(8, 0))
        entry = ttk.Entry(parent, show="*" if secret else "")
        entry.pack(fill="x")
        return entry

    # ---- screens
    def show_login(self):
        f = self._swap()
        ttk.Label(f, text="Digital Wallet", font=("Segoe UI", 20, "bold")).pack(pady=16)
        phone, pw = self._field(f, "Phone"), self._field(f, "Password", True)

        def login():
            user = self._call(self.auth.login, phone.get(), pw.get())
            if user:
                self.uid = user.id
                self.show_dashboard()
        ttk.Button(f, text="Login", command=login).pack(fill="x", pady=(16, 4))
        ttk.Button(f, text="Create account", command=self.show_register).pack(fill="x")

    def show_register(self):
        f = self._swap()
        ttk.Label(f, text="Create account", font=("Segoe UI", 16, "bold")).pack(pady=12)
        name, phone = self._field(f, "Name"), self._field(f, "Phone (01XXXXXXXXX)")
        email, pw = self._field(f, "Email"), self._field(f, "Password", True)

        def register():
            if self._call(self.auth.register, name.get(), phone.get(), email.get(), pw.get()):
                messagebox.showinfo("Done", "Account created. Please log in.")
                self.show_login()
        ttk.Button(f, text="Register", command=register).pack(fill="x", pady=(16, 4))
        ttk.Button(f, text="Back", command=self.show_login).pack(fill="x")

    def show_dashboard(self):
        f = self._swap()
        user = self.auth.users.get(self.uid)
        ttk.Label(f, text=f"Hi, {user.name}").pack(anchor="w")
        card = tk.Frame(f, bg=CARD, padx=16, pady=16)
        card.pack(fill="x", pady=12)
        ttk.Label(card, text="Balance", style="Card.TLabel", font=("Segoe UI", 10)).pack(anchor="w")
        ttk.Label(card, text=str(self.wallet.balance(self.uid)), style="Card.TLabel").pack(anchor="w")

        row = tk.Frame(f, bg=BG)
        row.pack(fill="x")
        for text, cmd in (("Deposit", self.deposit), ("Withdraw", self.withdraw),
                          ("Transfer", self.transfer), ("Pots", self.show_pots)):
            ttk.Button(row, text=text, command=cmd).pack(side="left", expand=True, fill="x", padx=2)

        ttk.Label(f, text="Recent transactions").pack(anchor="w", pady=(14, 4))
        tree = ttk.Treeview(f, columns=("when", "type", "amount", "status"), show="headings", height=10)
        for col, w in (("when", 130), ("type", 80), ("amount", 110), ("status", 80)):
            tree.heading(col, text=col.title())
            tree.column(col, width=w)
        for t in self.wallet.history(self.uid)[:30]:
            sign = "-" if t.from_user == self.uid else "+"
            tree.insert("", "end", values=(t.created_at[:16].replace("T", " "), t.type.value,
                                           f"{sign}{t.amount}", t.status.value))
        tree.pack(fill="both", expand=True)
        ttk.Button(f, text="Logout", command=self.logout).pack(fill="x", pady=(10, 0))

    def logout(self):
        self.uid = None
        self.show_login()

    # ---- actions (small modal forms)
    def _ask(self, title, fields):
        win = tk.Toplevel(self)
        win.title(title)
        win.grab_set()
        entries = [self._field(win, label) for label in fields]
        result = {}

        def ok():
            result["values"] = [e.get() for e in entries]
            win.destroy()
        ttk.Button(win, text="Confirm", command=ok).pack(pady=10)
        self.wait_window(win)
        return result.get("values")

    def deposit(self):
        vals = self._ask("Deposit", ["Amount"])
        if vals and self._call(self.wallet.deposit, self.uid, vals[0]):
            self.show_dashboard()

    def withdraw(self):
        vals = self._ask("Withdraw", ["Amount"])
        if vals and self._call(self.wallet.withdraw, self.uid, vals[0]):
            self.show_dashboard()

    def transfer(self):
        vals = self._ask("Transfer", ["Recipient phone", "Amount"])
        if vals and messagebox.askyesno("Confirm", f"Send {vals[1]} to {vals[0]}?"):
            if self._call(self.wallet.transfer, self.uid, vals[0], vals[1]):
                self.show_dashboard()

    # ---- savings pots
    def show_pots(self):
        f = self._swap()
        ttk.Label(f, text="Savings pots", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(f, text=f"Wallet balance: {self.wallet.balance(self.uid)}").pack(anchor="w", pady=(0, 8))
        for pot in self.pots.list(self.uid):
            card = tk.Frame(f, bg=CARD, padx=12, pady=10)
            card.pack(fill="x", pady=4)
            tk.Label(card, text=pot.name + ("  \u2605 goal reached" if pot.reached else ""),
                     bg=CARD, font=("Segoe UI", 11, "bold")).pack(anchor="w")
            tk.Label(card, text=f"{pot.saved} / {pot.target}", bg=CARD).pack(anchor="w")
            ttk.Progressbar(card, maximum=100, value=pot.progress * 100).pack(fill="x", pady=4)
            btns = tk.Frame(card, bg=CARD)
            btns.pack(anchor="e")
            ttk.Button(btns, text="Add", command=lambda p=pot: self._pot_move(p, True)).pack(side="left", padx=2)
            ttk.Button(btns, text="Take", command=lambda p=pot: self._pot_move(p, False)).pack(side="left", padx=2)
            ttk.Button(btns, text="Delete", command=lambda p=pot: self._pot_delete(p)).pack(side="left", padx=2)
        ttk.Button(f, text="+ New pot", command=self._pot_new).pack(fill="x", pady=(10, 4))
        ttk.Button(f, text="Back", command=self.show_dashboard).pack(fill="x")

    def _pot_new(self):
        vals = self._ask("New pot", ["Name (e.g. Laptop)", "Target amount"])
        if vals and self._call(self.pots.create, self.uid, vals[0], vals[1]):
            self.show_pots()

    def _pot_move(self, pot, adding):
        vals = self._ask("Add to pot" if adding else "Take from pot", ["Amount"])
        fn = self.pots.add_money if adding else self.pots.take_money
        if vals and self._call(fn, self.uid, pot.id, vals[0]):
            self.show_pots()

    def _pot_delete(self, pot):
        if messagebox.askyesno("Delete", f"Delete '{pot.name}'? Saved money returns to your wallet."):
            self._call(self.pots.delete, self.uid, pot.id)
            self.show_pots()
