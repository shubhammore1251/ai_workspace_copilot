import hashlib

from app.services.integration_auth import create_credentials, secret_digest


def test_client_secret_credentials_use_one_way_digest():
    client_id, secret, digest = create_credentials()

    assert client_id.startswith("awc_")
    assert secret.startswith("awcs_")
    assert digest == hashlib.sha256(secret.encode("utf-8")).hexdigest()
    assert digest == secret_digest(secret)
    assert secret not in digest
