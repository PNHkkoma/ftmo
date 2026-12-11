"""Fit immutable per-symbol candidates; training success never promotes a model."""

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    log_loss,
    roc_auc_score,
)

from app.domain.instruments import get_instrument
from app.ml import FEATURE_SCHEMA_VERSION
from app.ml.calibration import calibrate_prefit
from app.ml.dataset import dataset_hash
from app.ml.features import CANDIDATE_SELECTION, MODEL_FEATURE_NAMES
from app.ml.runtime import runtime_versions
from app.ml.split import purged_event_split
from app.ml.train_lgbm import build_model as lgbm
from app.ml.train_xgb import build_model as xgb


def bounded_threads(value: int) -> int:
    if not 1 <= value <= 12:
        raise ValueError("training threads must be between 1 and 12")
    return min(value, os.cpu_count() or 1)


def _probability_metrics(labels, probabilities, baseline_probability: float) -> dict:
    # Freeze the reference forecast before the holdout starts.
    baseline = np.full(len(labels), baseline_probability)
    reference_brier = float(brier_score_loss(labels, baseline))
    model_brier = float(brier_score_loss(labels, probabilities))
    return {
        "prior_win_probability": baseline_probability,
        "prior_brier_score": reference_brier,
        "brier_skill_vs_prior": 1.0 - model_brier / reference_brier if reference_brier else None,
        "mean_probability_minus_win_rate": float(np.mean(probabilities) - np.mean(labels)),
        "roc_auc": float(roc_auc_score(labels, probabilities)),
        "average_precision": float(average_precision_score(labels, probabilities)),
        "log_loss": float(log_loss(labels, probabilities)),
        "brier_score": model_brier,
    }


def selected_trade_metrics(
    test: pd.DataFrame, primary, challenger, threshold=0.62, reward_r=0.60 / 0.45, *, rule_only=False
) -> dict:
    """Unseen chronological candidates, fixed threshold, non-overlapping trades.

    This is per-symbol OHLC evidence, not account-wide FTMO floating-equity replay.
    """
    if rule_only:
        allowed = np.ones(len(test), dtype=bool)
    else:
        allowed = (primary >= threshold) & (np.abs(primary - challenger) <= 0.12)
        if allowed.any():
            costs = test["decision_cost_r"].to_numpy(dtype=float)
            modeled_ev = primary * reward_r - (1 - primary) - costs
            allowed &= np.isfinite(costs) & (costs >= 0) & (modeled_ev >= 0.08)
    selected, next_available = [], None
    for offset, (_, row) in enumerate(test.iterrows()):
        if not allowed[offset] or (
            next_available is not None and row.timestamp < next_available
        ):
            continue
        selected.append(row)
        next_available = max(row.exit_time, row.timestamp + pd.Timedelta(hours=1))
    if not selected:
        return {
            "selected_trades": 0,
            "mean_net_r": None,
            "stress_1_5_mean_net_r": None,
            "stress_2_mean_net_r": None,
            "net_win_rate": None,
            "max_closed_drawdown_r": None,
        }
    trades = pd.DataFrame(selected)
    net = trades.net_r.to_numpy(dtype=float)
    cumulative = np.concatenate(([0.0], net.cumsum()))
    return {
        "selected_trades": len(trades),
        "mean_net_r": float(net.mean()),
        "stress_1_5_mean_net_r": float((trades.gross_r - 1.5 * trades.cost_r).mean()),
        "stress_2_mean_net_r": float((trades.gross_r - 2 * trades.cost_r).mean()),
        "net_win_rate": float((net > 0).mean()),
        "max_closed_drawdown_r": float(
            (np.maximum.accumulate(cumulative) - cumulative).max()
        ),
        "first_entry_utc": trades.timestamp.iloc[0].isoformat(),
        "last_exit_utc": trades.exit_time.iloc[-1].isoformat(),
    }


