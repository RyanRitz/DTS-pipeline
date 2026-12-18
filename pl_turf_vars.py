"""
Global model-variable layer -- pooled (PL) turf additions (Layer 3).

The variables the pooled turf suite (frozen 2026-12-18; non-maiden turf at every
track without a flagship suite) needs that no earlier port builds, bit-exact to
AllModelVars.sas (section 10 plus the older definitions the cells reuse).
xHC_1stongrass is the shared standardized key-stat flag and is used as is.

Every name built here is new to the pipeline, so building it on every card is
inert for every other family. Race-centered values and indexes use the horses
present in the frame for that race, so this must run AFTER scratches are removed.
SAS "missing sorts low" comparisons are reproduced where they matter.
"""
import numpy as np
import pandas as pd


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


def build_pl_turf_vars(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    new = {}
    idx = df.index
    S = lambda a: pd.Series(np.asarray(a, dtype=float), index=idx)

    # age_dc: three-level age score from xbirthyear
    by = _num(df, "xbirthyear")
    new["age_dc"] = S(np.where(by.isna(), 0.0, np.where(by < -0.667, -0.04, np.where(by >= 0.5, 0.02, 0.0))))
    # BRIStt12t_gpt26: best speed at today's track; 0 for the race when < 3 horses have one
    bt = _num(df, "BRISSpeedTT_indr"); xb = _num(df, "xBestBRISSpeedTodaysTrack")
    new["BRIStt12t_gpt26"] = S(np.where(bt >= 3, np.where(xb.isna(), 0.0, np.clip(xb, -8, 8)), 0.0))
    # distwo_dmrm: mean(of xWorkoutDist1, xWorkoutDist2, 0) in routes; literal 0 in the mean
    w = pd.concat([_num(df, "xWorkoutDist1"), _num(df, "xWorkoutDist2")], axis=1)
    m3 = w.sum(axis=1, skipna=True) / (w.notna().sum(axis=1) + 1)
    route = _num(df, "sprint") == 0
    new["distwo_dmrm"] = S(np.clip(np.where(route, m3, 0.0), -100, 100))
    # efrbtn3_krt26: mean first-call beaten lengths, last 3 (missing slots skipped)
    fc = pd.concat([_num(df, f"xFrstCallBtnLngthsonly{i}") for i in (1, 2, 3)], axis=1).mean(axis=1)
    new["efrbtn3_krt26"] = _fill_clip(fc, -2.0, -4, 7)
    new["IEPS_LTTrack_gpt26"] = _fill_clip(_num(df, "IEPS_LTTrack"), 0.5, 0.2, 2.5)
    je = _num(df, "IJKYatDisJkyonTurfEarnings")
    new["iJkyErn_pltsc26"] = S(np.where(je.isna(), 1.0, np.minimum(je, 6)))
    wl = _num(df, "IHC_Wnrlastrace")
    new["iWnrLR_pltrc26"] = S(np.where(wl.isna(), 1.0, np.minimum(wl, 5)))
    # iWorkout_dc: mean of the workout-rank indexes, last 3 works (present ones)
    iw = pd.concat([_num(df, f"Iworkoutpctrnk{i}") for i in (1, 2, 3)], axis=1).mean(axis=1)
    new["iWorkout_dc"] = _fill_clip(iw, 1.0, 0.2, 2.0)
    new["jespkaaw13"] = _fill_clip(_num(df, "IJKYatDisJkyonTurfEPS"), 1.0, 0.2, 2.5)
    new["lrdate_sarm"] = _fill_clip(_num(df, "INumDaysSinceLastRace"), 1.75, 0.25, 2.5)
    # xGap2_pltc26: days between 2nd and 3rd race back, vs field; NOT clipped
    new["xGap2_pltc26"] = _num(df, "xDayssinceprevrace2").fillna(0.0)
    # xJKYatDisJkyEPS_dmrt: clip +-2500 dollars, /1000, halved in plain claiming (C) races
    jx = _fill_clip(_num(df, "xJKYatDisJkyonTurfEPS"), 0.0, -2500, 2500) / 1000.0
    rt = _g(df, "RaceType").fillna("").astype(str).str.strip()
    new["xJKYatDisJkyEPS_dmrt"] = S(np.where(rt == "C", jx / 2.0, jx))
    new["xstrtsFT12"] = _fill_clip(_num(df, "xStartsFASTDirt"), 0.0, -6, 6)
    x58 = _num(df, "xtran_wpct_58")
    new["xTrnTurfW_pltsn26"] = _fill_clip(x58, -7.0, -9, 12)

    return pd.concat([df.drop(columns=[c for c in new if c in df.columns]),
                      pd.DataFrame(new, index=idx)], axis=1)


PL_TURF_VAR_ALIASES = {}
