"""Unit tests for the Commodity-to-Bond Signal System."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import commodity_bond_engine
from signal_system.evaluation import (
    build_trade_matrix,
    classify_regime,
    compute_composite_factors,
    evaluate_daily_alerts,
    evaluate_dual_gate,
    evaluate_kill_criteria,
    evaluate_payload,
)
from signal_system.report_html import build_alert_html_report, build_weekly_html_report


def _make_payload(
    *,
    as_of_date: str = "2026-12-14",
    components: dict | None = None,
    gates: dict | None = None,
    rbob_spot: float = 2.68,
    rbob_base_1m: float = 2.18,
) -> dict:
    base_components = {
        "z_bdi": -0.69,
        "z_copper_gold": -1.05,
        "z_crack": -0.27,
        "z_crude": 1.32,
        "z_rbob": 1.25,
        "z_freight": 1.51,
        "z_grains": 1.26,
        "z_pork": -0.71,
    }
    if components:
        base_components.update(components)

    base_gates = {
        "persistence_days": 12,
        "crude_1m_6m_spread": 3.35,
        "china_sow_yoy_pct": 1.8,
        "hy_oas_1m_chg_bps": 18.0,
        "supercore_yoy_pct": 3.7,
        "sovereign_intervention": False,
    }
    if gates:
        base_gates.update(gates)

    return {
        "as_of_date": as_of_date,
        "generated_utc": "2026-12-14 23:30 UTC",
        "source_mode": "SAMPLE_BASELINE",
        "components": base_components,
        "gates": base_gates,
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
            "rbob": {"spot": rbob_spot, "base_0m": 2.25, "base_1m": rbob_base_1m, "base_3m": 2.52, "base_6m": 2.48},
            "grains": {"spot": 114.00, "base_0m": 104.00, "base_1m": 101.50, "base_3m": 108.00, "base_6m": 106.50},
            "hog": {"spot": 14.70, "base_0m": 16.80, "base_1m": 17.20, "base_3m": 15.90, "base_6m": 15.50},
        },
    }


class TestEvaluation(unittest.TestCase):
    def test_composite_factors_match_sample_baseline(self) -> None:
        pl = _make_payload()
        factors = compute_composite_factors(pl["components"])
        self.assertEqual(factors["i_demand"], -0.71)
        self.assertEqual(factors["i_costpush"], 1.13)
        self.assertEqual(factors["stagflation_spread"], 1.84)

    def test_classify_all_five_regimes(self) -> None:
        self.assertEqual(classify_regime(0.6, 0.7)["id"], "DEMAND_REFLATION")
        self.assertEqual(classify_regime(-0.2, 0.8)["id"], "COST_PUSH_STAGFLATION")
        self.assertEqual(classify_regime(-0.6, -0.8)["id"], "SYNC_DEFLATION")
        self.assertEqual(classify_regime(0.8, -0.6)["id"], "GOLDILOCKS_DISINFLATION")
        self.assertEqual(classify_regime(0.1, 0.2)["id"], "NEUTRAL_CARRY")

    def test_kill_criteria_triggers_and_clear(self) -> None:
        clear = evaluate_kill_criteria(1.0, {"hy_oas_1m_chg_bps": 10, "sovereign_intervention": False, "supercore_yoy_pct": 4.5, "crude_1m_6m_spread": 1.2})
        self.assertFalse(any(k["triggered"] for k in clear))

        c1 = evaluate_kill_criteria(0.0, {"hy_oas_1m_chg_bps": 75.0})
        self.assertTrue(c1[0]["triggered"])

        c2 = evaluate_kill_criteria(0.0, {"sovereign_intervention": True})
        self.assertTrue(c2[1]["triggered"])

        c3 = evaluate_kill_criteria(-0.6, {"supercore_yoy_pct": 4.0})
        self.assertTrue(c3[2]["triggered"])

        c4 = evaluate_kill_criteria(1.25, {"crude_1m_6m_spread": -0.25})
        self.assertTrue(c4[3]["triggered"])

    def test_dual_gate_states(self) -> None:
        hi = evaluate_dual_gate(-0.5, 1.30, {"persistence_days": 10}, any_kill=False)
        self.assertTrue(hi["active"])
        self.assertEqual(hi["status"], "HIGH_CONVICTION")

        watch = evaluate_dual_gate(-0.5, 1.10, {"persistence_days": 12}, any_kill=False)
        self.assertFalse(watch["active"])
        self.assertEqual(watch["status"], "TACTICAL_WATCHLIST")

        over = evaluate_dual_gate(-0.5, 1.40, {"persistence_days": 15}, any_kill=True)
        self.assertTrue(over["active"])
        self.assertEqual(over["status"], "OVERRIDDEN")

    def test_trade_matrix_and_zero_base_guard(self) -> None:
        pl = _make_payload(rbob_spot=2.68, rbob_base_1m=0.0)
        regime = classify_regime(-0.71, 1.13)
        rows = build_trade_matrix(pl, regime, any_kill=False, i_costpush=1.13)
        self.assertEqual(len(rows), 4)
        self.assertIn("NEUTRAL", rows[0]["signal"])

        pl_drag = _make_payload(rbob_spot=1.80, rbob_base_1m=2.50)
        rows_drag = build_trade_matrix(pl_drag, regime, any_kill=False, i_costpush=-1.40)
        self.assertIn("SHORT 2Y TIPS Breakevens", rows_drag[0]["signal"])
        self.assertIn("RECEIVE 2Y UST", rows_drag[1]["signal"])

    def test_daily_alert_dedup_and_regime_flip(self) -> None:
        # 1. Trigger Dual-Gate High Conviction
        pl_hi = _make_payload(
            as_of_date="2026-12-14",
            components={"z_crude": 1.6, "z_rbob": 1.5, "z_freight": 1.6, "z_grains": 1.4, "z_pork": 0.5},
            gates={"persistence_days": 12, "crude_1m_6m_spread": 2.5},
        )
        ev_hi = evaluate_payload(pl_hi)
        self.assertEqual(ev_hi["dual_gate"]["status"], "HIGH_CONVICTION")

        d1 = evaluate_daily_alerts(ev_hi, previous_state=None)
        self.assertTrue(d1["should_email"])
        self.assertFalse(d1["suppressed_duplicate"])
        self.assertEqual(d1["current_alert_ids"], ["dual_gate:COST_PUSH_STAGFLATION"])

        # 2. Repeat same trigger -> suppressed
        d2 = evaluate_daily_alerts(ev_hi, previous_state=d1["next_state"])
        self.assertFalse(d2["should_email"])
        self.assertTrue(d2["suppressed_duplicate"])

        # 3. Regime flips -> email fires even if no kill/dual-gate
        pl_gold = _make_payload(
            as_of_date="2026-12-15",
            components={"z_bdi": 0.8, "z_copper_gold": 0.7, "z_crack": 0.6, "z_crude": -0.7, "z_rbob": -0.6, "z_freight": -0.6, "z_grains": -0.5, "z_pork": -0.5},
            gates={"persistence_days": 3},
        )
        ev_gold = evaluate_payload(pl_gold)
        d3 = evaluate_daily_alerts(ev_gold, previous_state=d1["next_state"])
        self.assertTrue(d3["should_email"])
        self.assertTrue(any(r["kind"] == "REGIME_FLIP" for r in d3["reasons"]))
        self.assertEqual(d3["next_state"]["last_regime_id"], "GOLDILOCKS_DISINFLATION")
        self.assertEqual(d3["next_state"]["last_alert_ids"], [])

        # 4. Stay in same neutral/goldilocks regime with no alerts -> quiet
        d4 = evaluate_daily_alerts(ev_gold, previous_state=d3["next_state"])
        self.assertFalse(d4["should_email"])
        self.assertFalse(d4["suppressed_duplicate"])
        self.assertEqual(d4["reasons"], [])


class TestReportsAndCli(unittest.TestCase):
    def test_html_reports_render_and_escape(self) -> None:
        pl = _make_payload(gates={"sovereign_intervention": True, "hy_oas_1m_chg_bps": 80.0})
        ev = evaluate_payload(pl)
        llm_mock = {
            "headline_title": "Test <script>alert(1)</script> Headline",
            "regime_summary": "Summary text.",
            "horizon_positioning": "T1-T4 view.",
            "kill_criteria_watch": "Credit kill active.",
            "watchpoints": ["Watch <HY OAS>"],
        }
        weekly_html = build_weekly_html_report(
            pl, ev, llm_synthesis=llm_mock, dashboard_url="https://sonny02.github.io/commodity-bond-signals/"
        )
        self.assertIn("Commodity-to-Fixed-Income Quantamental Signal Engine", weekly_html)
        self.assertNotIn("<script>alert(1)</script>", weekly_html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", weekly_html)

        decision = evaluate_daily_alerts(ev, previous_state=None)
        alert_html = build_alert_html_report(pl, ev, decision, dashboard_url="https://sonny02.github.io/commodity-bond-signals/")
        self.assertIn("Kill Criterion Triggered", alert_html)
        self.assertIn("T1–T4 Desk Impact", alert_html)

    def test_cli_sample_modes_in_temp_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            state_file = tmp_path / "data" / "alert_state.json"
            hist_file = tmp_path / "data" / "signal_history.json"
            reports_dir = tmp_path / "reports"

            with patch.object(commodity_bond_engine, "send_email_report", return_value=False) as mock_mail:
                daily_res = commodity_bond_engine.run_daily_mode(
                    sample=True,
                    dry_run=True,
                    project_dir=tmp_path,
                    state_file=state_file,
                    history_path=hist_file,
                )
                self.assertEqual(daily_res["mode"], "daily")
                self.assertTrue((tmp_path / "dashboard_payload.json").exists())
                self.assertTrue((tmp_path / "weekly_signal_report.md").exists())
                self.assertTrue(hist_file.exists())
                self.assertFalse(state_file.exists())

                weekly_res = commodity_bond_engine.run_weekly_mode(
                    sample=True,
                    no_llm=True,
                    dry_run=True,
                    project_dir=tmp_path,
                    reports_dir=reports_dir,
                    history_path=hist_file,
                )
                self.assertEqual(weekly_res["mode"], "weekly")
                self.assertTrue((reports_dir / "latest_report.html").exists())
                self.assertEqual(mock_mail.call_count, 1)

                # Non-dry-run with missing SMTP creds persists state cleanly
                pl_kill = _make_payload(gates={"sovereign_intervention": True})
                res_alert = commodity_bond_engine.run_alert_check_mode(
                    payload=pl_kill,
                    dry_run=False,
                    state_file=state_file,
                )
                self.assertFalse(res_alert["suppressed_duplicate"])
                saved_state = json.loads(state_file.read_text(encoding="utf-8"))
                self.assertEqual(saved_state["last_alert_ids"], ["kill:SOVEREIGN_INTERVENTION"])


if __name__ == "__main__":
    unittest.main()
