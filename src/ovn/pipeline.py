"""Run the pre-registered overnight-vs-intraday tests and write reports/metrics.json, CSVs and figures."""
import json, os, pickle
import numpy as np
import pandas as pd
import yaml
from ovn.core import components, nw_t, stats, month_ends, eligible, groups, period_growth

CFG = yaml.safe_load(open("configs/default.yaml"))


def panels():
    if os.path.exists("data/panels.pkl"):
        return pickle.load(open("data/panels.pkl", "rb"))
    p = pd.read_parquet("data/daily.parquet"); p["d"] = pd.to_datetime(p["d"])
    close = p.pivot_table(index="d", columns="symbol", values="close").sort_index()
    n = close.notna().sum(axis=1); med = n.rolling(21, center=True, min_periods=5).median()
    close = close[n >= 0.5 * med]                     # drop holiday-only print days
    open_ = p.pivot_table(index="d", columns="symbol", values="open").reindex_like(close)
    vol = p.pivot_table(index="d", columns="symbol", values="volume").reindex_like(close)
    v = pd.read_parquet("data/divs.parquet"); v["d"] = pd.to_datetime(v["d"])
    div = v.pivot_table(index="d", columns="symbol", values="amount", aggfunc="sum").reindex(index=close.index, columns=close.columns).fillna(0.0)
    on, idr, tot = components(open_, close, div, CFG["bad_print"])
    dv = (close * vol).astype("float32")
    out = (on.astype("float32"), idr.astype("float32"), tot.astype("float32"), dv, close.astype("float32"))
    pickle.dump(out, open("data/panels.pkl", "wb"), protocol=4)
    return out


def etf_part(on, idr, tot, rf):
    res = {}; daily = {}
    for e in CFG["etfs"]:
        d = pd.DataFrame({"on": on[e], "id": idr[e], "tot": tot[e]}).dropna()
        r = rf.reindex(d.index).fillna(0)
        x = {"days": len(d), "start": str(d.index[0].date())}
        for k in ["on", "id", "tot"]:
            s = stats(d[k], r); s["mean_bp"] = d[k].mean() * 1e4; s["log_share"] = np.log1p(d[k]).sum()
            x[k] = s
        tl = x["tot"]["log_share"]
        x["on"]["log_share"] /= tl; x["id"]["log_share"] /= tl; x["tot"]["log_share"] = 1.0
        a, _, t = nw_t((d["on"] - d["id"]).values, lags=CFG["nw_lags_daily"]); x["diff_bp"] = a * 1e4; x["diff_t"] = t
        _, _, ton = nw_t(d["on"].values, lags=CFG["nw_lags_daily"]); _, _, tid = nw_t(d["id"].values, lags=CFG["nw_lags_daily"])
        x["on_t"] = ton; x["id_t"] = tid
        x["costs"] = {}
        for c in CFG["cost_bps_per_side"]:
            cc = 2 * c / 1e4
            x["costs"][str(c)] = {"overnight": stats(d["on"] - cc, r), "intraday": stats(d["id"] - cc, r)}
        x["eras"] = {}
        for name, (s0, s1) in CFG["periods"].items():
            q = d.loc[s0:s1]
            x["eras"][name] = {"on_ann": stats(q["on"])["ann"], "id_ann": stats(q["id"])["ann"], "tot_ann": stats(q["tot"])["ann"],
                               "on_sharpe": stats(q["on"], r)["sharpe"], "id_sharpe": stats(q["id"], r)["sharpe"]}
        wd = d.index.dayofweek
        x["monday_on_bp"] = d.loc[wd == 0, "on"].mean() * 1e4; x["other_on_bp"] = d.loc[wd != 0, "on"].mean() * 1e4
        big = d["tot"].abs() > d["tot"].abs().quantile(0.95)
        x["calm_days"] = {"on_bp": d.loc[~big, "on"].mean() * 1e4, "id_bp": d.loc[~big, "id"].mean() * 1e4}
        res[e] = x; daily[e] = d
    return res, daily


def cross_section(on, idr, tot, dv, close):
    idx = tot.index
    me = [d for d in month_ends(idx) if pd.Timestamp(CFG["start"]) + pd.DateOffset(months=13) <= d <= pd.Timestamp(CFG["end"])]
    pos = {d: idx.get_loc(d) for d in me}
    n = CFG["n_groups"]; L = CFG["lookback_days"]; c = CFG["cs_cost_bps_per_side"] / 1e4
    lon = np.log1p(on)
    rows, prev = [], {}
    stocks = [s for s in tot.columns if s not in CFG["etfs"]]
    tot_s, dv_s, cl_s = tot[stocks], dv[stocks], close[stocks]
    for a, b in zip(me[:-1], me[1:]):
        ta, tb = pos[a], pos[b]
        names = list(eligible(tot_s, dv_s, cl_s, ta, CFG))
        score = lon.iloc[ta - L + 1:ta + 1][names].sum()
        g = groups(score, n)
        gon = period_growth(on, ta, tb, names); gid = period_growth(idr, ta, tb, names); gtot = period_growth(tot, ta, tb, names)
        row = {"month": b, "all_on": gon.mean(), "all_id": gid.mean(), "all_tot": gtot.mean()}
        for q in range(1, n + 1):
            mem = list(g[g == q].index)
            old = prev.get(q, set()); turn = 1.0 if not old else len(set(mem) - old) / max(len(mem), 1); prev[q] = set(mem)
            row[f"q{q}_on"] = gon[mem].mean(); row[f"q{q}_id"] = gid[mem].mean(); row[f"q{q}_tot"] = gtot[mem].mean()
            row[f"q{q}_cost"] = 2 * turn * c; row[f"q{q}_score"] = float(score[mem].mean())
        rows.append(row)
    return pd.DataFrame(rows).set_index("month")


