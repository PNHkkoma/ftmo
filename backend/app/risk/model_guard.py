from app.domain.enums import ExecutionMode


def model_allowed(settings, prediction, symbol: str | None = None) -> tuple[bool, str]:
    if not settings.ml_enabled:
        if settings.execution_mode not in {ExecutionMode.DRY_RUN, ExecutionMode.SHADOW}:
            return False, "ML_REQUIRED_FOR_AUTO"
        return True, "ML_DISABLED"
    if prediction is None:
        return (
            (True, "MODEL_SHADOW_UNAVAILABLE")
            if settings.execution_mode in {ExecutionMode.DRY_RUN, ExecutionMode.SHADOW}
            else (False, "MODEL_UNAVAILABLE")
        )
    if settings.execution_mode == ExecutionMode.DEMO_AUTO:
        try:
            from app.ml.registry import evidence_readiness

            blockers = evidence_readiness(settings.model_registry_path, symbol or settings.symbol)
        except (OSError, ValueError, KeyError, TypeError):
            return False, "MODEL_VALIDATION_EVIDENCE_INVALID"
        if blockers:
            return False, blockers[0]
    return True, "MODEL_OK"
