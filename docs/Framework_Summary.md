# **Commodity-to-Fixed-Income Tracking Framework & System Summary**

**大宗商品—债市交易信号追踪体系总览**

**Date:** December 12, 2026  
**Purpose:** Institutional reference explaining WHY fixed-income desks track shipping, crude oil, grains, and pork futures, and HOW this automated quantamental tracking system translates physical telemetry into horizon-specific bond trades.

# **1\. Executive Rationale: Why Bond Desks Track Physical Futures**

## **一、 核心底层逻辑：为什么债券交易台必须追踪实物与大宗商品期货**

Tracking shipping rates, crude oil, corn, soybeans, and pork on a fixed-income desk is not cross-asset commodity speculation—it is high-frequency nowcasting of sovereign and corporate bond pricing ahead of lagging official macroeconomic releases.

From first principles, any nominal bond yield decomposes into four core variables:

**Nominal Yield \= Real Yield (r\_real) \+ Inflation Expectations (pi\_e) \+ Term Premium (TP) \+ Credit Spread (CS)**

* **The Structural Lag Problem (官方数据滞后痛点):** Official CPI, Core PCE, PPI, and GDP prints lag real-world economic conditions by 2 to 6 weeks and undergo frequent revisions. Fixed-income desks must position duration, curve steepeners/flatteners, and TIPS breakevens before official data releases.  
* **Unvarnished Daily Telemetry (不可篡改的高频遥测):** Physical commodity futures and freight indices clear daily without statistical revision. They provide real-time visibility into global real demand (r\_real), forward inflation pass-through (pi\_e), fiscal and issuance risk (TP), and corporate/sovereign credit stress (CS).

# **2\. Complex-by-Complex Transmission Mechanism**

## **二、 分品种传导机制：从实物冲击到收益率曲线**

| Physical Complex | Primary Benchmarks & Structural Filters | Macro Signal | Fixed-Income Transmission & Target |
| :---- | :---- | :---- | :---- |
| **Shipping (航运)** | BDI (Dry Bulk / BDRY proxy), Drewry WCI & SCFI (Containers), Tanker rates; Filter: BDI vs. SCFI divergence | Separates real industrial capex demand (BDI) from geopolitical supply-chain bottlenecks (WCI/SCFI) | Container spikes lead Core Goods CPI/PPI by 1–2 quarters; chokepoint shocks raise long-end Term Premium (TP) |
| **Crude Oil & Fuel (原油与成品油)** | Brent/WTI Front, RBOB Gasoline, 3-2-1 Crack Spread; Filter: 1M–6M Futures Spread (Backwardation vs. Contango) | Anchor of Headline CPI & household inflation expectations; global consumption tax; petrodollar recycling | Tracks US 2Y/5Y/10Y TIPS Breakevens tick-for-tick; oil collapses stress energy-heavy US High Yield (HY) credit spreads |
| **Corn & Soybeans (玉米与大豆)** | CBOT Corn (ZC), Soybeans (ZS), Soymeal (ZM); Filter: Ethanol/Biofuel nexus, US vs. Brazil export basis | Locks in global animal feed costs (60–70% of protein cost) 6–12M forward; primary US-China trade tariff leverage | Drives food CPI stickiness; forces food-importing Emerging Markets (EM) into fiscal subsidy blowouts, FX drain, and sovereign spread widening |
| **Pork (猪肉)** | China Live Hog (DCE / MoA), CME Lean Hogs (HE); Filter: China Breeding Sow Inventory YoY (leads 10 months) & Hog-to-Grain Ratio | Core volatility engine of China CPI (Hog Cycle); spillover into global feed imports | Dictates China deflation vs. reflation inflection and PBOC easing room (RRR/policy rate cuts), directly driving 10Y/30Y CGB yields |

# **3\. System Architecture: How We Track & Generate Bond Signals**

## **三、 系统架构：四层量化基本面信号引擎（Quantamental Signal Engine）**

To prevent whipsaw from raw spot-price noise, the tracking system processes data through four disciplined quantitative layers:

## **Layer 1: Zero-Cost Automated Data Pipeline (数据抓取层)**

