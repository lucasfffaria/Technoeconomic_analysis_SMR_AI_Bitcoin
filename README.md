# Supplementary material

**Techno-economic assessment of small modular reactors for artificial intelligence data centres and Bitcoin mining: dedicated versus shared supply with conventional and advanced reactor technologies**

This folder holds what is needed to document, check and repeat the results of the article: the two supplementary documents, the model code, the input data, the result files from which every table and figure is drawn, and a machine-checked proof of the dispatch rule. Paths below are relative to this folder.

## 1. Contents

```
Supplementary_Material_1_revised.docx   model formulation, data, verification and additional results
                                        (Sections S1–S7, Tables S1–S13, Figs. S1–S5)
Supplementary_Material_2_revised.docx   extended background, model description, results and discussion,
                                        and the analyses added in the revision of the article
                                        (Sections S8–S14, Tables S14–S29, Figs. S6–S8)
README.md                               this file
code/                           model and analysis scripts (Python)
data/raw/                       input data: hourly electricity prices and daily Bitcoin network data
results/                        result files of all analyses (CSV, JSON)
lean/                           Lean 4 formalisation of the hourly dispatch
```

Supplementary Material 1 covers the model formulation (S1), parameters and probability distributions (S2), the electricity price data (S3), the calibration of the mining model (S4), verification (S5, with the formal verification in S5.1), additional results (S6) and reproducibility (S7). Supplementary Material 2 continues the numbering with the background (S8), the extended description of the model (S9), the results that the article summarises (S10), the extended discussion (S11) and the analyses added in the revision of the article: reliability of supply (S12), statistics of mining revenue, drift and stress tests (S13) and further sensitivities (S14). In the tables below, section, table and figure numbers without the prefix S refer to the revised article.

**Version.** This is the version of the revised article (first revision). It differs from the version of the first submission in two points of the model, described in Section S1.1 and S1.2 of Supplementary Material 1: the expected flows are computed exactly over the availability states of the plant instead of from a simulated outage record, and in regime G imports are limited to the contracted backup of one module. The base-case results of the first submission are kept in `results/base_results_submitted.csv` for comparison.

## 2. Code

All scripts are run from `code/`. They read `data/raw/` and `results/` and write to `results/`; no other location is used.

| File | Purpose | Article and supplement |
|---|---|---|
| `model.py` | Parameters of the two reactors, of the economy and of mining (`Tech`, `Econ`, `Mining`, `ipwr()`, `fhr()`); availability states of the plant and AI-load generator; hourly dispatch; mining netback process; life-cycle evaluation | Sections 2.1–2.7; S1; Tables 2, 3, S1 |
| `markets.py` | Loads the hourly price series, converts them to 2025 USD and defines the market-years; run as a script it writes `results/market_stats.csv` | Section 2.8; S3; Table S3 |
| `prepare_prices.py` | Converts the files downloaded from ERCOT, CCEE and Ember into the compact hourly tables of `data/raw/` | S3 |
| `common.py` | Shared helpers: hourly records, netback paths, expectation over paths, optimisation of mining capacity, random seeds | Section 2.4 |
| `run_base.py` | Base case: all scenarios for both reactors | Sections 3.1–3.3; Tables 5, 6; Fig. 3; Fig. S4; Tables S14, S16 |
| `run_firming.py` | Alternative ways of firming an off-grid campus | Section 3.4; Figs. 3, 4; Table A.1 |
| `run_markets.py` | Export and mining outlets in 374 market-years | Section 3.5; Fig. 5; Tables S6, S7 |
| `run_sens.py` | Deterministic sensitivities, two-way maps and design variants (one function per analysis; see "Repeating the analyses" below) | Sections 3.6, 3.8, 3.9; Figs. 6, 7; Figs. S7, S8; Tables S5, S8–S12, S15 |
| `run_mc.py` | Monte Carlo propagation of uncertainty, with independent or correlated inputs | Section 3.7; Fig. 8; Fig. S5; Tables S13, S26 |
| `run_revision.py` | Analyses added in the revision (one function per analysis): comparators, contract term, reliability, avoidable fuel cost, size of the AI campus, other interruptible loads, grid parameters, tax credits and refurbishment, drift and dispersion of the netback, staged construction | Sections 3.1, 3.3, 3.4, 3.6–3.9; Fig. 9; Tables 5, 6; S12–S14; Tables S17, S18, S20–S29 |
| `netback_stats.py` | Annual statistics, trends, stationarity tests and autoregressive estimates of the frontier netback (needs `statsmodels`) | Section 2.4; Table 4; S13; Table S19 |
| `verify_lp.py` | Compares the closed-form dispatch with the linear programme solved with HiGHS | S5 |
| `export_figure_data.py` | Writes the series plotted in Figs. 2, S1, S2, S3 and S6 | Table S4 |
| `facts.py` | Collects in `results/facts.json` the numbers quoted in the text of the article and of the supplementary documents, and the tables of the article that are generated from the result files (Tables 4, 5, 6, A.1 and A.2) | – |
| `requirements.txt` | Python packages required | – |

