"""run_revision.py - analyses added in the revision of the article (results in ../results/rev_*.csv).

  comparators   grid-only supply of the AI campus and the merchant plant as comparators
  tenor         real and nominal prices; 20-year contract followed by merchant operation
  reliability   emergency generation, long-run availability, common-cause outages, early-life availability
  fuel          avoidable or sunk fuel cost when output is reduced
  ai_peak       break-even AI price as a function of the contracted AI peak (islanded plant)
  alt_loads     other interruptible loads for the surplus (electrolytic hydrogen; generic load)
  grid_params   grid parameters of regime G
  finance       tax-credit basis, production tax credit, mid-life refurbishment
  drift         drift, dispersion and persistence of the frontier netback; four-yearly slumps
  staged        staged construction of the modules as the response to a ramp-up of the AI load

Usage: python run_revision.py comparators tenor ...   (no argument: all)
"""
import sys, json, time
from common import *

E0, MI0 = Econ(), Mining()
MST = json.load(open(os.path.join(RES, "Mstar_base.json")))
MGRID = np.arange(0, 201, 10.0)


def save(df, name):
    df.to_csv(os.path.join(RES, name), index=False)
    pd.set_option("display.width", 250)
    print(df.round(3).to_string(index=False), flush=True)


def annuity(r=0.07, T=40):
    return sum((1 + r) ** -(y - 0.5) for y in range(1, T + 1))


def best_M(tech, cfg0, econ, mining, hr, P, grid=MGRID):
    b = None
    for M in grid:
        o = expected(tech, replace(cfg0, M=float(M)), econ, mining, hr, P)
        if b is None or o["npv"] > b["npv"]:
            b = o; b["M"] = float(M)
    return b


# ----------------------------------------------------------------------------------------------
def comparators():
    """Cost of supplying the AI campus from the grid alone, with the grid parameters of regime G, and
    comparison with the grid-backed plant in every market-year."""
    rows = []
    A = annuity()
    C = 300.0
    hr = hourly_record(ipwr())
    w = hr["w"]
    yrs = w.sum() / H
    load = C * hr["ell"]
    E = np.dot(load, w) / yrs
    ic = E0.k_ic * C * 1000 / (A * E)
    pw = np.dot(load * hr["price"], w) / np.dot(load, w)
    for adder in (10.0, 20.0, 30.0, 50.0):
        rows.append(dict(case="Grid only", market="ERCOT 2022-2025", adder=adder, price_mean=wmean(hr, hr["price"]),
                         price_load_weighted=pw, interconnection=ic, cost=pw + adder + ic))
    ell = hr["ell"][:H]
    for y in BASE_YEARS["ERCOT"]:
        p = MK["ERCOT"][y]
        rows.append(dict(case="Grid only", market=f"ERCOT {y}", adder=E0.tau_g, price_mean=p.mean(),
                         price_load_weighted=(ell * p).sum() / ell.sum(), interconnection=ic,
                         cost=(ell * p).sum() / ell.sum() + E0.tau_g + ic))
    save(pd.DataFrame(rows), "rev_comparators.csv")
    # all market-years: grid-only cost against the grid-backed plant
    out = []
    for name in ("iPWR", "FHR"):
        m = pd.read_csv(os.path.join(RES, f"markets_{name}.csv"))
        m["grid_only"] = m.p_mean + E0.tau_g + ic
        m["smr_cheaper"] = m.lcai_AI_G < m.grid_only
        mm = m[m.p_mean < 130]
        z = np.polyfit(mm.p_mean, mm.lcai_AI_G, 1)
        p_star = (z[1] - E0.tau_g - ic) / (1 - z[0])
        out.append(dict(tech=name, n=len(m), n_smr_cheaper=int(m.smr_cheaper.sum()), slope_AI_G=z[0], intercept_AI_G=z[1],
                        price_parity=p_star, min_price_smr_cheaper=m[m.smr_cheaper].p_mean.min(),
                        max_price_grid_cheaper=m[~m.smr_cheaper].p_mean.max(),
                        n_smr_cheaper_eu_2022=int(((m.region == "Europe") & (m.year == 2022) & m.smr_cheaper).sum()),
                        n_eu_2022=int(((m.region == "Europe") & (m.year == 2022)).sum()),
                        n_smr_cheaper_eu_2021_23=int(((m.region == "Europe") & m.year.isin([2021, 2022, 2023]) & m.smr_cheaper).sum()),
                        n_smr_cheaper_other=int((~((m.region == "Europe") & m.year.isin([2021, 2022, 2023])) & m.smr_cheaper).sum())))
    save(pd.DataFrame(out), "rev_comparators_markets.csv")

