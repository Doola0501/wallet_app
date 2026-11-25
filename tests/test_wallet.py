import os
import random
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from domain.exceptions import *
from domain.money import Money
from domain.models import TxStatus, Wallet
from repositories.json_file import JsonFileStorage
from repositories.memory import InMemoryStorage
from services.auth_service import AuthService
from services.fees import NoFee
from services.wallet_service import WalletService
from services import security

security.ITERATIONS = 1000  # fast tests


class Clock:
    def __init__(self): self.now = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
    def __call__(self): return self.now


def make(storage=None, **kw):
    s = storage or InMemoryStorage()
    clock = Clock()
    auth = AuthService(s.users, s.wallets, s, clock)
    wal = WalletService(s.users, s.wallets, s.transactions, s, clock=clock, **kw)
    return s, auth, wal, clock


def two_users(auth):
    a = auth.register("Ahmed", "01012345678", "a@x.com", "pass1234")
    b = auth.register("Sara", "01112345678", "s@x.com", "pass1234")
    return a, b


class MoneyTests(unittest.TestCase):
    def test_parse_and_str(self):
        self.assertEqual(Money.parse("1,234.5").minor, 123450)
        self.assertEqual(str(Money(123450)), "1,234.50 EGP")

    def test_no_float_problem(self):
        self.assertEqual(Money.parse("0.1") + Money.parse("0.2"), Money.parse("0.3"))

    def test_invalid(self):
        for bad in ("abc", "1.234", "NaN", "inf", ""):
            with self.assertRaises(InvalidAmount): Money.parse(bad)

    def test_wallet_never_negative(self):
        w = Wallet("u", Money(100))
        with self.assertRaises(InsufficientFunds): w.withdraw(Money(101))
        self.assertEqual(w.balance, Money(100))


class AuthTests(unittest.TestCase):
    def test_register_login(self):
        s, auth, _, _ = make()
        u = auth.register("Ahmed", "01012345678", "a@x.com", "pass1234")
        self.assertNotIn("pass1234", u.password_hash)
        self.assertEqual(auth.login("01012345678", "pass1234").id, u.id)
        self.assertEqual(s.wallets.get(u.id).balance, Money(0))

    def test_validation(self):
        _, auth, _, _ = make()
        for args in (("A", "01012345678", "a@x.com", "pass1234"),
                     ("Ahmed", "123", "a@x.com", "pass1234"),
                     ("Ahmed", "01012345678", "bad", "pass1234"),
                     ("Ahmed", "01012345678", "a@x.com", "short")):
            with self.assertRaises(ValidationError): auth.register(*args)

    def test_duplicates(self):
        _, auth, _, _ = make()
        auth.register("Ahmed", "01012345678", "a@x.com", "pass1234")
        with self.assertRaises(UserAlreadyExists):
            auth.register("Other", "01012345678", "o@x.com", "pass1234")

    def test_lockout(self):
        _, auth, _, clock = make()
        auth.register("Ahmed", "01012345678", "a@x.com", "pass1234")
        for _ in range(3):
            with self.assertRaises(AuthenticationError): auth.login("01012345678", "wrong")
        with self.assertRaises(AccountLocked): auth.login("01012345678", "pass1234")
        clock.now += timedelta(minutes=6)
        auth.login("01012345678", "pass1234")

    def test_change_password(self):
        _, auth, _, _ = make()
        u = auth.register("Ahmed", "01012345678", "a@x.com", "pass1234")
        with self.assertRaises(AuthenticationError): auth.change_password(u.id, "bad", "newpass99")
        auth.change_password(u.id, "pass1234", "newpass99")
        auth.login("01012345678", "newpass99")


