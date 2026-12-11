"""
Global model-variable layer -- pooled (PL) dirt additions (Layer 3).

The variables the pooled dirt suite (frozen 2026-12-10; non-maiden dirt at every
track without a flagship suite) needs that no earlier port builds, bit-exact to
AllModelVars.sas (section 9 plus the older definitions the pooled cells reuse)
and the pooled program's prep chain.

trnrtop2stat_pld26 rebuilds trnrtop2stat_keeom on the SAS definition under a
pool-only name (aliased in score_pl_dirt): the shared features.py builder looks
for 'KeyStatofStarts{i}', which the DRF schema spells 'KeyStatofstarts{i}', so the
shared column is never built. No live model reads it. qspS_gpa26 (sprint cell) is
aliased onto qspS_gpm26 (gp_mdn_vars): the SAS-master Quirin index with first-time
starters counted at their raw 0, as the pooled cells were fitted.

Every name built here is new to the pipeline, so building it on every card is
inert for every other family. Race-centered values use the horses present in the
frame for that race, so this must run AFTER scratches are removed.
"""
import numpy as np
import pandas as pd

RACE_GROUP = ["Track", "Date", "Race"]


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


def _keys(df):
    return [df[k] for k in RACE_GROUP if k in df.columns]


def _race_mean(df, raw):
    k = _keys(df)
    return raw.groupby(k).transform("mean") if k else pd.Series(raw.mean(), index=df.index)


def _center(df, raw):
    raw = pd.Series(np.asarray(raw, dtype=float), index=df.index)
    return raw - _race_mean(df, raw)