# ----------------------------------------------------------------------------------------------
def tenor():
    """(i) Factors that convert a price that is flat in nominal terms, or escalates at a fixed rate, into
    the real-levelised price used in the article. (ii) Break-even AI price when the AI contract lasts
    20 years: plant written off in 20 years, or 20 years of merchant sales after the contract (regime G)."""
    rows = []
    r = E0.wacc
    for N in (15, 20, 25, 40):
        for infl in (0.02, 0.025, 0.03):
            for esc in (0.0, 0.02, 0.025):
                d = np.array([(1 + r) ** -(y - 0.5) for y in range(1, N + 1)])
                real_path = np.array([((1 + esc) / (1 + infl)) ** (y - 0.5) for y in range(1, N + 1)])
                rows.append(dict(tenor=N, inflation=infl, escalator=esc, real_levelised_per_first_year_nominal=(d * real_path).sum() / d.sum()))
    save(pd.DataFrame(rows), "rev_real_nominal.csv")

    rows = []
    for tech in (ipwr(), fhr()):
        hr = hourly_record(tech)
        P = paths(MI0, tech.life)
        cf = std_configs(tech, MST[tech.name])
        C, c = tech.cap, tech.cap_mod
        for k in ("AI-G", "AI-I", "AI+BTC-I"):
            base = expected(tech, cf[k], E0, MI0, hr, P)
            t20 = replace(tech, life=20)
            o20 = expected(t20, cf[k], E0, MI0, hr, paths(MI0, 20))
            rows.append(dict(tech=tech.name, config=k, case="40-year contract (base case)", lcai=base["lcai"]))
            rows.append(dict(tech=tech.name, config=k, case="20-year contract, no value afterwards", lcai=o20["lcai"]))
        # 20-year AI contract followed by 20 years of merchant sales (regime G)
        tab_ai = flow_table(tech, cf["AI-G"], E0, MI0, hr)
        tab_m = flow_table(tech, cf["GRID"], E0, MI0, hr)
        A40, A20 = annuity(r, 40), annuity(r, 20)
        econ = replace(E0, standby=E0.standby * A20 / A40)          # standby charge paid during the contract only
        o = evaluate(tech, cf["AI-G"], econ, MI0, RF=None, tables_by_year=[tab_ai] * 20 + [tab_m] * 20,
                     M_by_year=np.zeros(40))
        rows.append(dict(tech=tech.name, config="AI-G", case="20-year contract, then merchant sales", lcai=o["lcai"]))
    save(pd.DataFrame(rows), "rev_tenor.csv")


# ----------------------------------------------------------------------------------------------
def _runs(on):
    """Start indices and lengths of the runs of True in a boolean array."""
    d = np.diff(np.concatenate([[0], on.astype(np.int8), [0]]))
    starts, ends = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    return starts, ends - starts

