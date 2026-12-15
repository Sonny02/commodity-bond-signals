# Commodity-to-Fixed-Income Signal System (`commodity-bond-signals`)

An automated **Quantamental Commodity-to-Bond Signal Engine** running serverless on GitHub Actions with a live GitHub Pages interactive dashboard (`index.html`), weekly Tuesday HTML desk briefings, and silent deduped weekday alert emails.

- **Live Dashboard (GitHub Pages):** `https://sonny02.github.io/commodity-bond-signals/`
- **Framework Reference:** [docs/Framework_Summary.md](docs/Framework_Summary.md)

---

## Architecture

1. **Zero-Cost Data Pipeline (`commodity_bond_engine.py`)**
   - **FRED Public CSVs:** UST 2Y/10Y/30Y (`DGS2`, `DGS10`, `DGS30`), 5Y/10Y TIPS Breakevens (`T5YIE`, `T10YIE`), 5Y5Y Forward Inflation (`T5YIFR`), US High Yield OAS (`BAMLH0A0HYM2`), WTI/Brent spot, Retail Gasoline (`GASREGW`).
   - **Yahoo Finance Futures:** `CL=F`, `BZ=F`, `RB=F`, `HO=F`, `ZC=F`, `ZS=F`, `ZM=F`, `HG=F`, `GC=F`, `BDRY`, `HE=F`.
   - **Manual Physical Telemetry (`manual_physical_inputs.csv`):** BDI spot, SCFI/WCI container freight, Brent 1M–6M spread, China weekly live hog price, China monthly breeding sow YoY %, US Supercore Services YoY %, and sovereign intervention flag. *(Note: when manual WCI/BDI/hog history has fewer than 60 observations, Cost-Push weights renormalize cleanly across available live series.)*

2. **Two Orthogonal Composites (3Y / 756d Rolling Z-Scores)**
   - **Demand Impulse ($I_{\text{Demand}}$):** 40% BDI + 35% Copper/Gold Ratio + 25% US 3-2-1 Crack Spread.
   - **Cost-Push Impulse ($I_{\text{CostPush}}$):** 35% Crude + 20% RBOB + 20% Container Freight + 15% Corn/Soy Basket + 10% Pork.
   - **4 Macro Quadrants:** `DEMAND_REFLATION`, `COST_PUSH_STAGFLATION`, `SYNC_DEFLATION`, `GOLDILOCKS_DISINFLATION` (plus `NEUTRAL_CARRY`).

3. **Dual-Gate & Four Kill Criteria (`signal_system/evaluation.py`)**
   - **Dual-Gate Activation:** $\max(|I_{\text{Demand}}|, |I_{\text{CostPush}}|) \ge 1.25\sigma$ persisted for $\ge 10$ trading days.
   - **Kill Criteria Circuit Breakers:**
     1. `CREDIT_CRISIS`: HY OAS 1M $\Delta \ge +75\text{ bps}$
     2. `SOVEREIGN_INTERVENTION`: Active SPR / pork reserve / export ban flag
     3. `SUPERCORE_DECOUPLING`: US Supercore Services YoY $\ge 4.0\%$ while $I_{\text{CostPush}} < -0.5\sigma$
     4. `CONTANGO_REJECTION`: $I_{\text{CostPush}} \ge +1.25\sigma$ while Crude 1M–6M spread $< \$0$

4. **Horizon-Segmented Trade Matrix (T1–T4) & Base-Effect Simulator**
   - **T1 (2–6W):** Pre-CPI / 2Y TIPS Breakevens
   - **T2 (1–3M):** Policy Path / SOFR Futures & 2Y UST
   - **T3 (3–9M):** Curve & Credit / UST 5s30s, 10Y–30Y Duration, HY Energy, EM RV
   - **T4 (6–12M):** China CGB Cycle (10Y/30Y CGB Futures)

---

## GitHub Actions Automation

| Workflow | Schedule | Mode | Outputs & Delivery |
| :--- | :--- | :--- | :--- |
| `.github/workflows/daily_signal_update.yml` | Mon–Fri `23:30 UTC` (5:30 PM CT) + push on `manual_physical_inputs.csv` | `--mode daily` (Zero LLM) | Updates `dashboard_payload.json`, `weekly_signal_report.md`, `signal_history.csv`, `data/signal_history.json`; emails **only** on new Kill Criterion, Dual-Gate activation, or Macro Regime flip (deduped via `data/alert_state.json`). |
| `.github/workflows/monday_bond_report.yml` | Tuesdays `13:32 UTC` | `--mode weekly` | Generates full HTML desk report in `reports/latest_report.html` + optional Qwen/Gemini synthesis + emails HTML report & attachment. |

---

## Repository Secrets & Variables Setup

Configure in **Settings -> Secrets and variables -> Actions** (matches `weekly-macro-brief` conventions):

| Secret Name | Required? | Purpose |
| :--- | :--- | :--- |
| `SMTP_EMAIL` | For emails | Sender email address for weekly reports & daily alerts |
| `SMTP_APP_PASSWORD` | For emails | SMTP app password |
| `RECIPIENT_EMAIL` | For emails | Destination inbox |
| `QWEN_API_KEY` | Optional | Qwen-compatible API key for Monday desk synthesis |
| `QWEN_BASE_URL` | Optional | OpenAI-compatible base URL |
| `QWEN_MODEL` | Optional | Model identifier (default `qwen3.8-max`) |
| `GEMINI_API_KEY` | Optional | Google Gemini API key for Manager review / fallback |

Optional Repository Variable:
- `DASHBOARD_URL`: Override live dashboard URL (defaults to `https://sonny02.github.io/commodity-bond-signals/`).

---

## Weekly / Monthly Maintenance

- **Weekly (Sunday, ~2 min):** Append 1 row to `manual_physical_inputs.csv` (`bdi_index`, `scfi_index`, `wci_composite_usd`, `china_hog_cny_kg`, `crude_1m_6m_spread_usd`). Committing automatically triggers `daily_signal_update.yml` to refresh `dashboard_payload.json` and the live GitHub Pages UI.
- **Monthly (Mid-Month):** Update `china_sow_yoy_pct`, `china_hog_grain_ratio`, `supercore_yoy_pct`, and `sovereign_intervention_flag`.

---

## Local CLI & Testing

```bash
# Run unit tests
python -m unittest discover -s tests -v

# Offline smoke tests (no network, no LLM, no email)
python commodity_bond_engine.py --sample --mode daily --dry-run
python commodity_bond_engine.py --sample --mode weekly --no-llm --dry-run

# Live market run (requires pandas, numpy, yfinance)
python commodity_bond_engine.py --mode daily --dry-run
python commodity_bond_engine.py --mode weekly --no-llm --dry-run
```
