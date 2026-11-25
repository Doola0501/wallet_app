import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from domain.exceptions import *
from domain.money import Money
from services.pot_service import PotService
from tests.test_wallet import make


class PotTests(unittest.TestCase):
    def setUp(self):
        self.s, auth, self.w, self.clock = make()
        self.u = auth.register("Ahmed", "01012345678", "a@x.com", "pass1234")
        self.pots = PotService(self.s.wallets, self.s.transactions, self.s.pots, self.s, self.clock)
        self.w.deposit(self.u.id, "1000")

    def test_save_and_progress(self):
        pot = self.pots.create(self.u.id, "Laptop", "400")
        self.pots.add_money(self.u.id, pot.id, "100")
        self.assertEqual(self.w.balance(self.u.id), Money.parse("900"))
        self.assertEqual(pot.progress, 0.25)
        self.assertTrue(self.w.reconcile(self.u.id))

    def test_cannot_overfund_or_overtake(self):
        pot = self.pots.create(self.u.id, "Trip", "5000")
        with self.assertRaises(InsufficientFunds): self.pots.add_money(self.u.id, pot.id, "2000")
        with self.assertRaises(InsufficientFunds): self.pots.take_money(self.u.id, pot.id, "1")

    def test_delete_returns_money(self):
        pot = self.pots.create(self.u.id, "Trip", "500")
        self.pots.add_money(self.u.id, pot.id, "250.75")
        self.pots.delete(self.u.id, pot.id)
        self.assertEqual(self.w.balance(self.u.id), Money.parse("1000"))
        self.assertTrue(self.w.reconcile(self.u.id))

    def test_duplicate_name_and_daily_limit_unaffected(self):
        pot = self.pots.create(self.u.id, "Trip", "500")
        with self.assertRaises(PotError): self.pots.create(self.u.id, "trip", "10")
        self.pots.add_money(self.u.id, pot.id, "900")
        self.w.withdraw(self.u.id, "100")   # pot deposits don't count as daily spending


if __name__ == "__main__":
    unittest.main()
