"""facts.py - collect every result number quoted in the manuscript from the result files."""
import os, json
import numpy as np, pandas as pd
from scipy.stats import spearmanr
HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
R = lambda f: pd.read_csv(os.path.join(RES, f))
F = {}


def put(k, v, d=0):
    F[k] = f"{v:,.{d}f}".replace("-", "−")


b = R("base_results.csv").set_index(["tech", "config"])
L = {"iPWR": dict(ai="A", btc="B", sh="C"), "FHR": dict(ai="D", btc="E", sh="F")}
for tech in ("iPWR", "FHR"):
    t = tech.lower()
    put(f"{t}_lcoe", b.loc[(tech, "AI-I"), "lcoe"], 0)
    put(f"{t}_lcoe1", b.loc[(tech, "AI-I"), "lcoe"], 1)
    put(f"{t}_avail", 100 * b.loc[(tech, "AI-I"), "avail"], 1)
    for reg in "IXG":
        a, c = b.loc[(tech, f"AI-{reg}")], b.loc[(tech, f"AI+BTC-{reg}")]
        put(f"{t}_ai_{reg}", a["lcai"]); put(f"{t}_ai_{reg}1", a["lcai"], 1)
        put(f"{t}_sh_{reg}", c["lcai"]); put(f"{t}_sh_{reg}1", c["lcai"], 1)
        put(f"{t}_sh_{reg}_p10", c["lcai_p10"]); put(f"{t}_sh_{reg}_p90", c["lcai_p90"])
        put(f"{t}_d_{reg}", a["lcai"] - c["lcai"], 1)
        put(f"{t}_dpct_{reg}", 100 * (a["lcai"] - c["lcai"]) / a["lcai"], 1)
        put(f"{t}_M_{reg}", c["M"])
        put(f"{t}_minecf_{reg}", 100 * c["mine_cf"])
        put(f"{t}_Emine_{reg}", c["E_mine"] / 1e3)
        put(f"{t}_npv_ai_{reg}", a["npv"] / 1e9, 2); put(f"{t}_npv_sh_{reg}", c["npv"] / 1e9, 2)
        put(f"{t}_util_ai_{reg}", 100 * a["util"]); put(f"{t}_util_sh_{reg}", 100 * c["util"])
        put(f"{t}_Eexp_ai_{reg}", a["E_exp"] / 1e3); put(f"{t}_Eexp_sh_{reg}", c["E_exp"] / 1e3)
    put(f"{t}_Eai_I", b.loc[(tech, "AI-I"), "E_ai"] / 1e3); put(f"{t}_Eai_G", b.loc[(tech, "AI-G"), "E_ai"] / 1e3)
    put(f"{t}_Ebak_I", b.loc[(tech, "AI-I"), "E_bak"] / 1e3, 1)
    put(f"{t}_Eimp_G", b.loc[(tech, "AI-G"), "E_imp"] / 1e3, 1)
    put(f"{t}_imp_share_G", 100 * b.loc[(tech, "AI-G"), "E_imp"] / b.loc[(tech, "AI-G"), "E_ai"], 1)
    put(f"{t}_islanding_penalty", b.loc[(tech, "AI-I"), "lcai"] - b.loc[(tech, "AI-G"), "lcai"], 0)
    put(f"{t}_pen_recovered", 100 * (b.loc[(tech, "AI-I"), "lcai"] - b.loc[(tech, "AI+BTC-I"), "lcai"]) /
        (b.loc[(tech, "AI-I"), "lcai"] - b.loc[(tech, "AI-G"), "lcai"]), 0)
    put(f"{t}_export_value", b.loc[(tech, "AI-I"), "lcai"] - b.loc[(tech, "AI-X"), "lcai"], 1)
    put(f"{t}_both_value", b.loc[(tech, "AI-I"), "lcai"] - b.loc[(tech, "AI+BTC-X"), "lcai"], 1)
    for cfg, key in (("BTC-I", "btc_I"), ("BTC-G", "btc_G"), ("GRID", "grid")):
        r = b.loc[(tech, cfg)]
        put(f"{t}_npv_{key}", r["npv"] / 1e9, 2); put(f"{t}_npvkw_{key}", r["npv_per_kw"], 0)
        put(f"{t}_cover_{key}", 100 * r["pv_coprod"] / r["pv_cost_total"], 0)
    put(f"{t}_minecf_btcI", 100 * b.loc[(tech, "BTC-I"), "mine_cf"])
    put(f"{t}_util_grid", 100 * b.loc[(tech, "GRID"), "util"])
put("tech_gap_G", b.loc[("FHR", "AI-G"), "lcai"] - b.loc[("iPWR", "AI-G"), "lcai"], 0)
put("tech_gap_lcoe", b.loc[("FHR", "AI-I"), "lcoe"] - b.loc[("iPWR", "AI-I"), "lcoe"], 0)

# waterfall
fl = R("firming_flex_sweep.csv")
for tech in ("iPWR", "FHR"):
    t = tech.lower()
    slack = fl.query("tech==@tech and kappa==0")["lcai"].iloc[0]
    put(f"{t}_slack_level", slack)
    put(f"{t}_wf_slack", slack - b.loc[(tech, "AI-I"), "lcoe"]); put(f"{t}_wf_red", b.loc[(tech, "AI-I"), "lcai"] - slack)
    put(f"{t}_curt_share", 100 * fl.query("tech==@tech and kappa==0")["curt_share"].iloc[0], 1)

# firming
f = R("firming.csv")
for tech in ("iPWR", "FHR"):
    t = tech.lower()
    for key, name in (("red", "Nuclear redundancy (N-1)"), ("gas", "On-site gas backup"), ("flex", "Flexible AI (25 % sheddable)"),
                      ("gridb", "Grid backup (ERCOT)")):
        a = f.query("tech==@tech and firming==@name and mining==False").iloc[0]
        m = f.query("tech==@tech and firming==@name and mining==True").iloc[0]
        put(f"{t}_{key}", a["lcai"]); put(f"{t}_{key}_btc", m["lcai"]); put(f"{t}_{key}_d", a["lcai"] - m["lcai"], 1)
        put(f"{t}_{key}_M", m["M"])
    d = fl[fl.tech == tech]
    red = f.query("tech==@tech and firming=='Nuclear redundancy (N-1)'")
    put(f"{t}_kstar_red", np.interp(red[red.mining == False].lcai.iloc[0], d.lcai, d.kappa), 0)
    put(f"{t}_kstar_redbtc", np.interp(red[red.mining == True].lcai.iloc[0], d.lcai, d.kappa), 0)
    gas = f.query("tech==@tech and firming=='On-site gas backup' and mining==False").lcai.iloc[0]
    put(f"{t}_kstar_gas", np.interp(gas, d.lcai, d.kappa), 0)
    g = f.query("tech==@tech and firming=='On-site gas backup' and mining==False").iloc[0]
    put(f"{t}_gas_energy", g["E_b1"] / 1e3, 0); put(f"{t}_gas_share", 100 * g["E_b1"] / g["E_del"], 1)

# policy
p = R("policy.csv")
keys = {"Base (BOAK, 7 %, no credit)": "base", "30 % investment tax credit": "itc30", "40 % investment tax credit": "itc40",
        "Real WACC 5 %": "w5", "INL advanced OCC (6,050 $/kW)": "adv", "INL conservative OCC (11,000 $/kW)": "cons",
        "NOAK OCC (4,400 $/kW)": "noak", "NOAK OCC + WACC 5 %": "noak5", "30 % ITC + WACC 5 %": "itc30w5",
        "UAMPS-type overrun (15,000 $/kW)": "uamps"}
for _, r in p.iterrows():
    t, k = r["tech"].lower(), keys[r["case"]]
    put(f"pol_{t}_{k}_lcoe", r["lcoe"]); put(f"pol_{t}_{k}_G", r["AI-G"]); put(f"pol_{t}_{k}_I", r["AI-I"])
    put(f"pol_{t}_{k}_CI", r["AI+BTC-I"]); put(f"pol_{t}_{k}_btcI", r["BTC-I"]); put(f"pol_{t}_{k}_grid", r["GRID"])

# break-even dedicated mining
be = R("breakeven_btc.csv")
for _, r in be.iterrows():
    k = f"{r['tech'].lower()}_{'btcI' if r['config']=='BTC-I' else 'btcG'}"
    put(f"{k}_rstar", r["rbar_star"]); put(f"{k}_occstar", round(r["occ_star"], -1)); put(f"{k}_rstar_x", r["rbar_star"] / 150, 1)
    put(f"{k}_numean", r["nu_mean"])

# markets
ms = R("market_stats.csv")
REG = (("United States", "us"), ("Brazil", "br"), ("Europe", "eu"))
put("mk_n", len(ms)); put("mk_markets", ms.market.nunique())
for reg, k in REG:
    put(f"mk_n_{k}", (ms.region == reg).sum()); put(f"mk_markets_{k}", ms[ms.region == reg].market.nunique())
put("mk_n_above130", (ms["mean"] >= 130).sum()); put("mk_n_fit", (ms["mean"] < 130).sum())
put("mk_n_below45", (ms["mean"] < 45).sum()); put("mk_pct_below45", 100 * (ms["mean"] < 45).mean())
CASES = [("ERCOT", y, f"e{y % 100}") for y in range(2021, 2027)] + [("Brazil SE/CO", y, f"br{y % 100}") for y in range(2021, 2027)] + \
        [("Germany", 2025, "de25"), ("Germany", 2022, "de22"), ("Norway", 2020, "no20"), ("Finland", 2025, "fi25"), ("France", 2025, "fr25"),
         ("Spain", 2025, "es25")]
