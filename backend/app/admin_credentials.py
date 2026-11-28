import hashlib
import hmac
import re
import secrets
import sys
from getpass import getpass


def derive_password(password, salt):
    return hashlib.scrypt(password.encode('utf-8'), salt=salt, n=2**15, r=8, p=3, maxmem=64 * 1024**2)


def parse_password_hash(value):
    if not re.fullmatch(r'scrypt\$[0-9a-f]{32}\$[0-9a-f]{128}', value):
        raise ValueError('Invalid admin password hash. Generate one with python -m app.admin_credentials.')
    _, salt, digest = value.split('$')
    return bytes.fromhex(salt), bytes.fromhex(digest)


def password_matches(password, password_hash):
    salt, digest = password_hash
    return hmac.compare_digest(derive_password(password, salt), digest)


if __name__ == '__main__':
    if not sys.stdin.isatty():
        raise SystemExit('Run this command in an interactive terminal with hidden password input.')
    password = getpass('Choose the dashboard password (at least 16 characters): ')
    if not 16 <= len(password) <= 256 or not password.strip():
        raise SystemExit('Use 16 to 256 characters and include non-space characters.')
    if getpass('Confirm the dashboard password: ') != password:
        raise SystemExit('Passwords did not match.')
    salt = secrets.token_bytes(16)
    print(f'scrypt${salt.hex()}${derive_password(password, salt).hex()}')
