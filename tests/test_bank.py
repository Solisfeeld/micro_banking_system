import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from app.errors import (
    AccountNotFoundError,
    AuthenticationError,
    EmailInUseError,
    InsufficientFundsError,
    ValidationError,
)
from app.models.bank import Bank
from app.models.data_record import DataRecord

PASSWORD = 'segredo123'


class BankTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'data' / 'accounts.json'
        self.bank = Bank(DataRecord(self.path))
        self.ana = self.register('ana@example.com').bank_account_id
        self.bia = self.register('bia@example.com').bank_account_id

    def register(self, email):
        return self.bank.register('Ana', 'Souza', email, PASSWORD, PASSWORD, '1990-01-01')

    def balance(self, account_id):
        return self.bank.get_account(account_id).balance_cents

    def test_new_account_starts_empty(self):
        self.assertEqual(self.balance(self.ana), 0)
        self.assertRegex(self.ana, r'^\d{3}[A-Z]{3}$')

    def test_deposits_do_not_accumulate_rounding_errors(self):
        for _ in range(10):
            self.bank.deposit(self.ana, 0.1)
        self.assertEqual(self.balance(self.ana), 100)

    def test_withdraw_allows_entire_balance_but_not_more(self):
        self.bank.deposit(self.ana, '50.00')
        with self.assertRaises(InsufficientFundsError):
            self.bank.withdraw(self.ana, '50.01')
        self.bank.withdraw(self.ana, '50.00')
        self.assertEqual(self.balance(self.ana), 0)

    def test_transfer_moves_money(self):
        self.bank.deposit(self.ana, '100.00')
        self.bank.transfer(self.ana, f' {self.bia.lower()} ', '30.25')
        self.assertEqual((self.balance(self.ana), self.balance(self.bia)), (6975, 3025))

    def test_rejected_transfers_keep_balances(self):
        self.bank.deposit(self.ana, '10.00')
        cases = [
            (self.ana, '1.00', ValidationError),
            ('INEXISTENTE', '1.00', AccountNotFoundError),
            (None, '1.00', ValidationError),
            (self.bia, '10.01', InsufficientFundsError),
            (self.bia, '-5.00', ValidationError),
            (self.bia, float('nan'), ValidationError),
        ]
        for destination, amount, error in cases:
            with self.subTest(destination=destination, amount=amount), self.assertRaises(error):
                self.bank.transfer(self.ana, destination, amount)
        self.assertEqual((self.balance(self.ana), self.balance(self.bia)), (1000, 0))

    def test_failed_write_leaves_everything_unchanged(self):
        self.bank.deposit(self.ana, '10.00')
        saved = self.path.read_bytes()
        with patch('app.models.data_record.os.replace', side_effect=OSError):
            with self.assertRaises(OSError):
                self.bank.transfer(self.ana, self.bia, '10.00')
        self.assertEqual((self.balance(self.ana), self.balance(self.bia)), (1000, 0))
        self.assertEqual(self.path.read_bytes(), saved)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_concurrent_transfers_preserve_total(self):
        self.bank.deposit(self.ana, '1.00')
        self.bank.deposit(self.bia, '1.00')

        def transfer(index):
            source, destination = (self.ana, self.bia) if index % 2 else (self.bia, self.ana)
            try:
                self.bank.transfer(source, destination, '0.30')
            except InsufficientFundsError:
                pass

        with ThreadPoolExecutor(8) as pool:
            list(pool.map(transfer, range(40)))
        self.assertEqual(self.balance(self.ana) + self.balance(self.bia), 200)

    def test_data_survives_restart_without_plain_password(self):
        self.bank.deposit(self.ana, '12.34')
        self.assertNotIn(PASSWORD, self.path.read_text(encoding='utf-8'))
        self.assertEqual(len(json.loads(self.path.read_text(encoding='utf-8'))), 2)

        self.bank = Bank(DataRecord(self.path))
        self.assertEqual(self.balance(self.ana), 1234)
        self.assertEqual(self.bank.authenticate('ANA@example.com', PASSWORD).bank_account_id, self.ana)

    def test_authenticate_rejects_wrong_credentials(self):
        for email, password in [('ana@example.com', 'errada'), ('x@example.com', PASSWORD), ('', '')]:
            with self.subTest(email=email), self.assertRaises(AuthenticationError):
                self.bank.authenticate(email, password)

    def test_email_must_be_unique(self):
        with self.assertRaises(EmailInUseError):
            self.register('Ana@Example.com')
        with self.assertRaises(EmailInUseError):
            self.bank.update_profile(self.ana, 'Ana', 'Souza', 'bia@example.com', '1990-01-01')

    def test_update_password(self):
        with self.assertRaises(ValidationError):
            self.bank.update_password(self.ana, 'errada', 'nova-senha', 'nova-senha')
        for new, confirmation in [('nova-senha', 'outra-senha'), ('curta', 'curta')]:
            with self.subTest(new=new), self.assertRaises(ValidationError):
                self.bank.update_password(self.ana, PASSWORD, new, confirmation)
        self.bank.update_password(self.ana, PASSWORD, 'nova-senha', 'nova-senha')
        self.bank.authenticate('ana@example.com', 'nova-senha')