for tech in ("iPWR", "FHR"):
    t = tech.lower()
    m = R(f"markets_{tech}.csv")
    m["v_exp"] = m.lcai_AI_I - m.lcai_AI_X
    m["v_min"] = m.lcai_AI_I - m.lcai_C_I
    m["v_both"] = m.lcai_AI_I - np.minimum(m.lcai_C_X, m.lcai_AI_X)
    m["incr_X"] = m.lcai_AI_X - np.minimum(m.lcai_C_X, m.lcai_AI_X)
    m["incr_G"] = m.lcai_AI_G - np.minimum(m.lcai_C_G, m.lcai_AI_G)
    mm = m[m.p_mean < 130]
    z = np.polyfit(mm.p_mean, mm.v_exp, 1)
    put(f"{t}_cross", (m.v_min.iloc[0] - z[1]) / z[0]); put(f"{t}_slope_exp", z[0], 2)
    put(f"{t}_fit_resid", np.std(mm.v_exp - np.polyval(z, mm.p_mean)), 1)
    win = m.v_min > m.v_exp
    put(f"{t}_minewins_maxp", m[win].p_mean.max()); put(f"{t}_expwins_minp", m[~win].p_mean.min())
    put(f"{t}_all_minewins", win.sum()); put(f"{t}_all_minewins_pct", 100 * win.mean())
    for reg, k in REG:
        g = m[m.region == reg]
        put(f"{t}_{k}_n", len(g)); put(f"{t}_{k}_minewins", (g.v_min > g.v_exp).sum())
        put(f"{t}_{k}_incrX", g.incr_X.mean(), 1); put(f"{t}_{k}_incrG", g.incr_G.mean(), 1)
        put(f"{t}_{k}_incrX_max", g.incr_X.max(), 1); put(f"{t}_{k}_M0", (g.M_X == 0).sum())
    eu = m[m.region == "Europe"]
    put(f"{t}_eu_minewins_pre21", ((eu.year <= 2020) & (eu.v_min > eu.v_exp)).sum()); put(f"{t}_eu_n_pre21", (eu.year <= 2020).sum())
    put(f"{t}_eu_minewins_post21", ((eu.year >= 2021) & (eu.v_min > eu.v_exp)).sum()); put(f"{t}_eu_n_post21", (eu.year >= 2021).sum())
    for market, year, key in CASES:
        r = m[(m.market == market) & (m.year == year)].iloc[0]
        put(f"{key}_price", r.p_mean); put(f"{t}_{key}_vexp", r.v_exp, 1); put(f"{t}_{key}_vboth", r.v_both, 1)
        put(f"{t}_{key}_incrX", r.incr_X, 1); put(f"{t}_{key}_MX", r.M_X); put(f"{t}_{key}_AIX", r.lcai_AI_X)
        put(f"{t}_{key}_AIG", r.lcai_AI_G); put(f"{t}_{key}_CG", r.lcai_C_G)
    e21 = m[(m.market == "ERCOT") & (m.year == 2021)].iloc[0]
    put(f"{t}_e21_grid", e21.npv_GRID / 1e9, 2)
    put(f"{t}_vmin", m.v_min.iloc[0], 1)
    br = m[m.region == "Brazil"]
    put(f"{t}_br_vexp_min", br.v_exp.min(), 1); put(f"{t}_br_vexp_max", br.v_exp.max(), 1)
    put(f"{t}_ratio_br24", m.v_min.iloc[0] / m[(m.market == "Brazil SE/CO") & (m.year == 2024)].v_exp.iloc[0], 1)
from common import BASE_YEARS
e = ms[(ms.market == "ERCOT") & (ms.year.astype(str).isin(BASE_YEARS["ERCOT"]))]
put("ercot_mean", e["mean"].mean(), 1); put("ercot_mean0", e["mean"].mean(), 0); put("ercot_med", e["median"].mean(), 0)
put("ercot_ymin", e["mean"].min()); put("ercot_ymax", e["mean"].max())
e3 = ms[(ms.market == "ERCOT") & (ms.year.astype(str).isin(["2024", "2025", "2026"]))]
put("ercot_recent_min", e3["mean"].min()); put("ercot_recent_max", e3["mean"].max())
de = ms[(ms.market == "Germany")]
put("de_post21_min", de[de.year >= 2021]["mean"].min()); put("de_post21_max", de[de.year >= 2021]["mean"].max())
put("de25_neg", de[de.year == 2025]["neg_hours"].iloc[0])
pld = pd.read_csv(os.path.join(RES, "..", "data", "raw", "ccee_pld_hourly.csv.gz"), index_col=0, parse_dates=True)["SE_CO"]
for y in range(2021, 2026):
    g = pld[pld.index.year == y]
    put(f"br{y % 100}_floor_share", 100 * (g <= g.min() + 0.01).mean()); put(f"br{y % 100}_brl", g.mean()); put(f"br{y % 100}_floor", g.min(), 2)

# sensitivities
s = R("sens_oneway.csv")
def sv(tech, param, side, col): return s[(s.tech == tech) & (s.param == param) & (s.side == side)][col].iloc[0]
for tech in ("iPWR", "FHR"):
    t = tech.lower()
    for prm, key in (("Overnight capital cost", "occ"), ("Real WACC", "wacc"), ("AI load factor", "lf"), ("Frontier netback", "rbar"),
                     ("ASIC efficiency progress g", "g"), ("ASIC capex", "kasic"), ("Avoidable share of fuel cost", "kappa"),
                     ("Fuel cost", "fuel"), ("Forced outage rate", "for"), ("Fixed O&M", "fom"), ("Economic life", "life"),
                     ("Construction time", "tcon"), ("Mining infrastructure capex", "kinfra")):
        for side in ("low", "high"):
            put(f"s_{t}_{key}_{side}_G", sv(tech, prm, side, "lcai_G")); put(f"s_{t}_{key}_{side}_CI", sv(tech, prm, side, "lcai_CI"))
            put(f"s_{t}_{key}_{side}_d", sv(tech, prm, side, "d_mining"), 1); put(f"s_{t}_{key}_{side}_M", sv(tech, prm, side, "M"))
            put(f"s_{t}_{key}_{side}_I", sv(tech, prm, side, "lcai_I"))

# viability thresholds from the OCC x WACC map
mp = R("map_occ_wacc.csv")
def occ_star(tech, wacc, itc, col, target):
    d = mp[(mp.tech == tech) & (np.isclose(mp.wacc, wacc)) & (mp.itc == itc)].sort_values("occ")
    return np.interp(target, d[col], d["occ"])
for tech in ("iPWR", "FHR"):
    t = tech.lower()
    for w in (0.05, 0.07, 0.10):
        for itc in (0.0, 0.3):
            for tgt in (100, 115):
                put(f"occ_{t}_w{int(100*w)}_itc{int(100*itc)}_{tgt}", round(occ_star(tech, w, itc, "AI-G", tgt), -2))
    put(f"occ_{t}_CI_w7_115", round(occ_star(tech, 0.07, 0.0, "AI+BTC-I", 115), -2))
# FHR parity overnight cost (grid-backed, 7 %)
fhr_par = occ_star("FHR", 0.07, 0.0, "AI-G", b.loc[("iPWR", "AI-G"), "lcai"])
put("fhr_parity_occ", round(fhr_par, -1)); put("fhr_parity_pct", 100 * (1 - fhr_par / 8800), 0); put("fhr_parity_abs", round(8800 - fhr_par, -1))
fhr_par_i = occ_star("FHR", 0.07, 0.0, "AI+BTC-I", b.loc[("iPWR", "AI+BTC-I"), "lcai"])
put("fhr_parity_pct_CI", 100 * (1 - fhr_par_i / 8800), 0)

# outlet map: netback threshold for mining to add value in the islanded design
try:
    om = R("map_outlet.csv")
    g = om.groupby("rbar").first()
    put("rbar_first_M", g[g.M_mining > 0].index.min())
    v = (g.lcai_none - g.lcai_mining)
    put("rbar_break", np.interp(0.5, v.values, v.index.values))
    for rb in (100, 120, 180, 220, 300):
        if rb in v.index: put(f"vmin_r{rb}", v.loc[rb], 1)
except Exception as ex:
    print("outlet map not ready", ex)

