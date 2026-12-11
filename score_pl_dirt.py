"""
Layer 4 (SCORE) -- pooled (PL) dirt suite, non-maiden (frozen 2026-12-10).

Scores dirt non-maiden races at every track without a flagship suite. Per horse,
three cells (no core):
    distance dcell S / R            -> pred_s | pred_r     (sprint flag, 7f or less)
    class    ccell C / N            -> pred_clm | pred_nc  (C = M, C, CO, R, T)
    crossed  S&C / S&N / R&C / R&N  -> pred_sc | pred_sn | pred_rc | pred_rn
    p = (dist_p + cls_p + x_p) / 3  (SAS blend_dcx), then normalized within race.
Race types outside the listed set are scored by the core model alone and logged.

Domain (pl_dirt_domain): scheduled Surface D or d, TodaysAllWeatherSurface not
'A', RaceType not in (M, S, MO). Breed, jump and dash filters run upstream in
run_pipeline. Which TRACKS use it is decided by the registry (PL_DIRT flag).
Coefficients: coef_pl_dirt_2026_{core,s,r,clm,nc,sc,sn,rc,rn}.csv in coeff_dir.
"""
import logging
import numpy as np
import pandas as pd
from pathlib import Path

from score_dmr_turf import _logit_prob
from pl_dirt_vars import PL_DIRT_VAR_ALIASES

logger = logging.getLogger(__name__)
_META = {"_link_", "_type_", "_status_", "_name_", "_lnlike_", "_esttype_"}
PL_DIRT_MODELS = {k: f"coef_pl_dirt_2026_{k}" for k in ("core", "s", "r", "clm", "nc", "sc", "sn", "rc", "rn")}
PL_MAIDEN_TYPES = ("M", "S", "MO")
PL_CLAIM_TYPES = ("M", "C", "CO", "R", "T")
PL_LISTED_TYPES = ("C", "CO", "R", "T", "A", "AO", "N", "G1", "G2", "G3", "HR", "HO")


def load_pl_dirt_betas(coef_dir):
    betas = {}
    for key, stem in PL_DIRT_MODELS.items():
        row = pd.read_csv(Path(coef_dir) / f"{stem}.csv").iloc[0]
        b = {"Intercept": float(row["Intercept"])}
        for c in row.index:
            if c.strip().lower() in _META or c == "Intercept":
                continue
            if pd.notna(row[c]):
                b[PL_DIRT_VAR_ALIASES.get(c, c)] = float(row[c])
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


def pl_dirt_domain(df):
    """Dirt non-maiden rows by the SCHEDULED surface: D/d, not all-weather."""
    surf = df["Surface"].fillna("").astype(str).str.strip() if "Surface" in df.columns \
        else pd.Series("", index=df.index)
    # run_pipeline remaps a scheduled 'A' surface to 'D' (keeping SurfaceTrue);
    # those are all-weather races, not pooled dirt
    true_aw = _upper(df, "SurfaceTrue").isin(["A", "AW"]) if "SurfaceTrue" in df.columns \
        else pd.Series(False, index=df.index)
    return (surf.isin(["D", "d"]) & ~true_aw & (_upper(df, "TodaysAllWeatherSurface") != "A")
            & ~_upper(df, "RaceType").isin(PL_MAIDEN_TYPES))


def pl_dirt_route(df):
    """Per-row model keys: (dist, cls, crossed, listed race type?)."""
    spr = pd.to_numeric(df.get("sprint", pd.Series(0, index=df.index)), errors="coerce").fillna(0).astype(int) == 1
    rt = _upper(df, "RaceType")
    clm = rt.isin(PL_CLAIM_TYPES)
    dk = pd.Series(np.where(spr, "s", "r"), index=df.index)
    ck = pd.Series(np.where(clm, "clm", "nc"), index=df.index)
    xk = pd.Series(np.where(spr, "s", "r"), index=df.index) + pd.Series(np.where(clm, "c", "n"), index=df.index)
    return dk, ck, xk, rt.isin(PL_LISTED_TYPES)


def _check_inputs(df, betas, used):
    for k, b in betas.items():
        m = used[k]
        if not m.any():
            continue
        need = [v for v in b if v != "Intercept"]
        absent = [v for v in need if v not in df.columns]
        if absent:
            raise ValueError(f"PL dirt {k}: model variables missing from the frame: {absent}")
        nulls = {v: int(df.loc[m, v].isna().sum()) for v in need if df.loc[m, v].isna().any()}
        if nulls:
            raise ValueError(f"PL dirt {k}: model variables with missing values: {nulls}")


def score_pl_dirt_components(df, coef_dir):
    betas = load_pl_dirt_betas(coef_dir)
    dk, ck, xk, listed = pl_dirt_route(df)
    used = {k: listed & ((dk == k) | (ck == k) | (xk == k)) for k in betas if k != "core"}
    used["core"] = ~listed
    _check_inputs(df, betas, used)
    out = pd.DataFrame(index=df.index)
    out["dkey"], out["ckey"], out["xkey"], out["listed"] = dk, ck, xk, listed
    for k, b in betas.items():
        p = pd.Series(np.nan, index=df.index)
        if used[k].any():
            p[used[k]] = _logit_prob(df.loc[used[k]], b).to_numpy(dtype=float)
        out[f"p_{k}"] = p
    pick = lambda keys: pd.Series([out.at[i, f"p_{k}"] for i, k in zip(out.index, keys)], index=out.index)
    out["dist_p"], out["cls_p"], out["x_p"] = pick(dk), pick(ck), pick(xk)
    out["blend_raw"] = np.where(listed, (out.dist_p + out.cls_p + out.x_p) / 3.0, out["p_core"])
    if (~listed).any():
        bad = sorted(set(_upper(df, "RaceType")[~listed]))
        logger.warning(f"  PL dirt: race type(s) {bad} not in the routing list -- scored by the core model alone")
    return out


def score_pl_dirt(df, coef_dir, race_group=("Track", "Date", "Race"), normalize=True):
    """normalize=False -> RAW blend (production normalizes once for all segments)."""
    raw = score_pl_dirt_components(df, coef_dir)["blend_raw"]
    if not normalize:
        return raw
    s = raw.groupby([df[c] for c in race_group]).transform("sum")
    return raw / s
