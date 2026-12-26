import hashlib
import hmac
import secrets

_SCRYPT = {'n': 2**14, 'r': 8, 'p': 5}


def _derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT)


def hash_password(password):
    salt = secrets.token_bytes(16)
    return f'{salt.hex()}${_derive(password, salt).hex()}'


def verify_password(password, password_hash):
    salt, expected = password_hash.split('$')
    return hmac.compare_digest(_derive(password, bytes.fromhex(salt)), bytes.fromhex(expected))