# Monte Carlo
mc = R("mc.csv")
put("mc_n", len(mc))
for tech in ("iPWR", "FHR"):
    t = tech.lower()
    for col, key in (("lcoe", "lcoe"), ("AI-G", "G"), ("AI-I", "I"), ("AI+BTC-I", "CI"), ("AI-B", "B")):
        x = mc[f"{tech}_{col}"]
        for q, qn in ((.05, "p05"), (.5, "p50"), (.95, "p95")):
            put(f"mc_{t}_{key}_{qn}", x.quantile(q))
        put(f"mc_{t}_{key}_mean", x.mean()); put(f"mc_{t}_{key}_cv", x.std() / x.mean(), 2)
    put(f"mc_{t}_lcoe_p9010", mc[f"{tech}_lcoe"].quantile(.9) / mc[f"{tech}_lcoe"].quantile(.1), 2)
    for reg in "IXG":
        dl = mc[f"{tech}_AI-{reg}"] - mc[f"{tech}_AI+BTC-{reg}"]
        put(f"mc_{t}_d{reg}_mean", dl.mean(), 1); put(f"mc_{t}_d{reg}_med", dl.median(), 1); put(f"mc_{t}_d{reg}_p05", dl.quantile(.05), 1)
        put(f"mc_{t}_d{reg}_p95", dl.quantile(.95), 1); put(f"mc_{t}_d{reg}_ppos", 100 * (dl > 0).mean())
    for thr in (100, 115, 130, 150):
        put(f"mc_{t}_pG_{thr}", 100 * (mc[f"{tech}_AI-G"] <= thr).mean(), 1); put(f"mc_{t}_pCI_{thr}", 100 * (mc[f"{tech}_AI+BTC-I"] <= thr).mean(), 1)
    put(f"mc_{t}_pbtcI", 100 * (mc[f"{tech}_BTC-I"] > 0).mean(), 1); put(f"mc_{t}_pbtcG", 100 * (mc[f"{tech}_BTC-G"] > 0).mean(), 1)
    put(f"mc_{t}_pgrid", 100 * (mc[f"{tech}_GRID"] > 0).mean(), 1)
    put(f"mc_{t}_rho_occ", spearmanr(mc[f"{tech}_occ"], mc[f"{tech}_AI-G"])[0], 2); put(f"mc_{t}_rho_wacc", spearmanr(mc["wacc"], mc[f"{tech}_AI-G"])[0], 2)
    put(f"mc_{t}_rho_lf", spearmanr(mc["lf"], mc[f"{tech}_AI-G"])[0], 2)
    dl = mc[f"{tech}_AI-I"] - mc[f"{tech}_AI+BTC-I"]
    put(f"mc_{t}_rho_d_rbar", spearmanr(mc["rbar"], dl)[0], 2); put(f"mc_{t}_rho_d_rf", spearmanr(mc["rf_mean"], dl)[0], 2)
    put(f"mc_{t}_rho_d_g", spearmanr(mc["g"], dl)[0], 2); put(f"mc_{t}_rho_d_kasic", spearmanr(mc["k_asic"], dl)[0], 2)
put("mc_fhr_cheaper", 100 * (mc["FHR_AI-G"] < mc["iPWR_AI-G"]).mean()); put("mc_fhr_cheaper_lcoe", 100 * (mc.FHR_lcoe < mc.iPWR_lcoe).mean())

# design levers
g = R("granularity.csv")
for _, r in g.iterrows():
    k = f"gr_{r['tech'].lower()}_{int(r['n'])}"
    put(k + "_I", r.lcai_I); put(k + "_CI", r.lcai_CI); put(k + "_d", r.lcai_I - r.lcai_CI, 1); put(k + "_G", r.lcai_G)
    put(k + "_prem", r.lcai_I - r.lcai_G)
rp = R("rampup.csv")
for _, r in rp.iterrows():
    k = f"rp_{r['tech'].lower()}_{r['regime']}_{r['ramp'][0]}"
    put(k + "_ai", r.lcai_ai); put(k + "_sh", r.lcai_shared); put(k + "_d", r.lcai_ai - r.lcai_shared, 1); put(k + "_M1", r.M_first)
ec = R("export_cap.csv").set_index("X")
for X in (30, 60, 100, 300):
    put(f"xc_{X}_ai", ec.loc[X, "lcai_ai"], 1); put(f"xc_{X}_sh", ec.loc[X, "lcai_shared"], 1)
put("xc_100_share", 100 * (ec.loc[0, "lcai_ai"] - ec.loc[100, "lcai_ai"]) / (ec.loc[0, "lcai_ai"] - ec.loc[150, "lcai_ai"]))
st = R("stress.csv")
skeys = {"Base": "base", "Mining revenue falls to zero from year 3": "z3", "Mining revenue falls to zero from year 8": "z8",
         "Mining revenue falls to zero from year 15": "z15", "Frontier netback declines 2 %/yr": "t2",
         "Frontier netback declines 5 %/yr": "t5", "One 3-year bull cycle (x3) in years 6-8": "bull"}
for _, r in st.iterrows():
    put(f"st_{r['tech'].lower()}_{skeys[r['case']]}", r.d_mean, 1)

# mining economics: empirical and equilibrium
hf = pd.read_csv(os.path.join(RES, "hashprice_frontier.csv"), parse_dates=["time"]).set_index("time")
Rf = hf["frontier_netback"].dropna()
put("emp_med_2020", Rf.loc["2020":].median()); put("emp_last", Rf.iloc[-30:].mean()); put("emp_hp_last", hf["hashprice"].iloc[-30:].mean(), 1)
ann = Rf.resample("YE").mean()
for y in range(2020, 2027):
    put(f"emp_{y}", ann.loc[str(y)].iloc[0])
put("emp_logsd", np.log(ann.loc["2020":]).std(), 2)
hp = hf["hashprice"].loc["2019":]
tt = (hp.index - hp.index[0]).days / 365.25
put("emp_hp_trend", 100 * (np.exp(np.polyfit(tt, np.log(hp.values), 1)[0]) - 1))
put("emp_eta_rate", 100 * np.log(29.5 / 9.5) / ((pd.Timestamp("2026-01-01") - pd.Timestamp("2020-05-01")).days / 365.25))
# zero-profit power price of a stand-alone miner under the base mining parameters
import sys; sys.path.insert(0, HERE)
from model import Mining
mi = Mining()
r_, h = 0.07, 8760 * 0.95
nu = [mi.rbar * mi.cls_ratio * np.exp(-mi.g * (y - 0.5)) * (1 - mi.pool_fee) / mi.pue for y in range(1, mi.L + 1)]
disc = [(1 + r_) ** -(y - 0.5) for y in range(1, mi.L + 1)]
crf20 = r_ / (1 - (1 + r_) ** -20)
fixed = mi.k_asic + sum(d * (mi.k_infra * crf20 + mi.fom * 1000) for d in disc)
cstar = (sum(n * d for n, d in zip(nu, disc)) * h - fixed) / (sum(disc) * h)
put("cstar", cstar); put("nu_y1", nu[0]); put("nu_y5", nu[-1]); put("nu_avg", np.mean(nu))
put("asic_annuity_mwh", mi.k_asic * (r_ / (1 - (1 + r_) ** -mi.L)) / h)

put("mc_pbtc_max", max(100 * (mc[f"{T}_{c}"] > 0).mean() for T in ("iPWR", "FHR") for c in ("BTC-I", "BTC-G")), 1)
put("mc_pgrid_max", max(100 * (mc[f"{T}_GRID"] > 0).mean() for T in ("iPWR", "FHR")), 1)

# complementary indicators
EF_N, EF_GRID, EF_DIESEL, EF_GAS = 12.0, 350.0, 700.0, 500.0
W = {"iPWR": 1.25 * (1 - 0.31) / 0.31, "FHR": 1.25 * (1 - 0.42) / 0.42}
for tech in ("iPWR", "FHR"):
    t = tech.lower()
    put(f"{t}_water", W[tech], 2); put(f"{t}_heat", (1 - (0.31 if tech == 'iPWR' else 0.42)) / (0.31 if tech == 'iPWR' else 0.42), 2)
    for cfg, key in (("AI-I", "ai_I"), ("AI+BTC-I", "sh_I"), ("AI-G", "ai_G")):
        r = b.loc[(tech, cfg)]
        ci = (r.E_ai_nuc * EF_N + r.E_imp * EF_GRID + r.E_bak * EF_DIESEL) / r.E_ai
        put(f"{t}_ci_{key}", ci, 0)
        put(f"{t}_avoid_{key}", (EF_GRID - ci) * r.E_ai / 1e9, 2)
        put(f"{t}_h2o_{key}", W[tech] * r.E_gen / 1e6, 1)
        put(f"{t}_gen_{key}", r.E_gen / 1e3)
    gz = f.query("tech==@tech and firming=='On-site gas backup' and mining==False").iloc[0]
    put(f"{t}_ci_gas", (gz.E_ai_nuc * EF_N + gz.E_b1 * EF_GAS + gz.E_bak * EF_DIESEL) / gz.E_del, 0)
    put(f"{t}_mine_co2", b.loc[(tech, "AI+BTC-I"), "E_mine"] * EF_N / 1e6, 0)
    put(f"{t}_mine_co2_grid", b.loc[(tech, "AI+BTC-I"), "E_mine"] * EF_GRID / 1e6, 0)
put("water_saving", 100 * (1 - W["FHR"] / W["iPWR"]))

# ---- additional derived facts used in the text
put("emp_hp_trend_abs", abs(100 * (np.exp(np.polyfit(tt, np.log(hp.values), 1)[0]) - 1)))
for tech in ("iPWR", "FHR"):
    t = tech.lower()
    for cfg, key in (("BTC-I", "btc_I"), ("BTC-G", "btc_G")):
        put(f"{t}_util_{key}", 100 * b.loc[(tech, cfg), "util"])
        put(f"{t}_npv_{key}_abs", abs(b.loc[(tech, cfg), "npv"]) / 1e9, 2)
    a = b.loc[(tech, "AI-I")]
    put(f"{t}_surplus_mw", (a.E_avail - a.E_ai_nuc) / 8760)
    put(f"{t}_islanding_pct", 100 * (a.lcai - b.loc[(tech, "AI-G"), "lcai"]) / b.loc[(tech, "AI-G"), "lcai"])
    put(f"{t}_prem_pct", 100 * (b.loc[(tech, "AI-G"), "lcai"] / 115.0 - 1))
    gas = f.query("tech==@tech and firming=='On-site gas backup' and mining==False").lcai.iloc[0]
    put(f"{t}_gas_vs_red", a.lcai - gas); put(f"{t}_gas_vs_grid", gas - b.loc[(tech, "AI-G"), "lcai"])
    put(f"st_{t}_z3_abs", abs(st[(st.tech == tech) & (st.case == "Mining revenue falls to zero from year 3")].d_mean.iloc[0]), 1)
    c = b.loc[(tech, "AI+BTC-I")]
    init = c.M * (mi.k_asic + mi.k_infra)
    put(f"{t}_mine_init", init / 1e6); 
    if tech == "iPWR":
        put("mine_init_share", 100 * init / (init + 8800 * 300e3)); put("mine_capex_share", 100 * init / (init + 8800 * 300e3))
    put(f"{t}_mine_pvshare", 100 * c.pv_min_capex / (c.pv_min_capex + c.pv_capex))
    put(f"{t}_brmult", (a.lcai - c.lcai) / F_num(f"{t}_br_vexp"), 1) if False else None
