"""Valores monetários são sempre inteiros em centavos, nunca ponto flutuante."""

import re
from decimal import Decimal

from app.errors import ValidationError

# Até 10 dígitos inteiros: recusa sinais, NaN, infinito, notação científica
# e frações de centavo.
_AMOUNT = re.compile(r'[0-9]{1,10}(\.[0-9]{1,2})?')


def parse_amount(value):
    """Converte um valor em reais ("10.50", 10.5 ou 10) para centavos."""
    is_supported = isinstance(value, (str, int, float)) and not isinstance(value, bool)
    text = str(value).strip() if is_supported else ''
    if not _AMOUNT.fullmatch(text):
        raise ValidationError('Informe um valor válido, com até duas casas decimais.')

    cents = int(Decimal(text) * 100)
    if cents == 0:
        raise ValidationError('O valor deve ser maior que zero.')
    return cents


def to_decimal_string(cents):
    return f'{cents // 100}.{cents % 100:02d}'


def format_brl(cents):
    reais = f'{cents // 100:,}'.replace(',', '.')
    return f'R$ {reais},{cents % 100:02d}'
