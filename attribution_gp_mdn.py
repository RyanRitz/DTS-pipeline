"""
DTS Pipeline -- attribution_gp_mdn.py
=====================================
Data + loader for the GP.Maiden (dirt + turf + Tapeta) attribution twin.

Parity rule (memory: dts-scoring-attribution-parity): score.py's GP maiden
overlay (score_gp_mdn) needs a matching attribution path, or GP maiden horses
ship with the fallback family's reasons for a model that no longer scores them.
This module holds ONLY the GP maiden feature->theme groups, the phrase pools,
the experience-switch map and the coefficient loader; the blend/rank logic is
attribution._compute_attributions_gp_mdn.

ISOLATION: consumed ONLY on the GP maiden path. attribution.py layers these over
the global pools into scoped maps (_GPM_SYN / _GPM_GRP) and never merges back.

Switched variables (GP_MDN_SWITCH): an E variable speaks only for horses that
have raced, an F variable only for first-time starters. attribution.py gives the
out-of-group horses the in-group mean contribution, so they sit exactly at the
race average for that variable and it can never become a reason for them.

Sign convention: "like" shows when coef * value is above the race average. For
negative-coefficient variables (xfts_gpm26, woTimeF_gpm26, xFcPct3E_gpm26,
xLWOttE_gpm26, xLastWOatTT_dmrd, xSSRte_gpmr26, xHCsprE_gpms26, appr_gpm26,
xClmDropE_gpmr26) the like phrase describes the LOW value.

Keys are FRAME columns (after GP_MDN_VAR_ALIASES: qspS_gpm26). baseprob2 / Intercept are excluded upstream.
"""
try:
    from attribution import SYNONYMS as _G
except Exception:                      # pragma: no cover
    _G = {}
_POOLS = []
for _m, _n in (("attribution_gp_dirt", "GP_DIRT_SYNONYMS"), ("attribution_gp_turf", "GP_TURF_SYNONYMS"),
               ("attribution_gp_aw", "GP_AW_SYNONYMS")):
    try:
        _POOLS.append(getattr(__import__(_m), _n))
    except Exception:                  # pragma: no cover
        pass


def _pool(key):
    for p in [_G] + _POOLS:
        if key in p:
            return p[key]
    return None


# switched variable -> 'E' (has raced only) or 'F' (first-time starters only)
GP_MDN_SWITCH = {
    "xWk30E_gpm26": "E", "lrclsE_gpm26": "E", "xbrispyE_gpm26": "E", "xFcPct3E_gpm26": "E",
    "xSpdLike2E_gpm26": "E", "xLWOttE_gpm26": "E", "iEPSdistE_gpms26": "E", "xtranSt44E_gpms26": "E",
    "railE_gpms26": "E", "xHCsprE_gpms26": "E", "xSpdBest3E_gpmr26": "E", "xDsPRnE_gpmr26": "E",
    "xClmDropE_gpmr26": "E", "xWoBusyE_gpmd26": "E", "lp1E_gpmt26": "E",
    "woTimeF_gpm26": "F", "xJkyDErnF_gpm26": "F", "xBullF_gpm26": "F", "xTrnDirtF_gpm26": "F",
    "xWoStr3F_gpms26": "F", "xTrnCYwinF_gpms26": "F", "xWoStr8F_gpmc26": "F",
    "xTrnCYwpctF_gpmc26": "F", "xJky2yWPF_gpmn26": "F", "xAucPriF_gpmn26": "F", "xAucPriF_gpma26": "F",
}

