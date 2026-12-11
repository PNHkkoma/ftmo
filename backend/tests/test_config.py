import pytest
from pydantic import ValidationError

from app.config import Settings


def test_live_trading_configuration_is_rejected():
    with pytest.raises(ValidationError, match="locked to DEMO_ONLY"):
        Settings(live_trading=True)


def test_placeholder_secret_is_rejected():
    with pytest.raises(ValidationError, match="must be replaced"):
        Settings(api_shared_secret="CHANGE_ME_AT_LEAST_32_RANDOM_CHARACTERS")


def test_symbol_is_normalized():
    assert Settings(symbol="eurusd").symbol == "EURUSD"
