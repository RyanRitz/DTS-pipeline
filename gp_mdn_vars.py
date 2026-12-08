"""
Global model-variable layer -- GP maiden additions (Layer 3).

Builds the variables the GP.Maiden suite (frozen 2026-12-07, dirt + turf + Tapeta,
racetype M/S/MO) needs that no earlier port builds, bit-exact to AllModelVars.sas
(sections 6 and 8 plus the older definitions the maiden cells reuse) and the
maiden program's prep chain.

Experience switch: fts_gpm26 = (RaceDate1 missing), exp_gpm26 = 1 - fts_gpm26.
  *E variables = exp_gpm26 x finished variable (fill included)  -> 0 for debut horses
  *F variables = fts_gpm26 x finished variable                  -> 0 for raced horses
Index variables are switched as they are (not minus 1), exactly as fitted.

Reuses (unchanged) variables from model_vars.py, gp_turf_vars.py, gp_dirt_vars.py
and gp_aw_vars.py, so this runs after all of them. Every name built here is new to
the pipeline, so building it on every card is inert for every other family.
Race-centered values use the horses present in the frame for that race, so this
must run AFTER scratches are removed.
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


def _upper(df, c):
    return _g(df, c).fillna("").astype(str).str.strip().str.upper()


def gp_mdn_cells(df):
    """(scell, dcell, ccell) exactly as the maiden program routes them."""
    surf = _upper(df, "Surface"); aw = _upper(df, "TodaysAllWeatherSurface")
    scell = np.where(surf == "T", "T", np.where(aw == "A", "A", "D"))
    spr = _num(df, "sprint").fillna(0).astype(int) == 1
    dcell = np.where(spr, "S", "R")
    ccell = np.where(_upper(df, "RaceType") == "M", "C", "N")
    return (pd.Series(scell, index=df.index), pd.Series(dcell, index=df.index),
            pd.Series(ccell, index=df.index))


def _keystat(df, label):
    """First KeyTrnrStatCategory slot whose text is `label`; its win% if 20+ starts."""
    n = len(df); r = np.full(n, np.nan); found = np.zeros(n, dtype=bool)
    for i in range(1, 7):
        cat = _g(df, f"KeyTrnrStatCategory{i}").astype("string").str.strip().str.lower().fillna("")
        hit = (cat == label).to_numpy(dtype=bool) & ~found
        ks = _num(df, f"KeyStatofstarts{i}").to_numpy(dtype=float)
        kw = _num(df, f"KeyStatWinpct{i}").to_numpy(dtype=float)
        with np.errstate(invalid="ignore"):
            r = np.where(hit & (ks >= 20), kw, r)
        found |= hit
    return r


def build_gp_mdn_vars(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    new = {}
    idx = df.index
    S = lambda a: pd.Series(np.asarray(a, dtype=float), index=idx)

    fts = S(_g(df, "RaceDate1").isna().astype(float))
    exp = 1.0 - fts
    new["fts_gpm26"] = fts
    new["exp_gpm26"] = exp
    new["xfts_gpm26"] = _center(df, fts)

    # ---- older definitions the maiden cells reuse (not yet in Python) -----
    new["iEPSdist_gpds26"] = _fill_clip(_num(df, "IEPS_LTDist"), 1.0, 0.2, 2.5)
    new["xBRIS_AW_gpt26"] = _fill_clip(_num(df, "xBRISSpeedAllWeather"), 0.0, -3, 3)
    new["xBspdT_gpt26"] = _fill_clip(_num(df, "xBestBRISSpdTurf"), -3.9, -11, 10)
    new["xtran_st_44_ko25"] = _fill_clip(_num(df, "xtran_st_44"), 0.0, -300, 300)
    bd = _num(df, "xBestBRISSpdDist")
    nbd = _num(df, "BestBRISSpdDist").notna().astype(float).groupby(_keys(df)).transform("sum")
    new["BRISDistKOct26"] = S(np.where(nbd > 3, np.where(bd.isna(), 0.0, np.clip(bd, -10, 10)), 0.0))
    new["xJkyPYwp_gpd26"] = _fill_clip(_num(df, "xJockeyPrvYrWPpct"), -0.10, -0.15, 0.15)
    new["jpywkaaw13"] = _fill_clip(_num(df, "IJockeyPrvYrWpct"), 1.0, 0.5, 1.4)
    new["xdspdslp3_keeot"] = _fill_clip(_num(df, "xdspdslp3"), 0.0, -10, 10)
    lw = _num(df, "xLastWOatTT")
    lwd = S(np.where(lw > 0.5, 0.5, np.where(lw < -0.5, -0.5, lw)))
    spr = _num(df, "sprint") == 1
    new["xLastWOatTT_dmrd"] = S(np.where(spr, lwd / 2, lwd))

    # ---- section 6: switched copies of existing variables -----------------
    for name, src, sw in [
        ("xWk30E_gpm26", "xWk30_gpdmc26", exp), ("lrclsE_gpm26", "lrclass_avg3_alt", exp),
        ("xbrispyE_gpm26", "xbrispy_kaaw13", exp), ("xFcPct3E_gpm26", "xFcPct3_rc26", exp),
        ("xSpdLike2E_gpm26", "xSpdLike2_sc26", exp), ("woTimeF_gpm26", "wotimefrlg_keeom", fts),
        ("xJkyDErnF_gpm26", "xJkyDistErn_gpdm26", fts), ("xBullF_gpm26", "xBullSince_gpdm26", fts),
        ("xTrnDirtF_gpm26", "xTrnDirtWP_gpdt26", fts)]:
        new[name] = sw * _num(df, src)

    # ---- 8.1 core-level variables ---------------------------------------
    ap = _num(df, "xAuctionPrice")
    new["xAucPri_gpm26"] = S(np.where(ap.isna(), -23.0, np.where(ap > 55000, 55.0, np.where(ap < -50000, -50.0, ap / 1000))))
    ec = _num(df, "xEPS_LTCyr")
    new["xEPScy_gpm26"] = S(np.where(ec.isna(), 2.0, np.where(ec > 10000, 10.0, np.where(ec < -1300, -1.3, ec / 1000))))
    new["xDRF2_gpm26"] = _fill_clip(_num(df, "xDRFSpeedRating2"), 9.0, -12, 14)
    new["xLWOttE_gpm26"] = S(np.where(fts == 1, 0.0, np.where(lw.isna(), 0.0, np.clip(lw, -0.5, 0.5))))
    new["appr_gpm26"] = S((_num(df, "Apprenticewgtallowifany") > 0).astype(float))
    # workout strength over the last 8 works
    tot = np.zeros(len(df)); cnt = np.zeros(len(df))
    for i in range(1, 9):
        wn = _num(df, f"WorkoutNumOthDayDist{i}").to_numpy(dtype=float)
        wr = _num(df, f"WorkoutRankvsOth{i}").to_numpy(dtype=float)
        with np.errstate(invalid="ignore"):
            ok = (wn >= 1) & (wr >= 1)
        with np.errstate(all="ignore"):
            tot += np.where(ok, np.log(np.where(ok, wn, 1.0) / np.where(ok, wr, 1.0)), 0.0)
        cnt += ok
    new["xWoStr8_gpm26"] = _fill_clip(_center(df, np.where(cnt > 0, tot / np.where(cnt > 0, cnt, 1), np.nan)), 0.0, -0.5, 1.5)
    new["xTrnPYwps_gpm26"] = _fill_clip(_num(df, "xTrainerPrvYrWPSpct"), -0.05, -0.13, 0.20)
    new["xTrnMdnClm_gpm26"] = _fill_clip(_center(df, _keystat(df, "maiden clming")), 0.0, -10, 12)

    # ---- sub-model switched copies -----------------------------------------
    new["iEPSdistE_gpms26"] = exp * new["iEPSdist_gpds26"]
    new["xWoStr3F_gpms26"] = fts * _num(df, "xWoStr3_gpd26")
    new["xTrnCYwinF_gpms26"] = fts * _num(df, "xTrnCYwinp_kst26")
    new["xtranSt44E_gpms26"] = exp * new["xtran_st_44_ko25"]
    new["railE_gpms26"] = exp * _num(df, "rail_gpds26")
    new["xSpdBest3E_gpmr26"] = exp * _num(df, "xSpdBest3_rn26")
    new["xDsPRnE_gpmr26"] = exp * _num(df, "xBRIS_DsPRn_dc")
    new["xClmDropE_gpmr26"] = exp * _num(df, "xClmDrop_rc26")
    new["xWoStr8F_gpmc26"] = fts * new["xWoStr8_gpm26"]
    new["xTrnCYwpctF_gpmc26"] = fts * _num(df, "xTrnCYwpct_kst26")
    new["xJky2yWPF_gpmn26"] = fts * _num(df, "xJky2yWP_gpd26")
    new["xAucPriF_gpmn26"] = fts * (new["xAucPri_gpm26"] + 23)
    new["lp1E_gpmt26"] = exp * _num(df, "lp1_nc")

    # ---- 8.2 sprint / 8.3 route -------------------------------------------
    hs = _num(df, "xHC_Sprints")
    new["xHCsprE_gpms26"] = S(np.where(fts == 1, 0.0, np.where(hs < -0.05, -1.0, np.where(hs > 0.13, 1.0, 0.0))))
    new["xSSRte_gpmr26"] = _fill_clip(_num(df, "xHC_SprntSprntRte"), 0.0, -0.25, 0.90)
    q = _num(df, "xQSP_2025")
    new["xQSPends_gpmr26"] = S(np.where(q.isna(), -2.0, np.where(q < -1.5, np.maximum(q, -3.5) + 1.5,
                                np.where(q > 1.5, np.minimum(q, 4.0) - 1.5, 0.0))))

    # ---- 8.4 dirt -----------------------------------------------------------
    new["xFldLR_gpmd26"] = _fill_clip(_num(df, "xNumofentrants1"), 0.0, -4, 4)
    et = _num(df, "xEarningsLTRecTodayTrack")
    new["xEarnTrk_gpmd26"] = S(np.where(et.isna(), 0.0, np.where(et > 4000, 4.0, np.where(et < -3500, -3.5, et / 1000))))
    bs = np.full(len(df), np.nan)
    for i in range(1, 8):
        wn = _num(df, f"WorkoutNumOthDayDist{i}").to_numpy(dtype=float)
        with np.errstate(invalid="ignore"):
            ok = wn >= 1
        bs = np.where(ok, np.where(np.isnan(bs), 0.0, bs) + np.where(ok, wn, 0.0), bs)
    wb = _center(df, bs)
    new["xWoBusyE_gpmd26"] = S(np.where((fts == 1) | wb.isna(), 0.0, np.where(wb > 250, 2.5, np.where(wb < -150, -1.5, wb / 100))))

    # ---- 8.5 turf -----------------------------------------------------------
    scell, dcell, _ = gp_mdn_cells(df)
    new["xDRF2ts_gpmt26"] = S(np.where((scell == "T") & (dcell == "S"), new["xDRF2_gpm26"] - 9, 0.0))
    new["xTrnDebTurf_gpmt26"] = _fill_clip(_center(df, _keystat(df, "debut turf")), 0.0, -10, 12)

    # ---- 8.6 Tapeta ---------------------------------------------------------
    new["xAucPriF_gpma26"] = S(np.where(fts == 1, np.where(ap.isna(), 0.0, (np.clip(ap, -30000, 55000) + 30000) / 1000), 0.0))

    # ---- 8.7 claiming / 8.8 non-claiming -------------------------------------
    w1 = _num(df, "xWeight1")
    new["xWtLRlo_gpmc26"] = S(np.where(w1.isna(), 0.0, np.clip(w1, -6, 0)))
    new["iJkyCMwps_gpmc26"] = _fill_clip(_num(df, "IJockeyCurMtWPSpct"), 0.65, 0.60, 1.30)
    new["xTfPRn_gpmn26"] = _fill_clip(_num(df, "xBRIS_TfPRn"), 0.0, -12, 12)

    # sprint-only Quirin speed points index (qspS_gpa26 in the turf cell), on the SAS
    # master's index: QSP / race mean with first-time starters INCLUDED at their raw
    # value (BRIS gives a debut horse 0). The shared IQuirinstyleSpeedPoints is built
    # after features nulls debut QSP, so it drops them from the mean and gives them 1.
    q0 = _num(df, "QuirinstyleSpeedPoints").where(fts == 0, 0.0)
    qm = _race_mean(df, q0)
    iq = pd.Series(np.where(qm.isna() | (qm == 0), 1.0, np.where(q0.isna(), np.nan, q0 / qm)), index=idx)
    qk = _fill_clip(iq, 1.0, 0.5, 2.5)
    new["qspS_gpm26"] = S(np.where(dcell == "S", qk - 1.0, 0.0))

    return pd.concat([df.drop(columns=[c for c in new if c in df.columns]),
                      pd.DataFrame(new, index=idx)], axis=1)


GP_MDN_VAR_ALIASES = {"qspS_gpa26": "qspS_gpm26"}
