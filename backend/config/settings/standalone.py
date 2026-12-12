"""Standalone settings without bcrypt - uses PBKDF2 for password hashing."""
from .local import *  # noqa

# Use PBKDF2 instead of bcrypt (doesn't require Rust compiler)
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
]