class WalletTests(unittest.TestCase):
    def setUp(self):
        self.s, self.auth, self.w, self.clock = make()
        self.a, self.b = two_users(self.auth)

    def test_deposit_withdraw(self):
        self.w.deposit(self.a.id, "500")
        self.w.withdraw(self.a.id, "120.50")
        self.assertEqual(self.w.balance(self.a.id), Money.parse("379.50"))

    def test_rejects_bad_amounts(self):
        for bad in ("0", "-5", "abc"):
            with self.assertRaises(InvalidAmount): self.w.deposit(self.a.id, bad)

    def test_overdraw_records_failed_tx(self):
        with self.assertRaises(InsufficientFunds): self.w.withdraw(self.a.id, "1")
        self.assertEqual(self.w.history(self.a.id)[0].status, TxStatus.FAILED)
        self.assertEqual(self.w.balance(self.a.id), Money(0))

    def test_transfer_with_fee(self):
        self.w.deposit(self.a.id, "1000")
        tx = self.w.transfer(self.a.id, "01112345678", "200")   # fee 0.5% = 1.00
        self.assertEqual(tx.fee, Money.parse("1"))
        self.assertEqual(self.w.balance(self.a.id), Money.parse("799"))
        self.assertEqual(self.w.balance(self.b.id), Money.parse("200"))
        self.assertTrue(self.w.reconcile(self.a.id) and self.w.reconcile(self.b.id))

    def test_transfer_failures(self):
        self.w.deposit(self.a.id, "100")
        with self.assertRaises(SelfTransfer): self.w.transfer(self.a.id, "01012345678", "10")
        with self.assertRaises(UserNotFound): self.w.transfer(self.a.id, "01512345678", "10")
        with self.assertRaises(InsufficientFunds): self.w.transfer(self.a.id, "01112345678", "100")
        self.assertEqual(self.w.balance(self.a.id), Money.parse("100"))
        self.assertEqual(self.w.balance(self.b.id), Money(0))

    def test_idempotent_transfer(self):
        self.w.deposit(self.a.id, "1000")
        self.w.transfer(self.a.id, "01112345678", "100", request_id="req1")
        self.w.transfer(self.a.id, "01112345678", "100", request_id="req1")
        self.assertEqual(self.w.balance(self.b.id), Money.parse("100"))

    def test_daily_limit(self):
        _, auth, w, _ = make(daily_limit=Money.parse("300"), fee_policy=NoFee())
        a, _b = two_users(auth)
        w.deposit(a.id, "1000")
        w.withdraw(a.id, "200")
        with self.assertRaises(DailyLimitExceeded): w.withdraw(a.id, "101")
        w.withdraw(a.id, "100")

    def test_invariants_under_random_operations(self):
        rnd = random.Random(7)
        ids, phones = [self.a.id, self.b.id], ["01012345678", "01112345678"]
        deposited = Money(0)
        for _ in range(300):
            i = rnd.randint(0, 1)
            amt = str(rnd.randint(1, 500))
            try:
                op = rnd.choice(("d", "w", "t"))
                if op == "d":
                    self.w.deposit(ids[i], amt); deposited += Money.parse(amt)
                elif op == "w":
                    self.w.withdraw(ids[i], amt); deposited -= Money.parse(amt)
                else:
                    self.w.transfer(ids[i], phones[1 - i], amt)
                    deposited -= self.s.transactions.items[-1].fee
            except WalletError:
                pass
            self.clock.now += timedelta(hours=1)
        total = sum(self.w.balance(u).minor for u in ids)
        self.assertEqual(total, deposited.minor)                     # money conserved except fees
        self.assertTrue(all(self.w.balance(u).minor >= 0 for u in ids))
        self.assertTrue(all(self.w.reconcile(u) for u in ids))


class PersistenceTests(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "w.json")
            s, auth, w, _ = make(JsonFileStorage(path))
            a, b = two_users(auth)
            w.deposit(a.id, "500")
            w.transfer(a.id, "01112345678", "100")
            s2, auth2, w2, _ = make(JsonFileStorage(path))
            self.assertEqual(w2.balance(a.id), w.balance(a.id))
            self.assertEqual(len(w2.history(b.id)), 1)
            self.assertTrue(w2.reconcile(a.id))
            auth2.login("01012345678", "pass1234")

    def test_corrupt_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "w.json")
            with open(path, "w") as f: f.write("{not json")
            with self.assertRaises(StorageError): JsonFileStorage(path)


if __name__ == "__main__":
    unittest.main()