try:
    for rb in (120, 150, 220):
        d = om[om.rbar == rb].sort_values("price")
        diff = (d.lcai_export - d.lcai_mining).values          # >0 where mining is better
        put(f"bound_p_r{rb}", np.interp(0.0, -diff, d.price.values))
except Exception as ex:
    print("boundary facts not available", ex)
put("fhr_avail", 100 * b.loc[("FHR", "AI-I"), "avail"], 1)


# ==============================================================================================
# Facts and tables added in the revision
# ==============================================================================================
from model import ipwr as _ipwr, fhr as _fhr, capex_pv_factor, Econ
E_ = Econ()
TECHS = {"iPWR": _ipwr(), "FHR": _fhr()}
A40 = sum((1 + r_) ** -(y - 0.5) for y in range(1, 41))


def fmt(v, d=0):
    return f"{v:,.{d}f}".replace("-", "−")


def lcoe_calc(t):
    """Levelised cost of the available energy from the parameters alone (Eq. (17))."""
    P = t.cap * 1000.0
    A = sum((1 + r_) ** -(y - 0.5) for y in range(1, t.life + 1))
    avail = (1 - t.for_) * (1 - t.planned_days * (12.0 / t.cycle_months) / 365.0)
    fixed = t.occ * P * capex_pv_factor(t.t_con, r_) / A + t.fom * P + t.decom_frac * t.occ * P * (1 + r_) ** -t.life / A
    return fixed / (t.cap * 8760 * avail) + t.vom + t.fuel


# ---- technology gap: contributions of the assumed differences to the LCOE (Eq. (17))
from dataclasses import replace as _rep
ip, fh = TECHS["iPWR"], TECHS["FHR"]
put("tech_gap_lcoe1", lcoe_calc(fh) - lcoe_calc(ip), 1)
put("par_fuel", lcoe_calc(fh) - lcoe_calc(_rep(fh, fuel=ip.fuel)), 1)
put("par_fom", lcoe_calc(fh) - lcoe_calc(_rep(fh, fom=ip.fom)), 1)
put("par_tcon", lcoe_calc(fh) - lcoe_calc(_rep(fh, t_con=ip.t_con)), 1)
put("par_avail", lcoe_calc(fh) - lcoe_calc(_rep(fh, for_=ip.for_, planned_days=ip.planned_days)), 1)
lo, hi = 2000.0, 8800.0                                   # overnight cost at which the FHR with the fuel cost of the iPWR has the LCOE of the iPWR
for _ in range(60):
    mid = 0.5 * (lo + hi)
    lo, hi = (mid, hi) if lcoe_calc(_rep(fh, fuel=ip.fuel, occ=mid)) < lcoe_calc(ip) else (lo, mid)
put("par_pct_nofuel", 100 * (1 - lo / 8800.0), 0)

# ---- small derived items
for tech in ("iPWR", "FHR"):
    t = tech.lower()
    put(f"{t}_d_G2", b.loc[(tech, "AI-G"), "lcai"] - b.loc[(tech, "AI+BTC-G"), "lcai"], 2)
    slack = fl.query("tech==@tech and kappa==0")["lcai"].iloc[0]
    put(f"{t}_net_grid", slack - b.loc[(tech, "AI-G"), "lcai"], 0)
put("ipwr_btcG_rstar_x161", be[(be.tech == "iPWR") & (be.config == "BTC-G")].rbar_star.iloc[0] / Rf.loc["2020":].median(), 1)
put("fhr_btcI_rstar_x161", be[(be.tech == "FHR") & (be.config == "BTC-I")].rbar_star.iloc[0] / Rf.loc["2020":].median(), 1)
put("mk_n_2026", (ms.year.astype(int) == 2026).sum()); put("mk_pct_eu", 100 * (ms.region == "Europe").mean())
put("mk_us_below70", ((ms.region == "United States") & (ms["mean"] < 70)).sum())
mpol = R("mining_policy.csv")
cur = mpol[mpol.asic.str.startswith("Current")]
ref = cur[(cur.L == 5) & (cur.r_thr == 100)].d_mean.iloc[0]
put("mp_spread", (cur.d_mean - ref).abs().max(), 1); put("mp_best_L", cur.loc[cur.d_mean.idxmax(), "L"]); put("mp_best", cur.d_mean.max(), 1)
put("mp_ref", ref, 1)
c46 = cur[cur.L.isin([4, 5, 6]) & (cur.r_thr <= 100)]
put("mp_spread_46", (c46.d_mean - ref).abs().max(), 1)
put("mp_L3", cur[(cur.L == 3) & (cur.r_thr == 100)].d_mean.iloc[0], 1); put("mp_L8", cur[(cur.L == 8) & (cur.r_thr == 100)].d_mean.iloc[0], 1)
put("mp_thr0", cur[(cur.L == 5) & (cur.r_thr == 0)].d_mean.iloc[0], 1)

# ---- frontier netback statistics
try:
    na = R("netback_annual.csv").set_index("year"); nt = R("netback_trend.csv"); nq = R("netback_tests.csv"); nr = R("netback_ar1.csv")
    def trend(series, start, est):
        return nt[(nt.series == series) & (nt.start == start) & nt.estimator.str.startswith(est)].iloc[0]
    for key, start in (("19", "2019-01"), ("20", "2020-01"), ("23", "2023-01"), ("18", "2018-01"), ("16", "2016-06"), ("22", "2022-01")):
        for name, est in (("ols", "OLS"), ("med", "Median"), ("lq", "Lower")):
            r = trend("frontier_netback", start, est)
            put(f"nb_{name}{key}", 100 * r.slope, 1); put(f"nb_{name}{key}_lo", 100 * r.lo, 1); put(f"nb_{name}{key}_hi", 100 * r.hi, 1)
    put("nb_hp_trend", abs(100 * trend("hashprice", "2019-01", "OLS").slope), 1)
    put("nb_eta_rate", abs(100 * trend("eta_frontier", "2019-04", "Endpoint").slope), 1)
    put("nb_eta_rate20", abs(100 * trend("eta_frontier", "2020-05", "Endpoint").slope), 1)
    mn = na.loc[[y for y in na.index if y >= 2018 and y != 2021], "min"]
    put("nb_min_lo", mn.min()); put("nb_min_hi", mn.max())
    for key, start in (("18", "2018-01"), ("19", "2019-01"), ("20", "2020-01")):
        put(f"nb_adf{key}", nq[(nq.start == start) & (nq.test == "ADF, constant")].p_value.iloc[0], 3)
        put(f"nb_kpss{key}", nq[(nq.start == start) & (nq.test == "KPSS, level")].p_value.iloc[0], 2)
    a1 = nr[nr.window == "2020-01 to 2026-05"].iloc[0]
    put("nb_phi", a1.phi_monthly, 2); put("nb_phi_se", a1.phi_se, 2); put("nb_sd_impl", a1.sd_log_annual_implied, 2)
    put("nb_rho_impl", a1.rho_annual_implied, 2); put("nb_sd_ann", a1.sd_log_annual, 2); put("nb_sd_lo", a1.sd_lo, 2); put("nb_sd_hi", a1.sd_hi, 2)
    put("nb_rho_ann", a1.rho_annual, 2); put("nb_rho_lo", a1.rho_lo, 2); put("nb_rho_hi", a1.rho_hi, 2)
    put("nb_med_ann", a1.median_annual); put("nb_mean_ann", a1.mean_annual)
    for tag, d in (("20", "2020-05-11"), ("24", "2024-04-20")):
        t0 = pd.Timestamp(d)
        put(f"nb_halv{tag}_before", Rf.loc[t0 - pd.Timedelta(days=182):t0 - pd.Timedelta(days=1)].mean())
        put(f"nb_halv{tag}_after", Rf.loc[t0:t0 + pd.Timedelta(days=182)].mean())
        yr = Rf.loc[str(t0.year)]
        put(f"nb_halv{tag}_min_after", int(yr.idxmin() > t0))
    put("nb_ols19_abs", abs(100 * trend("frontier_netback", "2019-01", "OLS").slope), 1)
    rows = ["| Year | Days | Hashprice (USD per PH/s per day) | Frontier efficiency (J/TH) | Netback, mean (USD/MWh) | Median | Lower quartile | Minimum | Maximum |",
            "|:--|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|"]
    for y, r in na.iterrows():
        star = "" if r.complete_year else "\\*"
        rows.append(f"| {int(y)}{star} | {int(r.days)} | {fmt(r.hashprice_mean)} | {fmt(r.eta_frontier_mean, 1)} | {fmt(r['mean'])} | {fmt(r['median'])} | {fmt(r.p25)} | {fmt(r['min'])} | {fmt(r['max'])} |")
    F["tab_netback"] = "\n".join(rows)
except Exception as ex:
    print("netback statistics not available:", repr(ex))

