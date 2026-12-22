"""run_mc.py - Monte Carlo uncertainty propagation and global sensitivity analysis.

    python run_mc.py [N] [corr]

Without 'corr' the uncertain inputs are sampled independently (results in mc.csv). With 'corr' the
overnight costs of the two technologies, their construction times and the cost of capital are
sampled with positive rank correlations through a Gaussian copula, the other inputs being the same
draws (results in mc_corr.csv). In both cases the long-run frontier netback has an uncertain
logarithmic drift between -6 % per year and zero (triangular, mode zero)."""
import sys, json, time
import multiprocessing as mp
from scipy.stats import norm
import model
from common import *

model.NU_GRID = np.concatenate([[0.0], np.geomspace(5.0, 2500.0, 40)])
MST = json.load(open(os.path.join(RES, "Mstar_base.json")))
ERCOT_YEARS = BASE_YEARS["ERCOT"]
GAS = dict(b1_cap=75.0, b1_cost=50.0, b1_delivers=True, b1_capex=1800.0, b1_fom=20.0)
DRIFT = (-0.06, 0.0, 0.0)                     # triangular: low, mode, high (1/yr)
# rank correlations of the 'corr' variant; order: overnight cost iPWR, overnight cost FHR,
# construction time iPWR, construction time FHR, WACC
CORR = np.array([[1.0, 0.5, 0.6, 0.3, 0.3],
                 [0.5, 1.0, 0.3, 0.6, 0.3],
                 [0.6, 0.3, 1.0, 0.3, 0.2],
                 [0.3, 0.6, 0.3, 1.0, 0.2],
                 [0.3, 0.3, 0.2, 0.2, 1.0]])
CHOL = np.linalg.cholesky(CORR)
CORRELATED = False


def tri(rng, a, b, c):
    return rng.triangular(a, b, c)


def tri_ppf(u, a, b, c):
    """Inverse distribution function of the triangular distribution (low a, mode b, high c)."""
    fc = (b - a) / (c - a)
    return a + np.sqrt(u * (c - a) * (b - a)) if u < fc else c - np.sqrt((1 - u) * (c - a) * (c - b))


def draw(seed):
    rng = np.random.default_rng(seed)
    com = dict(wacc=tri(rng, 0.05, 0.07, 0.10), lf=tri(rng, 0.65, 0.80, 0.92),
               year=ERCOT_YEARS[rng.integers(0, len(ERCOT_YEARS))], pscale=tri(rng, 0.7, 1.0, 1.6),
               rbar=tri(rng, 90, 150, 220), g=tri(rng, 0.10, 0.20, 0.30),
               k_asic=tri(rng, 1.0, 1.3, 2.0) * 1e6, k_infra=tri(rng, 0.4, 0.7, 1.0) * 1e6)
    RF = None
    z_path = rng.normal(size=41)                                   # shocks of the netback path
    intra = intra_year_profile(rng)
    ell = ai_profile(rng, lf=com["lf"])
    price = MK["ERCOT"][com["year"]]
    spec = {
        "iPWR": dict(occ=8800 * np.exp(0.25 * rng.normal()), fom=tri(rng, 130, 150, 238), fuel=tri(rng, 11.0, 12.1, 13.3),
                     vom=tri(rng, 2.4, 2.9, 3.1), t_con=tri(rng, 43, 55, 71) / 12, for_=tri(rng, 0.015, 0.03, 0.06)),
        "FHR": dict(occ=8800 * np.exp(0.40 * rng.normal()), fom=tri(rng, 130, 165, 290), fuel=tri(rng, 13.0, 18.0, 30.0),
                    vom=tri(rng, 2.4, 2.9, 3.1), t_con=tri(rng, 43, 60, 84) / 12, for_=tri(rng, 0.02, 0.04, 0.12)),
    }
    com["drift"] = np.random.default_rng(seed + 10_000_000).triangular(*DRIFT)
    if CORRELATED:
        z = CHOL @ np.random.default_rng(seed + 20_000_000).normal(size=5)
        u = norm.cdf(z)
        spec["iPWR"]["occ"] = 8800 * np.exp(0.25 * z[0]); spec["FHR"]["occ"] = 8800 * np.exp(0.40 * z[1])
        spec["iPWR"]["t_con"] = tri_ppf(u[2], 43, 55, 71) / 12; spec["FHR"]["t_con"] = tri_ppf(u[3], 43, 60, 84) / 12
        com["wacc"] = tri_ppf(u[4], 0.05, 0.07, 0.10)
    mining = Mining(rbar=com["rbar"], g=com["g"], k_asic=com["k_asic"], k_infra=com["k_infra"], drift=com["drift"])
    econ = Econ(wacc=com["wacc"], price_scale=com["pscale"])
    # netback path: log-AR(1) around the drifting median
    x = np.empty(41)
    x[0] = z_path[0] * mining.sigma
    for y in range(1, 41):
        x[y] = mining.rho * x[y - 1] + np.sqrt(1 - mining.rho ** 2) * mining.sigma * z_path[y]
    RF = mining.rbar * np.exp(x + mining.drift * np.arange(41))
    out = dict(seed=seed, **com, rf_mean=RF.mean())
    for name, base in (("iPWR", ipwr()), ("FHR", fhr())):
        tech = replace(base, **spec[name])
        hr = expand_states(tech, ell, price, intra)            # expected flows over the availability states
        C, c = tech.cap, tech.cap_mod
        cf = std_configs(tech, MST[name])
        cf["AI-B"] = Config("AI-B", C, 0, 0, 0, **GAS)
        cf["AI+BTC-B"] = Config("AI+BTC-B", C, 50.0, 0, 0, **GAS)
        for k, v in spec[name].items():
            out[f"{name}_{k}"] = v
        out[f"{name}_avail"] = wmean(hr, hr["avail"]) / C
        for k, cfg in cf.items():
            o = evaluate(tech, cfg, econ, mining, hourly=hr, RF=RF)
            out[f"{name}_lcoe"] = o["lcoe"]
            out[f"{name}_{k}"] = o["lcai"] if cfg.p_ai > 0 else o["npv_per_kw"]
            if k == "AI+BTC-I":
                out[f"{name}_pvmin_I"] = (o["pv_min_net"] - (tech.c_var) * o["pv_E_mine"]) / (tech.cap * 1000)
    return out


def _init(flag):
    global CORRELATED
    CORRELATED = flag


if __name__ == "__main__":
    args = sys.argv[1:]
    corr = "corr" in args
    nums = [a for a in args if a.isdigit()]
    N = int(nums[0]) if nums else 5000
    t0 = time.time()
    with mp.Pool(2, initializer=_init, initargs=(corr,)) as pool:
        rows = pool.map(draw, range(1000, 1000 + N), chunksize=25)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(RES, "mc_corr.csv" if corr else "mc.csv"), index=False)
    print("MC done", N, "correlated" if corr else "independent", round(time.time() - t0), "s")
    print(df[[c for c in df.columns if "lco" in c or "AI" in c]].describe().round(1).T.to_string())