def reliability():
    EF_DIESEL = 0.70                                         # t CO2 per MWh of emergency generation
    # (1) expected hours and energy in which the plant cannot cover the AI load (exact, from the availability states)
    rows = []
    for tech in (ipwr(), fhr()):
        hr = hourly_record(tech)
        w = hr["w"]
        yrs = w.sum() / H
        C, c = tech.cap, tech.cap_mod
        n_out = np.round((C - hr["avail"]) / c).astype(int)
        for name, p_ai, G in (("AI-I", C - c, 0.0), ("AI-G", C, c)):
            load = p_ai * hr["ell"]
            short = np.maximum(load - hr["avail"], 0.0)
            beyond = np.maximum(short - G, 0.0)              # beyond the contracted backup: met by emergency generation
            on = beyond > 1e-9
            # dispatch: the generators also replace imports when the price plus the adder exceeds their cost
            imp_ok = hr["price"] * E0.price_scale + E0.tau_g <= E0.c_backup
            b_disp = short - np.where(imp_ok, np.minimum(short, G), 0.0)
            r = dict(tech=tech.name, config=name, p_ai=p_ai,
                     shortfall_hours=np.dot(short > 1e-9, w) / yrs, shortfall_mwh=np.dot(short, w) / yrs,
                     emergency_hours=np.dot(on, w) / yrs, emergency_mwh=np.dot(beyond, w) / yrs,
                     emergency_share=np.dot(beyond, w) / np.dot(load, w),
                     dispatch_emergency_hours=np.dot(b_disp > 1e-9, w) / yrs, dispatch_emergency_mwh=np.dot(b_disp, w) / yrs,
                     dispatch_emergency_share=np.dot(b_disp, w) / np.dot(load, w),
                     emergency_mean_mw=np.dot(beyond, w) / max(np.dot(on, w), 1e-12),
                     import_hours=np.dot((short > 1e-9), w) / yrs if G > 0 else 0.0,
                     import_mwh=np.dot(np.minimum(short, G), w) / yrs,
                     hours_1_out=np.dot(n_out == 1, w) / yrs, hours_2_out=np.dot(n_out == 2, w) / yrs,
                     hours_3plus_out=np.dot(n_out >= 3, w) / yrs,
                     emergency_mwh_2_out=np.dot(beyond * (n_out == 2), w) / yrs,
                     emergency_mwh_3plus_out=np.dot(beyond * (n_out >= 3), w) / yrs,
                     co2_t_per_year=np.dot(b_disp, w) / yrs * EF_DIESEL,
                     co2_g_per_kwh_ai=np.dot(b_disp, w) * EF_DIESEL * 1e3 / np.dot(load, w),
                     nuclear_share_energy=1 - np.dot(short, w) / np.dot(load, w),
                     nuclear_share_hours=1 - np.dot(short > 1e-9, w) / w.sum())
            rows.append(r)
    save(pd.DataFrame(rows), "rev_emergency.csv")

    # (2) duration of the events, from a long simulated record (ten blocks of 1,000 years)
    rows = []
    YS, NB = 1000, 10
    for tech in (ipwr(), fhr()):
        C, c = tech.cap, tech.cap_mod
        acc = {name: dict(ln=[], en=[], hours=0, mwh=0.0, mw=[]) for name in ("AI-I", "AI-G")}
        avail_sum = 0.0
        for k in range(NB):
            rng = np.random.default_rng(SEED + 99 + k)
            av = availability(tech, rng, years=YS)
            ell = ai_profile(rng, years=YS)
            avail_sum += av.mean() / C
            for name, p_ai, G in (("AI-I", C - c, 0.0), ("AI-G", C, c)):
                beyond = np.maximum(p_ai * ell - av - G, 0.0)
                st, ln = _runs(beyond > 1e-9)
                cs = np.concatenate([[0.0], np.cumsum(beyond)])
                a_ = acc[name]
                a_["ln"].append(ln); a_["en"].append(cs[st + ln] - cs[st]); a_["hours"] += int((beyond > 1e-9).sum())
                a_["mwh"] += float(beyond.sum()); a_["mw"].append(beyond[beyond > 1e-9])
        for name, a_ in acc.items():
            ln, en, mw = np.concatenate(a_["ln"]), np.concatenate(a_["en"]), np.concatenate(a_["mw"])
            rows.append(dict(tech=tech.name, config=name, years=YS * NB, simulated_availability=avail_sum / NB,
                             emergency_hours=a_["hours"] / (YS * NB), emergency_mwh=a_["mwh"] / (YS * NB),
                             events_per_year=len(ln) / (YS * NB), mean_duration_h=ln.mean(), median_duration_h=np.median(ln),
                             p95_duration_h=np.quantile(ln, .95), max_duration_h=ln.max(),
                             mean_event_mwh=en.mean(), p95_event_mwh=np.quantile(en, .95), max_event_mwh=en.max(),
                             max_mw=mw.max(), p99_mw_when_on=np.quantile(mw, .99),
                             share_events_over_48h=(ln > 48).mean(), share_events_over_24h=(ln > 24).mean()))
    save(pd.DataFrame(rows), "rev_emergency_events.csv")

    # (3) availability: value implied by the parameters, exact value of the record and long simulation
    rows = []
    for tech in (ipwr(), fhr()):
        sim = np.mean([availability(tech, np.random.default_rng(SEED + 98 - k), years=YS).mean() / tech.cap for k in range(NB)])
        planned = tech.planned_days * (12.0 / tech.cycle_months) / 365.0
        hr = hourly_record(tech)
        rows.append(dict(tech=tech.name, from_parameters=(1 - tech.for_) * (1 - planned), record=wmean(hr, hr["avail"]) / tech.cap,
                         simulated_10000_years=sim))
    save(pd.DataFrame(rows), "rev_availability.csv")

    # (4) common-cause (site-wide) outages
    rows = []
    cases = (("No common-cause outage (base case)", 0.0, 48.0), ("One 24-h site outage every two years", 0.5, 24.0),
             ("One 72-h site outage per year", 1.0, 72.0), ("One 30-day site outage every ten years", 0.1, 720.0),
             ("One 180-day site outage in forty years", 0.025, 4320.0))
    for tech0 in (ipwr(), fhr()):
        P = paths(MI0, tech0.life)
        for label, rate, mttr in cases:
            tech = replace(tech0, cc_rate=rate, cc_mttr=mttr)
            hr = hourly_record(tech)
            w = hr["w"]; yrs = w.sum() / H
            cf = std_configs(tech, MST[tech.name])
            a = expected(tech, cf["AI-I"], E0, MI0, hr, P)
            sh = expected(tech, cf["AI+BTC-I"], E0, MI0, hr, P)
            g = expected(tech, cf["AI-G"], E0, MI0, hr, P)
            load = cf["AI-I"].p_ai * hr["ell"]
            short = np.maximum(load - hr["avail"], 0.0)
            rows.append(dict(tech=tech.name, case=label, site_unavailability=np.dot(hr["avail"] == 0, w) / w.sum(),
                             availability=wmean(hr, hr["avail"]) / tech.cap,
                             lcoe=a["lcoe"], lcai_AI_I=a["lcai"], lcai_C_I=sh["lcai"], credit_I=a["lcai"] - sh["lcai"], lcai_AI_G=g["lcai"],
                             emergency_hours=np.dot(short > 1e-9, w) / yrs, emergency_mwh=np.dot(short, w) / yrs,
                             emergency_share=np.dot(short, w) / np.dot(load, w),
                             energy_per_site_outage_mwh=mttr * np.dot(load, w) / w.sum()))
    save(pd.DataFrame(rows), "rev_commoncause.csv")

    # (5) early-life availability: forced outage rate five, three and two times its base value in years 1 to 3
    rows = []
    for tech in (ipwr(), fhr()):
        P = paths(MI0, tech.life)
        cf = std_configs(tech, MST[tech.name])
        hr0 = hourly_record(tech)
        hrs = [hourly_record(replace(tech, for_=tech.for_ * k)) for k in (5.0, 3.0, 2.0)]
        early = [wmean(h, h["avail"]) / tech.cap for h in hrs]
        for k in ("AI-G", "AI-I", "AI+BTC-I"):
            base_tab = flow_table(tech, cf[k], E0, MI0, hr0)
            tabs = [flow_table(tech, cf[k], E0, MI0, h) for h in hrs] + [base_tab] * (tech.life - 3)
            Mby = np.full(tech.life, cf[k].M)
            use = P if cf[k].M > 0 else P[:1]
            b0 = [evaluate(tech, cf[k], E0, MI0, table=base_tab, RF=rf) for rf in use]
            outs = [evaluate(tech, cf[k], E0, MI0, RF=rf, tables_by_year=tabs, M_by_year=Mby) for rf in use]
            rows.append(dict(tech=tech.name, config=k, lcai_base=np.mean([o["lcai"] for o in b0]),
                             lcai_growth=np.mean([o["lcai"] for o in outs]), lcoe_base=b0[0]["lcoe"], lcoe_growth=outs[0]["lcoe"],
                             avail_y1=early[0], avail_y2=early[1], avail_y3=early[2], avail_later=wmean(hr0, hr0["avail"]) / tech.cap))
    save(pd.DataFrame(rows), "rev_availgrowth.csv")

