"""
Global model-variable layer -- pooled (PL) maiden additions (Layer 3).

Builds the 23 variables the pooled maiden suite (frozen 2026-12-27; racetype
M / S / MO on dirt, turf and all-weather at every non-flagship track) needs that
no earlier port exposes, bit-exact to AllModelVars.sas:
  section 11 (built for this suite): iJkyEPS_plm26 xBspdRY_plm26 xQSP_plm26
    mswITM_plmc26 xStDist_plmr26 iTrnMSW_plmt26 xPSaw_plma26 xPostWO_plma26
    xKS1msw_plma26 trnNew_plmc26 xShipWp_plmc26 xTrnMSWitm_plmn26
  older definitions no ported suite used: iAucPri_gpma26 xwotpf_keeot
    xSpdLikeD2_gpd26 trncmwp_dmrt xblinkchg26 ipurse_kta13_1 iJkyDistEPS_gpdc26
    xEPScy_pldr26 xTrnPYwp_plds26 xBspdRY_gpt26, plus xjkypywdmr (model_vars
    computes it only as a local).
Kept as built (SAS missing sorts low): xwotpf_keeot missing -> -0.5,
ipurse_kta13_1 missing -> 0.25, trncmwp_dmrt 4+ meet starts and missing -> -0.25.
Race-centered / indexed values use the horses present (run AFTER scratches).
Every name is new to the pipeline, so building it on every card is inert for
every other family.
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


def _txt(df, c):
    return _g(df, c).astype("string").fillna("").str.strip()


def _fill_clip(s, fill, lo, hi):
    s = pd.Series(np.asarray(s, dtype=float), index=s.index)
    return pd.Series(np.where(s.isna(), fill, np.clip(s, lo, hi)), index=s.index)


def _keys(df):
    return [df[k] for k in RACE_GROUP if k in df.columns]


def _race_mean(df, raw):
    raw = pd.Series(np.asarray(raw, dtype=float), index=df.index)
    k = _keys(df)
    return raw.groupby(k).transform("mean") if k else pd.Series(raw.mean(), index=df.index)


def _x(df, raw):
    """SAS standardized difference: value - race mean (missing stays missing)."""
    raw = pd.Series(np.asarray(raw, dtype=float), index=df.index)
    return raw - _race_mean(df, raw)


def _i(df, raw):
    """Pipeline index convention (features._SUPPLEMENT_VARS): value / race mean;
    1 when the race mean is missing or 0; missing stays missing."""
    raw = pd.Series(np.asarray(raw, dtype=float), index=df.index)
    ave = _race_mean(df, raw)
    return pd.Series(np.where(ave.isna() | (ave == 0), 1.0,
                              np.where(raw.isna(), np.nan, raw / ave)), index=df.index)


def _lowclip(x, lo, hi):
    """SAS 'if x>hi then hi; else if x<lo then lo; else x' -- missing lands on lo."""
    x = pd.Series(np.asarray(x, dtype=float), index=x.index)
    return pd.Series(np.where(x.isna(), lo, np.clip(x, lo, hi)), index=x.index)


def build_pl_mdn_vars(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    idx = df.index
    S = lambda a: pd.Series(np.asarray(a, dtype=float), index=idx)
    new = {}
    rt = _txt(df, "RaceType").str.upper()
    is_s = (rt == "S").to_numpy()

    # ---- older definitions --------------------------------------------------
    new["iAucPri_gpma26"] = _fill_clip(_num(df, "IAuctionPrice"), 0.65, 0.30, 2.50)
    new["iJkyDistEPS_gpdc26"] = _fill_clip(_num(df, "IJKYatDisJkyonTurfEPS"), 0.45, 0.0, 2.0)
    new["ipurse_kta13_1"] = _lowclip(_num(df, "IPurse1"), 0.25, 2.5)
    new["xwotpf_keeot"] = _lowclip(_num(df, "xwotimeperfrlg1"), -0.5, 0.5)
    new["xBspdRY_gpt26"] = _fill_clip(_num(df, "xBestBRISSpeedMostRecentY"), 0.0, -12, 10)
    new["xTrnPYwp_plds26"] = _fill_clip(_num(df, "xTrainerPrvYrWpct"), -0.025, -0.15, 0.20)
    new["xjkypywdmr"] = _fill_clip(_num(df, "xJockeyPrvYrWins"), 0.0, -150, 200)
    ec = _num(df, "xEPS_LTCyr")
    e = np.clip(ec, -20000, 25000)
    new["xEPScy_pldr26"] = S(np.where(ec.isna(), -8.0, np.sign(e) * np.sqrt(np.abs(e))))
    # trainer current-meet win-place %: only with 4+ meet starts (else 0); missing -> -0.25
    tsm = _num(df, "TrainerStsCurrentMeet")
    new["trncmwp_dmrt"] = S(np.where(tsm >= 4, _lowclip(_num(df, "xTrainerCurMtWPpct"), -0.25, 0.25), 0.0))
    # blinkers: EquipChange 1 on (+1), 2 off (-1), anything else 0; race-centered
    eq = _num(df, "EquipChange")
    new["xblinkchg26"] = _x(df, np.where(eq == 1, 1.0, np.where(eq == 2, -1.0, 0.0)))
    # 2 most recent like-condition DIRT BRIS speeds (dirt line, same sprint/route as today)
    today_spr = (_num(df, "Distanceinyards").abs() <= 1540).to_numpy()
    ns = np.zeros(len(df)); ss = np.zeros(len(df))
    for i in range(1, 11):
        sf = _txt(df, f"Surface{i}").str.upper().to_numpy() == "D"
        dd = _num(df, f"Distanceinyards{i}").to_numpy(dtype=float)
        sp = _num(df, f"BRISSpeedRating{i}").to_numpy(dtype=float)
        with np.errstate(invalid="ignore"):
            like = sf & ~np.isnan(dd) & ((np.abs(dd) <= 1540) == today_spr) & ~np.isnan(sp) & (ns < 2)
        ss += np.where(like, np.nan_to_num(sp), 0.0); ns += like
    r = S(np.where(ns > 0, ss / np.where(ns > 0, ns, 1), np.nan))
    new["xSpdLikeD2_gpd26"] = S(np.where(r.isna(), 2.3, np.clip(r - _race_mean(df, r), -22.6, 14.5)))

    # ---- section 11 ------------------------------------------------------------
    new["iJkyEPS_plm26"] = _fill_clip(_num(df, "IJKYatDisJkyonTurfEPS"), 0.65, 0.15, 1.9)
    new["xBspdRY_plm26"] = _fill_clip(_num(df, "xBestBRISSpeedMostRecentY"), -0.7, -18, 20)
    new["xQSP_plm26"] = _fill_clip(_num(df, "xQSP_2025"), -1.8, -2.5, 2.5)
    fp1 = _num(df, "FinishPosition1")
    new["mswITM_plmc26"] = S((_txt(df, "RaceType1").str.upper() == "S").to_numpy() & fp1.isin([1, 2, 3]).to_numpy())
    new["xStDist_plmr26"] = _fill_clip(_num(df, "xStartsLTRecTodayDist"), 0.0, -2.5, 1.5)
    itw = _i(df, _num(df, "tran_wpct_44"))
    new["iTrnMSW_plmt26"] = S(np.where(~is_s, 1.0, _fill_clip(itw, 0.77, 0.30, 1.8)))
    lta = _num(df, "LTStrtsAllWeather")
    pl, sh = _num(df, "xLTPlaceAllWeather"), _num(df, "xLTShowAllWeather")
    tot = S(np.where(pl.isna() & sh.isna(), np.nan, pl.fillna(0) + sh.fillna(0)))
    # SAS min(max(sum(a,b),-1),2.5): max() skips a missing sum, so no counts at all -> -1
    paw = S(np.where(lta.isna() | (lta == 0), 0.0, np.clip(tot.fillna(-1.0), -1, 2.5)))
    new["xPSaw_plma26"] = paw.fillna(0.0)
    xeff = _x(df, _num(df, "effpost"))
    new["xPostWO_plma26"] = S(np.where(_txt(df, "Track").str.upper().to_numpy() == "WO", xeff, 0.0))
    ks1 = _fill_clip(_num(df, "xKeyStatWinpct1"), -10.0, -15, 20)
    new["xKS1msw_plma26"] = S(np.where(is_s, ks1, 0.0))
    new_trn = np.zeros(len(df)); ship = np.zeros(len(df)); got = np.zeros(len(df), dtype=bool)
    for i in range(1, 7):
        cat = _txt(df, f"KeyTrnrStatCategory{i}").str.lower().to_numpy()
        ks = _num(df, f"KeyStatofstarts{i}").to_numpy(dtype=float)
        kw = _num(df, f"KeyStatWinpct{i}").to_numpy(dtype=float)
        new_trn = np.where(cat == "1st start w/trn", 1.0, new_trn)
        with np.errstate(invalid="ignore"):
            hit = ~got & (cat == "shipper") & (ks > 0) & ~np.isnan(kw)
        with np.errstate(all="ignore"):
            ship = np.where(hit, (kw * ks + 30 * 12) / (ks + 30) - 12, ship)
        got |= hit
    new["trnNew_plmc26"] = S(new_trn)
    new["xShipWp_plmc26"] = S(ship)
    new["xTrnMSWitm_plmn26"] = _fill_clip(_x(df, _num(df, "tran_itm_44")), -2.0, -30, 30)

    return pd.concat([df.drop(columns=[c for c in new if c in df.columns]),
                      pd.DataFrame(new, index=idx)], axis=1)


PL_MDN_VAR_ALIASES = {}
