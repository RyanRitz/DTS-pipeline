"""
Global model-variable layer -- GP-dirt additions (Layer 3).

The 28 model variables the GP.Dirt.NonMaiden model needs that no other port
builds, bit-exact to GPX/PROGRAMS/BTSM_GP_DirtModel_2026.sas (frozen
2026-12-01, coefficients fitted on data through 2026-11-22). The model's other
21 variables come from model_vars.py (16), dmr_turf_vars.py (4) and
gp_turf_vars.py (1, xSpdBest3_rn26).

Consumed only by score_gp_dirt / attribution_gp_dirt, but built globally per
the architecture: every name here is new, so building them on every card is
inert for every other family.

SAS refs: search BTSM_GP_DirtModel_2026.sas for the variable name. Missing is
handled FIRST, then clip, exactly as the SAS if/else-if ladders do.

Race-centered variables subtract the mean over the horses present in the frame
for that race, so this must run AFTER scratches are removed.
"""
import numpy as np
import pandas as pd

RACE_GROUP = ["Track", "Date", "Race"]


def _g(df, c):
    """Case-insensitive column fetch (NaN Series if absent)."""
    if c in df.columns:
        return df[c]
    lc = {col.lower(): col for col in df.columns}
    a = lc.get(c.lower())
    return df[a] if a is not None else pd.Series(np.nan, index=df.index)


def _num(df, c):
    return pd.to_numeric(_g(df, c), errors="coerce")


def _fill_clip(s, fill, lo, hi):
    """if x=. then fill; else if x>hi then hi; else if x<lo then lo; else x."""
    s = pd.Series(s, index=s.index if hasattr(s, "index") else None, dtype=float)
    return pd.Series(np.where(s.isna(), fill, np.clip(s, lo, hi)), index=s.index)


def _race_mean(df, raw):
    """Race mean of the non-missing values (proc sql mean() skips missing)."""
    keys = [df[k] for k in RACE_GROUP if k in df.columns]
    if not keys:
        return pd.Series(raw.mean(), index=df.index)
    return raw.groupby(keys).transform("mean")


def _center(df, raw):
    """x = raw - race mean; missing where raw is missing."""
    raw = pd.Series(np.asarray(raw, dtype=float), index=df.index)
    return raw - _race_mean(df, raw)


def _days(df, later, earlier):
    """Days between two date columns (NaN where either is missing)."""
    a = pd.to_datetime(_g(df, later), errors="coerce")
    b = pd.to_datetime(_g(df, earlier), errors="coerce")
    return (a - b) / pd.Timedelta(days=1)


