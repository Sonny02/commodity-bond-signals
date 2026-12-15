#!/usr/bin/env python3
"""
Commodity-to-Fixed-Income Quantamental Signal Engine
大宗商品—债券定价高频量化基本面信号引擎

Zero paid API keys required. Pulls:
  - Public FRED CSV endpoints (UST 2Y/10Y/30Y, 5Y/10Y TIPS Breakevens, 5Y5Y Fwd, HY OAS, WTI/Brent, Gas)
  - Yahoo Finance futures (Brent, WTI, RBOB, Heating Oil, Corn, Soy, Copper, Gold, BDRY, Lean Hogs)
  - Weekly/Monthly physical telemetry from manual_physical_inputs.csv (BDI, WCI/SCFI, China Hog/Sow, 1M-6M Crude Spread)

Modes:
  --mode daily        Daily signal refresh + dashboard JSON/MD/history + deduped alert email (zero LLM calls)
  --mode weekly       Full weekly desk HTML report + optional Qwen/Gemini synthesis + email delivery
  --mode alert-check  Silent threshold/flip check only (zero LLM calls)
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import io
import json
import os
from pathlib import Path
import sys
import time
from typing import Any, Optional

from dotenv import load_dotenv
import requests

from signal_system.emailer import send_email_report
from signal_system.evaluation import (
    ZSCORE_THRESHOLD,
    evaluate_daily_alerts,
    evaluate_payload,
)
from signal_system.llm_synthesis import generate_llm_desk_synthesis
from signal_system.report_html import build_alert_html_report, build_weekly_html_report

# Ensure UTF-8 console output on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
REPORTS_DIR = PROJECT_DIR / "reports"
SIGNAL_HISTORY_JSON = DATA_DIR / "signal_history.json"
ALERT_STATE_FILE = DATA_DIR / "alert_state.json"
DEFAULT_DASHBOARD_URL = "https://sonny02.github.io/commodity-bond-signals/"

load_dotenv(PROJECT_DIR / ".env")
_global_skill_env = Path.home() / ".gemini" / "config" / "skills" / "qwen-worker" / ".env"
if _global_skill_env.exists():
    load_dotenv(_global_skill_env, override=False)

# ------------------------------------------------------------------------------
# CONFIGURATION
# ------------------------------------------------------------------------------
LOOKBACK_YEARS = 5
ZSCORE_WINDOW_DAYS = 756  # ~3 trading years

FRED_SERIES = {
    "UST_2Y": "DGS2",
    "UST_10Y": "DGS10",
    "UST_30Y": "DGS30",
    "BEI_5Y": "T5YIE",
    "BEI_10Y": "T10YIE",
    "FWD_5Y5Y": "T5YIFR",
    "HY_OAS": "BAMLH0A0HYM2",
    "WTI_SPOT": "DCOILWTICO",
    "BRENT_SPOT": "DCOILBRENTEU",
    "US_GAS_RETAIL": "GASREGW",
}

YF_TICKERS = {
    "WTI_FUT": "CL=F",
    "BRENT_FUT": "BZ=F",
    "RBOB_FUT": "RB=F",
    "HO_FUT": "HO=F",
    "CORN_FUT": "ZC=F",
    "SOY_FUT": "ZS=F",
    "SOYMEAL_FUT": "ZM=F",
    "COPPER_FUT": "HG=F",
    "GOLD_FUT": "GC=F",
    "BDRY_PROXY": "BDRY",
    "LEAN_HOG_FUT": "HE=F",
}


def _require_pandas_numpy():
    import numpy as np
    import pandas as pd

    return np, pd


def fetch_fred_series(series_id: str, start_date: str, session: Optional[requests.Session] = None):
    _, pd = _require_pandas_numpy()
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}&cosd={start_date}"
    sess = session or requests.Session()
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            resp = sess.get(
                url,
                headers={
                    "User-Agent": "CommodityBondEngine/2.0 (Personal-Investment-OS)",
                    "Accept": "text/csv, */*",
                },
                timeout=45,
            )
            resp.raise_for_status()
            text = resp.text
            if not text or "<html" in text[:200].lower():
                raise ValueError(f"Unexpected non-CSV response from FRED for {series_id}")
            df = pd.read_csv(io.StringIO(text))
            date_col, val_col = df.columns[0], df.columns[1]
            df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
            df[val_col] = pd.to_numeric(df[val_col], errors="coerce")
            df = df.dropna(subset=[date_col]).set_index(date_col).sort_index()
            return df.loc[df.index >= pd.to_datetime(start_date), val_col].dropna()
        except Exception as exc:
            last_exc = exc
            if attempt == 0:
                time.sleep(2)
    print(f"[WARN] FRED fetch failed for {series_id}: {last_exc}", file=sys.stderr)
    return pd.Series(dtype=float)


def fetch_yf_series(tickers: dict[str, str], start_date: str):
    _, pd = _require_pandas_numpy()
    try:
        import yfinance as yf
    except ImportError:
        print("[WARN] yfinance not installed. Run: pip install yfinance", file=sys.stderr)
        return pd.DataFrame()

    raw: dict[str, Any] = {}
    for name, ticker in tickers.items():
        try:
            hist = yf.download(ticker, start=start_date, progress=False, auto_adjust=True)
            if hist is None or hist.empty:
                continue
            if isinstance(hist.columns, pd.MultiIndex):
                if "Close" in hist.columns.get_level_values(0):
                    close = hist.xs("Close", axis=1, level=0)
                else:
                    close = hist.iloc[:, 0]
            elif "Close" in hist.columns:
                close = hist["Close"]
            else:
                close = hist.iloc[:, 0]
            if isinstance(close, pd.DataFrame):
                close = close.iloc[:, 0]
            close = pd.to_numeric(close, errors="coerce").dropna()
            if not close.empty:
                raw[name] = close
        except Exception as exc:
            print(f"[WARN] Yahoo Finance fetch failed for {ticker}: {exc}", file=sys.stderr)
    return pd.DataFrame(raw)


def load_manual_physicals(path: str | Path = PROJECT_DIR / "manual_physical_inputs.csv"):
    _, pd = _require_pandas_numpy()
    p = Path(path)
    if not p.exists():
        print(f"[INFO] {p} not found. Proceeding with market-only series.")
        return pd.DataFrame()
    return pd.read_csv(p, parse_dates=["date"]).set_index("date").sort_index()


def build_master_dataset(manual_csv_path: str | Path = PROJECT_DIR / "manual_physical_inputs.csv"):
    _, pd = _require_pandas_numpy()
    start_date = (datetime.now(timezone.utc) - timedelta(days=365 * LOOKBACK_YEARS)).strftime("%Y-%m-%d")
    print(f"[INFO] Ingesting live market feeds since {start_date}...")

    fred_frames = {}
    with requests.Session() as sess:
        for name, sid in FRED_SERIES.items():
            s = fetch_fred_series(sid, start_date, session=sess)
            if not s.empty:
                fred_frames[name] = s
    df_fred = pd.DataFrame(fred_frames)
    df_yf = fetch_yf_series(YF_TICKERS, start_date)
    df_manual = load_manual_physicals(manual_csv_path)

    frames = [df for df in [df_fred, df_yf, df_manual] if not df.empty]
    if not frames:
        raise RuntimeError("No market data could be retrieved. Check internet access.")

    master = pd.concat(frames, axis=1).sort_index().resample("B").last().ffill()

    if {"COPPER_FUT", "GOLD_FUT"}.issubset(master.columns):
        master["COPPER_GOLD_RATIO"] = (master["COPPER_FUT"] / master["GOLD_FUT"].replace(0, float("nan"))) * 1000.0
    if {"RBOB_FUT", "HO_FUT", "WTI_FUT"}.issubset(master.columns):
        master["CRACK_321_USD"] = (2.0 * master["RBOB_FUT"] * 42.0 + master["HO_FUT"] * 42.0) / 3.0 - master["WTI_FUT"]
    if {"UST_10Y", "UST_2Y"}.issubset(master.columns):
        master["CURVE_2S10S_BPS"] = (master["UST_10Y"] - master["UST_2Y"]) * 100.0
    if {"UST_30Y", "UST_10Y"}.issubset(master.columns):
        master["CURVE_10S30S_BPS"] = (master["UST_30Y"] - master["UST_10Y"]) * 100.0
    if {"CORN_FUT", "SOY_FUT"}.issubset(master.columns):
        c_clean = master["CORN_FUT"].dropna()
        s_clean = master["SOY_FUT"].dropna()
        if not c_clean.empty and not s_clean.empty and c_clean.iloc[0] > 0 and s_clean.iloc[0] > 0:
            c0 = c_clean.iloc[0]
            s0 = s_clean.iloc[0]
            master["GRAIN_BASKET"] = 0.5 * (master["CORN_FUT"] / c0 * 100.0) + 0.5 * (master["SOY_FUT"] / s0 * 100.0)

    return master


def rolling_zscore(series, window: int = ZSCORE_WINDOW_DAYS):
    np, _ = _require_pandas_numpy()
    min_p = min(window, max(60, int(len(series.dropna()) * 0.4)))
    mean = series.rolling(window=window, min_periods=min_p).mean()
    std = series.rolling(window=window, min_periods=min_p).std()
    return (series - mean) / std.replace(0, np.nan)


def compute_factors(master):
    np, pd = _require_pandas_numpy()
    z = pd.DataFrame(index=master.index)

    bdi_col = "bdi_index" if "bdi_index" in master.columns and master["bdi_index"].dropna().shape[0] > 60 else "BDRY_PROXY"
    if bdi_col in master.columns:
        z["Z_BDI"] = rolling_zscore(master[bdi_col])
    if "COPPER_GOLD_RATIO" in master.columns:
        z["Z_COPPER_GOLD"] = rolling_zscore(master["COPPER_GOLD_RATIO"])
    if "CRACK_321_USD" in master.columns:
        z["Z_CRACK"] = rolling_zscore(master["CRACK_321_USD"])

    crude_col = "BRENT_FUT" if "BRENT_FUT" in master.columns else "WTI_SPOT"
    if crude_col in master.columns:
        z["Z_CRUDE"] = rolling_zscore(master[crude_col])
    if "RBOB_FUT" in master.columns:
        z["Z_RBOB"] = rolling_zscore(master["RBOB_FUT"])
    if "wci_composite_usd" in master.columns and master["wci_composite_usd"].dropna().shape[0] > 60:
        z["Z_FREIGHT"] = rolling_zscore(master["wci_composite_usd"])
    else:
        print("[INFO] Manual WCI series < 60 obs; renormalizing Cost-Push weights across available feeds.")
    if "GRAIN_BASKET" in master.columns:
        z["Z_GRAINS"] = rolling_zscore(master["GRAIN_BASKET"])

    pork_col = "china_hog_cny_kg" if "china_hog_cny_kg" in master.columns and master["china_hog_cny_kg"].dropna().shape[0] > 60 else "LEAN_HOG_FUT"
    if pork_col in master.columns:
        z["Z_PORK"] = rolling_zscore(master[pork_col])

    demand_weights = {"Z_BDI": 0.40, "Z_COPPER_GOLD": 0.35, "Z_CRACK": 0.25}
    cost_weights = {"Z_CRUDE": 0.35, "Z_RBOB": 0.20, "Z_FREIGHT": 0.20, "Z_GRAINS": 0.15, "Z_PORK": 0.10}

    def weighted_avg(df_z, weights: dict[str, float]):
        avail = {k: v for k, v in weights.items() if k in df_z.columns}
        if not avail:
            return pd.Series(0.0, index=df_z.index)
        num = sum(df_z[k].fillna(0) * w for k, w in avail.items())
        den = sum((~df_z[k].isna()).astype(float) * w for k, w in avail.items()).replace(0, np.nan)
        return num / den

    z["I_DEMAND"] = weighted_avg(z, demand_weights)
    z["I_COSTPUSH"] = weighted_avg(z, cost_weights)
    z["STAGFLATION_SPREAD"] = z["I_COSTPUSH"] - z["I_DEMAND"]
    return z


def count_persistence(series, threshold: float) -> int:
    clean = series.dropna()
    if clean.empty:
        return 0
    latest = float(clean.iloc[-1])
    if abs(latest) < threshold:
        return 0
    sign = 1 if latest > 0 else -1
    count = 0
    for val in reversed(clean.values):
        if (val * sign) >= threshold:
            count += 1
        else:
            break
    return count


def get_base_levels(series) -> dict[str, float]:
    """Extract current spot + prior-year comparison bases for +0M, +1M, +3M, +6M flat-price YoY."""
    _, pd = _require_pandas_numpy()
    clean = series.dropna()
    if clean.empty:
        return {"spot": 0.0, "base_0m": 1.0, "base_1m": 1.0, "base_3m": 1.0, "base_6m": 1.0}
    cur = float(clean.iloc[-1])
    dt = clean.index[-1]

    def val_at(target_dt) -> float:
        idx = clean.index.get_indexer([target_dt], method="nearest")[0]
        val = float(clean.iloc[idx])
        return round(val if val > 0 else 1.0, 2)

    return {
        "spot": round(cur, 2),
        "base_0m": val_at(dt - pd.DateOffset(years=1)),
        "base_1m": val_at(dt + pd.DateOffset(months=1) - pd.DateOffset(years=1)),
        "base_3m": val_at(dt + pd.DateOffset(months=3) - pd.DateOffset(years=1)),
        "base_6m": val_at(dt + pd.DateOffset(months=6) - pd.DateOffset(years=1)),
    }


def extract_live_payload(master, factors) -> dict[str, Any]:
    _, pd = _require_pandas_numpy()
    now_utc = datetime.now(timezone.utc)
    latest_dt = factors.index[-1].strftime("%Y-%m-%d")
    z_last = factors.iloc[-1]

    def safe_z(col: str, default: float = 0.0) -> float:
        return round(float(z_last[col]), 2) if col in z_last and not pd.isna(z_last[col]) else default

    def safe_raw(col: str, default: float) -> float:
        if col in master.columns and not master[col].dropna().empty:
            return round(float(master[col].dropna().iloc[-1]), 2)
        return default

    hy_1m_bps = 0.0
    if "HY_OAS" in master.columns and len(master["HY_OAS"].dropna()) > 22:
        hy = master["HY_OAS"].dropna()
        hy_1m_bps = round((float(hy.iloc[-1]) - float(hy.iloc[-22])) * 100.0, 1)

    persist = max(
        count_persistence(factors["I_DEMAND"], ZSCORE_THRESHOLD),
        count_persistence(factors["I_COSTPUSH"], ZSCORE_THRESHOLD),
    )

    brent_col = "BRENT_FUT" if "BRENT_FUT" in master.columns else "BRENT_SPOT"
    base_sim = {
        "brent": get_base_levels(master[brent_col]) if brent_col in master.columns else {"spot": 84.0, "base_0m": 74.5, "base_1m": 72.0, "base_3m": 79.5, "base_6m": 82.0},
        "rbob": get_base_levels(master["RBOB_FUT"]) if "RBOB_FUT" in master.columns else {"spot": 2.62, "base_0m": 2.25, "base_1m": 2.18, "base_3m": 2.52, "base_6m": 2.48},
        "grains": get_base_levels(master["GRAIN_BASKET"]) if "GRAIN_BASKET" in master.columns else {"spot": 112.0, "base_0m": 104.0, "base_1m": 101.5, "base_3m": 108.0, "base_6m": 106.5},
        "hog": get_base_levels(master["china_hog_cny_kg"]) if "china_hog_cny_kg" in master.columns else {"spot": 14.7, "base_0m": 16.8, "base_1m": 17.2, "base_3m": 15.9, "base_6m": 15.5},
    }

    return {
        "as_of_date": latest_dt,
        "generated_utc": now_utc.strftime("%Y-%m-%d %H:%M UTC"),
        "source_mode": "LIVE_PIPELINE",
        "components": {
            "z_bdi": safe_z("Z_BDI"),
            "z_copper_gold": safe_z("Z_COPPER_GOLD"),
            "z_crack": safe_z("Z_CRACK"),
            "z_crude": safe_z("Z_CRUDE"),
            "z_rbob": safe_z("Z_RBOB"),
            "z_freight": safe_z("Z_FREIGHT"),
            "z_grains": safe_z("Z_GRAINS"),
            "z_pork": safe_z("Z_PORK"),
        },
        "gates": {
            "persistence_days": int(persist),
            "crude_1m_6m_spread": safe_raw("crude_1m_6m_spread_usd", 1.85),
            "china_sow_yoy_pct": safe_raw("china_sow_yoy_pct", 1.8),
            "hy_oas_1m_chg_bps": hy_1m_bps,
            "supercore_yoy_pct": safe_raw("supercore_yoy_pct", 3.7),
            "sovereign_intervention": bool(safe_raw("sovereign_intervention_flag", 0.0) >= 1.0),
        },
        "bond_anchors": {
            "ust_2y": safe_raw("UST_2Y", 4.18),
            "ust_10y": safe_raw("UST_10Y", 4.42),
            "ust_30y": safe_raw("UST_30Y", 4.65),
            "bei_5y": safe_raw("BEI_5Y", 2.38),
            "bei_10y": safe_raw("BEI_10Y", 2.34),
            "fwd_5y5y": safe_raw("FWD_5Y5Y", 2.30),
            "hy_oas_level": safe_raw("HY_OAS", 3.25),
        },
        "base_effect_sim": base_sim,
    }


def build_sample_payload() -> dict[str, Any]:
    """Offline realistic baseline payload matching the exact live pipeline schema."""
    now_utc = datetime.now(timezone.utc)
    return {
        "as_of_date": now_utc.strftime("%Y-%m-%d"),
        "generated_utc": now_utc.strftime("%Y-%m-%d %H:%M UTC"),
        "source_mode": "SAMPLE_BASELINE",
        "components": {
            "z_bdi": -0.69,
            "z_copper_gold": -1.05,
            "z_crack": -0.27,
            "z_crude": 1.32,
            "z_rbob": 1.25,
            "z_freight": 1.51,
            "z_grains": 1.26,
            "z_pork": -0.71,
        },
        "gates": {
            "persistence_days": 12,
            "crude_1m_6m_spread": 3.35,
            "china_sow_yoy_pct": 1.8,
            "hy_oas_1m_chg_bps": 18.0,
            "supercore_yoy_pct": 3.7,
            "sovereign_intervention": False,
        },
        "bond_anchors": {
            "ust_2y": 4.18,
            "ust_10y": 4.42,
            "ust_30y": 4.65,
            "bei_5y": 2.38,
            "bei_10y": 2.34,
            "fwd_5y5y": 2.30,
            "hy_oas_level": 3.25,
        },
        "base_effect_sim": {
            "brent": {"spot": 86.50, "base_0m": 74.50, "base_1m": 72.00, "base_3m": 79.50, "base_6m": 82.00},
            "rbob": {"spot": 2.68, "base_0m": 2.25, "base_1m": 2.18, "base_3m": 2.52, "base_6m": 2.48},
            "grains": {"spot": 114.00, "base_0m": 104.00, "base_1m": 101.50, "base_3m": 108.00, "base_6m": 106.50},
            "hog": {"spot": 14.70, "base_0m": 16.80, "base_1m": 17.20, "base_3m": 15.90, "base_6m": 15.50},
        },
    }


def save_signal_history(
    payload: dict[str, Any],
    evaluation: dict[str, Any],
    history_path: Path = SIGNAL_HISTORY_JSON,
    max_entries: int = 260,
) -> Path:
    """Persist compact daily/weekly signal snapshots to data/signal_history.json."""
    history_path.parent.mkdir(parents=True, exist_ok=True)
    if history_path.exists():
        try:
            ledger = json.loads(history_path.read_text(encoding="utf-8"))
        except Exception:
            ledger = {"history": []}
    else:
        ledger = {"history": []}

    as_of_date = str(payload.get("as_of_date") or datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    factors = evaluation.get("factors") or {}
    regime = evaluation.get("regime") or {}
    dual_gate = evaluation.get("dual_gate") or {}
    anchors = payload.get("bond_anchors") or {}
    gates = payload.get("gates") or {}

    entry = {
        "as_of_date": as_of_date,
        "generated_utc": payload.get("generated_utc"),
        "source_mode": payload.get("source_mode"),
        "regime_id": regime.get("id"),
        "regime_label": regime.get("label"),
        "severity": evaluation.get("severity"),
        "i_demand": factors.get("i_demand"),
        "i_costpush": factors.get("i_costpush"),
        "stagflation_spread": factors.get("stagflation_spread"),
        "dual_gate_status": dual_gate.get("status"),
        "persistence_days": dual_gate.get("persistence_days"),
        "active_kills": [k["id"] for k in evaluation.get("active_kills", [])],
        "ust_2y": anchors.get("ust_2y"),
        "ust_10y": anchors.get("ust_10y"),
        "ust_30y": anchors.get("ust_30y"),
        "bei_5y": anchors.get("bei_5y"),
        "hy_oas_level": anchors.get("hy_oas_level"),
        "hy_oas_1m_chg_bps": gates.get("hy_oas_1m_chg_bps"),
        "crude_1m_6m_spread": gates.get("crude_1m_6m_spread"),
    }

    history = [h for h in ledger.get("history", []) if h.get("as_of_date") != as_of_date]
    history.append(entry)
    ledger["history"] = history[-max_entries:]
    history_path.write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return history_path


def write_core_outputs(
    payload: dict[str, Any],
    evaluation: dict[str, Any],
    factors: Optional[Any] = None,
    project_dir: Path = PROJECT_DIR,
    history_path: Path = SIGNAL_HISTORY_JSON,
) -> None:
    """Write dashboard_payload.json, weekly_signal_report.md, signal_history.csv, and JSON history."""
    payload_file = project_dir / "dashboard_payload.json"
    payload_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    f = evaluation["factors"]
    g = payload["gates"]
    regime = evaluation["regime"]
    dual_gate = evaluation["dual_gate"]
    kills = [k["id"] for k in evaluation["active_kills"]]

    md = [
        "# Commodity-to-Fixed-Income Signal Report | 大宗商品—债市交易信号报告",
        f"- **As-Of Date / 数据日期:** {payload['as_of_date']} ({payload['generated_utc']})",
        f"- **Active Regime / 宏观象限:** {regime['label']}",
        f"- **Demand Impulse ($I_{{Demand}}$):** `{f['i_demand']:+.2f}σ` | **Cost-Push ($I_{{CostPush}}$):** `{f['i_costpush']:+.2f}σ` | **Persistence:** `{g['persistence_days']}d` ({dual_gate['status']})",
        f"- **Kill Criteria / 强制红线:** {', '.join(kills) if kills else 'ALL CLEAR'}",
        "",
        "## Bond Anchors | 债市定价锚点",
        f"- UST 2Y: `{payload['bond_anchors']['ust_2y']}%` | 10Y: `{payload['bond_anchors']['ust_10y']}%` | 30Y: `{payload['bond_anchors']['ust_30y']}%`",
        f"- 5Y Breakeven: `{payload['bond_anchors']['bei_5y']}%` | 5Y5Y Fwd: `{payload['bond_anchors']['fwd_5y5y']}%` | HY OAS: `{payload['bond_anchors']['hy_oas_level']}%`",
        "",
        "## Horizon Trade Matrix (T1–T4) | 分时间段交易指引",
    ]
    for row in evaluation["trade_matrix"]:
        md.append(f"- **{row['horizon']}:** {row['signal']} (`{row['expression']}`)")

    md_file = project_dir / "weekly_signal_report.md"
    md_file.write_text("\n".join(md) + "\n", encoding="utf-8")

    if factors is not None:
        factors.tail(252).to_csv(project_dir / "signal_history.csv")

    save_signal_history(payload, evaluation, history_path=history_path)
    print(
        f"[SUCCESS] Wrote dashboard_payload.json, weekly_signal_report.md, and {history_path.name} "
        f"(I_Demand={f['i_demand']:+.2f}σ, I_CostPush={f['i_costpush']:+.2f}σ, Regime={regime['id']})"
    )


def _load_alert_state(state_file: Path) -> dict[str, Any] | None:
    if not state_file.exists():
        return None
    try:
        payload = json.loads(state_file.read_text(encoding="utf-8"))
        return payload if isinstance(payload, dict) else None
    except Exception:
        return None


def _save_alert_state(state_file: Path, state: dict[str, Any]) -> None:
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def _print_console_summary(payload: dict[str, Any], evaluation: dict[str, Any]) -> None:
    f = evaluation["factors"]
    regime = evaluation["regime"]
    dg = evaluation["dual_gate"]
    kills = [k["id"] for k in evaluation["active_kills"]]
    print(f"=== Commodity-to-Bond Telemetry ({payload.get('as_of_date')}) ===")
    print(f"  Regime        : {regime['label']}")
    print(f"  I_Demand      : {f['i_demand']:+.2f}σ")
    print(f"  I_CostPush    : {f['i_costpush']:+.2f}σ")
    print(f"  Dual-Gate     : {dg['label']}")
    print(f"  Kill Criteria : {', '.join(kills) if kills else 'ALL CLEAR'}")


def _resolve_payload(sample: bool = False, payload: dict[str, Any] | None = None):
    if payload is not None:
        return payload, None
    if sample:
        return build_sample_payload(), None
    master = build_master_dataset()
    factors = compute_factors(master)
    return extract_live_payload(master, factors), factors


def run_alert_check_mode(
    *,
    sample: bool = False,
    dry_run: bool = False,
    payload: dict[str, Any] | None = None,
    state_file: Path = ALERT_STATE_FILE,
    dashboard_url: str = DEFAULT_DASHBOARD_URL,
    evaluated_tuple: tuple[dict[str, Any], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run silent alert check (Kill Criteria, Dual-Gate activation, or Regime Flip)."""
    if evaluated_tuple is not None:
        pl, ev = evaluated_tuple
    else:
        pl, _ = _resolve_payload(sample=sample, payload=payload)
        ev = evaluate_payload(pl)
        _print_console_summary(pl, ev)

    prev_state = _load_alert_state(state_file)
    decision = evaluate_daily_alerts(ev, prev_state)

    if not decision["reasons"]:
        if not dry_run:
            _save_alert_state(state_file, decision["next_state"])
        print(f"Alert check ({pl.get('as_of_date')}): 0 active triggers. Exiting quietly.")
        return {
            "mode": "alert-check",
            "as_of_date": pl.get("as_of_date"),
            "emailed": False,
            "suppressed_duplicate": False,
            "decision": decision,
            "evaluation": ev,
        }

    if decision["suppressed_duplicate"]:
        print(
            f"Alerts unchanged ({', '.join(decision['current_alert_ids'])}). Suppressing duplicate email."
        )
        if not dry_run:
            _save_alert_state(state_file, decision["next_state"])
        return {
            "mode": "alert-check",
            "as_of_date": pl.get("as_of_date"),
            "emailed": False,
            "suppressed_duplicate": True,
            "decision": decision,
            "evaluation": ev,
        }

    html_content = build_alert_html_report(pl, ev, decision, dashboard_url=dashboard_url)
    severity = ev["severity"]
    subject = f"[{severity} SIGNAL ALERT] Commodity-to-Bond: {ev['regime']['name_en']} ({pl.get('as_of_date')})"
    emailed = send_email_report(subject, html_content, attachment_path=None, dry_run=dry_run)
    if not dry_run:
        _save_alert_state(state_file, decision["next_state"])

    return {
        "mode": "alert-check",
        "as_of_date": pl.get("as_of_date"),
        "emailed": emailed,
        "suppressed_duplicate": False,
        "decision": decision,
        "evaluation": ev,
    }


