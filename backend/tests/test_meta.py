import hashlib
import hmac

from core.meta import verify_meta_signature


def test_verify_meta_signature_accepts_valid_signature() -> None:
    payload = b'{"hello":"world"}'
    secret = "app-secret"
    signature = "sha256=" + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()

    assert verify_meta_signature(payload, signature, secret)


def test_verify_meta_signature_rejects_invalid_signature() -> None:
    assert not verify_meta_signature(b"{}", "sha256=bad", "app-secret")


def test_verify_meta_signature_rejects_missing_secret() -> None:
    assert not verify_meta_signature(b"{}", "sha256=bad", None)
