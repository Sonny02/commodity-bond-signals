"""Responsive, email-safe HTML report builder for Commodity-to-Bond Signals."""

from __future__ import annotations

import html
from typing import Any

SEVERITY_STYLES = {
    "GREEN": {
        "bg": "#dcfce7",
        "border": "#16a34a",
        "text": "#14532d",
        "badge_bg": "#15803d",
        "header_grad": "linear-gradient(135deg,#0f172a 0%,#14532d 100%)",
        "label": "GREEN — Normal / Tactical Carry",
    },
    "AMBER": {
        "bg": "#fef3c7",
        "border": "#d97706",
        "text": "#78350f",
        "badge_bg": "#b45309",
        "header_grad": "linear-gradient(135deg,#0f172a 0%,#92400e 100%)",
        "label": "AMBER — Active Macro Signal / Dual-Gate Watch",
    },
    "RED": {
        "bg": "#fee2e2",
        "border": "#dc2626",
        "text": "#7f1d1d",
        "badge_bg": "#b91c1c",
        "header_grad": "linear-gradient(135deg,#450a0a 0%,#b91c1c 100%)",
        "label": "RED — Kill Criterion Circuit Breaker Triggered",
    },
}


def _fmt_sigma(val: Any) -> str:
    if val is None:
        return "N/A"
    return f"{float(val):+.2f}σ"


def _fmt_pct(val: Any, decimals: int = 2, signed: bool = False) -> str:
    if val is None:
        return "N/A"
    num = float(val)
    return f"{num:+.{decimals}f}%" if signed else f"{num:.{decimals}f}%"


def _fmt_num(val: Any, decimals: int = 2, signed: bool = False) -> str:
    if val is None:
        return "N/A"
    num = float(val)
    return f"{num:+.{decimals}f}" if signed else f"{num:.{decimals}f}"


def _render_llm_section(llm_synthesis: dict[str, Any] | None) -> str:
    if not llm_synthesis:
        return """
        <div style="background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;padding:14px 18px;margin-bottom:24px;font-size:13px;color:#475569;">
          <strong>Deterministic Mode:</strong> Pure quantitative telemetry from FRED, Yahoo Finance, and <code>manual_physical_inputs.csv</code>. No LLM synthesis or price forecasts were generated.
        </div>
        """

    headline = html.escape(str(llm_synthesis.get("headline_title", "Commodity-to-Bond Desk Synthesis")))
    regime_summary = html.escape(str(llm_synthesis.get("regime_summary", ""))).replace(
        "\n\n", "</p><p style='margin:0 0 10px 0;'>"
    )
    horizon_pos = html.escape(str(llm_synthesis.get("horizon_positioning", "")))
    kill_watch = html.escape(str(llm_synthesis.get("kill_criteria_watch", "")))
    watchpoints = llm_synthesis.get("watchpoints") or []
    watch_html = "".join(
        f"<li style='margin-bottom:5px;'>{html.escape(str(w))}</li>" for w in watchpoints
    )

    return f"""
    <div style="background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;padding:18px 20px;margin-bottom:24px;">
      <div style="font-size:11px;text-transform:uppercase;letter-spacing:0.8px;color:#1e40af;font-weight:700;margin-bottom:4px;">
        LLM Desk Synthesis (Interpretive Context Only &bull; No Price Point Forecasts)
      </div>
      <h3 style="margin:0 0 10px 0;font-size:17px;color:#0f172a;">{headline}</h3>
      <div style="font-size:13.5px;line-height:1.6;color:#334155;">
        <p style="margin:0 0 10px 0;">{regime_summary}</p>
        <p style="margin:0 0 8px 0;"><strong>Horizon Positioning (T1–T4):</strong> {horizon_pos}</p>
        <p style="margin:0 0 10px 0;"><strong>Kill Criteria &amp; Curve Check:</strong> {kill_watch}</p>
      </div>
      {f"<div style='margin-top:8px;'><strong style='font-size:13px;color:#0f172a;'>Key Watchpoints:</strong><ul style='margin:6px 0 0 0;padding-left:20px;font-size:13px;color:#334155;'>{watch_html}</ul></div>" if watch_html else ""}
    </div>
    """


