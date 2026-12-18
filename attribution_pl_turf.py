"""
DTS Pipeline -- attribution_pl_turf.py
======================================
Data + loader for the pooled (PL) turf attribution twin.

Parity rule (memory: dts-scoring-attribution-parity): score.py's pooled turf
overlay (score_pl_turf) needs a matching attribution path. This module holds ONLY
the pooled turf feature->theme groups, the phrase pools and the coefficient
loader; the blend/rank logic is attribution._compute_attributions_pl_turf.

ISOLATION: consumed ONLY on the pooled turf path; merged over the global pools at
call time and never written back. Variables that already have a pool elsewhere
(global, the GP twins, the pooled dirt twin, the scoped *_SYN maps in
attribution.py) reuse it.

Sign convention: "like" shows when coef * value is above the race average. For
the negative-coefficient variables written here (iWorkout_dc, lrdate_sarm,
efrbtn3_krt26, pp_raw26, xHC_1stongrass, xstrtsFT12) the like phrase describes the
LOW value.
"""
import sys

PL_TURF_FEATURE_GROUPS = {
    "IEPS_LTTrack_gpt26": "track", "age_dc": "age", "distwo_dmrm": "works", "efrbtn3_krt26": "pace",
    "iJkyErn_pltsc26": "jockey", "iWnrLR_pltrc26": "form", "iWorkout_dc": "works", "jespkaaw13": "jockey",
    "jwps_sarm": "jockey", "lrdate_sarm": "form", "pp_raw26": "post", "spdlf_sard26": "speed",
    "trkwps_dmrt26": "track", "trnitmturf_dmrt26": "trainer", "trnturfst_dmrt26": "trainer",
    "xBRISPd4": "speed", "xGap2_pltc26": "form", "xHC_1stongrass": "surface", "xTrnTurfW_pltsn26": "trainer",
    "xstrtsFT12": "surface", "BRIStt12t_gpt26": "track", "xJKYatDisJkyEPS_dmrt": "jockey",
    "xbrispyE_gpm26": "speed",
}

_NEW = {
    "IEPS_LTTrack_gpt26": (["Has earned well at this track", "Track earnings stand out", "Cashes checks here"],
                           ["Little money earned here", "Track earnings are light", "Hasn't cashed here"]),
    "age_dc": (["Right age for this spot", "Younger, still improving", "Age profile fits"],
               ["Older than most of these", "Age works against", "Past the typical peak"]),
    "distwo_dmrm": (["Long workouts lately", "Built up with distance works", "Stamina in the work tab"],
                    ["Short workouts for a route", "Light distance works", "Work tab short on stamina"]),
    "efrbtn3_krt26": (["Close to the pace early", "Usually near the front at the first call", "Forwardly placed lately"],
                      ["Well back early lately", "Far behind at the first call", "Needs to make up ground early"]),
    "iJkyErn_pltsc26": (["Rider earns big at this trip", "Money-winning rider here", "Jockey's trip earnings stand out"],
                        ["Rider earns little at this trip", "Light-earning rider here", "Jockey's trip earnings are light"]),
    "iWnrLR_pltrc26": (["Won last time out", "Coming off a win", "Last-out winner"],
                       ["Didn't win last time", "No win last out", "Not coming off a win"]),
    "iWorkout_dc": (["Sharp works lately", "Works ranked near the top", "Clockers have noticed"],
                    ["Works ranked low lately", "Slow in the mornings", "Work tab doesn't stand out"]),
    "jespkaaw13": (["Rider earns well per start at this trip", "Jockey thrives at this distance", "Strong rider for the trip"],
                   ["Rider earns little per start here", "Jockey light at this distance", "Weak rider for the trip"]),
    "jwps_sarm": (["Rider hits the board at this trip", "Jockey's trip record stands out", "Consistent rider at the distance"],
                  ["Rider seldom hits the board at this trip", "Jockey's trip record is light", "Rider struggles at the distance"]),
    "lrdate_sarm": (["Racing regularly", "Fresh off a recent start", "Right on schedule"],
                    ["Long time between starts", "Coming off a layoff", "Hasn't raced in a while"]),
    "pp_raw26": (["Inside post", "Good draw", "Saves ground from this post"],
                 ["Wide post", "Tough draw", "Outside post to overcome"]),
    "spdlf_sard26": (["Best lifetime figure tops these", "Has shown real speed", "Proven fast at some point"],
                     ["Best lifetime figure trails these", "Never been fast", "Top speed is light"]),
    "trkwps_dmrt26": (["Hits the board at this track", "Strong record here", "Likes this course"],
                      ["Rarely hits the board here", "Poor record here", "Track record is a question"]),
    "trnitmturf_dmrt26": (["Barn hits the board on turf", "Trainer's turf record stands out", "Strong turf barn"],
                          ["Barn's turf record is light", "Trainer struggles on grass", "Weak turf barn"]),
    "trnturfst_dmrt26": (["Barn runs plenty on turf", "Experienced turf barn", "Trainer active on the grass"],
                         ["Barn rarely runs on turf", "Light turf presence for the barn", "Trainer seldom on grass"]),
    "xBRISPd4": (["Prime Power tops these", "Overall rating stands out", "Rates among the best in here"],
                 ["Prime Power trails the field", "Rates below these", "Overall rating is light"]),
    "xGap2_pltc26": (["Spaced well between earlier starts", "Freshened between races", "Earlier campaign well spaced"],
                     ["Raced back quickly earlier", "Tight gaps between earlier starts", "Busy earlier campaign"]),
    "xHC_1stongrass": (["Has turf experience", "Not a turf debut", "Proven on grass"],
                       ["First try on grass", "Turf debut", "Unproven on the grass"]),
    "xTrnTurfW_pltsn26": (["Trainer wins on turf", "Barn's turf win rate stands out", "Winning turf barn"],
                          ["Trainer's turf win rate lags", "Barn seldom wins on grass", "Turf win rate is light"]),
    "xstrtsFT12": (["Not a dirt specialist", "Built for the grass", "Few fast-dirt starts"],
                   ["Mostly a dirt horse", "Dirt background", "Many fast-dirt starts"]),
    "BRIStt12t_gpt26": (["Best figure here tops these", "Fast over this course", "Track speed stands out"],
                        ["Figures here trail these", "Slow over this course", "Track speed is light"]),
    "xJKYatDisJkyEPS_dmrt": (["Rider earns well per start at this trip", "Jockey thrives at this distance", "Strong rider for the trip"],
                             ["Rider earns little per start here", "Jockey light at this distance", "Weak rider for the trip"]),
}