* **Automated Daily Market Feeds (via Python):** Pulls public FRED CSV endpoints (UST 2Y/10Y/30Y, 5Y/10Y TIPS Breakevens, 5Y5Y Forward Inflation, ICE BofA US HY OAS, WTI/Brent spot, Retail Gasoline) and Yahoo Finance futures (CL=F, BZ=F, RB=F, HO=F, ZC=F, ZS=F, ZM=F, HG=F, GC=F, BDRY, HE=F).  
* **Weekly/Monthly Physical Telemetry (manual\_physical\_inputs.csv):** Captures non-API physical benchmarks including spot BDI, SCFI/WCI container freight, Brent 1M–6M curve spread, China weekly live hog price, China monthly breeding sow YoY %, US Supercore Services YoY %, and a sovereign intervention flag.

## **Layer 2: Orthogonal Factor Synthesis & Base-Effect Math (双因子象限与基数推演)**

Every series is standardized using a **3-year rolling Z-Score** (standard deviations from 756-trading-day mean) and aggregated into two orthogonal composites:

* **Demand Impulse (I\_Demand):** 40% BDI \+ 35% Copper/Gold Ratio \+ 25% US 3-2-1 Crack Spread.  
* **Cost-Push Impulse (I\_CostPush):** 35% Crude Oil \+ 20% RBOB Gasoline \+ 20% Container Freight (WCI/SCFI) \+ 15% Corn/Soy Basket \+ 10% Pork.

**Four Macro Quadrants:**

1. **Demand-Pull Reflation (I\_Demand \>= \+0.5, I\_CostPush \>= \+0.5):** Bear Flattener (2s10s), Long TIPS Breakevens, Overweight HY Credit.  
2. **Cost-Push Stagflation Shock (I\_CostPush \>= \+0.5, I\_Demand \< \+0.5):** Bear Steepener (2s10s/5s30s), Cut Nominal 10Y–30Y Duration, Long TIPS, Underweight Food/Energy-Importing EM Sovereigns.  
3. **Synchronized Disinflationary Slowdown (I\_Demand \<= \-0.5, I\_CostPush \<= \-0.5):** Bull Steepener (Front-End Rate Cuts), Extend 10Y/30Y UST & CGB Duration, Short HY Energy.  
4. **Goldilocks Disinflation (I\_Demand \>= \+0.5, I\_CostPush \<= \-0.5):** Harvest 5Y Belly Carry & Roll-Down, Tighter IG/HY Spreads, Short Front-End Breakevens.  
* **Flat-Price CPI Base-Effect Simulator:** Holds current spot prices flat and calculates mechanical YoY % inflation contributions \+1M, \+3M, and \+6M forward against prior-year comps. Even elevated flat prices turn mathematically disinflationary against high prior-year bases, creating tactical bond entry windows.

## **Layer 3: Horizon-Segmented Trade Matrix (分时间段债市交易指引 T1–T4)**

Signals are matched strictly to their physical transmission lead-lag clock:

* **T1 — Pre-CPI Tactical (2–6 Weeks \| Lead-Lag: 2–4W):** Driven by RBOB Gasoline, Brent spot, and China weekly hog prices vs. base effects. **Expression:** US 2Y TIPS Breakevens / CPI Fixing Swaps.  
* **T2 — Policy Path Repricing (1–3 Months \| Lead-Lag: 1–2Q):** Driven by WCI/SCFI container freight, crude backwardation, and crack spreads feeding Core Goods CPI. **Expression:** SOFR Futures, US 2Y UST, 2s10s curve positioning.  
* **T3 — Cyclical Curve & Credit (3–9 Months \| Lead-Lag: 3–9M):** Driven by BDI, Copper/Gold ratio, and CBOT corn/soybeans impacting industrial PMI, Term Premium, and EM fiscal balances. **Expression:** UST 5s30s curve trades, 10Y–30Y nominal duration, HY Energy OAS, and EM Sovereign Relative Value pairs.  
* **T4 — China CGB Structural Cycle (6–12 Months \| Lead-Lag: 8–12M):** Driven by China monthly Breeding Sow Inventory YoY and Hog-to-Grain ratio anchoring future China CPI and PBOC easing room. **Expression:** 10Y/30Y CGB Futures (T / TL) and CGB–UST spread trades.

## **Layer 4: Dual-Gate Confirmation & Kill Criteria Circuit Breakers (双门槛与强制证伪红线)**

