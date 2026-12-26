import secrets
import string
from dataclasses import replace
from threading import Lock

from app import validators
from app.errors import (
    AccountNotFoundError,
    AuthenticationError,
    EmailInUseError,
    InsufficientFundsError,
    ValidationError,
)
from app.models.user_account import UserAccount
from app.money import parse_amount
from app.passwords import hash_password, verify_password


class Bank:
    """Regras de negócio das contas.

    O lock torna cada leitura seguida de gravação uma única operação, para que
    requisições simultâneas não percam atualizações de saldo.
    """

    def __init__(self, records):
        self._records = records
        self._lock = Lock()

    def get_account(self, account_id):
        account = self._records.get(account_id)
        if account is None:
            raise AccountNotFoundError('Conta não encontrada.')
        return account

    def register(self, first_name, last_name, email, password, confirmation, dob):
        first_name = validators.validate_name(first_name)
        last_name = validators.validate_name(last_name)
        email = validators.validate_email(email)
        dob = validators.validate_dob(dob)
        password_hash = hash_password(validators.validate_new_password(password, confirmation))

        with self._lock:
            self._ensure_email_available(email)
            account = UserAccount(
                first_name=first_name,
                last_name=last_name,
                dob=dob,
                email=email,
                password_hash=password_hash,
                bank_account_id=self._new_account_id(),
            )
            self._records.save(account)
        return account

    def authenticate(self, email, password):
        account = self._records.find_by_email((email or '').strip().lower())
        if account is None or not verify_password(password or '', account.password_hash):
            raise AuthenticationError('E-mail ou senha incorretos.')
        return account

    def deposit(self, account_id, amount):
        cents = parse_amount(amount)
        with self._lock:
            account = self.get_account(account_id)
            return self._update(account, balance_cents=account.balance_cents + cents)

    def withdraw(self, account_id, amount):
        cents = parse_amount(amount)
        with self._lock:
            account = self.get_account(account_id)
            self._ensure_funds(account, cents)
            return self._update(account, balance_cents=account.balance_cents - cents)

    def transfer(self, account_id, destination_id, amount):
        cents = parse_amount(amount)
        destination_id = destination_id.strip().upper() if isinstance(destination_id, str) else ''
        if not destination_id:
            raise ValidationError('Informe a conta de destino.')
        if destination_id == account_id:
            raise ValidationError('Não é possível transferir para a própria conta.')

        with self._lock:
            source = self.get_account(account_id)
            destination = self._records.get(destination_id)
            if destination is None:
                raise AccountNotFoundError('Conta de destino não encontrada.')
            self._ensure_funds(source, cents)

            source = replace(source, balance_cents=source.balance_cents - cents)
            destination = replace(destination, balance_cents=destination.balance_cents + cents)
            self._records.save(source, destination)
        return source

    def update_profile(self, account_id, first_name, last_name, email, dob):
        changes = {
            'first_name': validators.validate_name(first_name),
            'last_name': validators.validate_name(last_name),
            'email': validators.validate_email(email),
            'dob': validators.validate_dob(dob),
        }
        with self._lock:
            account = self.get_account(account_id)
            if changes['email'] != account.email:
                self._ensure_email_available(changes['email'])
            return self._update(account, **changes)

    def update_password(self, account_id, current, new, confirmation):
        with self._lock:
            account = self.get_account(account_id)
            if not isinstance(current, str) or not verify_password(current, account.password_hash):
                raise ValidationError('Senha atual incorreta.')
            new = validators.validate_new_password(new, confirmation)
            return self._update(account, password_hash=hash_password(new))

    def delete_account(self, account_id):
        with self._lock:
            self._records.delete(account_id)

    def _update(self, account, **changes):
        account = replace(account, **changes)
        self._records.save(account)
        return account

    def _ensure_email_available(self, email):
        if self._records.find_by_email(email):
            raise EmailInUseError('Este e-mail já está em uso.')

    @staticmethod
    def _ensure_funds(account, cents):
        if account.balance_cents < cents:
            raise InsufficientFundsError('Saldo insuficiente.')

    def _new_account_id(self):
        """Gera um número de conta único no formato "123ABC"."""
        while True:
            digits = ''.join(secrets.choice(string.digits) for _ in range(3))
            letters = ''.join(secrets.choice(string.ascii_uppercase) for _ in range(3))
            if self._records.get(digits + letters) is None:
                return digits + letters