def build_pl_dirt_vars(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    new = {}
    idx = df.index
    n = len(df)
    S = lambda a: pd.Series(np.asarray(a, dtype=float), index=idx)

    # ---- older definitions the pooled cells reuse ------------------------
    # EarlySpeedM: mean of the five 2f pace figures, only when all five exist
    tf = pd.concat([_num(df, f"xBRISTwofPaceFig{i}") for i in range(1, 6)], axis=1)
    tmp = tf.mean(axis=1).where(tf.notna().all(axis=1))
    es = _num(df, "EarlySpeed")
    new["EarlySpeedM"] = S(np.where(tmp.isna(), 0.0, np.where(es > 10, 10.0, np.where(es < -10, -10.0, tmp))))
    # iKS12_gpd26: mean of key-stat win% index, slots 1-2 with 10+ starts
    s = np.zeros(n); c = np.zeros(n)
    for i in (1, 2):
        ks = _num(df, f"KeyStatofstarts{i}").to_numpy(dtype=float)
        iw = _num(df, f"IKeyStatWinpct{i}").to_numpy(dtype=float)
        with np.errstate(invalid="ignore"):
            ok = (ks >= 10) & ~np.isnan(iw)
        s += np.where(ok, iw, 0.0); c += ok
    new["iKS12_gpd26"] = _fill_clip(S(np.where(c > 0, s / np.where(c > 0, c, 1), np.nan)), 0.64, 0.15, 2.5)
    new["jockeps_sard"] = _fill_clip(_num(df, "xJKYatDisJkyonTurfEPS"), 0.0, -2000, 2000)
    new["KY_sart"] = _fill_clip(_num(df, "xKYBred"), 0.0, -0.75, 0.75)
    new["L2_BRISChange"] = _fill_clip(_num(df, "xbspdslp2"), 0.0, -10, 10)
    # time per furlong, last race (5.sas: FinalTime1 / (yards1 / 220), abs on both)
    ft = _num(df, "FinalTime1").abs(); d1 = _num(df, "Distanceinyards1").abs()
    tpf = (ft / (d1 / 220.0)).where(ft.notna() & d1.notna())
    new["LR_TimePerFurlong"] = _fill_clip(_center(df, tpf), 0.0, -0.5, 0.5)
    icm = _num(df, "ITrainerCurMtWPSpct"); tsm = _num(df, "TrainerStsCurrentMeet")
    new["trncmwps_sarm"] = S(np.where(tsm >= 3, np.where(icm.isna(), 1.0, np.clip(icm, 0.3, 2.0)), 1.0))
    st = _num(df, "StartsLTRecTodayTrack"); tw = _num(df, "xLTrecTodaytrackWPpct")
    # SAS: "xLTrec... < .33" is true for a missing value -> -1 when the horse has started here
    new["wpattrack_dmrd"] = S(np.where((st > 0) & (tw >= 0.33), 4.0,
                                       np.where((st > 0) & ((tw < 0.33) | tw.isna()), -1.0, 0.0)))
    r9 = _num(df, "R9").fillna(0); r10 = _num(df, "R10").fillna(0); r11 = _num(df, "R11").fillna(0)
    new["xJkyTrnWP_gpmd26"] = _center(df, (r10 + r11 + 2) / (r9 + 10))
    new["xSpdLR_gpd26"] = _fill_clip(_num(df, "xBRISSpeedRating1"), -3.5, -12, 10)
    k1 = _num(df, "KeyStatofstarts1"); k2 = _num(df, "KeyStatofstarts2")
    i1 = _num(df, "IKeyStatWinpct1"); i2 = _num(df, "IKeyStatWinpct2")
    both = (k1 >= 10) & (k2 >= 10)
    s12 = np.where(i1.isna() & i2.isna(), np.nan, i1.fillna(0) + i2.fillna(0))   # SAS sum(of ...)
    t2 = np.asarray(np.where(both, s12, np.where(k2 >= 10, i2, np.where(k1 >= 10, i1, 1.0))), dtype=float)
    # SAS "if x < .75 then x = .75" also catches a missing x (missing sorts low)
    new["trnrtop2stat_pld26"] = S(np.where(np.isnan(t2), 0.75, np.clip(t2, 0.75, 3.25)))

    # xLpLikeD_gpd26: late pace in the 2 most recent like-condition dirt lines
    today = _num(df, "Distanceinyards").to_numpy(dtype=float)
    tspr = np.isnan(today) | (np.abs(today) <= 1540)
    ns = np.zeros(n); sm = np.zeros(n)
    for i in range(1, 11):
        sf = _g(df, f"Surface{i}").fillna("").astype(str).str.strip().str.upper().to_numpy() == "D"
        ds = _num(df, f"Distanceinyards{i}").to_numpy(dtype=float)
        lp = _num(df, f"BRISLatePaceFig{i}").to_numpy(dtype=float)
        with np.errstate(invalid="ignore"):
            like = sf & ~np.isnan(ds) & ((np.abs(ds) <= 1540) == tspr) & ~np.isnan(lp) & (ns < 2)
        sm += np.where(like, lp, 0.0); ns += like
    r_lp = S(np.where(ns > 0, sm / np.where(ns > 0, ns, 1), np.nan))
    new["xLpLikeD_gpd26"] = _fill_clip(r_lp - _race_mean(df, r_lp), 1.3, -29.1, 18.8)

    # ---- section 9 ----------------------------------------------------------
    bt = _num(df, "BRISSpeedTT_indr"); xb = _num(df, "xBestBRISSpeedTodaysTrack")
    # SAS: "BRISSpeedTT_indr < 3" is true for a missing count
    new["xBRIStrk_pld26"] = S(np.where(bt.isna() | (bt < 3), 0.0, np.where(xb.isna(), 2.0, np.clip(xb, -10, 12))))
    p3 = pd.concat([_num(df, f"xPurse{i}") for i in (1, 2, 3)], axis=1).mean(axis=1)
    new["xpurse3_plds26"] = S(np.where(p3.isna(), 0.0, np.clip(p3, -15000, 40000) / 1000))
    new["dropAng_pldr26"] = S(((_num(df, "HC_Dropsoffwin") == 1) | (_num(df, "HC_Dropsoffclaim") == 1)).astype(float))
    hs = pd.concat([_num(df, f"xBRISSpeedRating{i}") for i in (4, 5, 6)], axis=1)
    new["xHistSpd_pldn26"] = S(np.where(hs.notna().sum(axis=1) < 2, 3.0, np.clip(hs.mean(axis=1), -4, 12)))
    x50 = _num(df, "xtran_wpct_50")
    if x50.isna().all():
        x50 = _center(df, _num(df, "tran_wpct_50"))
    new["xTrnRte_pldrc26"] = _fill_clip(x50, 0.0, -10, 7)
    wd = _num(df, "xWorkoutDate6")
    dd = np.clip(wd, -250, 200)
    new["xWo6Span_pldrn26"] = S(np.where(wd.isna(), -5.0, np.sign(dd) * np.sqrt(np.abs(dd))))
    new["xTrnCMw_pldrn26"] = _fill_clip(_num(df, "xTrainerCurMtWpct"), 0.015, -0.12, 0.08)
    kw = _num(df, "KeyStatWinpct1"); kst = _num(df, "KeyStatofstarts1")
    ksrel1 = S(np.where((kst > 0) & kw.notna(), (kw * kst + 20 * 15.7) / (kst + 20), 15.7))
    new["xKSrel1_pldsn26"] = _fill_clip(_center(df, ksrel1), 0.0, -12, 16)

    return pd.concat([df.drop(columns=[c for c in new if c in df.columns]),
                      pd.DataFrame(new, index=idx)], axis=1)


PL_DIRT_VAR_ALIASES = {"trnrtop2stat_keeom": "trnrtop2stat_pld26", "qspS_gpa26": "qspS_gpm26"}