* **Dual-Gate Activation:** High-conviction trades require (1) \|Z-Score\| \>= 1.25 standard deviations AND (2) persistence for \>= 10 consecutive trading days, confirmed by physical backwardation/contango.  
* **Four Mandatory Kill Criteria (When to Override Commodity Signals):**  
  1. **Credit / Liquidity Crisis Override:** US HY OAS widens \>= \+75 bps over 1 month \-\> Flight-to-quality buying overrides inflation signals.  
  2. **Sovereign Intervention Override:** Active US SPR releases, China NDRC frozen pork reserve auctions, or export bans \-\> Administrative disruption breaks normal market pass-through.  
  3. **Supercore Services Decoupling:** US Supercore Services YoY \>= 4.0% despite falling energy/goods \-\> Sticky wage inflation prevents Fed rate cuts; do not aggressively buy 2Y UST.  
  4. **Contango Rejection:** Cost-Push Z \>= \+1.25 while Crude 1M–6M spread \< \$0 (Contango) \-\> Headline spike lacks physical tightness; treat bond sell-off as fadeable.

# **4\. Product Inventory & Operational Cadence**

## **四、 交付文件清单与日常自动化运转机制**

All system deliverables are archived in this Google Drive folder (`Commodity-to-Bond-Signal-System`):

* **commodity\_bond\_live\_system.zip:** Complete ready-to-deploy GitHub repository bundle (includes `.github/workflows/daily_update.yml` for automated weekday runs).  
* **index.html:** Interactive live-fetch web dashboard with 2D macro quadrant map, component stress-test sliders, T1–T4 trade matrix, flat-price CPI base-effect simulator, and Kill Criteria circuit breakers.  
* **commodity\_bond\_engine.py:** Zero-API-key Python ingestion and quantitative signal engine generating `dashboard_payload.json`, `weekly_signal_report.md`, and `signal_history.csv`.  
* **manual\_physical\_inputs.csv:** Weekly/monthly physical telemetry input log.  
* **Commodity\_Bond\_Signal\_Tracker.xlsx:** 4-tab institutional Excel model (Desk Dashboard, Physical Inputs, Base-Effect Simulator, Kill Criteria) with live formulas and conditional formatting.  
* **dashboard\_payload.json & weekly\_signal\_report.md:** Verified sample output payload and bilingual desk note.  
* **README.md:** Step-by-step deployment instructions for free live hosting via GitHub Pages \+ GitHub Actions (or private VM cron).

## **Ongoing Maintenance Cadence (运转节奏)**

* **Daily (Mon–Fri 5:30 PM CT — Automated):** GitHub Actions or cloud cron executes `commodity_bond_engine.py`, refreshes FRED and Yahoo Finance data, and updates `dashboard_payload.json` so the live web dashboard reflects each day's market close automatically.  
* **Weekly (Sunday — 2 Minutes):** Append one row to `manual_physical_inputs.csv` (latest BDI, WCI/SCFI, Brent 1M–6M spread, China hog price). Committing the edit automatically triggers a live rebuild.  
* **Monthly (Mid-Month — 2 Minutes):** Update China Breeding Sow Inventory YoY %, US Supercore Services YoY %, and the sovereign intervention flag to recalibrate T4 CGB signals and Kill Criteria.

---

# **完整中文版：大宗商品—债市交易信号追踪体系总览**

**日期：** 2026年12月12日  
**定位与目标：** 机构级投研与交易台参考手册，系统阐明固定收益与债券交易台**为什么（Why）**必须追踪航运、原油、玉米、大豆与猪肉期货，以及本自动化量化基本面系统**如何（How）**将高频实物遥测数据转化为分时间段、可执行的债券交易指引。  
---

## **一、 核心底层逻辑：为什么债券交易台必须追踪实物与大宗商品期货**

在机构固定收益与宏观交易台（利率、通胀与信用交易台）的框架下，追踪航运运价、原油、玉米、大豆与猪肉绝非跨界“炒商品”，而是在官方滞后宏观数据公布前，对主权债与信用债定价核心因子进行**高频实时测算（Nowcasting）**。

从第一性原理出发，任何名义债券的收益率均可拆解为四个结构性变量：  
**名义收益率 \= 实际利率 (r\_real) \+ 通胀预期 (pi\_e) \+ 期限溢价 (TP) \+ 信用利差 (CS)**