# ----------------------------------------------------------------------------------------------
def fuel():
    """Share of the fuel cost that is avoided when output is reduced (1 = all, 0 = none)."""
    rows = []
    for tech0 in (ipwr(), fhr()):
        for kappa in (1.0, 0.5, 0.0):
            tech = replace(tech0, kappa=kappa)
            hr = hourly_record(tech)
            P = paths(MI0, tech.life)
            cf = std_configs(tech, MST[tech.name])
            r = dict(tech=tech.name, avoidable_share=kappa, c_var=tech.c_var)
            for reg in ("I", "X", "G"):
                a = expected(tech, cf[f"AI-{reg}"], E0, MI0, hr, P)
                s = best_M(tech, cf[f"AI+BTC-{reg}"], E0, MI0, hr, P)
                r.update({f"lcai_AI_{reg}": a["lcai"], f"lcai_C_{reg}": s["lcai"], f"M_{reg}": s["M"], f"credit_{reg}": a["lcai"] - s["lcai"],
                          f"util_AI_{reg}": a["util"]})
            r["lcoe"] = a["lcoe"]
            rows.append(r)
            print(r, flush=True)
    save(pd.DataFrame(rows), "rev_fuel.csv")


# ----------------------------------------------------------------------------------------------
def ai_peak():
    """Islanded iPWR plant: break-even AI price against the contracted AI peak, with and without a mine
    (capacity optimised for each peak). Shortfalls are covered by emergency generation at 250 USD/MWh
    or, alternatively, valued at 1,000 USD/MWh (curtailed computing)."""
    rows = []
    for tech in (ipwr(),):
        hr = hourly_record(tech)
        w = hr["w"]; yrs = w.sum() / H
        P = paths(MI0, tech.life)
        for cb in (250.0, 1000.0):
            econ = replace(E0, c_backup=cb)
            for p in np.arange(150.0, 331.0, 15.0):
                a = expected(tech, Config("AI-I", p, 0, 0, 0), econ, MI0, hr, P)
                s = best_M(tech, Config("AI+BTC-I", p, 0, 0, 0), econ, MI0, hr, P, grid=np.arange(0, 171, 10.0))
                short = np.maximum(p * hr["ell"] - hr["avail"], 0.0)
                n_out = np.round((tech.cap - hr["avail"]) / tech.cap_mod).astype(int)
                rows.append(dict(tech=tech.name, c_shortfall=cb, p_ai=p, lcai_ai=a["lcai"], lcai_shared=s["lcai"], M=s["M"],
                                 credit=a["lcai"] - s["lcai"], util_ai=a["util"], util_shared=s["util"],
                                 emergency_hours=np.dot(short > 1e-9, w) / yrs, emergency_share=np.dot(short, w) / np.dot(p * hr["ell"], w),
                                 emergency_hours_single_outage=np.dot((short > 1e-9) & (n_out <= 1), w) / yrs))
                print(rows[-1], flush=True)
    save(pd.DataFrame(rows), "rev_ai_peak.csv")