# ---- comparators, contract terms
try:
    cp = R("rev_comparators.csv"); cm = R("rev_comparators_markets.csv").set_index("tech")
    g0 = cp[(cp.market == "ERCOT 2022-2025") & (cp.adder == 10)].iloc[0]
    put("cmp_grid_cost", g0.cost); put("cmp_grid_cost1", g0.cost, 1); put("cmp_grid_pw", g0.price_load_weighted, 1); put("cmp_ic", g0.interconnection, 1)
    for tech in ("iPWR", "FHR"):
        t = tech.lower(); r = cm.loc[tech]
        put(f"cmp_{t}_n_cheaper", r.n_smr_cheaper); put(f"cmp_{t}_n_crisis", r.n_smr_cheaper_eu_2021_23); put(f"cmp_{t}_parity", r.price_parity)
        put(f"{t}_prem_grid", b.loc[(tech, "AI-G"), "lcai"] - g0.cost)
    rn = R("rev_real_nominal.csv")
    f20 = rn[(rn.tenor == 20) & np.isclose(rn.inflation, 0.025) & (rn.escalator == 0)].iloc[0, -1]
    put("rn_20_25", 100 * f20); put("bench_real_lo", 70 * f20); put("bench_real_hi", 115 * f20)
    put("rn_20_20", 100 * rn[(rn.tenor == 20) & np.isclose(rn.inflation, 0.02) & (rn.escalator == 0)].iloc[0, -1])
    put("rn_20_30", 100 * rn[(rn.tenor == 20) & np.isclose(rn.inflation, 0.03) & (rn.escalator == 0)].iloc[0, -1])
    tn = R("rev_tenor.csv")
    for tech in ("iPWR", "FHR"):
        t = tech.lower()
        for cfg, key in (("AI-G", "G"), ("AI-I", "I"), ("AI+BTC-I", "CI")):
            x = tn[(tn.tech == tech) & (tn.config == cfg)].set_index("case").lcai
            put(f"ten_{t}_{key}_20", x["20-year contract, no value afterwards"])
            if cfg == "AI-G":
                put(f"ten_{t}_G_20m", x["20-year contract, then merchant sales"])
                put(f"ten_{t}_G_20m_d", x["20-year contract, then merchant sales"] - x["40-year contract (base case)"])
except Exception as ex:
    print("comparators not available:", repr(ex))

# ---- reliability
try:
    em = R("rev_emergency.csv").set_index(["tech", "config"]); ev = R("rev_emergency_events.csv").set_index(["tech", "config"])
    for tech in ("iPWR", "FHR"):
        t = tech.lower()
        for cfg, key in (("AI-I", "I"), ("AI-G", "G")):
            r, e = em.loc[(tech, cfg)], ev.loc[(tech, cfg)]
            put(f"em_{t}_{key}_hours", r.emergency_hours); put(f"em_{t}_{key}_gwh", r.emergency_mwh / 1e3, 1)
            put(f"em_{t}_{key}_share", 100 * r.emergency_share, 2); put(f"em_{t}_{key}_co2", r.co2_g_per_kwh_ai, 1)
            put(f"em_{t}_{key}_availh", 100 * (1 - r.emergency_hours / 8760.0), 1); put(f"em_{t}_{key}_meanmw", r.emergency_mean_mw)
            put(f"em_{t}_{key}_h2", r.hours_2_out); put(f"em_{t}_{key}_h3", r.hours_3plus_out, 1)
            put(f"em_{t}_{key}_h2plus", r.hours_2_out + r.hours_3plus_out)
            put(f"em_{t}_{key}_dhours", r.dispatch_emergency_hours); put(f"em_{t}_{key}_dgwh", r.dispatch_emergency_mwh / 1e3, 1)
            put(f"em_{t}_{key}_dshare", 100 * r.dispatch_emergency_share, 2)
            put(f"em_{t}_{key}_pricegwh", (r.dispatch_emergency_mwh - r.emergency_mwh) / 1e3, 1)
            put(f"ev_{t}_{key}_n", e.events_per_year, 1); put(f"ev_{t}_{key}_mean", e.mean_duration_h); put(f"ev_{t}_{key}_p95", e.p95_duration_h)
            put(f"ev_{t}_{key}_max", e.max_duration_h); put(f"ev_{t}_{key}_over48", 100 * e.share_events_over_48h)
            put(f"ev_{t}_{key}_over24", 100 * e.share_events_over_24h)
            put(f"ev_{t}_{key}_mwh", e.mean_event_mwh / 1e3, 1); put(f"ev_{t}_{key}_p95gwh", e.p95_event_mwh / 1e3, 1); put(f"ev_{t}_{key}_maxgwh", e.max_event_mwh / 1e3, 1)
            put(f"ev_{t}_{key}_simh", e.emergency_hours)
    av = R("rev_availability.csv").set_index("tech")
    for tech in ("iPWR", "FHR"):
        put(f"av_{tech.lower()}_sim", 100 * av.loc[tech, "simulated_10000_years"], 1); put(f"av_{tech.lower()}_par", 100 * av.loc[tech, "from_parameters"], 1)
    cc = R("rev_commoncause.csv")
    ckeys = {"No common-cause outage (base case)": "0", "One 24-h site outage every two years": "24", "One 72-h site outage per year": "72",
             "One 30-day site outage every ten years": "30d", "One 180-day site outage in forty years": "180d"}
    for tech in ("iPWR", "FHR"):
        t = tech.lower(); g = cc[cc.tech == tech].set_index("case"); base = g.loc["No common-cause outage (base case)"]
        for case, k in ckeys.items():
            r = g.loc[case]
            put(f"cc_{t}_{k}_I_d", r.lcai_AI_I - base.lcai_AI_I, 1); put(f"cc_{t}_{k}_G_d", r.lcai_AI_G - base.lcai_AI_G, 1)
            put(f"cc_{t}_{k}_gwh", r.energy_per_site_outage_mwh / 1e3, 0); put(f"cc_{t}_{k}_avail", 100 * r.availability, 1)
    ag = R("rev_availgrowth.csv").set_index(["tech", "config"])
    for tech in ("iPWR", "FHR"):
        t = tech.lower(); r = ag.loc[(tech, "AI-G")]
        put(f"ag_{t}_lcoe_d", r.lcoe_growth - r.lcoe_base, 1); put(f"ag_{t}_G_d", r.lcai_growth - r.lcai_base, 1)
        put(f"ag_{t}_I_d", ag.loc[(tech, "AI-I"), "lcai_growth"] - ag.loc[(tech, "AI-I"), "lcai_base"], 1)
        put(f"ag_{t}_CI_d", ag.loc[(tech, "AI+BTC-I"), "lcai_growth"] - ag.loc[(tech, "AI+BTC-I"), "lcai_base"], 1)
        put(f"ag_{t}_y1", 100 * r.avail_y1); put(f"ag_{t}_y2", 100 * r.avail_y2); put(f"ag_{t}_y3", 100 * r.avail_y3)
    bess = 46.0e6 * (1 + (1 + r_) ** -15 + (1 + r_) ** -30)
    put("bess_mwh", bess / (A40 * b.loc[("iPWR", "AI-I"), "E_ai"]), 1)
except Exception as ex:
    print("reliability facts not available:", repr(ex))