def run_daily_mode(
    *,
    sample: bool = False,
    dry_run: bool = False,
    payload: dict[str, Any] | None = None,
    project_dir: Path = PROJECT_DIR,
    state_file: Path = ALERT_STATE_FILE,
    history_path: Path = SIGNAL_HISTORY_JSON,
    dashboard_url: str = DEFAULT_DASHBOARD_URL,
) -> dict[str, Any]:
    """Refresh live dashboard outputs and run zero-LLM deduped daily alert check."""
    pl, factors = _resolve_payload(sample=sample, payload=payload)
    ev = evaluate_payload(pl)
    _print_console_summary(pl, ev)
    write_core_outputs(
        pl,
        ev,
        factors=factors,
        project_dir=project_dir,
        history_path=history_path,
    )
    alert_res = run_alert_check_mode(
        sample=sample,
        dry_run=dry_run,
        payload=pl,
        state_file=state_file,
        dashboard_url=dashboard_url,
        evaluated_tuple=(pl, ev),
    )
    return {
        "mode": "daily",
        "as_of_date": pl.get("as_of_date"),
        "evaluation": ev,
        "alert": alert_res,
    }


def run_weekly_mode(
    *,
    sample: bool = False,
    no_llm: bool = False,
    dry_run: bool = False,
    payload: dict[str, Any] | None = None,
    project_dir: Path = PROJECT_DIR,
    reports_dir: Path = REPORTS_DIR,
    history_path: Path = SIGNAL_HISTORY_JSON,
    dashboard_url: str = DEFAULT_DASHBOARD_URL,
) -> dict[str, Any]:
    """Refresh outputs and generate/email the weekly Monday Commodity-to-Bond HTML report."""
    pl, factors = _resolve_payload(sample=sample, payload=payload)
    ev = evaluate_payload(pl)
    _print_console_summary(pl, ev)
    write_core_outputs(
        pl,
        ev,
        factors=factors,
        project_dir=project_dir,
        history_path=history_path,
    )

    llm_synthesis = None if no_llm else generate_llm_desk_synthesis(pl, ev)
    html_content = build_weekly_html_report(
        pl, ev, llm_synthesis=llm_synthesis, dashboard_url=dashboard_url
    )

    as_of_date = str(pl.get("as_of_date") or datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    reports_dir.mkdir(parents=True, exist_ok=True)
    report_file = reports_dir / f"Commodity_Bond_Report_{as_of_date}.html"
    latest_file = reports_dir / "latest_report.html"
    report_file.write_text(html_content, encoding="utf-8")
    latest_file.write_text(html_content, encoding="utf-8")
    print(f"Saved HTML report to: {report_file}")

    subject = (
        f"[{ev['severity']}] Commodity-to-Bond Desk Report: "
        f"{ev['regime']['name_en']} ({as_of_date})"
    )
    emailed = send_email_report(
        subject, html_content, attachment_path=report_file, dry_run=dry_run
    )

    return {
        "mode": "weekly",
        "as_of_date": as_of_date,
        "severity": ev["severity"],
        "report_file": str(report_file),
        "emailed": emailed,
        "evaluation": ev,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Commodity-to-Fixed-Income Quantamental Signal Engine"
    )
    parser.add_argument(
        "--mode",
        choices=["daily", "weekly", "alert-check"],
        default="daily",
        help="Execution mode: 'daily' (dashboard refresh + alert check), 'weekly' (full HTML report + email), or 'alert-check'.",
    )
    parser.add_argument(
        "--sample",
        action="store_true",
        help="Generate offline sample payload without network calls.",
    )
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Disable optional LLM desk synthesis in weekly mode.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Do not send SMTP email or overwrite alert dedup state.",
    )
    parser.add_argument(
        "--dashboard-url",
        default=os.environ.get("DASHBOARD_URL", DEFAULT_DASHBOARD_URL).strip()
        or DEFAULT_DASHBOARD_URL,
        help="Live GitHub Pages dashboard URL included in HTML reports.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.mode == "weekly":
        run_weekly_mode(
            sample=args.sample,
            no_llm=args.no_llm,
            dry_run=args.dry_run,
            dashboard_url=args.dashboard_url,
        )
    elif args.mode == "alert-check":
        run_alert_check_mode(
            sample=args.sample,
            dry_run=args.dry_run,
            dashboard_url=args.dashboard_url,
        )
    else:
        run_daily_mode(
            sample=args.sample,
            dry_run=args.dry_run,
            dashboard_url=args.dashboard_url,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