# ----------------------------------------------------------------------------------------------
def _generic_credit(tech, hr, nu, k_annual, p_ai=225.0, uptime=0.97, grid=np.arange(0, 201, 5.0)):
    """Reduction in the break-even AI price of the islanded plant obtained with an interruptible load of
    constant net revenue nu (USD/MWh consumed) and annual fixed cost k_annual (USD/kW-yr), capacity optimised."""
    w = hr["w"]; yrs = w.sum() / H
    load = p_ai * hr["ell"]
    S = hr["avail"] - np.minimum(load, hr["avail"])
    E_ai = np.dot(load, w) / yrs
    best = (0.0, 0.0, 0.0)
    if nu > tech.c_var:
        for M in grid:
            E = np.dot(np.minimum(S, M * uptime), w) / yrs
            v = E * (nu - tech.c_var) - M * 1000.0 * k_annual
            if v > best[1]:
                best = (M, v, E / (M * H) if M else 0.0)
    return best[1] / E_ai, best[0], best[2]


def alt_loads():
    """Other interruptible loads for the surplus of the islanded plant."""
    r = E0.wacc
    crf = lambda n: r / (1 - (1 + r) ** -n)
    rows = []
    b = pd.read_csv(os.path.join(RES, "base_results.csv")).set_index(["tech", "config"])
    for tech in (ipwr(), fhr()):
        hr = hourly_record(tech)
        d_btc = b.loc[(tech.name, "AI-I"), "lcai"] - b.loc[(tech.name, "AI+BTC-I"), "lcai"]
        c = b.loc[(tech.name, "AI+BTC-I")]
        rows.append(dict(tech=tech.name, load="Bitcoin mining (full model)", capex_per_kw=(MI0.k_asic + MI0.k_infra) / 1e3, price=np.nan,
                         nu=np.nan, k_annual=np.nan, credit=d_btc, M=c["M"], cf=c["mine_cf"]))
        # electrolytic hydrogen: installed cost, specific consumption and hydrogen value at the plant gate
        for capex in (1000.0, 2000.0):
            for kwh_per_kg in (52.0,):
                k_annual = capex * (crf(20) + 0.04)
                for h2 in (1.5, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0):
                    nu = h2 / (kwh_per_kg / 1000.0)
                    cr, M, cf = _generic_credit(tech, hr, nu, k_annual)
                    rows.append(dict(tech=tech.name, load="Electrolytic hydrogen", capex_per_kw=capex, price=h2, nu=nu,
                                     k_annual=k_annual, credit=cr, M=M, cf=cf))
                # hydrogen value at which electrolysis equals mining
                lo, hi = 0.5, 20.0
                for _ in range(50):
                    mid = 0.5 * (lo + hi)
                    cr = _generic_credit(tech, hr, mid / (kwh_per_kg / 1000.0), k_annual)[0]
                    lo, hi = (mid, hi) if cr < d_btc else (lo, mid)
                rows.append(dict(tech=tech.name, load="Electrolytic hydrogen: value equal to mining", capex_per_kw=capex,
                                 price=0.5 * (lo + hi), nu=0.5 * (lo + hi) / (kwh_per_kg / 1000.0), k_annual=k_annual, credit=d_btc,
                                 M=np.nan, cf=np.nan))
    save(pd.DataFrame(rows), "rev_altloads.csv")
    # generic map (iPWR): credit against net revenue and annual fixed cost
    tech = ipwr(); hr = hourly_record(tech)
    rows = []
    for nu in (20, 30, 40, 50, 60, 80, 100, 120, 150, 200, 300):
        for k in (50, 100, 150, 200, 300, 400, 600, 800, 1200):
            cr, M, cf = _generic_credit(tech, hr, float(nu), float(k))
            rows.append(dict(nu=nu, k_annual=k, credit=cr, M=M, cf=cf))
    pd.DataFrame(rows).to_csv(os.path.join(RES, "rev_altloads_map.csv"), index=False)