* **官方数据的结构性滞后痛点：** 官方 CPI、核心 PCE、PPI 与 GDP 数据通常滞后实体经济 2 至 6 周，且后续经常出现大幅修正。债券交易台必须在数据发布前就完成久期（Duration）、收益率曲线陡峭化/平坦化（Curve Positioning）以及抗通胀债券盈亏平衡通胀（TIPS Breakevens）的头寸布局。  
* **不可篡改的日频实物遥测：** 大宗商品期货与航运运价指数每日实时出清、无统计修正风险。它们为交易台提供观测全球实体总需求（驱动实际利率 r\_real）、未来通胀传导路径（驱动通胀预期 pi\_e）、主权财政补贴与发债压力（驱动期限溢价 TP）以及企业/主权违约风险（驱动信用利差 CS）最直接的前瞻窗口。

---

## **二、 分品种传导机制：从实物冲击到收益率曲线**

| 实物板块 | 核心基准与结构性过滤指标 | 核心宏观映射信号 | 债市定价传导路径与交易标的 |
| :---- | :---- | :---- | :---- |
| **航运** | 波罗的海干散货指数 BDI（或 BDRY 代理）、德路里集运指数 WCI 与上海集运指数 SCFI、油轮运价；过滤指标：BDI 与 SCFI 的剪刀差背离 | 将真实工业资本开支需求（BDI）与地缘政治供应链堵点（WCI/SCFI）精准剥离 | 集装箱运价飙升领先欧美核心商品 CPI/PPI 约 1–2 个季度；咽喉航道（红海、霍尔木兹、巴拿马运河）受阻直接推升长端期限溢价（TP） |
| **原油与成品油** | 布伦特/WTI 近月期货、RBOB 汽油期货、美国 3-2-1 裂解价差；过滤指标：原油 1M–6M 跨期价差（现货升水 Backwardation vs. 贴水 Contango） | 整体通胀（Headline CPI）与居民通胀预期的定价之锚；全球累退性“消费税”；石油美元回流规模 | 与美国 2Y/5Y/10Y TIPS 盈亏平衡通胀逐日共振；油价暴跌冲击能源权重极高的美国高收益债（HY）违约预期与信用利差 |
| **玉米与大豆** | CBOT 玉米 (ZC)、大豆 (ZS)、豆粕 (ZM)；过滤指标：生物燃料（乙醇/生物柴油）掺混价差、美湾与巴西出口升贴水 | 锁定未来 6–12 个月全球动物饲料成本（占养殖成本 60%–70%）与蛋白通胀；中美贸易关税反制核心筹码 | 推高全球食品通胀黏性；迫使粮食净进口新兴市场（EM）扩大财政补贴、消耗外汇储备，导致主权信用利差走阔与本币贬值 |
| **猪肉** | 大商所生猪期货 / 全国外三元均价、CME 瘦肉猪 (HE)；过滤指标：中国能繁母猪存栏同比（领先 10 个月出栏）与猪粮比 | 中国 CPI 核心波动引擎（猪周期）；中国占全球约半数消费量，产能冲击会溢出至全球谷物与肉类进口 | 直接决定中国通缩/再通胀拐点以及人民银行（PBOC）降准降息政策空间，是定价 10Y/30Y 中国国债（CGB）收益率曲线的关键变量 |

---

## **三、 系统架构：四层量化基本面信号引擎（Quantamental Signal Engine）**

为了剔除单一现货价格的季节性、资金博弈与短期噪音干扰，本追踪系统通过四个严密的量化层级输出债市交易信号：

### **第一层：零成本自动化数据管道（数据抓取层）**

* **自动化日频市场数据（Python 脚本抓取）：** 无需任何付费 API 密钥，直接拉取公开 FRED CSV 接口（美债 2Y/10Y/30Y 收益率、5Y/10Y TIPS 盈亏平衡通胀、5Y5Y 远期通胀预期、美债高收益利差 ICE BofA US HY OAS、WTI/布伦特现货、美国汽油零售价）及雅虎财经期货数据（CL=F、BZ=F、RB=F、HO=F、ZC=F、ZS=F、ZM=F、HG=F、GC=F、BDRY、HE=F）。  
* **周频/月频实物遥测日志（manual\_physical\_inputs.csv）：** 记录无免费日频 API 的关键实物指标，包括 BDI 现货、SCFI/WCI 集运运价、布伦特原油 1M–6M 跨期价差、中国周度生猪均价、中国月度能繁母猪存栏同比、美国超级核心服务通胀（Supercore Services）同比，以及主权政策干预开关。

