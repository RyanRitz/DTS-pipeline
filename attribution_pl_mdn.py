"""
DTS Pipeline -- attribution_pl_mdn.py
=====================================
Data + loader for the pooled (PL) maiden attribution twin.

Parity rule (memory: dts-scoring-attribution-parity): score.py's pooled maiden
overlay (score_pl_mdn) needs a matching attribution path. This module holds ONLY
the pooled maiden feature->theme groups, the phrase pools, the experience switch
and the coefficient loader; the blend/rank logic is
attribution._compute_attributions_pl_mdn.

ISOLATION: consumed ONLY on the pooled maiden path; merged over the global pools
at call time and never written back. Variables that already have a pool elsewhere
(global, the GP twins, the pooled dirt / turf twins, the scoped *_SYN maps in
attribution.py) reuse it.

Sign convention: "like" shows when coef * value is above the race average. For
the negative-coefficient variables written here (trnNew_plmc26, xblinkchg26,
xwotpf_keeot, xPostWO_plma26) the like phrase describes the LOW value.
"""
import sys

PL_MDN_FEATURE_GROUPS = {
    "iAucPri_gpma26": "pedigree", "iJkyDistEPS_gpdc26": "jockey", "iJkyEPS_plm26": "jockey",
    "ipurse_kta13_1": "class", "iTrnMSW_plmt26": "trainer", "mswITM_plmc26": "form",
    "trncmwp_dmrt": "trainer", "trnNew_plmc26": "trainer", "xblinkchg26": "equipment",
    "xBspdRY_gpt26": "speed", "xBspdRY_plm26": "speed", "xEPScy_pldr26": "earnings",
    "xKS1msw_plma26": "trainer", "xPostWO_plma26": "post", "xPSaw_plma26": "surface",
    "xQSP_plm26": "pace", "xShipWp_plmc26": "trainer", "xSpdLikeD2_gpd26": "speed",
    "xStDist_plmr26": "distance", "xTrnMSWitm_plmn26": "trainer", "xTrnPYwp_plds26": "trainer",
    "xwotpf_keeot": "works", "xjkypywdmr": "jockey",
    "xbspdslp2": "speed", "xdspdslp2": "speed", "xBullF_gpm26": "works",
    "xBRISAvePedRatKEE1017": "pedigree",
}

_NEW = {
    "iAucPri_gpma26": (["Brought a strong price at the sales", "Sale price stands out", "Pricey yearling purchase"],
                       ["Modest sale price", "Cheap purchase at the sales", "Sale price trails these"]),
    "iJkyDistEPS_gpdc26": (["Rider earns well at this trip", "Jockey thrives at the distance", "Strong rider for the trip"],
                           ["Rider earns little at this trip", "Jockey light at the distance", "Weak rider for the trip"]),
    "iJkyEPS_plm26": (["Money-winning rider at the distance", "Jockey's trip earnings stand out", "Rider produces at this trip"],
                      ["Rider's trip earnings are light", "Jockey earns little at the distance", "Rider hasn't produced at this trip"]),
    "ipurse_kta13_1": (["Ran for a big purse last time", "Coming from a richer race", "Last race was a stronger spot"],
                       ["Ran for a small purse last time", "Coming from a cheaper race", "Last race was a weaker spot"]),
    "iTrnMSW_plmt26": (["Barn wins with maiden special weights", "Trainer's maiden record stands out", "Strong maiden barn"],
                       ["Barn rarely wins maiden special weights", "Trainer's maiden record is light", "Weak maiden barn"]),
    "mswITM_plmc26": (["Hit the board in a maiden special last out", "Placed against maiden special weights", "Last-out effort at this level was solid"],
                      ["No maiden special placing last out", "Didn't hit the board at this level last time", "Last-out effort didn't place"]),
    "trncmwp_dmrt": (["Barn is hot at this meet", "Trainer winning and placing here", "Strong current-meet barn"],
                     ["Barn is cold at this meet", "Trainer struggling here", "Weak current-meet barn"]),
    "trnNew_plmc26": (["Stays with the same barn", "No trainer change", "Familiar barn"],
                      ["First start for a new trainer", "New barn, new questions", "Just changed trainers"]),
    "xblinkchg26": (["Blinkers come off", "Equipment change: blinkers off", "Racing without blinkers today"],
                    ["Blinkers go on", "Adds blinkers today", "Equipment change: blinkers on"]),
    "xBspdRY_gpt26": (["Best figure this year tops these", "Recent best speed stands out", "Fastest of late"],
                      ["Best figure this year trails these", "Recent speed is light", "Hasn't run fast lately"]),
    "xBspdRY_plm26": (["Best figure this year tops these", "Recent best speed stands out", "Has run fast this year"],
                      ["Best figure this year trails these", "Recent speed is light", "Slow this year"]),
    "xEPScy_pldr26": (["Earning well this year", "Current-year earnings stand out", "Collecting checks lately"],
                      ["Light earnings this year", "Hasn't earned much lately", "Current-year earnings trail these"]),
    "xKS1msw_plma26": (["Barn's top angle fits", "Trainer's leading stat stands out", "Strong key stat for the barn"],
                       ["Barn's top angle is weak", "Trainer's leading stat lags", "Key stat for the barn is light"]),
    "xPostWO_plma26": (["Inside draw", "Good post on the main track", "Saves ground from this post"],
                       ["Outside draw", "Wide post to overcome", "Tough draw"]),
    "xPSaw_plma26": (["Hits the board on synthetic", "Proven on all-weather", "Placings on this surface"],
                     ["Few placings on synthetic", "Unproven on all-weather", "Surface is a question"]),
    "xQSP_plm26": (["Shows early speed", "Quick from the gate", "Speed points stand out"],
                   ["Little early speed", "Usually back early", "Speed points are light"]),
    "xShipWp_plmc26": (["Barn wins with shippers", "Trainer's shipper record stands out", "Strong shipping angle"],
                       ["Barn struggles with shippers", "Trainer's shipper record lags", "Weak shipping angle"]),
    "xSpdLikeD2_gpd26": (["Recent dirt figures at this trip top these", "Fast on dirt at the distance", "Dirt form at the trip stands out"],
                         ["Recent dirt figures at this trip trail these", "Slow on dirt at the distance", "Dirt form at the trip is light"]),
    "xStDist_plmr26": (["Experienced at the distance", "Has run this trip before", "Proven at the distance"],
                       ["Little experience at the distance", "New to this trip", "Distance is a question"]),
    "xTrnMSWitm_plmn26": (["Barn hits the board in maiden specials", "Trainer's maiden ITM rate stands out", "Consistent maiden barn"],
                          ["Barn seldom hits the board in maiden specials", "Trainer's maiden ITM rate lags", "Inconsistent maiden barn"]),
    "xTrnPYwp_plds26": (["Trainer won often last year", "Barn's win rate stands out", "Winning barn"],
                        ["Trainer won seldom last year", "Barn's win rate lags", "Cold barn"]),
    "xwotpf_keeot": (["Fast last workout", "Quick latest drill", "Last work was sharp"],
                     ["Slow last workout", "Latest drill was dull", "Last work didn't impress"]),
    "xbspdslp2": (["Speed figures trending up", "Improved last time", "Figures moving the right way"],
                  ["Speed figures trending down", "Regressed last time", "Figures moving the wrong way"]),
    "xdspdslp2": (["Speed figures trending up", "Improved last time", "Figures moving the right way"],
                  ["Speed figures trending down", "Regressed last time", "Figures moving the wrong way"]),
    "xjkypywdmr": (["Busy, winning rider", "Jockey won plenty last year", "Top rider"],
                   ["Rider won few races last year", "Light-winning jockey", "Lower-tier rider"]),
}