# ----------------------------------------------------------------------------------------------
def grid_params():
    """Grid parameters of regime G (grid-backed AI supply, with and without a mine)."""
    rows = []
    for tech in (ipwr(), fhr()):
        hr = hourly_record(tech)
        P = paths(MI0, tech.life)
        C, c = tech.cap, tech.cap_mod
        cf = std_configs(tech, MST[tech.name])
        cases = [("Base case", {}, {}),
                 ("Import adder 20 USD/MWh", dict(tau_g=20.0), {}), ("Import adder 30 USD/MWh", dict(tau_g=30.0), {}),
                 ("Import adder 50 USD/MWh", dict(tau_g=50.0), {}),
                 ("Export fee 5 USD/MWh", dict(tau_x=5.0), {}), ("Export fee 10 USD/MWh", dict(tau_x=10.0), {}),
                 ("Standby charge 25 USD/kW-yr", dict(standby=25.0), {}), ("Standby charge 100 USD/kW-yr", dict(standby=100.0), {}),
                 ("Firm backup of two modules (150 MW)", {}, dict(G=2 * c, g_contract=2 * c)),
                 ("Firm backup of the whole plant (300 MW)", {}, dict(G=C, g_contract=C)),
                 ("Imports up to 300 MW with the standby charge on one module (submitted version)", {}, dict(G=C)),
                 ("Interconnection 75 USD/kW", dict(k_ic=75.0), {}), ("Interconnection 300 USD/kW", dict(k_ic=300.0), {}),
                 ("Interconnection 500 USD/kW", dict(k_ic=500.0), {}),
                 ("No exports (import-only connection of 75 MW)", {}, dict(X=0.0)),
                 ("All high together (adder 50, fee 10, standby 100 on 300 MW, interconnection 500)",
                  dict(tau_g=50.0, tau_x=10.0, standby=100.0, k_ic=500.0), dict(G=C, g_contract=C))]
        for label, ekw, ckw in cases:
            econ = replace(E0, **ekw)
            a = expected(tech, replace(cf["AI-G"], **ckw), econ, MI0, hr, P)
            s = expected(tech, replace(cf["AI+BTC-G"], **ckw), econ, MI0, hr, P)
            rows.append(dict(tech=tech.name, case=label, lcai_AI_G=a["lcai"], lcai_C_G=s["lcai"], credit_G=a["lcai"] - s["lcai"],
                             E_imp=a["E_imp"], E_bak=a["E_bak"], E_exp=a["E_exp"]))
    save(pd.DataFrame(rows), "rev_grid_params.csv")


# ----------------------------------------------------------------------------------------------
def finance():
    """Investment tax credit on different bases, production tax credit and mid-life refurbishment
    (grid-backed and islanded AI supply)."""
    rows = []
    r = E0.wacc
    for tech in (ipwr(), fhr()):
        hr = hourly_record(tech)
        P = paths(MI0, tech.life)
        cf = std_configs(tech, MST[tech.name])
        phi = capex_pv_factor(tech.t_con, r)
        P_kw = tech.cap * 1000.0
        for k in ("AI-G", "AI-I", "AI+BTC-I"):
            base = expected(tech, cf[k], E0, MI0, hr, P)
            pvE = base["pv_E_ai"]
            def add(label, d_pv):
                rows.append(dict(tech=tech.name, config=k, case=label, lcai=base["lcai"] + d_pv / pvE, lcoe=base["lcoe"] + d_pv / base["pv_E_avail"]))
            add("Base case (no credit)", 0.0)
            add("Investment credit 30 % of capital including interest during construction (as in the article)", -0.30 * tech.occ * P_kw * phi)
            add("Investment credit 30 % of overnight cost", -0.30 * tech.occ * P_kw)
            add("Investment credit 30 % of overnight cost, monetised at 90 %", -0.27 * tech.occ * P_kw)
            add("Investment credit 40 % of overnight cost", -0.40 * tech.occ * P_kw)
            d10 = sum((1 + r) ** -(y - 0.5) for y in range(1, 11))
            add("Production credit 30 USD/MWh for 10 years (all generation)", -30.0 * base["E_gen"] * d10)
            add("Production credit 30 USD/MWh for 10 years (available energy)", -30.0 * base["E_avail"] * d10)
            add("Refurbishment of 10 % of overnight cost in year 20", 0.10 * tech.occ * P_kw * (1 + r) ** -20)
            add("Refurbishment of 20 % of overnight cost in year 20", 0.20 * tech.occ * P_kw * (1 + r) ** -20)
        rows.append(dict(tech=tech.name, config="-", case="Factor from the start of operation to the investment decision",
                         lcai=(1 + r) ** -tech.t_con, lcoe=phi))
    save(pd.DataFrame(rows), "rev_finance.csv")


