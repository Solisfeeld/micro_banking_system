import unittest

from app.errors import ValidationError
from app.money import format_brl, parse_amount, to_decimal_string


class MoneyTest(unittest.TestCase):
    def test_converts_reais_to_cents(self):
        cases = {'10.50': 1050, '0.01': 1, '1': 100, 10: 1000, 0.1: 10, 1.15: 115, 4.35: 435}
        for value, cents in cases.items():
            with self.subTest(value=value):
                self.assertEqual(parse_amount(value), cents)

    def test_rejects_invalid_amounts(self):
        invalid = [
            0, '0.00', -1, '-0.01', 0.001, '1.005', '', 'abc', '1e3', '1_000', '1,50', '10\n5',
            float('nan'), float('inf'), 'NaN', 1e300, None, True, [], {},
        ]
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(ValidationError):
                parse_amount(value)

    def test_formats_cents(self):
        self.assertEqual(format_brl(123456789), 'R$ 1.234.567,89')
        self.assertEqual(format_brl(5), 'R$ 0,05')
        self.assertEqual(to_decimal_string(1005), '10.05')
