"""Deterministic signal evaluation, regime classification, kill criteria, and alert dedup."""

from __future__ import annotations

from typing import Any

ZSCORE_THRESHOLD = 1.25
PERSISTENCE_DAYS = 10
HY_OAS_KILL_BPS = 75.0
SUPERCORE_KILL_PCT = 4.0


def compute_composite_factors(components: dict[str, Any]) -> dict[str, float]:
    """Compute orthogonal Demand and Cost-Push impulse composites from component Z-scores."""
    z_bdi = float(components.get("z_bdi", 0.0) or 0.0)
    z_cg = float(components.get("z_copper_gold", 0.0) or 0.0)
    z_crack = float(components.get("z_crack", 0.0) or 0.0)
    z_crude = float(components.get("z_crude", 0.0) or 0.0)
    z_rbob = float(components.get("z_rbob", 0.0) or 0.0)
    z_freight = float(components.get("z_freight", 0.0) or 0.0)
    z_grains = float(components.get("z_grains", 0.0) or 0.0)
    z_pork = float(components.get("z_pork", 0.0) or 0.0)

    i_demand = round(0.40 * z_bdi + 0.35 * z_cg + 0.25 * z_crack, 2)
    i_costpush = round(
        0.35 * z_crude
        + 0.20 * z_rbob
        + 0.20 * z_freight
        + 0.15 * z_grains
        + 0.10 * z_pork,
        2,
    )
    stagflation_spread = round(i_costpush - i_demand, 2)
    return {
        "i_demand": i_demand,
        "i_costpush": i_costpush,
        "stagflation_spread": stagflation_spread,
    }


def classify_regime(i_demand: float, i_costpush: float) -> dict[str, str]:
    """Classify the 2D macro quadrant and primary fixed-income curve posture."""
    if i_demand >= 0.5 and i_costpush >= 0.5:
        return {
            "id": "DEMAND_REFLATION",
            "name_en": "Demand-Pull Reflation",
            "name_zh": "需求拉动型再通胀",
            "label": "Demand-Pull Reflation | 需求拉动型再通胀",
            "curve_trade": "Bear Flattener (2s10s) + Long TIPS + Overweight HY",
        }
    if i_costpush >= 0.5 and i_demand < 0.5:
        return {
            "id": "COST_PUSH_STAGFLATION",
            "name_en": "Cost-Push Stagflation Shock",
            "name_zh": "供给冲击型滞胀",
            "label": "Cost-Push Stagflation Shock | 供给冲击型滞胀",
            "curve_trade": "Bear Steepener (5s30s) + Cut 10Y-30Y Nominal + Long TIPS",
        }
    if i_demand <= -0.5 and i_costpush <= -0.5:
        return {
            "id": "SYNC_DEFLATION",
            "name_en": "Synchronized Disinflationary Slowdown",
            "name_zh": "总需求萎缩与通缩回落",
            "label": "Synchronized Disinflationary Slowdown | 总需求萎缩与通缩回落",
            "curve_trade": "Bull Steepener + Long 10Y/30Y UST & CGB + Short HY Energy",
        }
    if i_demand >= 0.5 and i_costpush <= -0.5:
        return {
            "id": "GOLDILOCKS_DISINFLATION",
            "name_en": "Goldilocks Disinflation",
            "name_zh": "温和增长与商品通缩",
            "label": "Goldilocks Disinflation | 温和增长与商品通缩",
            "curve_trade": "5Y Belly Carry + Tighter Credit + Short Front Breakevens",
        }
    return {
        "id": "NEUTRAL_CARRY",
        "name_en": "Neutral Carry Regime",
        "name_zh": "中性票息震荡区间",
        "label": "Neutral Carry Regime | 中性票息震荡区间",
        "curve_trade": "Harvest Carry & T1 Pre-CPI Only",
    }


