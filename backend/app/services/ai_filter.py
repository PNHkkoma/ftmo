from dataclasses import dataclass
from typing import Protocol

from app.domain.enums import AIDecision, Decision
from app.strategy.indicators import Features


@dataclass(frozen=True)
class AIResult:
    decision: AIDecision
    confidence: float | None
    reason_code: str


class CandidateFilter(Protocol):
    """Extension point for a user-supplied AI/rule filter. It never receives sizing authority."""

    def evaluate(self, direction: Decision, features: Features) -> AIResult: ...


class ConfigurableAIFilter:
    """Prompt-free safe default. Inject an evaluator when the new rules are ready."""

    def __init__(self, enabled: bool = False, evaluator: CandidateFilter | None = None):
        self.enabled = enabled
        self.evaluator = evaluator

    def evaluate(self, direction: Decision, features: Features) -> AIResult:
        if not self.enabled:
            return AIResult(AIDecision.DISABLED, None, "AI_DISABLED")
        if self.evaluator is None:
            return AIResult(AIDecision.SKIP, None, "AI_RULE_NOT_CONFIGURED")
        try:
            result = self.evaluator.evaluate(direction, features)
            if result.decision not in (AIDecision.ALLOW, AIDecision.SKIP):
                raise ValueError("invalid decision")
            if result.confidence is not None and not 0 <= result.confidence <= 1:
                raise ValueError("invalid confidence")
            return result
        except Exception:
            return AIResult(AIDecision.SKIP, None, "AI_FILTER_ERROR")


def get_ai_filter() -> ConfigurableAIFilter:
    """FastAPI dependency boundary; replace or override this when installing custom AI rules."""
    from app.config import get_settings

    return ConfigurableAIFilter(enabled=get_settings().llm_filter_enabled)
