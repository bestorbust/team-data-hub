import os

from cryptography.fernet import Fernet


def get_cipher():
    key = os.getenv("INTEGRATION_ENCRYPTION_KEY")

    if not key:
        raise RuntimeError("Encryption key not configured")

    return Fernet(key.encode())


def encrypt_token(token: str) -> str:
    return get_cipher().encrypt(
        token.encode()
    ).decode()


def decrypt_token(encrypted_token: str) -> str:
    return get_cipher().decrypt(
        encrypted_token.encode()
    ).decode()