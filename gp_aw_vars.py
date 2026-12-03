"""
Global model-variable layer -- GP all-weather (Tapeta) additions (Layer 3).

The variables the GP.AllWeather.NonMaiden one-model needs that no other port
builds, bit-exact to GPX/PROGRAMS/BTSM_GP_AWModel_2026.sas (frozen 2026-12-02,
coefficients fitted on data through 2026-11-22):

  base   : xSpdAWBest_gpa26, xSpdLikeA2_gpa26, xFDwps_gpa26, xTrnRte_gpar26,
           xEPSturf3_gpar26
  switched (0 outside the segment; dcell 'S' = sprint flag 1, else 'R'):
           qspS_gpa26 = qsp_kta13 - 1      sprint only
           xSpdLikeA2s_gpa26               sprint only
           xEPSturf3R_gpa26                route only
           xLpLRr_gpa26  (xLpLR_gpdt26)    route only
           xHBL3cR_gpa26 (xHBL3c)          route only

The model's other eight variables come from model_vars.py (xBRISPd,
iwork1_kmd26, lrclass_avg3_alt) and gp_dirt_vars.py (xDistWP_gpds26,
xJky2yWP_gpd26, xWoDays_gpdsc26, drf1_gpds26), unchanged. This runs after both.

Every name here is new, so building them on every card is inert for every
other family. Race-centered values use the horses present in the frame for that
race, so this must run AFTER scratches are removed.
"""
import numpy as np
import pandas as pd

RACE_GROUP = ["Track", "Date", "Race"]
_SPRINT_YDS = 1540


def _g(df, c):
    if c in df.columns:
        return df[c]
    lc = {col.lower(): col for col in df.columns}
    a = lc.get(c.lower())
    return df[a] if a is not None else pd.Series(np.nan, index=df.index)


def _num(df, c):
    return pd.to_numeric(_g(df, c), errors="coerce")


def _fill_clip(s, fill, lo, hi):
    s = pd.Series(np.asarray(s, dtype=float), index=s.index)
    return pd.Series(np.where(s.isna(), fill, np.clip(s, lo, hi)), index=s.index)


def _race_mean(df, raw):
    keys = [df[k] for k in RACE_GROUP if k in df.columns]
    if not keys:
        return pd.Series(raw.mean(), index=df.index)
    return raw.groupby(keys).transform("mean")


def _center(df, raw):
    raw = pd.Series(np.asarray(raw, dtype=float), index=df.index)
    return raw - _race_mean(df, raw)


def gp_aw_dcell(df):
    """'S' when the sprint flag is 1, else 'R' (Tapeta has nothing in between)."""
    spr = pd.to_numeric(_g(df, "sprint"), errors="coerce").fillna(0).astype(int) == 1
    return pd.Series(np.where(spr, "S", "R"), index=df.index)


def build_gp_aw_vars(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    new = {}
    n = len(df)

    # ---- all-weather past lines (PrevAllWeatherSurfFlag{i} = 'A'; the past
    #      Surface code does not separate Tapeta from dirt) ------------------
    aw = np.column_stack([
        _g(df, f"PrevAllWeatherSurfFlag{i}").astype("string").str.strip().str.upper().fillna("").to_numpy(dtype=object)
        for i in range(1, 11)]) == "A"
    spd = np.column_stack([_num(df, f"BRISSpeedRating{i}").to_numpy(dtype=float) for i in range(1, 11)])
    dist = np.column_stack([_num(df, f"Distanceinyards{i}").to_numpy(dtype=float) for i in range(1, 11)])
    today = _num(df, "Distanceinyards").to_numpy(dtype=float)
    # SAS: (abs(.) < 1540) is TRUE for missing (missing sorts low)
    today_spr = np.isnan(today) | (np.abs(today) < _SPRINT_YDS)

    with np.errstate(all="ignore"):
        best = np.where(aw & ~np.isnan(spd), spd, -np.inf).max(axis=1)
    r_awbest = np.where(np.isinf(best), np.nan, best)

    like = aw & ~np.isnan(dist) & ((np.abs(dist) < _SPRINT_YDS) == today_spr[:, None])
    ok = like & ~np.isnan(spd)
    take = ok & (np.cumsum(ok, axis=1) <= 2)
    cnt = take.sum(axis=1)
    r_like2 = np.where(cnt > 0, np.where(take, spd, 0.0).sum(axis=1) / np.where(cnt > 0, cnt, 1), np.nan)

    def _cfill(raw, lo, hi, fill):
        r = pd.Series(raw, index=df.index, dtype=float)
        m = _race_mean(df, r)
        return pd.Series(np.where(r.isna(), fill, np.clip(r - m, lo, hi)), index=df.index)

    new["xSpdAWBest_gpa26"] = _cfill(r_awbest, -10, 8, 1.0)
    new["xSpdLikeA2_gpa26"] = _cfill(r_like2, -8, 8, 1.0)

    # ---- simple recodes (SECTION 5b) -------------------------------------
    new["xFDwps_gpa26"] = _fill_clip(_num(df, "xfastdirtWPSpct"), -0.10, -0.25, 0.35)
    # trainer win% in the BRIS "Routes" key stat vs rivals with the same stat
    x50 = _num(df, "xtran_wpct_50")
    if x50.isna().all():               # pipeline builds the raw only; center it here
        x50 = _center(df, _num(df, "tran_wpct_50"))
    new["xTrnRte_gpar26"] = _fill_clip(x50, 0.0, -13, 13)
    et = _num(df, "xEPS_LTTurf")
    new["xEPSturf3_gpar26"] = pd.Series(
        np.where(et.isna(), 0.0, np.where(et < -475, -1.0, np.where(et >= 2200, 1.0, 0.0))), index=df.index)

    # ---- segment-switched copies ----------------------------------------
    dc = gp_aw_dcell(df)
    spr = (dc == "S").to_numpy(); rte = ~spr
    new["qspS_gpa26"] = pd.Series(np.where(spr, _num(df, "qsp_kta13") - 1.0, 0.0), index=df.index)
    new["xSpdLikeA2s_gpa26"] = pd.Series(np.where(spr, new["xSpdLikeA2_gpa26"], 0.0), index=df.index)
    new["xEPSturf3R_gpa26"] = pd.Series(np.where(rte, new["xEPSturf3_gpar26"], 0.0), index=df.index)
    new["xLpLRr_gpa26"] = pd.Series(np.where(rte, _num(df, "xLpLR_gpdt26"), 0.0), index=df.index)
    new["xHBL3cR_gpa26"] = pd.Series(np.where(rte, _num(df, "xHBL3c"), 0.0), index=df.index)

    return pd.concat([df.drop(columns=[c for c in new if c in df.columns]),
                      pd.DataFrame(new, index=df.index)], axis=1)


GP_AW_VAR_ALIASES = {}

GP_AW_NEW_VARS = [
    "xSpdAWBest_gpa26", "xSpdLikeA2_gpa26", "xFDwps_gpa26", "xTrnRte_gpar26", "xEPSturf3_gpar26",
    "qspS_gpa26", "xSpdLikeA2s_gpa26", "xEPSturf3R_gpa26", "xLpLRr_gpa26", "xHBL3cR_gpa26",
]
