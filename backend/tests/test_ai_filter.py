from test_strategy import bullish_features

from app.domain.enums import AIDecision, Decision
from app.services.ai_filter import ConfigurableAIFilter


def test_disabled_ai_is_prompt_free_pass_through():
    result = ConfigurableAIFilter(enabled=False).evaluate(Decision.BUY, bullish_features())
    assert result.decision == AIDecision.DISABLED


def test_enabled_but_unconfigured_ai_fails_closed():
    result = ConfigurableAIFilter(enabled=True).evaluate(Decision.BUY, bullish_features())
    assert result.decision == AIDecision.SKIP
    assert result.reason_code == "AI_RULE_NOT_CONFIGURED"
