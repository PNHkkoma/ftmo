from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .enums import AccountStage, AccountType, Decision, ExecutionMode
from .telemetry import TerminalObservation


class FiniteModel(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)


class Bar(FiniteModel):
    time: datetime
    open: float = Field(gt=0)
    high: float = Field(gt=0)
    low: float = Field(gt=0)
    close: float = Field(gt=0)
    tick_volume: float = Field(default=0, ge=0)

    @field_validator("time")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value

    @model_validator(mode="after")
    def validate_ohlc(self) -> "Bar":
        if self.high < max(self.open, self.close, self.low):
            raise ValueError("bar high is below OHLC values")
        if self.low > min(self.open, self.close, self.high):
            raise ValueError("bar low is above OHLC values")
        return self


class AccountSnapshot(FiniteModel):
    login: str
    is_demo: bool
    balance: float = Field(gt=0)
    equity: float = Field(gt=0)
    currency: str = "USD"
    stage: AccountStage = AccountStage.FREE_TRIAL
    account_type: AccountType = AccountType.SWING
    initial_balance: float = Field(gt=0)
    realized_pnl_today: float = 0
    realized_pnl_week: float = 0
    floating_pnl: float = 0
    commissions_today: float = 0
    swaps_today: float = 0
    trades_today: int = Field(default=0, ge=0)
    trades_week: int = Field(default=0, ge=0)
    consecutive_losses_day: int = Field(default=0, ge=0)
    consecutive_losses: int = Field(default=0, ge=0)
    last_loss_at: datetime | None = None
    last_trade_at: datetime | None = None
    positions_count: int = Field(default=0, ge=0)
    pending_orders_count: int = Field(default=0, ge=0)
    open_risk_pct: float = Field(default=0, ge=0)

    @field_validator("last_loss_at", "last_trade_at")
    @classmethod
    def normalize_last_loss_time(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


class MarketSnapshot(FiniteModel):
    symbol: str
    bid: float = Field(gt=0)
    ask: float = Field(gt=0)
    spread_pips: float = Field(ge=0)
    timestamp_utc: datetime
    session_open: bool | None = None
    session_close_utc: datetime | None = None
    session_checked_at: datetime | None = None

    @field_validator("session_close_utc", "session_checked_at")
    @classmethod
    def aware_session_time(cls, value):
        if value is not None and value.tzinfo is None:
            raise ValueError("session timestamps must include timezone")
        return value

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return value.upper()

    @field_validator("timestamp_utc")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value

    @model_validator(mode="after")
    def validate_quote(self) -> "MarketSnapshot":
        if self.ask < self.bid:
            raise ValueError("ask cannot be below bid")
        return self


class PositionSnapshot(FiniteModel):
    ticket: str
    symbol: str
    side: Literal["BUY", "SELL"]
    volume: float = Field(gt=0)
    open_price: float = Field(gt=0)
    sl: float = Field(gt=0)
    tp: float = Field(gt=0)


class SignalRequest(FiniteModel):
    account: AccountSnapshot
    market: MarketSnapshot
    bars_m15: list[Bar] = Field(default_factory=list, max_length=2000)
    bars_h1: list[Bar] = Field(min_length=100, max_length=2000)
    bars_h4: list[Bar] = Field(min_length=200, max_length=2000)
    position: PositionSnapshot | None = None


class ShadowPullback(FiniteModel):
    strategy: Literal["pullback-shadow-v1"] = "pullback-shadow-v1"
    decision: Literal["BUY", "SELL"]
    as_of: datetime
    quote_at: datetime
    bar_closed_at: datetime
    expires_at: datetime
    max_bars: int = Field(gt=0)
    entry_bid: float = Field(gt=0)
    entry_ask: float = Field(gt=0)
    entry_price: float = Field(gt=0)
    stop_price: float = Field(gt=0)
    target_price: float = Field(gt=0)
    stop_distance_price: float = Field(gt=0)
    take_profit_distance_price: float = Field(gt=0)
    spread_pips: float = Field(gt=0)
    estimated_cost_r: float = Field(ge=0)
    slippage_price: float = Field(ge=0)
    commission_price: float = Field(ge=0)
    commission_rate_per_side: float = Field(ge=0)
    execute_allowed: Literal[False] = False


class SignalResponse(FiniteModel):
    decision: Decision
    signal_id: UUID
    expires_at: datetime | None = None
    risk_pct: float | None = None
    stop_distance_price: float | None = None
    take_profit_distance_price: float | None = None
    reason_codes: list[str]
    strategy_version: str = "baseline-v1"
    feature_schema_version: str | None = None
    model_id: str | None = None
    model: dict | None = None
    expected_value_r: float | None = None
    execution_mode: ExecutionMode = ExecutionMode.DRY_RUN
    execute_allowed: bool = False
    trade_signature: str | None = None
    shadow_rule: ShadowPullback | None = None
    shadow_rule_reason: str | None = None


class ExecutionReport(FiniteModel):
    signal_id: UUID | None = None
    position_id: str | None = None
    order_id: str | None = None
    deal_id: str | None = None
    status: Literal["FILLED", "REJECTED", "FAILED", "CLOSED"]
    side: Literal["BUY", "SELL"] | None = None
    requested_price: float | None = Field(default=None, gt=0)
    fill_price: float | None = Field(default=None, gt=0)
    volume: float | None = Field(default=None, gt=0)
    risk_amount: float | None = Field(default=None, gt=0)
    sl: float | None = Field(default=None, gt=0)
    tp: float | None = Field(default=None, gt=0)
    spread: float | None = None
    slippage: float | None = None
    commission: float = 0
    pnl: float | None = None
    pnl_r: float | None = None
    close_reason: str | None = None
    error_code: str | None = None
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def normalize_execution_time(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value

    @model_validator(mode="after")
    def validate_fill(self) -> "ExecutionReport":
        if self.status == "CLOSED":
            if not self.position_id:
                raise ValueError("closed reports require position_id")
            return self
        if self.signal_id is None:
            raise ValueError("execution reports require signal_id")
        if self.status != "FILLED":
            # MT5 returns zero ids for a rejected request. Store SQL NULL, not a
            # fake shared position id that would violate the unique constraint.
            for name in ("position_id", "order_id", "deal_id"):
                if getattr(self, name) in {"", "0"}:
                    setattr(self, name, None)
            return self
        required = (
            self.order_id,
            self.deal_id,
            self.position_id,
            self.side,
            self.fill_price,
            self.volume,
            self.risk_amount,
            self.sl,
            self.tp,
        )
        if any(value is None for value in required):
            raise ValueError("filled reports require ids, side, fill, volume, risk amount, SL, and TP")
        if any(value in {"", "0"} for value in (self.position_id, self.order_id, self.deal_id)):
            raise ValueError("filled reports require valid position, order and deal ids")
        if self.side == "BUY" and not self.sl < self.fill_price < self.tp:
            raise ValueError("BUY fill must satisfy SL < fill < TP")
        if self.side == "SELL" and not self.tp < self.fill_price < self.sl:
            raise ValueError("SELL fill must satisfy TP < fill < SL")
        return self


class BarBatch(FiniteModel):
    symbol: str
    timeframe: Literal["M15", "H1", "H4"]
    source: str = "MT5"
    spread: float | None = Field(default=None, ge=0)
    bars: list[Bar] = Field(min_length=1, max_length=2000)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return value.strip().upper()


class Heartbeat(FiniteModel):
    account: str
    timestamp_utc: datetime
    execution_mode: ExecutionMode
    ea_version: str
    symbol: str | None = None
    is_demo: bool | None = None
    terminal_connected: bool | None = None
    observation: TerminalObservation | None = None

    @field_validator("timestamp_utc")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
