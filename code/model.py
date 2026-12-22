"""
model.py - techno-economic model of a co-located SMR / AI data-centre / Bitcoin-mining energy hub.

Units: MW, MWh, USD (constant 2025), hours. One 'representative operating year' is simulated at
hourly resolution (possibly several concatenated years, to average over outage realisations and
price years) and embedded in a discounted cash-flow model over the plant's economic life.
"""
from dataclasses import dataclass, replace, asdict
import numpy as np
from scipy.signal import lfilter
from scipy.stats import binom

H = 8760


# ----------------------------------------------------------------------------------------------
# Parameters
# ----------------------------------------------------------------------------------------------
@dataclass
class Tech:
    name: str
    occ: float            # overnight capital cost, $/kWe
    fom: float            # fixed O&M, $/kW-yr
    vom: float            # variable O&M, $/MWh
    fuel: float           # fuel, $/MWh
    t_con: float          # construction time, years
    for_: float           # forced outage rate (fraction of time)
    planned_days: float   # planned outage per module, days per cycle
    eff: float            # net thermal efficiency
    cycle_months: int = 24
    mttr: float = 120.0   # mean time to repair, h
    n_mod: int = 4
    cap_mod: float = 75.0  # MWe net per module
    life: int = 40        # economic life, years
    decom_frac: float = 0.10
    kappa: float = 1.0    # share of the fuel cost that is avoided when output is reduced
    cc_rate: float = 0.0  # common-cause (site-wide) outages per year; 0 = none (base case)
    cc_mttr: float = 48.0  # mean duration of a common-cause outage, h

    @property
    def cap(self):
        return self.n_mod * self.cap_mod

    @property
    def c_var(self):
        """Marginal (avoidable) cost of an extra MWh, $/MWh."""
        return self.vom + self.kappa * self.fuel


@dataclass
class Econ:
    wacc: float = 0.07
    ai_price: float = 100.0      # reference AI PPA price, $/MWh
    tau_x: float = 2.0           # export fee/loss, $/MWh
    tau_g: float = 10.0          # import network adder, $/MWh
    c_backup: float = 250.0      # on-site backup generation (diesel), $/MWh
    voll: float = 5000.0         # unserved AI energy, $/MWh (not reached in practice)
    standby: float = 50.0        # grid standby charge, $/kW-yr on contracted backup capacity
    k_ic: float = 150.0          # grid interconnection capex, $/kW
    price_scale: float = 1.0     # multiplier on wholesale prices
    itc: float = 0.0             # investment tax credit on nuclear capex (fraction)


@dataclass
class Mining:
    rbar: float = 150.0          # long-run median gross revenue of a frontier ASIC, $/MWh
    sigma: float = 0.40          # stationary sd of log frontier netback (annual)
    rho: float = 0.5             # annual autocorrelation
    g: float = 0.20              # efficiency-progress rate = decay of a machine's netback, 1/yr
    L: int = 5                   # ASIC replacement interval, years
    cls_ratio: float = 0.95      # netback of the purchased class relative to the frontier
    k_asic: float = 1.30e6       # ASIC capex, $/MW (frontier-value class)
    k_infra: float = 0.70e6      # site infrastructure, $/MW
    theta: float = 0.5           # elasticity of ASIC price to the frontier netback at purchase
    fom: float = 25.0            # mining fixed O&M, $/kW-yr
    pool_fee: float = 0.015
    pue: float = 1.04            # mining auxiliary/cooling overhead
    uptime: float = 0.97
    infra_life: int = 20
    intra_sd: float = 0.25       # sd of within-year daily hashprice variation (log)
    r_thr: float = 100.0         # reinvestment threshold on the frontier netback, $/MWh
    drift: float = 0.0           # logarithmic drift of the long-run frontier netback, 1/yr (0 = stationary)


def ipwr():
    return Tech("iPWR", occ=8800, fom=150, vom=2.9, fuel=12.1, t_con=55 / 12, for_=0.03,
                planned_days=14, eff=0.31)


def fhr():
    return Tech("FHR", occ=8800, fom=165, vom=2.9, fuel=18.0, t_con=60 / 12, for_=0.04,
                planned_days=10, eff=0.42)