### **第二层：正交双因子象限合成与基数效应推演**

对每个追踪序列计算 **3 年滚动 Z-Score**（基于 756 个交易日均值与标准差的偏离倍数），并加权合成为两个相互正交的宏观冲量因子：

* **工业需求冲量因子 (I\_Demand)：** 40% BDI 干散货 \+ 35% 铜金比 \+ 25% 美国 3-2-1 裂解价差。  
* **供给成本冲量因子 (I\_CostPush)：** 35% 原油 \+ 20% RBOB 汽油 \+ 20% 集装箱运价 (WCI/SCFI) \+ 15% 玉米/大豆谷物篮子 \+ 10% 猪肉。  
1. **需求拉动型再通胀 (I\_Demand \>= \+0.5 且 I\_CostPush \>= \+0.5)：** 美债 2s10s 熊平（Bear Flattener）、做多 TIPS 盈亏平衡通胀、超配高收益信用债（HY）。  
2. **供给冲击型滞胀 (I\_CostPush \>= \+0.5 且 I\_Demand \< \+0.5)：** 美债 2s10s/5s30s 熊陡（Bear Steepener）、削减 10Y–30Y 名义美债久期、做多 TIPS、低配粮食/能源净进口新兴市场主权债。  
3. **总需求同步萎缩与通缩回落 (I\_Demand \<= \-0.5 且 I\_CostPush \<= \-0.5)：** 美债牛陡（Bull Steepener，抢跑短端激进降息）、拉长 10Y/30Y 美债与中债久期、做空高收益能源债对冲违约风险。  
4. **温和增长与商品通缩 / 金发姑娘 (I\_Demand \>= \+0.5 且 I\_CostPush \<= \-0.5)：** 布局 5Y 曲线中段赚取票息与骑乘收益（Carry & Roll-Down）、收窄投资级/高收益信用利差、做空短端盈亏平衡通胀。  
* **价格横盘 CPI 同比基数模拟器（Flat-Price Base-Effect Simulator）：** 假设当前商品现货价格维持横盘不变，滚动测算未来 \+1 个月、+3 个月和 \+6 个月相对去年同期基数的机械同比涨幅（YoY %）。即便油价维持高位横盘，面对去年同期高基数时仍会在数学上转化为通缩拖累，从而精准识别战术性做多债券的窗口。

### **第三层：分时间段债市交易指引矩阵（T1–T4）**

严格按照不同实物资产的物理传导滞后期匹配债券头寸，避免用长周期变量博弈短线数据：

* **T1 — 超短线 CPI 数据前瞻（2–6 周 \| 传导时滞：2–4 周）：** 由 RBOB 汽油、布伦特现货与中国周度猪价对比基数效应驱动。**核心表达：** 美国 2Y TIPS 盈亏平衡通胀 / CPI 零息互换（CPI Fixing Swaps）。  
* **T2 — 短周期央行政策路径重定价（1–3 个月 \| 传导时滞：1–2 个季度）：** 由 WCI/SCFI 集运运价、原油现货升水（Backwardation）与裂解价差向核心商品通胀传导驱动。**核心表达：** SOFR 利率期货、美国 2Y 国债、2s10s 曲线形态交易。  
* **T3 — 中周期曲线形态与信用分化（3–9 个月 \| 传导时滞：3–9 个月）：** 由 BDI、铜金比及 CBOT 玉米/大豆影响全球工业 PMI、期限溢价（TP）与新兴市场财政平衡驱动。**核心表达：** 美债 5s30s 曲线交易、10Y–30Y 名义美债久期、高收益能源债利差（HY Energy OAS）、新兴市场主权债相对价值（多出口国 vs. 空净进口国）。  
* **T4 — 中国国债结构性政策周期（6–12 个月 \| 传导时滞：8–12 个月）：** 由中国月度能繁母猪存栏同比与猪粮比锁定未来中国 CPI 中枢及央行宽松空间驱动。**核心表达：** 中国 10Y/30Y 国债期货（T / TL）及中美利差（CGB–UST Spread）交易。