def build_gp_dirt_vars(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    new = {}
    n = len(df)

    # ---- shared by several cells (_gpd26) --------------------------------
    # xWoStr3_gpd26: mean over the last 3 works of log(workers that day / rank),
    # each counted only when both are >= 1; race-centered.
    tot = np.zeros(n); cnt = np.zeros(n)
    for i in (1, 2, 3):
        wn = _num(df, f"WorkoutNumOthDayDist{i}").to_numpy(dtype=float)
        wr = _num(df, f"WorkoutRankvsOth{i}").to_numpy(dtype=float)
        with np.errstate(invalid="ignore"):
            ok = (wn >= 1) & (wr >= 1)
        with np.errstate(all="ignore"):
            tot += np.where(ok, np.log(np.where(ok, wn, 1.0) / np.where(ok, wr, 1.0)), 0.0)
        cnt += ok
    r_wostr = np.where(cnt > 0, tot / np.where(cnt > 0, cnt, 1), np.nan)
    new["xWoStr3_gpd26"] = _fill_clip(_center(df, r_wostr), 0.0, -0.5, 1.5)

    # BRIS class par per past line, race-centered, with the 5.sas rule that a raw
    # par of 0 means "no par published" and is MISSING (5.sas: if xx{i}=0 then
    # xx{i}=.). The shared xBRISSpeedParforClsLvl{i} columns keep 0 as a value,
    # which disagrees with the SAS builds (reported 2026-12-01; shared layer left
    # alone pending Ryan's decision), so GP dirt rebuilds them locally.
    xcp = []
    for i in range(1, 11):
        r = _num(df, f"BRISSpeedParforClsLvl{i}")
        xcp.append(_center(df, r.where(r != 0, np.nan)))
    xcp = pd.concat(xcp, axis=1)
    # xClsPar10_gpd26: mean class par over the last 10 races (already centered)
    new["xClsPar10_gpd26"] = _fill_clip(xcp.mean(axis=1, skipna=True), -6.0, -7, 7)
    # lrclass_avg3_gpd26: master lrclass_avg3_alt on the same corrected lines
    # (each of lines 1-3 clipped +-6, missing skipped, all missing -> 0)
    new["lrclass_avg3_gpd26"] = xcp.iloc[:, :3].clip(-6, 6).mean(axis=1, skipna=True).fillna(0.0)

    # xSecMrgLR_gpd26: second-place margin, last race, centered
    new["xSecMrgLR_gpd26"] = _fill_clip(_num(df, "xSecPlaceMargin1"), 0.0, -2.5, 3)

    # xJky2yWP_gpd26: jockey win+place %, previous + current year pooled.
    def _sum(cols):
        m = pd.concat([_num(df, c) for c in cols], axis=1)
        return m.sum(axis=1, skipna=True).where(m.notna().any(axis=1), np.nan)
    st = _sum(["JockeyPrvYrStrts", "JockeyCurYrStrts"])
    wp = _sum(["JockeyPrvYrWins", "JockeyPrvYrPlac", "JockeyCurYrWins", "JockeyCurYrPlac"])
    r_jky = (wp / st).where(st > 0, np.nan)
    new["xJky2yWP_gpd26"] = _fill_clip(_center(df, r_jky), -0.07, -0.15, 0.15)

    # ---- sprint (_gpds26) -------------------------------------------------
    new["xDistWP_gpds26"] = _fill_clip(_num(df, "xLTrecTodaydistWPpct"), -0.02, -0.50, 0.55)
    # rail: innermost runner after scratches (effpost = gate-order rank)
    new["rail_gpds26"] = (_num(df, "effpost") == 1).astype(float)
    # drf1: smwvar2_dmrm = xDRFSpeedRating1/6 clipped +-2; missing -> 0
    drf = _num(df, "xDRFSpeedRating1")
    new["drf1_gpds26"] = pd.Series(np.where(drf.isna(), 0.0, np.clip(drf / 6.0, -2, 2)), index=df.index)
    # xLay90: >90 days since last race (missing -> 0), centered
    new["xLay90_gpds26"] = _center(df, (_num(df, "NumDaysSinceLastRace") > 90).astype(float))

    # ---- mile (_gpdm26) ---------------------------------------------------
    # jockey earnings at the distance, centered, $000; clip is on RAW dollars
    je = _num(df, "xJKYatDisJkyonTurfEarnings")
    new["xJkyDistErn_gpdm26"] = pd.Series(
        np.where(je.isna(), 0.0, np.where(je > 12000000, 12000.0,
                 np.where(je < -8000000, -8000.0, je / 1000.0))), index=df.index)
    # last race at 7f to 1 mile; abs() for "about" distances
    d1 = _num(df, "Distanceinyards1").abs()
    new["xLRlike_gpdm26"] = _center(df, ((d1 >= 1540) & (d1 <= 1760)).astype(float))
    # bullet works since the last race (cap 2) and works in the last 30 days (cap 3)
    ndslr = _num(df, "NumDaysSinceLastRace").to_numpy(dtype=float)
    bull = np.zeros(n); wk30 = np.zeros(n)
    for i in range(1, 13):
        gap = _days(df, "Date", f"WorkoutDate{i}").to_numpy(dtype=float)
        has = ~np.isnan(gap)
        b = _num(df, f"workouttime{i}Bullet").to_numpy(dtype=float)
        with np.errstate(invalid="ignore"):
            bull += (b == 1) & has & (np.isnan(ndslr) | (gap < ndslr))
            wk30 += has & (gap <= 30)
    new["xBullSince_gpdm26"] = _center(df, np.minimum(bull, 2))

    # ---- two-turn ---------------------------------------------------------
    # daysoff_dmrm: average days off over last 3 above the field average (flag)
    # averagedaysoffoa3 = mean(of NumDaysSinceLastRace, Dayssinceprevrace1-2), SAS
    # mean() skipping missing (MasterReadinCleanup). Built here from the raws: the
    # shared features.AverageDaysOffOA3 reads 'DaysSincePrevRace{i}', which does not
    # exist (schema spells it 'Dayssinceprevrace{i}'), so it equals NDSLR alone.
    ado = pd.concat([_num(df, "NumDaysSinceLastRace"), _num(df, "Dayssinceprevrace1"),
                     _num(df, "Dayssinceprevrace2")], axis=1).mean(axis=1, skipna=True)
    new["daysoff_dmrm"] = (_center(df, ado) > 0).astype(float)
    # frontb_sard: mean(of x1, x2, x3, 0) -- the literal 0 counts in the mean
    fb = pd.concat([_num(df, f"xFrontBandagesindicator{i}") for i in (1, 2, 3)], axis=1)
    new["frontb_sard"] = (fb.sum(axis=1, skipna=True) / (fb.notna().sum(axis=1) + 1)).clip(-0.25, 0.6)
    new["IEPS_LTTrack_gptnc26"] = _fill_clip(_num(df, "IEPS_LTTrack"), 0.2, 0.2, 3.0)
    new["xLpLR_gpdt26"] = _fill_clip(_num(df, "xBRISLatePaceFig1"), 0.0, 0, 15)
    # trainer win% in the BRIS "Dirt starts" key stat (first matching slot; 20+ starts)
    r_tdw = np.full(n, np.nan); found = np.zeros(n, dtype=bool)
    for i in range(1, 7):
        cat = _g(df, f"KeyTrnrStatCategory{i}").astype("string").str.strip().str.lower().fillna("")
        hit = (cat == "dirt starts").to_numpy(dtype=bool) & ~found
        ks = _num(df, f"KeyStatofstarts{i}").to_numpy(dtype=float)
        kw = _num(df, f"KeyStatWinpct{i}").to_numpy(dtype=float)
        with np.errstate(invalid="ignore"):
            r_tdw = np.where(hit & (ks >= 20), kw, r_tdw)
        found |= hit
    new["xTrnDirtWP_gpdt26"] = _fill_clip(_center(df, r_tdw), 0.0, -6, 8)

    # ---- trainer angle vs rivals with the same angle (0 unless 2+ carry it) ----
    def _xtran(k):
        x = _num(df, f"xtran_wpct_{k}")
        if x.isna().all():
            x = _center(df, _num(df, f"tran_wpct_{k}"))
        return _fill_clip(x, 0.0, -15, 15)
    new["xClmRep_gpdsc26"] = _xtran(31)      # claim repeater
    new["xClm1stT_gpdmc26"] = _xtran(2)      # first start after a claim
    new["xLay4690T_gpdmc26"] = _xtran(21)    # 46-90 days away

    # ---- mile-claim (_gpdmc26) -------------------------------------------
    tw = _num(df, "xTrainerCurYrWins")
    new["TrnCYw3_gpdmc26"] = pd.Series(np.where(tw > 1.4, 1.0, np.where(tw < -1.3, -1.0, 0.0)), index=df.index)
    fdw = _num(df, "IfastdirtWpct")
    new["iFDwp_gpdmc26"] = pd.Series(np.where(fdw.isna(), 1.0, np.where(fdw > 2, 2.0, fdw)), index=df.index)
    new["xWk30_gpdmc26"] = _center(df, np.minimum(wk30, 3))

    # ---- sprint-nonclaim (_gpdsn26) --------------------------------------
    new["xBlnk3_gpdsn26"] = (_num(df, "xHC_Blinkersoff").fillna(0) + _num(df, "xHC_Blnkrbackon").fillna(0)
                             - _num(df, "xHC_1stTimeBlinkers").fillna(0))
    new["xTrkWP_gpdsn26"] = _fill_clip(_num(df, "xLTrecTodaytrackWPpct"), 0.0, -0.35, 0.50)
    s = np.zeros(n); c = np.zeros(n)
    for i in (1, 2):
        ks = _num(df, f"KeyStatofstarts{i}").to_numpy(dtype=float)
        iw = _num(df, f"IKeyStatWinpct{i}").to_numpy(dtype=float)
        with np.errstate(invalid="ignore"):
            ok = (ks >= 10) & ~np.isnan(iw)
        s += np.where(ok, iw, 0.0); c += ok
    new["iKS12_gpdsn26"] = pd.Series(np.where(c == 0, 0.3, np.clip(s / np.where(c > 0, c, 1), 0.3, 2.0)), index=df.index)

    # ---- sprint-claim (_gpdsc26) -----------------------------------------
    cp = _num(df, "ClaimingPriceofhorse")
    lvl = cp.where(cp > 0, np.nan)
    m = _race_mean(df, lvl)
    new["iClmTag_gpdsc26"] = _fill_clip((lvl / m).where(m > 0, np.nan), 1.0, 0.85, 1.15)
    fd = _num(df, "xEPS_LTFastDirt")
    new["xEPSfd_gpdsc26"] = pd.Series(
        np.where(fd.isna(), -0.9, np.where(fd > 7000, 7.0, np.where(fd < -7000, -7.0, fd / 1000.0))), index=df.index)
    wd1 = _days(df, "Date", "WorkoutDate1")
    new["xWoDays_gpdsc26"] = _center(df, np.where(wd1.isna(), 45.0, np.minimum(wd1, 45)))

    return pd.concat([df.drop(columns=[c for c in new if c in df.columns]),
                      pd.DataFrame(new, index=df.index)], axis=1)


# coefficient name -> the frame column the GP dirt model reads instead.
# Empty unless a shared name turns out to differ from what the cells were fitted on.
GP_DIRT_VAR_ALIASES = {
    "lrclass_avg3_alt": "lrclass_avg3_gpd26",   # class par 0 -> missing (5.sas); shared copy keeps 0
}

GP_DIRT_NEW_VARS = [
    "lrclass_avg3_gpd26",
    "xWoStr3_gpd26", "xClsPar10_gpd26", "xSecMrgLR_gpd26", "xJky2yWP_gpd26",
    "xDistWP_gpds26", "rail_gpds26", "drf1_gpds26", "xLay90_gpds26",
    "xJkyDistErn_gpdm26", "xLRlike_gpdm26", "xBullSince_gpdm26",
    "daysoff_dmrm", "frontb_sard", "IEPS_LTTrack_gptnc26", "xLpLR_gpdt26", "xTrnDirtWP_gpdt26",
    "xClmRep_gpdsc26", "xClm1stT_gpdmc26", "xLay4690T_gpdmc26",
    "TrnCYw3_gpdmc26", "iFDwp_gpdmc26", "xWk30_gpdmc26",
    "xBlnk3_gpdsn26", "xTrkWP_gpdsn26", "iKS12_gpdsn26",
    "iClmTag_gpdsc26", "xEPSfd_gpdsc26", "xWoDays_gpdsc26",
]