def evaluate_kill_criteria(i_costpush: float, gates: dict[str, Any]) -> list[dict[str, Any]]:
    """Evaluate all four mandatory Kill Criteria circuit breakers."""
    hy_chg = float(gates.get("hy_oas_1m_chg_bps", 0.0) or 0.0)
    sovereign = bool(gates.get("sovereign_intervention", False))
    supercore = float(gates.get("supercore_yoy_pct", 0.0) or 0.0)
    crude_spread = float(gates.get("crude_1m_6m_spread", 0.0) or 0.0)

    c1_hit = hy_chg >= HY_OAS_KILL_BPS
    c2_hit = sovereign
    c3_hit = supercore >= SUPERCORE_KILL_PCT and i_costpush < -0.5
    c4_hit = i_costpush >= ZSCORE_THRESHOLD and crude_spread < 0.0

    return [
        {
            "id": "CREDIT_CRISIS",
            "name": "1. Credit / Liquidity Crisis",
            "rule": f"HY OAS 1M Δ >= +{HY_OAS_KILL_BPS:.0f} bps",
            "triggered": c1_hit,
            "detail": f"HY OAS 1M change is {hy_chg:+.1f} bps (limit +{HY_OAS_KILL_BPS:.0f} bps).",
            "action": "Flight-to-Quality overrides inflation; buy sovereign duration.",
        },
        {
            "id": "SOVEREIGN_INTERVENTION",
            "name": "2. Sovereign Intervention",
            "rule": "SPR / Pork Reserve / Export Ban",
            "triggered": c2_hit,
            "detail": (
                "Active sovereign supply intervention flagged."
                if c2_hit
                else "No sovereign supply intervention active."
            ),
            "action": "Administrative break in pass-through; neutralize signal.",
        },
        {
            "id": "SUPERCORE_DECOUPLING",
            "name": "3. Supercore Decoupling",
            "rule": f"Supercore >= {SUPERCORE_KILL_PCT:.1f}% while Cost < -0.5σ",
            "triggered": c3_hit,
            "detail": f"US Supercore Services YoY is {supercore:.1f}% with Cost-Push {i_costpush:+.2f}σ.",
            "action": "Sticky wages box Fed in; do NOT aggressively long 2Y UST.",
        },
        {
            "id": "CONTANGO_REJECTION",
            "name": "4. Contango Rejection",
            "rule": f"Cost >= +{ZSCORE_THRESHOLD:.2f}σ & Crude Spread < $0",
            "triggered": c4_hit,
            "detail": f"Cost-Push {i_costpush:+.2f}σ with Crude 1M-6M spread at ${crude_spread:+.2f}/bbl.",
            "action": "No physical tightness; fade bond sell-off.",
        },
    ]


def evaluate_dual_gate(
    i_demand: float,
    i_costpush: float,
    gates: dict[str, Any],
    any_kill: bool,
) -> dict[str, Any]:
    """Evaluate Dual-Gate magnitude (|Z| >= 1.25) and persistence (>= 10d)."""
    max_abs_z = round(max(abs(i_demand), abs(i_costpush)), 2)
    persistence_days = int(gates.get("persistence_days", 0) or 0)
    active = (max_abs_z >= ZSCORE_THRESHOLD) and (persistence_days >= PERSISTENCE_DAYS)

    if any_kill:
        status = "OVERRIDDEN"
        label = "OVERRIDDEN (KILL ACTIVE)"
    elif active:
        status = "HIGH_CONVICTION"
        label = f"HIGH CONVICTION ({persistence_days}d)"
    else:
        status = "TACTICAL_WATCHLIST"
        label = f"TACTICAL / WATCHLIST ({persistence_days}d)"

    return {
        "max_abs_z": max_abs_z,
        "persistence_days": persistence_days,
        "threshold_sigma": ZSCORE_THRESHOLD,
        "threshold_days": PERSISTENCE_DAYS,
        "active": active,
        "status": status,
        "label": label,
    }


