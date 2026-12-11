"""
DTS Pipeline -- attribution_pl_dirt.py
======================================
Data + loader for the pooled (PL) dirt attribution twin.

Parity rule (memory: dts-scoring-attribution-parity): score.py's pooled dirt
overlay (score_pl_dirt) needs a matching attribution path, or pooled dirt horses
keep the fallback family's reasons for a model that no longer scores them. This
module holds ONLY the pooled dirt feature->theme groups, the phrase pools and the
coefficient loader; the blend/rank logic is attribution._compute_attributions_pl_dirt.

ISOLATION: consumed ONLY on the pooled dirt path. attribution.py layers these over
the global pools into scoped maps (_PLD_SYN / _PLD_GRP) and never merges back.
Variables that already have a pool (global, GP dirt / turf / AW / maiden) reuse it.

Sign convention: "like" shows when coef * value is above the race average. The
one negative-coefficient pooled variable without an existing pool,
LR_TimePerFurlong (slower last race = worse), has its like phrase on the LOW value.
Keys are FRAME columns (after PL_DIRT_VAR_ALIASES: trnrtop2stat_pld26, qspS_gpm26).
"""
try:
    from attribution import SYNONYMS as _G
except Exception:                      # pragma: no cover
    _G = {}
_POOLS = []
for _m, _n in (("attribution_gp_dirt", "GP_DIRT_SYNONYMS"), ("attribution_gp_turf", "GP_TURF_SYNONYMS"),
               ("attribution_gp_aw", "GP_AW_SYNONYMS"), ("attribution_gp_mdn", "GP_MDN_SYNONYMS")):
    try:
        _POOLS.append(getattr(__import__(_m), _n))
    except Exception:                  # pragma: no cover
        pass
_GRPS = []
for _m, _n in (("attribution_gp_dirt", "GP_DIRT_FEATURE_GROUPS"), ("attribution_gp_turf", "GP_TURF_FEATURE_GROUPS"),
               ("attribution_gp_aw", "GP_AW_FEATURE_GROUPS"), ("attribution_gp_mdn", "GP_MDN_FEATURE_GROUPS")):
    try:
        _GRPS.append(getattr(__import__(_m), _n))
    except Exception:                  # pragma: no cover
        pass

PL_DIRT_FEATURE_GROUPS = {
    "EarlySpeedM": "pace", "L2_BRISChange": "form", "LRBris_dmr26": "speed",
    "LR_TimePerFurlong": "speed", "bestspdtrk_dmrt26": "track", "bullet3_dmrt26": "works",
    "dropAng_pldr26": "trainer", "iJCK_EPS2025": "jockey", "ipurse16_kta13": "class",
    "jockeps_sard": "jockey", "trncmwps_sarm": "trainer", "trnrtop2stat_pld26": "trainer",
    "wpattrack_dmrd": "track", "xBRIStrk_pld26": "track", "xHC_1stTimeClmg": "trainer",
    "xHistSpd_pldn26": "speed", "xJkyTrnWP_gpmd26": "connections", "xKSrel1_pldsn26": "trainer",
    "xKYBred": "pedigree", "xLpLikeD_gpd26": "pace", "xSpdLR_gpd26": "speed",
    "xTrnCMw_pldrn26": "trainer", "xTrnRte_pldrc26": "trainer", "xWo6Span_pldrn26": "works",
    "xpurse3_plds26": "class", "Iclaimedinlast6": "connections",
}

