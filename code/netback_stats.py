"""netback_stats.py - statistics of the frontier netback that support the mining model:
annual series, level and persistence of the annual process, trend (drift) estimates with
confidence intervals and stationarity tests. Writes to ../results:

  netback_annual.csv   annual statistics of the daily frontier netback, 2016-2026
  netback_trend.csv    trend of the log netback by window and estimator, with 95 % intervals
  netback_tests.csv    unit-root and stationarity tests on the monthly log netback
  netback_ar1.csv      level, dispersion and persistence of the annual process, with bootstrap intervals

All rates are logarithmic (continuous) rates per year. Requires statsmodels.
"""
import os
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller, kpss

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
SEED = 20261221
HALVINGS = ("2016-07-09", "2020-05-11", "2024-04-20")


def load():
    hf = pd.read_csv(os.path.join(RES, "hashprice_frontier.csv"), parse_dates=["time"]).set_index("time")
    return hf


def annual(hf):
    R = hf["frontier_netback"].dropna()
    g = R.groupby(R.index.year)
    a = pd.DataFrame({"days": g.count(), "mean": g.mean(), "median": g.median(), "p25": g.quantile(.25),
                      "p75": g.quantile(.75), "min": g.min(), "max": g.max()})
    a["hashprice_mean"] = hf["hashprice"].groupby(hf.index.year).mean().reindex(a.index)
    a["eta_frontier_mean"] = hf["eta_frontier"].groupby(hf.index.year).mean().reindex(a.index)
    a["complete_year"] = a["days"] >= 365
    a.index.name = "year"
    a.to_csv(os.path.join(RES, "netback_annual.csv"))
    return a


def _block_pairs(n, block, rng):
    """Indices of a moving-block bootstrap sample of length n."""
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n - block + 1, size=nb)
    return np.concatenate([np.arange(s, s + block) for s in starts])[:n]


def trends(hf, n_boot=1000):
    """Trend of ln(netback) and of ln(hashprice): OLS on monthly means with Newey-West (HAC) standard
    errors, and median and lower-quartile regressions on weekly values with a moving-block bootstrap
    (26-week blocks)."""
    rng = np.random.default_rng(SEED)
    rows = []
    for series in ("frontier_netback", "hashprice"):
        s = np.log(hf[series].dropna())
        for start in ("2016-06", "2018-01", "2019-01", "2020-01", "2022-01", "2023-01"):
            x = s.loc[start:]
            if series == "hashprice" and start not in ("2019-01", "2020-01"):
                continue
            mth = x.resample("MS").mean()
            tm = (mth.index - mth.index[0]).days.values / 365.25
            ols = sm.OLS(mth.values, sm.add_constant(tm)).fit(cov_type="HAC", cov_kwds={"maxlags": 12})
            lo, hi = ols.conf_int()[1]
            rows.append(dict(series=series, start=start, end=str(x.index[-1].date()), estimator="OLS, monthly means (HAC)",
                             n=len(mth), slope=ols.params[1], lo=lo, hi=hi, se=ols.bse[1]))
            if series != "frontier_netback":
                continue
            wk = x.resample("W").mean().dropna()
            tw = (wk.index - wk.index[0]).days.values / 365.25
            Xw = sm.add_constant(tw)
            for q, name in ((0.5, "Median regression, weekly"), (0.25, "Lower-quartile regression, weekly")):
                est = sm.QuantReg(wk.values, Xw).fit(q=q).params[1]
                bs = []
                for _ in range(n_boot):
                    i = _block_pairs(len(wk), 26, rng)
                    try:
                        bs.append(sm.QuantReg(wk.values[i], Xw[i]).fit(q=q, max_iter=200).params[1])
                    except Exception:
                        pass
                lo, hi = np.quantile(bs, [.025, .975])
                rows.append(dict(series=series, start=start, end=str(x.index[-1].date()), estimator=name, n=len(wk),
                                 slope=est, lo=lo, hi=hi, se=np.std(bs)))
    # efficiency progress of the frontier (log rate between generation dates)
    eta = hf["eta_frontier"].dropna()
    for start in ("2019-04-01", "2020-05-01"):
        yrs = (pd.Timestamp("2026-01-01") - pd.Timestamp(start)).days / 365.25
        rows.append(dict(series="eta_frontier", start=start[:7], end="2026-01-01", estimator="Endpoint log rate", n=2,
                         slope=np.log(eta.loc["2026-01-01"] / eta.loc[start]) / yrs, lo=np.nan, hi=np.nan, se=np.nan))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(RES, "netback_trend.csv"), index=False)
    return df