def build_trade_matrix(
    payload: dict[str, Any],
    regime: dict[str, str],
    any_kill: bool,
    i_costpush: float,
) -> list[dict[str, str]]:
    """Build T1-T4 horizon-segmented fixed-income trade guidance."""
    gates = payload.get("gates") or {}
    base_sim = payload.get("base_effect_sim") or {}
    rbob = base_sim.get("rbob") or {}
    rbob_spot = float(rbob.get("spot", 0.0) or 0.0)
    rbob_base_1m = float(rbob.get("base_1m", 0.0) or 0.0)
    rbob_1m_yoy = ((rbob_spot / rbob_base_1m) - 1.0) * 100.0 if rbob_base_1m > 0 else 0.0

    crude_spread = float(gates.get("crude_1m_6m_spread", 0.0) or 0.0)
    sow_yoy = float(gates.get("china_sow_yoy_pct", 0.0) or 0.0)

    if any_kill:
        t1_sig = "NEUTRAL (Kill Override)"
        t2_sig = "OVERRIDE — Wait for Clarity"
        t3_sig = "FLIGHT TO QUALITY — Long UST Belly / Short HY"
    else:
        if rbob_1m_yoy > 10.0:
            t1_sig = f"LONG 2Y TIPS Breakevens (RBOB +1M YoY +{rbob_1m_yoy:.1f}%)"
        elif rbob_1m_yoy < -10.0:
            t1_sig = f"SHORT 2Y TIPS Breakevens (Base Drag {rbob_1m_yoy:.1f}%)"
        else:
            t1_sig = "NEUTRAL — Trade Carry"

        if i_costpush >= ZSCORE_THRESHOLD and crude_spread > 0.0:
            t2_sig = "PAY Front-End Rates / Short 2Y UST (Sticky Goods Pass-Through)"
        elif i_costpush <= -ZSCORE_THRESHOLD:
            t2_sig = "RECEIVE 2Y UST / Long SOFR Futures"
        else:
            t2_sig = "NEUTRAL — Monitor WCI Freight Z"

        t3_sig = regime["curve_trade"]

    if sow_yoy > 1.0:
        t4_sig = f"LONG 10Y/30Y CGB (Sow YoY +{sow_yoy}% caps CPI 8–12M out)"
    elif sow_yoy < -3.0:
        t4_sig = f"CAUTIOUS 30Y CGB (Sow YoY {sow_yoy}% -> Hog Reflation)"
    else:
        t4_sig = f"NEUTRAL CGB Duration (Balanced Sow YoY {sow_yoy}%)"

    return [
        {
            "horizon": "T1: Pre-CPI (2–6W)",
            "lead_lag": "2–4 Weeks",
            "drivers": "RBOB Gas, Brent Spot, China Hog",
            "signal": t1_sig,
            "expression": "2Y TIPS Breakevens / CPI Swaps",
        },
        {
            "horizon": "T2: Policy Path (1–3M)",
            "lead_lag": "1–2 Quarters",
            "drivers": "WCI/SCFI Freight, Crude Spread, Crack",
            "signal": t2_sig,
            "expression": "SOFR Futures / 2Y UST / 2s10s",
        },
        {
            "horizon": "T3: Curve & Credit (3–9M)",
            "lead_lag": "3–9 Months",
            "drivers": "BDI, Cu/Au, CBOT Corn & Soy",
            "signal": t3_sig,
            "expression": "UST 5s30s / HY Energy / EM RV",
        },
        {
            "horizon": "T4: China CGB (6–12M)",
            "lead_lag": "8–12 Months",
            "drivers": "China Breeding Sow YoY, Hog-Grain",
            "signal": t4_sig,
            "expression": "10Y/30Y CGB Futures (T / TL)",
        },
    ]


