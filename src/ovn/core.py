"""Overnight / intraday decomposition, statistics and cross-sectional sorts."""
import numpy as np
import pandas as pd


def components(open_, close, div, bad=None):
    """Overnight (prev close -> open, dividend counted at the open), intraday (open -> close) and close-to-close returns."""
    prev = close.shift(1)
    on = (open_ + div) / prev - 1
    idr = close / open_ - 1
    tot = (close + div) / prev - 1
    if bad:
        for x in (on, idr, tot):
            x.mask((x > bad["up"]) | (x < bad["down"]), inplace=True)
        bad_any = on.isna() & prev.notna() & open_.notna()
        idr = idr.mask(bad_any); tot = tot.mask(bad_any)
    return on, idr, tot


def nw_t(y, x=None, lags=3):
    """OLS of y on [1, x] with Newey-West standard errors; returns (alpha, beta, t_alpha)."""
    y = np.asarray(y, float)
    X = np.ones((len(y), 1)) if x is None else np.column_stack([np.ones(len(y)), np.asarray(x, float)])
    b = np.linalg.lstsq(X, y, rcond=None)[0]; e = y - X @ b
    Xe = X * e[:, None]; S = Xe.T @ Xe
    for l in range(1, lags + 1):
        g = Xe[l:].T @ Xe[:-l]; S += (1 - l / (lags + 1)) * (g + g.T)
    XX = np.linalg.inv(X.T @ X); V = XX @ S @ XX
    return b[0], (b[1] if x is not None else np.nan), b[0] / np.sqrt(V[0, 0])


def stats(r, rf=None, periods=252):
    """Compound annual return, volatility, Sharpe (excess of rf), worst drawdown for a return series."""
    r = pd.Series(r).dropna()
    ex = r - (rf.reindex(r.index).fillna(0) if rf is not None else 0)
    cum = (1 + r).cumprod(); dd = (cum / cum.cummax() - 1).min()
    ann = cum.iloc[-1] ** (periods / len(r)) - 1
    vol = r.std() * np.sqrt(periods)
    return {"ann": ann, "vol": vol, "sharpe": ex.mean() * periods / vol if vol > 0 else np.nan, "maxdd": dd, "n": len(r)}


def month_ends(index):
    s = pd.Series(index, index=index)
    return s.groupby([index.year, index.month]).max().values


def eligible(tot, dv, close, t_pos, cfg):
    """Most traded symbols at month-end position t_pos, using only data up to that day."""
    L = cfg["lookback_days"]
    w = tot.iloc[t_pos - L + 1:t_pos + 1]
    obs = w.notna().sum(); zero = (w == 0).sum() / L
    ok = (obs >= cfg["min_obs"]) & (zero <= cfg["max_zero_days"]) & (close.iloc[t_pos] >= cfg["min_price"])
    adv = dv.iloc[t_pos - L + 1:t_pos + 1].mean()[ok[ok].index]
    return adv.nlargest(cfg["universe_top"]).index


def groups(score, n):
    return pd.qcut(score.rank(method="first"), n, labels=False) + 1


def period_growth(r, t0, t1, names):
    """Per-name compounded return from the day after t0 to t1 (missing days count as 0)."""
    return (1 + r.iloc[t0 + 1:t1 + 1][names].fillna(0.0)).prod() - 1
