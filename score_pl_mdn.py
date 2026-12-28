"""
Layer 4 (SCORE) -- pooled (PL) maiden suite (frozen 2026-12-27).

Scores maiden races (RaceType M, S, MO) on dirt, turf and all-weather at every
track without a flagship suite. Per horse, three cells (no core, no crossed):
    surface  scell D / T / A  -> pred_d | pred_t | pred_aw
             T = scheduled Surface T or t (also when moved off the turf);
             else A = TodaysAllWeatherSurface A; else D
    distance dcell S / R      -> pred_s | pred_r     (sprint flag, 7f or less)
    class    ccell C / N      -> pred_clm | pred_nc  (M = claim; S, MO = non-claim)
    p = (surf_p + dist_p + cls_p) / 3   (SAS blend_sdc), then normalized within race.
Each pred_x = logistic(intercept + sum(coef x variable)). The core model is kept
for reference (with_core=True scores it for parity) and is not in the blend.

Domain (pl_mdn_domain): RaceType in (M, S, MO). Breed, jump and dash filters run
upstream in run_pipeline. Which TRACKS use it is decided by the registry (PL_MDN).
Coefficients: coef_pl_mdn_2026_{s,r,d,t,aw,clm,nc}.csv (+ core) in coeff_dir.
"""
import numpy as np
import pandas as pd
from pathlib import Path

from score_dmr_turf import _logit_prob
from pl_mdn_vars import PL_MDN_VAR_ALIASES

_META = {"_link_", "_type_", "_status_", "_name_", "_lnlike_", "_esttype_"}
PL_MDN_MODELS = {k: f"coef_pl_mdn_2026_{k}" for k in ("s", "r", "d", "t", "aw", "clm", "nc")}
PL_MDN_CORE = "coef_pl_mdn_2026_core"
PL_MAIDEN_TYPES = ("M", "S", "MO")
_SURF = {"D": "d", "T": "t", "A": "aw"}
_DIST = {"S": "s", "R": "r"}
_CLS = {"C": "clm", "N": "nc"}


def _load(coef_dir, stem):
    row = pd.read_csv(Path(coef_dir) / f"{stem}.csv").iloc[0]
    b = {"Intercept": float(row["Intercept"])}
    for c in row.index:
        if c.strip().lower() in _META or c == "Intercept":
            continue
        if pd.notna(row[c]):
            b[PL_MDN_VAR_ALIASES.get(c, c)] = float(row[c])
    return b


def load_pl_mdn_betas(coef_dir, with_core=False):
    betas = {k: _load(coef_dir, stem) for k, stem in PL_MDN_MODELS.items()}
    if with_core:
        betas["core"] = _load(coef_dir, PL_MDN_CORE)
    return betas


def _upper(df, name):
    if name in df.columns:
        s = df[name]
    else:
        lc = {c.lower(): c for c in df.columns}
        a = lc.get(name.lower())
        s = df[a] if a is not None else pd.Series("", index=df.index)
    return s.fillna("").astype(str).str.strip().str.upper()


def pl_mdn_domain(df):
    """Pooled maiden rows: RaceType M, S or MO on any surface."""
    return _upper(df, "RaceType").isin(PL_MAIDEN_TYPES)


def pl_mdn_cells(df):
    """(scell, dcell, ccell) exactly as BTSM_PL_MaidModel_2026.sas routes them."""
    surf = _upper(df, "Surface"); aw = _upper(df, "TodaysAllWeatherSurface")
    scell = np.where(surf == "T", "T", np.where(aw == "A", "A", "D"))   # 't' upper-cases to 'T'
    spr = pd.to_numeric(df["sprint"], errors="coerce").fillna(0).astype(int) == 1 if "sprint" in df.columns \
        else (pd.to_numeric(df["Distanceinyards"], errors="coerce").abs() <= 1540)
    dcell = np.where(spr, "S", "R")
    ccell = np.where(_upper(df, "RaceType") == "M", "C", "N")
    return (pd.Series(scell, index=df.index), pd.Series(dcell, index=df.index),
            pd.Series(ccell, index=df.index))


def pl_mdn_route(df):
    scell, dcell, ccell = pl_mdn_cells(df)
    return scell.map(_SURF), dcell.map(_DIST), ccell.map(_CLS)


def _check_inputs(df, betas, used):
    """Fail loudly on a missing model variable rather than scoring it as 0."""
    for k, b in betas.items():
        m = used[k]
        if not m.any():
            continue
        need = [v for v in b if v != "Intercept"]
        absent = [v for v in need if v not in df.columns]
        if absent:
            raise ValueError(f"PL maiden {k}: model variables missing from the frame: {absent}")
        nulls = {v: int(df.loc[m, v].isna().sum()) for v in need if df.loc[m, v].isna().any()}
        if nulls:
            raise ValueError(f"PL maiden {k}: model variables with missing values: {nulls}")


def score_pl_mdn_components(df, coef_dir, with_core=False):
    betas = load_pl_mdn_betas(coef_dir, with_core=with_core)
    sk, dk, ck = pl_mdn_route(df)
    used = {k: (sk == k) | (dk == k) | (ck == k) for k in betas}
    if with_core:
        used["core"] = pd.Series(True, index=df.index)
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


def score_pl_mdn(df, coef_dir, race_group=("Track", "Date", "Race"), normalize=True):
    """normalize=False -> RAW blend (production: score._normalize_probabilities
    normalizes once for all segments). Pass only the pl_mdn_domain subset."""
    raw = score_pl_mdn_components(df, coef_dir)["blend_raw"]
    if not normalize:
        return raw
    s = raw.groupby([df[c] for c in race_group]).transform("sum")
    return raw / s
