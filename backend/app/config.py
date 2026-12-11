from datetime import time
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.domain.enums import AccountStage, AccountType, ExecutionMode
from app.domain.instruments import get_instrument


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False, allow_inf_nan=False)

    execution_mode: ExecutionMode = ExecutionMode.DRY_RUN
    demo_only: bool = True
    live_trading: bool = False
    auto_promotion: bool = False
    demo_pullback_enabled: bool = False
    demo_pullback_waive_counts: bool = False
    shadow_pullback_enabled: bool = False
    symbol: str = "EURUSD"
    symbols: str = "EURUSD,USDJPY,XAUUSD"
    allowed_accounts: str = ""
    api_shared_secret: str = "CHANGE_ME_AT_LEAST_32_RANDOM_CHARACTERS"
    admin_secret: str = "CHANGE_ME_DIFFERENT_ADMIN_SECRET_32"
    trade_hmac_secret: str = "CHANGE_ME_DIFFERENT_TRADE_SECRET_32"
    dashboard_view_secret: str = ""
    dashboard_reports_path: Path = Path("reports")
    database_url: str = "sqlite:///./ftmo.db"
    redis_url: str = "redis://redis:6379/0"
    require_redis_for_auto: bool = True

    ml_enabled: bool = True
    btc_rule_trial_enabled: bool = False
    btc_trial_cost_model_confirmed: bool = False
    btc_rule_trial_risk_pct: float = Field(default=0.02, gt=0, le=0.02)
    btc_rule_trial_cash_cap: float = Field(default=10.0, gt=0, le=10.0)
    # XAU is deliberately independent from the BTC experiment.  It remains
    # demo-only and conservatively sized, but does not waive the normal
    # daily/weekly entry limits as the BTC data-collection trial does.
    xau_rule_trial_enabled: bool = False
    xau_trial_cost_model_confirmed: bool = False
    xau_rule_trial_risk_pct: float = Field(default=0.02, gt=0, le=0.02)
    xau_rule_trial_cash_cap: float = Field(default=10.0, gt=0, le=10.0)
    # EURUSD and USDJPY share one deliberately bounded demo-learning profile.
    # Its 25% sizing reserve is conservative operating policy, not a claim
    # about the broker's exact commission schedule.
    fx_rule_trial_enabled: bool = False
    fx_trial_cost_reserve_confirmed: bool = False
    fx_rule_trial_risk_pct: float = Field(default=0.02, gt=0, le=0.02)
    fx_rule_trial_cash_cap: float = Field(default=10.0, gt=0, le=10.0)
    ml_primary: str = "lightgbm"
    ml_challenger: str = "xgboost"
    model_registry_path: Path = Path("models")
    min_model_pwin: float = 0.62
    max_model_disagreement: float = 0.12
    min_expected_value_r: float = 0.08
    max_model_age_days: int = 45
    llm_filter_enabled: bool = False

    risk_per_trade_pct: float = Field(default=0.20, gt=0, le=0.20)
    ea_hard_risk_cap_pct: float = 0.25
    max_open_risk_pct: float = Field(default=0.20, gt=0, le=0.20)
    internal_daily_stop_pct: float = 0.60
    internal_weekly_stop_pct: float = 1.25
    internal_total_drawdown_pct: float = 3.00
    daily_profit_lock_pct: float = 0.60
    max_consecutive_losses_day: int = 2
    max_consecutive_losses_global: int = 4
    global_loss_cooldown_hours: int = 48
    max_trades_per_day: int = 2
    max_trades_per_week: int = 6
    min_seconds_between_trades: int = 3600
    signal_ttl_seconds: int = 60
    max_spread_pips: float = 1.5
    max_spread_atr_ratio: float = 0.12
    signal_rate_limit_per_minute: int = 30
    ftmo_daily_emergency_buffer_pct: float = 1.50
    ftmo_total_emergency_buffer_pct: float = 2.00
    drawdown_risk_reduction_enabled: bool = True

    entry_start_utc: time = time(6)
    entry_end_utc: time = time(17)
    friday_entry_cutoff_utc: time = time(14)
    force_flat_friday_utc: time = time(18)
    rollover_start_utc: time = time(21, 45)
    rollover_end_utc: time = time(22, 15)

    news_guard_mode: str = "LOCAL_CALENDAR"
    news_calendar_path: Path = Path("data/news/high_impact_events.csv")
    news_block_minutes_before: int = 10
    news_block_minutes_after: int = 10
    news_calendar_max_age_hours: int = 24
    ftmo_stage: AccountStage = AccountStage.FREE_TRIAL
    ftmo_account_type: AccountType = AccountType.SWING

    label_tp_atr_mult: float = Field(default=0.60, gt=0, allow_inf_nan=False)
    label_sl_atr_mult: float = Field(default=0.45, gt=0, allow_inf_nan=False)
    label_max_bars: int = 32
    max_hold_minutes: int = 480
    absolute_max_hold_minutes: int = 720
    max_market_data_age_seconds: int = 120
    bar_close_settle_seconds: int = 3
    min_atr_percentile: float = 15
    max_atr_percentile: float = 90
    backtest_slippage_pips_base: float = 0.10
    backtest_slippage_pips_stress: float = 0.30

    min_stop_pips: float = 8.0
    max_stop_pips: float = 30.0
    stop_atr_multiplier: float = 0.80
    take_profit_r: float = 1.0

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return value.upper()

    @property
    def shadow_pullback_active(self) -> bool:
        return self.shadow_pullback_enabled and self.execution_mode == ExecutionMode.SHADOW

    @property
    def account_allowlist(self) -> set[str]:
        return {item.strip() for item in self.allowed_accounts.split(",") if item.strip()}

    @property
    def symbol_allowlist(self) -> set[str]:
        return {item.strip().upper() for item in self.symbols.split(",") if item.strip()}

    @property
    def has_rule_trial(self) -> bool:
        return self.btc_rule_trial_enabled or self.xau_rule_trial_enabled or self.fx_rule_trial_enabled

    def rule_trial_enabled_for(self, symbol: str) -> bool:
        symbol = symbol.upper()
        return ((symbol == "BTCUSD" and self.btc_rule_trial_enabled)
                or (symbol == "XAUUSD" and self.xau_rule_trial_enabled)
                or (symbol in {"EURUSD", "USDJPY"} and self.fx_rule_trial_enabled))

    def rule_trial_cost_confirmed_for(self, symbol: str) -> bool:
        symbol = symbol.upper()
        if symbol == "BTCUSD":
            return self.btc_trial_cost_model_confirmed
        if symbol == "XAUUSD":
            return self.xau_trial_cost_model_confirmed
        return symbol in {"EURUSD", "USDJPY"} and self.fx_trial_cost_reserve_confirmed

    def rule_trial_risk_pct_for(self, symbol: str) -> float:
        symbol = symbol.upper()
        if symbol == "BTCUSD":
            return self.btc_rule_trial_risk_pct
        if symbol == "XAUUSD":
            return self.xau_rule_trial_risk_pct
        return self.fx_rule_trial_risk_pct

    def rule_trial_cash_cap_for(self, symbol: str) -> float:
        symbol = symbol.upper()
        if symbol == "BTCUSD":
            return self.btc_rule_trial_cash_cap
        if symbol == "XAUUSD":
            return self.xau_rule_trial_cash_cap
        return self.fx_rule_trial_cash_cap

    def rule_trial_strategy_for(self, symbol: str) -> str:
        symbol = symbol.upper()
        if symbol == "BTCUSD":
            return "btc-rule-trial-v1"
        if symbol == "XAUUSD":
            return "xau-rule-trial-v1"
        return "fx-rule-trial-v1"

    def rule_trial_model_reason_for(self, symbol: str) -> str:
        symbol = symbol.upper()
        if symbol == "BTCUSD":
            return "BTC_RULE_TRIAL_NO_ML_PROBABILITY"
        if symbol == "XAUUSD":
            return "XAU_RULE_TRIAL_NO_ML_PROBABILITY"
        return "FX_RULE_TRIAL_NO_ML_PROBABILITY"

    def rule_trial_research_reason(self) -> str:
        return "RULE_TRIAL_SYMBOL_NOT_ENABLED"

    @model_validator(mode="after")
    def safety_invariants(self) -> "Settings":
        if self.demo_pullback_waive_counts and not self.demo_pullback_enabled:
            raise ValueError("Trade count waiver requires the scoped demo pullback profile")
        if self.demo_pullback_enabled and (
            self.execution_mode != ExecutionMode.DEMO_AUTO or self.has_rule_trial
            or self.account_allowlist != {"1515383827"} or self.ftmo_stage.value != "FREE_TRIAL"
            or self.ftmo_account_type.value != "STANDARD" or not 0 < self.risk_per_trade_pct <= 0.01
            or self.max_open_risk_pct > 0.01 or self.min_seconds_between_trades < 3600
            or self.max_trades_per_day > 2 or self.max_trades_per_week > 6
        ):
            raise ValueError("Pullback demo requires the scoped Free Trial account and capped risk configuration")
        get_instrument(self.symbol)
        if not self.symbol_allowlist or self.symbol not in self.symbol_allowlist:
            raise ValueError("SYMBOL must be included in non-empty SYMBOLS")
        for symbol in self.symbol_allowlist:
            get_instrument(symbol)
        if self.btc_rule_trial_enabled and (
            "BTCUSD" not in self.symbol_allowlist
            or self.ftmo_stage.value not in {"FREE_TRIAL", "DEMO"}
            or self.ftmo_account_type.value != "SWING"
            or self.min_seconds_between_trades < 3600
        ):
            raise ValueError("BTC rule trial requires BTCUSD, Swing demo, and >=60-minute entry cooldown")
        if self.xau_rule_trial_enabled and (
            "XAUUSD" not in self.symbol_allowlist
            or self.ftmo_stage.value not in {"FREE_TRIAL", "DEMO"}
            or self.ftmo_account_type.value != "SWING"
            or self.min_seconds_between_trades < 3600
        ):
            raise ValueError("XAU rule trial requires XAUUSD, Swing demo, and >=60-minute entry cooldown")
        if self.fx_rule_trial_enabled and (
            not {"EURUSD", "USDJPY"}.issubset(self.symbol_allowlist)
            or self.ftmo_stage.value not in {"FREE_TRIAL", "DEMO"}
            or self.ftmo_account_type.value != "SWING"
            or self.min_seconds_between_trades < 3600
        ):
            raise ValueError("FX rule trial requires EURUSD+USDJPY, Swing demo, and >=60-minute entry cooldown")
        if not self.demo_only or self.live_trading or self.auto_promotion:
            raise ValueError("V2 is locked to DEMO_ONLY with live/auto-promotion unsupported")
        if self.risk_per_trade_pct > 0.20 or self.risk_per_trade_pct > self.ea_hard_risk_cap_pct:
            raise ValueError("backend risk cannot exceed the V2 0.20% policy or EA hard cap")
        if self.max_open_risk_pct > 0.20:
            raise ValueError("V2 max open risk cannot exceed 0.20%")
        if self.risk_per_trade_pct > self.max_open_risk_pct:
            raise ValueError("per-trade risk cannot exceed the account-wide open-risk cap")
        if self.signal_ttl_seconds <= 0 or self.absolute_max_hold_minutes <= 0:
            raise ValueError("signal TTL and maximum hold must be positive")
        for name in ("api_shared_secret", "admin_secret", "trade_hmac_secret"):
            value = getattr(self, name)
            if len(value) < 32 or value.startswith("CHANGE_ME"):
                raise ValueError(f"{name} must be replaced with >=32 random characters")
        if self.dashboard_view_secret and (
            len(self.dashboard_view_secret) < 32
            or self.dashboard_view_secret in {self.api_shared_secret, self.admin_secret, self.trade_hmac_secret}
        ):
            raise ValueError("dashboard viewer requires its own >=32 character read-only secret")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