Parameter values are defined in `model.py` (data classes `Tech`, `Econ` and `Mining`) and listed in Tables 2 and 3 of the article and in Tables S1, S2 and S14. The input distributions of the Monte Carlo analysis are in `run_mc.py` (Table S2). Exchange rates and the consumer price index used to convert prices are constants in `markets.py` (Section S3).

## 3. Data

The price data are described in Section S3 and Table S3 of Supplementary Material 1, and the Bitcoin network data in Section S4 and Table S4. The files were retrieved in November 2026.

| File | Content | Source | Terms of use stated by the source |
|---|---|---|---|
| `emda_caiso_lmp.csv`, `emda_ercot_lmp.csv`, `emda_isone_lmp.csv`, `emda_miso_lmp.csv`, `emda_nyiso_lmp.csv`, `emda_pjm_lmp.csv`, `emda_spp_lmp.csv` | Hourly day-ahead prices of seven US ISO/RTOs, January 2017 to November 2021, USD/MWh (nominal); one row per day, 24 hourly columns | COVID-EMDA+ data hub (Ruan et al., Joule 4 (2020) 2322–2337) | Repository under the MIT licence; the prices originate from the ISO/RTOs |
| `ercot_dam_hourly.csv.gz` | Hourly day-ahead settlement point prices of ERCOT hubs and load zones from January 2020, USD/MWh (nominal), hour beginning, local time | ERCOT, report NP4-180-ER "Historical DAM load zone and hub prices" | Public market information; ERCOT terms of use |
| `ccee_pld_hourly.csv.gz` | Hourly spot price (PLD) of the four Brazilian submarkets from January 2021, BRL/MWh (nominal), hour beginning, local time | CCEE, open data portal, dataset "PLD horário" | CC BY 4.0 |
| `ember_europe_hourly.csv.gz` | Hourly day-ahead prices by country from January 2015, EUR/MWh (nominal), UTC | Ember, European wholesale electricity price data | CC BY 4.0 |
| `btc_coinmetrics.csv` | Daily Bitcoin network metrics from January 2009 to May 2026 (miner revenue, hashrate, price and others) | Coin Metrics, community network data | CC BY-NC 4.0 (non-commercial use) |

The three compressed tables were written by `prepare_prices.py` from the files published by the sources (yearly ERCOT reports, yearly CCEE files and the Ember country files). Those original downloads are not included; they can be obtained from the sources cited in the reference list of the article and, once the compressed archives are extracted, converted with

```
python prepare_prices.py <folder with the downloaded files> ../data/raw
```

The analyses use the price series up to October 2026; later hours present in the files are not used. Redistribution of the data files is subject to the terms of each source; the Coin Metrics data are licensed for non-commercial use only.

## 4. Results

Every number, table and figure of the article and of the supplementary documents is drawn from the files below.