PL_TURF_SYNONYMS = dict(_NEW)


def _pools():
    out = []
    att = sys.modules.get("attribution")
    if att is not None:
        out.append(getattr(att, "SYNONYMS", {}))
        out += [v for k, v in vars(att).items() if k.endswith("_SYN") and isinstance(v, dict)]
    for m, n in (("attribution_pl_dirt", "PL_DIRT_SYNONYMS"), ("attribution_gp_dirt", "GP_DIRT_SYNONYMS"),
                 ("attribution_gp_turf", "GP_TURF_SYNONYMS"), ("attribution_gp_aw", "GP_AW_SYNONYMS"),
                 ("attribution_gp_mdn", "GP_MDN_SYNONYMS")):
        try:
            out.append(getattr(__import__(m), n))
        except Exception:
            pass
    return out


def _groups():
    out = []
    for m, n in (("attribution_pl_dirt", "PL_DIRT_FEATURE_GROUPS"), ("attribution_gp_dirt", "GP_DIRT_FEATURE_GROUPS"),
                 ("attribution_gp_turf", "GP_TURF_FEATURE_GROUPS"), ("attribution_gp_aw", "GP_AW_FEATURE_GROUPS"),
                 ("attribution_gp_mdn", "GP_MDN_FEATURE_GROUPS")):
        try:
            out.append(getattr(__import__(m), n))
        except Exception:
            pass
    return out


def complete_pools(features):
    """Borrow pools / groups for the model's other variables from the existing twins."""
    pools, groups = _pools(), _groups()
    for f in features:
        if f not in PL_TURF_SYNONYMS:
            for p in pools:
                if f in p:
                    PL_TURF_SYNONYMS[f] = p[f]
                    break
        if f not in PL_TURF_FEATURE_GROUPS:
            for g in groups:
                if f in g:
                    PL_TURF_FEATURE_GROUPS[f] = g[f]
                    break


def load_pl_turf_attr_betas(coeff_dir):
    """The nine pooled turf coefficient CSVs via score_pl_turf's own loader."""
    try:
        from score_pl_turf import load_pl_turf_betas
        b = load_pl_turf_betas(coeff_dir)
        complete_pools({v for bb in b.values() for v in bb})
        return b
    except Exception:
        return {}
