import hashlib
import hmac
from app.services.integration_auth import create_credentials, secret_digest, signature_for


def test_hmac_signature_matches_documented_format():
    client_id, secret, digest = create_credentials()
    assert client_id.startswith("awc_")
    assert secret.startswith("awcs_")
    assert digest == hashlib.sha256(secret.encode()).hexdigest()
    timestamp = "1790000000"
    event_id = "event-123"
    body = b'{"external_ticket_id":"abc"}'
    expected = hmac.new(bytes.fromhex(digest), timestamp.encode() + b"." + event_id.encode() + b"." + body, hashlib.sha256).hexdigest()
    assert signature_for(digest, timestamp, event_id, body) == expected
