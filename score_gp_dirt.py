"""
Layer 4 (SCORE) -- GP.Dirt.NonMaiden model (frozen 2026-12-01).

Nine logistic models. Per horse:
    one-turn race (sprint or mile) : mean(distance model, class model, crossed model)
    two-turn race                  : the two-turn model alone
then normalized within race.

    distance : S (sprint flag = 1) | M (not sprint, abs(yards) <= 1760) | T (longer)
    class    : claim = RaceType in (C, CO, R, T); otherwise nonclaim
    crossed  : SC | SN | MC | MN   (none on two-turn races)

Domain (gp_dirt_domain): Surface D, TodaysAllWeatherSurface not 'A', RaceType
not in (M, S, MO). Gulfstream's Tapeta arrives as Surface D with the all-weather
flag set and is NOT in this model; neither are maiden optional claimers.

Coefficients: the nine coef_gp_dirt_2026_*.csv in coeff_dir (header + one row of
betas; fitted on data through 2026-11-22). Do not refit from the SAS tables.
"""
import numpy as np
import pandas as pd
from pathlib import Path

from score_dmr_turf import _logit_prob
from gp_dirt_vars import GP_DIRT_VAR_ALIASES

_META = {"_link_", "_type_", "_status_", "_name_", "_lnlike_", "_esttype_"}
GP_DIRT_MODELS = {   # model key -> coef filename stem
    "S": "coef_gp_dirt_2026_s", "M": "coef_gp_dirt_2026_m", "T": "coef_gp_dirt_2026_t2",
    "clm": "coef_gp_dirt_2026_clm", "nc": "coef_gp_dirt_2026_nc",
    "SC": "coef_gp_dirt_2026_sc", "SN": "coef_gp_dirt_2026_sn",
    "MC": "coef_gp_dirt_2026_mc", "MN": "coef_gp_dirt_2026_mn",
}
GP_CLAIM_TYPES = ("C", "CO", "R", "T")
GP_MAIDEN_TYPES = ("M", "S", "MO")
_MILE_MAX_YDS = 1760


def load_gp_dirt_betas(coef_dir):
    """{model_key: {"Intercept": b0, column: beta, ...}} for the nine GP dirt models.
    Raises if a file is missing: a silent fallback here would be wrong."""
    betas = {}
    for key, stem in GP_DIRT_MODELS.items():
        row = pd.read_csv(Path(coef_dir) / f"{stem}.csv").iloc[0]
        b = {"Intercept": float(row["Intercept"])}
        for c in row.index:
            if c.strip().lower() in _META or c == "Intercept":
                continue
            if pd.notna(row[c]):
                b[GP_DIRT_VAR_ALIASES.get(c, c)] = float(row[c])
        betas[key] = b
    return betas


def _ci(df, name, default):
    if name in df.columns:
        return df[name]
    lc = {c.lower(): c for c in df.columns}
    a = lc.get(name.lower())
    return df[a] if a is not None else pd.Series(default, index=df.index)


def _upper(df, name):
    return _ci(df, name, "").fillna("").astype(str).str.strip().str.upper()


def gp_dirt_domain(df):
    """Rows the GP dirt model was built for: true dirt (Surface D, not flagged
    all-weather), non-maiden (M/S/MO excluded). Everything else keeps the
    fallback family's scoring."""
    return ((_upper(df, "Surface") == "D")
            & (_upper(df, "TodaysAllWeatherSurface") != "A")
            & ~_upper(df, "RaceType").isin(GP_MAIDEN_TYPES))


def _route(df):
    """Per-row routing; the single source of truth shared with attribution.
    Returns (dcell, clskey, cellkey) numpy arrays aligned to df rows; clskey and
    cellkey are '' on two-turn rows (dcell 'T'), which use the T model alone."""
    is_sprint = pd.to_numeric(_ci(df, "sprint", 0), errors="coerce").fillna(0).astype(int) == 1
    yards = pd.to_numeric(_ci(df, "Distanceinyards", np.nan), errors="coerce").abs()
    # SAS: abs(.) <= 1760 is TRUE (missing sorts low), so a missing distance is 'M'
    is_mile = ~is_sprint & (yards.isna() | (yards <= _MILE_MAX_YDS))
    is_claim = _upper(df, "RaceType").isin(GP_CLAIM_TYPES)
    dcell = np.where(is_sprint, "S", np.where(is_mile, "M", "T")).astype(object)
    one_turn = dcell != "T"
    clskey = np.where(one_turn, np.where(is_claim, "clm", "nc"), "").astype(object)
    cellkey = np.array([d + ("C" if c else "N") if o else ""
                        for d, c, o in zip(dcell, is_claim.to_numpy(), one_turn)], dtype=object)
    return dcell, clskey, cellkey


def _check_inputs(df, betas):
    """Fail loudly: every model variable must be on the frame and non-missing.
    A missing member must never be silently averaged away or scored as 0."""
    need = sorted({v for b in betas.values() for v in b if v != "Intercept"})
    absent = [v for v in need if v not in df.columns]
    if absent:
        raise ValueError(f"GP dirt: model variables missing from the frame: {absent}")
    nulls = {v: int(df[v].isna().sum()) for v in need if df[v].isna().any()}
    if nulls:
        raise ValueError(f"GP dirt: model variables with missing values: {nulls}")


def score_gp_dirt_components(df, coef_dir):
    """p_dist, p_cls, p_cell (the last two NaN on two-turn rows), keys and the raw
    blend -- for parity checks against the SAS cell predictions."""
    betas = load_gp_dirt_betas(coef_dir)
    _check_inputs(df, betas)
    dcell, clskey, cellkey = _route(df)
    P = {k: _logit_prob(df, b).to_numpy(dtype=float) for k, b in betas.items()}
    n = len(df)
    p_dist = np.full(n, np.nan); p_cls = np.full(n, np.nan); p_cell = np.full(n, np.nan)
    for k in ("S", "M", "T"):
        m = dcell == k; p_dist[m] = P[k][m]
    for k in ("clm", "nc"):
        m = clskey == k; p_cls[m] = P[k][m]
    for k in ("SC", "SN", "MC", "MN"):
        m = cellkey == k; p_cell[m] = P[k][m]
    two = dcell == "T"
    blend = np.where(two, p_dist, (p_dist + p_cls + p_cell) / 3.0)
    if np.isnan(blend).any():
        raise ValueError("GP dirt: a blend member is missing for at least one horse")
    return pd.DataFrame({"dcell": dcell, "clskey": clskey, "cellkey": cellkey,
                         "p_dist": p_dist, "p_cls": p_cls, "p_cell": p_cell,
                         "blend_raw": blend}, index=df.index)


def score_gp_dirt(df, coef_dir, race_group=("Track", "Date", "Race"), normalize=True):
    """Win prob per row (see module docstring).

    normalize=True  -> within-race normalized (validation / standalone use).
    normalize=False -> RAW blend (production: score._normalize_probabilities does
                       the within-race normalize once for all segments).
    Scores EVERY row it is given: pass only the gp_dirt_domain subset."""
    raw = score_gp_dirt_components(df, coef_dir)["blend_raw"]
    if not normalize:
        return raw
    s = raw.groupby([df[c] for c in race_group]).transform("sum")
    return raw / s
