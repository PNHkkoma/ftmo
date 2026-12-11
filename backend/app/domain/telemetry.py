"""Read-only MT5 observations, never an order authorization or trading snapshot."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Observation(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")


class ObservedQuote(Observation):
    symbol: str = Field(max_length=20)
    bid: float = Field(gt=0)
    ask: float = Field(gt=0)
    timestamp_utc: datetime
    session_open: bool | None = None
    session_close_utc: datetime | None = None

    @field_validator("timestamp_utc")
    @classmethod
    def aware_time(cls, value):
        if value.tzinfo is None:
            raise ValueError("quote timestamp must include timezone")
        return value

    @model_validator(mode="after")
    def spread_valid(self):
        if self.ask < self.bid:
            raise ValueError("negative spread")
        return self


class ObservedPosition(Observation):
    ticket: str = Field(max_length=40)
    symbol: str = Field(max_length=20)
    side: str = Field(pattern="^(BUY|SELL)$")
    volume: float = Field(gt=0)
    entry: float = Field(gt=0)
    sl: float = Field(ge=0)
    tp: float = Field(ge=0)
    profit: float
    swap: float


class TerminalObservation(Observation):
    balance: float
    equity: float
    initial_balance: float = Field(gt=0)
    currency: str = Field(max_length=8)
    server: str = Field(max_length=100)
    leverage: int = Field(ge=0)
    free_margin: float
    history_available: bool
    realized_pnl_today: float | None = None
    commissions_today: float | None = None
    swaps_today: float | None = None
    realized_pnl_week: float | None = None
    trades_today: int | None = Field(default=None, ge=0)
    trades_week: int | None = Field(default=None, ge=0)
    positions_count: int = Field(ge=0)
    pending_orders_count: int = Field(ge=0)
    algo_enabled: bool
    ea_execution_enabled: bool
    trade_counts_waived: bool = False
    daily_target_reached: bool = False
    broker_timezone_confirmed: bool
    quotes: list[ObservedQuote] = Field(default_factory=list, max_length=4)
    positions: list[ObservedPosition] = Field(default_factory=list, max_length=100)
