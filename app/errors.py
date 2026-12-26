class BankError(Exception):
    """Falha de regra de negócio cuja mensagem pode ser exibida ao usuário."""


class ValidationError(BankError):
    pass


class AuthenticationError(BankError):
    pass


class AccountNotFoundError(BankError):
    pass


class EmailInUseError(BankError):
    pass


class InsufficientFundsError(BankError):
    pass
