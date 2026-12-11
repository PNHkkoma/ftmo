import secrets

from fastapi import Header, HTTPException, status

from app.config import get_settings


def authenticate(x_bot_secret: str | None = Header(default=None, alias="X-Bot-Secret")) -> None:
    expected = get_settings().api_shared_secret
    if x_bot_secret is None or not secrets.compare_digest(x_bot_secret, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid bot secret")


def authenticate_admin(x_admin_secret: str | None = Header(default=None, alias="X-Admin-Secret")) -> None:
    expected = get_settings().admin_secret
    if x_admin_secret is None or not secrets.compare_digest(x_admin_secret, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid admin secret")
