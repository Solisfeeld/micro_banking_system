import unittest
from datetime import date

from app import validators
from app.errors import ValidationError


class ValidatorsTest(unittest.TestCase):
    def test_dob_requires_eighteen_years_completed(self):
        today = date(2024, 9, 5)
        self.assertEqual(validators.validate_dob('2006-09-05', today), '2006-09-05')
        for dob in ('2006-09-06', '2030-01-01', '2000-02-30', '05/09/2000', '', None):
            with self.subTest(dob=dob), self.assertRaises(ValidationError):
                validators.validate_dob(dob, today)

    def test_email_is_normalized(self):
        self.assertEqual(validators.validate_email('  Ana@Example.COM '), 'ana@example.com')

    def test_rejects_invalid_email(self):
        for email in ('ana', 'ana@', 'ana@example', 'a b@example.com', 'a@b@example.com', None, 42):
            with self.subTest(email=email), self.assertRaises(ValidationError):
                validators.validate_email(email)

    def test_rejects_blank_or_long_names(self):
        for name in ('   ', 'a' * 81, None, 10):
            with self.subTest(name=name), self.assertRaises(ValidationError):
                validators.validate_name(name)