def build_weekly_html_report(
    payload: dict[str, Any],
    evaluation: dict[str, Any],
    llm_synthesis: dict[str, Any] | None = None,
    dashboard_url: str | None = None,
) -> str:
    """Build full weekly HTML desk report for email and archive."""
    as_of = html.escape(str(payload.get("as_of_date", "N/A")))
    gen_utc = html.escape(str(payload.get("generated_utc", "")))
    source_mode = html.escape(str(payload.get("source_mode", "LIVE_PIPELINE")))
    severity = str(evaluation.get("severity", "GREEN"))
    style = SEVERITY_STYLES.get(severity, SEVERITY_STYLES["GREEN"])

    factors = evaluation.get("factors") or {}
    regime = evaluation.get("regime") or {}
    dual_gate = evaluation.get("dual_gate") or {}
    kills = evaluation.get("kill_criteria") or []
    trade_matrix = evaluation.get("trade_matrix") or []
    components = payload.get("components") or {}
    gates = payload.get("gates") or {}
    anchors = payload.get("bond_anchors") or {}
    base_sim = payload.get("base_effect_sim") or {}

    dash_link_html = ""
    if dashboard_url:
        safe_url = html.escape(dashboard_url, quote=True)
        dash_link_html = (
            f"<a href='{safe_url}' style='display:inline-block;margin-top:10px;background:#0284c7;"
            f"color:#ffffff;text-decoration:none;padding:7px 14px;border-radius:6px;font-size:12px;"
            f"font-weight:700;'>Open Interactive Live Dashboard &rarr;</a>"
        )

    kill_rows = ""
    for k in kills:
        hit = bool(k.get("triggered"))
        badge = (
            "<span style='background:#fee2e2;color:#b91c1c;padding:3px 8px;border-radius:4px;font-weight:700;font-size:11px;'>TRIGGERED</span>"
            if hit
            else "<span style='background:#dcfce7;color:#15803d;padding:3px 8px;border-radius:4px;font-weight:700;font-size:11px;'>CLEAR</span>"
        )
        kill_rows += f"""
        <tr>
          <td style="padding:9px 10px;border-bottom:1px solid #e2e8f0;font-weight:600;color:#0f172a;">{html.escape(str(k.get('name')))}<br><span style="font-size:11px;color:#64748b;font-weight:400;">{html.escape(str(k.get('rule')))}</span></td>
          <td style="padding:9px 10px;border-bottom:1px solid #e2e8f0;text-align:center;">{badge}</td>
          <td style="padding:9px 10px;border-bottom:1px solid #e2e8f0;font-size:12.5px;color:#334155;">{html.escape(str(k.get('detail')))}<br><span style="color:#64748b;">{html.escape(str(k.get('action')))}</span></td>
        </tr>
        """

    trade_rows = ""
    for row in trade_matrix:
        trade_rows += f"""
        <tr>
          <td style="padding:10px;border-bottom:1px solid #e2e8f0;font-weight:700;color:#0f172a;">{html.escape(row['horizon'])}</td>
          <td style="padding:10px;border-bottom:1px solid #e2e8f0;color:#475569;font-size:12.5px;">{html.escape(row['lead_lag'])}</td>
          <td style="padding:10px;border-bottom:1px solid #e2e8f0;color:#334155;font-size:12.5px;">{html.escape(row['drivers'])}</td>
          <td style="padding:10px;border-bottom:1px solid #e2e8f0;font-weight:600;color:#0f172a;">{html.escape(row['signal'])}</td>
          <td style="padding:10px;border-bottom:1px solid #e2e8f0;color:#0369a1;font-weight:600;font-size:12.5px;">{html.escape(row['expression'])}</td>
        </tr>
        """

    comp_meta = [
        ("z_bdi", "BDI Dry Bulk", "Demand Impulse", "40%"),
        ("z_copper_gold", "Copper / Gold Ratio", "Demand Impulse", "35%"),
        ("z_crack", "US 3-2-1 Crack Spread", "Demand Impulse", "25%"),
        ("z_crude", "Brent / WTI Crude", "Cost-Push Impulse", "35%"),
        ("z_rbob", "RBOB Gasoline", "Cost-Push Impulse", "20%"),
        ("z_freight", "WCI / SCFI Container Freight", "Cost-Push Impulse", "20%"),
        ("z_grains", "CBOT Corn + Soy Basket", "Cost-Push Impulse", "15%"),
        ("z_pork", "China / US Hog", "Cost-Push Impulse", "10%"),
    ]
    comp_rows = ""
    for key, label, grp, wt in comp_meta:
        z_val = float(components.get(key, 0.0) or 0.0)
        z_col = "#b91c1c" if z_val >= 1.25 else ("#15803d" if z_val <= -1.25 else "#0f172a")
        comp_rows += f"""
        <tr>
          <td style="padding:8px 10px;border-bottom:1px solid #e2e8f0;font-weight:600;color:#0f172a;">{html.escape(label)}</td>
          <td style="padding:8px 10px;border-bottom:1px solid #e2e8f0;color:#475569;font-size:12.5px;">{html.escape(grp)}</td>
          <td style="padding:8px 10px;border-bottom:1px solid #e2e8f0;text-align:right;color:#475569;">{wt}</td>
          <td style="padding:8px 10px;border-bottom:1px solid #e2e8f0;text-align:right;font-family:monospace;font-weight:700;color:{z_col};">{_fmt_sigma(z_val)}</td>
        </tr>
        """

    ust_2y = float(anchors.get("ust_2y", 0.0) or 0.0)
    ust_10y = float(anchors.get("ust_10y", 0.0) or 0.0)
    ust_30y = float(anchors.get("ust_30y", 0.0) or 0.0)
    curve_2s10s = (ust_10y - ust_2y) * 100.0
    curve_10s30s = (ust_30y - ust_10y) * 100.0

    base_names = {
        "brent": "Brent Crude ($/bbl)",
        "rbob": "RBOB Gas ($/gal)",
        "grains": "Grain Basket (Idx)",
        "hog": "China Hog (CNY/kg)",
    }
    base_rows = ""
    for key, label in base_names.items():
        d = base_sim.get(key) or {}
        spot = float(d.get("spot", 0.0) or 0.0)
        cells = []
        for bkey in ("base_0m", "base_1m", "base_3m", "base_6m"):
            bval = float(d.get(bkey, 0.0) or 0.0)
            if bval > 0:
                yoy = ((spot / bval) - 1.0) * 100.0
                col = "#b91c1c" if yoy > 5.0 else ("#15803d" if yoy < -5.0 else "#334155")
                cells.append(f"<td style='padding:8px 10px;border-bottom:1px solid #e2e8f0;text-align:right;font-family:monospace;font-weight:700;color:{col};'>{yoy:+.1f}%</td>")
            else:
                cells.append("<td style='padding:8px 10px;border-bottom:1px solid #e2e8f0;text-align:right;color:#64748b;'>N/A</td>")
        base_rows += f"""
        <tr>
          <td style="padding:8px 10px;border-bottom:1px solid #e2e8f0;font-weight:600;color:#0f172a;">{html.escape(label)}</td>
          <td style="padding:8px 10px;border-bottom:1px solid #e2e8f0;text-align:right;font-family:monospace;font-weight:700;">{spot:.2f}</td>
          {"".join(cells)}
        </tr>
        """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Commodity-to-Bond Desk Report — {as_of}</title>