# ---- fuel, drift, dispersion, stress, AI peak, other loads, grid parameters, finance, staging
try:
    fu = R("rev_fuel.csv")
    for tech in ("iPWR", "FHR"):
        t = tech.lower()
        for k, key in ((0.0, "k0"), (0.5, "k05"), (1.0, "k1")):
            r = fu[(fu.tech == tech) & np.isclose(fu.avoidable_share, k)].iloc[0]
            put(f"fu_{t}_{key}_d", r.credit_I, 1); put(f"fu_{t}_{key}_I", r.lcai_AI_I); put(f"fu_{t}_{key}_CI", r.lcai_C_I); put(f"fu_{t}_{key}_G", r.lcai_AI_G)
            put(f"fu_{t}_{key}_CI1", r.lcai_C_I, 1); put(f"fu_{t}_{key}_I1", r.lcai_AI_I, 1)
            put(f"fu_{t}_{key}_dG", r.credit_G, 1); put(f"fu_{t}_{key}_dX", r.credit_X, 1); put(f"fu_{t}_{key}_lcoe", r.lcoe); put(f"fu_{t}_{key}_M", r.M_I)
    dr = R("rev_drift.csv")
    for tech in ("iPWR", "FHR"):
        t = tech.lower(); g = dr[dr.tech == tech].sort_values("drift")
        for d, key in ((0.0, "0"), (-0.01, "m1"), (-0.02, "m2"), (-0.03, "m3"), (-0.04, "m4"), (-0.05, "m5"), (-0.06, "m6"), (-0.08, "m8")):
            r = g[np.isclose(g.drift, d)].iloc[0]
            put(f"dr_{t}_{key}_fix", r.credit_fixed_M, 1); put(f"dr_{t}_{key}_opt", r.credit_opt_M, 1); put(f"dr_{t}_{key}_M", r.M_opt)
            put(f"dr_{t}_{key}_ppos", 100 * r.p_positive)
        neg = g[g.drift <= 0]
        put(f"dr_{t}_zero", abs(100 * np.interp(0.0, neg.credit_fixed_M.values, neg.drift.values)), 0)
        put(f"dr_{t}_zero1", abs(100 * np.interp(0.0, neg.credit_fixed_M.values, neg.drift.values)), 1)
        med = float(R("netback_trend.csv").query("series=='frontier_netback' and start=='2019-01' and estimator.str.startswith('Median')").slope.iloc[0])
        put(f"dr_{t}_at_med", np.interp(med, g.drift.values, g.credit_fixed_M.values), 1)
    du = R("rev_drift_uncertain.csv").set_index("tech")
    for tech in ("iPWR", "FHR"):
        t = tech.lower(); r = du.loc[tech]
        put(f"du_{t}_base", r.credit_base_M, 1); put(f"du_{t}_ppos", 100 * r.p_positive_base_M); put(f"du_{t}_opt", r.credit_opt_M, 1)
        put(f"du_{t}_Mopt", r.M_opt); put(f"du_{t}_p05", r.p05_base_M, 1); put(f"du_{t}_p95", r.p95_base_M, 1)
    sr = R("rev_sigma_rho.csv")
    for tech in ("iPWR", "FHR"):
        g = sr[(sr.tech == tech) & (sr.sigma > 0)]
        put(f"sr_{tech.lower()}_lo", g.credit.min(), 1); put(f"sr_{tech.lower()}_hi", g.credit.max(), 1)
    s2 = R("rev_stress.csv")
    k2 = {"Slump every four years (netback 40 % lower, then 20 % lower)": "slump", "Slump every four years (netback 50 % lower for two years)": "slump50",
          "No bull markets (netback capped at 200 USD/MWh)": "cap200", "Netback never above its long-run median (150 USD/MWh)": "cap150", "Base": "base"}
    for _, r in s2.iterrows():
        put(f"st2_{r['tech'].lower()}_{k2[r['case']]}", r.d_mean, 1)
    pk = R("rev_ai_peak.csv")
    for tech in ("iPWR",):
        t = tech.lower(); g = pk[(pk.tech == tech) & (pk.c_shortfall == 250)].set_index("p_ai")
        for p in (150, 180, 225, 240, 255, 270, 285, 300, 330):
            r = g.loc[float(p)]
            put(f"pk_{t}_{p}_ai", r.lcai_ai); put(f"pk_{t}_{p}_sh", r.lcai_shared); put(f"pk_{t}_{p}_d", r.credit, 1); put(f"pk_{t}_{p}_M", r.M)
            put(f"pk_{t}_{p}_h", r.emergency_hours); put(f"pk_{t}_{p}_share", 100 * r.emergency_share, 1)
        h = pk[(pk.tech == tech) & (pk.c_shortfall == 1000)]
        o = h.loc[h.lcai_ai.idxmin()]
        put(f"pk_{t}_opt1000", o.p_ai); put(f"pk_{t}_opt1000_ai", o.lcai_ai); put(f"pk_{t}_opt1000_d", o.credit, 1); put(f"pk_{t}_opt1000_sh", o.lcai_shared)
        o2 = h.loc[h.lcai_shared.idxmin()]
        put(f"pk_{t}_opt1000s", o2.p_ai); put(f"pk_{t}_opt1000s_sh", o2.lcai_shared)
        put(f"pk_{t}_best1000_d", h.lcai_ai.min() - h.lcai_shared.min(), 1); put(f"pk_{t}_best250_d", g.lcai_ai.min() - g.lcai_shared.min(), 1)
        o3 = g.loc[g.lcai_ai.idxmin()]
        put(f"pk_{t}_opt250", g.lcai_ai.idxmin()); put(f"pk_{t}_opt250_ai", o3.lcai_ai)
    al = R("rev_altloads.csv")
    for tech in ("iPWR", "FHR"):
        t = tech.lower(); g = al[al.tech == tech]
        for capex in (1000, 2000):
            for h2 in (1.5, 2, 3, 4, 5, 6, 8):
                r = g[(g.load == "Electrolytic hydrogen") & (g.capex_per_kw == capex) & np.isclose(g.price, h2)].iloc[0]
                put(f"h2_{t}_{capex}_{str(h2).replace('.', 'p')}", r.credit, 1)
                put(f"h2_{t}_{capex}_{str(h2).replace('.', 'p')}_M", r.M)
            r = g[(g.load == "Electrolytic hydrogen: value equal to mining") & (g.capex_per_kw == capex)].iloc[0]
            put(f"h2_{t}_par_{capex}", r.price, 1)
    gp = R("rev_grid_params.csv")
    gk = {"Import adder 20 USD/MWh": "adder20", "Import adder 30 USD/MWh": "adder30", "Import adder 50 USD/MWh": "adder50", "Export fee 5 USD/MWh": "fee5",
          "Export fee 10 USD/MWh": "fee10", "Standby charge 25 USD/kW-yr": "standby25", "Standby charge 100 USD/kW-yr": "standby100",
          "Firm backup of two modules (150 MW)": "firm150", "Firm backup of the whole plant (300 MW)": "firm300",
          "Imports up to 300 MW with the standby charge on one module (submitted version)": "old", "Interconnection 75 USD/kW": "ic75",
          "Interconnection 300 USD/kW": "ic300", "Interconnection 500 USD/kW": "ic500", "No exports (import-only connection of 75 MW)": "noexp",
          "All high together (adder 50, fee 10, standby 100 on 300 MW, interconnection 500)": "all"}
    for tech in ("iPWR", "FHR"):
        t = tech.lower(); g = gp[gp.tech == tech].set_index("case"); base = g.loc["Base case", "lcai_AI_G"]
        for case, k in gk.items():
            put(f"gp_{t}_{k}_d", g.loc[case, "lcai_AI_G"] - base, 1); put(f"gp_{t}_{k}", g.loc[case, "lcai_AI_G"], 1)
        put(f"gp_{t}_old_d_abs", abs(g.loc["Imports up to 300 MW with the standby charge on one module (submitted version)", "lcai_AI_G"] - base), 1)
    fn = R("rev_finance.csv")
    fk = {"Investment credit 30 % of capital including interest during construction (as in the article)": "itc_idc",
          "Investment credit 30 % of overnight cost": "itc_occ", "Investment credit 30 % of overnight cost, monetised at 90 %": "itc_90",
          "Investment credit 40 % of overnight cost": "itc40_occ", "Production credit 30 USD/MWh for 10 years (all generation)": "ptc",
          "Refurbishment of 10 % of overnight cost in year 20": "ref10", "Refurbishment of 20 % of overnight cost in year 20": "ref20"}
    for tech in ("iPWR", "FHR"):
        t = tech.lower()
        for cfg, key in (("AI-G", "G"), ("AI-I", "I"), ("AI+BTC-I", "CI")):
            g = fn[(fn.tech == tech) & (fn.config == cfg)].set_index("case")
            for case, k in fk.items():
                put(f"fin_{t}_{k}_{key}", g.loc[case, "lcai"]); put(f"fin_{t}_{k}_{key}_d", g.loc[case, "lcai"] - g.loc["Base case (no credit)", "lcai"], 1)
        put(f"fin_{t}_fid", fn[(fn.tech == tech) & (fn.config == "-")].lcai.iloc[0], 2)
    sg = R("rev_staged.csv").set_index("tech")
    for tech in ("iPWR", "FHR"):
        t = tech.lower(); r = sg.loc[tech]
        put(f"stg_{t}_ramp", r.lcai_ramp); put(f"stg_{t}_mine", r.lcai_ramp_mine); put(f"stg_{t}_staged", r.lcai_ramp_staged)
        put(f"stg_{t}_both", r.lcai_ramp_staged_mine); put(f"stg_{t}_staged_pct", 100 * (r.lcai_ramp - r.lcai_ramp_staged) / r.lcai_ramp, 1)
        put(f"stg_{t}_staged_d", r.lcai_ramp - r.lcai_ramp_staged, 1); put(f"stg_{t}_mine_d", r.lcai_ramp - r.lcai_ramp_mine, 1)
except Exception as ex:
    print("revision analyses not available:", repr(ex))

# ---- crossover as an identity; mine next to an export connection
for tech in ("iPWR", "FHR"):
    t = tech.lower(); a = b.loc[(tech, "AI-I")]; T_ = TECHS[tech]
    ratio = (a.E_avail - a.E_ai_nuc) / a.E_ai
    aic = E_.k_ic * T_.cap * 1000 / (A40 * a.E_ai)
    d = a.lcai - b.loc[(tech, "AI+BTC-I"), "lcai"]
    put(f"xi_{t}_ratio", ratio, 2); put("xi_aic", aic, 1); put(f"xi_{t}_pstar", T_.c_var + E_.tau_x + (d + aic) / ratio)
    put(f"xi_{t}_pstar1", T_.c_var + E_.tau_x + (d + aic) / ratio, 1)
    m = R(f"markets_{tech}.csv")
    put(f"mx_{t}_Mpos_maxp", m[m.M_X > 0].p_mean.max()); put(f"mx_{t}_M0_minp", m[m.M_X == 0].p_mean.min())
    put(f"mx_{t}_n_M0", (m.M_X == 0).sum())
    put(f"mx_{t}_n_above60", (m.p_mean > 60).sum()); put(f"mx_{t}_zero_above60", ((m.p_mean > 60) & (m.M_X == 0)).sum())
    put(f"mx_{t}_n_below", (m.p_mean < m[m.M_X == 0].p_mean.min()).sum())
    put(f"xi_{t}_inv", 1.0 / ratio, 1)
put("cross_lo", min(float(F["ipwr_cross"]), float(F["fhr_cross"]))); put("cross_hi", max(float(F["ipwr_cross"]), float(F["fhr_cross"])))
put("xi_pstar_lo", min(float(F["xi_ipwr_pstar"]), float(F["xi_fhr_pstar"]))); put("xi_pstar_hi", max(float(F["xi_ipwr_pstar"]), float(F["xi_fhr_pstar"])))