# ----------------------------------------------------------------------------------------------
# Hourly building blocks
# ----------------------------------------------------------------------------------------------
def planned_schedule(tech, years=1):
    """Modules in planned outage, by hour (boolean array, modules x hours): staggered outages, half of
    the modules per year for a 24-month cycle, in alternating spring and autumn windows."""
    n = tech.n_mod
    T = H * years
    out = np.zeros((n, T), dtype=bool)
    per_year = n * 12.0 / tech.cycle_months          # modules in planned outage each year
    dur = int(round(tech.planned_days * 24))
    k = 0
    for y in range(years):
        cnt = int(round(per_year * (y + 1))) - int(round(per_year * y))
        for j in range(cnt):
            # alternate spring (day ~80) and autumn (day ~285) windows, staggered back-to-back
            season = j % 2
            slot = j // 2
            start = y * H + (80 if season == 0 else 285) * 24 + slot * dur
            out[k % n, start:start + dur] = True
            k += 1
    return out


def availability_states(tech, years=1):
    """Exact distribution of the available capacity in each hour, as a list of (capacity, probability)
    pairs of hourly arrays. Planned outages are scheduled; each module that is not in planned outage is
    in forced outage with probability for_, independently of the others (stationary two-state Markov
    process), so that the number of modules in forced outage is binomial. Optional common-cause
    outages (cc_rate per year, mean duration cc_mttr) take the whole plant out. Because the dispatch
    separates by hour, weighting the hourly dispatch by these probabilities gives the expected flows
    without sampling error."""
    n_up = tech.n_mod - planned_schedule(tech, years).sum(axis=0)
    p_cc = tech.cc_rate * tech.cc_mttr / (H + tech.cc_rate * tech.cc_mttr)
    out = []
    for k in range(tech.n_mod + 1):
        w = binom.pmf(k, n_up, tech.for_) * (1.0 - p_cc)
        if w.max() > 0:
            out.append((np.clip(n_up - k, 0, None) * tech.cap_mod, w))
    if p_cc > 0:
        out.append((np.zeros(H * years), np.full(H * years, p_cc)))
    return out


def availability(tech, rng, years=1):
    """One simulated realisation of the available capacity (MW) per hour: scheduled planned outages
    plus forced outages (two-state Markov process per module, started in its stationary state) and
    optional common-cause outages. Used for event statistics and illustrations; the expected flows
    are computed from availability_states()."""
    n = tech.n_mod
    T = H * years
    up = ~planned_schedule(tech, years)
    if tech.for_ > 0:
        mttf = tech.mttr * (1 - tech.for_) / tech.for_
        for i in range(n):
            if rng.random() < tech.for_:               # under repair at the start
                d = rng.exponential(tech.mttr)
                up[i, :int(min(T, d))] = False
                t = d + rng.exponential(mttf)
            else:
                t = rng.exponential(mttf)
            while t < T:
                d = rng.exponential(tech.mttr)
                a, b = int(t), int(min(T, t + d))
                up[i, a:b] = False
                t += d + rng.exponential(mttf)
    if tech.cc_rate > 0:
        t = rng.exponential(H / tech.cc_rate)
        while t < T:
            d = rng.exponential(tech.cc_mttr)
            up[:, int(t):int(min(T, t + d))] = False
            t += d + rng.exponential(H / tech.cc_rate)
    return up.sum(axis=0) * tech.cap_mod