# ----------------------------------------------------------------------------------------------
def drift():
    """Mining credit in the islanded shared design against the drift of the long-run frontier netback, its
    dispersion and its persistence; four-yearly slumps of the netback."""
    rows = []
    for tech in (ipwr(), fhr()):
        hr = hourly_record(tech)
        cf = std_configs(tech, MST[tech.name])
        ai = expected(tech, cf["AI-I"], E0, MI0, hr)["lcai"]
        tab = flow_table(tech, cf["AI+BTC-I"], E0, MI0, hr)
        for d in (0.0, -0.01, -0.02, -0.03, -0.04, -0.05, -0.06, -0.08, 0.01):
            mi = replace(MI0, drift=d)
            P = paths(mi, tech.life)
            fixed = expected(tech, cf["AI+BTC-I"], E0, mi, hr, P, table=tab)
            dl = ai - fixed["_lcai"]
            opt = best_M(tech, cf["AI+BTC-I"], E0, mi, hr, P)
            rows.append(dict(tech=tech.name, drift=d, credit_fixed_M=dl.mean(), p05=np.quantile(dl, .05), p95=np.quantile(dl, .95),
                             p_positive=(dl > 0).mean(), credit_opt_M=ai - opt["lcai"], M_opt=opt["M"],
                             netback_year20=mi.rbar * np.exp(20 * d), netback_year40=mi.rbar * np.exp(40 * d)))
            print(rows[-1], flush=True)
    save(pd.DataFrame(rows), "rev_drift.csv")

    rows = []
    for tech in (ipwr(), fhr()):
        hr = hourly_record(tech)
        cf = std_configs(tech, MST[tech.name])
        ai = expected(tech, cf["AI-I"], E0, MI0, hr)["lcai"]
        for sig in (0.0, 0.2, 0.4, 0.6):
            for rho in (0.0, 0.5, 0.8):
                mi = replace(MI0, sigma=sig, rho=rho)
                P = paths(mi, tech.life)
                o = best_M(tech, cf["AI+BTC-I"], E0, mi, hr, P)
                rows.append(dict(tech=tech.name, sigma=sig, rho=rho, credit=ai - o["lcai"], M=o["M"],
                                 mean_netback=np.mean([p.mean() for p in P])))
    save(pd.DataFrame(rows), "rev_sigma_rho.csv")

    rows = []
    for tech in (ipwr(), fhr()):
        hr = hourly_record(tech)
        cf = std_configs(tech, MST[tech.name])
        ai = expected(tech, cf["AI-I"], E0, MI0, hr)["lcai"]
        tab = flow_table(tech, cf["AI+BTC-I"], E0, MI0, hr)
        P = paths(MI0, tech.life)
        def run(mod, label):
            outs = [evaluate(tech, cf["AI+BTC-I"], E0, MI0, table=tab, RF=mod(rf.copy())) for rf in P]
            d = ai - np.array([o["lcai"] for o in outs])
            rows.append(dict(tech=tech.name, case=label, d_mean=d.mean(), d_p05=np.quantile(d, .05), d_p95=np.quantile(d, .95),
                             p_positive=(d > 0).mean()))
        run(lambda rf: rf, "Base")
        def slump(depth1, depth2, first):
            def f(rf):
                for y in range(first, len(rf), 4):
                    rf[y] *= depth1
                    if y + 1 < len(rf):
                        rf[y + 1] *= depth2
                return rf
            return f
        run(slump(0.6, 0.8, 2), "Slump every four years (netback 40 % lower, then 20 % lower)")
        run(slump(0.5, 0.5, 2), "Slump every four years (netback 50 % lower for two years)")
        def floor(level):
            def f(rf):
                return np.minimum(rf, level)
            return f
        run(floor(200.0), "No bull markets (netback capped at 200 USD/MWh)")
        run(floor(150.0), "Netback never above its long-run median (150 USD/MWh)")
    save(pd.DataFrame(rows), "rev_stress.csv")


