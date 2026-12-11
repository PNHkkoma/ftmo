import hashlib
import hmac


def canonical_instruction(signal_id, account, symbol, direction, risk_pct, stop, take, expires_at) -> str:
    expires = expires_at.isoformat().replace("+00:00", "Z")
    return "|".join(
        (str(signal_id), account, symbol, direction, f"{risk_pct:.6f}", f"{stop:.10f}", f"{take:.10f}", expires)
    )


def sign_instruction(payload: str, secret: str) -> str:
    return hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()


def verify_instruction(payload: str, signature: str, secret: str) -> bool:
    return hmac.compare_digest(sign_instruction(payload, secret), signature)
