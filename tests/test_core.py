import numpy as np
import pandas as pd
from ovn import core


def test_components_split_close_to_close_exactly():
    idx = pd.date_range("2020-01-01", periods=3)
    o = pd.DataFrame({"a": [10.0, 10.5, 11.0]}, index=idx); c = pd.DataFrame({"a": [10.0, 10.8, 10.9]}, index=idx)
    d = pd.DataFrame({"a": [0.0, 0.2, 0.0]}, index=idx)
    on, idr, tot = core.components(o, c, d)
    assert abs((1 + on.iloc[1, 0]) * (1 + idr.iloc[1, 0]) - (1 + tot.iloc[1, 0])) < 0.002   # dividend counted overnight
    assert abs(on.iloc[1, 0] - (10.5 + 0.2) / 10.0 + 1) < 1e-12 and abs(idr.iloc[1, 0] - 10.8 / 10.5 + 1) < 1e-12


def test_bad_prints_are_masked_in_all_components():
    idx = pd.date_range("2020-01-01", periods=3)
    o = pd.DataFrame({"a": [10.0, 50.0, 10.0]}, index=idx); c = pd.DataFrame({"a": [10.0, 10.0, 10.0]}, index=idx)
    on, idr, tot = core.components(o, c, pd.DataFrame(0.0, index=idx, columns=["a"]), {"up": 1.0, "down": -0.9})
    assert np.isnan(on.iloc[1, 0]) and np.isnan(idr.iloc[1, 0])


def test_period_growth_uses_only_future_days():
    idx = pd.date_range("2020-01-01", periods=4)
    r = pd.DataFrame({"a": [0.5, 0.1, 0.1, 9.9]}, index=idx)
    assert abs(core.period_growth(r, 0, 2, ["a"])["a"] - 0.21) < 1e-12


def test_groups_lowest_score_is_group_one():
    g = core.groups(pd.Series(np.arange(10.0), index=list("abcdefghij")), 5)
    assert g["a"] == 1 and g["j"] == 5


def test_eligible_ignores_future_volume():
    idx = pd.date_range("2020-01-01", periods=300); rng = np.random.default_rng(1)
    tot = pd.DataFrame(rng.normal(0, 0.01, (300, 3)), index=idx, columns=list("abc"))
    close = pd.DataFrame(10.0, index=idx, columns=tot.columns); dv = pd.DataFrame(1.0, index=idx, columns=tot.columns)
    cfg = {"lookback_days": 252, "min_obs": 200, "max_zero_days": 0.1, "min_price": 5, "universe_top": 2}
    a = set(core.eligible(tot, dv, close, 260, cfg)); dv2 = dv.copy(); dv2.iloc[261:, 2] = 1e9
    assert a == set(core.eligible(tot, dv2, close, 260, cfg))