def summarise_cs(m):
    n = CFG["n_groups"]; L = CFG["nw_lags_monthly"]; out = {"months": len(m), "start": str(m.index[0].date()), "end": str(m.index[-1].date())}
    for k in ["on", "id", "tot"]:
        a, _, t = nw_t(m[f"all_{k}"].values, lags=L); out[f"all_{k}"] = {"mean_month": a, "ann": a * 12, "t": t}
    out["quintiles"] = {f"q{q}": {k: m[f"q{q}_{k}"].mean() * 12 for k in ["on", "id", "tot"]} | {"score": m[f"q{q}_score"].mean()} for q in range(1, n + 1)}
    for k in ["on", "id", "tot"]:
        ls = m[f"q{n}_{k}"] - m[f"q1_{k}"]
        if k == "tot":
            ls = ls - m[f"q{n}_cost"] - m["q1_cost"]
        a, _, t = nw_t(ls.values, lags=L)
        out[f"ls_{k}"] = {"mean_ann": a * 12, "t": t, "hit": float((ls > 0).mean())}
        m[f"ls_{k}"] = ls
    gross = m[f"q{n}_tot"] - m["q1_tot"]; a, _, t = nw_t(gross.values, lags=L); out["ls_tot_gross"] = {"mean_ann": a * 12, "t": t}
    out["eras"] = {name: {k: float(m.loc[s0:s1, f"ls_{k}"].mean() * 12) for k in ["on", "id", "tot"]} for name, (s0, s1) in CFG["periods"].items()}
    return out


def figures(daily, m, res):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    d = daily["SPY"]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for k, lab, col in [("tot", "Buy and hold", "#7f7f7f"), ("on", "Overnight only (close to open)", "#1f4e79"), ("id", "Intraday only (open to close)", "#c0504d")]:
        ax.plot((1 + d[k]).cumprod(), label=lab, color=col)
    ax.set_yscale("log"); ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:g}")); ax.set_ylabel("Growth of $1 (log scale), before costs")
    ax.set_title("S&P 500 (SPY): where the return was earned, 2000–2026"); ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig("reports/figures/spy_split.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    labs = []; on_v = []; id_v = []
    for e in CFG["etfs"]:
        labs.append(e); on_v.append(res[e]["on"]["ann"] * 100); id_v.append(res[e]["id"]["ann"] * 100)
    x = np.arange(len(labs)); w = 0.38
    ax.bar(x - w / 2, on_v, w, color="#1f4e79", label="Overnight"); ax.bar(x + w / 2, id_v, w, color="#c0504d", label="Intraday")
    for i in range(len(labs)):
        ax.text(x[i] - w / 2, on_v[i], f"{on_v[i]:.1f}%", ha="center", va="bottom"); ax.text(x[i] + w / 2, id_v[i], f"{id_v[i]:.1f}%", ha="center", va="bottom" if id_v[i] >= 0 else "top")
    ax.axhline(0, color="k", lw=0.7); ax.set_xticks(x); ax.set_xticklabels(labs); ax.set_ylabel("Compound return, % a year, before costs")
    ax.set_title("Overnight vs intraday, index ETFs, 2000–2026"); ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig("reports/figures/etf_bars.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for k, lab, col in [("ls_on", "Overnight leg", "#1f4e79"), ("ls_id", "Intraday leg", "#c0504d"), ("ls_tot", "Close to close, after costs", "#7f7f7f")]:
        ax.plot(m[k].cumsum() * 100, label=lab, color=col)
    ax.axhline(0, color="k", lw=0.7); ax.set_ylabel("Cumulative Q5 − Q1, % (sum of monthly)")
    ax.set_title("Top minus bottom fifth by past overnight return"); ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig("reports/figures/cs_tug.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    os.makedirs("reports/figures", exist_ok=True)
    on, idr, tot, dv, close = panels()
    t = pd.read_parquet("data/tsy.parquet"); t["d"] = pd.to_datetime(t["d"])
    rf = t.set_index("d")["bc_3month"].astype(float).reindex(tot.index).ffill() / 252
    res, daily = etf_part(on, idr, tot, rf)
    if os.path.exists("data/monthly.pkl"):
        m = pickle.load(open("data/monthly.pkl", "rb"))
    else:
        m = cross_section(on, idr, tot, dv, close); pickle.dump(m, open("data/monthly.pkl", "wb"))
    cs = summarise_cs(m)
    N = CFG["notional_usd"]; spy = res["SPY"]
    out = {"etf": res, "cross_section": cs,
           "dollars": {"spy_on_vs_bh_1bp_usd_per_year": (spy["costs"]["1.0"]["overnight"]["ann"] - spy["tot"]["ann"]) * N,
                       "cost_of_daily_round_trip_1bp_usd_per_year": 2 * 1e-4 * 252 * N}}
    json.dump(out, open("reports/metrics.json", "w"), indent=1, default=float)
    m.to_csv("reports/monthly_cross_section.csv"); daily["SPY"].to_csv("reports/spy_daily_split.csv")
    figures(daily, m, res)
    print(json.dumps(out, indent=1, default=lambda v: round(float(v), 4))[:9000])
