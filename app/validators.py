import re
from datetime import date

from app.errors import ValidationError

MINIMUM_AGE = 18
MINIMUM_PASSWORD_LENGTH = 8

_EMAIL = re.compile(r'[^@\s]+@[^@\s]+\.[^@\s]+')


def _clean_text(value, max_length):
    text = value.strip() if isinstance(value, str) else ''
    if not text:
        raise ValidationError('Todos os campos devem estar preenchidos.')
    if len(text) > max_length:
        raise ValidationError(f'Use no máximo {max_length} caracteres por campo.')
    return text


def validate_name(value):
    return _clean_text(value, max_length=80)


def validate_email(value):
    email = _clean_text(value, max_length=254).lower()
    if not _EMAIL.fullmatch(email):
        raise ValidationError('E-mail inválido.')
    return email


def validate_dob(value, today=None):
    """Valida a data de nascimento (AAAA-MM-DD) e a idade mínima."""
    today = today or date.today()
    try:
        dob = date.fromisoformat(_clean_text(value, max_length=10))
    except ValueError:
        raise ValidationError('Data de nascimento inválida.') from None

    age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
    if age < MINIMUM_AGE:
        raise ValidationError(f'Você deve ter pelo menos {MINIMUM_AGE} anos.')
    return dob.isoformat()


def validate_new_password(password, confirmation):
    if not isinstance(password, str) or len(password) < MINIMUM_PASSWORD_LENGTH:
        raise ValidationError(f'A senha deve ter pelo menos {MINIMUM_PASSWORD_LENGTH} caracteres.')
    if password != confirmation:
        raise ValidationError('As senhas não coincidem.')
    return password
