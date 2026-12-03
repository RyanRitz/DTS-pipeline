"""
Layer 4 (SCORE) -- GP.AllWeather.NonMaiden (Tapeta) model (frozen 2026-12-02).

ONE logistic model scores every horse in the domain; no blend:
    p = logistic(intercept + sum(coef x variable)), then normalized within race
Six variables are segment-switched (0 outside sprint or route) -- built in
gp_aw_vars.py, so the scorer just applies the coefficients.

Domain (gp_aw_domain): Surface D, TodaysAllWeatherSurface = 'A', RaceType not in
(M, S, MO) -- exactly the Tapeta rows score_gp_dirt.gp_dirt_domain excludes.

Coefficients: coef_gp_aw_2026_core.csv in coeff_dir (header + one row of
betas; a refit on the SAS row export that reproduces SAS pred_core to 4e-7).
"""
import numpy as np
import pandas as pd
from pathlib import Path

from score_dmr_turf import _logit_prob
from gp_aw_vars import GP_AW_VAR_ALIASES, gp_aw_dcell

_META = {"_link_", "_type_", "_status_", "_name_", "_lnlike_", "_esttype_"}
GP_AW_MODELS = {"core": "coef_gp_aw_2026_core"}
GP_MAIDEN_TYPES = ("M", "S", "MO")
GP_CLAIM_TYPES = ("C", "CO", "R", "T")
# variables that must be exactly 0 outside their segment
GP_AW_SPRINT_ONLY = ("qspS_gpa26", "xSpdLikeA2s_gpa26")
GP_AW_ROUTE_ONLY = ("xTrnRte_gpar26", "xEPSturf3R_gpa26", "xLpLRr_gpa26", "xHBL3cR_gpa26")


def load_gp_aw_betas(coef_dir):
    betas = {}
    for key, stem in GP_AW_MODELS.items():
        row = pd.read_csv(Path(coef_dir) / f"{stem}.csv").iloc[0]
        b = {"Intercept": float(row["Intercept"])}
        for c in row.index:
            if c.strip().lower() in _META or c == "Intercept":
                continue
            if pd.notna(row[c]):
                b[GP_AW_VAR_ALIASES.get(c, c)] = float(row[c])
        betas[key] = b
    return betas


def _upper(df, name):
    if name in df.columns:
        s = df[name]
    else:
        lc = {c.lower(): c for c in df.columns}
        a = lc.get(name.lower())
        s = df[a] if a is not None else pd.Series("", index=df.index)
    return s.fillna("").astype(str).str.strip().str.upper()


def gp_aw_domain(df):
    """Tapeta non-maiden rows: Surface D with the all-weather flag set."""
    return ((_upper(df, "Surface") == "D")
            & (_upper(df, "TodaysAllWeatherSurface") == "A")
            & ~_upper(df, "RaceType").isin(GP_MAIDEN_TYPES))


def _check_inputs(df, betas):
    """Fail loudly on a missing model variable rather than scoring it as 0."""
    need = sorted({v for b in betas.values() for v in b if v != "Intercept"})
    absent = [v for v in need if v not in df.columns]
    if absent:
        raise ValueError(f"GP all-weather: model variables missing from the frame: {absent}")
    nulls = {v: int(df[v].isna().sum()) for v in need if df[v].isna().any()}
    if nulls:
        raise ValueError(f"GP all-weather: model variables with missing values: {nulls}")


def score_gp_aw_components(df, coef_dir):
    betas = load_gp_aw_betas(coef_dir)
    _check_inputs(df, betas)
    p = _logit_prob(df, betas["core"]).to_numpy(dtype=float)
    return pd.DataFrame({"dcell": gp_aw_dcell(df).to_numpy(), "p_core": p, "blend_raw": p},
                        index=df.index)


def score_gp_aw(df, coef_dir, race_group=("Track", "Date", "Race"), normalize=True):
    """normalize=False -> RAW (production: score._normalize_probabilities
    normalizes once for all segments). Pass only the gp_aw_domain subset."""
    raw = score_gp_aw_components(df, coef_dir)["blend_raw"]
    if not normalize:
        return raw
    s = raw.groupby([df[c] for c in race_group]).transform("sum")
    return raw / s
