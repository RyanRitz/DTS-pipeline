"""
Layer 4 (SCORE) -- GP.Maiden suite (dirt + turf + Tapeta; frozen 2026-12-07).

Per horse, three cells from three independent splits; the prediction is the
plain mean of their probabilities (SAS blend_sdc):
    surface  scell D / T / A  -> pred_d | pred_t | pred_aw
    distance dcell S / R      -> pred_s | pred_r       (sprint flag, NOT turns)
    class    ccell C / N      -> pred_clm | pred_nc    (M = claim; S, MO = nonclaim)
    p = (surf_p + dist_p + cls_p) / 3, then normalized within race
Each pred_x = logistic(intercept + sum(coef x variable)). The frozen core model
is NOT in the blend (coef_gp_mdn_2026_core.csv is kept for reference only).

Domain (gp_mdn_domain): RaceType in (M, S, MO), every surface.
Coefficients: coef_gp_mdn_2026_{s,r,d,t,aw,clm,nc}.csv in coeff_dir.
"""
import numpy as np
import pandas as pd
from pathlib import Path

from score_dmr_turf import _logit_prob
from gp_mdn_vars import GP_MDN_VAR_ALIASES, gp_mdn_cells

_META = {"_link_", "_type_", "_status_", "_name_", "_lnlike_", "_esttype_"}
GP_MDN_MODELS = {k: f"coef_gp_mdn_2026_{k}" for k in ("s", "r", "d", "t", "aw", "clm", "nc")}
GP_MAIDEN_TYPES = ("M", "S", "MO")
_SURF = {"D": "d", "T": "t", "A": "aw"}
_DIST = {"S": "s", "R": "r"}
_CLS = {"C": "clm", "N": "nc"}


def load_gp_mdn_betas(coef_dir):
    betas = {}
    for key, stem in GP_MDN_MODELS.items():
        row = pd.read_csv(Path(coef_dir) / f"{stem}.csv").iloc[0]
        b = {"Intercept": float(row["Intercept"])}
        for c in row.index:
            if c.strip().lower() in _META or c == "Intercept":
                continue
            if pd.notna(row[c]):
                b[GP_MDN_VAR_ALIASES.get(c, c)] = float(row[c])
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


def gp_mdn_domain(df):
    """GP maiden rows: RaceType M, S or MO on any surface."""
    return _upper(df, "RaceType").isin(GP_MAIDEN_TYPES)


def gp_mdn_route(df):
    """Per-row model keys (surface, distance, class)."""
    scell, dcell, ccell = gp_mdn_cells(df)
    return scell.map(_SURF), dcell.map(_DIST), ccell.map(_CLS)


def _check_inputs(df, betas, used):
    """Fail loudly on a missing model variable rather than scoring it as 0.
    Checked only on the rows each cell actually scores."""
    for k, b in betas.items():
        m = used[k]
        if not m.any():
            continue
        need = [v for v in b if v != "Intercept"]
        absent = [v for v in need if v not in df.columns]
        if absent:
            raise ValueError(f"GP maiden {k}: model variables missing from the frame: {absent}")
        nulls = {v: int(df.loc[m, v].isna().sum()) for v in need if df.loc[m, v].isna().any()}
        if nulls:
            raise ValueError(f"GP maiden {k}: model variables with missing values: {nulls}")


def score_gp_mdn_components(df, coef_dir):
    betas = load_gp_mdn_betas(coef_dir)
    sk, dk, ck = gp_mdn_route(df)
    used = {k: (sk == k) | (dk == k) | (ck == k) for k in betas}
    _check_inputs(df, betas, used)
    out = pd.DataFrame(index=df.index)
    out["skey"], out["dkey"], out["ckey"] = sk, dk, ck
    for k, b in betas.items():
        p = pd.Series(np.nan, index=df.index)
        m = used[k]
        if m.any():
            p[m] = _logit_prob(df.loc[m], b).to_numpy(dtype=float)
        out[f"p_{k}"] = p
    pick = lambda keys: pd.Series([out.at[i, f"p_{k}"] for i, k in zip(out.index, keys)], index=out.index)
    out["surf_p"], out["dist_p"], out["cls_p"] = pick(sk), pick(dk), pick(ck)
    out["blend_raw"] = (out.surf_p + out.dist_p + out.cls_p) / 3.0
    return out


def score_gp_mdn(df, coef_dir, race_group=("Track", "Date", "Race"), normalize=True):
    """normalize=False -> RAW blend (production: score._normalize_probabilities
    normalizes once for all segments). Pass only the gp_mdn_domain subset."""
    raw = score_gp_mdn_components(df, coef_dir)["blend_raw"]
    if not normalize:
        return raw
    s = raw.groupby([df[c] for c in race_group]).transform("sum")
    return raw / s