GP_MDN_FEATURE_GROUPS = {
    # experience
    "xfts_gpm26": "experience",
    # speed / figures
    "xBRISPd": "speed", "xBRISPd2": "speed", "drf1_gpds26": "speed", "xDRF2_gpm26": "speed",
    "xDRF2ts_gpmt26": "speed", "xSpdBest3E_gpmr26": "speed", "xbrispy_kaaw13": "speed",
    "xSpdLike2_sc26": "speed", "xSpdLike2E_gpm26": "speed", "xdspdslp5": "speed",
    "xdspdslp3_keeot": "speed", "BRISDistKOct26": "speed", "xBRISftKOct26": "speed",
    "xBRIStrkKOct26": "speed", "xBRIS_AW_gpt26": "surface", "xBspdT_gpt26": "surface",
    "distspd_dmrc26": "speed", "TwoF_sarm": "pace", "pace4f_kmd26": "pace",
    # pace / trip
    "qspS_gpm26": "pace", "xQSPends_gpmr26": "pace", "xFcPct3E_gpm26": "pace", "xFcPct3_rc26": "pace",
    "xLpLR_gpdt26": "pace", "xLpLRr_gpa26": "pace", "lp1E_gpmt26": "pace", "efrbtn_krt26": "form",
    "xHBL3c": "form", "xFldLR_gpmd26": "form",
    # class / earnings / money
    "xEPScy_gpm26": "class", "xEarnTrk_gpmd26": "track", "iEPSdist_gpds26": "distance",
    "iEPSdistE_gpms26": "distance", "lrclass_avg3_alt": "class", "lrclsE_gpm26": "class",
    "lrclass1_kmr26": "class", "ipurse1c": "class", "ipurseSAR25": "class", "xClmDropE_gpmr26": "class",
    "xinfortag26": "class", "xEPSturf3_gpar26": "class", "xEPSturf3R_gpa26": "class",
    "xclaimedinlast3": "connections", "xWeight": "form", "Weight_LR": "form", "xWtLRlo_gpmc26": "form",
    # pedigree / auction
    "xBRIS_DsPRn_dc": "pedigree", "xDsPRnE_gpmr26": "pedigree", "xTfPRn_gpmn26": "pedigree",
    "xAucPri_gpm26": "pedigree", "xAucPriF_gpmn26": "pedigree", "xAucPriF_gpma26": "pedigree",
    # post
    "effpost": "post", "rail_gpds26": "post", "railE_gpms26": "post",
    # works
    "xWoStr8_gpm26": "works", "xWoStr8F_gpmc26": "works", "xWoStr3F_gpms26": "works",
    "woTimeF_gpm26": "works", "wotimefrlg_keeom": "works", "xWk30E_gpm26": "works", "xWk30_gpdmc26": "works",
    "xBullSince_gpdm26": "works", "xWoBusyE_gpmd26": "works", "xLWOttE_gpm26": "works",
    "xLastWOatTT_dmrd": "works",
    # jockey
    "xJky2yWP_gpd26": "jockey", "xJky2yWPF_gpmn26": "jockey", "xJkyDErnF_gpm26": "jockey",
    "xJkyPYwp_gpd26": "jockey", "jpywkaaw13": "jockey", "iJkyCMwps_gpmc26": "jockey", "appr_gpm26": "jockey",
    # trainer
    "xTrnCYwp_gpt26": "trainer", "xTrnPYwps_gpm26": "trainer", "xTrnCYwinF_gpms26": "trainer",
    "xTrnCYwpctF_gpmc26": "trainer", "xTrnDirtF_gpm26": "trainer", "trncurmtKo25": "trainer",
    "xtran_st_44_ko25": "trainer", "xtranSt44E_gpms26": "trainer", "xTrnMdnClm_gpm26": "trainer",
    "xTrnDebTurf_gpmt26": "trainer", "xSSRte_gpmr26": "trainer", "xHCsprE_gpms26": "trainer",
}

# switched / renamed variable -> existing pool it borrows (same meaning, same sign)
_BORROW = {
    "xWk30E_gpm26": "xWk30_gpdmc26", "lrclsE_gpm26": "lrclass_avg3_alt", "xbrispyE_gpm26": "xbrispy_kaaw13",
    "xFcPct3E_gpm26": "xFcPct3_rc26", "xSpdLike2E_gpm26": "xSpdLike2_sc26", "woTimeF_gpm26": "wotimefrlg_keeom",
    "xJkyDErnF_gpm26": "xJkyDistErn_gpdm26", "xBullF_gpm26": "xBullSince_gpdm26",
    "xTrnDirtF_gpm26": "xTrnDirtWP_gpdt26", "xSpdBest3E_gpmr26": "xSpdBest3_rn26",
    "xDsPRnE_gpmr26": "xBRIS_DsPRn_dc", "xClmDropE_gpmr26": "xClmDrop_rc26", "xWoStr3F_gpms26": "xWoStr3_gpd26",
    "xTrnCYwinF_gpms26": "xTrnCYwinp_kst26", "xTrnCYwpctF_gpmc26": "xTrnCYwpct_kst26",
    "xJky2yWPF_gpmn26": "xJky2yWP_gpd26", "railE_gpms26": "rail_gpds26", "lp1E_gpmt26": "lp1_nc",
    "qspS_gpm26": "qspS_gpa26", "xEPSturf3_gpar26": "xEPSturf3R_gpa26",
}

GP_MDN_SYNONYMS = {}
for _k, _src in _BORROW.items():
    _p = _pool(_src)
    if _p is not None:
        GP_MDN_SYNONYMS[_k] = _p

