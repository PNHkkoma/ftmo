from enum import StrEnum


class Decision(StrEnum):
    BUY = "BUY"
    SELL = "SELL"
    SKIP = "SKIP"


class AIDecision(StrEnum):
    ALLOW = "ALLOW"
    SKIP = "SKIP"
    DISABLED = "DISABLED"


class ExecutionMode(StrEnum):
    DRY_RUN = "DRY_RUN"
    SHADOW = "SHADOW"
    DEMO_AUTO = "DEMO_AUTO"
    PAID_EVALUATION = "PAID_EVALUATION"
    FUNDED = "FUNDED"

    def next_mode(self) -> "ExecutionMode | None":
        order = list(type(self))
        index = order.index(self)
        return order[index + 1] if index + 1 < len(order) else None


class AccountStage(StrEnum):
    FREE_TRIAL = "FREE_TRIAL"
    DEMO = "DEMO"
    CHALLENGE = "CHALLENGE"
    VERIFICATION = "VERIFICATION"
    FUNDED = "FUNDED"


class AccountType(StrEnum):
    STANDARD = "STANDARD"
    SWING = "SWING"


class Regime(StrEnum):
    BULL = "BULL"
    BEAR = "BEAR"
    RANGE = "RANGE"
    HIGH_VOL = "HIGH_VOL"
    LOW_LIQUIDITY = "LOW_LIQUIDITY"
    UNKNOWN = "UNKNOWN"