| File | Written by | Used in |
|---|---|---|
| `base_results.csv` | `run_base.py` | Tables 5, 6, A.1 and A.2; Fig. 3; Tables S14 and S16 |
| `base_results_submitted.csv` | – (copy of `base_results.csv` of the first submission) | comparison of the two versions |
| `base_M_curves.csv` | `run_base.py` | Fig. S4 |
| `Mstar_base.json` | `run_base.py` | Tables 5 and S14 (optimal mining capacity); read by the other analysis scripts |
| `firming.csv` | `run_firming.py` | Fig. 4 |
| `firming_flex_sweep.csv` | `run_firming.py` | Figs. 3 and 4; Table A.1 |
| `markets_iPWR.csv`, `markets_FHR.csv` | `run_markets.py iPWR`, `run_markets.py FHR` | Fig. 5; Tables S6 and S7 |
| `market_stats.csv` | `markets.py` | Table S3; Fig. S7 |
| `sens_oneway.csv` | `run_sens.py oneway` | Fig. 6; Table S8 |
| `map_occ_wacc.csv` | `run_sens.py occ_wacc_map` | Fig. 7 |
| `map_outlet.csv` | `run_sens.py outlet_map` | Fig. S7 |
| `granularity.csv` | `run_sens.py granularity` | Fig. S8a; Table S11 |
| `rampup.csv` | `run_sens.py rampup` | Fig. S8b; Table S12 |
| `breakeven_btc.csv` | `run_sens.py breakeven_btc` | Section 3.2; Section S10.1 |
| `policy.csv` | `run_sens.py policy` | Table S15 |
| `export_cap.csv` | `run_sens.py export_cap` | Table S10 |
| `mining_policy.csv` | `run_sens.py mining_policy` | Table S5 |
| `stress.csv` | `run_sens.py stress` | Table S9 |
| `threshold_check.csv` | `run_sens.py threshold_check` | Section S4 |
| `mc.csv` | `run_mc.py 5000` | Fig. 8; Fig. S5; Tables S13 and S26 |
| `mc_corr.csv` | `run_mc.py 5000 corr` | Section 3.7; Table S26 |
| `netback_annual.csv` | `netback_stats.py` | Table 4 |
| `netback_trend.csv`, `netback_tests.csv`, `netback_ar1.csv` | `netback_stats.py` | Section 2.4; Table S19 |
| `rev_comparators.csv`, `rev_comparators_markets.csv` | `run_revision.py comparators` | Section 3.1; Table 5; Fig. 3 (supply from the grid alone) |
| `rev_real_nominal.csv`, `rev_tenor.csv` | `run_revision.py tenor` | Section 3.1; Table S25 |
| `rev_emergency.csv`, `rev_emergency_events.csv`, `rev_availability.csv` | `run_revision.py reliability` | Section 3.1; Table 6; Section S5; Table S17 |
| `rev_commoncause.csv`, `rev_availgrowth.csv` | `run_revision.py reliability` | Section 3.9; Table S18 |
| `rev_fuel.csv` | `run_revision.py fuel` | Section 3.3; Table S23 |
| `rev_ai_peak.csv` | `run_revision.py ai_peak` | Section 3.8; Fig. 9; Table S28 |
| `rev_altloads.csv`, `rev_altloads_map.csv` | `run_revision.py alt_loads` | Section 3.4; Table S27 |
| `rev_grid_params.csv` | `run_revision.py grid_params` | Section 3.6; Table S24 |
| `rev_finance.csv` | `run_revision.py finance` | Sections 2.7 and 3.6; Table S25 |
| `rev_drift.csv`, `rev_sigma_rho.csv`, `rev_stress.csv` | `run_revision.py drift` | Sections 3.3, 3.6 and 3.7; Tables S20–S22 |
| `rev_drift_uncertain.csv` | `run_revision.py drift_uncertain` | Mining credit with the drift of the netback as the only uncertain input (Section 3.7; Section S13.2) |
| `rev_staged.csv` | `run_revision.py staged` | Section 3.9; Table S29 |
| `verify_lp.json` | `verify_lp.py` | Section S5 |
| `hashprice_frontier.csv` | `export_figure_data.py` | Fig. 2; Fig. S2; Table S4; read by `netback_stats.py` |
| `fig04_dispatch_series.csv` | `export_figure_data.py` | Fig. S6 |
| `figS1_price_series.csv` | `export_figure_data.py` | Fig. S1 |
| `figS3_availability_shares.csv`, `figS3_ai_load.csv` | `export_figure_data.py` | Fig. S3 |
| `facts.json` | `facts.py` | Numbers quoted in the text |

Fig. 1 is a schematic and uses no result file. Units are MW, MWh and constant 2025 USD. In the result tables, `lcai` is the break-even AI price (USD/MWh), `lcoe` the levelised cost of electricity, `npv` the net present value, `M` the mining capacity (MW), and columns starting with `E_` are annual energies; the scenario codes are those of Section 2.1 of the article (Table S14).

## 5. Repeating the analyses

**Software.** The results were produced with Python 3.13.18, NumPy 2.5.3, SciPy 1.18.1 and pandas 3.0.5. `statsmodels` 0.15.0 is needed only by `netback_stats.py` and `openpyxl` only by `prepare_prices.py`. To install the packages:

```
pip install -r code/requirements.txt
```

**Commands.** From `code/`, in this order (`run_base.py` must come first, because the other scripts read `Mstar_base.json` and `base_results.csv`):

```
python markets.py
python run_base.py
python run_firming.py
python run_markets.py iPWR
python run_markets.py FHR
python run_sens.py oneway occ_wacc_map outlet_map granularity rampup breakeven_btc policy export_cap mining_policy stress threshold_check
python run_mc.py 5000
python run_mc.py 5000 corr
python verify_lp.py
python export_figure_data.py
python netback_stats.py
python run_revision.py
python facts.py
```

`run_markets.py` takes the reactor as argument and writes `markets_iPWR.csv` or `markets_FHR.csv`. `run_sens.py` runs the analyses named on the command line, so that any of them can be repeated alone. `run_mc.py` takes the number of draws and, optionally, the word `corr` for the variant with correlated inputs (written to `mc_corr.csv`); it uses two processes. `run_revision.py` runs all its analyses, or those named on the command line (`comparators`, `tenor`, `reliability`, `fuel`, `ai_peak`, `alt_loads`, `grid_params`, `finance`, `drift`, `staged`); `comparators` reads the result files of `run_markets.py`, and `netback_stats.py` reads `hashprice_frontier.csv`, written by `export_figure_data.py`.

