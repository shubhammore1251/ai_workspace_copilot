from app.core.security import (
    decrypt_admin_mfa_secret,
    encrypt_admin_mfa_secret,
    generate_totp_code,
    generate_totp_secret,
    verify_totp_code,
)


def test_totp_code_verifies_with_valid_window():
    secret = generate_totp_secret()
    code = generate_totp_code(secret, timestamp=1_800_000_000)
    assert verify_totp_code(secret, code, timestamp=1_800_000_000)
    assert not verify_totp_code(secret, "000000", timestamp=1_800_000_000)


def test_admin_mfa_secret_encryption_round_trip():
    secret = generate_totp_secret()
    encrypted = encrypt_admin_mfa_secret(secret)
    assert encrypted != secret
    assert decrypt_admin_mfa_secret(encrypted) == secret
