from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import joblib
import numpy as np
import pandas as pd

from app.domain.instruments import get_instrument
from app.ml.features import WINDOWS, FeatureVector
from app.ml.registry import load_champion
from app.ml.runtime import validate_runtime_versions
from app.ml.trade_costs import estimate_entry_cost_r


@dataclass(frozen=True)
class Prediction:
    model_id: str
    p_win: float
    challenger_p_win: float | None
    expected_value_r: float
    model_threshold: float


@lru_cache(maxsize=6)
def _load_bundle(path: str, digest: str):
    # Digest is part of the cache key: promotion cannot reuse a stale cached model.
    return joblib.load(path)


def score(
    features: FeatureVector, settings, symbol: str | None = None, side: str | None = None, *,
    entry_price: float | None = None,
) -> Prediction:
    if features.history_lengths is None or any(
        features.history_lengths.get(timeframe, 0) < minimum for timeframe, minimum in WINDOWS.items()
    ):
        raise ValueError("MODEL_FEATURE_HISTORY_TOO_SHORT")
    symbol = symbol or settings.symbol
    artifact = load_champion(settings.model_registry_path, symbol=symbol)
    validate_runtime_versions(artifact.runtime_versions)
    if datetime.now(timezone.utc) - artifact.created_at > timedelta(days=settings.max_model_age_days):
        raise ValueError("MODEL_STALE")
    bundle = _load_bundle(str(artifact.path), artifact.model_hash)
    if bundle.get("symbol") != symbol:
        raise ValueError("MODEL_SYMBOL_MISMATCH")
    if side not in {"BUY", "SELL"}:
        raise ValueError("MODEL_SIDE_REQUIRED")
    values = {**features.values, "side_buy": float(side == "BUY")}
    columns = bundle["features"]
    if set(columns) - set(values) or "side_buy" not in columns:
        raise ValueError("MISSING_FEATURE")
    vector = pd.DataFrame([[values[name] for name in columns]], columns=columns)
    p_win = float(bundle["model"].predict_proba(vector)[0, 1])
    challenger = None
    if bundle.get("challenger") is not None:
        challenger = float(bundle["challenger"].predict_proba(vector)[0, 1])
    if not np.isfinite(p_win) or not 0 <= p_win <= 1:
        raise ValueError("INVALID_MODEL_PROBABILITY")
    if challenger is None or not np.isfinite(challenger) or not 0 <= challenger <= 1:
        raise ValueError("INVALID_CHALLENGER_PROBABILITY")
    params = bundle.get("label_parameters", {})
    tp_mult, sl_mult = settings.label_tp_atr_mult, settings.label_sl_atr_mult
    if params.get("tp_mult") != tp_mult or params.get("sl_mult") != sl_mult:
        raise ValueError("MODEL_BARRIER_SETTINGS_MISMATCH")
    if params.get("max_bars") != settings.label_max_bars:
        raise ValueError("MODEL_HORIZON_SETTINGS_MISMATCH")
    selection = bundle.get("candidate_selection", {})
    for name in ("entry_start_utc", "entry_end_utc", "friday_entry_cutoff_utc"):
        if selection.get(name) != getattr(settings, name).strftime("%H:%M"):
            raise ValueError("MODEL_SESSION_SETTINGS_MISMATCH")
    instrument = get_instrument(symbol)
    cap = settings.max_spread_pips if symbol == "EURUSD" else instrument.max_spread_pips
    if (
        selection.get("max_spread_atr_ratio") != settings.max_spread_atr_ratio
        or selection.get("max_spread_pips") != cap
    ):
        raise ValueError("MODEL_SPREAD_SETTINGS_MISMATCH")
    if symbol == "BTCUSD" and "commission_rate_per_side" not in bundle:
        raise ValueError("MODEL_COMMISSION_RATE_MISSING")
    commission = float(bundle.get("commission_pips", 0))
    slippage = float(bundle.get("slippage_pips", 0))
    spread = features.values["spread_pips"]
    if not np.isfinite([spread, commission, slippage]).all() or min(spread, commission, slippage) < 0:
        raise ValueError("INVALID_MODEL_COST")
    costs_r = estimate_entry_cost_r(
        entry_price=entry_price,
        side=side,
        atr=features.values["m15_atr14"],
        tp_mult=tp_mult,
        sl_mult=sl_mult,
        fixed_cost_price=(spread + commission + slippage) * instrument.pip_size,
        commission_rate_per_side=float(bundle.get("commission_rate_per_side", 0)),
    )
    ev = p_win * (tp_mult / sl_mult) - (1 - p_win) - costs_r
    return Prediction(artifact.model_id, p_win, challenger, ev, artifact.threshold)


def accepts(prediction: Prediction, settings) -> bool:
    challenger = prediction.challenger_p_win
    return bool(
        challenger is not None
        and 0 <= challenger <= 1
        and 0 < prediction.model_threshold < 1
        and prediction.model_threshold <= prediction.p_win <= 1
        and prediction.p_win >= settings.min_model_pwin
        and np.isfinite(prediction.expected_value_r)
        and prediction.expected_value_r >= settings.min_expected_value_r
        and abs(prediction.p_win - challenger) <= settings.max_model_disagreement
    )