**Running time.** The exact treatment of the availability states makes the revised model several times slower than the submitted one. On a two-core machine the whole sequence takes of the order of five hours. The times that follow were measured with two or three scripts running at the same time, so that they are upper bounds for a script run alone: `run_markets.py` about one hour for each reactor; `run_sens.py` about 85 minutes in total (`oneway` 32 minutes, `outlet_map` 22 minutes, `rampup` 16 minutes, `granularity` 7 minutes, the other analyses a few minutes or less); `run_mc.py 5000` between 40 and 65 minutes for each of the two runs; `run_revision.py` about 100 minutes in total (`drift` and `alt_loads` about 33 minutes each, `fuel`, `grid_params`, `finance`, `ai_peak` and `staged` 11–13 minutes each, `reliability` 2–3 minutes, `drift_uncertain` 2 minutes, the others a few seconds); `run_firming.py`, `run_base.py`, `netback_stats.py` and the remaining scripts a few minutes or less each.

**Exactness.** Random seeds are fixed (`common.py`, `run_mc.py`), so that a rerun with the versions above returns the same files. With other versions of the libraries, differences in the last digits are possible.

**Other price series.** To use other hourly prices, add to `markets.py` a loader that returns an array of 8,760 prices in 2025 USD/MWh and rerun `run_markets.py`.

## 6. Formal verification (`lean/`)

Section S5.1 of Supplementary Material 1 reports a proof, checked by the Lean 4 kernel, that the merit-order dispatch (S12)–(S20) is feasible and solves the linear programme (S3)–(S11).

| File | Content |
|---|---|
| `SmrDispatch/Dispatch.lean` | Definitions (hour, dispatch, constraints, operating margin, merit order) and the proofs |
| `SmrDispatch/Audit.lean` | Prints the axioms on which each main theorem depends |
| `SmrDispatch.lean` | Root of the library |
| `lakefile.toml`, `lean-toolchain`, `lake-manifest.json` | Project configuration: Lean 4.35.0 and Mathlib v4.35.0, with the revision of every dependency |
| `check_statements.py` | Tests the statements on random instances with exact rational arithmetic and against the linear programme (Python; independent of Lean) |

To check the proofs, install Lean with `elan` and run, from `lean/`:

```
lake exe cache get
lake build
```

The first command downloads the compiled Mathlib library (several gigabytes, written to `lean/.lake/`, which is not part of this package). The build must end without errors. `Audit.lean` then lists, for each theorem, the axioms `propext`, `Classical.choice` and `Quot.sound` (two theorems use only `propext` and `Quot.sound`); `sorryAx` must not appear. The build prints style warnings from the Mathlib linter (an unused instance argument and deprecated lemma names), which do not affect the proofs.

The statements hold for data in any linearly ordered field, in particular the rational and the real numbers.

| Theorem | Statement |
|---|---|
| `meritOrder_feasible` | With non-negative capacities and AI load, the merit order satisfies (S4)–(S11) |
| `meritOrder_optimal` | Under `Hour.Ordered`, no feasible dispatch earns a larger margin in the hour |
| `horizon_optimal` | The same for the sum over any set of hours, the objective (S3) |
| `Feasible.nuclear_only` | In every feasible dispatch, mining and export never coincide with imports, tier-1 firming or emergency generation |
| `mining_only_if_profitable`, `export_only_if_profitable` | Conditions (15) and (16) of the article |
| `margin_mono_mining` | The optimal margin of an hour never decreases when mining capacity is added |
| `meritOrder_solves_real` | Feasibility and optimality stated for real numbers |
| `ordering_condition_needed` | Counterexample: without the condition on the tier-1 resource the rule is not optimal |

`Hour.Ordered` is the hypothesis of the optimality theorem (Section S1.2): the tier-1 firming resource costs no more than emergency generation (`c1 ≤ cb`) and, where it is available together with grid imports, no more than imports (`B1 = 0 ∨ Gi = 0 ∨ c1 ≤ p + τg`).

`check_statements.py` tests the statements, not the proofs. On 60,000 random hours the merit order is feasible in all of them and equals the optimum of the linear programme in every hour that satisfies `Hour.Ordered`; when the condition on the tier-1 resource fails, the rule is suboptimal in about 30 % of the hours. It is run with `python check_statements.py` from `lean/` and takes one to two minutes.

## 7. Limitations

The package ends at the result files: the drawing of the figures and the typesetting of the documents are not part of it. The original files downloaded from the market operators are not redistributed (see "Data" above). The proof concerns the dispatch rule as written in Section S1.2 of Supplementary Material 1; that the code implements this rule is checked numerically by `verify_lp.py`. Results for the FHR rest on assumed cost and performance parameters, as discussed in Section 4.3 of the article.