# ---- Monte Carlo: gaps to the base case; correlated inputs; drift
for tech in ("iPWR", "FHR"):
    t = tech.lower()
    put(f"mc_{t}_G_gap", mc[f"{tech}_AI-G"].median() - b.loc[(tech, "AI-G"), "lcai"]); put(f"mc_{t}_I_gap", mc[f"{tech}_AI-I"].median() - b.loc[(tech, "AI-I"), "lcai"])
if "drift" in mc.columns:
    put("mc_drift_mean", 100 * mc.drift.mean(), 1)
    for tech in ("iPWR", "FHR"):
        dl = mc[f"{tech}_AI-I"] - mc[f"{tech}_AI+BTC-I"]
        put(f"mc_{tech.lower()}_rho_d_drift", spearmanr(mc["drift"], dl)[0], 2)
        for lo_, hi_, key in ((-0.02, 0.0, "d02"), (-0.04, -0.02, "d24"), (-0.06, -0.04, "d46")):
            sel = (mc.drift > lo_) & (mc.drift <= hi_)
            put(f"mc_{tech.lower()}_dI_{key}", dl[sel].mean(), 1); put(f"mc_{tech.lower()}_dI_{key}_ppos", 100 * (dl[sel] > 0).mean())
try:
    mcc = R("mc_corr.csv")
    put("mcc_n", len(mcc))
    for tech in ("iPWR", "FHR"):
        t = tech.lower()
        for col, key in (("lcoe", "lcoe"), ("AI-G", "G"), ("AI-I", "I"), ("AI+BTC-I", "CI")):
            x = mcc[f"{tech}_{col}"]
            for q, qn in ((.05, "p05"), (.5, "p50"), (.95, "p95")):
                put(f"mcc_{t}_{key}_{qn}", x.quantile(q))
            put(f"mcc_{t}_{key}_cv", x.std() / x.mean(), 2)
        put(f"mcc_{t}_pG_115", 100 * (mcc[f"{tech}_AI-G"] <= 115).mean(), 1)
        dl = mcc[f"{tech}_AI-I"] - mcc[f"{tech}_AI+BTC-I"]
        put(f"mcc_{t}_dI_mean", dl.mean(), 1); put(f"mcc_{t}_dI_ppos", 100 * (dl > 0).mean())
    put("mcc_fhr_cheaper", 100 * (mcc["FHR_AI-G"] < mcc["iPWR_AI-G"]).mean())
    put("mcc_rho_occ", spearmanr(mcc["iPWR_occ"], mcc["FHR_occ"])[0], 2); put("mcc_rho_occ_tcon", spearmanr(mcc["iPWR_occ"], mcc["iPWR_t_con"])[0], 2)
except Exception as ex:
    print("correlated Monte Carlo not available:", repr(ex))

# ---- Table 5 (results), Table 6 (energy balance), Appendix A (calculation by hand)
try:
    em = R("rev_emergency.csv").set_index(["tech", "config"])
    LAB = {"iPWR": [("A (iPWR, AI)", "AI"), ("B (iPWR, Bitcoin)", "BTC"), ("C (iPWR, AI + Bitcoin)", "AI+BTC")],
           "FHR": [("D (FHR, AI)", "AI"), ("E (FHR, Bitcoin)", "BTC"), ("F (FHR, AI + Bitcoin)", "AI+BTC")]}
    rows = ["| Scenario | Regime | AI peak (MW) | Mining (MW) | LCAI (USD/MWh) | Mining credit (USD/MWh) | NPV (billion USD) | Available energy used (%) |",
            "|:---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|"]
    erow = ["| Scenario | AI energy (GWh/yr) | From the plant (%) | Imports (%) | Emergency generation (%) | Emergency generation (h/yr) | Mining (GWh/yr) | Mine capacity factor (%) | Exports (GWh/yr) | Unused (GWh/yr) |",
            "|:--|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|"]
    for tech in ("iPWR", "FHR"):
        for lab, kind in LAB[tech]:
            for i, reg in enumerate(("I", "G") if kind == "BTC" else ("I", "X", "G")):
                r = b.loc[(tech, f"{kind}-{reg}")]
                name = lab if i == 0 else lab[0]
                ai = kind != "BTC"
                credit = "–"
                if kind == "AI+BTC":
                    dd = b.loc[(tech, f"AI-{reg}"), "lcai"] - r.lcai
                    credit = fmt(dd, 2 if reg == "G" else 1)
                rows.append(f"| {name} | {reg} | {fmt(r.p_ai) if ai else '–'} | {fmt(r.M) if kind != 'AI' else '–'} | {fmt(r.lcai, 1) if ai else '–'} | {credit} | "
                            f"{fmt(r.npv / 1e9, 2)} | {fmt(100 * r['util'])} |")
                hrs = em.loc[(tech, "AI-G" if reg == "G" else "AI-I"), "dispatch_emergency_hours"] if ai else 0
                erow.append(f"| {lab[0]}-{reg} | {fmt(r.E_ai / 1e3) if ai else '–'} | {fmt(100 * r.E_ai_nuc / r.E_ai, 1) if ai else '–'} | "
                            f"{fmt(100 * r.E_imp / r.E_ai, 1) if ai else '–'} | {fmt(100 * r.E_bak / r.E_ai, 2) if ai else '–'} | {fmt(hrs) if ai else '–'} | "
                            f"{fmt(r.E_mine / 1e3) if kind != 'AI' else '–'} | {fmt(100 * r.mine_cf) if kind != 'AI' else '–'} | "
                            f"{fmt(r.E_exp / 1e3) if reg != 'I' else '–'} | {fmt((r.E_avail - r.E_gen) / 1e3)} |")
    for tech in ("iPWR", "FHR"):
        r = b.loc[(tech, "GRID")]
        rows.append(f"| Merchant plant ({tech}) | – | – | – | – | – | {fmt(r.npv / 1e9, 2)} | {fmt(100 * r['util'])} |")
    cp = R("rev_comparators.csv"); g0 = cp[(cp.market == "ERCOT 2022-2025") & (cp.adder == 10)].iloc[0]
    Eg = b.loc[("iPWR", "AI-G"), "E_ai"]
    rows.append(f"| Campus supplied by the grid alone | – | 300 | – | {fmt(g0.cost, 1)} | – | {fmt((100 - g0.cost) * A40 * Eg / 1e9, 2)} | – |")
    F["tab_results"] = "\n".join(rows); F["tab_energy"] = "\n".join(erow)

    # Appendix A, Table A.1: iPWR
    tech, T_ = "iPWR", TECHS["iPWR"]
    P = T_.cap * 1000.0
    phi = capex_pv_factor(T_.t_con, r_)
    put("hc_phi", phi, 3); put("hc_A", A40, 2)
    cap = T_.occ * P * phi / A40 / 1e6; fom = T_.fom * P / 1e6; dec = T_.decom_frac * T_.occ * P * (1 + r_) ** -T_.life / A40 / 1e6
    fixed = cap + fom + dec
    aI, aG = b.loc[(tech, "AI-I")], b.loc[(tech, "AI-G")]
    fx = f.query("tech==@tech and firming=='Flexible AI (25 % sheddable)' and mining==False").iloc[0]
    cols = {}
    # plant alone
    cols["plant"] = dict(E=aI.E_avail / 1e3, gen=aI.E_avail / 1e3, bak=0.0, imp=0.0, pimp=np.nan, exp=0.0, pexp=np.nan, sb=0.0, ic=0.0, model=aI.lcoe)
    cols["slack"] = dict(E=fx.E_del / 1e3, gen=fx.E_gen / 1e3, bak=fx.E_bak / 1e3, imp=0.0, pimp=np.nan, exp=0.0, pexp=np.nan, sb=0.0, ic=0.0,
                         model=fl.query("tech==@tech and kappa==0")["lcai"].iloc[0])
    cols["AI"] = dict(E=aI.E_ai / 1e3, gen=aI.E_gen / 1e3, bak=aI.E_bak / 1e3, imp=0.0, pimp=np.nan, exp=0.0, pexp=np.nan, sb=0.0, ic=0.0, model=aI.lcai)
    c_imp = aG.pv_imp / aG.annuity - E_.c_backup * aG.E_bak
    cols["AG"] = dict(E=aG.E_ai / 1e3, gen=aG.E_gen / 1e3, bak=aG.E_bak / 1e3, imp=aG.E_imp / 1e3, pimp=c_imp / aG.E_imp, exp=aG.E_exp / 1e3,
                      pexp=aG.pv_exp / aG.annuity / aG.E_exp, sb=E_.standby * T_.cap_mod * 1000 / 1e6, ic=E_.k_ic * P / A40 / 1e6, model=aG.lcai)
    for k, c in cols.items():
        c["var"] = T_.c_var * c["gen"] / 1e3 * 1e3 / 1e3            # million USD: USD/MWh x GWh / 1000
        c["var"] = T_.c_var * c["gen"] / 1e3
        c["cbak"] = E_.c_backup * c["bak"] / 1e3
        c["cimp"] = (0.0 if c["imp"] == 0 else c["pimp"] * c["imp"] / 1e3)
        c["rexp"] = (0.0 if c["exp"] == 0 else c["pexp"] * c["exp"] / 1e3)
        c["total"] = fixed + c["var"] + c["cbak"] + c["cimp"] + c["sb"] + c["ic"] - c["rexp"]
        c["price"] = c["total"] * 1e3 / c["E"]
    put("hc_G_exp", cols["AG"]["rexp"] * 1e3 / cols["AG"]["E"], 1)
    put("hc_fixed", fixed, 1); put("hc_cap", cap, 1)
    order = ["plant", "slack", "AI", "AG"]
    def line(label, fn, d=1):
        return "| " + label + " | " + " | ".join(fn(cols[k]) for k in order) + " |"
    n = lambda v, d=1: "–" if (v is None or (isinstance(v, float) and (np.isnan(v) or v == 0))) else fmt(v, d)
    t1 = ["| Item | Plant alone (LCOE) | Islanded campus of 300 MW shedding load at no cost | Islanded, N−1 (A-I) | Grid backup (A-G) |", "|:------|:-:|:-:|:-:|:-:|",
          f"| Capital charge: 8,800 USD/kWe × 300 MW × {fmt(phi, 3)} ÷ {fmt(A40, 2)} | {fmt(cap, 1)} | {fmt(cap, 1)} | {fmt(cap, 1)} | {fmt(cap, 1)} |",
          f"| Fixed O&M: 150 USD/kW-yr × 300 MW | {fmt(fom, 1)} | {fmt(fom, 1)} | {fmt(fom, 1)} | {fmt(fom, 1)} |",
          f"| Decommissioning: 10% of overnight cost, discounted 40 years, ÷ {fmt(A40, 2)} | {fmt(dec, 1)} | {fmt(dec, 1)} | {fmt(dec, 1)} | {fmt(dec, 1)} |",
          line("Nuclear generation (GWh)", lambda c: fmt(c["gen"], 0)),
          line("Fuel and variable O&M: 15.0 USD/MWh × generation", lambda c: fmt(c["var"], 1)),
          line("Emergency generation at 250 USD/MWh: energy (GWh); cost", lambda c: "–" if c["bak"] == 0 else f"{fmt(c['bak'], 1)}; {fmt(c['cbak'], 1)}"),
          line("Imports: energy (GWh) at the mean price paid, adder included (USD/MWh); cost", lambda c: "–" if c["imp"] == 0 else f"{fmt(c['imp'], 1)} at {fmt(c['pimp'], 1)}; {fmt(c['cimp'], 1)}"),
          line("Standby charge: 50 USD/kW-yr × 75 MW", lambda c: n(c["sb"], 2)),
          line(f"Interconnection: 150 USD/kW × 300 MW ÷ {fmt(A40, 2)}", lambda c: n(c["ic"], 2)),
          line("Exports: energy (GWh) at the mean price received, net of the fee (USD/MWh); revenue", lambda c: "–" if c["exp"] == 0 else f"{fmt(c['exp'], 1)} at {fmt(c['pexp'], 1)}; −{fmt(c['rexp'], 1)}"),
          line("**Net annual cost**", lambda c: "**" + fmt(c["total"], 1) + "**"),
          line("Energy over which it is levelised (GWh)", lambda c: fmt(c["E"], 1)),
          line("**Cost by hand (USD/MWh)**", lambda c: "**" + fmt(c["price"], 1) + "**"),
          line("Value of the hourly model (USD/MWh)", lambda c: fmt(c["model"], 1))]
    F["tab_hc1"] = "\n".join(t1)
    for k in order:
        put(f"hc_{k}_price", cols[k]["price"], 1); put(f"hc_{k}_model", cols[k]["model"], 1)
    put("hc_maxdiff", max(abs(cols[k]["price"] - cols[k]["model"]) for k in order), 1)

    # Appendix A, Table A.2: scenario B-I
    r = b.loc[("iPWR", "BTC-I")]
    infra = r.M * mi.k_infra * (1 + 0.5 * (1 + r_) ** -20.0)
    machines = r.pv_min_capex - infra
    decom = r.pv_nuc - r.pv_capex - r.pv_fom - r.pv_var
    t2 = ["| Item | Present value (billion USD) |", "|:--------|:-:|",
          f"| Nuclear capital, including interest during construction | {fmt(r.pv_capex / 1e9, 2)} |",
          f"| Nuclear fixed O&M | {fmt(r.pv_fom / 1e9, 2)} |",
          f"| Fuel and variable O&M ({fmt(r.E_gen / 1e3)} GWh per year) | {fmt(r.pv_var / 1e9, 2)} |",
          f"| Decommissioning provision | {fmt(decom / 1e9, 2)} |",
          f"| Mining machines: first vintage and replacements (300 MW) | {fmt(machines / 1e9, 2)} |",
          f"| Mining infrastructure, with renewal in year 20 | {fmt(infra / 1e9, 2)} |",
          f"| Mining fixed O&M | {fmt(r.pv_min_om / 1e9, 2)} |",
          f"| **Total cost** | **{fmt(r.pv_cost_total / 1e9, 2)}** |",
          f"| Mining revenue ({fmt(r.E_mine / 1e3)} GWh per year at a mean of {fmt(r.pv_min_rev / r.pv_E_mine)} USD/MWh) | {fmt(r.pv_min_rev / 1e9, 2)} |",
          f"| **Share of cost recovered** | **{fmt(100 * r.pv_coprod / r.pv_cost_total)}%** |",
          f"| **Net present value** (revenue minus cost) | **{fmt(r.npv / 1e9, 2)}** |"]
    F["tab_hc2"] = "\n".join(t2)
    put("hc_BI_rev", r.pv_min_rev / 1e9, 2); put("hc_BI_cost", r.pv_cost_total / 1e9, 2); put("hc_BI_nuc", r.pv_nuc / 1e9, 2)
    put("hc_BI_mine", (r.pv_min_capex + r.pv_min_om) / 1e9, 2)