_NEW = {
    "xfts_gpm26": (["Has a race under the belt", "Brings racing experience", "Not a first-time starter here"],
                   ["Making the first start", "First time under silks", "Unraced; needs to learn on the job"]),
    "xWoStr8_gpm26": (["Workouts rank near the top over the last eight", "Works keep stacking up well",
                       "Consistently sharp in the morning"],
                      ["Works rank low over the last eight", "Morning drills trail the field",
                       "Workouts haven't measured up"]),
    "xWoBusyE_gpmd26": (["Works on busy mornings with plenty of company", "Trains among a big crowd of workers",
                         "Busy-morning workouts show"],
                        ["Works on quiet mornings", "Little company in the morning drills",
                         "Light-traffic workouts"]),
    "xEPScy_gpm26": (["Earning well this year", "Current-year earnings stand out", "Has been collecting checks lately"],
                     ["Light earnings this year", "Hasn't earned much lately", "Current-year earnings trail these"]),
    "xAucPri_gpm26": (["Brought a big auction price", "Pricey purchase at the sales", "Sale price says quality"],
                      ["Modest auction price", "Cheap purchase at the sales", "Sale price trails these"]),
    "xAucPriF_gpmn26": (["Pricey debut prospect", "Big sale price for a first-timer", "Auction price backs this debut"],
                        ["Modest price for a debut runner", "Cheap first-time starter", "Sale price is light for a debut"]),
    "xAucPriF_gpma26": (["Pricey debut prospect", "Big sale price for a first-timer", "Auction price backs this debut"],
                        ["Modest price for a debut runner", "Cheap first-time starter", "Sale price is light for a debut"]),
    "xTrnMdnClm_gpm26": (["Trainer wins with maiden claimers", "Barn's maiden-claiming record is strong",
                          "Trainer thrives in this spot"],
                         ["Trainer's maiden-claiming record is weak", "Barn struggles with maiden claimers",
                          "Trainer's numbers in this spot lag"]),
    "xTrnDebTurf_gpmt26": (["Trainer wins with turf debuts", "Barn's turf-debut record stands out",
                            "Trainer readies grass debut runners"],
                           ["Trainer's turf-debut record is weak", "Barn rarely wins grass debuts",
                            "Turf-debut numbers trail these"]),
    "xTrnPYwps_gpm26": (["Barn hit the board often last year", "Trainer's prior-year record is strong",
                         "Consistent stable last year"],
                        ["Barn's prior-year record is light", "Trainer seldom hit the board last year",
                         "Quiet stable last year"]),
    "xFldLR_gpmd26": (["Came out of a bigger field", "Faced a full field last time", "Last race was a crowded test"],
                      ["Came out of a small field", "Last race was a short field", "Faced little traffic last time"]),
    "xEarnTrk_gpmd26": (["Has earned at Gulfstream", "Track earnings stand out", "Money won over this track"],
                        ["Little money earned here", "Track earnings trail these", "Hasn't cashed at this track"]),
    "xWtLRlo_gpmc26": (["Carried a normal weight last time", "No light-weight question last out", "Weight last out was par"],
                       ["Carried light weight last time", "Was in light last out", "Weight last out was low"]),
    "iJkyCMwps_gpmc26": (["Rider is hitting the board at the meet", "Jockey's meet record is strong",
                          "Rider in form this meet"],
                         ["Rider's meet record is light", "Jockey cold at the meet", "Rider not hitting the board here"]),
    "jpywkaaw13": (["Rider won often last year", "Jockey's prior-year win rate stands out", "Proven winning rider"],
                   ["Rider's prior-year win rate is low", "Jockey won seldom last year", "Light winning record for the rider"]),
    "xJkyPYwp_gpd26": (["Rider hit the board often last year", "Jockey's prior-year record is strong",
                        "Consistent rider last year"],
                       ["Rider's prior-year record is light", "Jockey seldom hit the board last year",
                        "Rider's numbers last year trail these"]),
    "xTfPRn_gpmn26": (["Turf pedigree stands out", "Bred for the grass", "Grass breeding tops these"],
                      ["Light turf pedigree", "Not bred for the grass", "Turf breeding trails these"]),
    "xDRF2_gpm26": (["Figure two back stands out", "Ran fast two starts ago", "Earlier figure tops these"],
                    ["Figure two back is light", "Slow two starts ago", "Earlier figure trails these"]),
    "xDRF2ts_gpmt26": (["Earlier figure fits this turf sprint", "Ran fast two back for a grass sprint",
                        "Figure two back stands out"],
                       ["Earlier figure is light for a turf sprint", "Slow two back for this grass sprint",
                        "Figure two back trails these"]),
    "xBRIS_AW_gpt26": (["Synthetic speed rating stands out", "Runs fast on Tapeta", "Best synthetic figure tops these"],
                       ["Synthetic speed rating is light", "Hasn't run fast on Tapeta", "Synthetic figures trail these"]),
    "xBspdT_gpt26": (["Best turf figure tops these", "Has run fast on grass", "Turf speed stands out"],
                     ["Turf figures trail these", "Best grass figure is light", "Hasn't run fast on turf"]),
    "BRISDistKOct26": (["Best figure at the distance tops these", "Has run fast at this trip", "Distance speed stands out"],
                       ["Distance figures trail these", "Slow at this trip so far", "Best figure at the distance is light"]),
    "distspd_dmrc26": (["Fast at this distance", "Distance figures stand out", "Proven speed at the trip"],
                       ["Slow at this distance", "Distance figures lag", "Trip speed is a question"]),
    "iEPSdist_gpds26": (["Has earned well at the distance", "Distance earnings stand out", "Money won at this trip"],
                        ["Little money earned at the distance", "Distance earnings are light", "Hasn't cashed at this trip"]),
    "iEPSdistE_gpms26": (["Has earned well at the distance", "Distance earnings stand out", "Money won at this trip"],
                         ["Little money earned at the distance", "Distance earnings are light", "Hasn't cashed at this trip"]),
    "ipurseSAR25": (["Has run for bigger purses", "Purse history shows quality", "Faced richer company"],
                    ["Purse history is modest", "Has run for small purses", "Faced cheaper company"]),
    "xQSPends_gpmr26": (["Owns real early speed", "Quick from the gate", "Should be close early"],
                        ["Lacks early speed", "Usually away slowly", "Likely far back early"]),
    "xSSRte_gpmr26": (["No stretch-out question today", "Distance move is routine", "Not stretching off two sprints"],
                      ["Stretching out off two sprints", "Long-distance move is a question",
                       "Trainer stretch-out pattern is a concern"]),
    "xHCsprE_gpms26": (["No sprint-stat question for the barn", "Sprint angle not a concern",
                        "Barn's sprint profile fits"],
                       ["Barn's sprint angle is a concern", "Sprint trainer stat works against", "Sprint profile is a question"]),
    "xLWOttE_gpm26": (["Trains off the grounds, a plus here", "Last work came elsewhere", "Ships in from another base"],
                      ["Last work came over this track", "Trains on the grounds, a minus here", "Home-base workout pattern"]),
    "xLastWOatTT_dmrd": (["Trains off the grounds, a plus here", "Last work came elsewhere", "Ships in from another base"],
                         ["Last work came over this track", "Trains on the grounds, a minus here", "Home-base workout pattern"]),
    "appr_gpm26": (["Experienced rider aboard", "Journeyman in the irons", "No bug-boy question"],
                   ["Apprentice rider aboard", "Bug rider today", "Inexperienced jockey"]),
    "xclaimedinlast3": (["Recently claimed by new connections", "New barn after a claim", "Claimed recently"],
                              ["No recent claim", "Same connections", "Not recently claimed"]),
    "xWeight": (["Carries top weight", "No weight break needed", "Full weight today"],
                ["Getting a weight break", "Carries less weight", "In light today"]),
    "xdspdslp5": (["Figures trending up", "Improving figure pattern", "Speed figures on the rise"],
                  ["Figures trending down", "Speed figures slipping", "Declining figure pattern"]),
    "xdspdslp3_keeot": (["Recent figures trending up", "Improving last three", "Getting faster lately"],
                        ["Recent figures trending down", "Slipping last three", "Getting slower lately"]),
    "xtran_st_44_ko25": (["Barn sends out plenty of maiden special weight runners", "Busy maiden barn",
                          "Trainer active in this class"],
                         ["Barn rarely runs maiden special weights", "Light maiden presence for the barn",
                          "Trainer seldom in this class"]),
    "xtranSt44E_gpms26": (["Barn sends out plenty of maiden special weight runners", "Busy maiden barn",
                           "Trainer active in this class"],
                          ["Barn rarely runs maiden special weights", "Light maiden presence for the barn",
                           "Trainer seldom in this class"]),
}
for _k, _v in _NEW.items():
    GP_MDN_SYNONYMS.setdefault(_k, _v)
GP_MDN_SYNONYMS.setdefault("xWoStr8F_gpmc26", GP_MDN_SYNONYMS["xWoStr8_gpm26"])
# shared-name variables keep the pools the GP dirt / turf / AW twins already use
for _k in GP_MDN_FEATURE_GROUPS:
    if _k not in GP_MDN_SYNONYMS and _k not in _G:
        _p = _pool(_k)
        if _p is not None:
            GP_MDN_SYNONYMS[_k] = _p
_BORROW_MISSING = [k for k in _BORROW if k not in GP_MDN_SYNONYMS]


def load_gp_mdn_attr_betas(coeff_dir):
    """The seven GP maiden cell coefficient CSVs via score_gp_mdn's own loader."""
    try:
        from score_gp_mdn import load_gp_mdn_betas
        return load_gp_mdn_betas(coeff_dir)
    except Exception:
        return {}