# ----------------------------------------------------------------------------------------------
def drift_uncertain():
    """Mining credit of the islanded shared design when the drift of the netback is uncertain: each of the 500
    netback paths has its own drift, drawn from the triangular distribution of the Monte Carlo analysis
    (-6 % per year to zero, mode zero); the other inputs keep their central values. The credit is given for the
    mine of the base case and for the capacity that maximises the expected net present value under this
    uncertainty."""
    rows = []
    for tech in (ipwr(), fhr()):
        hr = hourly_record(tech)
        cf = std_configs(tech, MST[tech.name])
        ai = expected(tech, cf["AI-I"], E0, MI0, hr)["lcai"]
        d = np.random.default_rng(SEED + 7).triangular(-0.06, 0.0, 0.0, size=N_PATHS)
        P = [rf * np.exp(di * np.arange(len(rf))) for rf, di in zip(paths(MI0, tech.life), d)]
        fixed = expected(tech, cf["AI+BTC-I"], E0, MI0, hr, P)
        opt = best_M(tech, cf["AI+BTC-I"], E0, MI0, hr, P)
        dl_f, dl_o = ai - fixed["_lcai"], ai - opt["_lcai"]
        rows.append(dict(tech=tech.name, drift_mean=d.mean(), M_base=cf["AI+BTC-I"].M, credit_base_M=dl_f.mean(), p05_base_M=np.quantile(dl_f, .05),
                         p95_base_M=np.quantile(dl_f, .95), p_positive_base_M=(dl_f > 0).mean(), M_opt=opt["M"], credit_opt_M=dl_o.mean(),
                         p05_opt_M=np.quantile(dl_o, .05), p95_opt_M=np.quantile(dl_o, .95), p_positive_opt_M=(dl_o > 0).mean()))
        print(rows[-1], flush=True)
    save(pd.DataFrame(rows), "rev_drift_uncertain.csv")


# ----------------------------------------------------------------------------------------------
def staged():
    """AI load that reaches its contracted level in three years (25, 50, 75 % in years 1 to 3), islanded
    plant. Responses: (a) the whole plant at the start; (b) the same with a mine (enlarged first vintage);
    (c) modules built in stages so that the N-1 capacity follows the load (2, 3 and 4 modules); (d) both."""
    rows = []
    r = E0.wacc
    ramp = [0.25, 0.50, 0.75]
    n_by_year = [2, 3, 4]                                  # modules in operation in years 1, 2, 3 (4 afterwards)
    for tech in (ipwr(), fhr()):
        T, C, c = tech.life, tech.cap, tech.cap_mod
        P = paths(MI0, T)
        A = annuity(r, T)
        hr4 = hourly_record(tech)
        hrn = {n: hourly_record(replace(tech, n_mod=n)) for n in (2, 3)}
        hrn[4] = hr4
        fr = np.ones(T); fr[:3] = ramp
        Mlater = MST[tech.name]["I"]

        def run(stage, M1):
            Mby = np.full(T, float(Mlater if M1 is not None else 0.0))
            if M1 is not None:
                Mby[:MI0.L] = M1
            tabs, cache = [], {}
            for y in range(T):
                n = n_by_year[y] if (stage and y < 3) else 4
                key = (n, fr[y], Mby[y])
                if key not in cache:
                    cache[key] = flow_table(replace(tech, n_mod=n), Config("x", (C - c) * fr[y], Mby[y], 0.0, 0.0), E0, MI0, hrn[n])
                tabs.append(cache[key])
            cfg = Config("ramp", C - c, float(Mby.max()), 0.0, 0.0)
            outs = [evaluate(tech, cfg, E0, MI0, RF=rf, tables_by_year=tabs, M_by_year=Mby) for rf in (P if Mby.max() > 0 else P[:1])]
            lcai = np.mean([o["lcai"] for o in outs]); pvE = outs[0]["pv_E_ai"]
            if stage:
                # modules 3 and 4 enter operation one and two years later: their capital is spent later and their
                # fixed O&M starts later (same end of life as the plant)
                o = outs[0]
                cap_mod = o["pv_capex"] / 4.0
                d_cap = cap_mod * ((1 + r) ** -1 - 1) + cap_mod * ((1 + r) ** -2 - 1)
                fom_mod = tech.fom * c * 1000.0
                d_fom = -fom_mod * ((1 + r) ** -0.5) - fom_mod * ((1 + r) ** -0.5 + (1 + r) ** -1.5)
                lcai += (d_cap + d_fom) / pvE
            return lcai

        base_flat = expected(tech, Config("AI-I", C - c, 0, 0, 0), E0, MI0, hr4, P)["lcai"]
        a = run(False, None)
        b = min(run(False, M1) for M1 in np.arange(Mlater, 201, 30.0))
        cst = run(True, None)
        dst = min(run(True, M1) for M1 in np.arange(Mlater, 201, 30.0))
        rows.append(dict(tech=tech.name, lcai_no_ramp=base_flat, lcai_ramp=a, lcai_ramp_mine=b, lcai_ramp_staged=cst,
                         lcai_ramp_staged_mine=dst))
        print(rows[-1], flush=True)
    save(pd.DataFrame(rows), "rev_staged.csv")


if __name__ == "__main__":
    names = sys.argv[1:] or ["comparators", "tenor", "reliability", "fuel", "ai_peak", "alt_loads", "grid_params", "finance",
                             "drift", "drift_uncertain", "staged"]
    t0 = time.time()
    for name in names:
        globals()[name]()
        print(name, "finished in", round(time.time() - t0), "s", flush=True)