def ai_profile(rng, lf=0.80, diurnal=0.05, seasonal=0.03, sigma=0.05, rho=0.97, years=1):
    """AI campus load as a fraction of contracted peak (mean = lf, capped at 1)."""
    T = H * years
    h = np.arange(T)
    hod, doy = h % 24, (h // 24) % 365
    base = diurnal * np.sin(2 * np.pi * (hod - 9) / 24) - seasonal * np.cos(2 * np.pi * (doy - 15) / 365)
    e = rng.normal(size=T) * sigma * np.sqrt(1 - rho ** 2)
    e[0] = rng.normal() * sigma
    ar = lfilter([1.0], [1.0, -rho], e)
    x = base + ar
    shift = lf
    for _ in range(40):
        y = np.clip(shift + x, 0.30, 1.0)
        shift += lf - y.mean()
    return np.clip(shift + x, 0.30, 1.0)


def intra_year_profile(rng, sd=0.25, years=1):
    """Daily multiplicative hashprice profile within a year (mean 1), expanded to hours."""
    nd = 365 * years
    e = rng.normal(size=nd) * np.sqrt(1 - 0.98 ** 2)
    e[0] = rng.normal()
    x = lfilter([1.0], [1.0, -0.98], e)
    f = np.exp(sd * x)
    f /= f.mean()
    return np.repeat(f, 24)


def dispatch(avail, load, price, nu, M, X, G, c_var, econ, b1_cap=0.0, b1_cost=0.0, series=False, w=None):
    """Closed-form optimal hourly dispatch (see SI for the equivalent LP).
    avail, load, price, nu: arrays (MW, MW, $/MWh, $/MWh); M: mining capacity (MW, effective);
    X: export limit (MW); G: import limit for AI shortfalls (MW).
    b1_cap/b1_cost: optional tier-1 firming resource used before grid imports and emergency
    generation (on-site gas backup, or curtailment of flexible AI load).
    w: optional probability weight of each hour (see availability_states).
    Returns dict of energy totals (MWh) and money totals ($) over the simulated horizon."""
    short = np.maximum(load - avail, 0.0)
    b1 = np.minimum(short, b1_cap)
    rest = short - b1
    g = np.minimum(rest, G)
    g = np.where(price + econ.tau_g <= econ.c_backup, g, 0.0)
    b = rest - g
    gen_ai = load - short
    S = avail - gen_ai
    px = price - econ.tau_x
    mine_ok = nu > c_var
    exp_ok = px > c_var
    mine_first = nu >= px
    m1 = np.where(mine_ok, np.minimum(S, M), 0.0)          # mining first
    x1 = np.where(exp_ok, np.minimum(S - m1, X), 0.0)
    x2 = np.where(exp_ok, np.minimum(S, X), 0.0)           # export first
    m2 = np.where(mine_ok, np.minimum(S - x2, M), 0.0)
    m = np.where(mine_first, m1, m2)
    x = np.where(mine_first, x1, x2)
    gen = gen_ai + m + x
    if series:
        return dict(gen_ai=gen_ai, mine=m, export=x, imp=g, backup=b, b1=b1, curtailed=avail - gen)
    tot = (lambda a: float(a.sum())) if w is None else (lambda a: float(np.dot(a, w)))
    hours = len(avail) if w is None else float(w.sum())
    return dict(E_ai=tot(load), E_ai_nuc=tot(gen_ai), E_imp=tot(g), E_bak=tot(b), E_b1=tot(b1),
                E_mine=tot(m), E_exp=tot(x), E_gen=tot(gen), E_avail=tot(avail),
                R_mine=tot(m * nu), R_exp=tot(x * px),
                C_imp=tot(g * (price + econ.tau_g)), C_bak=tot(b) * econ.c_backup,
                C_b1=tot(b1) * b1_cost, C_var=tot(gen) * c_var, hours=hours)


# ----------------------------------------------------------------------------------------------
# Mining netback paths
# ----------------------------------------------------------------------------------------------
def frontier_path(rng, T, mining, deterministic=False):
    """Annual frontier gross netback R^F_y ($/MWh), y = 0..T: log-AR(1) around the long-run
    median, which is constant in the base case (mining.drift = 0) and changes at the logarithmic
    rate mining.drift per year otherwise."""
    trend = np.exp(mining.drift * np.arange(T + 1))
    if deterministic:
        return mining.rbar * trend
    x = np.empty(T + 1)
    x[0] = rng.normal() * mining.sigma
    for y in range(1, T + 1):
        x[y] = mining.rho * x[y - 1] + np.sqrt(1 - mining.rho ** 2) * mining.sigma * rng.normal()
    return mining.rbar * np.exp(x) * trend


def machine_netback(RF, mining, T):
    """Net revenue per MWh at the meter for the installed fleet in project years 1..T, the years
    in which a new ASIC vintage is bought and the ASIC price multiplier at each purchase.
    Reinvestment rule: a new vintage is bought when the fleet is at least L years old (or absent)
    and the frontier netback observed at that date is at least r_thr; otherwise the old fleet
    keeps running (its netback keeps decaying at rate g) and the decision is revisited yearly."""
    nu = np.zeros(T)
    vint, cur = [], None
    for y in range(1, T + 1):
        d = y - 1
        if (cur is None or d - cur >= mining.L) and RF[d] >= mining.r_thr:
            cur = d
            vint.append(d)
        if cur is not None:
            age = (y - 0.5) - cur
            nu[y - 1] = RF[y] * mining.cls_ratio * np.exp(-mining.g * age) * (1 - mining.pool_fee) / mining.pue
    vint = np.array(vint, dtype=int)
    kmult = (RF[vint] / mining.rbar) ** mining.theta if len(vint) else np.array([])
    return nu, vint, kmult


# ----------------------------------------------------------------------------------------------
# Life-cycle evaluation
# ----------------------------------------------------------------------------------------------
def capex_pv_factor(t_con, r):
    """PV (at COD) of 1 $ of overnight cost spent uniformly over the construction period."""
    n = max(int(round(t_con * 12)), 1)
    j = np.arange(n)
    return np.mean((1 + r) ** ((n - j - 0.5) / 12.0))


@dataclass
class Config:
    name: str
    p_ai: float               # contracted AI peak (MW); 0 = none
    M: float                  # installed mining capacity (MW)
    X: float                  # export limit (MW)
    G: float                  # import limit for AI shortfalls (MW)
    g_contract: float = 0.0   # contracted grid backup capacity (MW) charged at 'standby'
    b1_cap: float = 0.0       # tier-1 firming resource (MW): gas backup or flexible-AI curtailment
    b1_cost: float = 0.0      # its variable cost ($/MWh)
    b1_delivers: bool = True  # True: energy is delivered to AI (gas); False: AI is curtailed
    b1_capex: float = 0.0     # $/kW
    b1_fom: float = 0.0       # $/kW-yr


NU_GRID = np.concatenate([[0.0], np.geomspace(4.0, 3000.0, 72)])
FLOW_KEYS = ("E_ai", "E_ai_nuc", "E_imp", "E_bak", "E_b1", "E_mine", "E_exp", "E_gen", "E_avail",
             "R_mine", "R_exp", "C_imp", "C_bak", "C_b1", "C_var")


def flow_table(tech, cfg, econ, mining, hourly, intra=None):
    """Annual operating flows as a function of the fleet's mean annual mining netback (NU_GRID).
    R_mine is stored divided by the netback level so that it interpolates smoothly."""
    avail = hourly["avail"]
    load = cfg.p_ai * hourly["ell"]
    price = hourly["price"] * econ.price_scale
    w = hourly.get("w")
    yrs = (len(avail) if w is None else w.sum()) / H
    if intra is None:
        intra = hourly.get("intra", np.ones(len(avail)))
    Meff = cfg.M * mining.uptime
    grid = NU_GRID if cfg.M > 0 else np.array([0.0])
    tab = {k: np.empty(len(grid)) for k in FLOW_KEYS}
    for i, nu in enumerate(grid):
        f = dispatch(avail, load, price, nu * intra, Meff, cfg.X, cfg.G, tech.c_var, econ,
                     cfg.b1_cap, cfg.b1_cost, w=w)
        for k in FLOW_KEYS:
            tab[k][i] = f[k] / yrs
        tab["R_mine"][i] = f["R_mine"] / yrs / nu if nu > 0 else 0.0
    tab["grid"] = grid
    return tab


def _interp(tab, key, nu):
    if len(tab["grid"]) == 1:
        return tab[key][0]
    return np.interp(nu, tab["grid"], tab[key])


def evaluate(tech, cfg, econ, mining, hourly=None, RF=None, intra=None, table=None,
             tables_by_year=None, M_by_year=None):
    """Life-cycle indicators for one configuration and one frontier-netback path RF (len life+1).
    Either 'hourly' (dict of arrays avail/ell/price) or a precomputed 'table' must be given.
    tables_by_year / M_by_year allow year-specific operating regimes (AI ramp-up)."""
    T, r = tech.life, econ.wacc
    if tables_by_year is None:
        if table is None:
            table = flow_table(tech, cfg, econ, mining, hourly, intra)
        tables_by_year = [table] * T
    if M_by_year is None:
        M_by_year = np.full(T, cfg.M)
    disc = (1 + r) ** -(np.arange(1, T + 1) - 0.5)
    A = disc.sum()
    has_mining = M_by_year.max() > 0
    if has_mining:
        nu_y, vint, kmult = machine_netback(RF, mining, T)
    else:
        nu_y, vint, kmult = np.zeros(T), np.array([], dtype=int), np.array([])
    if all(t is tables_by_year[0] for t in tables_by_year):          # fast path: one operating regime
        t0 = tables_by_year[0]
        ann = {k: (np.full(T, t0[k][0]) if len(t0["grid"]) == 1 else np.interp(nu_y, t0["grid"], t0[k]))
               for k in FLOW_KEYS}
    else:
        ann = {k: np.array([_interp(tables_by_year[y], k, nu_y[y]) for y in range(T)]) for k in FLOW_KEYS}
    ann["R_mine"] = ann["R_mine"] * nu_y

    # --- present values (at COD)
    P_kw = tech.cap * 1000.0
    pv_capex = tech.occ * P_kw * capex_pv_factor(tech.t_con, r) * (1 - econ.itc)
    pv_fom = tech.fom * P_kw * A
    pv_fuel_sunk = (1 - tech.kappa) * tech.fuel * (ann["E_avail"] * disc).sum()
    pv_var = (ann["C_var"] * disc).sum() + pv_fuel_sunk
    pv_decom = tech.decom_frac * tech.occ * P_kw * (1 + r) ** -T
    pv_nuc = pv_capex + pv_fom + pv_var + pv_decom

    pv_min_capex = pv_min_om = 0.0
    if has_mining:
        Mv = M_by_year[vint]                               # capacity purchased at each vintage
        pv_min_capex += (Mv * mining.k_asic * kmult * (1 + r) ** -vint.astype(float)).sum()
        Minfra = M_by_year.max()
        pv_min_capex += Minfra * mining.k_infra * (1 + 0.5 * sum((1 + r) ** -float(k)
                                                                for k in range(mining.infra_life, T, mining.infra_life)))
        pv_min_om = (M_by_year * 1000.0 * mining.fom * disc).sum()
    pv_min_rev = (ann["R_mine"] * disc).sum()

    grid_cap = max(cfg.X, cfg.G)
    pv_grid_fix = econ.k_ic * grid_cap * 1000.0 + econ.standby * cfg.g_contract * 1000.0 * A
    pv_b1_fix = cfg.b1_cap * 1000.0 * (cfg.b1_capex * (1 + 0.5 * (1 + r) ** -20.0) + cfg.b1_fom * A)
    pv_imp = ((ann["C_imp"] + ann["C_bak"] + ann["C_b1"]) * disc).sum()
    pv_exp = (ann["R_exp"] * disc).sum()

    E_del = ann["E_ai"] - (0.0 if cfg.b1_delivers else ann["E_b1"])     # AI energy actually delivered
    pv_E_ai = (E_del * disc).sum()
    pv_E_avail = (ann["E_avail"] * disc).sum()
    pv_E_mine = (ann["E_mine"] * disc).sum()

    pv_cost_total = pv_nuc + pv_min_capex + pv_min_om + pv_grid_fix + pv_b1_fix + pv_imp
    pv_coprod = pv_min_rev + pv_exp
    lcoe = (pv_capex + pv_fom + pv_decom + (tech.vom + tech.fuel) * pv_E_avail) / pv_E_avail
    out = dict(config=cfg.name, tech=tech.name, lcoe=lcoe,
               pv_nuc=pv_nuc, pv_capex=pv_capex, pv_fom=pv_fom, pv_var=pv_var,
               pv_cost_total=pv_cost_total, pv_coprod=pv_coprod,
               pv_min_net=pv_min_rev - pv_min_capex - pv_min_om,
               pv_min_rev=pv_min_rev, pv_min_capex=pv_min_capex, pv_min_om=pv_min_om,
               pv_exp=pv_exp, pv_imp=pv_imp, pv_grid_fix=pv_grid_fix, pv_b1_fix=pv_b1_fix,
               pv_E_ai=pv_E_ai, pv_E_avail=pv_E_avail, pv_E_mine=pv_E_mine, annuity=A)
    if cfg.p_ai > 0:
        out["lcai"] = (pv_cost_total - pv_coprod) / pv_E_ai          # break-even AI price
        out["npv"] = econ.ai_price * pv_E_ai - (pv_cost_total - pv_coprod)
    else:
        out["lcai"] = np.nan
        out["npv"] = pv_coprod - pv_cost_total
    out["npv_per_kw"] = out["npv"] / P_kw
    for k in ("E_ai", "E_ai_nuc", "E_imp", "E_bak", "E_b1", "E_mine", "E_exp", "E_gen", "E_avail"):
        out[k] = ann[k].mean()
    out["E_del"] = E_del.mean()
    out["util"] = out["E_gen"] / out["E_avail"]
    out["mine_cf"] = out["E_mine"] / (M_by_year.mean() * H) if has_mining else 0.0
    out["ai_nuc_share"] = out["E_ai_nuc"] / out["E_ai"] if cfg.p_ai > 0 else np.nan
    out["nu_mean"] = nu_y.mean()
    return out


def expand_states(tech, ell, price, intra, year=0, years=1, scale=1.0):
    """Hourly record of one year in which every hour appears once for each possible state of the plant,
    with its probability as weight."""
    sl = slice(year * H, (year + 1) * H)
    st = availability_states(tech, years)
    k = len(st)
    return dict(avail=np.concatenate([a[sl] for a, _ in st]), w=np.concatenate([w[sl] for _, w in st]) * scale,
                ell=np.tile(ell, k), price=np.tile(price, k), intra=np.tile(intra, k))


def make_hourly(tech, market_years, rng, lf=0.80, n_real=1, intra_sd=0.25):
    """Hourly record used for the expected annual flows: for each price year, n_real realisations of
    the AI load and of the within-year hashprice profile, each combined with every availability state
    of the plant. 'w' holds the probability weights (they sum to 8,760 times the number of price years)."""
    parts = []
    ny = len(market_years)
    for y, p in enumerate(market_years):
        for _ in range(n_real):
            ell = ai_profile(rng, lf=lf)
            intra = intra_year_profile(rng, sd=intra_sd)
            parts.append(expand_states(tech, ell, p, intra, year=y, years=ny, scale=1.0 / n_real))
    return {k: np.concatenate([q[k] for q in parts]) for k in ("avail", "w", "ell", "price", "intra")}


def wmean(hr, x):
    """Probability-weighted mean of an hourly quantity of a record built by make_hourly."""
    return float(np.dot(x, hr["w"]) / hr["w"].sum())


def std_configs(tech, M=None):
    """Scenario set for one technology.
    Grid regimes:  I = islanded;  X = export-only (non-firm) interconnection;  G = full grid
    connection (export + firm backup of one module, on which the standby charge is levied; rarer
    shortfalls beyond one module are covered by the emergency generators, as in regime I). AI is
    sized to N-1 firm capacity whenever firmness must be provided on site (I, X) and to the full
    plant when the grid provides backup (G).
    M: dict regime -> mining capacity for the shared (AI+BTC) scenarios."""
    M = M or {}
    C, c = tech.cap, tech.cap_mod
    firm = C - c
    return {
        "AI-I": Config("AI-I", firm, 0.0, 0.0, 0.0),
        "AI-X": Config("AI-X", firm, 0.0, C, 0.0),
        "AI-G": Config("AI-G", C, 0.0, C, c, g_contract=c),
        "BTC-I": Config("BTC-I", 0.0, C, 0.0, 0.0),
        "BTC-G": Config("BTC-G", 0.0, C, C, 0.0),
        "AI+BTC-I": Config("AI+BTC-I", firm, M.get("I", 0.0), 0.0, 0.0),
        "AI+BTC-X": Config("AI+BTC-X", firm, M.get("X", 0.0), C, 0.0),
        "AI+BTC-G": Config("AI+BTC-G", C, M.get("G", 0.0), C, c, g_contract=c),
        "GRID": Config("GRID", 0.0, 0.0, C, 0.0),
    }