except Exception as ex:
    print("tables of the article not available:", repr(ex))

# ---- base case of the submitted version against the revised one (Table R1 of the response to the reviewers)
try:
    old = R("base_results_submitted.csv").set_index(["tech", "config"])
    names = {"AI-I": "-I", "AI-X": "-X", "AI-G": "-G", "AI+BTC-I": "-I", "AI+BTC-X": "-X", "AI+BTC-G": "-G", "BTC-I": "-I", "BTC-G": "-G"}
    letter = {("iPWR", "AI"): "A", ("iPWR", "BTC"): "B", ("iPWR", "AI+BTC"): "C", ("FHR", "AI"): "D", ("FHR", "BTC"): "E", ("FHR", "AI+BTC"): "F"}
    rows = ["| Scenario | LCAI, submitted | LCAI, revised | Change | NPV, submitted | NPV, revised |", "|:--|:-:|:-:|:-:|:-:|:-:|"]
    dmax = 0.0
    for tech in ("iPWR", "FHR"):
        rows.append(f"| LCOE ({tech}) | {fmt(old.loc[(tech, 'AI-I'), 'lcoe'], 1)} | {fmt(b.loc[(tech, 'AI-I'), 'lcoe'], 1)} | "
                    f"{fmt(b.loc[(tech, 'AI-I'), 'lcoe'] - old.loc[(tech, 'AI-I'), 'lcoe'], 1)} | – | – |")
        for cfg in ("AI-I", "AI-X", "AI-G", "BTC-I", "BTC-G", "AI+BTC-I", "AI+BTC-X", "AI+BTC-G"):
            o, n = old.loc[(tech, cfg)], b.loc[(tech, cfg)]
            lab = letter[(tech, cfg.rsplit("-", 1)[0])] + names[cfg]
            if cfg.startswith("BTC"):
                rows.append(f"| {lab} | – | – | – | {fmt(o.npv / 1e9, 2)} | {fmt(n.npv / 1e9, 2)} |")
            else:
                dmax = max(dmax, abs(n.lcai - o.lcai))
                rows.append(f"| {lab} | {fmt(o.lcai, 1)} | {fmt(n.lcai, 1)} | {fmt(n.lcai - o.lcai, 1)} | {fmt(o.npv / 1e9, 2)} | {fmt(n.npv / 1e9, 2)} |")
    F["tab_oldnew"] = "\n".join(rows)
    put("oldnew_maxdiff", dmax, 1)
except Exception as ex:
    print("comparison with the submitted version not available:", repr(ex))

json.dump(F, open(os.path.join(RES, "facts.json"), "w"), indent=0, ensure_ascii=False)
if __name__ == "__main__":
    print(len(F), "facts")
    for k in ("cstar", "nu_y1", "nu_y5", "nu_avg", "asic_annuity_mwh", "fhr_parity_occ", "fhr_parity_pct", "fhr_parity_pct_CI", "emp_med_2020",
              "emp_last", "emp_hp_last", "emp_logsd", "emp_hp_trend", "emp_eta_rate", "ercot_mean", "ipwr_cross", "fhr_cross",
              "occ_ipwr_w7_itc0_115", "occ_ipwr_w7_itc30_115", "occ_ipwr_w5_itc0_115", "occ_ipwr_w7_itc0_100", "occ_fhr_w7_itc0_115",
              "occ_ipwr_CI_w7_115", "ipwr_ci_ai_I", "ipwr_ci_ai_G", "ipwr_ci_gas", "ipwr_avoid_ai_I", "ipwr_avoid_ai_G", "ipwr_h2o_sh_I",
              "fhr_h2o_sh_I", "ipwr_water", "fhr_water", "water_saving", "ipwr_mine_co2", "ipwr_mine_co2_grid", "ipwr_us_n",
              "ipwr_us_minewins", "ipwr_us_incrX", "ipwr_us_incrG", "rbar_break", "rbar_first_M", "ipwr_pen_recovered", "fhr_pen_recovered",
              "ipwr_wf_slack", "ipwr_wf_red", "ipwr_slack_level", "xc_100_share"):
        print(f"  {k}: {F.get(k)}")