def evaluate_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Run full deterministic signal evaluation on a dashboard payload."""
    components = payload.get("components") or {}
    gates = payload.get("gates") or {}
    factors = compute_composite_factors(components)
    regime = classify_regime(factors["i_demand"], factors["i_costpush"])
    kill_criteria = evaluate_kill_criteria(factors["i_costpush"], gates)
    active_kills = [k for k in kill_criteria if k["triggered"]]
    any_kill = len(active_kills) > 0
    dual_gate = evaluate_dual_gate(
        factors["i_demand"], factors["i_costpush"], gates, any_kill
    )
    trade_matrix = build_trade_matrix(
        payload, regime, any_kill, factors["i_costpush"]
    )

    if any_kill:
        severity = "RED"
    elif dual_gate["active"] or regime["id"] == "COST_PUSH_STAGFLATION":
        severity = "AMBER"
    else:
        severity = "GREEN"

    return {
        "as_of_date": payload.get("as_of_date", ""),
        "factors": factors,
        "regime": regime,
        "kill_criteria": kill_criteria,
        "active_kills": active_kills,
        "any_kill": any_kill,
        "dual_gate": dual_gate,
        "trade_matrix": trade_matrix,
        "severity": severity,
    }


def evaluate_daily_alerts(
    evaluation: dict[str, Any],
    previous_state: dict[str, Any] | None,
) -> dict[str, Any]:
    """Determine if daily email alerts should fire and compute deduped next state."""
    reasons: list[dict[str, str]] = []
    regime = evaluation.get("regime") or {}
    regime_id = str(regime.get("id", "NEUTRAL_CARRY"))
    dual_gate = evaluation.get("dual_gate") or {}
    factors = evaluation.get("factors") or {}
    as_of_date = str(evaluation.get("as_of_date", ""))

    for kill in evaluation.get("active_kills") or []:
        reasons.append(
            {
                "id": f"kill:{kill['id']}",
                "kind": "KILL_CRITERION",
                "title": f"Kill Criterion Triggered — {kill['name']}",
                "detail": f"{kill['detail']} Action: {kill['action']}",
            }
        )

    if dual_gate.get("status") == "HIGH_CONVICTION":
        reasons.append(
            {
                "id": f"dual_gate:{regime_id}",
                "kind": "DUAL_GATE",
                "title": f"Dual-Gate High Conviction Active — {regime.get('name_en', regime_id)}",
                "detail": (
                    f"Max |Z| = {dual_gate.get('max_abs_z'):.2f}σ (>= {ZSCORE_THRESHOLD:.2f}σ) "
                    f"persisted for {dual_gate.get('persistence_days')} trading days "
                    f"(I_Demand {factors.get('i_demand', 0.0):+.2f}σ, "
                    f"I_CostPush {factors.get('i_costpush', 0.0):+.2f}σ)."
                ),
            }
        )

    prev_regime_id = (
        str(previous_state.get("last_regime_id", "")).strip()
        if isinstance(previous_state, dict)
        else ""
    )
    if prev_regime_id and prev_regime_id != regime_id:
        reasons.append(
            {
                "id": f"regime_flip:{prev_regime_id}->{regime_id}",
                "kind": "REGIME_FLIP",
                "title": f"Macro Regime Flip: {prev_regime_id} -> {regime_id}",
                "detail": (
                    f"Active quadrant shifted to {regime.get('label', regime_id)} "
                    f"(I_Demand {factors.get('i_demand', 0.0):+.2f}σ, "
                    f"I_CostPush {factors.get('i_costpush', 0.0):+.2f}σ)."
                ),
            }
        )

    current_persistent_ids = sorted(
        r["id"] for r in reasons if r["kind"] != "REGIME_FLIP"
    )
    has_regime_flip = any(r["kind"] == "REGIME_FLIP" for r in reasons)
    prev_persistent_ids = (
        sorted(str(item) for item in previous_state.get("last_alert_ids", []))
        if isinstance(previous_state, dict)
        and isinstance(previous_state.get("last_alert_ids"), list)
        else []
    )

    should_email = bool(reasons) and (
        has_regime_flip or current_persistent_ids != prev_persistent_ids
    )
    suppressed_duplicate = bool(reasons) and not should_email

    return {
        "should_email": should_email,
        "suppressed_duplicate": suppressed_duplicate,
        "reasons": reasons,
        "current_alert_ids": current_persistent_ids,
        "next_state": {
            "last_regime_id": regime_id,
            "last_alert_ids": current_persistent_ids,
            "updated_at": as_of_date,
        },
    }