def tests(hf):
    rows = []
    s = np.log(hf["frontier_netback"].dropna())
    for start in ("2018-01", "2019-01", "2020-01"):
        m = s.loc[start:].resample("MS").mean()
        for reg, label in (("c", "ADF, constant"), ("ct", "ADF, constant and trend")):
            st, p, lag, nobs, *_ = adfuller(m.values, regression=reg, autolag="AIC")
            rows.append(dict(start=start, test=label, n=len(m), statistic=st, p_value=p, lags=lag,
                             null="unit root"))
        for reg, label in (("c", "KPSS, level"), ("ct", "KPSS, trend")):
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                st, p, lag, _ = kpss(m.values, regression=reg, nlags="auto")
            rows.append(dict(start=start, test=label, n=len(m), statistic=st, p_value=p, lags=lag,
                             null="stationarity"))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(RES, "netback_tests.csv"), index=False)
    return df


def ar1(hf, n_boot=5000):
    """Level, dispersion and persistence of the annual-mean process.
    (i) direct estimates from the annual means, with a stationary bootstrap of the monthly series;
    (ii) the values implied by an AR(1) fitted to the monthly log netback."""
    rng = np.random.default_rng(SEED + 1)
    s = np.log(hf["frontier_netback"].dropna())
    rows = []
    for start, end in (("2020-01", "2025-12"), ("2020-01", "2026-05"), ("2018-01", "2025-12")):
        d = hf["frontier_netback"].dropna().loc[start:end]
        ann = np.log(d.groupby(d.index.year).mean())
        mth = s.loc[start:end].resample("MS").mean()
        dev = ann - ann.mean()
        rho_a = float((dev.values[1:] * dev.values[:-1]).sum() / (dev.values ** 2).sum())
        # monthly AR(1): x_t = c + phi x_{t-1} + e
        y, x = mth.values[1:], mth.values[:-1]
        fit = sm.OLS(y, sm.add_constant(x)).fit()
        phi, se_phi = fit.params[1], fit.bse[1]
        sig_e = np.sqrt(fit.scale)
        # implied statistics of annual means of the level (simulation of the fitted monthly process)
        mu = fit.params[0] / (1 - phi)
        n_y = 4000
        e = rng.normal(size=12 * n_y + 240) * sig_e
        z = np.empty(len(e)); z[0] = 0.0
        for t in range(1, len(e)):
            z[t] = phi * z[t - 1] + e[t]
        z = z[240:]
        am = np.log(np.exp(mu + z).reshape(n_y, 12).mean(axis=1))
        dv = am - am.mean()
        rho_impl = float((dv[1:] * dv[:-1]).sum() / (dv ** 2).sum())
        # bootstrap of the annual statistics: resample whole years of monthly deviations is not possible with
        # 6-7 years, so the monthly series is resampled in 12-month moving blocks
        m_arr = mth.values
        ny = len(m_arr) // 12
        bs_sd, bs_med, bs_rho = [], [], []
        for _ in range(n_boot):
            i = _block_pairs(ny * 12, 12, rng)
            a = np.log(np.exp(m_arr[i]).reshape(ny, 12).mean(axis=1))
            bs_sd.append(a.std(ddof=1)); bs_med.append(np.exp(np.median(a)))
            dvb = a - a.mean()
            bs_rho.append((dvb[1:] * dvb[:-1]).sum() / max((dvb ** 2).sum(), 1e-12))
        rows.append(dict(window=f"{start} to {end}", n_years=len(ann), n_months=len(mth),
                         median_annual=float(np.exp(np.median(ann))), mean_annual=float(np.exp(ann).mean()),
                         median_daily=float(d.median()),
                         median_lo=np.quantile(bs_med, .025), median_hi=np.quantile(bs_med, .975),
                         sd_log_annual=float(ann.std(ddof=1)), sd_lo=np.quantile(bs_sd, .025), sd_hi=np.quantile(bs_sd, .975),
                         rho_annual=rho_a, rho_lo=np.quantile(bs_rho, .025), rho_hi=np.quantile(bs_rho, .975),
                         phi_monthly=phi, phi_se=se_phi, sd_log_annual_implied=float(am.std(ddof=1)),
                         rho_annual_implied=rho_impl, median_implied=float(np.exp(np.median(am)))))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(RES, "netback_ar1.csv"), index=False)
    return df


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    hf = load()
    print(annual(hf).round(1).to_string())
    print(trends(hf).round(4).to_string(index=False))
    print(tests(hf).round(3).to_string(index=False))
    print(ar1(hf).round(3).T.to_string())