PL_MDN_SYNONYMS = dict(_NEW)


def _pools():
    out = []
    att = sys.modules.get("attribution")
    if att is not None:
        out.append(getattr(att, "SYNONYMS", {}))
        out += [v for k, v in vars(att).items() if k.endswith("_SYN") and isinstance(v, dict)]
    for m, n in (("attribution_gp_mdn", "GP_MDN_SYNONYMS"), ("attribution_pl_dirt", "PL_DIRT_SYNONYMS"),
                 ("attribution_pl_turf", "PL_TURF_SYNONYMS"), ("attribution_gp_dirt", "GP_DIRT_SYNONYMS"),
                 ("attribution_gp_turf", "GP_TURF_SYNONYMS"), ("attribution_gp_aw", "GP_AW_SYNONYMS")):
        try:
            out.append(getattr(__import__(m), n))
        except Exception:
            pass
    return out


def _groups():
    out = []
    for m, n in (("attribution_gp_mdn", "GP_MDN_FEATURE_GROUPS"), ("attribution_pl_dirt", "PL_DIRT_FEATURE_GROUPS"),
                 ("attribution_pl_turf", "PL_TURF_FEATURE_GROUPS"), ("attribution_gp_dirt", "GP_DIRT_FEATURE_GROUPS"),
                 ("attribution_gp_turf", "GP_TURF_FEATURE_GROUPS"), ("attribution_gp_aw", "GP_AW_FEATURE_GROUPS")):
        try:
            out.append(getattr(__import__(m), n))
        except Exception:
            pass
    return out


def _switch():
    try:
        from attribution_gp_mdn import GP_MDN_SWITCH
        return dict(GP_MDN_SWITCH)
    except Exception:
        return {}


PL_MDN_SWITCH = _switch()


def complete_pools(features):
    """Borrow pools / groups for the model's other variables from the existing twins."""
    pools, groups = _pools(), _groups()
    for f in features:
        if f not in PL_MDN_SYNONYMS:
            for p in pools:
                if f in p:
                    PL_MDN_SYNONYMS[f] = p[f]
                    break
        if f not in PL_MDN_FEATURE_GROUPS:
            for g in groups:
                if f in g:
                    PL_MDN_FEATURE_GROUPS[f] = g[f]
                    break


def load_pl_mdn_attr_betas(coeff_dir):
    """The seven pooled maiden blend-cell coefficient CSVs via score_pl_mdn's loader."""
    try:
        from score_pl_mdn import load_pl_mdn_betas
        b = load_pl_mdn_betas(coeff_dir)
        complete_pools({v for bb in b.values() for v in bb})
        return b
    except Exception:
        return {}
