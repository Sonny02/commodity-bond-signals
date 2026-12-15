"""Commodity-to-Fixed-Income Quantamental Signal System package."""

from signal_system.evaluation import (
    HY_OAS_KILL_BPS,
    PERSISTENCE_DAYS,
    SUPERCORE_KILL_PCT,
    ZSCORE_THRESHOLD,
    build_trade_matrix,
    classify_regime,
    compute_composite_factors,
    evaluate_daily_alerts,
    evaluate_dual_gate,
    evaluate_kill_criteria,
    evaluate_payload,
)

__all__ = [
    "HY_OAS_KILL_BPS",
    "PERSISTENCE_DAYS",
    "SUPERCORE_KILL_PCT",
    "ZSCORE_THRESHOLD",
    "build_trade_matrix",
    "classify_regime",
    "compute_composite_factors",
    "evaluate_daily_alerts",
    "evaluate_dual_gate",
    "evaluate_kill_criteria",
    "evaluate_payload",
]