</head>
<body style="margin:0;padding:20px;background-color:#f1f5f9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#1e293b;">
  <div style="max-width:860px;margin:0 auto;background:#ffffff;border-radius:12px;overflow:hidden;box-shadow:0 4px 16px rgba(15,23,42,0.08);border:1px solid #e2e8f0;">
    <div style="background:{style['header_grad']};color:#ffffff;padding:24px 28px;">
      <div style="font-size:11px;text-transform:uppercase;letter-spacing:1.1px;color:#cbd5e1;margin-bottom:6px;">
        Commodity-to-Fixed-Income Quantamental Signal Engine &bull; {as_of} ({gen_utc}) &bull; {source_mode}
      </div>
      <h1 style="margin:0;font-size:22px;font-weight:700;">
        {html.escape(str(regime.get('label', 'Commodity-to-Bond Signal Report')))}
      </h1>
      <div style="margin-top:8px;font-size:13px;color:#e2e8f0;">
        Dual-Gate Conviction: <strong>{html.escape(str(dual_gate.get('label', '')))}</strong> &bull;
        Primary Curve Posture: <strong>{html.escape(str(regime.get('curve_trade', '')))}</strong>
      </div>
      {dash_link_html}
    </div>

    <div style="padding:24px 28px;">
      <!-- KPI Strip -->
      <table style="width:100%;border-collapse:separate;border-spacing:8px;margin-bottom:18px;">
        <tr>
          <td style="width:25%;background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;padding:12px;">
            <div style="font-size:11px;text-transform:uppercase;color:#64748b;font-weight:700;">I_Demand</div>
            <div style="font-size:20px;font-weight:700;color:#0f172a;margin-top:4px;">{_fmt_sigma(factors.get('i_demand'))}</div>
          </td>
          <td style="width:25%;background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;padding:12px;">
            <div style="font-size:11px;text-transform:uppercase;color:#64748b;font-weight:700;">I_CostPush</div>
            <div style="font-size:20px;font-weight:700;color:#0f172a;margin-top:4px;">{_fmt_sigma(factors.get('i_costpush'))}</div>
          </td>
          <td style="width:25%;background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;padding:12px;">
            <div style="font-size:11px;text-transform:uppercase;color:#64748b;font-weight:700;">Stagflation Spread</div>
            <div style="font-size:20px;font-weight:700;color:#0f172a;margin-top:4px;">{_fmt_sigma(factors.get('stagflation_spread'))}</div>
          </td>
          <td style="width:25%;background:{style['bg']};border:1px solid {style['border']};border-radius:8px;padding:12px;">
            <div style="font-size:11px;text-transform:uppercase;color:{style['text']};font-weight:700;">Persistence / Gate</div>
            <div style="font-size:16px;font-weight:700;color:{style['text']};margin-top:4px;">{dual_gate.get('persistence_days', 0)}d &bull; {html.escape(str(dual_gate.get('status', '')))}</div>
          </td>
        </tr>
      </table>

      {_render_llm_section(llm_synthesis)}

      <!-- Horizon Trade Matrix -->
      <h2 style="margin:0 0 10px 0;font-size:17px;color:#0f172a;border-bottom:2px solid #e2e8f0;padding-bottom:6px;">
        Horizon-Segmented Fixed-Income Trade Matrix (T1–T4)
      </h2>
      <table style="width:100%;border-collapse:collapse;font-size:13px;margin-bottom:24px;">
        <thead>
          <tr style="background:#0f172a;color:#ffffff;text-align:left;">
            <th style="padding:9px 10px;">Horizon</th>
            <th style="padding:9px 10px;">Lead-Lag</th>
            <th style="padding:9px 10px;">Drivers</th>
            <th style="padding:9px 10px;">Live Desk Signal</th>
            <th style="padding:9px 10px;">Expression</th>
          </tr>
        </thead>
        <tbody>{trade_rows}</tbody>
      </table>

      <!-- Kill Criteria -->
      <h2 style="margin:0 0 10px 0;font-size:17px;color:#0f172a;border-bottom:2px solid #e2e8f0;padding-bottom:6px;">
        Kill Criteria Circuit Breakers
      </h2>
      <table style="width:100%;border-collapse:collapse;font-size:13px;margin-bottom:24px;">
        <thead>
          <tr style="background:#0f172a;color:#ffffff;text-align:left;">
            <th style="padding:9px 10px;">Criterion</th>
            <th style="padding:9px 10px;text-align:center;">Status</th>
            <th style="padding:9px 10px;">Telemetry &amp; Override Rule</th>
          </tr>
        </thead>
        <tbody>{kill_rows}</tbody>
      </table>

      <!-- Physical Telemetry Z-Scores & Bond Anchors -->
      <h2 style="margin:0 0 10px 0;font-size:17px;color:#0f172a;border-bottom:2px solid #e2e8f0;padding-bottom:6px;">
        Physical Telemetry 3Y Z-Scores &amp; Bond Anchors
      </h2>
      <table style="width:100%;border-collapse:collapse;font-size:13px;margin-bottom:18px;">
        <thead>
          <tr style="background:#0f172a;color:#ffffff;text-align:left;">
            <th style="padding:8px 10px;">Component</th>
            <th style="padding:8px 10px;">Factor Group</th>
            <th style="padding:8px 10px;text-align:right;">Weight</th>
            <th style="padding:8px 10px;text-align:right;">3Y Z-Score</th>
          </tr>
        </thead>
        <tbody>{comp_rows}</tbody>
      </table>

      <div style="background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;padding:12px 16px;margin-bottom:24px;font-size:13px;color:#334155;">
        <strong>Bond Anchors:</strong>
        UST 2Y <strong>{_fmt_pct(ust_2y)}</strong> |
        10Y <strong>{_fmt_pct(ust_10y)}</strong> |
        30Y <strong>{_fmt_pct(ust_30y)}</strong> |
        2s10s <strong>{curve_2s10s:+.0f} bps</strong> |
        10s30s <strong>{curve_10s30s:+.0f} bps</strong> |
        5Y BEI <strong>{_fmt_pct(anchors.get('bei_5y'))}</strong> |
        5Y5Y Fwd <strong>{_fmt_pct(anchors.get('fwd_5y5y'))}</strong> |
        HY OAS <strong>{_fmt_pct(anchors.get('hy_oas_level'))}</strong> (1M Δ <strong>{_fmt_num(gates.get('hy_oas_1m_chg_bps'), 1, signed=True)} bps</strong>) |
        Crude 1M-6M <strong>${_fmt_num(gates.get('crude_1m_6m_spread'), 2, signed=True)}</strong> |
        China Sow YoY <strong>{_fmt_pct(gates.get('china_sow_yoy_pct'), 1, signed=True)}</strong>
      </div>

      <!-- Flat-Price Base Effect Simulator -->
      <h2 style="margin:0 0 10px 0;font-size:17px;color:#0f172a;border-bottom:2px solid #e2e8f0;padding-bottom:6px;">
        Flat-Price CPI YoY Base-Effect Simulator
      </h2>
      <table style="width:100%;border-collapse:collapse;font-size:13px;">
        <thead>
          <tr style="background:#0f172a;color:#ffffff;text-align:left;">
            <th style="padding:8px 10px;">Series</th>
            <th style="padding:8px 10px;text-align:right;">Spot</th>
            <th style="padding:8px 10px;text-align:right;">Current YoY</th>
            <th style="padding:8px 10px;text-align:right;">+1M YoY</th>
            <th style="padding:8px 10px;text-align:right;">+3M YoY</th>
            <th style="padding:8px 10px;text-align:right;">+6M YoY</th>
          </tr>
        </thead>
        <tbody>{base_rows}</tbody>
      </table>
    </div>

    <div style="background:#f8fafc;border-top:1px solid #e2e8f0;padding:14px 28px;font-size:12px;color:#64748b;text-align:center;">
      Commodity-to-Bond Signal System &bull; Deterministic Python Layer (FRED + Yahoo Finance + Physical Inputs) &bull; History logged to <code>data/signal_history.json</code>
    </div>
  </div>