### **第四层：双门槛确认与强制证伪红线（熔断机制）**

* **双门槛触发标准（Dual-Gate Activation）：** 仅当（1）核心因子 Z-Score 绝对值 \>= 1.25 倍标准差，且（2）信号连续维持 \>= 10 个交易日并得到期货期限结构同向验证时，才触发“高置信度（HIGH CONVICTION）”方向性债市头寸。  
* **四大强制证伪红线（Kill Criteria — 何时屏蔽商品信号）：**  
  1. **信用/流动性危机覆盖：** 美国高收益债利差（HY OAS）单月急扩 \>= \+75 bps ➔ 市场切换至“避险抢购主权债（Flight to Quality）”，彻底压倒商品通胀担忧。  
  2. **主权行政强行干预：** 美国释放战略石油储备（SPR）、中国发改委启动中央冻猪肉收储/抛储、或主要产出国实施出口禁令 ➔ 行政干预打断市场化传导链条，暂停对应商品信号交易。  
  3. **超级核心服务通胀脱钩：** 商品大跌但美国超级核心服务通胀（Supercore Services YoY）黏性维持 \>= 4.0% ➔ 薪资通胀掣肘美联储降息，切忌因商品下跌而盲目激进做多 2Y 美债。  
  4. **期限结构贴水证伪（Contango Rejection）：** 成本冲量 Z-Score \>= \+1.25 但原油 1M–6M 跨期价差 \< 0 美元（处于贴水 Contango）➔ 现货并无真实断供，地缘新闻引发的债市抛售应视为反向逢低买入机会（Fade the spike）。

---

## **四、 交付文件清单与日常自动化运转节奏**

本系统全部交付成果均已归档于当前 Google Drive 文件夹（Commodity-to-Bond-Signal-System）：

* **commodity\_bond\_live\_system.zip：** 开箱即用的完整 GitHub 仓库部署包（内置 `.github/workflows/daily_update.yml` 定时任务，支持免费搭建自动更新的 GitHub Pages 实时网页终端）。  
* **index.html：** 交互式实时网页仪表盘，打开后自动拉取最新 `dashboard_payload.json`，集成 2D 宏观象限散点图、滑块压力测试、T1–T4 债市交易矩阵、价格横盘 CPI 基数模拟器与四大熔断红线面板。  
* **commodity\_bond\_engine.py：** 零付费 API 的 Python 数据抓取与量化信号引擎，运行后自动生成 `dashboard_payload.json`、`weekly_signal_report.md` 及 `signal_history.csv`。  
* **manual\_physical\_inputs.csv：** 周频/月频实物遥测人工录入模板。  
* **Commodity\_Bond\_Signal\_Tracker.xlsx：** 四标签页机构级 Excel 模型（交易台总览、实物输入与 Z-Score 引擎、基数效应模拟器、证伪红线审计），内置动态公式与条件格式。  
* **dashboard\_payload.json 与 weekly\_signal\_report.md：** 已验证的基准输出 JSON 数据包及中英双语周度交易台简报。  
* **README.md：** 5 分钟零运维上线 GitHub Pages 实时网站及云端定时部署指南。

### **日常持续维护节奏**

* **每日收盘后（周一至周五美国中部时间 17:30 — 全自动）：** GitHub Actions 或云端服务器定时任务自动运行 `commodity_bond_engine.py`，拉取最新 FRED 与雅虎财经数据并覆盖更新 `dashboard_payload.json`，在线网页刷新即可查看最新收盘信号。  
* **每周一次（周日 — 约 2 分钟）：** 在 GitHub 中打开 `manual_physical_inputs.csv` 追加一行最新周度数据（BDI、WCI/SCFI、布伦特 1M–6M 价差、中国生猪均价），提交保存后将自动触发工作流在 60 秒内刷新在线仪表盘。  
* **每月一次（月中 — 约 2 分钟）：** 更新中国能繁母猪存栏同比、美国超级核心服务通胀同比及主权政策干预标志，完成对 T4 中国国债信号及熔断红线的月度校准。