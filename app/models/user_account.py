from dataclasses import dataclass


@dataclass(frozen=True)
class Person:
    first_name: str
    last_name: str
    dob: str


@dataclass(frozen=True)
class UserAccount(Person):
    """Conta imutável: cada operação produz uma nova versão, gravada pelo DataRecord."""

    email: str
    password_hash: str
    bank_account_id: str
    balance_cents: int = 0