</body>
</html>
"""


def build_alert_html_report(
    payload: dict[str, Any],
    evaluation: dict[str, Any],
    alert_decision: dict[str, Any],
    dashboard_url: str | None = None,
) -> str:
    """Build compact urgent alert HTML email for daily Kill / Dual-Gate / Regime Flip events."""
    as_of = html.escape(str(payload.get("as_of_date", "N/A")))
    reasons = alert_decision.get("reasons") or []
    factors = evaluation.get("factors") or {}
    regime = evaluation.get("regime") or {}
    dual_gate = evaluation.get("dual_gate") or {}
    anchors = payload.get("bond_anchors") or {}
    gates = payload.get("gates") or {}
    trade_matrix = evaluation.get("trade_matrix") or []

    has_kill = any(r.get("kind") == "KILL_CRITERION" for r in reasons)
    accent = "#b91c1c" if has_kill else "#b45309"
    soft_bg = "#fee2e2" if has_kill else "#fef3c7"
    soft_txt = "#7f1d1d" if has_kill else "#78350f"
    page_bg = "#fef2f2" if has_kill else "#fffbeb"

    reasons_html = "".join(
        f"<li style='margin-bottom:8px;'><strong>{html.escape(str(r.get('title')))}:</strong> {html.escape(str(r.get('detail')))}</li>"
        for r in reasons
    )
    trade_rows = "".join(
        f"<tr><td style='padding:7px 10px;border-bottom:1px solid #e2e8f0;font-weight:700;'>{html.escape(t['horizon'])}</td>"
        f"<td style='padding:7px 10px;border-bottom:1px solid #e2e8f0;'>{html.escape(t['signal'])}</td>"
        f"<td style='padding:7px 10px;border-bottom:1px solid #e2e8f0;color:#0369a1;'>{html.escape(t['expression'])}</td></tr>"
        for t in trade_matrix
    )
    dash_link_html = ""
    if dashboard_url:
        safe_url = html.escape(dashboard_url, quote=True)
        dash_link_html = (
            f"<p style='margin:14px 0 0 0;'><a href='{safe_url}' style='color:#0284c7;font-weight:700;'>"
            f"Inspect Live Interactive Dashboard &rarr;</a></p>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>COMMODITY-BOND ALERT — {as_of}</title>
</head>
<body style="margin:0;padding:20px;background-color:{page_bg};font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#1e293b;">
  <div style="max-width:740px;margin:0 auto;background:#ffffff;border:2px solid {accent};border-radius:10px;overflow:hidden;">
    <div style="background:{accent};color:#ffffff;padding:20px 24px;">
      <div style="font-size:11px;text-transform:uppercase;letter-spacing:1px;color:#fde68a;margin-bottom:4px;">
        Commodity-to-Bond Signal Alert &bull; {as_of}
      </div>
      <h1 style="margin:0;font-size:20px;font-weight:700;">
        {html.escape(str(regime.get('label', 'Signal Triggered')))} ({len(reasons)} Trigger{'s' if len(reasons) != 1 else ''})
      </h1>
    </div>
    <div style="padding:22px 24px;">
      <div style="background:{soft_bg};border-left:4px solid {accent};padding:14px 16px;border-radius:6px;margin-bottom:18px;">
        <ul style="margin:0;padding-left:20px;font-size:13.5px;line-height:1.55;color:{soft_txt};">
          {reasons_html}
        </ul>
      </div>

      <table style="width:100%;border-collapse:collapse;font-size:13px;margin-bottom:18px;">
        <thead>
          <tr style="background:#0f172a;color:#ffffff;text-align:left;">
            <th style="padding:8px 10px;">Key Signal / Anchor</th>
            <th style="padding:8px 10px;text-align:right;">Reading</th>
          </tr>
        </thead>
        <tbody>
          <tr><td style="padding:7px 10px;border-bottom:1px solid #e2e8f0;">Demand Impulse (I_Demand)</td><td style="padding:7px 10px;border-bottom:1px solid #e2e8f0;text-align:right;font-weight:700;">{_fmt_sigma(factors.get('i_demand'))}</td></tr>
          <tr><td style="padding:7px 10px;border-bottom:1px solid #e2e8f0;">Cost-Push Impulse (I_CostPush)</td><td style="padding:7px 10px;border-bottom:1px solid #e2e8f0;text-align:right;font-weight:700;">{_fmt_sigma(factors.get('i_costpush'))}</td></tr>
          <tr><td style="padding:7px 10px;border-bottom:1px solid #e2e8f0;">Dual-Gate Status</td><td style="padding:7px 10px;border-bottom:1px solid #e2e8f0;text-align:right;font-weight:700;">{html.escape(str(dual_gate.get('label', '')))}</td></tr>
          <tr><td style="padding:7px 10px;border-bottom:1px solid #e2e8f0;">Crude 1M-6M Spread</td><td style="padding:7px 10px;border-bottom:1px solid #e2e8f0;text-align:right;font-weight:700;">${_fmt_num(gates.get('crude_1m_6m_spread'), 2, signed=True)}/bbl</td></tr>
          <tr><td style="padding:7px 10px;border-bottom:1px solid #e2e8f0;">UST 2Y / 10Y / 30Y</td><td style="padding:7px 10px;border-bottom:1px solid #e2e8f0;text-align:right;font-weight:700;">{_fmt_pct(anchors.get('ust_2y'))} / {_fmt_pct(anchors.get('ust_10y'))} / {_fmt_pct(anchors.get('ust_30y'))}</td></tr>
          <tr><td style="padding:7px 10px;border-bottom:1px solid #e2e8f0;">US HY OAS (Level / 1M Δ)</td><td style="padding:7px 10px;border-bottom:1px solid #e2e8f0;text-align:right;font-weight:700;">{_fmt_pct(anchors.get('hy_oas_level'))} / {_fmt_num(gates.get('hy_oas_1m_chg_bps'), 1, signed=True)} bps</td></tr>
        </tbody>
      </table>

      <h3 style="margin:0 0 8px 0;font-size:14px;color:#0f172a;">T1–T4 Desk Impact</h3>
      <table style="width:100%;border-collapse:collapse;font-size:12.5px;">
        <tbody>{trade_rows}</tbody>
      </table>
      {dash_link_html}
      <p style="margin:14px 0 0 0;font-size:12px;color:#64748b;">
        Deterministic alert (zero LLM calls). Run <code>python commodity_bond_engine.py --mode weekly</code> for a full desk briefing.
      </p>
    </div>
  </div>
</body>
</html>
"""