PL_DIRT_SYNONYMS = {
    "EarlySpeedM": (["Quick early in recent starts", "Shows early speed", "Should be forwardly placed"],
                    ["Slow early in recent starts", "Lacks early zip", "Likely to be far back early"]),
    "L2_BRISChange": (["Figures moving forward", "Improved last time out", "Last figure jumped up"],
                      ["Figures slipping", "Regressed last time out", "Last figure dropped off"]),
    "LRBris_dmr26": (["Last-race figure stands out", "Ran fast last time", "Recent speed tops these"],
                     ["Last-race figure is light", "Slow last time out", "Recent speed trails these"]),
    "LR_TimePerFurlong": (["Ran fast per furlong last out", "Quick final time last start", "Quick clocking last time"],
                          ["Slow per furlong last out", "Final time last start is light", "Slow clocking last time"]),
    "bestspdtrk_dmrt26": (["Has run fast over this track", "Track speed stands out", "Proven figure here"],
                          ["Slow over this track so far", "Track figures trail these", "Hasn't run fast here"]),
    "bullet3_dmrt26": (["Bullet works lately", "Sharp in the mornings", "Fastest of the morning recently"],
                       ["No bullets lately", "Quiet work tab", "Morning drills unremarkable"]),
    "dropAng_pldr26": (["Barn drops this one in class off a win or claim", "Trainer's class-drop angle applies",
                        "Dropping into an easier spot"],
                       ["No class-drop angle", "Not dropping in class", "No trainer drop angle"]),
    "iJCK_EPS2025": (["Rider earns well at this trip", "Jockey's earnings per start stand out", "Money-winning rider"],
                     ["Rider earns little at this trip", "Jockey's earnings per start are light", "Light-earning rider"]),
    "ipurse16_kta13": (["Has run for bigger purses", "Purse history shows quality", "Faced richer company"],
                       ["Purse history is modest", "Has run for small purses", "Faced cheaper company"]),
    "jockeps_sard": (["Rider earns well at this distance and surface", "Jockey thrives at this trip", "Rider's trip earnings stand out"],
                     ["Rider earns little at this distance and surface", "Jockey light at this trip", "Rider's trip earnings trail"]),
    "trncmwps_sarm": (["Barn hitting the board at the meet", "Trainer in form this meet", "Hot stable at the meet"],
                      ["Barn cold at the meet", "Trainer's meet record is light", "Quiet meet for the stable"]),
    "trnrtop2stat_pld26": (["Trainer's top angles are strong", "Barn wins in its key spots", "Trainer's best stats apply"],
                           ["Trainer's top angles are weak", "Barn's key stats lag", "Trainer's numbers here are light"]),
    "wpattrack_dmrd": (["Strong record at this track", "Hits the board here", "Proven at this track"],
                       ["Poor record at this track", "Rarely hits the board here", "Track record is a question"]),
    "xBRIStrk_pld26": (["Best figure here tops these", "Fast over this track", "Track speed stands out"],
                       ["Figures here trail these", "Slow over this track", "Track speed is light"]),
    "xHC_1stTimeClmg": (["Trainer's first-time-claimer angle", "Barn wins with first-time claimers", "First claiming try suits the barn"],
                        ["No first-time-claimer angle", "Barn's first-claim stat doesn't apply", "No claiming-debut angle"]),
    "xHistSpd_pldn26": (["Earlier figures stand out", "Has run fast before", "Back figures top these"],
                        ["Earlier figures are light", "Never been fast", "Back figures trail these"]),
    "xJkyTrnWP_gpmd26": (["Trainer and jockey click", "Strong rider-trainer pairing", "This combo hits the board"],
                         ["Rider-trainer combo is cold", "Pairing rarely hits the board", "Weak rider-trainer record"]),
    "xKSrel1_pldsn26": (["Trainer's top angle is strong", "Barn wins with its key stat", "Trainer's best angle applies"],
                        ["Trainer's top angle is weak", "Barn's key stat lags", "Trainer's best angle is light"]),
    "xKYBred": (["Kentucky-bred", "Bred in the Bluegrass", "Kentucky pedigree"],
                ["Not a Kentucky-bred", "Regional breeding", "Not Bluegrass-bred"]),
    "xLpLikeD_gpd26": (["Closes well in similar dirt races", "Late pace stands out at this trip", "Strong finisher on dirt"],
                       ["Weak late pace in similar races", "Flattens late on dirt", "Late pace trails at this trip"]),
    "xSpdLR_gpd26": (["Last-race figure stands out", "Ran fast last time", "Recent speed tops these"],
                     ["Last-race figure is light", "Slow last time out", "Recent speed trails these"]),
    "xTrnCMw_pldrn26": (["Trainer winning at the meet", "Barn hot this meet", "Stable in winning form"],
                        ["Trainer cold at the meet", "Barn struggling this meet", "Stable not winning lately"]),
    "xTrnRte_pldrc26": (["Trainer wins going long", "Barn's route record stands out", "Trainer excels in routes"],
                        ["Trainer's route record lags", "Barn struggles going long", "Trainer's route numbers trail"]),
    "xWo6Span_pldrn26": (["Training steadily", "Consistent work schedule", "Regular in the mornings"],
                         ["Gaps in the work tab", "Spotty training schedule", "Irregular works"]),
    "xpurse3_plds26": (["Recent purses outclass these", "Coming from richer races", "Has been facing better"],
                       ["Recent purses are lower", "Coming from cheaper races", "Has been facing weaker"]),
    "Iclaimedinlast6": (["Claimed recently by new connections", "New barn after a claim", "Recent claim"],
                        ["No recent claim", "Same connections", "Not recently claimed"]),
}
# variables that already have a pool elsewhere keep it
def _pool(k):
    for p in [_G] + _POOLS:
        if k in p:
            return p[k]
    return None


def _grp(k):
    for g in _GRPS:
        if k in g:
            return g[k]
    return None


for _k in ("qspS_gpm26",):
    if _pool(_k) is not None:
        PL_DIRT_SYNONYMS.setdefault(_k, _pool(_k))


def complete_pools(features):
    """Fill pools/groups for the model's other variables from the existing GP twins
    (global SYNONYMS are merged in attribution.py)."""
    for f in features:
        if f not in PL_DIRT_SYNONYMS and f not in _G:
            p = _pool(f)
            if p is not None:
                PL_DIRT_SYNONYMS[f] = p
        if f not in PL_DIRT_FEATURE_GROUPS:
            g = _grp(f)
            if g is not None:
                PL_DIRT_FEATURE_GROUPS[f] = g


def load_pl_dirt_attr_betas(coeff_dir):
    """The nine pooled dirt coefficient CSVs via score_pl_dirt's own loader."""
    try:
        from score_pl_dirt import load_pl_dirt_betas
        b = load_pl_dirt_betas(coeff_dir)
        complete_pools({v for bb in b.values() for v in bb})
        return b
    except Exception:
        return {}