def train_candidate(
    dataset: Path,
    model_id: str,
    symbol: str,
    models_root: Path = Path("models"),
    threads: int = 8,
    commission_pips: float = 0.0,
    slippage_pips: float = 0.1,
    cost_model_confirmed: bool = False,
    tp_mult: float = 0.60,
    sl_mult: float = 0.45,
    max_bars: int = 32,
    commission_rate_per_side: float = 0.0,
) -> dict:
    get_instrument(symbol)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", model_id):
        raise ValueError("invalid model id")
    threads = bounded_threads(threads)
    if not np.isfinite([commission_pips, slippage_pips, tp_mult, sl_mult, commission_rate_per_side]).all():
        raise ValueError("invalid costs/barriers")
    if (min(commission_pips, slippage_pips) < 0 or min(tp_mult, sl_mult) <= 0
            or not 0 <= commission_rate_per_side <= .01):
        raise ValueError("invalid costs/barriers")
    data = pd.read_parquet(dataset).sort_values("timestamp").reset_index(drop=True)
    required = {
        "label",
        "timestamp",
        "label_end",
        "exit_time",
        "symbol",
        "side",
        "gross_r",
        "net_r",
        "cost_r",
    }
    if not required.union(MODEL_FEATURE_NAMES) <= set(data):
        raise ValueError(
            "DATASET_SCHEMA_MISMATCH: canonical v2.2 features and realized outcomes required"
        )
    if set(data.symbol) != {symbol} or not set(data.label) <= {
        "WIN",
        "LOSS",
        "TIMEOUT",
    }:
        raise ValueError("DATASET_SYMBOL_OR_LABEL_MISMATCH")
    if not set(data.side) <= {"BUY", "SELL"} or not np.array_equal(
        data.side_buy, (data.side == "BUY").astype(float)
    ):
        raise ValueError("DATASET_SIDE_FEATURE_MISMATCH")
    if len(data) < 600:
        raise ValueError("INSUFFICIENT_CANDIDATES: minimum 600 before temporal purging")
    if not np.isfinite(
        data[MODEL_FEATURE_NAMES + ["gross_r", "net_r", "cost_r"]].to_numpy(dtype=float)
    ).all():
        raise ValueError("NON_FINITE_TRAINING_DATA")
    if (data.cost_r < 0).any() or not np.allclose(
        data.net_r, data.gross_r - data.cost_r
    ):
        raise ValueError("INCONSISTENT_REALIZED_COSTS")
    if "decision_cost_r" in data:
        costs = data.decision_cost_r.to_numpy(dtype=float)
        if not np.isfinite(costs).all() or (costs < 0).any():
            raise ValueError("INVALID_DECISION_COST")
    elif commission_rate_per_side:
        raise ValueError("REBUILD_DATASET_FOR_DECISION_TIME_NOTIONAL_COST")
    else:
        # Older fixed-fee datasets contain the causal features needed for selection.
        atr = data.m15_atr14.where(data.m15_atr14 > 0)
        data["decision_cost_r"] = (
            data.spread_atr_ratio + (commission_pips + slippage_pips) * get_instrument(symbol).pip_size / atr
        ) / sl_mult
    train, calibration, test = purged_event_split(data)
    for name, part, minimum in (
        ("train", train, 300),
        ("calibration", calibration, 80),
        ("test", test, 100),
    ):
        labels = (part.label == "WIN").astype(int)
        if (
            len(part) < minimum
            or labels.nunique() < 2
            or labels.value_counts().min() < 20
        ):
            raise ValueError(f"INSUFFICIENT_{name.upper()}_ROWS_OR_CLASSES")
    target_train, target_calibration, target_test = (
        (part.label == "WIN").astype(int) for part in (train, calibration, test)
    )
    primary_base = lgbm(n_jobs=threads).fit(train[MODEL_FEATURE_NAMES], target_train)
    primary = calibrate_prefit(
        primary_base, calibration[MODEL_FEATURE_NAMES], target_calibration
    )
    challenger_base = xgb(n_jobs=threads).fit(train[MODEL_FEATURE_NAMES], target_train)
    challenger = calibrate_prefit(
        challenger_base, calibration[MODEL_FEATURE_NAMES], target_calibration
    )
    probabilities = [
        model.predict_proba(test[MODEL_FEATURE_NAMES])[:, 1]
        for model in (primary, challenger)
    ]
    if not all(np.isfinite(value).all() for value in probabilities):
        raise ValueError("NON_FINITE_MODEL_PROBABILITIES")
    selected = selected_trade_metrics(test, *probabilities, reward_r=tp_mult / sl_mult)
    metrics = {
        "train_rows": len(train),
        "calibration_rows": len(calibration),
        "holdout_rows": len(test),
        "purged_rows": len(data) - len(train) - len(calibration) - len(test),
        "train_last_label_end": train.label_end.max().isoformat(),
        "calibration_start": calibration.timestamp.min().isoformat(),
        "calibration_last_label_end": calibration.label_end.max().isoformat(),
        "test_start": test.timestamp.min().isoformat(),
        "test_end": test.label_end.max().isoformat(),
        "calibration_method": "sigmoid",
        "fixed_threshold": 0.62,
        "primary": _probability_metrics(target_test, probabilities[0], float(target_calibration.mean())),
        "challenger": _probability_metrics(target_test, probabilities[1], float(target_calibration.mean())),
        "mean_absolute_disagreement": float(
            np.abs(probabilities[0] - probabilities[1]).mean()
        ),
        "selected_strategy": selected,
    }
    if symbol == "BTCUSD":
        metrics["rule_only_ohlc_reference"] = selected_trade_metrics(
            test, *probabilities, reward_r=tp_mult / sl_mult, rule_only=True
        )
    blockers = [
        "WALK_FORWARD_NOT_COMPLETED",
        "PORTFOLIO_RISK_REPLAY_NOT_COMPLETED",
        "SHADOW_FORWARD_EVIDENCE_MISSING",
        "BID_ASK_BARRIER_PARITY_UNVALIDATED",
        "ROLLOVER_SWAP_COSTS_UNVALIDATED",
    ]
    if not cost_model_confirmed:
        blockers.append("COST_MODEL_UNCONFIRMED")
    if symbol == "BTCUSD":
        blockers.append("BTC_HISTORICAL_DST_PARITY_UNVALIDATED")
        blockers.append("BTC_HISTORICAL_SESSION_AND_MAINTENANCE_PARITY_UNVALIDATED")
    if selected["selected_trades"] < 300:
        blockers.append("INSUFFICIENT_SELECTED_HOLDOUT_TRADES")
    if selected["mean_net_r"] is None or selected["mean_net_r"] <= 0:
        blockers.append("HOLDOUT_EXPECTANCY_NOT_POSITIVE")
    if selected["stress_2_mean_net_r"] is None or selected["stress_2_mean_net_r"] <= 0:
        blockers.append("DOUBLE_COST_STRESS_NOT_POSITIVE")
    eligibility = {
        "eligible_for_demo": False,
        "blockers": blockers,
        "status": "RESEARCH_CANDIDATE_ONLY",
    }
    root = models_root / symbol / "challengers" / model_id
    root.mkdir(parents=True, exist_ok=False)
    artifact = root / "bundle.joblib"
    parameters = {"tp_mult": tp_mult, "sl_mult": sl_mult, "max_bars": max_bars}
    selection = {
        **CANDIDATE_SELECTION,
        "max_spread_pips": get_instrument(symbol).max_spread_pips,
    }
    joblib.dump(
        {
            "model": primary,
            "challenger": challenger,
            "features": MODEL_FEATURE_NAMES,
            "symbol": symbol,
            "label_parameters": parameters,
            "commission_pips": commission_pips,
            "slippage_pips": slippage_pips,
            "commission_rate_per_side": commission_rate_per_side,
            "candidate_selection": selection,
        },
        artifact,
        compress=3,
    )
    digest = dataset_hash(artifact)
    evaluation = {
        "model_id": model_id,
        "symbol": symbol,
        "model_hash": digest,
        "metrics": metrics,
        "eligibility": eligibility,
        "runtime_versions": runtime_versions(),
        "assumptions": {
            "fill_model": "next_bar_bid_reference_OHLC_same_bar_stop_first_adverse_gap_stop",
            "costs": "historical_spread_plus_fixed_costs_plus_entry_and_exit_notional_commission",
            "commission_rate_per_side": commission_rate_per_side,
            "cost_model_confirmed": cost_model_confirmed,
            "not_proven": [
                "tick_fill_accuracy",
                "news_and_portfolio_risk_replay",
                "future_profitability",
            ],
        },
    }
    report = root / "evaluation.json"
    report.write_text(
        json.dumps(evaluation, indent=2, allow_nan=False), encoding="utf-8"
    )
    try:
        git = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False
        ).stdout.strip()
    except OSError:
        git = ""
    meta = {
        "model_id": model_id,
        "symbol": symbol,
        "model_type": "lightgbm+xgboost",
        "artifact": "bundle.joblib",
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "threshold": 0.62,
        "model_hash": digest,
        "dataset_hash": dataset_hash(dataset),
        "git_commit": git,
        "metrics": metrics,
        "eligibility": eligibility,
        "label_parameters": parameters,
        "candidate_selection": selection,
        "evaluation_report": "evaluation.json",
        "evaluation_hash": dataset_hash(report),
        "training_threads": threads,
        "runtime_versions": evaluation["runtime_versions"],
    }
    (root / "metadata.json").write_text(
        json.dumps(meta, indent=2, allow_nan=False), encoding="utf-8"
    )
    return {"candidate_path": str(root), **meta}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--model-id", required=True)
    parser.add_argument(
        "--symbol", default="EURUSD", choices=["EURUSD", "USDJPY", "XAUUSD", "BTCUSD"]
    )
    parser.add_argument("--models-root", type=Path, default=Path("models"))
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--commission-pips", type=float, default=0)
    parser.add_argument("--slippage-pips", type=float, default=0.1)
    parser.add_argument("--cost-model-confirmed", action="store_true")
    args = parser.parse_args()
    result = train_candidate(
        args.dataset,
        args.model_id,
        args.symbol,
        args.models_root,
        args.threads,
        args.commission_pips,
        args.slippage_pips,
        args.cost_model_confirmed,
    )
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
